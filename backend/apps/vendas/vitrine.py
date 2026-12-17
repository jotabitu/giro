"""Controles da vitrine e links públicos (`VEN-21`, `VEN-22`; ADR 0044, itens 3 a 5 e 11; T-418).

Todo o que muda a vitrine passa por aqui, com a auditoria (`AUD-01`) e a trava da linha do
veículo (`veiculos.services.travar`). Quem pode e o plano são conferidos na view; aqui só as
regras do veículo e da configuração. O site público que lê estes dados está em
`vitrine_publica` (T-483).
"""

import re
import secrets
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from django.db import transaction

from apps.contratos.selectors import marca_e_host
from apps.filiais import services as filiais_services
from apps.filiais.models import Filial
from apps.veiculos import fotos as veiculos_fotos
from apps.veiculos import selectors as veiculos_selectors
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import VENDAVEIS, Veiculo
from comum import enderecos, relogio
from comum.auditoria import (
    ATOR_SISTEMA,
    Categoria,
    TipoAtor,
    ator_atual,
    registrar_evento,
    usar_ator,
)
from comum.documentos import placa_com_hifen, so_digitos
from comum.erros import Conflito, ErroDeValidacao, NaoEncontrado

from . import selectors
from .models import (
    ALFABETO_DO_CODIGO,
    TAMANHO_CODIGO_SELECAO,
    TAMANHO_CODIGO_VEICULO,
    WHATSAPP_VALIDO,
    ConfiguracaoVitrine,
    ItemSelecaoVitrine,
    SelecaoVitrine,
    VeiculoNaVitrine,
)

SEM_CAPA = ("VEN-22", "Envie uma foto do veículo antes de colocá-lo no site.")
SEM_VALOR_DE_VENDA = ("VEN-22", "Informe o valor de venda do veículo antes de colocá-lo no site.")
PUBLICAR_INCOMPLETA = ("VEN-22", "Preencha o título e o WhatsApp da vitrine antes de publicar.")
FORA_DO_AR = ("VEN-21", "A vitrine está fora do ar.")
NENHUM_NO_SITE = ("VEN-21", "Nenhum dos escolhidos está no site.")
VEICULO_FORA_DO_SITE = "Este veículo não está no site."
NAO_ESTA_NO_MOSTRUARIO = NaoEncontrado("nao_encontrado", "Veículo não encontrado no mostruário.")
LIMITES_DOS_TEXTOS = {"etiqueta": 40, "titulo": 80, "texto_apoio": 200}
CAMPOS_DA_CONFIGURACAO = (
    "etiqueta",
    "titulo",
    "texto_apoio",
    "mostrar_km_revisoes",
    "whatsapp",
    "filial_exibida_id",
)


# --- Código público e endereços (ADR 0044, item 3) ---


def novo_codigo(tamanho: int, existe: Callable[[str], bool]) -> str:
    """Código aleatório do alfabeto sem caracteres que se confundem; nova tentativa na colisão."""
    while True:
        codigo = "".join(secrets.choice(ALFABETO_DO_CODIGO) for _ in range(tamanho))
        if not existe(codigo):
            return codigo


def slug(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")


def prefixo(veiculo: Veiculo) -> str:
    """`honda-biz-125-2023`: enfeite do endereço; só o código no fim identifica o veículo."""
    return slug(f"{veiculo.marca} {veiculo.modelo} {veiculo.ano_modelo}")


def host() -> str:
    return marca_e_host()[1]


def endereco_da_vitrine(host_da_empresa: str | None = None) -> str:
    """O endereço que a faixa mostra, sem o esquema: `motorapida.girolocadoras.com.br/vitrine`."""
    return f"{host_da_empresa or host()}/vitrine"


def url_da_vitrine(host_da_empresa: str | None = None) -> str:
    return enderecos.link(host_da_empresa or host(), "/vitrine")


def link_do_veiculo(linha: VeiculoNaVitrine, host_da_empresa: str | None = None) -> str:
    """`https://<host>/vitrine/<marca>-<modelo>-<ano>-<código>` (ADR 0044, item 3)."""
    caminho = f"/vitrine/{prefixo(linha.veiculo)}-{linha.codigo}"
    return enderecos.link(host_da_empresa or host(), caminho)


def link_da_selecao(selecao: SelecaoVitrine, host_da_empresa: str | None = None) -> str:
    return enderecos.link(host_da_empresa or host(), f"/vitrine/selecao/{selecao.codigo}")


# --- Apoio ---


def _quem() -> int | None:
    ator = ator_atual()
    return ator.id if ator.tipo == TipoAtor.USUARIO else None


def placa(veiculo: Veiculo) -> str:
    return placa_com_hifen(veiculo.placa)


def _travar_vendavel(veiculo: Veiculo) -> Veiculo:
    """`VEN-01`, `VEN-22` (T-543): o veículo vendável agora; senão 404, como fora do mostruário."""
    travado = veiculos_services.travar(veiculo)
    if travado.status not in VENDAVEIS:
        raise NAO_ESTA_NO_MOSTRUARIO
    return travado


def _exigir_valor_de_venda(veiculo: Veiculo) -> None:
    if not veiculo.valor_venda_centavos:
        raise Conflito(*SEM_VALOR_DE_VENDA)


def _linha(veiculo: Veiculo) -> VeiculoNaVitrine:
    """A linha do veículo, criada desligada na primeira vez (com o veículo travado)."""
    linha = VeiculoNaVitrine.objects.select_for_update().filter(veiculo_id=veiculo.pk).first()
    if linha is None:
        codigo = novo_codigo(
            TAMANHO_CODIGO_VEICULO, lambda c: VeiculoNaVitrine.objects.filter(codigo=c).exists()
        )
        linha = VeiculoNaVitrine.objects.create(veiculo=veiculo, codigo=codigo)
    linha.veiculo = veiculo
    return linha


def _exigir_capa(veiculo: Veiculo) -> None:
    if veiculos_selectors.capa(veiculo) is None:
        raise Conflito(*SEM_CAPA)


def _gravar(linha: VeiculoNaVitrine, **campos: bool) -> None:
    for campo, valor in campos.items():
        setattr(linha, campo, valor)
    linha.alterado_em = relogio.agora()
    linha.alterado_por_id = _quem()
    linha.save(update_fields=[*campos, "alterado_em", "alterado_por", "atualizado_em"])


def _evento(
    acao: str,
    linha: VeiculoNaVitrine,
    antes: dict[str, Any],
    depois: dict[str, Any],
    motivo: str = "",
) -> None:
    registrar_evento(
        acao,
        Categoria.OPERACAO,
        objeto=linha,
        antes=antes,
        depois=depois,
        motivo=motivo,
        regra="VEN-22",
        filial_id=linha.veiculo.filial_id,
        codigo=placa(linha.veiculo),
    )


# --- "No site" e "Destacar" (VEN-22) ---


def ligar_no_site(veiculo: Veiculo, ligar: bool) -> VeiculoNaVitrine | None:
    """Liga ou desliga o veículo no site. Ligar pede a capa (409 `VEN-22`). Desligar o destacado
    tira o destaque junto, num evento só. O estado que já está: nada muda, sem evento."""
    with transaction.atomic():
        travado = _travar_vendavel(veiculo)
        atual = VeiculoNaVitrine.objects.select_for_update().filter(veiculo_id=travado.pk).first()
        if (atual.no_site if atual else False) == ligar:
            return atual
        if ligar:
            _exigir_capa(travado)
            _exigir_valor_de_venda(travado)
        linha = atual if atual is not None else _linha(travado)
        linha.veiculo = travado
        antes = {"no_site": linha.no_site, "destaque": linha.destaque}
        if ligar:
            _gravar(linha, no_site=True)
            _evento("vitrine.colocar_no_site", linha, antes, {"no_site": True})
            veiculos_fotos.agendar_as_que_faltam(travado.pk)  # ADR 0045, item 8
        else:
            _gravar(linha, no_site=False, destaque=False)
            _evento(
                "vitrine.tirar_do_site",
                linha,
                antes,
                {"no_site": False, "destaque": False, "tirou_destaque": antes["destaque"]},
            )
        return linha


def destacar(veiculo: Veiculo) -> VeiculoNaVitrine:
    """Um destaque por vez na empresa: o anterior (de qualquer filial) sai, e o novo entra no site
    se estava fora. Pede a capa. O que já é destaque: nada muda, sem evento."""
    with transaction.atomic():
        travado = _travar_vendavel(veiculo)
        linha = _linha(travado)
        if linha.destaque:
            return linha
        _exigir_capa(travado)
        _exigir_valor_de_venda(travado)
        anterior = (
            VeiculoNaVitrine.objects.select_for_update()
            .select_related("veiculo")
            .filter(destaque=True)
            .first()
        )
        no_lugar_de = ""
        if anterior is not None:
            no_lugar_de = placa(anterior.veiculo)
            _gravar(anterior, destaque=False)
        antes = {"no_site": linha.no_site, "destaque": False}
        ligou = not linha.no_site
        _gravar(linha, no_site=True, destaque=True)
        _evento(
            "vitrine.destacar",
            linha,
            antes,
            {"no_site": True, "destaque": True, "no_lugar_de": no_lugar_de, "ligou_no_site": ligou},
        )
        veiculos_fotos.agendar_as_que_faltam(travado.pk)  # ADR 0045, item 8
        return linha


def tirar_da_vitrine_ao_sair(veiculo_id: int, para: str) -> None:
    """O veículo vendido ou baixado (`VEN-22`, T-543 · 7) perde o "No site" e o destaque de vez,
    em nome do Sistema, em qualquer plano (ADR 0044, itens 4 e 7). O que só deixou de ser
    vendável (alugado, reservado) guarda os dois, e o site o esconde até ele voltar.
    Sem linha ou já desligado, nada."""
    linha = (
        VeiculoNaVitrine.objects.select_for_update()
        .select_related("veiculo")
        .filter(veiculo_id=veiculo_id)
        .first()
    )
    if linha is None or not (linha.no_site or linha.destaque):
        return
    with usar_ator(ATOR_SISTEMA):
        antes = {"no_site": linha.no_site, "destaque": linha.destaque}
        _gravar(linha, no_site=False, destaque=False)
        _evento(
            "vitrine.saiu_do_site",
            linha,
            antes,
            {"no_site": False, "destaque": False, "status": para},
        )


# --- Chave do site e configuração (VEN-22) ---


def _completa(configuracao: ConfiguracaoVitrine) -> bool:
    return bool(configuracao.titulo.strip() and configuracao.whatsapp)


def publicar(ligar: bool) -> ConfiguracaoVitrine:
    """A chave "Site publicado". Ligar pede o título e o WhatsApp (409 `VEN-22`). Desligar não
    mexe nos "No site" nem no destaque. O mesmo estado: nada muda, sem evento."""
    with transaction.atomic():
        selectors.configuracao_vitrine()
        configuracao = ConfiguracaoVitrine.objects.select_for_update().get(pk=1)
        if configuracao.publicada == ligar:
            return configuracao
        if ligar and not _completa(configuracao):
            raise Conflito(*PUBLICAR_INCOMPLETA)
        configuracao.publicada = ligar
        configuracao.alterada_em = relogio.agora()
        configuracao.alterada_por_id = _quem()
        configuracao.save(update_fields=["publicada", "alterada_em", "alterada_por"])
        registrar_evento(
            "vitrine.ligar" if ligar else "vitrine.desligar",
            Categoria.CONFIGURACOES,
            objeto=configuracao,
            antes={"publicada": not ligar},
            depois={"publicada": ligar},
            regra="VEN-22",
        )
        return configuracao


def validar(dados: dict[str, Any]) -> dict[str, Any]:
    """Os campos do `PATCH`, limpos, com as mensagens no campo (`VEN-22`). O WhatsApp chega com
    ou sem máscara e fica só com os dígitos."""
    erros: dict[str, list[str]] = {}
    limpos: dict[str, Any] = {}
    for campo, limite in LIMITES_DOS_TEXTOS.items():
        if campo in dados:
            valor = str(dados[campo] or "").strip()
            if len(valor) > limite:
                erros[campo] = [f"Use até {limite} caracteres."]
            limpos[campo] = valor
    if "mostrar_km_revisoes" in dados:
        limpos["mostrar_km_revisoes"] = bool(dados["mostrar_km_revisoes"])
    if "whatsapp" in dados:
        digitos = so_digitos(str(dados["whatsapp"] or ""))
        if digitos and not re.match(WHATSAPP_VALIDO, digitos):
            erros["whatsapp"] = ["Informe o WhatsApp com DDD e 9 dígitos."]
        limpos["whatsapp"] = digitos
    if "filial_exibida" in dados:
        pedida = dados["filial_exibida"]
        filial = (
            Filial.objects.filter(pk=pedida, ativo=True).first()
            if isinstance(pedida, int) and not isinstance(pedida, bool)
            else None
        )
        if filial is None:
            erros["filial_exibida"] = ["Escolha uma filial ativa."]
        else:
            limpos["filial_exibida_id"] = filial.pk
    if erros:
        raise ErroDeValidacao(erros)
    return limpos


def configurar(dados: dict[str, Any]) -> ConfiguracaoVitrine:
    """Grava os textos, o WhatsApp e a filial exibida, com um evento que leva cada campo alterado,
    antes e depois. Não liga nem desliga a vitrine. Apagar o título ou o WhatsApp com ela
    publicada: 409 `VEN-22`."""
    limpos = validar(dados)
    with transaction.atomic():
        # FIL-07: relê a filial travada, à espera de uma exclusão ao mesmo tempo.
        if (
            "filial_exibida_id" in limpos
            and not filiais_services.travar_para_gravar(limpos["filial_exibida_id"]).ativo
        ):
            raise ErroDeValidacao({"filial_exibida": ["Escolha uma filial ativa."]})
        selectors.configuracao_vitrine()
        configuracao = ConfiguracaoVitrine.objects.select_for_update().get(pk=1)
        antes = {c: getattr(configuracao, c) for c in CAMPOS_DA_CONFIGURACAO}
        for campo, valor in limpos.items():
            setattr(configuracao, campo, valor)
        if configuracao.publicada and not _completa(configuracao):
            raise Conflito(*PUBLICAR_INCOMPLETA)
        depois = {c: getattr(configuracao, c) for c in CAMPOS_DA_CONFIGURACAO}
        mudados = [c for c in CAMPOS_DA_CONFIGURACAO if antes[c] != depois[c]]
        if not mudados:
            return configuracao
        configuracao.alterada_em = relogio.agora()
        configuracao.alterada_por_id = _quem()
        configuracao.save()
        registrar_evento(
            "vitrine.configurar",
            Categoria.CONFIGURACOES,
            objeto=configuracao,
            antes={c: antes[c] for c in mudados},
            depois={c: depois[c] for c in mudados},
            regra="VEN-22",
        )
        return configuracao


# --- Seleção de vários (VEN-21) ---


@dataclass(frozen=True)
class SelecaoCriada:
    selecao: SelecaoVitrine
    levados: int
    fora: int


def _plural(n: int, um: str, varios: str) -> str:
    return um if n == 1 else varios


def mensagem_da_selecao(levados: int, fora: int) -> str:
    """ "Link copiado com 2 veículos. 1 escolhido não está no site e ficou fora." (`VEN-21`)."""
    texto = f"Link copiado com {levados} {_plural(levados, 'veículo', 'veículos')}."
    if fora:
        texto += " " + _plural(
            fora,
            "1 escolhido não está no site e ficou fora.",
            f"{fora} escolhidos não estão no site e ficaram fora.",
        )
    return texto


def criar_selecao(veiculos: Iterable[Veiculo], por: Any) -> SelecaoCriada:
    """A página de vários com os escolhidos que estão no site, na ordem pedida. Vitrine fora do
    ar ou nenhum no site: 409 `VEN-21`. Sem evento de auditoria: a linha guarda quem e quando."""
    escolhidos = list(veiculos)
    if not selectors.vitrine_no_ar():
        raise Conflito(*FORA_DO_AR)
    linhas = {
        linha.veiculo_id: linha
        for linha in VeiculoNaVitrine.objects.filter(
            veiculo_id__in=[v.pk for v in escolhidos], no_site=True
        )
    }
    levados = [linhas[v.pk] for v in escolhidos if v.pk in linhas]
    if not levados:
        raise Conflito(*NENHUM_NO_SITE)
    with transaction.atomic():
        selecao = SelecaoVitrine.objects.create(
            codigo=novo_codigo(
                TAMANHO_CODIGO_SELECAO,
                lambda c: SelecaoVitrine.objects.filter(codigo=c).exists(),
            ),
            criada_por=por,
            criada_em=relogio.agora(),
        )
        ItemSelecaoVitrine.objects.bulk_create(
            ItemSelecaoVitrine(selecao=selecao, veiculo=linha, ordem=ordem)
            for ordem, linha in enumerate(levados, start=1)
        )
    return SelecaoCriada(selecao, len(levados), len(escolhidos) - len(levados))
