"""Demandas do Giro: o quadro de trabalho da equipe da plataforma (PLT-24 a PLT-27, T-543).

Demandas, comentários e versões do app da equipe interna, no `public`. Toda escrita passa por
aqui: o status muda só por `comum.estados.transicionar`, e cada mudança gera evento na auditoria
da plataforma. Nada é apagado: a demanda que não vai ser feita fica `cancelada`; a versão que não
vai sair, também. A ligação com o GitHub fica em `demandas_git.py` (PLT-28).
"""

import re
import unicodedata
from typing import Any

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Case, Count, IntegerField, Q, Value, When

from comum import arquivos, relogio
from comum.auditoria import Categoria, Texto, auditar, registrar_evento
from comum.codigos import formatar_codigo
from comum.erros import Conflito, ErroDeValidacao, NaoEncontrado
from comum.estados import transicionar
from comum.models import Sequencia

from .models import (
    COLUNAS_DAS_DEMANDAS,
    AreaDemanda,
    ComentarioDaDemanda,
    Demanda,
    Empresa,
    ImagemDaDemanda,
    PrioridadeDemanda,
    StatusDemanda,
    StatusVersao,
    TipoDemanda,
    VersaoDoApp,
)

ABERTAS = {"ideias", "priorizado", "em_andamento", "em_revisao"}
VERSOES_QUE_RECEBEM = {StatusVersao.PLANEJADA, StatusVersao.EM_DESENVOLVIMENTO}
CAMPOS_DA_DEMANDA = ("titulo", "detalhes", "tipo", "prioridade", "area", "prazo", "pontos")
VERSOES_LANCADAS_NO_QUADRO = 5
# PLT-26: maior.menor.correção, como 0.5.1. O "v" da frente (v0.5.1) é tirado.
NUMERO_DA_VERSAO = re.compile(r"^\d{1,3}\.\d{1,3}\.\d{1,4}$")
MAXIMO_DE_CRITERIOS = 30
MAXIMO_DE_IMAGENS = 20
# PLT-24: imagens de referência, pelo conteúdo e não pelo nome (o print colado vem "image.png").
FORMATOS_DA_IMAGEM = frozenset({"jpg", "png", "webp"})
MENSAGEM_DA_IMAGEM = "Envie uma imagem PNG, JPG ou WebP de até 10 MB."
# PLT-28: prefixo da branch sugerida, pelo tipo ("feat/DEM-142-importacao").
PREFIXO_DA_BRANCH = {
    "melhoria": "feat",
    "ajuste": "ajuste",
    "correcao": "fix",
    "nova_funcao": "feat",
}

_PESO_DA_PRIORIDADE = Case(
    When(prioridade=PrioridadeDemanda.URGENTE, then=Value(0)),
    When(prioridade=PrioridadeDemanda.ALTA, then=Value(1)),
    When(prioridade=PrioridadeDemanda.MEDIA, then=Value(2)),
    default=Value(3),
    output_field=IntegerField(),
)


# --- Pessoas e empresas ---


def _equipe() -> Any:
    """Quem pode ser responsável: pessoas ativas com função na plataforma."""
    return (
        get_user_model()
        .objects.exclude(funcao_plataforma="")
        .filter(status="ativo")
        .order_by("nome")
    )


def iniciais(nome: str) -> str:
    return "".join(p[0].upper() for p in nome.split()[:2])


def _pessoa(usuario: Any) -> dict[str, Any] | None:
    if usuario is None:
        return None
    return {"id": usuario.pk, "nome": usuario.nome, "iniciais": iniciais(usuario.nome)}


def _responsavel(responsavel_id: int | None) -> Any:
    if responsavel_id is None:
        return None
    pessoa = _equipe().filter(pk=responsavel_id).first()
    if pessoa is None:
        raise ErroDeValidacao({"responsavel_id": ["Escolha uma pessoa ativa da equipe."]})
    return pessoa


def _empresas() -> Any:
    return (
        Empresa.objects.exclude(status="cancelada")
        .exclude(nome_exibicao="")
        .order_by("nome_exibicao")
    )


def _empresa(empresa_id: int | None) -> Empresa | None:
    if empresa_id is None:
        return None
    empresa: Empresa | None = _empresas().filter(pk=empresa_id).first()
    if empresa is None:
        raise ErroDeValidacao({"empresa_id": ["Empresa não encontrada."]})
    return empresa


def _versao_que_recebe(versao_id: int | None) -> VersaoDoApp | None:
    """PLT-24: a demanda entra só em versão planejada ou em desenvolvimento; sem versão, vai ao
    backlog."""
    if versao_id is None:
        return None
    achada: VersaoDoApp | None = VersaoDoApp.objects.filter(pk=versao_id).first()
    if achada is None:
        raise ErroDeValidacao({"versao_id": ["Versão não encontrada."]})
    if achada.status not in VERSOES_QUE_RECEBEM:
        situacao = achada.get_status_display().lower()
        raise ErroDeValidacao({"versao_id": [f"A versão {achada.numero} está {situacao}."]})
    return achada


def _criterios(valor: list[dict[str, Any]]) -> list[dict[str, Any]]:
    limpos = [
        {"texto": str(c["texto"]).strip()[:200], "feito": bool(c.get("feito"))}
        for c in valor
        if str(c.get("texto", "")).strip()
    ]
    if len(limpos) > MAXIMO_DE_CRITERIOS:
        raise ErroDeValidacao({"criterios": [f"No máximo {MAXIMO_DE_CRITERIOS} critérios."]})
    return limpos


# --- Código e branch ---


def proximo_codigo() -> str:
    """O código que a próxima demanda deve receber (só para mostrar; o número sai no save)."""
    seq = Sequencia.objects.filter(chave=Demanda.PREFIXO_CODIGO).first()
    return formatar_codigo(Demanda.PREFIXO_CODIGO, (seq.ultimo_numero if seq else 0) + 1)


def branch_sugerida(tipo: str, codigo: str, titulo: str) -> str:
    """PLT-28: `ajuste/DEM-152-placa-mercosul-hifen` (prefixo do tipo, código e até 5 palavras)."""
    sem_acento = unicodedata.normalize("NFKD", titulo).encode("ascii", "ignore").decode()
    palavras = re.findall(r"[a-z0-9]+", sem_acento.lower())
    lesma = "-".join(palavras[:5])[:40].strip("-")
    prefixo = PREFIXO_DA_BRANCH.get(tipo, "feat")
    return f"{prefixo}/{codigo}-{lesma}" if lesma else f"{prefixo}/{codigo}"


# --- Demandas ---


def demanda(codigo: str) -> Demanda:
    achada: Demanda | None = Demanda.objects.filter(codigo__iexact=codigo).first()
    if achada is None:
        raise NaoEncontrado("nao_encontrada", "Demanda não encontrada.")
    return achada


@transaction.atomic
def criar_demanda(por: Any, dados: dict[str, Any]) -> Demanda:
    """PLT-24. `status` é a coluna onde nasce (o "+" de cada coluna); o padrão é Ideias."""
    status = dados.get("status") or StatusDemanda.IDEIAS
    if status not in COLUNAS_DAS_DEMANDAS:
        raise ErroDeValidacao({"status": ["A demanda nasce numa coluna do quadro."]})
    nova = Demanda(
        titulo=dados["titulo"].strip(),
        detalhes=dados.get("detalhes", ""),
        tipo=dados.get("tipo") or TipoDemanda.MELHORIA,
        prioridade=dados.get("prioridade") or PrioridadeDemanda.MEDIA,
        area=dados.get("area", ""),
        empresa=_empresa(dados.get("empresa_id")),
        prazo=dados.get("prazo"),
        pontos=dados.get("pontos"),
        criterios=_criterios(dados.get("criterios", [])),
        versao=_versao_que_recebe(dados.get("versao_id")),
        responsavel=_responsavel(dados.get("responsavel_id")),
        criado_por=por,
        status=status,
        entregue_em=relogio.agora() if status == StatusDemanda.ENTREGUE else None,
    )
    with auditar(nova, "demanda.criar", Categoria.OPERACAO, regra="PLT-24"):
        nova.save()
    return nova


@transaction.atomic
def editar_demanda(item: Demanda, dados: dict[str, Any]) -> Demanda:
    """PLT-24. Só o que veio no corpo muda; `status` move pela PLT-25."""
    if item.status == StatusDemanda.CANCELADA:
        raise Conflito("PLT-25", "Reabra a demanda antes de editar.")
    if set(dados) - {"status"}:
        _editar_campos(item, dados)
    if "status" in dados:
        mover_demanda(item, dados["status"])
    return item


def _editar_campos(item: Demanda, dados: dict[str, Any]) -> None:
    with auditar(item, "demanda.editar", Categoria.OPERACAO, regra="PLT-24"):
        for campo in CAMPOS_DA_DEMANDA:
            if campo in dados:
                valor = dados[campo]
                setattr(item, campo, valor.strip() if campo == "titulo" else valor)
        if "criterios" in dados:
            item.criterios = _criterios(dados["criterios"])
        if "versao_id" in dados and dados["versao_id"] != item.versao_id:
            item.versao = _versao_que_recebe(dados["versao_id"])
        if "responsavel_id" in dados and dados["responsavel_id"] != item.responsavel_id:
            item.responsavel = _responsavel(dados["responsavel_id"])
        if "empresa_id" in dados and dados["empresa_id"] != item.empresa_id:
            item.empresa = _empresa(dados["empresa_id"])
        item.save()


def mover_demanda(item: Demanda, status: str, *, motivo: str = "") -> Demanda:
    """PLT-25: livre entre as cinco colunas; cancelar de qualquer uma; reabrir em Ideias.
    `motivo` diz por que a sincronização com o GitHub moveu (PLT-28)."""
    if status == item.status:
        return item
    item.entregue_em = relogio.agora() if status == StatusDemanda.ENTREGUE else None
    transicionar(
        item,
        status,
        acao="demanda.mover",
        motivo=motivo,
        regra="PLT-28" if motivo else "PLT-25",
        mais_campos=("entregue_em",),
    )
    return item


@transaction.atomic
def comentar(item: Demanda, por: Any, texto: str) -> ComentarioDaDemanda:
    texto = texto.strip()
    if not texto:
        raise ErroDeValidacao({"texto": ["Escreva o comentário."]})
    novo = ComentarioDaDemanda.objects.create(demanda=item, autor=por, texto=texto)
    registrar_evento(
        "demanda.comentar", Categoria.OPERACAO, objeto=item, regra="PLT-24", codigo=item.codigo
    )
    return novo


# --- Imagens de referência (PLT-24) ---


def _exigir_aberta(item: Demanda) -> None:
    if item.status == StatusDemanda.CANCELADA:
        raise Conflito("PLT-25", "Reabra a demanda antes de editar.")


def _imagem_limpa(arquivo: Any) -> Any:
    """Pelo conteúdo, até 10 MB, regravada só com os pixels (sem EXIF nem GPS, AUD-05). WebP vira
    PNG: o resto do Giro só regrava JPG e PNG."""
    if arquivo is None:
        raise ErroDeValidacao({"arquivo": [MENSAGEM_DA_IMAGEM]})
    try:
        formato = arquivos.validar(arquivo, formatos=FORMATOS_DA_IMAGEM)
        if formato.extensao == "webp":
            formato = arquivos.Formato("png", "image/png")
        return arquivos.sem_metadados(arquivo, formato)
    except ErroDeValidacao:
        raise ErroDeValidacao({"arquivo": [MENSAGEM_DA_IMAGEM]}) from None


def _nome_enviado(arquivo: Any) -> str:
    nome = str(getattr(arquivo, "name", "") or "").replace("\\", "/").rsplit("/", 1)[-1]
    return nome.strip()[:120] or "imagem"


def anexar_imagem(item: Demanda, por: Any, arquivo: Any) -> ImagemDaDemanda:
    """Uma imagem por chamada. A linha antes do arquivo: o caminho leva o id (ADR 0009)."""
    _exigir_aberta(item)
    nome = _nome_enviado(arquivo)
    limpa = _imagem_limpa(arquivo)
    with transaction.atomic():
        travada = Demanda.objects.select_for_update().get(pk=item.pk)
        _exigir_aberta(travada)
        if ImagemDaDemanda.ativos.filter(demanda=travada).count() >= MAXIMO_DE_IMAGENS:
            raise ErroDeValidacao(
                {"arquivo": [f"A demanda já tem {MAXIMO_DE_IMAGENS} imagens. Tire uma antes."]}
            )
        nova = ImagemDaDemanda.objects.create(
            demanda=travada, nome=nome, tamanho=limpa.size, enviada_por=por
        )
        nova.arquivo.save(limpa.name, limpa, save=True)
        registrar_evento(
            "demanda.anexar_imagem",
            Categoria.OPERACAO,
            objeto=travada,
            regra="PLT-24",
            codigo=travada.codigo,
            depois={"imagem_id": nova.pk, "nome": nome},
        )
    return nova


@transaction.atomic
def tirar_imagem(item: Demanda, imagem_id: int) -> ImagemDaDemanda:
    """Sai da demanda e fica guardada (`ativo=False`): nada é apagado."""
    _exigir_aberta(item)
    imagem: ImagemDaDemanda | None = (
        ImagemDaDemanda.ativos.select_for_update().filter(demanda=item, pk=imagem_id).first()
    )
    if imagem is None:
        raise NaoEncontrado("nao_encontrada", "Imagem não encontrada.")
    imagem.ativo = False
    imagem.save(update_fields=["ativo", "atualizado_em"])
    registrar_evento(
        "demanda.tirar_imagem",
        Categoria.OPERACAO,
        objeto=item,
        regra="PLT-24",
        codigo=item.codigo,
        antes={"imagem_id": imagem.pk, "nome": imagem.nome},
    )
    return imagem


def ler_imagem(imagem: ImagemDaDemanda) -> dict[str, Any]:
    link = arquivos.url_assinada(imagem.arquivo.name) if imagem.arquivo else None
    return {
        "id": imagem.pk,
        "nome": imagem.nome,
        "tamanho": imagem.tamanho,
        "url": link.url if link else None,
        "url_expira_em": link.expira_em if link else None,
        "enviada_por": _pessoa(imagem.enviada_por),
        "criado_em": imagem.criado_em,
    }


# --- Versões do app (PLT-26) ---


def versao(pk: int) -> VersaoDoApp:
    achada: VersaoDoApp | None = VersaoDoApp.objects.filter(pk=pk).first()
    if achada is None:
        raise NaoEncontrado("nao_encontrada", "Versão não encontrada.")
    return achada


def _ordem(numero: str) -> tuple[int, ...]:
    return tuple(int(p) for p in numero.split("."))


def _numero(texto: str, *, menos: VersaoDoApp | None = None) -> str:
    numero = texto.strip().removeprefix("v").removeprefix("V")
    if not NUMERO_DA_VERSAO.match(numero):
        raise ErroDeValidacao({"numero": ["Use maior.menor.correção, como 0.5.1."]})
    numero = ".".join(str(int(p)) for p in numero.split("."))  # 0.05.1 → 0.5.1
    repetida = VersaoDoApp.objects.exclude(status=StatusVersao.CANCELADA).filter(numero=numero)
    if menos is not None:
        repetida = repetida.exclude(pk=menos.pk)
    if repetida.exists():
        raise ErroDeValidacao({"numero": [f"A versão {numero} já existe."]})
    return numero


def proxima_versao() -> str:
    """A sugestão do formulário: a maior versão que não foi cancelada, com a correção + 1."""
    numeros = VersaoDoApp.objects.exclude(status=StatusVersao.CANCELADA).values_list(
        "numero", flat=True
    )
    if not numeros:
        return "0.1.0"
    maior, menor, correcao = max(_ordem(n) for n in numeros)
    return f"{maior}.{menor}.{correcao + 1}"


@transaction.atomic
def criar_versao(por: Any, dados: dict[str, Any]) -> VersaoDoApp:
    """PLT-26: nasce planejada."""
    nova = VersaoDoApp(
        numero=_numero(dados["numero"]),
        objetivo=dados.get("objetivo", "").strip(),
        previsao=dados.get("previsao"),
        criado_por=por,
    )
    with auditar(nova, "versao_app.criar", Categoria.OPERACAO, regra="PLT-26"):
        nova.save()
    return nova


@transaction.atomic
def editar_versao(item: VersaoDoApp, dados: dict[str, Any]) -> VersaoDoApp:
    if item.status not in VERSOES_QUE_RECEBEM:
        raise Conflito("PLT-26", f"A versão {item.numero} não muda mais.")
    with auditar(item, "versao_app.editar", Categoria.OPERACAO, regra="PLT-26"):
        if "numero" in dados:
            item.numero = _numero(dados["numero"], menos=item)
        if "objetivo" in dados:
            item.objetivo = dados["objetivo"].strip()
        if "previsao" in dados:
            item.previsao = dados["previsao"]
        item.save()
    return item


@transaction.atomic
def iniciar_versao(item: VersaoDoApp) -> VersaoDoApp:
    """PLT-26: uma versão em desenvolvimento por vez."""
    atual = (
        VersaoDoApp.objects.filter(status=StatusVersao.EM_DESENVOLVIMENTO)
        .exclude(pk=item.pk)
        .first()
    )
    if atual is not None:
        raise Conflito("PLT-26", f"Lance a versão {atual.numero} antes de começar outra.")
    transicionar(item, StatusVersao.EM_DESENVOLVIMENTO, acao="versao_app.iniciar", regra="PLT-26")
    return item


def _abertas_voltam_ao_backlog(item: VersaoDoApp) -> int:
    """PLT-26: o que não foi entregue nem cancelado volta ao backlog."""
    abertas = list(item.demandas.filter(status__in=ABERTAS))
    for aberta in abertas:
        with auditar(aberta, "demanda.voltar_ao_backlog", Categoria.OPERACAO, regra="PLT-26"):
            aberta.versao = None
            aberta.save(update_fields=["versao", "atualizado_em"])
    return len(abertas)


@transaction.atomic
def lancar_versao(item: VersaoDoApp) -> int:
    """Devolve quantas demandas voltaram ao backlog."""
    item.lancada_em = relogio.hoje()
    transicionar(
        item,
        StatusVersao.LANCADA,
        acao="versao_app.lancar",
        regra="PLT-26",
        mais_campos=("lancada_em",),
    )
    return _abertas_voltam_ao_backlog(item)


@transaction.atomic
def cancelar_versao(item: VersaoDoApp) -> int:
    transicionar(item, StatusVersao.CANCELADA, acao="versao_app.cancelar", regra="PLT-26")
    return _abertas_voltam_ao_backlog(item)


# --- Leitura ---


def _opcoes(choices: Any) -> list[dict[str, str]]:
    return [{"valor": valor, "rotulo": str(rotulo)} for valor, rotulo in choices]


def opcoes() -> dict[str, Any]:
    """Rótulos fechados da tela, as pessoas, as empresas e as versões que recebem demanda."""
    return {
        "tipos": _opcoes(TipoDemanda.choices),
        "prioridades": _opcoes(PrioridadeDemanda.choices),
        "status": _opcoes(StatusDemanda.choices),
        "areas": _opcoes(AreaDemanda.choices),
        "colunas": list(COLUNAS_DAS_DEMANDAS),
        "status_versao": _opcoes(StatusVersao.choices),
        "pessoas": [_pessoa(p) for p in _equipe()],
        "empresas": [{"id": e.pk, "nome": e.nome_exibicao} for e in _empresas()],
        "versoes": [
            {"id": v.pk, "numero": v.numero}
            for v in _em_ordem(VersaoDoApp.objects.filter(status__in=VERSOES_QUE_RECEBEM))
        ],
        "proximo_codigo": proximo_codigo(),
        "prefixos_da_branch": PREFIXO_DA_BRANCH,
    }


def _totais(demandas: list[Demanda]) -> dict[str, int]:
    validas = [d for d in demandas if d.status != StatusDemanda.CANCELADA]
    entregues = [d for d in validas if d.status == StatusDemanda.ENTREGUE]
    return {
        "demandas": len(validas),
        "entregues": len(entregues),
        "pontos": sum(d.pontos or 0 for d in validas),
        "pontos_entregues": sum(d.pontos or 0 for d in entregues),
    }


def _em_ordem(versoes: Any, *, decrescente: bool = False) -> list[VersaoDoApp]:
    return sorted(versoes, key=lambda v: v.ordem, reverse=decrescente)


def _acoes_da_versao(item: VersaoDoApp, ha_em_desenvolvimento: bool) -> dict[str, bool]:
    return {
        "iniciar": item.status == StatusVersao.PLANEJADA and not ha_em_desenvolvimento,
        "lancar": item.status == StatusVersao.EM_DESENVOLVIMENTO,
        "cancelar": item.status == StatusVersao.PLANEJADA,
        "editar": item.status in VERSOES_QUE_RECEBEM,
    }


def _ler_versoes(versoes: list[VersaoDoApp], demandas: list[Demanda]) -> list[dict[str, Any]]:
    por_versao: dict[int | None, list[Demanda]] = {}
    for d in demandas:
        por_versao.setdefault(d.versao_id, []).append(d)
    ha_em_desenvolvimento = VersaoDoApp.objects.filter(
        status=StatusVersao.EM_DESENVOLVIMENTO
    ).exists()
    return [
        {
            "id": v.pk,
            "numero": v.numero,
            "objetivo": v.objetivo,
            "previsao": v.previsao,
            "lancada_em": v.lancada_em,
            "status": v.status,
            "totais": _totais(por_versao.get(v.pk, [])),
            "acoes": _acoes_da_versao(v, ha_em_desenvolvimento),
        }
        for v in versoes
    ]


def _criterios_feitos(d: Demanda) -> dict[str, int]:
    return {"total": len(d.criterios), "feitos": sum(1 for c in d.criterios if c.get("feito"))}


def ler_resumo(d: Demanda, commits: int = 0, imagens: int = 0) -> dict[str, Any]:
    """A demanda no quadro (cartão e linha da lista)."""
    return {
        "id": d.pk,
        "codigo": d.codigo,
        "titulo": d.titulo,
        "tipo": d.tipo,
        "prioridade": d.prioridade,
        "status": d.status,
        "area": d.area,
        "prazo": d.prazo,
        "pontos": d.pontos,
        "versao_id": d.versao_id,
        "responsavel": _pessoa(d.responsavel),
        "empresa": {"id": d.empresa_id, "nome": d.empresa.nome_exibicao} if d.empresa else None,
        "criterios": _criterios_feitos(d),
        "git": {"branch": d.git_branch, "pr_numero": d.pr_numero, "pr_estado": d.pr_estado},
        "commits": commits,
        "imagens": imagens,
        "atualizado_em": d.atualizado_em,
    }


def _versoes_do_quadro() -> list[VersaoDoApp]:
    """A em desenvolvimento, as planejadas (da menor para a maior) e as últimas lançadas."""
    abertas = _em_ordem(VersaoDoApp.objects.filter(status__in=VERSOES_QUE_RECEBEM))
    abertas.sort(key=lambda v: v.status != StatusVersao.EM_DESENVOLVIMENTO)
    lancadas = _em_ordem(VersaoDoApp.objects.filter(status=StatusVersao.LANCADA), decrescente=True)[
        :VERSOES_LANCADAS_NO_QUADRO
    ]
    return abertas + lancadas


def ler_quadro(*, com_canceladas: bool = False) -> dict[str, Any]:
    """`GET demandas/`: versões (a em desenvolvimento, as planejadas, as últimas lançadas),
    backlog, demandas por prioridade e número, e os rótulos."""
    versoes = _versoes_do_quadro()
    filtro = (
        Demanda.objects.select_related("responsavel", "empresa")
        .annotate(
            qtd_commits=Count("commits", distinct=True),
            qtd_imagens=Count("imagens", filter=Q(imagens__ativo=True), distinct=True),
        )
        .filter(Q(versao_id__in=[v.pk for v in versoes]) | Q(versao__isnull=True))
    )
    if not com_canceladas:
        filtro = filtro.exclude(status=StatusDemanda.CANCELADA)
    demandas = list(filtro.order_by(_PESO_DA_PRIORIDADE, "numero"))
    from .demandas_git import estado_do_git

    return {
        "versoes": _ler_versoes(versoes, demandas),
        "backlog": _totais([d for d in demandas if d.versao_id is None]),
        "demandas": [ler_resumo(d, d.qtd_commits, d.qtd_imagens) for d in demandas],
        "opcoes": opcoes(),
        "git": estado_do_git(),
    }


def ler_todas_as_versoes() -> list[dict[str, Any]]:
    """A tela de configuração: todas, da maior para a menor, com os totais de cada uma."""
    versoes = _em_ordem(VersaoDoApp.objects.all(), decrescente=True)
    demandas = list(
        Demanda.objects.filter(versao__isnull=False).only("versao_id", "status", "pontos")
    )
    return _ler_versoes(versoes, demandas)


def ler_demanda(d: Demanda, quem_ve: Any) -> dict[str, Any]:
    """`GET demandas/{codigo}/`: a página da demanda, com comentários e o painel Git."""
    from .demandas_git import git_da_demanda

    comentarios = d.comentarios.select_related("autor").order_by("criado_em")
    imagens = list(
        ImagemDaDemanda.ativos.filter(demanda=d).select_related("enviada_por").order_by("pk")
    )
    return {
        **ler_resumo(d, d.commits.count(), len(imagens)),
        "imagens_de_referencia": [ler_imagem(i) for i in imagens],
        "detalhes": d.detalhes,
        "criterios": d.criterios,
        "criterios_feitos": _criterios_feitos(d),
        "criado_por": _pessoa(d.criado_por),
        "criado_em": d.criado_em,
        "entregue_em": d.entregue_em,
        "versao": {"id": d.versao_id, "numero": d.versao.numero} if d.versao else None,
        "comentarios": [
            {"id": c.pk, "autor": _pessoa(c.autor), "texto": c.texto, "criado_em": c.criado_em}
            for c in comentarios
        ],
        "git_detalhe": git_da_demanda(d, quem_ve),
        "branch_sugerida": branch_sugerida(d.tipo, d.codigo, d.titulo),
    }


def contar_em_andamento() -> int:
    """Contador do menu: demandas em andamento ou em revisão."""
    return Demanda.objects.filter(status__in=("em_andamento", "em_revisao")).count()


# --- Textos da auditoria (AUD-01, AUD-02, PLT-27) ---

_STATUS = dict(StatusDemanda.choices)


def _texto(frase: str) -> Any:
    def montar(evento: Any, _apoio: dict[str, Any]) -> Texto:
        return Texto(frase.format(codigo=evento.objeto_codigo or "").strip())

    return montar


def _mover(evento: Any, _apoio: dict[str, Any]) -> Texto:
    para = str(_STATUS.get((evento.depois or {}).get("status", ""), "outra coluna"))
    detalhe = f"automático: {evento.motivo}" if evento.motivo else ""
    return Texto(f"Moveu a demanda {evento.objeto_codigo} para {para}", detalhe)


def _da_versao(verbo: str) -> Any:
    def montar(evento: Any, _apoio: dict[str, Any]) -> Texto:
        return Texto(f"{verbo} a versão {evento.objeto_codigo or ''} do app".replace("  ", " "))

    return montar


FORMATADORES = {
    "demanda.criar": _texto("Criou a demanda {codigo}"),
    "demanda.editar": _texto("Editou a demanda {codigo}"),
    "demanda.mover": _mover,
    "demanda.comentar": _texto("Comentou na demanda {codigo}"),
    "demanda.anexar_imagem": _texto("Anexou uma imagem à demanda {codigo}"),
    "demanda.tirar_imagem": _texto("Tirou uma imagem da demanda {codigo}"),
    "demanda.voltar_ao_backlog": _texto("A demanda {codigo} voltou ao backlog"),
    "versao_app.criar": _da_versao("Criou"),
    "versao_app.editar": _da_versao("Editou"),
    "versao_app.iniciar": _da_versao("Começou"),
    "versao_app.lancar": _da_versao("Lançou"),
    "versao_app.cancelar": _da_versao("Cancelou"),
    "demandas.configurar_github": lambda _e, _a: Texto("Mudou a ligação das demandas com o GitHub"),
}


def registrar() -> None:
    from comum.auditoria import registrar_formatador

    for acao, funcao in FORMATADORES.items():
        registrar_formatador(acao, funcao)
