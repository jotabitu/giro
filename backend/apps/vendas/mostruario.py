"""Mostruário "Veículos à venda" (`VEN-20` a `VEN-23`; ADR 0044, itens 6 e 7; T-418).

A API monta tudo: os cartões, os textos, a faixa da vitrine e as ações de cada cartão, conforme
o perfil, o plano e o modo suporte. A leitura nunca grava marca de veículo (sem linha de
`VeiculoNaVitrine` = fora do site e sem destaque). Nunca sai valor de compra, custo, margem nem
FIPE: a lista de campos é fechada aqui e no serializer.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.db.models import QuerySet
from rest_framework import status

from apps.veiculos import selectors as veiculos_selectors
from apps.veiculos.models import ORDEM_DO_MOSTRUARIO, Q_NO_MOSTRUARIO, FotoVeiculo, Veiculo
from apps.veiculos.services import formatar_km
from comum import arquivos, relogio
from comum.autenticacao import SUPORTE_SO_LEITURA, suporte_so_ver
from comum.empresa import tem_recurso
from comum.erros import ErroDeNegocio, NaoEncontrado
from comum.permissoes import filiais_permitidas

from . import selectors, vitrine
from .models import ConfiguracaoVitrine, VeiculoNaVitrine

GESTAO = frozenset({"administrador", "gerente"})
# VEN-20 (T-543): sem o "Coloque um veículo à venda", o vazio é um só para todos os perfis.
TEXTO_TOPO = (
    "Entram aqui os veículos livres com valor de venda. Mostre ao cliente, mande o link ou o PDF."
)
VAZIO = "Nenhum veículo com valor de venda livre agora."
VAZIO_GESTAO = VAZIO
SUPORTE_NAO_GERA_LINK = "No modo suporte você não gera link para o cliente."
OUTRA_FILIAL = "Este veículo é de outra filial."
CONTATOS_DIAS = 7
# Teto do PDF de vários (VEN-21, leitura do produto de 01 dez 2026, revisão de segurança S1): o
# PDF é gerado na hora, sem fila. O link de vários não tem esse teto.
PDF_MAXIMO = 24
PDF_ACIMA_DO_MAXIMO = f"Escolha até {PDF_MAXIMO} veículos para o PDF."


class AcimaDoTetoDoPdf(ErroDeNegocio):
    """O PDF de vários passou do teto (`VEN-21`). HTTP 400, com a mensagem da regra."""

    status_http = status.HTTP_400_BAD_REQUEST


@dataclass(frozen=True)
class Contexto:
    """O que muda os cartões: quem lê, o plano e o estado da vitrine."""

    usuario: Any
    com_vitrine: bool  # o recurso `vitrine` no plano (VEN-23)
    controla: bool  # administrador e gerente (VEN-22)
    no_ar: bool
    host: str
    permitidas: frozenset[int]
    suporte: bool
    so_ver: bool


def contexto(usuario: Any, configuracao: ConfiguracaoVitrine | None = None) -> Contexto:
    com_vitrine = tem_recurso(selectors.RECURSO_VITRINE)
    controla = getattr(usuario, "perfil", "") in GESTAO
    return Contexto(
        usuario=usuario,
        com_vitrine=com_vitrine,
        controla=controla,
        no_ar=com_vitrine and selectors.vitrine_no_ar(configuracao),
        host=vitrine.host() if com_vitrine else "",
        permitidas=frozenset(filiais_permitidas(usuario)),
        suporte=bool(getattr(usuario, "e_suporte", False)),
        so_ver=suporte_so_ver(usuario),
    )


# --- Os veículos ---


def no_mostruario(filiais: Iterable[int]) -> QuerySet[Veiculo]:
    """`VEN-20` (T-543): os vendáveis com valor de venda das filiais, por marca, modelo e placa."""
    return (
        Veiculo.objects.filter(Q_NO_MOSTRUARIO, filial_id__in=list(filiais))
        .select_related("filial")
        .order_by(*ORDEM_DO_MOSTRUARIO)
    )


def conferir_teto_do_pdf(ids: list[int]) -> None:
    """Com mais de 24 veículos (contados sem repetir), 400 `VEN-21` antes de ler qualquer um."""
    if len(dict.fromkeys(ids)) > PDF_MAXIMO:
        raise AcimaDoTetoDoPdf("VEN-21", PDF_ACIMA_DO_MAXIMO, {"maximo": PDF_MAXIMO})


def escolhidos(filiais: Iterable[int], ids: list[int]) -> list[Veiculo]:
    """Os veículos pedidos, na ordem pedida e sem repetir. Algum fora do escopo de filial ou que
    não está no mostruário: 404, para a tela recarregar o mostruário (ADR 0044, item 8)."""
    unicos = list(dict.fromkeys(ids))
    achados = {v.pk: v for v in no_mostruario(filiais).filter(pk__in=unicos)}
    if len(achados) != len(unicos):
        raise NaoEncontrado("nao_encontrado", "Veículo não encontrado no mostruário.")
    return [achados[pk] for pk in unicos]


def _linhas(veiculos: list[Veiculo]) -> dict[int, VeiculoNaVitrine]:
    return {
        linha.veiculo_id: linha
        for linha in VeiculoNaVitrine.objects.filter(veiculo_id__in=[v.pk for v in veiculos])
    }


# --- O cartão ---


def _capa(foto: FotoVeiculo | None, com_link: bool) -> dict[str, Any] | None:
    if foto is None:
        return None
    url = arquivos.url_assinada(foto.arquivo.name).url if com_link else None
    return {"url": url, "largura": None, "altura": None}


def _enviar_link(veiculo: Veiculo, linha: VeiculoNaVitrine | None, ctx: Contexto) -> dict[str, Any]:
    motivo: str | None = None
    if ctx.suporte:
        motivo = SUPORTE_NAO_GERA_LINK
    elif not ctx.no_ar:
        motivo = vitrine.FORA_DO_AR[1]
    elif linha is None or not linha.no_site:
        motivo = vitrine.VEICULO_FORA_DO_SITE
    if motivo is not None or linha is None:
        return {"permitido": False, "motivo": motivo, "link": None}
    linha.veiculo = veiculo
    return {"permitido": True, "motivo": None, "link": vitrine.link_do_veiculo(linha, ctx.host)}


def _controle(veiculo: Veiculo, ctx: Contexto, sem_capa: str | None = None) -> dict[str, Any]:
    if ctx.so_ver:
        return {"permitido": False, "motivo": SUPORTE_SO_LEITURA[1]}
    if veiculo.filial_id not in ctx.permitidas:
        return {"permitido": False, "motivo": OUTRA_FILIAL}
    if sem_capa:
        return {"permitido": False, "motivo": sem_capa}
    return {"permitido": True, "motivo": None}


def cartao(
    veiculo: Veiculo,
    linha: VeiculoNaVitrine | None,
    capa: FotoVeiculo | None,
    ctx: Contexto,
) -> dict[str, Any]:
    """Um cartão do mostruário, com lista fechada de campos (`VEN-20`)."""
    dados: dict[str, Any] = {
        "id": veiculo.pk,
        "marca_modelo": f"{veiculo.marca} {veiculo.modelo}".strip(),
        "placa": vitrine.placa(veiculo),
        "ano_modelo": veiculo.ano_modelo,
        "km_atual": veiculo.km_atual,
        "km_texto": f"{formatar_km(veiculo.km_atual)} km",
        "valor_venda_centavos": veiculo.valor_venda_centavos,
        "capa": _capa(capa, com_link=not ctx.so_ver),
    }
    acoes: dict[str, Any] = {"mostrar_ao_cliente": True, "pdf": True}
    if ctx.com_vitrine:
        no_site = bool(linha and linha.no_site)
        if ctx.controla:
            dados["vitrine"] = {"no_site": no_site, "destaque": bool(linha and linha.destaque)}
        else:
            dados["vitrine"] = {"no_site": no_site}
        acoes["enviar_link"] = _enviar_link(veiculo, linha, ctx)
        if ctx.controla:
            acoes["no_site"] = _controle(veiculo, ctx)
            acoes["destacar"] = _controle(
                veiculo, ctx, None if capa is not None else vitrine.SEM_CAPA[1]
            )
    dados["acoes"] = acoes
    return dados


def um_cartao(veiculo: Veiculo, usuario: Any) -> dict[str, Any]:
    ctx = contexto(usuario)
    linha = VeiculoNaVitrine.objects.filter(veiculo_id=veiculo.pk).first()
    capa = veiculos_selectors.capas([veiculo.pk]).get(veiculo.pk)
    return cartao(veiculo, linha, capa, ctx)


# --- A faixa (VEN-22) ---


def _plural(n: int, um: str, varios: str) -> str:
    return um if n == 1 else varios


def texto_da_faixa(aparecem: int, total: int, contatos: int) -> str:
    """ "2 de 12 veículos do mostruário aparecem no site · 0 contatos nos últimos 7 dias"
    (VEN-21, CA-543-24)."""
    veiculos = _plural(total, "veículo do mostruário", "veículos do mostruário")
    verbo = _plural(aparecem, "aparece", "aparecem")
    contato = _plural(contatos, "contato", "contatos")
    return (
        f"{aparecem} de {total} {veiculos} {verbo} no site · "
        f"{contatos} {contato} nos últimos {CONTATOS_DIAS} dias"
    )


def faixa(ctx: Contexto, aparecem: int, total: int) -> dict[str, Any]:
    configuracao = selectors.configuracao_vitrine()
    contatos = selectors.contatos_da_vitrine(relogio.agora() - timedelta(days=CONTATOS_DIAS))
    publicada = configuracao.publicada
    # A chave mostra o que está gravado; o título, se o site abre de fato (com a empresa
    # suspensa, "Vitrine fora do ar"; ADR 0045, item 3).
    aberta = selectors.vitrine_aberta(configuracao)
    return {
        "publicada": publicada,
        "titulo_faixa": "Vitrine publicada" if aberta else "Vitrine fora do ar",
        "endereco": vitrine.endereco_da_vitrine(ctx.host),
        "url": vitrine.url_da_vitrine(ctx.host),
        "aparecem": aparecem,
        "total": total,
        "contatos_7_dias": contatos,
        "texto": texto_da_faixa(aparecem, total, contatos),
        "acoes": {"publicar": not ctx.so_ver, "configurar": not ctx.so_ver},
    }


def faixa_das_filiais(usuario: Any, filiais: Iterable[int]) -> dict[str, Any]:
    """A faixa sozinha (resposta da chave "Site publicado")."""
    veiculos = list(no_mostruario(filiais))
    linhas = _linhas(veiculos)
    aparecem = sum(1 for v in veiculos if (linha := linhas.get(v.pk)) and linha.no_site)
    return faixa(contexto(usuario), aparecem, len(veiculos))


# --- O mostruário inteiro ---


def montar(usuario: Any, filiais: Iterable[int]) -> dict[str, Any]:
    """`GET /api/vendas/mostruario/`: os cartões das filiais pedidas e, para administrador e
    gerente com o recurso, a faixa."""
    ctx = contexto(usuario)
    veiculos = list(no_mostruario(filiais))
    linhas = _linhas(veiculos) if ctx.com_vitrine else {}
    capas = veiculos_selectors.capas(v.pk for v in veiculos)
    cartoes = [cartao(v, linhas.get(v.pk), capas.get(v.pk), ctx) for v in veiculos]
    vazio = None
    if not veiculos:
        vazio = VAZIO_GESTAO if ctx.controla else VAZIO
    dados: dict[str, Any] = {
        "texto_topo": TEXTO_TOPO,
        "vazio": vazio,
        "veiculos": cartoes,
        "pdf_de_varios": {"maximo": PDF_MAXIMO, "motivo_acima": PDF_ACIMA_DO_MAXIMO},
    }
    if ctx.com_vitrine and ctx.controla:
        aparecem = sum(1 for linha in linhas.values() if linha.no_site)
        dados["vitrine"] = faixa(ctx, aparecem, len(veiculos))
    return dados
