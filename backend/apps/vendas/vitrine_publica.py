"""O site público da vitrine, sem login (T-483; `VEN-24` a `VEN-28`; ADR 0045; contrato em
`docs/api/vitrine.md`).

- **Quando abre** (`VEN-24`): `selectors.vitrine_aberta()`, o Completo, a empresa operando e a
  chave "Site publicado".
- **Uma "não encontrada" só** (ADR 0045, item 4): o resolvedor faz sempre as mesmas consultas, na
  mesma ordem, e só depois decide; todo caso que não abre levanta `NaoEncontradaNaVitrine`, que a
  view responde com o mesmo corpo e os mesmos cabeçalhos.
- **Lista fechada** (`VEN-25`, "Nunca saem"): os dicionários montados aqui têm só os campos do
  contrato; nada de `id`, placa inteira, chassi, Renavam, compra, custo, margem, FIPE, dias em
  estoque, filial do veículo ou dado de cliente.
- **Número de consultas fixo**: os veículos, as fotos e as revisões de todos, uma consulta cada.
- **Contato** (`VEN-27`, `VEN-28`, ADR 0045, item 9): `receber_contato`, na ordem da ADR.
"""

import hashlib
import re
import secrets
import time
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from urllib.parse import quote

from django.core import signing
from django.core.cache import cache
from django.db import transaction
from django.db.models import QuerySet

from apps.clientes import selectors as clientes_selectors
from apps.clientes import services as clientes_services
from apps.empresas import selectors as empresas_selectors
from apps.filiais.calendario import resumo_do_horario
from apps.filiais.models import Filial
from apps.manutencao import selectors as manutencao_selectors
from apps.veiculos import selectors as veiculos_selectors
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import (
    ORDEM_DO_MOSTRUARIO,
    Q_NO_MOSTRUARIO,
    FotoVeiculo,
    TipoVeiculo,
    Veiculo,
    no_mostruario,
)
from apps.veiculos.services import formatar_km
from comum import arquivos, enderecos
from comum.conexao import conexao, schema_atual
from comum.dinheiro import formatar_reais
from comum.documentos import so_digitos
from comum.erros import Conflito, ErroDeValidacao, MuitasTentativas

from . import selectors, services, vitrine
from .models import (
    WHATSAPP_VALIDO,
    ConfiguracaoVitrine,
    ItemSelecaoVitrine,
    SelecaoVitrine,
    VeiculoNaVitrine,
)

TAMANHOS = ("cartao", "grande")
VALIDADE_DA_FOTO = timedelta(seconds=120)  # ADR 0045, item 8
CABECALHO_NO_STORE = {"Cache-Control": "no-store"}

# Textos da regra (VEN-24 a VEN-27)
FALAR_NO_WHATSAPP = "Falar no WhatsApp"
VENHA_VER = "Venha ver de perto"
LISTA_VAZIA = "Nenhum veículo à venda agora. Fale com a gente pelo WhatsApp."
TITULO_DA_SELECAO = "Veículos escolhidos para você"
SELECAO_VAZIA = {
    "texto": "Estes veículos não estão mais à venda.",
    "botao": "Ver veículos à venda",
    "caminho": "/vitrine",
}
BOTAO_DO_FORMULARIO = "Quero ser chamado"
DIGITE_O_NOME = "Digite seu nome."
DIGITE_O_WHATSAPP = "Digite o WhatsApp com DDD, só números."
ESCOLHA_O_VEICULO = "Escolha o veículo."
MARQUE_A_AUTORIZACAO = "Marque a autorização para enviarmos seu contato."
MARCA_VENCIDA = "A página ficou aberta muito tempo. Atualize e envie de novo."
SAIU_DA_VENDA = (
    "VEN-27",
    "Este veículo não está mais à venda. Escolha outro ou fale pelo WhatsApp.",
)
MUITOS_CONTATOS = (
    "Recebemos muitos contatos deste aparelho agora. "
    "Tente de novo mais tarde ou fale pelo WhatsApp."
)
ULTIMA_FOTO = ("VEN-25", "Tire o veículo do site antes de apagar a última foto.")
LIMITE_DO_NOME = 80
# Categorias Unicode recusadas no nome (segurança, S3 de 01 dez 2026): controle (NUL, quebra de
# linha), formato (inversão de direção, largura zero) e separadores de linha e de parágrafo.
CATEGORIAS_FORA_DO_NOME = frozenset({"Cc", "Cf", "Zl", "Zp"})
# Além das letras (e das marcas de acento, categoria M): espaço, apóstrofo (o reto e o tipográfico
# dos teclados de celular), hífen e ponto (`VEN-27`, ponto T-483 seg · 5).
SINAIS_DO_NOME = frozenset(" '’-.")
# Letras e marcas que não aparecem na tela (segurança, B1 de 03 dez 2026): os preenchimentos do
# coreano (categoria Lo), a junção de grafemas, os seletores de variação e as vogais invisíveis do
# khmer (categoria Mn). São o "caractere invisível" da `VEN-27`.
INVISIVEIS_NO_NOME = frozenset(
    {0x115F, 0x1160, 0x3164, 0xFFA0, 0x034F, 0x17B4, 0x17B5, 0x180B, 0x180C, 0x180D, 0x180F}
    | set(range(0xFE00, 0xFE10))
    | set(range(0xE0100, 0xE01F0))
)
# Marcas (acentos, sinais de vogal) seguidas sobre uma letra, depois do NFC: "Nguyễn" e o hindi
# usam até 2; acima de 3, as marcas empilhadas cobrem as linhas vizinhas (segurança, B1).
MARCAS_POR_LETRA = 3
PONTO_NO_MEIO = re.compile(r"\.(?! |$)")
# O alfabeto dos códigos públicos (`ALFABETO_DO_CODIGO` está contido nele). Fora dele, o código
# vira um valor que nunca existe e segue as mesmas consultas (segurança, S2 de 01 dez 2026).
CODIGO_PUBLICO = re.compile(r"[a-z0-9]{1,20}")

# Anti-robô (ADR 0045, item 9): a marca vale de 3 s a 24 h e é de uso único.
IDADE_MINIMA_DA_MARCA = 3
IDADE_MAXIMA_DA_MARCA = 24 * 60 * 60


class NaoEncontradaNaVitrine(Exception):
    """A "não encontrada" única (`VEN-24`): 404 `{"codigo": "nao_encontrada", "aberta": bool}`."""

    def __init__(self, aberta: bool) -> None:
        super().__init__("nao_encontrada")
        self.aberta = aberta


# --- Textos ---


def _plural(n: int, um: str, varios: str) -> str:
    return um if n == 1 else varios


def _nome_do_tipo(tipos: set[str], n: int) -> str:
    """ "moto(s)", "carro(s)" quando todos são do mesmo tipo; senão "veículo(s)" (`VEI-11`)."""
    if tipos == {TipoVeiculo.MOTO}:
        return _plural(n, "moto", "motos")
    if tipos == {TipoVeiculo.CARRO}:
        return _plural(n, "carro", "carros")
    return _plural(n, "veículo", "veículos")


def _telefone(digitos: str) -> str:
    if len(digitos) == 11:
        return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"
    if len(digitos) == 10:
        return f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}"
    return digitos


def _cnpj(digitos: str) -> str:
    if len(digitos) != 14:
        return digitos
    return f"{digitos[:2]}.{digitos[2:5]}.{digitos[5:8]}/{digitos[8:12]}-{digitos[12:]}"


def _wa(numero: str, mensagem: str) -> dict[str, str]:
    """O link pronto do WhatsApp (`VEN-26`): a página não monta link."""
    return {
        "rotulo": FALAR_NO_WHATSAPP,
        "link": f"https://wa.me/55{numero}?text={quote(mensagem, safe='')}",
    }


# --- Contexto de uma resposta ---


@dataclass
class Contexto:
    """O que toda página lê uma vez: a configuração, a marca, o host e a filial exibida."""

    configuracao: ConfiguracaoVitrine
    nome: str
    host: str
    filial: Filial | None

    @property
    def mostrar_km(self) -> bool:
        return self.configuracao.mostrar_km_revisoes

    def url(self, caminho: str) -> str:
        return enderecos.link(self.host, caminho)


def _contexto(configuracao: ConfiguracaoVitrine) -> Contexto:
    return Contexto(
        configuracao=configuracao,
        nome=str(empresas_selectors.marca()["nome_exibicao"]),
        host=vitrine.host(),
        filial=selectors.filial_exibida(configuracao),
    )


def _configuracao() -> ConfiguracaoVitrine | None:
    """Sem criar a linha (ADR 0045, item 3): sem linha, fechada."""
    configuracao: ConfiguracaoVitrine | None = (
        ConfiguracaoVitrine.objects.select_related("filial_exibida").filter(pk=1).first()
    )
    return configuracao


def empresa(host: str | None = None) -> dict[str, Any]:
    """O bloco `empresa`: nome de exibição, logo, cor da marca e o rodapé (`VEN-25`)."""
    marca = empresas_selectors.marca()
    tenant = conexao().tenant
    razao = str(getattr(tenant, "razao_social", "") or "").strip() or str(marca["nome_exibicao"])
    cnpj = _cnpj(str(getattr(tenant, "cnpj", "") or ""))
    logo = marca.get("logo")
    logo_url = None
    if logo:
        logo_url = enderecos.link(host or vitrine.host(), str(logo["url"]))
    return {
        "nome_exibicao": marca["nome_exibicao"],
        "logo_url": logo_url,
        "cor_marca": marca.get("cor"),
        "rodape": f"{razao} · CNPJ {cnpj}" if cnpj else razao,
    }


def _endereco(filial: Filial) -> str:
    return (
        f"{filial.logradouro}, {filial.numero}"
        + (f", {filial.complemento}" if filial.complemento else "")
        + f" · {filial.bairro} · {filial.cidade}, {filial.uf}"
    )


def _telefone_da_loja(ctx: Contexto) -> str:
    digitos = ctx.filial.telefone if ctx.filial is not None and ctx.filial.telefone else ""
    return _telefone(digitos or ctx.configuracao.whatsapp)


def contato(ctx: Contexto) -> dict[str, Any] | None:
    """ "Venha ver de perto": a filial exibida (inativa, a matriz), `VEN-22`."""
    if ctx.filial is None:
        return None
    return {
        "titulo": VENHA_VER,
        "filial": ctx.filial.nome,
        "endereco": _endereco(ctx.filial),
        "horario": resumo_do_horario(ctx.filial.horario or {}),
        "telefone": _telefone_da_loja(ctx),
    }


def whatsapp_geral(ctx: Contexto) -> dict[str, str]:
    return _wa(
        ctx.configuracao.whatsapp,
        f"Olá, vi o site da {ctx.nome} e quero saber dos veículos à venda.",
    )


# --- Os veículos no site ---


@dataclass
class NoSite:
    """Um veículo no site, com a linha, as fotos da galeria e as revisões já lidas."""

    veiculo: Veiculo
    linha: VeiculoNaVitrine
    fotos: list[FotoVeiculo]
    revisoes: int


def _no_site() -> QuerySet[Veiculo]:
    """`VEN-25` (T-543): os vendáveis com valor de venda e "No site", de todas as filiais, por
    marca, modelo e placa."""
    return (
        Veiculo.objects.filter(Q_NO_MOSTRUARIO, na_vitrine__no_site=True)
        .select_related("na_vitrine")
        .order_by(*ORDEM_DO_MOSTRUARIO)
    )


def _montar(veiculos: Iterable[Veiculo]) -> list[NoSite]:
    """As fotos e as revisões de todos numa consulta cada (número de consultas fixo)."""
    lista = list(veiculos)
    ids = [v.pk for v in lista]
    fotos = veiculos_selectors.fotos_da_galeria(ids)
    revisoes = manutencao_selectors.concluidas_por_veiculo(ids)
    return [NoSite(v, v.na_vitrine, fotos.get(v.pk, []), revisoes.get(v.pk, 0)) for v in lista]


def caminho(item: NoSite) -> str:
    return f"/vitrine/{vitrine.prefixo(item.veiculo)}-{item.linha.codigo}"


def _rota_da_foto(codigo: str, posicao: int, tamanho: str) -> str:
    return f"/api/publico/vitrine/veiculos/{codigo}/fotos/{posicao}/{tamanho}/"


def _fotos_publicas(item: NoSite) -> list[dict[str, str]]:
    """As fotos com variante, na posição pública (1 = capa, depois a ordem da galeria)."""
    return [
        {t: _rota_da_foto(item.linha.codigo, posicao, t) for t in ("grande", "cartao")}
        for posicao, foto in enumerate(item.fotos, start=1)
        if foto.variante_cartao and foto.variante_grande
    ]


def _capa(item: NoSite) -> dict[str, str] | None:
    capa = item.fotos[0] if item.fotos else None
    if capa is None or not capa.capa or not (capa.variante_cartao and capa.variante_grande):
        return None
    return {t: _rota_da_foto(item.linha.codigo, 1, t) for t in ("cartao", "grande")}


def _titulo(veiculo: Veiculo) -> str:
    return f"{veiculo.marca} {veiculo.modelo}".strip()


def _placa_final(veiculo: Veiculo) -> str:
    return veiculo.placa[-4:]


def _revisoes(item: NoSite, ctx: Contexto) -> str | None:
    if not ctx.mostrar_km or item.revisoes <= 0:
        return None
    n = item.revisoes
    return f"{n} {_plural(n, 'revisão registrada', 'revisões registradas')}"


def _combustivel(veiculo: Veiculo) -> str | None:
    if not veiculo.combustivel:
        return None
    return str(veiculo.get_combustivel_display()).lower()


def mensagem_do_veiculo(item: NoSite, ctx: Contexto) -> str:
    """`VEN-26`: "Olá, vi no site da Moto Rápida o Honda Biz 125 2023, placa final 1A07, por
    R$ 12.900,00, e quero saber mais. <endereço da página>"."""
    v = item.veiculo
    return (
        f"Olá, vi no site da {ctx.nome} o {_titulo(v)} {v.ano_modelo}, placa final "
        f"{_placa_final(v)}, por {formatar_reais(v.valor_venda_centavos or 0)}, e quero saber "
        f"mais. {ctx.url(caminho(item))}"
    )


def veiculo_publico(item: NoSite, ctx: Contexto) -> dict[str, Any]:
    """O veículo público, lista fechada (`VEN-25`; o teste confere o conjunto exato de chaves)."""
    v = item.veiculo
    km = f"{formatar_km(v.km_atual)} km" if ctx.mostrar_km else None
    linha_de_dados = " · ".join(str(p) for p in (v.ano_modelo, km, v.cor) if p)
    return {
        "codigo": item.linha.codigo,
        "caminho": caminho(item),
        "titulo": _titulo(v),
        "tipo": v.tipo_veiculo,
        "ano_modelo": v.ano_modelo,
        "anos": f"{v.ano_fabricacao}/{v.ano_modelo}",
        "km": km,
        "cor": v.cor,
        "combustivel": _combustivel(v),
        "linha_de_dados": linha_de_dados,
        "placa_final": f"Placa final …{_placa_final(v)}",
        "revisoes": _revisoes(item, ctx),
        "preco": formatar_reais(v.valor_venda_centavos or 0),
        "destaque": item.linha.destaque,
        "rotulo_quero": "Quero este carro"
        if v.tipo_veiculo == TipoVeiculo.CARRO
        else ("Quero esta moto"),
        "capa": _capa(item),
        "whatsapp": _wa(ctx.configuracao.whatsapp, mensagem_do_veiculo(item, ctx)),
    }


# --- Formulário (VEN-27) e a marca anti-robô (ADR 0045, item 9) ---


def _assinador() -> signing.Signer:
    return signing.Signer(salt=f"vitrine-contato:{schema_atual()}")


def _agora_em_segundos() -> int:
    """O relógio real (a marca não segue a data simulada); os testes trocam esta função."""
    return int(time.time())


def nova_marca() -> str:
    """Um nonce aleatório com o momento, assinado com o schema no sal: a marca de uma locadora
    não serve em outra. Nada é gravado ao emitir."""
    return _assinador().sign(f"{secrets.token_urlsafe(16)}.{_agora_em_segundos()}")


def formulario(itens: list[NoSite], ctx: Contexto, escolhido: str | None) -> dict[str, Any]:
    return {
        "marca": nova_marca(),
        "veiculos": [
            {
                "codigo": i.linha.codigo,
                "rotulo": f"{_titulo(i.veiculo)} {i.veiculo.ano_modelo} · …"
                f"{_placa_final(i.veiculo)}",
            }
            for i in itens
        ],
        "escolhido": escolhido,
        "autorizacao": autorizacao(ctx),
        "aviso": (
            f"Seus dados ficam só com a {ctx.nome}, para este atendimento. Para pedir a correção "
            f"ou a exclusão, fale com a loja pelo telefone {_telefone_da_loja(ctx)}."
        ),
        "botao": BOTAO_DO_FORMULARIO,
    }


def autorizacao(ctx: Contexto) -> str:
    return f"Autorizo a {ctx.nome} a usar meu nome e WhatsApp para falar comigo sobre este veículo."


def _metadados(
    titulo: str,
    descricao: str,
    og_titulo: str,
    og_descricao: str,
    og_imagem: str | None,
    canonico: str | None,
    indexar: bool,
) -> dict[str, Any]:
    """Textos puros (a página escapa): `VEN-25`, "Texto para compartilhamento"."""
    return {
        "titulo": titulo,
        "descricao": descricao,
        "og_titulo": og_titulo,
        "og_descricao": og_descricao,
        "og_imagem": og_imagem,
        "canonico": canonico,
        "indexar": indexar,
    }


# --- Os resolvedores (ADR 0045, item 4) ---


def codigo_publico(codigo: Any) -> str:
    """O código como chega no endereço ou no formulário, ou `""` (que nunca existe) fora do
    alfabeto: o NUL, por exemplo, quebraria a consulta com um 500 fora do 404 único. Não há ramo
    que sai mais cedo; quem chama faz as mesmas consultas com o `""`."""
    texto = codigo if isinstance(codigo, str) else ""
    return texto if CODIGO_PUBLICO.fullmatch(texto) else ""


def _aberta(configuracao: ConfiguracaoVitrine | None) -> bool:
    return configuracao is not None and selectors.vitrine_aberta(configuracao)


def resolver_veiculo(codigo: str) -> tuple[Contexto, NoSite]:
    """Sempre as mesmas consultas, na mesma ordem: a configuração, o recurso e o status, a linha
    pelo código com o veículo, e as fotos dele (vazia se não há linha). Só depois decide."""
    configuracao = _configuracao()
    aberta = _aberta(configuracao)
    linha: VeiculoNaVitrine | None = (
        VeiculoNaVitrine.objects.select_related("veiculo")
        .filter(codigo=codigo_publico(codigo))
        .first()
    )
    veiculo_id = linha.veiculo_id if linha is not None else 0
    fotos = veiculos_selectors.fotos_da_galeria([veiculo_id]).get(veiculo_id, [])
    if (
        not aberta
        or configuracao is None
        or linha is None
        or not linha.no_site
        or not no_mostruario(linha.veiculo)
    ):
        raise NaoEncontradaNaVitrine(aberta)
    revisoes = manutencao_selectors.concluidas_por_veiculo([veiculo_id]).get(veiculo_id, 0)
    return _contexto(configuracao), NoSite(linha.veiculo, linha, fotos, revisoes)


def resolver_selecao(codigo: str) -> tuple[Contexto, list[NoSite]]:
    """A seleção pelo código, com os escolhidos que continuam vendáveis, com valor de venda, e no
    site, na ordem dela (`VEN-21`). Mesmas consultas em todo caso que não abre."""
    configuracao = _configuracao()
    aberta = _aberta(configuracao)
    selecao: SelecaoVitrine | None = SelecaoVitrine.objects.filter(
        codigo=codigo_publico(codigo)
    ).first()
    ids = list(
        ItemSelecaoVitrine.objects.filter(selecao_id=selecao.pk if selecao else 0)
        .order_by("ordem")
        .values_list("veiculo__veiculo_id", flat=True)
    )
    if not aberta or configuracao is None or selecao is None:
        raise NaoEncontradaNaVitrine(aberta)
    no_site = {v.pk: v for v in _no_site().filter(pk__in=ids)}
    itens = _montar(no_site[pk] for pk in ids if pk in no_site)
    return _contexto(configuracao), itens


def resolver_vitrine() -> tuple[Contexto, list[NoSite]]:
    configuracao = _configuracao()
    if not _aberta(configuracao) or configuracao is None:
        raise NaoEncontradaNaVitrine(False)
    return _contexto(configuracao), _montar(_no_site())


# --- As respostas ---


def cabecalho() -> dict[str, Any]:
    """`GET /cabecalho/`: a marca e se `/vitrine` abre (para a "não encontrada"). O rodapé (razão
    social e CNPJ) só vai com a vitrine aberta; fechada, `null`, para a rota não listar o CNPJ de
    toda empresa do Giro (segurança, S5 de 01 dez 2026)."""
    aberta = _aberta(_configuracao())
    dados = empresa()
    if not aberta:
        dados["rodape"] = None
    return {"aberta": aberta, "empresa": dados}


def pagina_da_vitrine() -> dict[str, Any]:
    ctx, itens = resolver_vitrine()
    configuracao = ctx.configuracao
    total = len(itens)
    tipos = {i.veiculo.tipo_veiculo for i in itens}
    nome_do_tipo = _nome_do_tipo(tipos, total)
    publicos = [veiculo_publico(i, ctx) for i in itens]
    destacado = next((p for p in publicos if p["destaque"]), None)
    filtros = None
    if len(tipos) > 1:

        def contagem_de(n: int) -> str:
            return f"{n} de {total} {_plural(total, 'veículo', 'veículos')}"

        motos = sum(1 for i in itens if i.veiculo.tipo_veiculo == TipoVeiculo.MOTO)
        filtros = [
            {"valor": "todos", "rotulo": "Todos", "contagem": contagem_de(total)},
            {"valor": "moto", "rotulo": "Motos", "contagem": contagem_de(motos)},
            {"valor": "carro", "rotulo": "Carros", "contagem": contagem_de(total - motos)},
        ]
    plural_lista = _nome_do_tipo(tipos, 2) if tipos else "veículos"
    geral = whatsapp_geral(ctx)
    return {
        "empresa": empresa(ctx.host),
        "whatsapp": geral,
        "destaque": {
            "etiqueta": configuracao.etiqueta or None,
            "titulo": configuracao.titulo,
            "texto_apoio": configuracao.texto_apoio or None,
            "contagem": f"{total} {nome_do_tipo} à venda",
            "veiculo": destacado,
        },
        "lista": {
            "titulo": f"{plural_lista[:1].upper()}{plural_lista[1:]} à venda",
            "filtros": filtros,
            "veiculos": publicos,
            "contagem": f"{total} de {total} {nome_do_tipo}",
            "vazia": None if itens else {"texto": LISTA_VAZIA, "whatsapp": geral},
        },
        "contato": contato(ctx),
        "formulario": formulario(itens, ctx, None),
        "metadados": _metadados(
            titulo=f"{ctx.nome} · Veículos à venda",
            descricao=configuracao.titulo,
            og_titulo=ctx.nome,
            og_descricao=configuracao.titulo,
            og_imagem=None,
            canonico=ctx.url("/vitrine"),
            indexar=True,
        ),
    }


def pagina_do_veiculo(codigo: str) -> dict[str, Any]:
    ctx, item = resolver_veiculo(codigo)
    todos = _montar(_no_site())
    publico = {**veiculo_publico(item, ctx), "fotos": _fotos_publicas(item)}
    capa = publico["capa"]
    titulo = f"{_titulo(item.veiculo)} {item.veiculo.ano_modelo}"
    return {
        "empresa": empresa(ctx.host),
        "veiculo": publico,
        "contato": contato(ctx),
        "formulario": formulario(todos, ctx, item.linha.codigo),
        "whatsapp": whatsapp_geral(ctx),
        "metadados": _metadados(
            titulo=f"{titulo} · {ctx.nome}",
            descricao=f"{publico['linha_de_dados']} · {publico['preco']}",
            og_titulo=f"{titulo} · {publico['preco']}",
            og_descricao=publico["linha_de_dados"],
            og_imagem=ctx.url(capa["cartao"]) if capa else None,
            canonico=ctx.url(publico["caminho"]),
            indexar=True,
        ),
    }


def pagina_da_selecao(codigo: str) -> dict[str, Any]:
    """A seleção (`VEN-21`, `VEN-24`) com a contagem e o "Venha ver de perto", sem o formulário
    (`VEN-25`, "Página da seleção", ponto T-483 qa · 1, opção C). Sem nenhum veículo, sem a
    contagem."""
    ctx, itens = resolver_selecao(codigo)
    titulo = f"{TITULO_DA_SELECAO} · {ctx.nome}"
    total = len(itens)
    contagem = None
    if itens:
        tipos = {i.veiculo.tipo_veiculo for i in itens}
        contagem = f"{ctx.nome} · {total} {_nome_do_tipo(tipos, total)}"
    return {
        "empresa": empresa(ctx.host),
        "titulo": TITULO_DA_SELECAO,
        "contagem": contagem,
        "whatsapp": whatsapp_geral(ctx),
        "veiculos": [veiculo_publico(i, ctx) for i in itens],
        "vazia": None if itens else dict(SELECAO_VAZIA),
        "contato": contato(ctx),
        "metadados": _metadados(
            titulo=titulo,
            descricao=titulo,
            og_titulo=titulo,
            og_descricao=ctx.nome,
            og_imagem=None,
            canonico=None,
            indexar=False,
        ),
    }


def url_da_foto(codigo: str, posicao: int, tamanho: str) -> str:
    """O 302 da rota de foto: a URL assinada de 120 s da variante, nunca do original. Passa pelo
    mesmo resolvedor a cada pedido (ADR 0045, item 8)."""
    _, item = resolver_veiculo(codigo)
    if tamanho not in TAMANHOS or not 1 <= posicao <= len(item.fotos):
        raise NaoEncontradaNaVitrine(True)
    foto = item.fotos[posicao - 1]
    arquivo = foto.variante_cartao if tamanho == "cartao" else foto.variante_grande
    if not arquivo or not (foto.variante_cartao and foto.variante_grande):
        raise NaoEncontradaNaVitrine(True)
    return arquivos.url_assinada(arquivo.name, validade=VALIDADE_DA_FOTO).url


# --- A última foto do veículo no site (VEN-25, ponto T-483 · 6) ---


def recusar_apagar_ultima_foto(veiculo_id: int, restantes: int) -> None:
    if (
        restantes == 0
        and VeiculoNaVitrine.objects.filter(veiculo_id=veiculo_id, no_site=True).exists()
    ):
        raise Conflito(*ULTIMA_FOTO)


# --- O contato (VEN-27, VEN-28; ADR 0045, item 9) ---


@dataclass(frozen=True)
class Contato:
    nome: str
    whatsapp: str
    veiculo: str
    autorizo: bool
    marca: str
    site: str


def mensagem_de_enviado() -> str:
    nome = empresas_selectors.marca()["nome_exibicao"]
    return f"Recebemos seu contato. A {nome} vai chamar você no WhatsApp."


def whatsapp_valido(texto: Any) -> str | None:
    digitos = so_digitos(str(texto or ""))
    if len(digitos) != len(str(texto or "").strip()):
        return None  # "só números" (VEN-27)
    return digitos if re.match(WHATSAPP_VALIDO, digitos) else None


def _so_letras_e_sinais(nome: str) -> bool:
    """Letras, sinais da `VEN-27` e marcas só sobre uma letra (até `MARCAS_POR_LETRA`
    seguidas), com ao menos uma letra."""
    tem_letra = False
    marcas: int | None = None  # None: o caractere anterior não é letra nem marca
    for c in nome:
        tipo = unicodedata.category(c)[0]
        if tipo == "L":
            tem_letra, marcas = True, 0
        elif tipo == "M":
            if marcas is None or marcas >= MARCAS_POR_LETRA:
                return False
            marcas += 1
        elif c in SINAIS_DO_NOME:
            marcas = None
        else:
            return False
    return tem_letra


def nome_limpo(bruto: Any) -> str | None:
    """O nome em NFC, com os espaços repetidos juntados, ou `None` (recusa "Digite seu nome.")
    vazio, acima de 80, com caractere de controle, de formato ou separador de linha (segurança,
    S3 de 01 dez 2026) ou com algo além de letras de qualquer alfabeto (com ou sem acento),
    espaço, apóstrofo, hífen e ponto (`VEN-27`, ponto T-483 seg · 5): nada de número, arroba,
    barra ou link, que levariam um telefone ou um endereço para a equipe. Também recusa a letra
    ou a marca invisível, a marca fora de uma letra, mais de 3 marcas seguidas e o nome sem
    nenhuma letra, como "." (segurança, B1 de 03 dez 2026)."""
    nome = unicodedata.normalize("NFC", str(bruto or ""))
    if any(
        unicodedata.category(c) in CATEGORIAS_FORA_DO_NOME or ord(c) in INVISIVEIS_NO_NOME
        for c in nome
    ):
        return None
    nome = " ".join(nome.split())
    if not nome or len(nome) > LIMITE_DO_NOME:
        return None
    if not _so_letras_e_sinais(nome):
        return None
    # O ponto é o da abreviação ("J. Pereira"): fecha a palavra, e "www.exemplo.com" não passa
    # (CA-483-18b).
    if PONTO_NO_MEIO.search(nome):
        return None
    return nome


def validar(dados: dict[str, Any]) -> Contato:
    """Os campos com as recusas da `VEN-27`; nada é gravado no 400."""
    erros: dict[str, list[str]] = {}
    nome = nome_limpo(dados.get("nome"))
    if nome is None:
        erros["nome"] = [DIGITE_O_NOME]
    whatsapp = whatsapp_valido(dados.get("whatsapp"))
    if whatsapp is None:
        erros["whatsapp"] = [DIGITE_O_WHATSAPP]
    veiculo = dados.get("veiculo")
    if not isinstance(veiculo, str) or not veiculo.strip():
        erros["veiculo"] = [ESCOLHA_O_VEICULO]
    if dados.get("autorizo") is not True:
        erros["autorizo"] = [MARQUE_A_AUTORIZACAO]
    if erros:
        raise ErroDeValidacao(erros)
    return Contato(
        nome=nome or "",
        whatsapp=whatsapp or "",
        veiculo=str(veiculo).strip(),
        autorizo=True,
        marca=str(dados.get("marca") or ""),
        site=str(dados.get("site") or ""),
    )


def _chave_do_nonce(nonce: str) -> str:
    return f"vitrine-contato-nonce:{hashlib.sha256(nonce.encode()).hexdigest()}"


def _robo_pela_marca(contato: Contato) -> tuple[bool, str]:
    """Marca vencida ou com assinatura inválida: 400 no campo `marca` (caso 5 da ADR). Isca
    preenchida, menos de 3 s ou nonce já usado: robô (sucesso falso). Devolve `(robo, nonce)`."""
    try:
        valor = _assinador().unsign(contato.marca)
        nonce, emitida = valor.rsplit(".", 1)
        idade = _agora_em_segundos() - int(emitida)
    except (signing.BadSignature, ValueError):
        raise ErroDeValidacao({"marca": [MARCA_VENCIDA]}) from None
    if idade > IDADE_MAXIMA_DA_MARCA:
        raise ErroDeValidacao({"marca": [MARCA_VENCIDA]})
    robo = bool(contato.site) or idade < IDADE_MINIMA_DA_MARCA
    robo = robo or cache.get(_chave_do_nonce(nonce)) is not None
    return robo, nonce


def receber_contato(dados: dict[str, Any], permite_empresa: Any) -> str:
    """`POST /contatos/` depois dos limites por IP e por número (DRF). Na ordem da ADR 0045,
    item 9: campos, marca e isca, limite da empresa (só quem passou no anti-robô), trava do
    veículo e "aberta", repetido, cliente pelo celular, venda e aviso. Devolve a mensagem de
    enviado, igual no repetido e no robô. `permite_empresa()` conta o envio no limite da
    empresa e diz se cabe."""
    contato = validar(dados)
    robo, nonce = _robo_pela_marca(contato)
    if not robo and not permite_empresa():
        raise MuitasTentativas("muitas_requisicoes", MUITOS_CONTATOS)
    enviado = mensagem_de_enviado()
    with transaction.atomic():
        configuracao = _configuracao()
        linha: VeiculoNaVitrine | None = (
            VeiculoNaVitrine.objects.select_related("veiculo")
            .filter(codigo=codigo_publico(contato.veiculo))
            .first()
        )
        veiculo = veiculos_services.travar(linha.veiculo) if linha is not None else None
        if linha is not None:
            linha = VeiculoNaVitrine.objects.get(pk=linha.pk)
        pode = (
            veiculo is not None
            and linha is not None
            and _aberta(configuracao)
            and no_mostruario(veiculo)
            and linha.no_site
        )
        if not pode or veiculo is None or configuracao is None:
            if robo:
                return enviado
            raise Conflito(*SAIU_DA_VENDA)
        repetido = services.repetido_do_site(veiculo.pk, contato.whatsapp)
        cliente = clientes_selectors.pelo_celular(contato.whatsapp)
        if robo or repetido:
            if not robo:
                cache.add(_chave_do_nonce(nonce), 1, IDADE_MAXIMA_DA_MARCA)
            return enviado
        if not cache.add(_chave_do_nonce(nonce), 1, IDADE_MAXIMA_DA_MARCA):
            return enviado  # o mesmo nonce chegou em paralelo: robô
        if cliente is not None:
            cliente = clientes_services.travar_para_vincular(cliente.pk)
        services.criar_interessado_do_site(
            veiculo,
            nome=contato.nome,
            celular=contato.whatsapp,
            cliente=cliente,
            autorizacao=autorizacao(_contexto(configuracao)),
        )
    return enviado
