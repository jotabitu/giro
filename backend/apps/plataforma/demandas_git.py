"""Demandas do Giro ligadas ao GitHub (PLT-28, T-543).

A sincronização lê o repositório (`integracoes.github`) e liga à demanda tudo o que tem o código
dela (`DEM-142`) no nome da branch ou no título do PR. Ela só move para a frente, e nunca a
cancelada:

- branch criada → Em andamento;
- PR aberto → Em revisão (rascunho de PR fica em Em andamento);
- o merge do PR chegou à branch de entrega (padrão `main`) → Entregue.

Roda pelo Beat a cada 2 minutos e pelo "Sincronizar agora" da tela. Sem token, o GitHub deixa 60
consultas por hora: a automática espera 10 minutos entre uma e outra.

O repositório, as branches e o token vêm da tela de configuração (`ConfiguracaoDasDemandas`).
Enquanto ninguém salvou a tela, valem as variáveis `GIRO_GITHUB_*` do ambiente.
"""

import logging
import re
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from comum.auditoria import ATOR_SISTEMA, Categoria, auditar, usar_ator
from comum.erros import ErroDeValidacao
from integracoes.github import Commit, GitHubIndisponivel, ProvedorDoGitHub, provedor

from .demandas import mover_demanda
from .models import (
    COLUNAS_DAS_DEMANDAS,
    CommitDaDemanda,
    ConfiguracaoDasDemandas,
    Demanda,
    StatusDemanda,
)

logger = logging.getLogger(__name__)

CODIGO_NO_TEXTO = re.compile(r"\bDEM-(\d+)\b", re.IGNORECASE)
ORDEM = {coluna: i for i, coluna in enumerate(COLUNAS_DAS_DEMANDAS)}
CHAVE_DO_ESTADO = "plataforma:demandas:git"
ESPERA_SEM_TOKEN = timedelta(minutes=10)
COMMITS_NO_PAINEL = 30
REPOSITORIO_VALIDO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BRANCH_VALIDA = re.compile(r"^[A-Za-z0-9._/-]+$")
URL_DO_GITHUB = re.compile(r"^(?:https?://)?(?:www\.)?github\.com/", re.IGNORECASE)


# --- Configuração ---


@dataclass(frozen=True)
class Ligacao:
    repositorio: str
    branch_base: str
    branch_entrega: str
    token: str
    origem: str  # "tela" (salva na configuração) ou "ambiente" (variáveis GIRO_GITHUB_*)
    token_de: str  # "tela", "ambiente" ou "" (sem token)


def ligacao() -> Ligacao:
    """O que vale agora: a configuração salva na tela ou, sem ela, o ambiente. O token do
    ambiente vale também quando a tela não tem token."""
    do_ambiente = str(getattr(settings, "GIRO_GITHUB_TOKEN", ""))
    salva = ConfiguracaoDasDemandas.objects.first()
    if salva is None:
        return Ligacao(
            repositorio=str(getattr(settings, "GIRO_GITHUB_REPOSITORIO", "")),
            branch_base=str(getattr(settings, "GIRO_GITHUB_BRANCH_BASE", "develop")),
            branch_entrega=str(getattr(settings, "GIRO_GITHUB_BRANCH_ENTREGA", "main")),
            token=do_ambiente,
            origem="ambiente",
            token_de="ambiente" if do_ambiente else "",
        )
    da_tela = salva.token_cifrado_claro()
    return Ligacao(
        repositorio=salva.repositorio,
        branch_base=salva.branch_base,
        branch_entrega=salva.branch_entrega,
        token=da_tela or do_ambiente,
        origem="tela",
        token_de="tela" if da_tela else ("ambiente" if do_ambiente else ""),
    )


def _provedor(lig: Ligacao) -> ProvedorDoGitHub | None:
    return provedor(lig.repositorio, lig.token)


def _repositorio(valor: str) -> str:
    """Aceita `dono/nome` ou o endereço copiado do navegador."""
    texto = URL_DO_GITHUB.sub("", valor.strip()).strip("/")
    texto = texto.removesuffix(".git")
    if texto and not REPOSITORIO_VALIDO.match(texto):
        raise ErroDeValidacao({"repositorio": ["Use dono/nome, como jotabitu/giro."]})
    return texto


def _branch(campo: str, valor: str) -> str:
    texto = valor.strip()
    if not texto or not BRANCH_VALIDA.match(texto) or ".." in texto:
        raise ErroDeValidacao({campo: ["Nome de branch inválido."]})
    return texto


@transaction.atomic
def salvar_configuracao(dados: dict[str, Any]) -> Ligacao:
    """PLT-28. Só o que veio muda. `token` vazio tira o token salvo; ausente, mantém."""
    atual = ligacao()
    salva = ConfiguracaoDasDemandas.objects.select_for_update().first()
    if salva is None:
        salva = ConfiguracaoDasDemandas(
            repositorio=atual.repositorio,
            branch_base=atual.branch_base,
            branch_entrega=atual.branch_entrega,
        )
    with auditar(salva, "demandas.configurar_github", Categoria.CONFIGURACOES, regra="PLT-28"):
        if "repositorio" in dados:
            salva.repositorio = _repositorio(dados["repositorio"])
        if "branch_base" in dados:
            salva.branch_base = _branch("branch_base", dados["branch_base"])
        if "branch_entrega" in dados:
            salva.branch_entrega = _branch("branch_entrega", dados["branch_entrega"])
        if salva.branch_base == salva.branch_entrega:
            raise ErroDeValidacao(
                {"branch_entrega": ["A branch de entrega é outra, não a de trabalho."]}
            )
        if "token" in dados:
            salva.definir_token_cifrado(str(dados["token"] or "").strip())
        salva.save()
    # Outro repositório ou outro token: a leitura anterior não vale mais.
    cache.delete(CHAVE_DO_ESTADO)
    return ligacao()


def testar_ligacao() -> dict[str, Any]:
    """Lê o repositório e confere as duas branches. Não move nenhuma demanda."""
    lig = ligacao()
    gh = _provedor(lig)
    if gh is None:
        return {"ok": False, "mensagem": "Preencha o repositório para ligar o GitHub."}
    try:
        repo = gh.sobre()
        faltam = [b for b in (lig.branch_base, lig.branch_entrega) if not gh.existe_branch(b)]
    except GitHubIndisponivel as erro:
        return {"ok": False, "mensagem": str(erro)}
    if faltam:
        nomes = " e ".join(faltam)
        verbo = "não existe" if len(faltam) == 1 else "não existem"
        return {"ok": False, "mensagem": f"A branch {nomes} {verbo} em {repo.nome}."}
    return {
        "ok": True,
        "mensagem": f"Ligado a {repo.nome}.",
        "repositorio": {
            "nome": repo.nome,
            "descricao": repo.descricao,
            "privado": repo.privado,
            "branch_padrao": repo.branch_padrao,
            "url": repo.url,
            "consultas_restantes": repo.consultas_restantes,
        },
    }


# --- Estado da integração ---


def estado_do_git() -> dict[str, Any]:
    """A faixa "Repositório" do quadro: ligada, qual repositório, a última leitura e o erro."""
    guardado = cache.get(CHAVE_DO_ESTADO) or {}
    lig = ligacao()
    return {
        "ligada": bool(lig.repositorio),
        "repositorio": lig.repositorio,
        "url": f"https://github.com/{lig.repositorio}" if lig.repositorio else "",
        "branch_base": lig.branch_base,
        "branch_de_entrega": lig.branch_entrega,
        "com_token": bool(lig.token),
        "sincronizado_em": guardado.get("sincronizado_em"),
        "erro": guardado.get("erro", ""),
    }


def _guardar_estado(*, erro: str = "") -> None:
    anterior = cache.get(CHAVE_DO_ESTADO) or {}
    novo = {"tentou_em": timezone.now(), "erro": erro}
    novo["sincronizado_em"] = anterior.get("sincronizado_em") if erro else timezone.now()
    cache.set(CHAVE_DO_ESTADO, novo, None)


# --- Sincronização ---


def _demanda_do_texto(texto: str) -> Demanda | None:
    achado = CODIGO_NO_TEXTO.search(texto)
    if achado is None:
        return None
    encontrada: Demanda | None = Demanda.objects.filter(numero=int(achado.group(1))).first()
    return encontrada


def _avancar(d: Demanda, alvo: str, motivo: str) -> bool:
    """Só para a frente e nunca a cancelada: o que a equipe moveu à mão manda (PLT-28)."""
    if d.status == StatusDemanda.CANCELADA or ORDEM[d.status] >= ORDEM[alvo]:
        return False
    mover_demanda(d, alvo, motivo=motivo)
    return True


def _guardar_commits(d: Demanda, commits: list[Commit], branch: str) -> int:
    novos = 0
    for c in commits:
        _, criado = CommitDaDemanda.objects.update_or_create(
            demanda=d,
            sha=c.sha,
            defaults={
                "mensagem": c.mensagem,
                "autor_nome": c.autor_nome,
                "autor_login": c.autor_login,
                "data": c.data,
                "url": c.url,
                "branch": branch,
            },
        )
        novos += int(criado)
    return novos


def _branches(gh: ProvedorDoGitHub, lig: Ligacao, resumo: dict[str, int]) -> None:
    base = lig.branch_base
    for b in gh.branches():
        d = _demanda_do_texto(b.nome)
        if d is None or b.nome in (base, lig.branch_entrega):
            continue
        primeira_vez = not d.git_branch
        if b.sha != d.git_branch_sha:
            resumo["commits"] += _guardar_commits(d, gh.commits_da_branch(base, b.nome), b.nome)
        Demanda.objects.filter(pk=d.pk).update(git_branch=b.nome, git_branch_sha=b.sha)
        d.git_branch = b.nome
        if primeira_vez:
            resumo["movidas"] += _avancar(d, StatusDemanda.EM_ANDAMENTO, "Branch criada")


def _prs(gh: ProvedorDoGitHub, resumo: dict[str, int]) -> None:
    vistas: set[int] = set()
    for pr in gh.pull_requests():  # do mais recente para o mais antigo
        d = _demanda_do_texto(pr.branch) or _demanda_do_texto(pr.titulo)
        if d is None or d.pk in vistas:
            continue
        vistas.add(d.pk)
        if pr.atualizado_em != d.pr_atualizado_em:
            resumo["commits"] += _guardar_commits(d, gh.commits_do_pr(pr.numero), pr.branch)
        Demanda.objects.filter(pk=d.pk).update(
            pr_numero=pr.numero,
            pr_titulo=pr.titulo,
            pr_estado=pr.estado,
            pr_base=pr.base,
            pr_atualizado_em=pr.atualizado_em,
            pr_merge_sha=pr.merge_sha,
            git_branch=d.git_branch or pr.branch,
        )
        if pr.estado == "rascunho":
            resumo["movidas"] += _avancar(
                d, StatusDemanda.EM_ANDAMENTO, f"PR #{pr.numero} em rascunho"
            )
        elif pr.estado in ("aberto", "mesclado"):
            motivo = f"PR #{pr.numero} {'aberto' if pr.estado == 'aberto' else 'mesclado'}"
            resumo["movidas"] += _avancar(d, StatusDemanda.EM_REVISAO, motivo)


def _entregas(gh: ProvedorDoGitHub, entrega: str, resumo: dict[str, int]) -> None:
    pendentes = (
        Demanda.objects.filter(pr_estado="mesclado")
        .exclude(pr_merge_sha="")
        .exclude(status__in=(StatusDemanda.ENTREGUE, StatusDemanda.CANCELADA))
    )
    for d in pendentes:
        if d.pr_base == entrega or gh.contem(entrega, d.pr_merge_sha):
            resumo["movidas"] += _avancar(d, StatusDemanda.ENTREGUE, f"Merge na {entrega}")


def sincronizar(*, forcar: bool = False) -> dict[str, Any]:
    """PLT-28. `forcar`: o botão da tela, que não espera os 10 minutos sem token."""
    lig = ligacao()
    gh = _provedor(lig)
    resumo = {"movidas": 0, "commits": 0}
    if gh is None:
        return {**resumo, "estado": estado_do_git()}
    if not forcar and not lig.token:
        ultima = (cache.get(CHAVE_DO_ESTADO) or {}).get("tentou_em")
        if ultima and timezone.now() - ultima < ESPERA_SEM_TOKEN:
            return {**resumo, "estado": estado_do_git()}
    try:
        with usar_ator(ATOR_SISTEMA), transaction.atomic():
            _branches(gh, lig, resumo)
            _prs(gh, resumo)
            _entregas(gh, lig.branch_entrega, resumo)
    except GitHubIndisponivel as erro:
        logger.warning("Sincronização das demandas com o GitHub: %s", erro)
        _guardar_estado(erro=str(erro))
        return {**resumo, "estado": estado_do_git()}
    _guardar_estado()
    return {**resumo, "estado": estado_do_git()}


# --- Painel Git da página da demanda ---


def _historico(d: Demanda, quem_ve: Any) -> list[dict[str, Any]]:
    """Criação e mudanças de coluna, da auditoria da plataforma (PLT-27)."""
    from apps.auditoria.models import EventoAuditoria

    rotulos = dict(StatusDemanda.choices)
    eventos = EventoAuditoria.objects.filter(
        objeto_tipo="demanda", objeto_id=d.pk, acao__in=("demanda.criar", "demanda.mover")
    ).order_by("-ocorrido_em", "-id")
    linhas = []
    for e in eventos:
        automatico = e.ator_tipo == "sistema"
        quem = "você" if e.ator_equipe and e.ator_id == quem_ve.pk else e.ator_nome
        if e.acao == "demanda.criar":
            texto = f"Criada por {quem}"
        elif automatico:
            texto = f"{e.motivo} → movida para {rotulos.get(e.depois.get('status'), '')}"
        else:
            texto = f"{rotulos.get(e.depois.get('status'), 'Movida')} por {quem}"
        linhas.append(
            {"tipo": "evento", "quando": e.ocorrido_em, "texto": texto, "automatico": automatico}
        )
    return linhas


def git_da_demanda(d: Demanda, quem_ve: Any) -> dict[str, Any]:
    """O painel Git: branch, PR, a linha do tempo (commits e eventos) e a regra das colunas."""
    estado = estado_do_git()
    gh = _provedor(ligacao()) if estado["ligada"] else None
    commits = [
        {
            "tipo": "commit",
            "quando": c.data,
            "sha": c.sha[:7],
            "texto": c.mensagem,
            "autor": c.autor_nome or c.autor_login,
            "url": c.url,
        }
        for c in d.commits.order_by("-data")[:COMMITS_NO_PAINEL]
    ]
    linha = sorted(commits + _historico(d, quem_ve), key=lambda x: x["quando"], reverse=True)
    entrega = estado["branch_de_entrega"]
    return {
        "ligada": estado["ligada"],
        "branch": d.git_branch,
        "branch_url": gh.url_da_branch(d.git_branch) if gh and d.git_branch else "",
        "pr": (
            {
                "numero": d.pr_numero,
                "titulo": d.pr_titulo,
                "estado": d.pr_estado,
                "base": d.pr_base,
                "url": f"{estado['url']}/pull/{d.pr_numero}" if estado["url"] else "",
            }
            if d.pr_numero
            else None
        ),
        "linha_do_tempo": linha,
        "regra": (
            "Criando a branch com o código, vai para Em andamento. "
            f"Ao abrir o PR, vai para Em revisão. No merge na {entrega}, para Entregue."
        ),
    }
