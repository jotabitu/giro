"""Textos da auditoria das ações da plataforma: empresa, fatura e forma de pagamento da
assinatura, conta de recebimento e pedido de compra (`AUD-01`, `AUD-02`;
`docs/regras/auditoria-e-lgpd.md`, "Textos dos eventos"). Registrados no `ready()` por
`comum.auditoria.registrar_formatador`; valem nas duas auditorias.

O detalhe junta, nesta ordem e com " · ": o código (`FAT-2209`), o valor, a mudança
"antes → depois", as datas e, por último, "motivo: …". Nunca os dados da empresa que o
apagamento limpa (`AUD-08`), o número do cartão nem o token: do cartão, só bandeira e final.
"""

import re
from collections.abc import Callable
from datetime import date
from typing import Any

from django.utils import timezone

from comum import relogio
from comum.auditoria import Formatador, FraseCurta, Texto
from comum.dinheiro import formatar_reais

from .calendario import dia_e_mes, dia_mes_e_ano
from .models import Empresa, FaturaAssinatura, FormaPagamentoAssinatura, PedidoCompra, Plano

CICLOS = {"mensal": "Mensal", "anual": "Anual"}
# Formas da assinatura com as palavras da tela, no começo da frase ("Boleto → Cartão").
FORMAS = {"cartao": "Cartão", "pix_automatico": "Pix", "boleto": "Boleto"}
# Meio de pagamento da fatura e da cobrança, no meio da frase ("FAT-2209 · boleto").
MEIOS = {
    "pix": "Pix",
    "pix_auto": "Pix",
    "pix_automatico": "Pix",
    "boleto": "boleto",
    "cartao": "cartão",
    "cartao_link": "cartão",
}
MARCOS = {
    "D-3": "3 dias antes do vencimento",
    "D0": "no dia do vencimento",
    "D+3": "3 dias de atraso",
    "D+7": "7 dias de atraso",
}
CAMPOS_FISCAIS = {"razao_social": "razão social", "email_cobranca": "e-mail de cobrança"}
ITENS_DO_PLANO = {"veiculos": "veículos", "filiais": "filiais", "usuarios": "usuários"}


# --- Peças do detalhe ---


def _juntar(*partes: str) -> str:
    return " · ".join(p for p in partes if p)


def _motivo(evento: Any) -> str:
    return f"motivo: {evento.motivo}" if evento.motivo else ""


def _dia(valor: Any) -> str:
    """ "10 nov", com o ano só se for de outro ano."""
    if not valor:
        return ""
    dia = valor if isinstance(valor, date) else date.fromisoformat(str(valor)[:10])
    return dia_e_mes(dia) if dia.year == relogio.hoje().year else dia_mes_e_ano(dia)


def _reais(valor: Any) -> str:
    return formatar_reais(valor) if isinstance(valor, int) else ""


def _mudanca(antes: str, depois: str) -> str:
    if antes and depois and antes != depois:
        return f"{antes} → {depois}"
    return depois or antes


def _buscar(apoio: dict[str, Any], chave: str, pk: int | None, ler: Callable[[int], Any]) -> Any:
    if pk is None:
        return None
    cache = apoio.setdefault(chave, {})
    if pk not in cache:
        cache[pk] = ler(pk)
    return cache[pk]


def _fatura(evento: Any, apoio: dict[str, Any]) -> FaturaAssinatura | None:
    return _buscar(  # type: ignore[no-any-return]
        apoio,
        "faturas_assinatura",
        evento.objeto_id,
        lambda pk: FaturaAssinatura.objects.filter(pk=pk).first(),
    )


def _forma_da_empresa(empresa_id: int | None, apoio: dict[str, Any]) -> Any:
    return _buscar(
        apoio,
        "formas_por_empresa",
        empresa_id,
        lambda pk: FormaPagamentoAssinatura.objects.filter(empresa_id=pk).first(),
    )


def _pedido(evento: Any, apoio: dict[str, Any]) -> PedidoCompra | None:
    if evento.objeto_tipo != "pedidocompra":
        return None
    return _buscar(  # type: ignore[no-any-return]
        apoio,
        "pedidos_compra",
        evento.objeto_id,
        lambda pk: PedidoCompra.objects.filter(pk=pk).first(),
    )


def _cartao(bandeira: Any, final: Any) -> str:
    """ "Visa final 4242". Nunca o número."""
    if not final:
        return ""
    return f"{str(bandeira or 'cartão').capitalize()} final {final}"


def _forma_por_extenso(forma: str, bandeira: Any = "", final: Any = "") -> str:
    """ "Cartão Visa final 4242", "Pix", "Boleto"."""
    nome = FORMAS.get(forma, "")
    if forma == "cartao" and final:
        return f"Cartão {_cartao(bandeira, final)}"
    return nome


# --- Empresa ---


def _codigos(valor: Any) -> str:
    return ", ".join(str(c) for c in valor) if isinstance(valor, list) else ""


def _subdominio(evento: Any, apoio: dict[str, Any]) -> str:
    pedido = _pedido(evento, apoio)
    if pedido is not None and pedido.subdominio:
        return str(pedido.subdominio)
    valor = evento.depois.get("subdominio") or evento.antes.get("subdominio")
    return str(valor) if isinstance(valor, str) else ""


def _solicitar_criacao(evento: Any, apoio: dict[str, Any]) -> Texto:
    pelo_admin = "pelo Admin" if evento.depois.get("origem") == "admin" else ""
    return Texto("Pediu a criação da empresa", _juntar(_subdominio(evento, apoio), pelo_admin))


def _dados_fiscais(evento: Any, _: dict[str, Any]) -> Texto:
    """Os campos que mudaram, pelo nome da tela, sem o valor (`AUD-08`)."""
    campos: list[str] = []
    for chave in evento.depois:
        nome = "endereço" if chave.startswith("endereco_") else CAMPOS_FISCAIS.get(chave)
        if nome and nome not in campos:
            campos.append(nome)
    return Texto("Mudou os dados fiscais", _juntar(", ".join(campos), _motivo(evento)))


def _a_partir_de(evento: Any) -> str:
    vale_em = evento.depois.get("vale_em")
    return f"a partir de {_dia(vale_em)}" if vale_em else ""


def _mudar_plano(evento: Any, _: dict[str, Any]) -> Texto:
    planos = _mudanca(str(evento.antes.get("plano") or ""), str(evento.depois.get("plano") or ""))
    return Texto("Mudou o plano", _juntar(planos, _a_partir_de(evento), _motivo(evento)))


def _mudar_ciclo(evento: Any, _: dict[str, Any]) -> Texto:
    ciclos = _mudanca(
        CICLOS.get(str(evento.antes.get("ciclo")), ""),
        CICLOS.get(str(evento.depois.get("ciclo")), ""),
    )
    return Texto(
        "Mudou o ciclo de cobrança", _juntar(ciclos, _a_partir_de(evento), _motivo(evento))
    )


def _o_que_passa_do_limite(excede: Any) -> str:
    if not isinstance(excede, dict):
        return ""
    partes = [
        f"{nome} {excede[item]['usado']} de {excede[item]['limite']}"
        for item, nome in ITENS_DO_PLANO.items()
        if isinstance(excede.get(item), dict)
    ]
    if excede.get("abertos_texto"):
        partes.append(str(excede["abertos_texto"]))
    if "atividade" in excede:
        partes.append("o plano não inclui vendas")
    return ", ".join(partes)


def _mudar_plano_recusado(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto(
        "Não mudou o plano: a empresa passa do limite",
        _juntar(
            str(evento.antes.get("plano_proximo") or ""),
            _o_que_passa_do_limite(evento.depois.get("detalhes")),
        ),
    )


def _desfazer_mudanca_plano(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto("Desfez a mudança de plano", str(evento.antes.get("plano_proximo") or ""))


def _desfazer_ciclo(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto("Desfez a mudança de ciclo", CICLOS.get(str(evento.antes.get("ciclo")), ""))


def _pausar(evento: Any, _: dict[str, Any]) -> Texto:
    inicio, fim = evento.depois.get("pausa_inicio"), evento.depois.get("pausada_ate")
    periodo = f"de {_dia(inicio)} a {_dia(fim)}" if inicio and fim else ""
    return Texto("Pausou a assinatura", _juntar(periodo, _motivo(evento)))


def _com_faturas_novas(resumo: str) -> Formatador:
    return lambda evento, _apoio: Texto(resumo, _codigos(evento.depois.get("faturas_novas")))


def _voltar_pausa(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto("Voltou da pausa", str(evento.depois.get("fatura") or ""))


def _virar_cancelada(evento: Any, _: dict[str, Any]) -> Texto:
    apagar_em = evento.depois.get("apagar_em")
    return Texto(
        "Cancelamento entrou em vigor",
        f"dados guardados até {_dia(apagar_em)}" if apagar_em else "",
    )


def _avisar_apagamento(evento: Any, _: dict[str, Any]) -> Texto:
    apagar_em = evento.depois.get("apagar_em")
    return Texto(
        "Avisou que os dados serão apagados", f"apaga em {_dia(apagar_em)}" if apagar_em else ""
    )


def _estado(resumo: str) -> Formatador:
    """Mudança de estado da empresa: a fatura, se o evento a tiver, e o motivo."""
    return lambda evento, _apoio: Texto(
        resumo, _juntar(str(evento.depois.get("fatura") or ""), _motivo(evento))
    )


# --- Fatura da assinatura (o código sempre no começo do detalhe) ---


def _valor_da_fatura(evento: Any, apoio: dict[str, Any]) -> str:
    """O valor depois da mudança: o do evento, senão o da fatura."""
    valor = evento.depois.get("valor_centavos")
    if not isinstance(valor, int):
        fatura = _fatura(evento, apoio)
        valor = int(fatura.valor_centavos) if fatura is not None else None
    return _reais(valor)


def _cartao_da_fatura(evento: Any, apoio: dict[str, Any]) -> str:
    fatura = _fatura(evento, apoio)
    forma = _forma_da_empresa(fatura.empresa_id if fatura else None, apoio)
    return _cartao(forma.cartao_bandeira, forma.cartao_final) if forma is not None else ""


def _criar_fatura(evento: Any, apoio: dict[str, Any]) -> Texto:
    vencimento = evento.depois.get("vencimento")
    vence = f"vence {_dia(vencimento)}" if vencimento else ""
    return Texto(
        "Gerou a fatura",
        _juntar(evento.objeto_codigo, _valor_da_fatura(evento, apoio), vence),
    )


def _pagar_fatura(evento: Any, apoio: dict[str, Any]) -> Texto:
    meio = MEIOS.get(str(evento.depois.get("forma") or ""), "")
    return Texto(
        "Registrou o pagamento da fatura",
        _juntar(evento.objeto_codigo, _valor_da_fatura(evento, apoio), meio),
    )


def _cancelar_fatura(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(
        "Cancelou a fatura",
        _juntar(evento.objeto_codigo, _valor_da_fatura(evento, apoio), _motivo(evento)),
    )


def _substituir_fatura(evento: Any, apoio: dict[str, Any]) -> Texto:
    nova_id = evento.depois.get("substituida_por_id")
    nova = (
        FaturaAssinatura.objects.filter(pk=nova_id).values_list("codigo", flat=True).first()
        if isinstance(nova_id, int)
        else None
    )
    if nova:
        dados = f"{evento.objeto_codigo} → {nova}"
    else:
        dados = _juntar(evento.objeto_codigo, _valor_da_fatura(evento, apoio))
    return Texto("Substituiu a fatura", _juntar(dados, _motivo(evento)))


def _atrasar_fatura(evento: Any, apoio: dict[str, Any]) -> Texto:
    fatura = _fatura(evento, apoio)
    venceu = f"venceu {_dia(fatura.vencimento)}" if fatura is not None else ""
    return Texto(
        "Fatura ficou em atraso",
        _juntar(evento.objeto_codigo, _valor_da_fatura(evento, apoio), venceu),
    )


def _emitir_cobranca(evento: Any, _: dict[str, Any]) -> Texto:
    meio = MEIOS.get(str(evento.depois.get("cobranca_tipo") or ""), "")
    return Texto("Emitiu a cobrança", _juntar(evento.objeto_codigo, meio))


def _cancelar_cobranca(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto("Cancelou a cobrança", _juntar(evento.objeto_codigo, _motivo(evento)))


def _cobrar_cartao(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(
        "Cobrou no cartão",
        _juntar(
            evento.objeto_codigo,
            _valor_da_fatura(evento, apoio),
            _cartao_da_fatura(evento, apoio),
        ),
    )


def _cartao_recusado(evento: Any, apoio: dict[str, Any]) -> Texto:
    """O motivo do parceiro, se houver, vai por último, como o motivo."""
    return Texto(
        "Cartão recusado",
        _juntar(
            evento.objeto_codigo,
            _valor_da_fatura(evento, apoio),
            _cartao_da_fatura(evento, apoio),
            _motivo(evento),
        ),
    )


def _mudar_valor(evento: Any, apoio: dict[str, Any]) -> Texto:
    antes, depois = evento.antes.get("valor_centavos"), evento.depois.get("valor_centavos")
    valores = _mudanca(_reais(antes), _reais(depois)) or _valor_da_fatura(evento, apoio)
    return Texto("Mudou o valor da fatura", _juntar(evento.objeto_codigo, valores, _motivo(evento)))


def _pedir_ligacao(evento: Any, apoio: dict[str, Any]) -> Texto:
    fatura = _fatura(evento, apoio)
    atraso = ""
    if fatura is not None:
        dias = (timezone.localdate(evento.ocorrido_em) - fatura.vencimento).days
        atraso = "1 dia de atraso" if dias == 1 else f"{dias} dias de atraso"
    return Texto("Pediu ligação de cobrança", _juntar(evento.objeto_codigo, atraso))


def _regua(evento: Any, _: dict[str, Any]) -> Texto:
    canais = "e-mail e WhatsApp" if evento.depois.get("whatsapp") else "e-mail"
    return Texto(
        "Enviou lembrete de cobrança",
        _juntar(evento.objeto_codigo, MARCOS.get(str(evento.depois.get("marco")), ""), canais),
    )


# --- Forma de pagamento da assinatura (PLT-13) ---


def _forma_do_evento(evento: Any, apoio: dict[str, Any], *, antes: bool = False) -> str:
    """A forma com o cartão: do próprio evento quando ele guarda, senão a de agora."""
    lado = evento.antes if antes else evento.depois
    forma = _buscar(
        apoio,
        "formas",
        evento.objeto_id,
        lambda pk: FormaPagamentoAssinatura.objects.filter(pk=pk).first(),
    )
    tipo = str(lado.get("forma") or (forma.forma if forma is not None else "") or "")
    bandeira = lado.get("cartao_bandeira") or (forma.cartao_bandeira if forma else "")
    final = lado.get("cartao_final") or (forma.cartao_final if forma else "")
    return _forma_por_extenso(tipo, bandeira, final)


def _forma_pagamento(evento: Any, _: dict[str, Any]) -> Texto:
    formas = _mudanca(
        FORMAS.get(str(evento.antes.get("forma") or ""), ""),
        FORMAS.get(str(evento.depois.get("forma") or ""), ""),
    )
    return Texto("Mudou a forma de pagamento", formas)


def _forma_ativa(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto("Forma de pagamento ficou ativa", _forma_do_evento(evento, apoio))


SITUACOES_DA_FORMA = {
    "pendente": "Forma de pagamento aguardando autorização",
    "recusada": "Forma de pagamento recusada",
    "ativa": "Forma de pagamento ficou ativa",
}


def _forma_situacao(evento: Any, apoio: dict[str, Any]) -> Texto | None:
    resumo = SITUACOES_DA_FORMA.get(str(evento.depois.get("status")))
    if resumo is None:
        return None
    return Texto(resumo, _juntar(_forma_do_evento(evento, apoio), _motivo(evento)))


def _forma_encerrada(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(
        "Encerrou a forma de pagamento",
        _juntar(_forma_do_evento(evento, apoio, antes=True), _motivo(evento)),
    )


def _cartao_guardado(evento: Any, _: dict[str, Any]) -> Texto:
    cartao = _cartao(evento.depois.get("cartao_bandeira"), evento.depois.get("cartao_final"))
    return Texto(
        "Guardou o cartão para as próximas faturas",
        _juntar(cartao, str(evento.depois.get("fatura") or "")),
    )


# --- Pedido de compra pelo site (PLT-01, PLT-16) ---


def _compra_pedido(evento: Any, apoio: dict[str, Any]) -> Texto:
    plano_id = evento.depois.get("plano_id")
    plano = (
        Plano.objects.filter(pk=plano_id).values_list("nome", flat=True).first()
        if isinstance(plano_id, int)
        else None
    )
    ciclo = CICLOS.get(str(evento.depois.get("ciclo")), "")
    return Texto(
        "Recebeu um pedido de compra pelo site",
        _juntar(_subdominio(evento, apoio), str(plano or ""), ciclo.lower()),
    )


def _compra(resumo: str, *, com_motivo: bool = False) -> Formatador:
    def formatar(evento: Any, apoio: dict[str, Any]) -> Texto:
        motivo = _motivo(evento) if com_motivo else ""
        return Texto(resumo, _juntar(_subdominio(evento, apoio), motivo))

    return formatar


CRIACAO_PELO_SITE = {
    "criando": "Começou a criar a empresa do pedido",
    "pronto": "Criou a empresa pelo site",
}


def _compra_criar_empresa(evento: Any, apoio: dict[str, Any]) -> Texto | None:
    resumo = CRIACAO_PELO_SITE.get(str(evento.depois.get("status")))
    if resumo is None:
        return None
    voltou = "cliente que voltou" if evento.regra == "PLT-16" else ""
    return Texto(resumo, _juntar(_subdominio(evento, apoio), voltou))


def _compra_falhou(evento: Any, apoio: dict[str, Any]) -> Texto:
    mensagem = evento.depois.get("mensagem_falha")
    if not isinstance(mensagem, str):
        pedido = _pedido(evento, apoio)
        mensagem = pedido.mensagem_falha if pedido is not None else ""
    return Texto("A criação da empresa falhou", _juntar(_subdominio(evento, apoio), mensagem))


FORMATADORES: dict[str, Formatador] = {
    # Empresa
    "empresa.solicitar_criacao": _solicitar_criacao,
    "empresa.dados_fiscais": _dados_fiscais,
    "empresa.mudar_plano": _mudar_plano,
    "empresa.mudar_plano_recusado": _mudar_plano_recusado,
    "empresa.desfazer_mudanca_plano": _desfazer_mudanca_plano,
    "empresa.mudar_ciclo": _mudar_ciclo,
    "empresa.desfazer_ciclo": _desfazer_ciclo,
    "empresa.pausar": _pausar,
    "empresa.desistir_pausa": _com_faturas_novas("Desistiu da pausa"),
    "empresa.voltar_pausa": _voltar_pausa,
    "empresa.desfazer_cancelamento": _com_faturas_novas("Desfez o cancelamento"),
    "empresa.virar_cancelada": _virar_cancelada,
    "empresa.avisar_apagamento": _avisar_apagamento,
    "empresa.apagar": lambda _evento, _apoio: Texto("Apagou os dados da empresa"),
    f"empresa.{Empresa.Status.EM_TESTE}": _estado("Começou o teste"),
    f"empresa.{Empresa.Status.ATIVA}": _estado("Ficou ativa"),
    f"empresa.{Empresa.Status.INADIMPLENTE}": _estado("Ficou inadimplente"),
    f"empresa.{Empresa.Status.SUSPENSA}": _estado("Ficou suspensa"),
    f"empresa.{Empresa.Status.PAUSADA}": _estado("Ficou pausada"),
    f"empresa.{Empresa.Status.CANCELADA}": _estado("Ficou cancelada"),
    # Fatura da assinatura
    "fatura_assinatura.criar": _criar_fatura,
    "fatura_assinatura.pagar": _pagar_fatura,
    "fatura_assinatura.cancelar": _cancelar_fatura,
    "fatura_assinatura.substituir": _substituir_fatura,
    "fatura_assinatura.atrasar": _atrasar_fatura,
    "fatura_assinatura.emitir_cobranca": _emitir_cobranca,
    "fatura_assinatura.cancelar_cobranca": _cancelar_cobranca,
    "fatura_assinatura.cobrar_cartao": _cobrar_cartao,
    "fatura_assinatura.cartao_recusado": _cartao_recusado,
    "fatura_assinatura.mudar_valor": _mudar_valor,
    "fatura_assinatura.pedir_ligacao": _pedir_ligacao,
    "fatura_assinatura.regua": _regua,
    # Forma de pagamento da assinatura
    "assinatura.forma_pagamento": _forma_pagamento,
    "assinatura.forma_ativa": _forma_ativa,
    "assinatura.forma_situacao": _forma_situacao,
    "assinatura.forma_encerrada": _forma_encerrada,
    "assinatura.cartao_guardado": _cartao_guardado,
    # Conta de recebimento
    "conta_pagamento.criar": lambda _evento, _apoio: Texto("Criou a conta de recebimento"),
    # Pedido de compra
    "compra.pedido": _compra_pedido,
    "compra.confirmar": _compra("Pedido de compra confirmado pelo e-mail"),
    "compra.liberar": _compra("Liberou o pedido de compra", com_motivo=True),
    "compra.criar_empresa": _compra_criar_empresa,
    "compra.falhou": _compra_falhou,
    "compra.expirar": _compra("Pedido de compra expirou"),
    "compra.substituir": _compra("Pedido de compra trocado por um novo"),
}


# --- Frases curtas da atividade recente do painel (PLT-22, USR-17) ---
#
# Lista fechada, sem valor em dinheiro nem dado da empresa: só o código legível da fatura. Ação
# fora da lista usa a frase genérica da categoria (`auditoria.textos.frase_curta`).

_CODIGO_LEGIVEL = re.compile(r"^[A-Z]{2,4}-\d{2,6}$")


def _fixa(texto: str) -> FraseCurta:
    return lambda _evento, _apoio: texto


def _da_fatura(frase: str, sem_codigo: str) -> FraseCurta:
    def montar(evento: Any, _apoio: dict[str, Any]) -> str:
        codigo = evento.objeto_codigo or ""
        return frase.format(codigo=codigo) if _CODIGO_LEGIVEL.match(codigo) else sem_codigo

    return montar


FRASES_CURTAS: dict[str, FraseCurta] = {
    "empresa.criar": _fixa("criou uma empresa"),
    "empresa.solicitar_criacao": _fixa("pediu a criação de uma empresa"),
    "empresa.estender_teste": _fixa("estendeu o teste de uma empresa"),
    "empresa.suspender": _fixa("suspendeu uma empresa"),
    "empresa.reativar": _fixa("reativou uma empresa"),
    "empresa.mudar_plano": _fixa("mudou o plano de uma empresa"),
    "empresa.mudar_ciclo": _fixa("mudou o ciclo de uma empresa"),
    "fatura_assinatura.cobrar": _da_fatura("cobrou a fatura {codigo}", "cobrou uma fatura"),
    "plano.criar": _fixa("criou um plano"),
    "plano.duplicar": _fixa("duplicou um plano"),
    "plano.editar": _fixa("editou um plano"),
    "suporte.entrar": _fixa("entrou como suporte numa empresa"),
    "suporte.sair": _fixa("saiu do modo suporte"),
}


def registrar() -> None:
    from comum.auditoria import registrar_formatador, registrar_frase_curta

    for acao, funcao in FORMATADORES.items():
        registrar_formatador(acao, funcao)
    for acao, frase in FRASES_CURTAS.items():
        registrar_frase_curta(acao, frase)
