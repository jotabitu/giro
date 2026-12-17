"""Regras da locação (LOC-01 a LOC-05, LOC-08, LOC-10 a LOC-15, APR-01, APR-02, FIL-05, IMP-04,
FIN-09). Único lugar que grava nos models de `locacoes`.

Interface para os outros apps (`docs/api/locacoes.md`, "Interface interna"):
`registrar_vistoria_saida` e `encerrar` (vistorias, T-016), `calcular_atraso`,
`calcular_encerramento` e `verificar_ativacao`. Os assinantes de `financeiro.parcela_paga`,
`contratos.contrato_assinado` e `aprovacoes.pedido_decidido` ficam em `eventos.py` e chamam as
funções `registrar_*`, `aplicar_decisao_desconto` e `aplicar_decisao_cancelamento` daqui.
"""

from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.auditoria.models import EventoAuditoria
from apps.clientes import selectors as clientes_selectors
from apps.clientes import services as clientes_services
from apps.clientes.models import Cliente
from apps.contratos import selectors as contratos_selectors
from apps.contratos.models import Finalidade
from apps.empresas import selectors as empresas_selectors
from apps.filiais import selectors as filiais_selectors
from apps.filiais.models import Filial
from apps.financeiro import selectors as financeiro_selectors
from apps.financeiro import services as financeiro
from apps.notificacoes.services import avisar
from apps.plataforma import services as plataforma
from apps.veiculos import selectors as veiculos_selectors
from apps.veiculos import services as veiculos
from apps.veiculos.models import Categoria as CategoriaVeiculo
from apps.veiculos.models import Extra, PlanoVeiculo, StatusVeiculo, TipoPlano, Veiculo
from apps.veiculos.selectors import PrecoDaCompra, PrecoDoPlano
from comum import aprovacoes, estados, relogio
from comum.auditoria import ATOR_SISTEMA, Categoria, auditar, registrar_evento, usar_ator
from comum.dinheiro import dividir_em_parcelas, formatar_reais, proporcional
from comum.documentos import placa_com_hifen
from comum.empresa import nome_da_empresa
from comum.erros import (
    Conflito,
    ErroDeRegra,
    ErroDeValidacao,
    SemPermissao,
    TransicaoInvalida,
)
from comum.eventos import publicar
from comum.permissoes import pode
from integracoes.whatsapp import enviar_whatsapp, whatsapp_ao_cliente_final

from . import calculo, contrato, fim
from .models import (
    ABERTAS,
    PARTES_DO_MES,
    ExtraLocacao,
    FormaPagamento,
    Locacao,
    ParcelamentoMensal,
    Periodicidade,
    PlanoCompra,
    PlanoEspecial,
    StatusDesconto,
    StatusLocacao,
    StatusTroca,
    TipoLocacao,
    TrechoLocacao,
    TrocaVeiculo,
)

S = StatusLocacao
ORIGEM = "locacao"
GESTAO = frozenset({"administrador", "gerente"})  # desconto acima do limite direto
LINK_MODELOS = "/admin/contratos"
HORAS_DO_RASCUNHO = 24
CAMPOS_DO_FORMULARIO = (
    "periodicidade",
    "plano_especial_id",
    "plano_veiculo_id",
    "periodos",
    "inicio",
    "fim_previsto",
    "desconto_pct",
    "forma_pagamento",
    "parcelamento_mensal",
    "primeiro_vencimento",
    "valor_periodo_centavos",
    "diaria_centavos",
    "caucao_centavos",
    "extras_rascunho",
    "cliente_id",
    "veiculo_id",
    "usado_em",
    "tipo",
    "plano_compra_id",
    "plano_compra_veiculo_id",
    "compra_parcelas",
    "compra_valor_parcela_centavos",
    # ADR 0041, item 5: as regras do veículo congeladas com o plano (LOC-15).
    "caucao_parcelas",
    "franquia_km",
    "km_excedente_centavos",
    "desconto_sem_aprovacao_pct",
    "multa_minima_centavos",
    "prazo_devolucao_caucao_dias",
    "compra_entrada_centavos",
    "compra_adicional_centavos",
    "compra_valor_venda_centavos",
    "compra_juros_mes_pct",
)
# ADR 0041, item 4: a periodicidade da locação sai do período do plano, e o parcelamento do mês,
# do "como paga" (VEI-12).
PERIODICIDADE_DO_PERIODO = {
    "dia": Periodicidade.DIARIA,
    "semana": Periodicidade.SEMANAL,
    "mes": Periodicidade.MENSAL,
}
PARCELAMENTO_DO_COMO_PAGA = {
    "mes_uma_parcela": ParcelamentoMensal.A_VISTA,
    "mes_quatro_semanais": ParcelamentoMensal.QUATRO_SEMANAIS,
    "mes_duas_quinzenais": ParcelamentoMensal.DUAS_QUINZENAIS,
}
# Os tipos de plano do veículo que têm a periodicidade como nome (as locações de antes).
TIPO_DA_PERIODICIDADE: dict[str, str] = {
    Periodicidade.DIARIA: TipoPlano.DIARIA,
    Periodicidade.SEMANAL: TipoPlano.SEMANAL,
    Periodicidade.MENSAL: TipoPlano.MENSAL,
}
PLANO_ESPECIAL_SAIU = "A Nova locação usa os planos do veículo. O plano especial não vale mais."
ESCOLHA_O_PLANO = "Escolha o plano."

# --- LOC-16: locação com intenção de compra (T-420, ADR 0037) ---

COMPRA = TipoLocacao.INTENCAO_COMPRA
SO_O_PLANO = "A locação com intenção de compra usa o valor do plano."
NAO_RENOVA = "A locação com intenção de compra não se renova."
NAO_TROCA = "A locação com intenção de compra não troca de veículo. Encerre esta e abra outra."
SEM_PARCELA_ATRASADA = (
    "Esta locação não tem parcela atrasada. Para encerrar a pedido do cliente, use Cancelar "
    "locação."
)
SEM_MODELO_DA_COMPRA = (
    "Publique o modelo de contrato da locação com intenção de compra antes de confirmar."
)
AVISO_ENCERRAMENTO_DA_COMPRA = "O que foi pago fica como aluguel do período usado."


def e_compra(locacao: Locacao) -> bool:
    """O único teste do tipo (ADR 0037, item 1): os pontos que mudam o fluxo comum o chamam."""
    return locacao.tipo == COMPRA


def finalidade_do_contrato(tipo: str) -> str:
    """LOC-16: a locação pede o modelo publicado da finalidade do seu tipo."""
    return Finalidade.LOCACAO_COMPRA if tipo == COMPRA else Finalidade.LOCACAO


def sem_modelo_da_compra() -> ErroDeRegra:
    """422 `LOC-16`, com o atalho para publicar, como a `IMP-04` (CA-420-03)."""
    return ErroDeRegra("LOC-16", SEM_MODELO_DA_COMPRA, {"link": LINK_MODELOS})


def veiculo_indisponivel() -> Conflito:
    return Conflito("LOC-03", "Veículo indisponível no período")


def sem_modelo_de_contrato() -> ErroDeRegra:
    return ErroDeRegra(
        "IMP-04",
        "Publique um modelo de contrato antes de concluir a locação",
        {"link": LINK_MODELOS},
    )


def transicao_invalida(de: str, para: str) -> TransicaoInvalida:
    return TransicaoInvalida(
        "transicao_locacao",
        f"Não é possível passar de {S(de).label.lower()} para {S(para).label.lower()}.",
        {"de": de, "para": para},
    )


def fuso(filial: Filial) -> str:
    return filial.fuso


def data_local(momento: datetime, filial: Filial) -> date:
    return momento.astimezone(ZoneInfo(fuso(filial))).date()


# --- Montagem: entrada do formulário + preços + impedimentos ---


@dataclass
class Montagem:
    cliente: Cliente
    veiculo: Veiculo
    plano: PlanoEspecial | None
    extras: list[calculo.ItemExtra]
    calculo: calculo.Calculo
    diaria_centavos: int
    preco_periodo_centavos: int
    impedimentos: list[dict[str, Any]] = field(default_factory=list)
    avisos: list[dict[str, Any]] = field(default_factory=list)
    plano_compra: PlanoCompra | None = None  # LOC-16, só as locações de antes
    preco_plano: PrecoDoPlano | None = None  # LOC-01: o plano do veículo, pelo preço do dia
    preco_compra: PrecoDaCompra | None = None  # LOC-16: o plano de compra do veículo
    periodicidade: str = ""
    parcelamento_mensal: str = ""


def _cliente(cliente_id: Any) -> Cliente:
    cliente: Cliente | None = Cliente.objects.filter(pk=cliente_id).first()
    if cliente is None:
        raise ErroDeValidacao({"cliente_id": ["Cliente não encontrado."]})
    return cliente


def _veiculo(veiculo_id: Any) -> Veiculo:
    veiculo: Veiculo | None = Veiculo.objects.filter(pk=veiculo_id).first()
    if veiculo is None:
        raise ErroDeValidacao({"veiculo_id": ["Veículo não encontrado."]})
    return veiculo


def _tipo(dados: dict[str, Any]) -> str:
    return str(dados.get("tipo") or TipoLocacao.COMUM)


def _recusar_fora_do_plano(dados: dict[str, Any], plano: PrecoDaCompra) -> None:
    """LOC-16, CA-420-02: sem desconto, extras, plano especial ou de aluguel, fim escolhido ou
    parcelamento. A periodicidade e os períodos vêm do plano; mandados iguais, passam."""
    erros: dict[str, list[str]] = {}
    for campo in (
        "plano_especial_id",
        "plano_veiculo_id",
        "fim_previsto",
        "parcelamento_mensal",
        "extras",
    ):
        if dados.get(campo):
            erros[campo] = [SO_O_PLANO]
    if Decimal(dados.get("desconto_pct") or 0) != 0:
        erros["desconto_pct"] = [SO_O_PLANO]
    if dados.get("periodicidade") and dados["periodicidade"] != plano.periodicidade:
        erros["periodicidade"] = [SO_O_PLANO]
    if dados.get("periodos") and int(dados["periodos"]) != plano.parcelas:
        erros["periodos"] = [SO_O_PLANO]
    if erros:
        raise ErroDeValidacao(erros)


def _extras(pedidos: list[dict[str, Any]]) -> list[calculo.ItemExtra]:
    ids = [p["extra_id"] for p in pedidos]
    cadastro = {e.pk: e for e in Extra.ativos.filter(pk__in=ids)}
    faltando = [i for i in ids if i not in cadastro]
    if faltando:
        raise ErroDeValidacao({"extras": ["Extra não encontrado ou desativado."]})
    return [
        calculo.ItemExtra(
            extra_id=e.pk,
            nome=e.nome,
            quantidade=int(p.get("quantidade") or 1),
            valor_centavos=e.valor_centavos,
            cobranca=e.cobranca,
        )
        for p in pedidos
        for e in [cadastro[p["extra_id"]]]
    ]


def _desconto_do_plano(plano: PlanoEspecial | None) -> calculo.DescontoDoPlano | None:
    if plano is None or plano.regra != PlanoEspecial.Regra.DESCONTO:
        return None
    return calculo.DescontoDoPlano(
        pct=Decimal(plano.desconto_pct or 0), a_partir_do_periodo=plano.a_partir_do_periodo or 1
    )


# --- Prazo para retirar (LOC-12, AUT-17, T-410, ADR 0035) ---

DIAS_PARA_RETIRAR = 3  # LOC-12, padrão A do produto: corridos, da data de início
HORA_DO_AVISO = 8  # AUT-17, 08:00 no fuso da filial
MOTIVO_NAO_RETIRADA = "Não retirada em 3 dias da data de início"
INICIO_VENCIDO = "O início passou de 3 dias. Mude a data de início para confirmar."


def ultimo_dia_do_inicio(inicio: datetime, filial: Filial) -> date:
    """O último dia para retirar: a data local do início + 3 dias corridos, com o feriado da
    filial contando (`FIL-03` não vale aqui)."""
    return data_local(inicio, filial) + timedelta(days=DIAS_PARA_RETIRAR)


def ultimo_dia_retirada(locacao: Locacao) -> date:
    """LOC-12: a função única do prazo (confirmação, simulação, detalhe e `AUT-17`)."""
    return ultimo_dia_do_inicio(locacao.inicio, locacao.filial)


def inicio_vencido(inicio: datetime, filial: Filial) -> Conflito:
    return Conflito(
        "inicio_vencido",
        INICIO_VENCIDO,
        {
            "inicio": data_local(inicio, filial).isoformat(),
            "ultimo_dia_retirada": ultimo_dia_do_inicio(inicio, filial).isoformat(),
        },
    )


def _outra_locacao_aberta(veiculo: Veiculo, exceto: int | None) -> bool:
    return Locacao.objects.filter(veiculo=veiculo, status__in=ABERTAS).exclude(pk=exceto).exists()


def impedimentos(
    cliente: Cliente,
    veiculo: Veiculo,
    filial: Filial,
    exceto: int | None = None,
    inicio: datetime | None = None,
) -> list[dict[str, Any]]:
    """O que impede confirmar (CLI-05, `cliente_inativo`, CLI-02, FIL-05, LOC-03 e o
    `inicio_vencido` da LOC-12). Desde a T-410, o veículo `reservado` não serve: ele é de uma
    locação `aguardando_retirada` ou de uma troca pendente."""
    lista = clientes_selectors.impedimentos_para_nova_locacao(cliente)
    tipo = veiculo.tipo_veiculo
    if cliente.cnh_categoria not in clientes_selectors.CATEGORIA_POR_TIPO[tipo]:
        exigida = clientes_selectors.EXIGIDA_POR_TIPO[tipo]
        lista.append(
            {"codigo": "CLI-02", "mensagem": f"A CNH do cliente não tem a categoria {exigida}."}
        )
    if veiculo.filial_id != filial.pk:
        lista.append(
            {
                "codigo": "FIL-05",
                "mensagem": "O veículo é de outra filial. Transfira antes de alugar.",
            }
        )
    disponivel = veiculo.status == StatusVeiculo.DISPONIVEL
    if not disponivel or _outra_locacao_aberta(veiculo, exceto):
        lista.append(veiculo_indisponivel().como_dict() | {"detalhes": None})
    if inicio is not None and ultimo_dia_do_inicio(inicio, filial) < relogio.hoje():
        lista.append({"codigo": "inicio_vencido", "mensagem": INICIO_VENCIDO})
    return [{"codigo": i["codigo"], "mensagem": i["mensagem"]} for i in lista]


def avisos(cliente: Cliente, filial: Filial, tipo: str = TipoLocacao.COMUM) -> list[dict[str, Any]]:
    """O que não impede confirmar, mas impede a retirada (CLI-03, CLI-02 vencida, IMP-04). Na
    locação com intenção de compra, sem o modelo dela publicado, o aviso da `LOC-16` (que
    impede confirmar, CA-420-03)."""
    lista: list[dict[str, Any]] = []
    if cliente.status == clientes_selectors.S.INCOMPLETO:
        lista.append(
            {"codigo": "CLI-03", "mensagem": "Complete o cadastro do cliente antes da retirada."}
        )
    hoje = relogio.hoje()
    if clientes_selectors.situacao_da_cnh(cliente.cnh_validade, hoje) == "vencida_impede":
        lista.append(
            {"codigo": "CLI-02", "mensagem": "A CNH do cliente está vencida há mais de 30 dias."}
        )
    if contratos_selectors.modelo_publicado(finalidade_do_contrato(tipo)) is None:
        erro = sem_modelo_da_compra() if tipo == COMPRA else sem_modelo_de_contrato()
        lista.append({"codigo": erro.codigo, "mensagem": erro.mensagem, "link": LINK_MODELOS})
    return lista


def _plano_do_veiculo(dados: dict[str, Any], veiculo: Veiculo, dia: date) -> PrecoDoPlano:
    """LOC-01, VEI-15 (ADR 0041, item 4): o plano ligado escolhido do veículo, pelo preço do
    `dia`. Veículo sem plano ligado: 409 `VEI-15`. Enquanto a Nova locação não manda o plano
    (T-497), a `periodicidade` escolhe o plano do mesmo nome (diária, semanal ou mensal)."""
    veiculos.conferir_aluguel_ligado(veiculo)  # VEI-21
    if dados.get("plano_veiculo_id"):
        return veiculos_selectors.plano_para_locacao(veiculo, dados["plano_veiculo_id"], dia)
    if not veiculos_selectors.planos_para_locacao(veiculo, dia):
        raise veiculos.sem_preco(veiculo)
    tipo = TIPO_DA_PERIODICIDADE.get(dados.get("periodicidade") or "")
    if tipo is None:
        raise ErroDeValidacao({"plano_veiculo_id": [ESCOLHA_O_PLANO]})
    return veiculos_selectors.plano_do_mesmo_tipo(veiculo, tipo, "", dia)


def _parcelamento_do_plano(dados: dict[str, Any], plano: PrecoDoPlano) -> str:
    """VEI-12: o parcelamento do mês sai do "como paga" do plano. O `parcelamento_mensal`
    mandado (o caminho antigo, até a T-497) ou o guardado no rascunho ainda vale: a confirmação
    remonta pelo rascunho, que já aponta para o plano. Trocar o plano no rascunho sem mandar o
    parcelamento volta ao "como paga" do plano novo (`editar_rascunho`)."""
    if plano.periodo != "mes":
        return ""
    if dados.get("parcelamento_mensal"):
        return str(dados["parcelamento_mensal"])
    return str(PARCELAMENTO_DO_COMO_PAGA.get(plano.como_paga, ParcelamentoMensal.A_VISTA))


def _forma_aceita(forma: Any, formas_aceitas: tuple[str, ...]) -> None:
    """VEI-12: a forma de pagamento precisa estar entre as aceitas pelo plano (o Pix automático
    conta como Pix)."""
    if not forma:
        return
    base = "pix" if forma == FormaPagamento.PIX_AUTOMATICO else str(forma)
    if formas_aceitas and base not in formas_aceitas:
        rotulo = FormaPagamento(forma).label if forma in FormaPagamento.values else str(forma)
        raise ErroDeValidacao({"forma_pagamento": [f"Este plano não aceita {rotulo}."]})


def _prazo_minimo(plano: PrecoDoPlano, periodicidade: str, periodos: int) -> None:
    """VEI-12: "Este plano pede no mínimo 12 semanas." (400 em `periodos`)."""
    minimo = plano.prazo_minimo_periodos
    if minimo and periodos < minimo:
        singular, plural = calculo.UNIDADE[Periodicidade(periodicidade)]
        unidade = singular if minimo == 1 else plural
        raise ErroDeValidacao({"periodos": [f"Este plano pede no mínimo {minimo} {unidade}."]})


def montar(
    dados: dict[str, Any],
    filial: Filial,
    *,
    desconto_pct: Decimal | None = None,
    exceto: int | None = None,
) -> Montagem:
    """Preços de hoje (LOC-15) sobre o formulário, pelo plano ligado do veículo (LOC-01, ADR
    0041): valor, caução e as parcelas dela (LOC-04), o dia de atraso (LOC-10) e a multa mínima
    (LOC-12). Não grava nada."""
    cliente = _cliente(dados.get("cliente_id"))
    veiculo = _veiculo(dados.get("veiculo_id"))
    if _tipo(dados) == COMPRA:
        return _montar_compra(dados, filial, cliente, veiculo, exceto)
    if dados.get("plano_especial_id"):
        raise ErroDeValidacao({"plano_especial_id": [PLANO_ESPECIAL_SAIU]})
    plano = _plano_do_veiculo(dados, veiculo, relogio.hoje())
    periodicidade = PERIODICIDADE_DO_PERIODO[plano.periodo]
    parcelamento = _parcelamento_do_plano(dados, plano)
    _forma_aceita(dados.get("forma_pagamento"), plano.formas_aceitas)
    extras = _extras(list(dados.get("extras") or []))
    entrada = calculo.Entrada(
        periodicidade=periodicidade,
        inicio=dados["inicio"],
        fuso=fuso(filial),
        preco_periodo_centavos=plano.valor_centavos,
        diaria_centavos=plano.dia_atraso_centavos,
        caucao_centavos=plano.caucao_centavos,
        periodos=dados.get("periodos"),
        fim_previsto=dados.get("fim_previsto"),
        extras=tuple(extras),
        desconto_pct=Decimal(
            desconto_pct if desconto_pct is not None else dados.get("desconto_pct") or 0
        ),
        parcelamento_mensal=parcelamento,
        primeiro_vencimento=dados.get("primeiro_vencimento"),
        caucao_parcelas=plano.caucao_parcelas,
    )
    conta = calculo.calcular(entrada)
    _prazo_minimo(plano, periodicidade, conta.periodos)
    return Montagem(
        cliente=cliente,
        veiculo=veiculo,
        plano=None,
        extras=extras,
        calculo=conta,
        diaria_centavos=plano.dia_atraso_centavos,
        preco_periodo_centavos=plano.valor_centavos,
        impedimentos=impedimentos(cliente, veiculo, filial, exceto, inicio=dados["inicio"]),
        avisos=avisos(cliente, filial),
        preco_plano=plano,
        periodicidade=periodicidade,
        parcelamento_mensal=parcelamento,
    )


def _montar_compra(
    dados: dict[str, Any],
    filial: Filial,
    cliente: Cliente,
    veiculo: Veiculo,
    exceto: int | None,
) -> Montagem:
    """LOC-16 pelo plano de compra ligado do veículo (VEI-16, ADR 0041): a parcela do cliente
    (moto + adicional), o prazo, a entrada e a caução do plano; o dia de atraso do veículo (base
    da LOC-10 depois de um encerramento). Sem o plano ligado, 409 `VEI-15`. A última parcela
    nasce com a caução abatida."""
    plano = dados.get("compra_da_venda")  # VEN-29 (T-543): as condições da proposta
    if plano is None:
        plano = veiculos_selectors.plano_compra_para_locacao(veiculo)
        _recusar_fora_do_plano(dados, plano)
    entrada = calculo.Entrada(
        periodicidade=plano.periodicidade,
        inicio=dados["inicio"],
        fuso=fuso(filial),
        preco_periodo_centavos=plano.parcela_cliente_centavos,
        diaria_centavos=plano.dia_atraso_centavos,
        caucao_centavos=plano.caucao_centavos,
        periodos=plano.parcelas,
        primeiro_vencimento=dados.get("primeiro_vencimento"),
        compra=True,
        entrada_centavos=plano.entrada_centavos,
    )
    return Montagem(
        cliente=cliente,
        veiculo=veiculo,
        plano=None,
        extras=[],
        calculo=calculo.calcular(entrada),
        diaria_centavos=plano.dia_atraso_centavos,
        preco_periodo_centavos=plano.parcela_cliente_centavos,
        impedimentos=impedimentos(cliente, veiculo, filial, exceto, inicio=dados["inicio"]),
        avisos=avisos(cliente, filial, COMPRA),
        preco_compra=plano,
        periodicidade=plano.periodicidade,
    )


def limite_de_desconto(locacao: Locacao | None = None, veiculo: Veiculo | None = None) -> Decimal:
    """LOC-03: o "desconto sem aprovação" do veículo (VEI-14), congelado na locação; nas
    locações de antes (campo nulo), o da empresa."""
    if locacao is not None and locacao.desconto_sem_aprovacao_pct is not None:
        return Decimal(locacao.desconto_sem_aprovacao_pct)
    if veiculo is not None:
        regras = veiculos_selectors.regras_para_locacao(veiculo)
        return Decimal(regras["desconto_sem_aprovacao_pct"])
    return Decimal(empresas_selectors.configuracao().desconto_sem_aprovacao_pct)


def precisa_aprovacao_desconto(
    desconto_pct: Decimal, usuario: Any, limite: Decimal | None = None
) -> bool:
    """LOC-03: acima do limite do veículo, só o vendedor pede (`APR-01`); gerente e
    administrador dão direto (decisão de 07 out 2026)."""
    if limite is None:
        limite = limite_de_desconto()
    return desconto_pct > limite and getattr(usuario, "perfil", "") not in GESTAO


# --- Rascunho ---


def _preencher(locacao: Locacao, dados: dict[str, Any], montagem: Montagem) -> None:
    locacao.cliente = montagem.cliente
    locacao.veiculo = montagem.veiculo
    compra = montagem.preco_compra
    plano = montagem.preco_plano
    # LOC-16: o tipo e o plano de compra do veículo. No rascunho, os valores do plano escolhido;
    # na confirmação, congelados (LOC-15, CA-420-04). O plano de compra da categoria (as
    # locações de antes) não se escolhe mais (ADR 0041, item 2).
    locacao.tipo = COMPRA if compra is not None else TipoLocacao.COMUM
    locacao.plano_compra = None
    locacao.plano_compra_veiculo_id = (compra.plano_id or None) if compra else None
    locacao.compra_parcelas = compra.parcelas if compra else None
    locacao.compra_valor_parcela_centavos = compra.parcela_cliente_centavos if compra else None
    locacao.compra_entrada_centavos = compra.entrada_centavos if compra else None
    locacao.compra_adicional_centavos = compra.adicional_centavos if compra else None
    locacao.compra_valor_venda_centavos = compra.valor_venda_centavos if compra else None
    locacao.compra_juros_mes_pct = compra.juros_mes_pct if compra else None
    locacao.periodicidade = montagem.periodicidade
    locacao.plano_especial = None
    locacao.plano_veiculo_id = plano.plano_id if plano else None
    # ADR 0041, item 5: as regras do veículo do dia, congeladas na confirmação (LOC-15).
    regras = plano or compra
    locacao.caucao_parcelas = plano.caucao_parcelas if plano else 1
    locacao.franquia_km = plano.franquia_km if plano else None
    locacao.km_excedente_centavos = regras.km_excedente_centavos if regras else 0
    locacao.desconto_sem_aprovacao_pct = plano.desconto_sem_aprovacao_pct if plano else None
    locacao.multa_minima_centavos = regras.multa_minima_centavos if regras else None
    locacao.prazo_devolucao_caucao_dias = regras.prazo_devolucao_caucao_dias if regras else None
    locacao.periodos = montagem.calculo.periodos
    locacao.inicio = dados["inicio"]
    locacao.fim_previsto = montagem.calculo.fim_previsto
    locacao.desconto_pct = Decimal(dados.get("desconto_pct") or 0)
    locacao.forma_pagamento = dados["forma_pagamento"]
    locacao.parcelamento_mensal = montagem.parcelamento_mensal
    locacao.primeiro_vencimento = dados.get("primeiro_vencimento")
    locacao.valor_periodo_centavos = montagem.preco_periodo_centavos
    locacao.diaria_centavos = montagem.diaria_centavos
    locacao.caucao_centavos = montagem.calculo.caucao_centavos
    locacao.extras_rascunho = [
        {"extra_id": e.extra_id, "quantidade": e.quantidade} for e in montagem.extras
    ]
    locacao.usado_em = relogio.agora()


COMPRA_DESLIGADA = (
    "A locação com intenção de compra está desligada em Configurações › Regras de negócio."
)


# LOC-16 (T-543 · 10 e 11): a locação com intenção de compra nasce só pela venda (VEN-29); a Nova
# locação não oferece mais o tipo, com a chave ligada ou desligada.
COMPRA_EM_VENDAS = "A locação com intenção de compra agora começa em Vendas."
RASCUNHO_DA_COMPRA_DESLIGADA = f"{COMPRA_EM_VENDAS} Mude para Comum ou descarte este rascunho."


def compra_ligada() -> bool:
    """LOC-18: a empresa oferece a locação com intenção de compra: a chave ligada e o módulo de
    vendas no plano (T-543 · 12, PLT-12)."""
    return empresas_selectors.locacao_compra_ligada() and empresas_selectors.com_modulo_de_vendas()


def exigir_compra_ligada(tipo: str | None) -> None:
    """LOC-16 (T-543): pela Nova locação, criar, editar ou confirmar uma locação com intenção de
    compra é recusado (409 `LOC-16`), também o rascunho que já existia: ela nasce só pelo "Gerar
    locação" da venda (VEN-29). As abertas seguem."""
    if tipo == COMPRA:
        raise Conflito("LOC-16", RASCUNHO_DA_COMPRA_DESLIGADA)


def compra_desligada_no_rascunho(locacao: Locacao) -> bool:
    """LOC-16, LOC-18 (T-543): o rascunho com intenção de compra que já existia, com a chave ligada
    ou desligada. Ele fica como está (some com 24 h sem uso); a tela trava o tipo e o Confirmar."""
    return locacao.status == S.RASCUNHO and e_compra(locacao)


def criar_rascunho(dados: dict[str, Any], filial: Filial, vendedor: Any) -> Locacao:
    """O código já sai reservado (LOC-2856). Rascunho não ocupa o veículo."""
    exigir_compra_ligada(dados.get("tipo"))
    montagem = montar(dados, filial)
    locacao = Locacao(filial=filial, vendedor=vendedor)
    _preencher(locacao, dados, montagem)
    with transaction.atomic(), auditar(locacao, "locacao.criar", Categoria.OPERACAO):
        clientes_services.travar_para_vincular(locacao.cliente_id)  # CLI-13 (T-517, B2)
        locacao.save()
    return locacao


def _travar(locacao: Locacao | int) -> Locacao:
    pk = locacao if isinstance(locacao, int) else locacao.pk
    travada: Locacao = Locacao.objects.select_for_update().get(pk=pk)
    return travada


def _recarregar(locacao: Locacao) -> None:
    locacao.refresh_from_db()
    locacao._status_salvo = locacao.status


def editar_rascunho(locacao: Locacao, dados: dict[str, Any]) -> Locacao:
    with transaction.atomic():
        travada = _travar(locacao)
        if travada.status != S.RASCUNHO:
            raise transicao_invalida(travada.status, S.RASCUNHO)
        completos = {**_formulario(travada), **dados}
        exigir_compra_ligada(completos.get("tipo"))
        if "plano_veiculo_id" in dados and "parcelamento_mensal" not in dados:
            completos["parcelamento_mensal"] = None  # VEI-12: o "como paga" do plano novo
        montagem = montar(completos, travada.filial, exceto=travada.pk)
        clientes_services.travar_para_vincular(completos["cliente_id"])  # CLI-13 (T-517, B2)
        with auditar(travada, "locacao.editar", Categoria.OPERACAO):
            _preencher(travada, completos, montagem)
            travada.save(update_fields=[*_campos_salvos(), "atualizado_em"])
    _recarregar(locacao)
    return locacao


def _campos_salvos() -> list[str]:
    return [
        c.replace("plano_especial_id", "plano_especial")
        .replace("plano_veiculo_id", "plano_veiculo")
        .replace("plano_compra_veiculo_id", "plano_compra_veiculo")
        .replace("plano_compra_id", "plano_compra")
        .replace("cliente_id", "cliente")
        .replace("veiculo_id", "veiculo")
        for c in CAMPOS_DO_FORMULARIO
    ]


def _formulario(locacao: Locacao) -> dict[str, Any]:
    """O formulário guardado, no formato da entrada (para o PATCH parcial)."""
    return {
        "cliente_id": locacao.cliente_id,
        "veiculo_id": locacao.veiculo_id,
        "periodicidade": locacao.periodicidade,
        "plano_veiculo_id": locacao.plano_veiculo_id,
        "inicio": locacao.inicio,
        "periodos": locacao.periodos,
        "fim_previsto": None,
        "extras": list(locacao.extras_rascunho),
        "desconto_pct": locacao.desconto_pct,
        "forma_pagamento": locacao.forma_pagamento,
        "parcelamento_mensal": locacao.parcelamento_mensal or None,
        "primeiro_vencimento": locacao.primeiro_vencimento,
        "tipo": locacao.tipo,
        "compra_da_venda": _compra_gravada(locacao) if locacao.compra_da_venda else None,
    }


# --- Locação gerada pela venda (LOC-16, VEN-29, VEN-30; T-543) ---


@dataclass(frozen=True)
class CondicoesDaVenda:
    """As condições da proposta (`VEN-30`), congeladas na locação (`LOC-15`)."""

    periodicidade: str
    parcelas: int
    entrada_centavos: int
    juros_mes_pct: Decimal
    parcela_moto_centavos: int
    adicional_centavos: int  # por parcela
    caucao_centavos: int
    valor_venda_centavos: int  # o preço final da venda (VEN-29, ponto 13)


def _preco_das_condicoes(
    condicoes: CondicoesDaVenda, veiculo: Veiculo
) -> veiculos_selectors.PrecoDaCompra:
    regras = veiculos_selectors.regras_para_locacao(veiculo)
    return veiculos_selectors.PrecoDaCompra(
        plano_id=0,
        periodicidade=condicoes.periodicidade,
        parcelas=condicoes.parcelas,
        entrada_centavos=condicoes.entrada_centavos,
        parcela_moto_centavos=condicoes.parcela_moto_centavos,
        adicional_centavos=condicoes.adicional_centavos,
        parcela_cliente_centavos=condicoes.parcela_moto_centavos + condicoes.adicional_centavos,
        caucao_centavos=condicoes.caucao_centavos,
        valor_venda_centavos=condicoes.valor_venda_centavos,
        juros_mes_pct=condicoes.juros_mes_pct,
        dia_atraso_centavos=regras["dia_atraso_centavos"],
        multa_minima_centavos=regras["multa_minima_centavos"],
        km_excedente_centavos=regras["km_excedente_centavos"],
        prazo_devolucao_caucao_dias=regras["prazo_devolucao_caucao_dias"],
    )


def _compra_gravada(locacao: Locacao) -> veiculos_selectors.PrecoDaCompra | None:
    """As condições da venda pelos `compra_*` da locação (para refazer a montagem)."""
    if locacao.veiculo is None or locacao.compra_parcelas is None:
        return None
    adicional = int(locacao.compra_adicional_centavos or 0)
    condicoes = CondicoesDaVenda(
        periodicidade=locacao.periodicidade,
        parcelas=int(locacao.compra_parcelas),
        entrada_centavos=int(locacao.compra_entrada_centavos or 0),
        juros_mes_pct=Decimal(locacao.compra_juros_mes_pct or 0),
        parcela_moto_centavos=int(locacao.compra_valor_parcela_centavos or 0) - adicional,
        adicional_centavos=adicional,
        caucao_centavos=int(locacao.caucao_centavos or 0),
        valor_venda_centavos=int(locacao.compra_valor_venda_centavos or 0),
    )
    return _preco_das_condicoes(condicoes, locacao.veiculo)


def criar_locacao_da_venda(
    *,
    filial: Filial,
    cliente_id: int,
    veiculo_id: int,
    vendedor: Any,
    usuario: Any,
    venda_codigo: str,
    condicoes: CondicoesDaVenda,
) -> Locacao:
    """`LOC-16`, `VEN-29` (T-543): o "Gerar locação" da venda cria e confirma a locação com
    intenção de compra, já em `aguardando_retirada`, na transação de quem chama. É o único
    caminho que cria o tipo. A chave (409 `LOC-18`) e o modelo publicado (422 `LOC-16`) ainda
    valem; o veículo e o cliente vêm conferidos pela venda."""
    if not compra_ligada():
        raise Conflito("LOC-18", COMPRA_DESLIGADA)
    if contratos_selectors.modelo_publicado(Finalidade.LOCACAO_COMPRA) is None:
        raise sem_modelo_da_compra()
    veiculo = Veiculo.objects.get(pk=veiculo_id)
    dados: dict[str, Any] = {
        "tipo": COMPRA,
        "cliente_id": cliente_id,
        "veiculo_id": veiculo_id,
        "inicio": relogio.agora(),
        "forma_pagamento": "pix",
        "desconto_pct": Decimal("0.00"),
        "compra_da_venda": _preco_das_condicoes(condicoes, veiculo),
    }
    montagem = montar(dados, filial)
    locacao = Locacao(filial=filial, vendedor=vendedor, compra_da_venda=True)
    _preencher(locacao, dados, montagem)
    with auditar(
        locacao, "locacao.criar", Categoria.OPERACAO, motivo=f"Gerada pela {venda_codigo}"
    ):
        locacao.save()
    return confirmar(locacao, usuario, pela_venda=True)


def cancelar_rascunhos_sem_uso() -> int:
    """Rascunho sem uso por 24 h vai para `cancelada` (só o evento do cancelamento)."""
    limite = relogio.agora() - timedelta(hours=HORAS_DO_RASCUNHO)
    cancelados = 0
    for pk in Locacao.objects.filter(status=S.RASCUNHO, usado_em__lt=limite).values_list(
        "pk", flat=True
    ):
        with transaction.atomic():
            travada = _travar(pk)
            if travada.status != S.RASCUNHO or (travada.usado_em or limite) >= limite:
                continue
            travada.cancelada_em = relogio.agora()
            travada.motivo_cancelamento = "Rascunho sem uso por 24 horas"
            estados.transicionar(
                travada,
                S.CANCELADA,
                motivo=travada.motivo_cancelamento,
                acao="locacao.cancelar_rascunho",
                mais_campos=("cancelada_em", "motivo_cancelamento"),
            )
            cancelados += 1
    return cancelados


# --- Confirmação ---


def _primeiro_impedimento(lista: list[dict[str, Any]]) -> Exception | None:
    for item in lista:
        if item["codigo"] not in ("LOC-03", "inicio_vencido"):
            return ErroDeRegra(item["codigo"], item["mensagem"])
    if lista:
        return veiculo_indisponivel()
    return None


def _origem(locacao: Locacao) -> financeiro.Origem:
    return financeiro.Origem(ORIGEM, locacao.pk, locacao.codigo)


def _contas(locacao: Locacao, conta: calculo.Calculo) -> list[financeiro.NovaConta]:
    """As parcelas, a caução (LOC-04: à vista, uma conta; parcelada, uma por vencimento, a 1ª na
    retirada) e, na compra, a entrada na retirada (LOC-16)."""
    total = len(conta.parcelas)
    contas = [
        financeiro.NovaConta(
            tipo="parcela",
            vencimento=p.vencimento,
            valor_centavos=p.valor_centavos,
            numero_parcela=p.numero,
            total_parcelas=total,
        )
        for p in conta.parcelas
    ]
    # LOC-16: na compra, a caução é abatida na última parcela.
    observacao = "Abatida na última parcela" if e_compra(locacao) else "Devolver na entrega"
    caucoes = conta.caucoes or [
        calculo.Parcela(1, conta.parcelas[0].vencimento, conta.caucao_centavos)
    ]
    parcelada = len(caucoes) > 1
    for caucao in caucoes:
        contas.append(
            financeiro.NovaConta(
                tipo="caucao",
                vencimento=caucao.vencimento,
                valor_centavos=caucao.valor_centavos,
                numero_parcela=caucao.numero if parcelada else None,
                total_parcelas=len(caucoes) if parcelada else None,
                observacao=observacao,
            )
        )
    if conta.entrada_centavos:
        contas.append(
            financeiro.NovaConta(
                tipo="entrada",
                vencimento=conta.parcelas[0].vencimento,
                valor_centavos=conta.entrada_centavos,
                observacao="Entrada da locação com compra",
            )
        )
    # A última parcela de R$ 0,00 da compra (caução maior que a parcela, LOC-16) não nasce:
    # `financeiro` não cria conta zerada; ela conta como paga na quitação (`parcelas_pagas`).
    return contas


def confirmar(
    locacao: Locacao,
    usuario: Any,
    primeiro_vencimento: date | None = None,
    *,
    pela_venda: bool = False,
) -> Locacao:
    """`rascunho` → `aguardando_retirada`. Na mesma transação: preços de hoje congelados
    (LOC-15), contas a receber (parcelas e caução) à espera da retirada (LOC-05), comissão
    `pendente` (FIN-09), reserva do veículo com qualquer data de início (T-410), com desconto
    acima do limite o pedido `APR-01` e, na 1ª locação da empresa, a implantação concluída
    (IMP-01). Com o prazo para retirar já passado, 409 `inicio_vencido` antes de tudo (LOC-12).
    Confirmada no último dia depois das 08:00, o aviso da `AUT-17` sai na hora."""
    with transaction.atomic():
        travada = _travar(locacao)
        if travada.status != S.RASCUNHO:
            raise transicao_invalida(travada.status, S.AGUARDANDO_RETIRADA)
        if ultimo_dia_retirada(travada) < relogio.hoje():
            raise inicio_vencido(travada.inicio, travada.filial)
        # LOC-16 (CA-420-03): sem o modelo da compra publicado, antes de tudo o mais.
        compra = e_compra(travada)
        if pela_venda:  # VEN-29 (T-543): o único caminho da compra; a chave ainda vale
            if not compra_ligada():
                raise Conflito("LOC-18", COMPRA_DESLIGADA)
        else:
            exigir_compra_ligada(travada.tipo)  # LOC-16: a Nova locação só tem a comum
        if compra and contratos_selectors.modelo_publicado(Finalidade.LOCACAO_COMPRA) is None:
            raise sem_modelo_da_compra()
        if travada.veiculo_id is not None:
            # A mesma linha que a movimentação trava ao iniciar: uma espera a outra (ADR 0028).
            veiculos.travar(travada.veiculo)
        dados = _formulario(travada)
        if primeiro_vencimento is not None:
            dados["primeiro_vencimento"] = primeiro_vencimento
        pedido_pct = Decimal(travada.desconto_pct)
        # LOC-03: o limite do veículo (VEI-14), o mesmo que a confirmação congela.
        limite = limite_de_desconto(veiculo=travada.veiculo)
        pendente = precisa_aprovacao_desconto(pedido_pct, usuario, limite)
        montagem = montar(
            dados,
            travada.filial,
            desconto_pct=Decimal("0.00") if pendente else pedido_pct,
            exceto=travada.pk,
        )
        erro = _primeiro_impedimento(montagem.impedimentos)
        if erro is not None and not isinstance(erro, Conflito):
            raise erro
        if not compra and contratos_selectors.modelo_publicado() is None:
            raise sem_modelo_de_contrato()
        if erro is not None:
            raise erro

        _preencher(travada, dados, montagem)
        travada.precos_de = relogio.hoje()
        travada.primeiro_vencimento = montagem.calculo.parcelas[0].vencimento
        if pendente:
            travada.desconto_pct = Decimal("0.00")
            travada.desconto_pedido_pct = pedido_pct
            travada.desconto_status = StatusDesconto.PENDENTE
        try:
            with transaction.atomic():
                estados.transicionar(
                    travada,
                    S.AGUARDANDO_RETIRADA,
                    acao="locacao.confirmar",
                    regra="LOC-15",
                    mais_campos=(
                        *_campos_salvos(),
                        "precos_de",
                        "desconto_pedido_pct",
                        "desconto_status",
                    ),
                )
        except IntegrityError as erro_banco:
            raise veiculo_indisponivel() from erro_banco

        for item in montagem.extras:
            ExtraLocacao.objects.create(
                locacao=travada,
                extra_id=item.extra_id,
                nome=item.nome,
                quantidade=item.quantidade,
                valor_centavos=item.valor_centavos,
                cobranca=item.cobranca,
            )
        TrechoLocacao.objects.create(
            locacao=travada,
            veiculo=travada.veiculo,
            inicio=travada.inicio,
            valor_periodo_centavos=travada.valor_periodo_centavos,
            diaria_centavos=travada.diaria_centavos,
        )
        financeiro.criar_contas(
            _origem(travada),
            filial_id=travada.filial_id,
            cliente_id=travada.cliente_id,
            contas=_contas(travada, montagem.calculo),
            aguarda_retirada=True,
        )
        financeiro.lancar_comissao(
            _origem(travada),
            usuario_id=travada.vendedor_id,
            valor_centavos=empresas_selectors.configuracao().comissao_locacao_centavos,
        )
        # T-410: reserva com qualquer início. O veículo já está travado, e a simulação recusou
        # o que não está `disponivel` (LOC-03).
        veiculos.transicionar(
            travada.veiculo,
            StatusVeiculo.RESERVADO,
            origem=veiculos.OrigemDaMudanca(ORIGEM, travada.pk, travada.codigo),
            motivo=f"Reserva da {travada.codigo}",
        )
        if pendente:
            _pedir_desconto(travada, usuario, pedido_pct)
        plataforma.concluir_implantacao(travada)
        plataforma.contar_locacao()  # o total do painel da plataforma (IMP-05, T-525)
        if _no_ultimo_dia_depois_do_aviso(travada):
            transaction.on_commit(lambda: avisar_nao_retirada(travada))
    _recarregar(locacao)
    return locacao


def _no_ultimo_dia_depois_do_aviso(locacao: Locacao) -> bool:
    """CA-410-17: confirmada no último dia, depois das 08:00 da filial, o aviso não espera."""
    agora = relogio.agora().astimezone(ZoneInfo(fuso(locacao.filial)))
    return ultimo_dia_retirada(locacao) == agora.date() and agora.hour >= HORA_DO_AVISO


def _pct(valor: Decimal) -> str:
    """ "8%", "5%", "7,5%"."""
    return f"{valor.normalize():f}".replace(".", ",") + "%"


def _pedir_desconto(locacao: Locacao, usuario: Any, pct: Decimal) -> None:
    # T-201: o desconto de um período (tabela − com desconto), que a tela mostra e a APR-12
    # soma; antes era o desconto de todos os períodos.
    entrada = _entrada_congelada(locacao, pct)
    tabela = calculo.preco_com_descontos(_entrada_congelada(locacao, Decimal("0")), 1)
    com_desconto = calculo.preco_com_descontos(entrada, 1)
    desconto = tabela - com_desconto
    primeiro_nome = (getattr(usuario, "nome", "") or "").split(" ")[0]
    resumo = aprovacoes.Resumo(
        [
            ("Preço de tabela", formatar_reais(tabela)),
            ("Com desconto", formatar_reais(com_desconto)),
            ("Desconto", f"{formatar_reais(desconto)} · {_pct(pct)}"),
        ],
        f"O limite de {primeiro_nome} é {_pct(limite_de_desconto(locacao))}."
        if primeiro_nome
        else None,
    )
    ref = aprovacoes.pedir(
        tipo="APR-01",
        origem_tipo=ORIGEM,
        origem_id=locacao.pk,
        origem_codigo=locacao.codigo,
        filial_id=locacao.filial_id,
        solicitante=usuario,
        titulo="Desconto acima do limite",
        detalhe=f"{locacao.codigo} · {locacao.cliente.nome} · desconto de {pct}%".replace(".", ","),
        pct=pct,
        valor_centavos=desconto,
        dados={"desconto_pct": str(pct)},
        resumo=resumo,
    )
    locacao.pedido_desconto_id = ref.id
    locacao.save(update_fields=["pedido_desconto_id", "atualizado_em"])


def _entrada_congelada(locacao: Locacao, desconto_pct: Decimal) -> calculo.Entrada:
    """Os preços congelados na confirmação, para refazer as parcelas (APR-01)."""
    extras = tuple(
        calculo.ItemExtra(e.extra_id, e.nome, e.quantidade, e.valor_centavos, e.cobranca)
        for e in locacao.extras.all()
    )
    return calculo.Entrada(
        periodicidade=locacao.periodicidade,
        inicio=locacao.inicio,
        fuso=fuso(locacao.filial),
        preco_periodo_centavos=locacao.valor_periodo_centavos,
        diaria_centavos=locacao.diaria_centavos,
        caucao_centavos=locacao.caucao_centavos,
        periodos=locacao.periodos,
        desconto_do_plano=_desconto_do_plano(locacao.plano_especial),
        extras=extras,
        desconto_pct=desconto_pct,
        parcelamento_mensal=locacao.parcelamento_mensal,
        primeiro_vencimento=locacao.primeiro_vencimento,
        caucao_parcelas=locacao.caucao_parcelas,
    )


def calculo_congelado(locacao: Locacao) -> calculo.Calculo:
    return calculo.calcular(_entrada_congelada(locacao, Decimal(locacao.desconto_pct)))


def aplicar_decisao_desconto(locacao_id: int, status: str, motivo: str) -> None:
    """Volta do `APR-01`. Aprovado: as parcelas em aberto são refeitas com o desconto. Recusado:
    o desconto fica 0 e o vendedor é avisado com o motivo. Cancelado: o desconto fica 0."""
    with transaction.atomic():
        if not Locacao.objects.filter(pk=locacao_id).exists():
            return
        travada = _travar(locacao_id)
        if travada.desconto_status != StatusDesconto.PENDENTE:
            return
        if status == "aprovado":
            pct = Decimal(travada.desconto_pedido_pct or 0)
            novo = calculo.calcular(_entrada_congelada(travada, pct))
            por_numero = {p.numero: p.valor_centavos for p in novo.parcelas}
            for conta in financeiro_selectors.contas_da_origem(ORIGEM, travada.pk).filter(
                tipo="parcela", status="aberta"
            ):
                if conta.numero_parcela in por_numero:
                    financeiro.ajustar_valor(
                        conta,
                        por_numero[conta.numero_parcela],
                        motivo=f"Desconto de {pct}% aprovado".replace(".", ","),
                        regra="APR-01",
                    )
            novo_status, acao = StatusDesconto.APROVADO, "locacao.aprovar_desconto"
            travada.desconto_pct = pct
        elif status == "recusado":
            novo_status, acao = StatusDesconto.RECUSADO, "locacao.recusar_desconto"
        else:
            novo_status, acao = StatusDesconto.CANCELADO, "locacao.cancelar_desconto"
        with auditar(travada, acao, Categoria.OPERACAO, motivo=motivo, regra="APR-01"):
            travada.desconto_status = novo_status
            travada.save(update_fields=["desconto_pct", "desconto_status", "atualizado_em"])
        if novo_status == StatusDesconto.RECUSADO:
            avisar(
                [travada.vendedor_id],
                tipo="desconto_recusado",
                titulo=f"Desconto da {travada.codigo} recusado: {motivo}"[:200],
                link=f"/locacoes/{travada.pk}",
            )


# --- Ativação: vistoria de saída + contrato assinado + 1º pagamento, em qualquer ordem ---


PASSOS_DA_RETIRADA = {
    "vistoria_saida_ok_em": "vistoria de saída",
    "contrato_assinado_em": "assinatura do contrato",
    "primeiro_pagamento_em": "1º pagamento",
}


def verificar_ativacao(locacao: Locacao | int, passo: str | None = None) -> bool:
    """LOC-17: com os três passos, em qualquer ordem, `aguardando_retirada` → `ativa`, sem botão.
    Na mesma transação o veículo vira `alugado`, a comissão fica `confirmada` (FIN-09), as
    contas passam a seguir o calendário com o dia da retirada (LOC-05, FIN-03, ADR 0035) e fica
    o evento "Retirada" (`locacao.retirada`), com quem concluiu o último passo (o ator da
    requisição; o Sistema na assinatura e no webhook). `passo` é o campo que acabou de se
    cumprir; sem ele, vale o mais recente dos três."""
    with transaction.atomic():
        travada = _travar(locacao)
        if travada.status != S.AGUARDANDO_RETIRADA:
            return False
        momentos = {campo: getattr(travada, campo) for campo in PASSOS_DA_RETIRADA}
        if any(momento is None for momento in momentos.values()):
            return False
        campo_do_ultimo = (
            passo
            if passo is not None and passo in PASSOS_DA_RETIRADA
            else max(momentos, key=lambda campo: momentos[campo])
        )
        ultimo = PASSOS_DA_RETIRADA[campo_do_ultimo]
        _retirar(travada, f"Retirada. Último passo: {ultimo}")
    if isinstance(locacao, Locacao):
        _recarregar(locacao)
    return True


def _retirar(travada: Locacao, motivo: str, *, a_mao: bool = False, por_motivo: str = "") -> None:
    """A operação da retirada (LOC-17), a mesma nas duas formas: locação `ativa` com o evento
    "Retirada" (`locacao.retirada`), veículo `alugado`, comissão confirmada (FIN-09) e as contas
    liberadas com o dia da retirada (LOC-05). Na à mão, a 1ª parcela e a caução em aberto antes
    passam a vencer nesse dia. Chamar com a locação travada, numa transação."""
    agora = relogio.agora()
    dia = data_local(agora, travada.filial)
    travada.retirada_em = agora
    travada.retirada_a_mao = a_mao
    travada.retirada_motivo = por_motivo[:200]
    estados.transicionar(
        travada,
        S.ATIVA,
        motivo=motivo,
        acao="locacao.retirada",
        regra="LOC-17",
        mais_campos=("retirada_em", "retirada_a_mao", "retirada_motivo"),
    )
    veiculos.transicionar(
        travada.veiculo,
        StatusVeiculo.ALUGADO,
        origem=veiculos.OrigemDaMudanca(ORIGEM, travada.pk, travada.codigo),
        motivo=f"Retirada da {travada.codigo}",
    )
    financeiro.confirmar_comissao(_origem(travada))
    if a_mao:
        financeiro.vencer_na_retirada(_origem(travada), dia)
    financeiro.liberar_contas_da_retirada(_origem(travada), dia)
    if e_compra(travada):
        # VEN-29 (T-523): a locação com intenção de compra é uma venda, que nasce aqui.
        publicar(
            "locacoes.compra_retirada",
            locacao_id=travada.pk,
            codigo=travada.codigo,
            filial_id=travada.filial_id,
            cliente_id=travada.cliente_id,
            veiculo_id=travada.veiculo_id,
            vendedor_id=travada.vendedor_id,
            valor_venda_centavos=valor_de_venda(travada),
            retirada_em=agora,
        )
        quitar_se_pago(travada.pk)  # LOC-16: todas as parcelas pagas antes da retirada


def valor_de_venda(locacao: Locacao) -> int | None:
    """VEN-29: o valor de venda do veículo gravado na locação na confirmação (VEI-16). As
    locações de antes do plano do veículo não o têm: vale o valor de venda do veículo."""
    if locacao.compra_valor_venda_centavos is not None:
        return int(locacao.compra_valor_venda_centavos)
    valor = locacao.veiculo.valor_venda_centavos if locacao.veiculo_id else None
    return int(valor) if valor is not None else None


def vistoria_saida_pendente() -> Conflito:
    return Conflito("vistoria_saida_pendente", "Faça a vistoria de saída antes da retirada.")


def passos_que_faltam(locacao: Locacao) -> list[str]:
    """Os passos da retirada ainda não cumpridos, pelo nome ("assinatura do contrato")."""
    return [nome for campo, nome in PASSOS_DA_RETIRADA.items() if getattr(locacao, campo) is None]


def registrar_retirada(locacao: Locacao, motivo: str) -> Locacao:
    """ "Registrar retirada" (LOC-17, decisão do dono de 11 nov 2026): a retirada à mão, antes da
    assinatura ou do 1º pagamento. Só `aguardando_retirada` (409 `transicao_locacao`), sempre com
    a vistoria de saída concluída (409 `vistoria_saida_pendente`) e com motivo (400). O perfil
    (administrador e gerente da filial) é conferido na view. O que faltava fica como pendência
    da locação `ativa`, e a retirada sozinha não roda de novo."""
    motivo = (motivo or "").strip()
    if not motivo:
        raise ErroDeValidacao({"motivo": ["Informe o motivo."]})
    with transaction.atomic():
        travada = _travar(locacao)
        if travada.status != S.AGUARDANDO_RETIRADA:
            raise transicao_invalida(travada.status, S.ATIVA)
        if travada.vistoria_saida_ok_em is None:
            raise vistoria_saida_pendente()
        faltam = passos_que_faltam(travada)
        if not faltam:  # os três feitos: a retirada sozinha já devia ter acontecido
            verificar_ativacao(travada.pk)
        else:
            _retirar(
                travada,
                f"Retirada registrada à mão. Motivo: {motivo}. Faltava: {' e '.join(faltam)}",
                a_mao=True,
                por_motivo=motivo,
            )
    _recarregar(locacao)
    return locacao


def _registrar_condicao(locacao_id: int, campo: str, momento: datetime, acao: str) -> bool:
    """Grava o passo e, em `aguardando_retirada`, tenta a retirada sozinha. Depois da retirada à
    mão (LOC-17), o passo que faltava ainda se grava, só para sair das pendências: a retirada
    não acontece de novo."""
    with transaction.atomic():
        travada = _travar(locacao_id)
        if getattr(travada, campo) is not None:
            return False
        pendente = travada.retirada_a_mao and travada.status in ABERTAS
        if travada.status != S.AGUARDANDO_RETIRADA and not pendente:
            return False
        with auditar(travada, acao, Categoria.OPERACAO):
            setattr(travada, campo, momento)
            travada.save(update_fields=[campo, "atualizado_em"])
        if pendente:
            return False
        return verificar_ativacao(travada.pk, passo=campo)


def registrar_vistoria_saida(
    locacao: Locacao, *, km: int, concluida_em: datetime | None = None
) -> bool:
    """Chamado por `vistorias` ao concluir a saída (T-016). Fora de `aguardando_retirada`: 409."""
    with transaction.atomic():
        travada = _travar(locacao)
        if travada.status != S.AGUARDANDO_RETIRADA:
            raise transicao_invalida(travada.status, S.ATIVA)
        if travada.km_saida != km:
            travada.km_saida = km
            travada.save(update_fields=["km_saida", "atualizado_em"])
        ativou = _registrar_condicao(
            travada.pk,
            "vistoria_saida_ok_em",
            concluida_em or relogio.agora(),
            "locacao.vistoria_saida",
        )
    _recarregar(locacao)
    return ativou


def registrar_contrato_assinado(locacao_id: int, assinado_em: datetime | None) -> bool:
    """Assinante de `contratos.contrato_assinado` (o aditivo não conta)."""
    return _registrar_condicao(
        locacao_id,
        "contrato_assinado_em",
        assinado_em or relogio.agora(),
        "locacao.contrato_assinado",
    )


def registrar_pagamento(locacao_id: int) -> bool:
    """Assinante de `financeiro.parcela_paga`: 1ª parcela **e** caução pagas."""
    momento = financeiro_selectors.primeiro_pagamento_em(ORIGEM, locacao_id)
    if momento is None:
        return False
    return _registrar_condicao(
        locacao_id, "primeiro_pagamento_em", momento, "locacao.primeiro_pagamento"
    )


# --- Atraso (LOC-10, LOC-11, FIL-03) ---


def _tolerancia() -> timedelta:
    return timedelta(minutes=empresas_selectors.configuracao().tolerancia_atraso_minutos)


def _feriados(filial: Filial, de: datetime, ate: datetime) -> set[date]:
    return set(
        filial.feriados.filter(
            ativo=True,
            data__gte=data_local(de, filial) - timedelta(days=1),
            data__lte=data_local(ate, filial) + timedelta(days=400),
        ).values_list("data", flat=True)
    )


def atraso_desde(locacao: Locacao, fim_previsto: datetime, momento: datetime) -> fim.Atraso:
    filial = locacao.filial
    return fim.calcular_atraso(
        fim_previsto,
        momento,
        tolerancia=_tolerancia(),
        horario=filial.horario or {},
        feriados=_feriados(filial, min(fim_previsto, momento), max(fim_previsto, momento)),
        fuso=fuso(filial),
        diaria_centavos=locacao.diaria_centavos,
    )


def fim_da_devolucao(locacao: Locacao) -> datetime | None:
    """De quando corre o atraso da devolução (LOC-10). Na comum, o fim previsto. Na locação com
    intenção de compra, o fim previsto não pede devolução (LOC-16, CA-420-10): só o encerramento
    aprovado pede, e o atraso corre depois do dia do encerramento (o fim desse dia, no fuso da
    filial). Sem encerramento, `None`: não há devolução a atrasar."""
    if not e_compra(locacao):
        return locacao.fim_previsto
    if locacao.encerramento_antecipado_aprovado_em is None or locacao.cancelamento_data is None:
        return None
    return datetime.combine(
        locacao.cancelamento_data, time(23, 59, 59), tzinfo=ZoneInfo(fuso(locacao.filial))
    )


def calcular_atraso(locacao: Locacao, momento: datetime | None = None) -> dict[str, Any]:
    """`{dias, valor_centavos}` se a devolução for em `momento` (padrão agora), usado no acerto
    (T-016). Soma o atraso que já corria quando a locação atrasada foi renovada (LOC-08)."""
    momento = momento or relogio.agora()
    referencia = fim_da_devolucao(locacao)
    if referencia is None:  # LOC-16: sem devolução pedida, sem atraso
        return {"dias": 0, "valor_centavos": 0, "devolucao_considerada_em": momento}
    atual = atraso_desde(locacao, referencia, momento)
    return {
        "dias": atual.dias + locacao.atraso_anterior_dias,
        "valor_centavos": atual.valor_centavos + locacao.atraso_anterior_centavos,
        "devolucao_considerada_em": atual.devolucao_considerada_em,
    }


def marcar_devolucoes_atrasadas(agora: datetime | None = None) -> int:
    """AUT-02 (de hora em hora): `ativa` → `devolucao_atrasada` no dia seguinte ao fim
    previsto, quando a devolução feita agora já teria atraso (LOC-10, LOC-11). Idempotente."""
    agora = agora or relogio.agora()
    marcadas = 0
    # LOC-16 (CA-420-10): a locação com intenção de compra não atrasa pelo fim previsto; só
    # depois do dia de um encerramento aprovado (`fim_da_devolucao`).
    candidatas = (
        Locacao.objects.filter(status=S.ATIVA)
        .filter(
            Q(tipo=TipoLocacao.COMUM, fim_previsto__lt=agora - _tolerancia())
            | Q(
                tipo=COMPRA,
                encerramento_antecipado_aprovado_em__isnull=False,
                cancelamento_data__lt=timezone.localdate(agora),
            )
        )
        .values_list("pk", flat=True)
    )
    for pk in candidatas:
        with transaction.atomic():
            travada = _travar(pk)
            if travada.status != S.ATIVA:
                continue
            referencia = fim_da_devolucao(travada)
            if referencia is None:
                continue
            if data_local(agora, travada.filial) <= data_local(referencia, travada.filial):
                continue
            atraso = atraso_desde(travada, referencia, agora)
            if atraso.dias == 0:
                continue
            estados.transicionar(
                travada,
                S.DEVOLUCAO_ATRASADA,
                motivo="Passou do fim previsto e da tolerância sem devolução",
                acao="locacao.marcar_atraso",
                regra="LOC-10",
            )
            marcadas += 1
    return marcadas


# --- AUT-01: lembrete de devolução ---

LEMBRETE_DE_DEVOLUCAO = "locacao.lembrar_devolucao"


def endereco_da_devolucao(filial: Filial) -> str:
    """O endereço do modelo 11 do WhatsApp: "Av. Bezerra de Menezes, 1200, São Gerardo,
    Fortaleza"."""
    partes = [filial.logradouro, filial.numero, filial.complemento, filial.bairro, filial.cidade]
    return ", ".join(p for p in partes if p)


def texto_do_lembrete(locacao: Locacao) -> str:
    """Modelo `lembrete_devolucao` (`docs/qa/criterios/whatsapp.md`, modelo 11), com o horário
    do fim previsto no fuso da filial."""
    horario = locacao.fim_previsto.astimezone(ZoneInfo(fuso(locacao.filial)))
    return (
        f"Olá, {locacao.cliente.nome.split()[0]}. {nome_da_empresa()} informa: hoje é o dia da "
        f"devolução da {locacao.codigo}, às {horario:%H:%M}, no endereço "
        f"{endereco_da_devolucao(locacao.filial)}. Para mudar o horário, ligue para a loja."
    )


def _ja_lembrada(locacao: Locacao) -> bool:
    return EventoAuditoria.objects.filter(
        objeto_tipo="locacao", objeto_id=locacao.pk, acao=LEMBRETE_DE_DEVOLUCAO
    ).exists()


def lembrar_devolucoes(agora: datetime | None = None) -> int:
    """AUT-01 (08:00): o lembrete à locação `ativa` com o fim previsto hoje, no fuso da filial.
    Por e-mail quando o cliente tem e-mail (na fase 1, nada vai ao cliente pelo WhatsApp, ADR
    0034); pelo WhatsApp, com o mesmo texto, só com `GIRO_WHATSAPP_CLIENTE_FINAL` ligada e
    celular. Sem canal, nada sai, e o evento guarda o canal vazio (`email`, `whatsapp` ou
    `whatsapp_email` quando sai pelos dois). Uma vez por locação: o evento
    `locacao.lembrar_devolucao` marca a lembrada, e a renovação que muda o fim não lembra de
    novo. Devolve quantas foram lembradas."""
    agora = agora or relogio.agora()
    lembradas = 0
    candidatas = Locacao.objects.filter(
        status=S.ATIVA,
        tipo=TipoLocacao.COMUM,  # LOC-16: a compra não devolve no fim previsto
        fim_previsto__gte=agora - timedelta(days=1),
        fim_previsto__lt=agora + timedelta(days=2),
    ).values_list("pk", flat=True)
    for pk in candidatas:
        with transaction.atomic():
            travada = _travar(pk)
            filial = travada.filial
            if travada.status != S.ATIVA or _ja_lembrada(travada):
                continue
            if data_local(travada.fim_previsto, filial) != data_local(agora, filial):
                continue
            cliente = travada.cliente
            texto = texto_do_lembrete(travada)
            canais = []
            if cliente.celular and whatsapp_ao_cliente_final():
                enviar_whatsapp(cliente.celular, texto)
                canais.append("whatsapp")
            if cliente.email:
                send_mail(
                    subject=f"{nome_da_empresa()}: lembrete de devolução",
                    message=texto,
                    from_email=financeiro.remetente(),
                    recipient_list=[cliente.email],
                )
                canais.append("email")
            canal = "_".join(canais)
            registrar_evento(
                LEMBRETE_DE_DEVOLUCAO,
                Categoria.OPERACAO,
                objeto=travada,
                depois={"canal": canal},
                regra="AUT-01",
            )
            lembradas += 1
    return lembradas


# --- Renovação (LOC-08, LOC-15) ---


def _sem_cancelamento_em_curso(locacao: Locacao) -> None:
    if locacao.cancelamento_status in (StatusDesconto.PENDENTE, StatusDesconto.APROVADO):
        raise Conflito(
            "cancelamento_em_andamento",
            "Esta locação tem um cancelamento pedido ou aprovado.",
            {"cancelamento": locacao.cancelamento_status},
        )


@dataclass(frozen=True)
class Renovacao:
    calculo: calculo.Calculo
    preco_periodo_centavos: int  # sem descontos, como o congelado na confirmação (base do LOC-12)
    diaria_centavos: int
    inicio: datetime  # onde começa o período novo
    atraso: fim.Atraso  # o atraso até a renovação, que continua cobrado no acerto (LOC-08)
    extras_centavos: dict[int, int]  # extra_id → valor de hoje


def _inicio_da_renovacao(locacao: Locacao, agora: datetime) -> tuple[datetime, fim.Atraso]:
    """LOC-08: dentro do prazo (fim previsto mais a tolerância, LOC-10, LOC-11), o período novo
    começa no fim previsto antigo. Depois do prazo, mesmo com a locação ainda `ativa`, começa na
    hora da renovação, e o atraso até ali fica guardado para o acerto: nenhum dia é pago duas
    vezes."""
    atraso = atraso_desde(locacao, locacao.fim_previsto, agora)
    if atraso.dias == 0:
        return locacao.fim_previsto, atraso
    return agora, atraso


def montar_renovacao(locacao: Locacao, dados: dict[str, Any]) -> Renovacao:
    """As parcelas novas com o preço de hoje (LOC-08, LOC-15): a tabela, ou o preço do plano
    especial ativo; o plano de desconto conta os períodos desde o começo da locação. O mesmo
    percentual de desconto continua, sem novo `APR-01`, e os extras por período vão pelo valor
    de hoje do cadastro; a caução não se cobra de novo. Não grava nada."""
    if e_compra(locacao):
        raise Conflito("LOC-16", NAO_RENOVA)  # CA-420-06
    if locacao.status not in (S.ATIVA, S.DEVOLUCAO_ATRASADA):
        raise Conflito(
            "transicao_locacao",
            "Só dá para renovar uma locação ativa ou com a devolução atrasada.",
            {"de": locacao.status},
        )
    _sem_cancelamento_em_curso(locacao)
    preco = plano_da_renovacao(locacao, relogio.hoje())
    plano = locacao.plano_especial  # só as locações de antes (ADR 0041, item 2)
    if plano is not None and not plano.ativo:
        plano = None  # plano desativado: a renovação usa o plano do veículo
    preco_periodo = preco.valor_centavos
    if plano is not None and plano.regra == PlanoEspecial.Regra.PRECO_FIXO:
        preco_periodo = int(plano.preco_centavos or 0)
    desconto_do_plano = _desconto_do_plano(plano)
    if desconto_do_plano is not None:
        desconto_do_plano = calculo.DescontoDoPlano(
            pct=desconto_do_plano.pct,
            a_partir_do_periodo=max(1, desconto_do_plano.a_partir_do_periodo - locacao.periodos),
        )
    por_periodo = [e for e in locacao.extras.select_related("extra") if e.cobranca == "por_periodo"]
    valores_de_hoje = {e.extra_id: e.extra.valor_centavos for e in por_periodo}
    extras = tuple(
        calculo.ItemExtra(e.extra_id, e.nome, e.quantidade, valores_de_hoje[e.extra_id], e.cobranca)
        for e in por_periodo
    )
    inicio, atraso = _inicio_da_renovacao(locacao, relogio.agora())
    novo_fim = dados.get("fim_previsto")
    if novo_fim is not None and novo_fim <= max(locacao.fim_previsto, inicio):
        raise ErroDeValidacao(
            {"fim_previsto": ["O novo fim previsto precisa ser depois do fim atual."]}
        )
    conta = calculo.calcular(
        calculo.Entrada(
            periodicidade=locacao.periodicidade,
            inicio=inicio,
            fuso=fuso(locacao.filial),
            preco_periodo_centavos=preco_periodo,
            diaria_centavos=preco.dia_atraso_centavos,
            caucao_centavos=0,
            periodos=dados.get("periodos"),
            fim_previsto=novo_fim,
            desconto_do_plano=desconto_do_plano,
            extras=extras,
            desconto_pct=Decimal(locacao.desconto_pct),
            parcelamento_mensal=locacao.parcelamento_mensal,
        )
    )
    return Renovacao(
        conta, preco_periodo, preco.dia_atraso_centavos, inicio, atraso, valores_de_hoje
    )


def _tipo_contratado(locacao: Locacao) -> tuple[str, str]:
    """O tipo (e o nome, no `outro`) do plano contratado; nas locações de antes dos planos por
    veículo, o tipo da periodicidade (diária, semanal ou mensal)."""
    if locacao.plano_veiculo_id is not None:
        plano = PlanoVeiculo.objects.get(pk=locacao.plano_veiculo_id)
        return plano.tipo, plano.nome
    return TIPO_DA_PERIODICIDADE[Periodicidade(locacao.periodicidade)], ""


def plano_da_renovacao(locacao: Locacao, dia: date) -> PrecoDoPlano:
    """LOC-08 (ADR 0041, item 5): o mesmo plano do veículo da locação, pelo preço do `dia`;
    desligado ou retirado, 409 `VEI-15`. Depois de uma troca, o plano do mesmo tipo do veículo
    atual. Nas locações de antes, o plano do veículo do tipo da periodicidade."""
    plano_id = locacao.plano_veiculo_id
    if plano_id is not None:
        plano = PlanoVeiculo.objects.filter(pk=plano_id).first()
        if plano is not None and plano.veiculo_id == locacao.veiculo_id:
            return veiculos_selectors.plano_para_locacao(locacao.veiculo, plano_id, dia)
    tipo, nome = _tipo_contratado(locacao)
    return veiculos_selectors.plano_do_mesmo_tipo(locacao.veiculo, tipo, nome, dia)


def _ultima_parcela(locacao: Locacao) -> int:
    numeros = [
        c.numero_parcela or 0
        for c in financeiro_selectors.contas_da_origem(ORIGEM, locacao.pk)
        if c.tipo == "parcela"
    ]
    return max(numeros, default=0)


def renovar(locacao: Locacao, dados: dict[str, Any], usuario: Any) -> Locacao:
    """LOC-08: estende o fim previsto e cria as parcelas novas na mesma locação, com o preço de
    hoje (períodos e extras). O aditivo sai para assinatura sem travar a renovação. Sem comissão
    (FIN-09). Depois do prazo, o período novo começa agora e o atraso já corrido fica guardado
    para o acerto; a `devolucao_atrasada` volta a `ativa` se o novo fim for futuro."""
    with transaction.atomic():
        travada = _travar(locacao)
        renovacao = montar_renovacao(travada, dados)
        conta = renovacao.calculo
        agora = relogio.agora()
        mais_campos = [
            "fim_previsto",
            "periodos",
            "renovacoes",
            "valor_periodo_centavos",
            "diaria_centavos",
        ]
        if renovacao.atraso.dias:
            travada.atraso_anterior_dias += renovacao.atraso.dias
            travada.atraso_anterior_centavos += renovacao.atraso.valor_centavos
            mais_campos += ["atraso_anterior_dias", "atraso_anterior_centavos"]
        for extra in travada.extras.filter(extra_id__in=renovacao.extras_centavos):
            novo = renovacao.extras_centavos[extra.extra_id]
            if extra.valor_centavos != novo:
                with auditar(extra, "locacao.renovar_extra", Categoria.OPERACAO, regra="LOC-08"):
                    extra.valor_centavos = novo
                    extra.save(update_fields=["valor_centavos", "atualizado_em"])
        ultima = _ultima_parcela(travada)
        total = ultima + len(conta.parcelas)
        financeiro.criar_contas(
            _origem(travada),
            filial_id=travada.filial_id,
            cliente_id=travada.cliente_id,
            contas=[
                financeiro.NovaConta(
                    tipo="parcela",
                    vencimento=p.vencimento,
                    valor_centavos=p.valor_centavos,
                    numero_parcela=ultima + p.numero,
                    total_parcelas=total,
                    observacao=f"Renovação {travada.renovacoes + 1}",
                )
                for p in conta.parcelas
            ],
        )
        travada.fim_previsto = conta.fim_previsto
        travada.periodos += conta.periodos
        travada.renovacoes += 1
        travada.valor_periodo_centavos = renovacao.preco_periodo_centavos
        travada.diaria_centavos = renovacao.diaria_centavos
        motivo = f"Renovação por {conta.periodos} {_unidade(travada, conta.periodos)}"
        if travada.status == S.DEVOLUCAO_ATRASADA and conta.fim_previsto > agora:
            estados.transicionar(
                travada,
                S.ATIVA,
                motivo=motivo,
                acao="locacao.renovar",
                regra="LOC-08",
                mais_campos=tuple(mais_campos),
            )
        else:
            with auditar(
                travada, "locacao.renovar", Categoria.OPERACAO, motivo=motivo, regra="LOC-08"
            ):
                travada.save(update_fields=[*mais_campos, "atualizado_em"])
        TrechoLocacao.objects.filter(locacao=travada, fim__isnull=True).update(
            valor_periodo_centavos=travada.valor_periodo_centavos,
            diaria_centavos=travada.diaria_centavos,
            atualizado_em=agora,
        )
        contrato.gerar_aditivo(travada)
    _recarregar(locacao)
    return locacao


def _unidade(locacao: Locacao, n: int) -> str:
    singular, plural = calculo.UNIDADE[Periodicidade(locacao.periodicidade)]
    return singular if n == 1 else plural


# --- Troca de veículo (LOC-09) ---


def troca_pendente(locacao: Locacao | int) -> TrocaVeiculo | None:
    locacao_id = locacao.pk if isinstance(locacao, Locacao) else locacao
    troca: TrocaVeiculo | None = (
        TrocaVeiculo.objects.select_related("veiculo_antigo", "veiculo_novo")
        .filter(locacao_id=locacao_id, status=StatusTroca.PENDENTE)
        .first()
    )
    return troca


@dataclass(frozen=True)
class PrecoDaTroca:
    periodo_centavos: int  # sem descontos, como o congelado na confirmação (base do LOC-12)
    diaria_centavos: int
    caucao_centavos: int


def preco_da_troca(locacao: Locacao, veiculo: Veiculo, dia: date) -> PrecoDaTroca:
    """LOC-09: o plano ligado do veículo novo do mesmo tipo do contratado, pelo preço do dia do
    pedido, como na renovação (LOC-15): período, dia de atraso e caução. Sem esse plano, 409
    `VEI-15` (decisão do dono de 18 nov 2026). Nas locações de antes, o plano especial de preço
    fixo continua se valer para a categoria do veículo novo."""
    veiculos.conferir_aluguel_ligado(veiculo)  # VEI-21: a troca não oferece o veículo para aluguel
    tipo, nome = _tipo_contratado(locacao)
    preco = veiculos_selectors.plano_do_mesmo_tipo(veiculo, tipo, nome, dia)
    periodo = preco.valor_centavos
    plano = locacao.plano_especial
    if plano is not None and plano.ativo and plano.regra == PlanoEspecial.Regra.PRECO_FIXO:
        categorias = set(plano.categorias.values_list("pk", flat=True))
        if not categorias or veiculo.categoria_id in categorias:
            periodo = int(plano.preco_centavos or 0)
    return PrecoDaTroca(int(periodo or 0), preco.dia_atraso_centavos, preco.caucao_centavos)


def _plano_depois_da_troca(locacao: Locacao, veiculo: Veiculo) -> int | None:
    """O plano do veículo novo do mesmo tipo do contratado, que a renovação passa a usar."""
    tipo, nome = _tipo_contratado(locacao)
    planos = PlanoVeiculo.ativos.filter(veiculo_id=veiculo.pk, tipo=tipo)
    if tipo == TipoPlano.OUTRO:
        planos = planos.filter(nome__iexact=nome)
    plano = planos.order_by("-ligado", "id").first()
    return plano.pk if plano is not None else locacao.plano_veiculo_id


def _impedimento_da_troca(locacao: Locacao, veiculo: Veiculo) -> ErroDeRegra | None:
    """422 `CLI-02` (CNH sem a categoria), `FIL-05` (de outra filial) e `LOC-03` (indisponível)."""
    tipo = veiculo.tipo_veiculo
    if locacao.cliente.cnh_categoria not in clientes_selectors.CATEGORIA_POR_TIPO[tipo]:
        exigida = clientes_selectors.EXIGIDA_POR_TIPO[tipo]
        return ErroDeRegra("CLI-02", f"A CNH do cliente não tem a categoria {exigida}.")
    if veiculo.filial_id != locacao.filial_id:
        return ErroDeRegra("FIL-05", "O veículo é de outra filial. Transfira antes de alugar.")
    livre = veiculo.status == StatusVeiculo.DISPONIVEL and not _outra_locacao_aberta(veiculo, None)
    if not livre or veiculo.pk == locacao.veiculo_id:
        erro = veiculo_indisponivel()
        return ErroDeRegra(erro.codigo, erro.mensagem)
    return None


def pedir_troca(locacao: Locacao, veiculo_novo_id: Any, motivo: str, usuario: Any) -> TrocaVeiculo:
    """Só em `ativa`. Reserva o veículo novo e, se a caução da nova categoria for maior, cobra a
    diferença na hora (`tipo = caucao`): o veículo novo só sai depois de paga. Caução menor fica
    para o acerto final, que desconta da caução total paga. `vistorias` abre as duas vistorias
    na mesma transação."""
    texto = (motivo or "").strip()
    if not texto:
        raise ErroDeValidacao({"motivo": ["Informe o motivo da troca."]})
    with transaction.atomic():
        travada = _travar(locacao)
        if e_compra(travada):
            raise Conflito("LOC-16", NAO_TROCA)  # CA-420-06
        if travada.status != S.ATIVA:
            raise Conflito(
                "transicao_locacao",
                "Só dá para trocar o veículo de uma locação ativa.",
                {"de": travada.status},
            )
        _sem_cancelamento_em_curso(travada)
        if troca_pendente(travada) is not None:
            raise Conflito("troca_pendente", "Esta locação já tem uma troca de veículo pendente.")
        veiculo = _veiculo(veiculo_novo_id)
        erro = _impedimento_da_troca(travada, veiculo)
        if erro is not None:
            raise erro
        dia = data_local(relogio.agora(), travada.filial)
        preco = preco_da_troca(travada, veiculo, dia)
        troca = TrocaVeiculo(
            locacao=travada,
            veiculo_antigo_id=travada.veiculo_id,
            veiculo_novo=veiculo,
            motivo=texto,
            pedida_por_id=getattr(usuario, "pk", None),
            valor_periodo_centavos=preco.periodo_centavos,
            diaria_centavos=preco.diaria_centavos,
            caucao_centavos=preco.caucao_centavos,
            preco_do_dia=dia,
        )
        try:
            with (
                transaction.atomic(),
                auditar(troca, "locacao.pedir_troca", Categoria.OPERACAO, regra="LOC-09"),
            ):
                troca.save()
        except IntegrityError as erro_banco:  # outra pessoa pediu a troca ao mesmo tempo
            raise Conflito(
                "troca_pendente", "Esta locação já tem uma troca de veículo pendente."
            ) from erro_banco
        veiculos.transicionar(
            veiculo,
            StatusVeiculo.RESERVADO,
            origem=veiculos.OrigemDaMudanca(ORIGEM, travada.pk, travada.codigo),
            motivo=f"Troca de veículo da {travada.codigo}",
        )
        diferenca = preco.caucao_centavos - travada.caucao_centavos
        if diferenca > 0:
            (conta,) = financeiro.criar_contas(
                _origem(travada),
                filial_id=travada.filial_id,
                cliente_id=travada.cliente_id,
                contas=[
                    financeiro.NovaConta(
                        tipo="caucao",
                        vencimento=relogio.hoje(),
                        valor_centavos=diferenca,
                        observacao="Diferença de caução da troca de veículo",
                    )
                ],
            )
            troca.conta_caucao_id = conta.pk
            troca.save(update_fields=["conta_caucao_id", "atualizado_em"])
    return troca


def vincular_vistorias_da_troca(troca: TrocaVeiculo, *, devolucao_id: int, saida_id: int) -> None:
    """Chamado por `vistorias` ao abrir as duas vistorias da troca."""
    troca.vistoria_devolucao_id = devolucao_id
    troca.vistoria_saida_id = saida_id
    troca.save(update_fields=["vistoria_devolucao_id", "vistoria_saida_id", "atualizado_em"])


def caucao_da_troca_paga(troca: TrocaVeiculo) -> bool:
    """LOC-09: sem diferença de caução, ou com ela paga."""
    if troca.conta_caucao_id is None:
        return True
    return (
        financeiro_selectors.contas_da_origem(ORIGEM, troca.locacao_id)
        .filter(pk=troca.conta_caucao_id, status="paga")
        .exists()
    )


def preco_guardado(troca: TrocaVeiculo) -> PrecoDaTroca:
    """O preço da nova categoria gravado no pedido da troca (LOC-09)."""
    return PrecoDaTroca(troca.valor_periodo_centavos, troca.diaria_centavos, troca.caucao_centavos)


def _extras_por_periodo(locacao: Locacao) -> int:
    return sum(
        e.valor_centavos * e.quantidade for e in locacao.extras.all() if e.cobranca == "por_periodo"
    )


def _parcela_refeita(
    locacao: Locacao,
    conta: Any,
    antiga: calculo.Entrada,
    nova: calculo.Entrada,
    extras: int,
) -> int:
    """LOC-09, como na renovação (LOC-08): a parcela inteira pelo preço novo do período `k`
    dela, com todos os descontos daquele período (o do vendedor e o plano especial contando
    desde o começo da locação), mais os extras como estão. No mensal em 4 semanais, cada parcela
    é a sua quarta parte do mês. Na diária, a parcela da renovação cobre várias diárias, e cada
    uma passa ao preço novo."""
    numero = conta.numero_parcela or 1
    if locacao.periodicidade == Periodicidade.DIARIA:
        unidade = calculo.preco_com_descontos(antiga, 1) + extras
        diarias = max(1, round(int(conta.valor_centavos) / unidade)) if unidade else 1
        return diarias * (calculo.preco_com_descontos(nova, 1) + extras)
    partes_do_mes = PARTES_DO_MES.get(locacao.parcelamento_mensal)
    if partes_do_mes is not None:
        partes = partes_do_mes[0]
        k, parte = divmod(numero - 1, partes)
        mes = calculo.preco_com_descontos(nova, k + 1) + extras
        return dividir_em_parcelas(mes, partes)[parte]
    return calculo.preco_com_descontos(nova, numero) + extras


@dataclass(frozen=True)
class Refeita:
    vencimento: date
    antes_centavos: int
    depois_centavos: int


def _diferenca_do_periodo(
    locacao: Locacao,
    antiga: calculo.Entrada,
    nova: calculo.Entrada,
    momento: datetime,
    refeitas: list[Refeita],
) -> dict[str, Any]:
    """LOC-09, DEV-01: os dias que faltam do período em curso no dia da troca, já cobrados pelo
    preço antigo, passam ao preço novo. `(novo − antigo) ÷ dias do período × dias restantes`,
    com os descontos do período e arredondado uma vez no centavo; positivo é cobrança e
    negativo, crédito. No mensal em 4 semanais, as parcelas refeitas que vencem dentro do
    período já subiram (ou desceram) e não entram duas vezes (`ja_refeito_centavos`, T-122)."""
    periodo = fim.periodo_em_curso(
        periodicidade=locacao.periodicidade,
        inicio=locacao.inicio,
        fim_previsto=locacao.fim_previsto,
        periodos=locacao.periodos,
        fuso=fuso(locacao.filial),
        momento=momento,
    )
    if periodo is None:
        return {
            "periodo_inicio": None,
            "periodo_fim": None,
            "dias_do_periodo": 0,
            "dias_restantes": 0,
            "periodo_antigo_centavos": 0,
            "periodo_novo_centavos": 0,
            "ja_refeito_centavos": 0,
            "diferenca_centavos": 0,
        }
    antigo = calculo.preco_com_descontos(antiga, periodo.k)
    novo = calculo.preco_com_descontos(nova, periodo.k)
    sinal = 1 if novo >= antigo else -1
    bruto = sinal * proporcional(
        abs(novo - antigo), periodo.dias_restantes, periodo.dias_do_periodo
    )
    ja_refeito = 0
    if locacao.parcelamento_mensal in PARTES_DO_MES:
        ja_refeito = sum(
            r.depois_centavos - r.antes_centavos for r in refeitas if r.vencimento < periodo.fim
        )
    return {
        "periodo_inicio": periodo.inicio,
        "periodo_fim": periodo.fim,
        "dias_do_periodo": periodo.dias_do_periodo,
        "dias_restantes": periodo.dias_restantes,
        "periodo_antigo_centavos": antigo,
        "periodo_novo_centavos": novo,
        "ja_refeito_centavos": ja_refeito,
        "diferenca_centavos": bruto - ja_refeito,
    }


def concluir_troca(troca: TrocaVeiculo, *, km_saida: int, momento: datetime) -> TrocaVeiculo:
    """Chamado por `vistorias` quando as duas vistorias da troca estão concluídas. Na mesma
    transação: o trecho atual fecha e o novo começa, a locação passa ao veículo novo (que vira
    `alugado`) com o preço, a diária e a caução guardados no pedido, as parcelas em aberto que
    vencem depois do dia da troca são refeitas inteiras pelo preço novo, e a diferença do
    período em curso fica gravada na troca para o acerto final (LOC-09). O veículo antigo segue
    a regra da devolução (DEV-04), pela própria `vistorias`."""
    with transaction.atomic():
        travada = _travar(troca.locacao_id)
        troca = TrocaVeiculo.objects.select_for_update(of=("self",)).get(pk=troca.pk)
        if troca.status != StatusTroca.PENDENTE:
            return troca
        veiculo = Veiculo.objects.get(pk=troca.veiculo_novo_id)
        preco = preco_guardado(troca)
        antiga = _entrada_congelada(travada, Decimal(travada.desconto_pct))
        nova = replace(antiga, preco_periodo_centavos=preco.periodo_centavos)
        extras = _extras_por_periodo(travada)
        dia = data_local(momento, travada.filial)
        motivo = f"Troca de veículo: {troca.motivo}"[:200]
        refeitas = []
        for conta in financeiro_selectors.abertas_vencendo_depois(ORIGEM, travada.pk, dia):
            antes = int(conta.valor_centavos)
            depois = _parcela_refeita(travada, conta, antiga, nova, extras)
            financeiro.ajustar_valor(conta, depois, motivo=motivo, regra="LOC-09")
            refeitas.append(Refeita(conta.vencimento, antes, depois))
        diferenca = _diferenca_do_periodo(travada, antiga, nova, momento, refeitas)
        TrechoLocacao.objects.filter(locacao=travada, fim__isnull=True).update(
            fim=momento, atualizado_em=relogio.agora()
        )
        TrechoLocacao.objects.create(
            locacao=travada,
            veiculo=veiculo,
            inicio=momento,
            valor_periodo_centavos=preco.periodo_centavos,
            diaria_centavos=preco.diaria_centavos,
        )
        with auditar(
            travada, "locacao.trocar_veiculo", Categoria.OPERACAO, motivo=motivo, regra="LOC-09"
        ):
            travada.plano_veiculo_id = _plano_depois_da_troca(travada, veiculo)
            travada.veiculo = veiculo
            travada.valor_periodo_centavos = preco.periodo_centavos
            travada.diaria_centavos = preco.diaria_centavos
            travada.caucao_centavos = preco.caucao_centavos
            travada.km_saida = km_saida
            travada.save(
                update_fields=[
                    "plano_veiculo",
                    "veiculo",
                    "valor_periodo_centavos",
                    "diaria_centavos",
                    "caucao_centavos",
                    "km_saida",
                    "atualizado_em",
                ]
            )
        if veiculo.status != StatusVeiculo.ALUGADO:
            veiculos.transicionar(
                veiculo,
                StatusVeiculo.ALUGADO,
                origem=veiculos.OrigemDaMudanca(ORIGEM, travada.pk, travada.codigo),
                motivo=f"Troca de veículo da {travada.codigo}",
            )
        troca.concluida_em = momento
        for campo, valor in diferenca.items():
            setattr(troca, campo, valor)
        estados.transicionar(
            troca,
            StatusTroca.CONCLUIDA,
            motivo=motivo,
            acao="locacao.concluir_troca",
            regra="LOC-09",
            mais_campos=("concluida_em", *diferenca),
        )
    return troca


def sem_troca_pendente() -> Conflito:
    return Conflito("transicao_troca", "Esta locação não tem troca de veículo pendente.")


def cancelar_troca(troca: TrocaVeiculo, motivo: str, usuario: Any) -> TrocaVeiculo:
    """LOC-09, chamado por `vistorias` (que descarta as vistorias da troca na mesma transação):
    a troca vai para `cancelada`, o veículo novo volta a `disponivel` e a conta da diferença de
    caução, se aberta, vai para `cancelada`; paga, fica e volta no acerto final (DEV-02). A
    locação não muda: mesmo veículo, preço, caução, parcelas e trechos."""
    texto = (motivo or "").strip()
    if not texto:
        raise ErroDeValidacao({"motivo": ["Informe o motivo do cancelamento da troca."]})
    with transaction.atomic():
        travada = _travar(troca.locacao_id)
        troca = TrocaVeiculo.objects.select_for_update(of=("self",)).get(pk=troca.pk)
        if troca.status != StatusTroca.PENDENTE:
            raise sem_troca_pendente()
        if travada.status not in (S.ATIVA, S.DEVOLUCAO_ATRASADA):
            raise Conflito(
                "transicao_locacao",
                "Só dá para cancelar a troca de uma locação ativa ou com a devolução atrasada.",
                {"de": travada.status},
            )
        veiculo = Veiculo.objects.get(pk=troca.veiculo_novo_id)
        if veiculo.status == StatusVeiculo.RESERVADO:
            veiculos.transicionar(
                veiculo,
                StatusVeiculo.DISPONIVEL,
                origem=veiculos.OrigemDaMudanca(ORIGEM, travada.pk, travada.codigo),
                motivo=f"Troca de veículo cancelada da {travada.codigo}",
            )
        if troca.conta_caucao_id is not None:
            financeiro.cancelar_conta(
                troca.conta_caucao_id, motivo=f"Troca de veículo cancelada: {texto}", regra="LOC-09"
            )
        troca.cancelada_em = relogio.agora()
        troca.cancelada_por_id = getattr(usuario, "pk", None)
        troca.motivo_cancelamento = texto
        estados.transicionar(
            troca,
            StatusTroca.CANCELADA,
            motivo=texto,
            acao="locacao.cancelar_troca",
            regra="LOC-09",
            mais_campos=("cancelada_em", "cancelada_por", "motivo_cancelamento"),
        )
    return troca


# --- Cancelamento e encerramento antecipado (LOC-12, LOC-13, APR-02) ---

ANTES_DA_RETIRADA = (S.RASCUNHO, S.AGUARDANDO_RETIRADA)


def _sem_dias_restantes() -> Conflito:
    return Conflito(
        "sem_dias_restantes",
        "A locação já chegou ao fim previsto. Registre a devolução.",
    )


def _sem_troca_pendente_para_cancelar(locacao: Locacao) -> None:
    """O caminho é cancelar a troca e então pedir o encerramento (LOC-12, LOC-09)."""
    if troca_pendente(locacao) is not None:
        raise Conflito("troca_pendente", "Conclua ou cancele a troca antes")


def _pode_cancelar(locacao: Locacao) -> None:
    _sem_troca_pendente_para_cancelar(locacao)
    if locacao.status in (S.ENCERRADA, S.CANCELADA):
        raise transicao_invalida(locacao.status, S.CANCELADA)
    if locacao.cancelamento_status == StatusDesconto.APROVADO:
        raise Conflito(
            "cancelamento_aprovado",
            "O encerramento antecipado já foi aprovado. Registre a devolução.",
        )


def calcular_encerramento(
    locacao: Locacao, dia: date | None = None, *, momento: datetime | None = None
) -> fim.Encerramento:
    """LOC-12 e LOC-13 em `dia` (padrão hoje); o mesmo cálculo de `cancelamento/simular`. 409
    `sem_dias_restantes` depois da retirada, quando não sobra nenhum dia do fim previsto. Na
    diária, `momento` é a hora da devolução (o acerto, T-016); sem ele, vale a hora do início."""
    if momento is not None:
        dia = data_local(momento, locacao.filial)
    dia = dia or relogio.hoje()
    if locacao.status in ANTES_DA_RETIRADA:
        return fim.antes_da_retirada(
            financeiro_selectors.pago_da_origem_centavos(ORIGEM, locacao.pk)
        )
    if e_compra(locacao):
        return _encerramento_da_compra(locacao, dia)
    entrada = _entrada_congelada(locacao, Decimal(locacao.desconto_pct))
    canceladas = sum(c.valor_centavos for c in _parcelas_do_mes_a_cancelar(locacao, dia))
    resultado = fim.depois_da_retirada(
        periodicidade=locacao.periodicidade,
        inicio=locacao.inicio,
        fim_previsto=locacao.fim_previsto,
        periodos=locacao.periodos,
        fuso=fuso(locacao.filial),
        dia=dia,
        preco_do_periodo=lambda k: calculo.preco_com_descontos(entrada, k),
        multa_minima_centavos=multa_minima(locacao),
        momento=momento,
        parcelas_canceladas_centavos=canceladas,
    )
    if resultado is None:
        raise _sem_dias_restantes()
    return resultado


def multa_minima(locacao: Locacao) -> int:
    """LOC-12: o mínimo da multa do encerramento antecipado, o do veículo congelado na
    confirmação (VEI-14); nas locações de antes (campo nulo), a diária, como era."""
    if locacao.multa_minima_centavos is not None:
        return int(locacao.multa_minima_centavos)
    return int(locacao.diaria_centavos)


def _encerramento_da_compra(locacao: Locacao, dia: date) -> fim.Encerramento:
    """LOC-16 (padrão A, decisão do dono de 11 nov 2026): sem multa, sem crédito, sem devolução
    de parcela; as parcelas abertas que vencem depois do dia são canceladas na devolução. Vale
    também depois do fim previsto (a locação continua ativa até quitar ou encerrar)."""
    canceladas = financeiro_selectors.abertas_vencendo_depois(ORIGEM, locacao.pk, dia)
    return fim.Encerramento(
        antes_da_retirada=False,
        compra=True,
        parcelas_canceladas_centavos=sum(c.valor_centavos for c in canceladas),
        avisos=[{"codigo": "LOC-16", "mensagem": AVISO_ENCERRAMENTO_DA_COMPRA}],
    )


def _parcelas_do_mes_a_cancelar(locacao: Locacao, dia: date) -> list[Any]:
    """LOC-13, mensal em 4 semanais: as parcelas em aberto do mês em curso que vencem depois de
    `dia` e que o encerramento cancela (saem do crédito das semanas)."""
    if locacao.parcelamento_mensal not in PARTES_DO_MES:
        return []
    achado = fim.periodo_em(
        locacao.periodicidade,
        locacao.inicio.astimezone(ZoneInfo(fuso(locacao.filial))),
        locacao.periodos,
        dia,
    )
    if achado is None:
        return []
    return sorted(
        (
            c
            for c in financeiro_selectors.abertas_vencendo_depois(ORIGEM, locacao.pk, dia)
            if c.vencimento < achado[2]
        ),
        key=lambda c: (c.vencimento, c.pk),
    )


def _dia_do_cancelamento(dia: date | None) -> date:
    hoje = relogio.hoje()
    if dia is not None and dia < hoje:
        raise ErroDeValidacao({"data": ["O cancelamento vale de hoje em diante."]})
    return dia or hoje


def cancelar(
    locacao: Locacao,
    usuario: Any,
    *,
    motivo: str,
    dia: date | None = None,
    forma_devolucao: str = "pix",
) -> aprovacoes.PedidoRef | None:
    """LOC-12. Administrador, gerente ou quem tem `cancelar_contrato`: vale na hora (devolve
    `None`). Vendedor: abre o pedido `APR-02` e acende `cancelamento_pendente`. Com uma troca de
    veículo pendente, 409 `troca_pendente` antes de tudo (LOC-12, LOC-09)."""
    _sem_troca_pendente_para_cancelar(locacao)
    nivel = pode(usuario, "locacoes_cancelar")
    if nivel not in ("sim", "aprova", "pede"):
        raise SemPermissao("APR-02", "Você não pode cancelar locações")
    dia = _dia_do_cancelamento(dia)
    with transaction.atomic():
        travada = _travar(locacao)
        _pode_cancelar(travada)
        encerramento = calcular_encerramento(travada, dia)
        if nivel == "pede":
            ref = _pedir_cancelamento(travada, usuario, motivo, dia, forma_devolucao, encerramento)
        else:
            ref = None
            _aplicar_cancelamento(travada, motivo, dia, forma_devolucao)
    _recarregar(locacao)
    return ref


NOTA_DA_ESTIMATIVA = (
    "Valores estimados para {dia}; o acerto final é feito no dia da devolução. Ao aprovar, a "
    "locação vai para a devolução: vistoria, acerto e devolução da caução."
)


def _resumo_do_cancelamento(
    locacao: Locacao, dia: date, encerramento: fim.Encerramento
) -> aprovacoes.Resumo:
    """O cartão do APR-02 (T-201): antes da retirada, em diária ou depois da retirada."""
    periodicidade = Periodicidade(locacao.periodicidade)
    plano = (
        f"{locacao.veiculo.modelo} · {periodicidade.label.lower()} "
        f"{formatar_reais(locacao.valor_periodo_centavos)}"
    )
    if encerramento.compra:  # LOC-16
        return aprovacoes.Resumo(
            [
                ("Plano", plano),
                ("Multa", "Sem multa, locação com intenção de compra"),
                (
                    "Parcelas a cancelar",
                    formatar_reais(encerramento.parcelas_canceladas_centavos),
                ),
            ],
            AVISO_ENCERRAMENTO_DA_COMPRA,
        )
    if encerramento.antes_da_retirada:
        return aprovacoes.Resumo(
            [
                ("Plano", plano),
                ("Multa", "Sem multa, antes da retirada"),
                ("A devolver", formatar_reais(encerramento.devolver_centavos)),
            ],
            "Ao aprovar, a locação é cancelada e o que foi pago volta.",
        )
    nota = NOTA_DA_ESTIMATIVA.format(dia=aprovacoes.dia_curto(dia))
    periodo = encerramento.periodo_atual or {}
    total = int(periodo.get("dias") or 0)
    if periodicidade == Periodicidade.DIARIA:
        return aprovacoes.Resumo(
            [
                ("Plano", plano),
                ("Dias usados", f"{total - encerramento.dias_restantes} de {total}"),
                ("Multa", "Sem multa, diária"),
                ("A devolver", formatar_reais(encerramento.devolver_centavos)),
            ],
            nota,
        )
    fim_do_periodo = periodo.get("fim")
    ate = f" · até {aprovacoes.dia_curto(fim_do_periodo)}" if fim_do_periodo else ""
    saldo = (
        ("A cobrar", formatar_reais(encerramento.cobrar_centavos))
        if encerramento.cobrar_centavos
        else ("A devolver", formatar_reais(encerramento.devolver_centavos))
    )
    return aprovacoes.Resumo(
        [
            ("Plano", plano),
            ("Dias restantes", f"{encerramento.dias_restantes} de {total}{ate}"),
            (f"Multa ({fim.MULTA_ENCERRAMENTO_PCT}%)", formatar_reais(encerramento.multa_centavos)),
            saldo,
        ],
        nota,
    )


def _pedir_cancelamento(
    locacao: Locacao,
    usuario: Any,
    motivo: str,
    dia: date,
    forma: str,
    encerramento: fim.Encerramento,
) -> aprovacoes.PedidoRef:
    if encerramento.compra:  # LOC-16
        detalhe = f"{locacao.codigo} · {locacao.cliente.nome} · intenção de compra, sem multa"
    elif encerramento.antes_da_retirada:
        detalhe = f"{locacao.codigo} · {locacao.cliente.nome} · antes da retirada, sem multa"
    else:
        multa = formatar_reais(encerramento.multa_centavos)
        detalhe = f"{locacao.codigo} · {locacao.cliente.nome} · multa {multa}"
    ref = aprovacoes.pedir(
        tipo="APR-02",
        origem_tipo=ORIGEM,
        origem_id=locacao.pk,
        origem_codigo=locacao.codigo,
        filial_id=locacao.filial_id,
        solicitante=usuario,
        titulo="Cancelamento de locação",
        detalhe=detalhe,
        motivo=motivo,
        valor_centavos=encerramento.multa_centavos or None,
        dados={
            "data": dia.isoformat(),
            "forma_devolucao": forma,
            "solicitante_id": getattr(usuario, "pk", None),
        },
        resumo=_resumo_do_cancelamento(locacao, dia, encerramento),
    )
    with auditar(
        locacao, "locacao.pedir_cancelamento", Categoria.OPERACAO, motivo=motivo, regra="APR-02"
    ):
        locacao.cancelamento_status = StatusDesconto.PENDENTE
        locacao.pedido_cancelamento_id = ref.id
        locacao.cancelamento_data = dia
        locacao.cancelamento_forma = forma
        locacao.motivo_cancelamento = motivo
        locacao.multa_encerramento_centavos = encerramento.multa_centavos
        locacao.credito_encerramento_centavos = _credito(encerramento)
        locacao.save(update_fields=[*CAMPOS_DO_CANCELAMENTO, "atualizado_em"])
    return ref


CAMPOS_DO_CANCELAMENTO = (
    "cancelamento_status",
    "pedido_cancelamento_id",
    "cancelamento_data",
    "cancelamento_forma",
    "motivo_cancelamento",
    "multa_encerramento_centavos",
    "credito_encerramento_centavos",
)


def _credito(encerramento: fim.Encerramento) -> int:
    """O que volta ao cliente antes da multa: tudo o que pagou antes da retirada; depois, as
    semanas (LOC-13) ou as diárias não usadas. No mensal em 4 semanais, menos as parcelas que o
    encerramento cancela, e pode ser negativo (LOC-13)."""
    return encerramento.credito_liquido_centavos


@dataclass(frozen=True)
class EncerramentoNaDevolucao:
    multa_centavos: int
    credito_centavos: int  # negativo no mensal em 4 semanais com mais parcelas canceladas (LOC-13)
    descricao_do_credito: str


def encerramento_na_devolucao(locacao: Locacao, momento: datetime) -> EncerramentoNaDevolucao:
    """O encerramento antecipado aprovado no acerto da devolução (T-016), recalculado pelo dia
    da devolução com o mesmo cálculo de `cancelamento/simular` (LOC-12, LOC-13, DEV-07). O que
    a aprovação gravou é só a estimativa do dia pedido (T-116). Na diária, os dias não usados
    contam pela hora real da devolução. No mensal em 4 semanais, o crédito das semanas sai menos
    as parcelas do mês que o encerramento cancela. No fim previsto ou depois, não há multa nem
    crédito: é uma devolução comum. Na locação com intenção de compra, nunca há multa nem
    crédito (LOC-16)."""
    if e_compra(locacao):
        return EncerramentoNaDevolucao(0, 0, "")
    try:
        encerramento = calcular_encerramento(locacao, momento=momento)
    except Conflito:  # sem dias restantes
        return EncerramentoNaDevolucao(0, 0, "")
    liquido = encerramento.credito_liquido_centavos
    if locacao.periodicidade == Periodicidade.DIARIA:
        return EncerramentoNaDevolucao(encerramento.multa_centavos, liquido, "Diárias não usadas")
    canceladas = _parcelas_do_mes_a_cancelar(locacao, data_local(momento, locacao.filial))
    if not canceladas:
        return EncerramentoNaDevolucao(encerramento.multa_centavos, liquido, "Semanas não usadas")
    soma = sum(c.valor_centavos for c in canceladas)
    semanas = encerramento.credito_semanas["semanas"]
    n = len(canceladas)
    descricao = (
        f"{semanas} {'semana não usada' if semanas == 1 else 'semanas não usadas'} "
        f"({formatar_reais(liquido + soma)}) − {n} "
        f"{'parcela cancelada' if n == 1 else 'parcelas canceladas'} ({formatar_reais(soma)})"
    )
    return EncerramentoNaDevolucao(encerramento.multa_centavos, liquido, descricao)


def _aplicar_cancelamento(
    locacao: Locacao,
    motivo: str,
    dia: date,
    forma: str,
    *,
    acao: str = "locacao.cancelar",
    automatico: bool = False,
    acao_encerramento: str = "locacao.aprovar_encerramento",
    regra_encerramento: str = "LOC-12",
) -> None:
    """O efeito do cancelamento, direto ou aprovado, na transação de quem chama.

    Antes da retirada: `cancelada` na hora, sem multa; as contas abertas são canceladas, o que
    foi pago vira um `Reembolso` a fazer, o veículo reservado volta a `disponivel`, a comissão é
    estornada (FIN-09) e o link do contrato deixa de valer. Depois da retirada: a locação fica
    com o encerramento antecipado aprovado e segue para a devolução. A multa e o crédito gravados
    aqui são a estimativa para `dia`; o acerto os recalcula pelo dia da devolução, e é o
    encerramento da devolução que cancela as parcelas (T-116, DEV-07). Nenhuma parcela muda aqui,
    e a comissão fica."""
    encerramento = calcular_encerramento(locacao, dia)
    aprovacoes.cancelar_pendentes(
        origem_tipo=ORIGEM, origem_id=locacao.pk, motivo=f"Locação cancelada: {motivo}"[:200]
    )
    origem = _origem(locacao)
    locacao.cancelamento_status = StatusDesconto.APROVADO
    locacao.cancelamento_data = dia
    locacao.cancelamento_forma = forma
    locacao.motivo_cancelamento = motivo
    locacao.multa_encerramento_centavos = encerramento.multa_centavos
    locacao.credito_encerramento_centavos = _credito(encerramento)
    if encerramento.antes_da_retirada:
        locacao.cancelada_em = relogio.agora()
        estados.transicionar(
            locacao,
            S.CANCELADA,
            motivo=motivo,
            acao=acao,
            regra="LOC-12",
            mais_campos=(*CAMPOS_DO_CANCELAMENTO, "cancelada_em"),
        )
        financeiro.cancelar_abertas(origem, motivo=motivo, regra="LOC-12")
        financeiro.devolver_ao_cliente(
            origem,
            filial_id=locacao.filial_id,
            cliente_id=locacao.cliente_id,
            valor_centavos=encerramento.devolver_centavos,
            forma=forma,
            motivo=f"Cancelamento da {locacao.codigo}",
            regra="LOC-12",
        )
        financeiro.estornar_comissao(origem, motivo=f"{locacao.codigo} cancelada antes da retirada")
        veiculo = locacao.veiculo
        if veiculo.status == StatusVeiculo.RESERVADO:
            veiculos.transicionar(
                veiculo,
                StatusVeiculo.DISPONIVEL,
                origem=veiculos.OrigemDaMudanca(ORIGEM, locacao.pk, locacao.codigo),
                motivo=f"Cancelamento da {locacao.codigo}",
            )
        contrato.cancelar_nao_assinados(locacao, f"Locação cancelada: {motivo}")
        # ADR 0035, item 5: `vistorias` descarta a saída em rascunho (pedido ou automático).
        dados_do_evento = {
            "locacao_id": locacao.pk,
            "codigo": locacao.codigo,
            "antes_da_retirada": True,
            "automatico": automatico,
            "motivo": motivo,
        }
        if e_compra(locacao):
            # VEN-29 (T-543): na transação, a venda que gerou a locação vai para `perdida`.
            publicar(
                "locacoes.compra_cancelada_antes_da_retirada",
                locacao_id=locacao.pk,
                codigo=locacao.codigo,
                automatico=automatico,
            )
        transaction.on_commit(lambda: publicar("locacoes.locacao_cancelada", **dados_do_evento))
        return
    locacao.encerramento_antecipado_aprovado_em = relogio.agora()
    if e_compra(locacao):
        # VEN-29: encerrada antes do fim, a venda da locação vai para `cancelada`.
        publicar(
            "locacoes.compra_encerrada_antes_do_fim",
            locacao_id=locacao.pk,
            codigo=locacao.codigo,
        )
    with auditar(
        locacao, acao_encerramento, Categoria.OPERACAO, motivo=motivo, regra=regra_encerramento
    ):
        locacao.save(
            update_fields=[
                *CAMPOS_DO_CANCELAMENTO,
                "encerramento_antecipado_aprovado_em",
                "encerrada_por_atraso",
                "atualizado_em",
            ]
        )


def aplicar_decisao_cancelamento(
    locacao_id: int, status: str, motivo: str, dados: dict[str, Any] | None = None
) -> None:
    """Volta do `APR-02`. Aprovado: o cancelamento vale (multa e acerto). Recusado: o sinal
    apaga e quem pediu é avisado com o motivo. Cancelado: o sinal apaga."""
    with transaction.atomic():
        if not Locacao.objects.filter(pk=locacao_id).exists():
            return
        travada = _travar(locacao_id)
        if travada.cancelamento_status != StatusDesconto.PENDENTE:
            return
        if status == "aprovado":
            _pode_cancelar(travada)
            _aplicar_cancelamento(
                travada,
                travada.motivo_cancelamento,
                travada.cancelamento_data or relogio.hoje(),
                travada.cancelamento_forma or "pix",
            )
            return
        novo, acao = (
            (StatusDesconto.RECUSADO, "locacao.recusar_cancelamento")
            if status == "recusado"
            else (StatusDesconto.CANCELADO, "locacao.cancelar_pedido_cancelamento")
        )
        with auditar(travada, acao, Categoria.OPERACAO, motivo=motivo, regra="APR-02"):
            travada.cancelamento_status = novo
            travada.save(update_fields=["cancelamento_status", "atualizado_em"])
        if novo == StatusDesconto.RECUSADO:
            solicitante = (dados or {}).get("solicitante_id") or travada.vendedor_id
            avisar(
                [solicitante],
                tipo="cancelamento_recusado",
                titulo=f"Cancelamento da {travada.codigo} recusado: {motivo}"[:200],
                link=f"/locacoes/{travada.pk}",
            )


# --- Cancelamento automático da locação não retirada (LOC-12, AUT-17, T-410) ---


def _forma_do_reembolso_automatico(locacao: Locacao) -> str:
    """ADR 0035, item 4: estorno no cartão se o 1º pagamento foi no cartão; senão Pix. Nunca
    dinheiro, porque à meia-noite não há caixa aberto. Os dois nascem `a_fazer`."""
    formas = set(
        financeiro_selectors.contas_da_origem(ORIGEM, locacao.pk)
        .filter(status="paga")
        .values_list("forma", flat=True)
    )
    if formas & {"cartao_credito", "cartao_debito"}:
        return "estorno_cartao"
    return "pix"


def cancelar_nao_retirada(locacao_id: int) -> bool:
    """AUT-17: cancela a locação `aguardando_retirada` que passou do último dia para retirar,
    pelo Sistema, sem pedido nem `APR-02`. Trava e confere de novo: a retirada que chegou antes
    vence. Devolve se cancelou."""
    with usar_ator(ATOR_SISTEMA), transaction.atomic():
        travada = _travar(locacao_id)
        if travada.status != S.AGUARDANDO_RETIRADA:
            return False
        hoje = relogio.hoje()
        if ultimo_dia_retirada(travada) >= hoje:
            return False
        _aplicar_cancelamento(
            travada,
            MOTIVO_NAO_RETIRADA,
            hoje,
            _forma_do_reembolso_automatico(travada),
            acao="locacao.cancelar_nao_retirada",
            automatico=True,
        )
    return True


def texto_do_aviso_nao_retirada(locacao: Locacao) -> str:
    veiculo = locacao.veiculo
    return (
        f"A {locacao.codigo} será cancelada amanhã se não for retirada hoje. "
        f"{veiculo.marca} {veiculo.modelo} {placa_com_hifen(veiculo.placa)}, "
        f"cliente {locacao.cliente.nome}."
    )


def avisar_nao_retirada(locacao: Locacao) -> int:
    """AUT-17: os gerentes ativos da filial da locação, no sino e por e-mail, uma vez por
    locação (a chave). Devolve quantos avisos novos."""
    return avisar(
        [g["id"] for g in filiais_selectors.gerentes(locacao.filial)],
        tipo="locacao_nao_retirada",
        titulo=texto_do_aviso_nao_retirada(locacao)[:200],
        link=f"/locacoes/{locacao.pk}",
        urgente=True,
        chave=f"aut17-aviso-{locacao.pk}",
        por_email=True,
    )


def _aguardando_com_prazo(teste: Any) -> list[Locacao]:
    """As locações `aguardando_retirada` cujo último dia passa no `teste`. O prazo depende do
    fuso da filial e é calculado, não guardado (ADR 0035); a seleção é pelo status."""
    candidatas = Locacao.objects.filter(status=S.AGUARDANDO_RETIRADA).select_related(
        "filial", "veiculo", "cliente"
    )
    return [loc for loc in candidatas.order_by("pk") if teste(ultimo_dia_retirada(loc))]


def cancelar_nao_retiradas() -> int:
    """AUT-17, às 00:10: todas as que passaram do último dia, uma transação por locação. A
    execução perdida se recupera: a seleção é "passou", não "foi ontem"."""
    hoje = relogio.hoje()
    return sum(
        cancelar_nao_retirada(loc.pk) for loc in _aguardando_com_prazo(lambda dia: dia < hoje)
    )


def avisar_nao_retiradas() -> int:
    """AUT-17, às 08:00: as que vencem o prazo hoje. O aviso de um dia perdido não sai depois."""
    hoje = relogio.hoje()
    return sum(avisar_nao_retirada(loc) for loc in _aguardando_com_prazo(lambda dia: dia == hoje))


DIAS_PARA_ASSINAR_DEPOIS_DA_RETIRADA = 7  # LOC-17, como o aditivo (LOC-08)


def avisar_assinaturas_pendentes_da_retirada(agora: datetime | None = None) -> int:
    """LOC-17: a locação retirada à mão com o contrato ainda não assinado 7 dias depois vira
    tarefa para os gerentes da filial, como o aditivo (LOC-08). Idempotente: cada locação avisa
    uma vez (`aviso_assinatura_retirada_em` e a chave). Devolve quantas locações avisou."""
    agora = agora or relogio.agora()
    pendentes = Locacao.objects.select_related("filial").filter(
        retirada_a_mao=True,
        status__in=(S.ATIVA, S.DEVOLUCAO_ATRASADA),
        contrato_assinado_em__isnull=True,
        retirada_em__lte=agora - timedelta(days=DIAS_PARA_ASSINAR_DEPOIS_DA_RETIRADA),
        aviso_assinatura_retirada_em__isnull=True,
    )
    avisadas = 0
    for locacao in pendentes.order_by("pk"):
        with transaction.atomic():
            avisar(
                [g["id"] for g in filiais_selectors.gerentes(locacao.filial)],
                tipo="retirada_sem_assinatura",
                titulo=(f"Contrato da {locacao.codigo} sem assinatura 7 dias depois da retirada"),
                link=f"/locacoes/{locacao.pk}",
                chave=f"loc17-assinatura-{locacao.pk}",
            )
            locacao.aviso_assinatura_retirada_em = agora
            locacao.save(update_fields=["aviso_assinatura_retirada_em", "atualizado_em"])
        avisadas += 1
    return avisadas


def acertar_reservas_t410() -> tuple[int, int]:
    """CA-410-23: as locações `aguardando_retirada` de antes da T-410 passam a ter as contas à
    espera da retirada e o veículo `reservado` ("Reserva da LOC-x"). Idempotente: na segunda
    vez, nada muda. As que já passaram do prazo caem na próxima `AUT-17`. Devolve (contas,
    veículos) mudados."""
    contas = reservados = 0
    for locacao in Locacao.objects.filter(status=S.AGUARDANDO_RETIRADA).order_by("pk"):
        with transaction.atomic():
            travada = _travar(locacao)
            if travada.status != S.AGUARDANDO_RETIRADA:
                continue
            contas += financeiro.esperar_retirada(_origem(travada))
            veiculo = veiculos.travar(travada.veiculo)
            if veiculo.status == StatusVeiculo.DISPONIVEL:
                veiculos.transicionar(
                    veiculo,
                    StatusVeiculo.RESERVADO,
                    origem=veiculos.OrigemDaMudanca(ORIGEM, travada.pk, travada.codigo),
                    motivo=f"Reserva da {travada.codigo}",
                )
                reservados += 1
    return contas, reservados


# --- Encerramento (chamado por `vistorias` ao concluir a devolução, T-016) ---


def encerramento_antecipado_vale(locacao: Locacao, momento: datetime) -> bool:
    """DEV-07 (T-118): o encerramento antecipado aprovado só vale com a devolução antes do dia
    do fim previsto, no fuso da filial. No dia do fim ou depois, a devolução é comum: sem multa
    nem crédito da LOC-12, e o pedido aprovado fica registrado, sem efeito. Na locação com
    intenção de compra, o encerramento aprovado vale sempre: ela não termina no fim previsto
    (LOC-16), e as parcelas que vencem depois do dia são canceladas."""
    if locacao.encerramento_antecipado_aprovado_em is None:
        return False
    if e_compra(locacao):
        return True
    fim_previsto = data_local(locacao.fim_previsto, locacao.filial)
    return data_local(momento, locacao.filial) < fim_previsto


def encerrar(locacao: Locacao, *, devolvida_em: datetime | None = None) -> Locacao:
    """DEV-06: `encerrada`, ou `cancelada` no encerramento antecipado aprovado com a devolução
    antes do dia do fim previsto (LOC-12, DEV-07). Grava `devolvida_em`, fecha o trecho aberto e
    publica `locacoes.locacao_encerrada`. A comissão não muda (o encerramento antecipado não a
    estorna, FIN-09). O veículo segue a regra da devolução (DEV-04), pela própria `vistorias`."""
    with transaction.atomic():
        travada = _travar(locacao)
        devolvida_em = devolvida_em or relogio.agora()
        antecipado = encerramento_antecipado_vale(travada, devolvida_em)
        destino = S.CANCELADA if antecipado else S.ENCERRADA
        if travada.status not in (S.ATIVA, S.DEVOLUCAO_ATRASADA):
            raise transicao_invalida(travada.status, destino)
        travada.devolvida_em = devolvida_em
        mais: tuple[str, ...] = ("devolvida_em",)
        if antecipado:
            travada.cancelada_em = devolvida_em
            mais = (*mais, "cancelada_em")
        estados.transicionar(
            travada,
            destino,
            motivo=(
                f"Encerramento antecipado: {travada.motivo_cancelamento}"
                if antecipado
                else "Devolução concluída"
            ),
            acao="locacao.encerrar",
            regra="LOC-12" if antecipado else "",
            mais_campos=mais,
        )
        TrechoLocacao.objects.filter(locacao=travada, fim__isnull=True).update(
            fim=devolvida_em, atualizado_em=relogio.agora()
        )
        publicar(
            "locacoes.locacao_encerrada",
            locacao_id=travada.pk,
            veiculo_id=travada.veiculo_id,
            status=destino,
            devolvida_em=devolvida_em,
        )
    _recarregar(locacao)
    return locacao


# --- Encerrar por atraso (LOC-16, CA-420-08, CA-420-19) ---


def tem_parcela_atrasada(locacao: Locacao) -> bool:
    """Uma parcela vencida e não paga, pela expressão única de `atrasada` (FIN-01)."""
    return (
        financeiro_selectors.contas_da_origem(ORIGEM, locacao.pk)
        .filter(financeiro_selectors.q_atrasada(relogio.hoje()), tipo="parcela")
        .exists()
    )


def encerrar_por_atraso(locacao: Locacao, motivo: str, dia: date | None = None) -> Locacao:
    """LOC-16: a locadora encerra a locação com intenção de compra por atraso, com motivo, sem
    a `APR-02` (perfil conferido na view). Só `ativa` e com parcela atrasada. Segue o caminho
    do encerramento aprovado: a devolução e o acerto de sempre, sem multa nem crédito, e o fim
    `cancelada`."""
    motivo = (motivo or "").strip()
    if not motivo:
        raise ErroDeValidacao({"motivo": ["Informe o motivo."]})
    with transaction.atomic():
        travada = _travar(locacao)
        if not e_compra(travada):
            raise Conflito("LOC-16", "Só a locação com intenção de compra se encerra por atraso.")
        if travada.status != S.ATIVA:
            raise transicao_invalida(travada.status, S.CANCELADA)
        dia = _dia_do_encerramento_por_atraso(dia)
        _sem_cancelamento_em_curso(travada)
        if not tem_parcela_atrasada(travada):
            raise Conflito("LOC-16", SEM_PARCELA_ATRASADA)
        travada.encerrada_por_atraso = True
        _aplicar_cancelamento(
            travada,
            motivo,
            dia,
            "pix",
            acao_encerramento="locacao.encerrar_por_atraso",
            regra_encerramento="LOC-16",
        )
    _recarregar(locacao)
    return locacao


ENCERRAMENTO_POR_ATRASO_HOJE = "O encerramento por atraso vale a partir de hoje."
CAUCAO_DA_COMPRA_TRAVADA = (
    "A caução da locação com intenção de compra faz parte da última parcela e não se cancela "
    "nem se renegocia."
)


def _dia_do_encerramento_por_atraso(dia: date | None) -> date:
    """LOC-16 (padrão do produto, B-02 da revisão de segurança da T-420): a data é sempre hoje,
    em `America/Sao_Paulo`; outra data, 400."""
    hoje = relogio.hoje()
    if dia is not None and dia != hoje:
        raise ErroDeValidacao({"data": [ENCERRAMENTO_POR_ATRASO_HOJE]})
    return hoje


def travar_caucao_da_compra(conta: Any) -> None:
    """LOC-16 (padrão do produto, M-01 da revisão de segurança da T-420): a caução da locação
    com intenção de compra paga a última parcela e não se cancela nem se renegocia pela tela
    enquanto a locação está `aguardando_retirada` ou `ativa` (409). Ela só cai com a locação
    (`LOC-12`, `AUT-17`), por `financeiro.cancelar_abertas`, que não passa por aqui. Registrada
    em `financeiro.registrar_trava_da_conta` no `ready()`."""
    if conta.origem_tipo != ORIGEM or conta.tipo != "caucao":
        return
    if Locacao.objects.filter(
        pk=conta.origem_id, tipo=COMPRA, status__in=(S.AGUARDANDO_RETIRADA, S.ATIVA)
    ).exists():
        raise Conflito("LOC-16", CAUCAO_DA_COMPRA_TRAVADA)


# --- Quitação (LOC-16, ADR 0037, item 4) ---


def _originais(contas: list[Any], tipo: str) -> list[Any]:
    """As contas que a confirmação criou (sem as que nasceram de renegociação ou de estorno,
    que contam pela original, `financeiro_selectors.paga_de_vez`)."""
    return [
        c for c in contas if c.tipo == tipo and c.nasceu_de_id is None and c.estorno_de_id is None
    ]


def _todas_da_origem(locacao: Locacao, contas: list[Any] | None) -> list[Any]:
    if contas is None:
        contas = list(financeiro_selectors.contas_da_origem(ORIGEM, locacao.pk))
    return contas


def parcelas_pagas(locacao: Locacao, contas: list[Any] | None = None) -> int:
    """As parcelas do plano pagas de vez, pela conta que a confirmação criou e não pelo número
    (M-02 da revisão de segurança da T-420): a estornada volta a dever até a conta reaberta ser
    paga, e a renegociada conta quando todas as contas novas estão pagas, em qualquer origem. A
    cancelada não conta. A última de R$ 0,00 (caução maior que a parcela) não existe como conta:
    a caução a paga, e ela conta como paga quando a caução está paga (CA-420-14, #575)."""
    contas = _todas_da_origem(locacao, contas)
    pagas = sum(1 for c in _originais(contas, "parcela") if financeiro_selectors.paga_de_vez(c))
    if ultima_paga_com_caucao(locacao) and caucao_paga(locacao, contas):
        pagas += 1
    return pagas


def ultima_paga_com_caucao(locacao: Locacao) -> bool:
    """LOC-16: a compra cuja última parcela nasce R$ 0,00 (caução maior ou igual à parcela). Ela
    não vira conta a receber: a caução a paga. Sem caução, a última nasce cheia."""
    return (
        e_compra(locacao)
        and locacao.caucao_centavos > 0
        and bool(locacao.compra_parcelas)
        and calculo.ultima_parcela_da_compra(
            locacao.compra_valor_parcela_centavos or 0, locacao.caucao_centavos
        )
        == 0
    )


def vencimento_da_parcela(locacao: Locacao, numero: int) -> date:
    """O calendário da `LOC-05` para a parcela `numero` da compra, a partir do 1º vencimento (o
    gravado ou o dia do início, no fuso da filial), como em `calculo.calcular`."""
    primeiro = locacao.primeiro_vencimento or data_local(locacao.inicio, locacao.filial)
    return calculo.vencimento_da_parcela(locacao.periodicidade, primeiro, numero)


def caucao_paga(locacao: Locacao, contas: list[Any] | None = None) -> bool:
    """A caução da locação entrou e ficou (M-01 da revisão de segurança da T-420): a conta da
    caução paga de vez, pelo valor da locação. Cancelada, aberta ou sem conta, não. Sem caução
    (valor 0), vale."""
    if locacao.caucao_centavos == 0:
        return True
    caucoes = _originais(_todas_da_origem(locacao, contas), "caucao")
    if not caucoes or not all(financeiro_selectors.paga_de_vez(c) for c in caucoes):
        return False
    return bool(sum(c.valor_centavos for c in caucoes) >= locacao.caucao_centavos)


def quitar_se_pago(locacao_id: int) -> bool:
    """LOC-16: assinante de `financeiro.parcela_paga` de toda conta da locação. Quita a locação
    com intenção de compra `ativa`, sem encerramento aprovado, com todas as parcelas pagas e
    nenhuma conta da locação em aberto (CA-420-13). Na mesma transação: `encerrada` com
    `quitada_em`, sem vistoria nem acerto, pelo Sistema; a sobra da caução vira um `Reembolso`
    a fazer (CA-420-14); e o evento `locacoes.locacao_quitada`, que `vendas` assina (a venda de
    R$ 0,00, o veículo `vendido` e o aviso aos gerentes, VEN-11). O veículo não volta a
    `disponivel`. Idempotente pelo `quitada_em`. Devolve se quitou."""
    with transaction.atomic():
        if not Locacao.objects.filter(pk=locacao_id, tipo=COMPRA, quitada_em__isnull=True).exists():
            return False
        travada = _travar(locacao_id)
        if (
            travada.quitada_em is not None
            or travada.status != S.ATIVA
            or travada.encerramento_antecipado_aprovado_em is not None
        ):
            return False
        contas = list(financeiro_selectors.contas_da_origem(ORIGEM, travada.pk))
        if any(c.status == "aberta" for c in contas):
            return False
        if parcelas_pagas(travada, contas) < (travada.compra_parcelas or 0):
            return False
        # M-01: a caução só abate a última parcela (e só sobra) se foi paga de verdade.
        if not caucao_paga(travada, contas):
            return False
        agora = relogio.agora()
        with usar_ator(ATOR_SISTEMA):
            _fechar_pedido_de_cancelamento(travada)  # B-01
            travada.quitada_em = agora
            estados.transicionar(
                travada,
                S.ENCERRADA,
                motivo="Todas as parcelas pagas",
                acao="locacao.quitar",
                regra="LOC-16",
                mais_campos=("quitada_em",),
            )
            TrechoLocacao.objects.filter(locacao=travada, fim__isnull=True).update(
                fim=agora, atualizado_em=agora
            )
            financeiro.devolver_ao_cliente(
                _origem(travada),
                filial_id=travada.filial_id,
                cliente_id=travada.cliente_id,
                valor_centavos=calculo.sobra_da_caucao(
                    travada.compra_valor_parcela_centavos or 0, travada.caucao_centavos
                ),
                forma="pix",
                motivo=f"Sobra da caução na quitação da {travada.codigo}",
                regra="LOC-16",
            )
            publicar(
                "locacoes.locacao_quitada",
                locacao_id=travada.pk,
                codigo=travada.codigo,
                filial_id=travada.filial_id,
                cliente_id=travada.cliente_id,
                veiculo_id=travada.veiculo_id,
                vendedor_id=travada.vendedor_id,
                quitada_em=agora,
                valor_venda_centavos=valor_de_venda(travada),
                retirada_em=travada.retirada_em,
            )
    return True


def _fechar_pedido_de_cancelamento(locacao: Locacao) -> None:
    """B-01 da revisão de segurança da T-420: a quitação fecha o pedido `APR-02` ainda aberto,
    como a `AUT-17` na não retirada; depois dela, um pedido novo é recusado (`_pode_cancelar`:
    a locação está `encerrada`)."""
    if locacao.cancelamento_status != StatusDesconto.PENDENTE:
        return
    aprovacoes.cancelar_pendentes(
        origem_tipo=ORIGEM, origem_id=locacao.pk, motivo="Locação quitada"
    )
    locacao.refresh_from_db(fields=["cancelamento_status"])
    if locacao.cancelamento_status == StatusDesconto.PENDENTE:
        with auditar(
            locacao,
            "locacao.cancelar_pedido_cancelamento",
            Categoria.OPERACAO,
            motivo="Locação quitada",
            regra="LOC-16",
        ):
            locacao.cancelamento_status = StatusDesconto.CANCELADO
            locacao.save(update_fields=["cancelamento_status", "atualizado_em"])


# --- Planos de compra (tela Precos; só administrador; LOC-16) ---

PARCELAS_DO_PLANO = (2, 260)


def _validar_plano_compra(dados: dict[str, Any], exceto: int | None = None) -> None:
    erros: dict[str, list[str]] = {}
    minimo, maximo = PARCELAS_DO_PLANO
    if "parcelas" in dados and not minimo <= int(dados["parcelas"]) <= maximo:
        erros["parcelas"] = [f"Informe de {minimo} a {maximo} parcelas."]
    if "valor_parcela_centavos" in dados and int(dados["valor_parcela_centavos"]) <= 0:
        erros["valor_parcela_centavos"] = ["Informe o valor da parcela."]
    if (
        "categoria_id" in dados
        and not CategoriaVeiculo.objects.filter(pk=dados["categoria_id"]).exists()
    ):
        erros["categoria_id"] = ["Categoria não encontrada."]
    nome = dados.get("nome")
    if nome and PlanoCompra.objects.filter(nome__iexact=nome).exclude(pk=exceto or 0).exists():
        erros["nome"] = ["Já existe um plano com este nome."]
    if erros:
        raise ErroDeValidacao(erros)


def _gravar_plano_compra(plano: PlanoCompra, dados: dict[str, Any], acao: str) -> PlanoCompra:
    with transaction.atomic(), auditar(plano, acao, Categoria.CONFIGURACOES, regra="LOC-16"):
        for campo, valor in dados.items():
            setattr(plano, campo, valor)
        plano.save()
    return plano


def criar_plano_compra(dados: dict[str, Any]) -> PlanoCompra:
    """Vale para locações novas (LOC-15)."""
    dados = dict(dados)
    _validar_plano_compra(dados)
    return _gravar_plano_compra(PlanoCompra(), dados, "plano_compra.criar")


def editar_plano_compra(plano: PlanoCompra, dados: dict[str, Any]) -> PlanoCompra:
    """A mudança vale para locações novas; as confirmadas ficam com o plano congelado (LOC-15,
    CA-420-04)."""
    dados = dict(dados)
    _validar_plano_compra(dados, exceto=plano.pk)
    return _gravar_plano_compra(plano, dados, "plano_compra.editar")


# --- Planos especiais (tela Precos; só administrador) ---


def _validar_plano(dados: dict[str, Any]) -> dict[str, Any]:
    regra = dados.get("regra")
    erros: dict[str, list[str]] = {}
    if regra == PlanoEspecial.Regra.PRECO_FIXO:
        if not dados.get("preco_centavos"):
            erros["preco_centavos"] = ["Informe o preço do plano."]
        dados["desconto_pct"] = None
        dados["a_partir_do_periodo"] = None
    elif regra == PlanoEspecial.Regra.DESCONTO:
        pct = dados.get("desconto_pct")
        if pct is None or not Decimal(0) < Decimal(pct) <= Decimal(100):
            erros["desconto_pct"] = ["Informe um desconto entre 0,01% e 100%."]
        dados["preco_centavos"] = None
        dados["a_partir_do_periodo"] = dados.get("a_partir_do_periodo") or 1
    categorias = dados.get("categorias") or []
    if CategoriaVeiculo.objects.filter(pk__in=categorias).count() != len(set(categorias)):
        erros["categorias"] = ["Categoria não encontrada."]
    if erros:
        raise ErroDeValidacao(erros)
    return dados


def _nome_do_plano_em_uso(nome: str, exceto: int | None = None) -> None:
    if PlanoEspecial.objects.filter(nome__iexact=nome).exclude(pk=exceto or 0).exists():
        raise Conflito("nome_em_uso", "Já existe um plano com este nome")


def _gravar_plano(plano: PlanoEspecial, dados: dict[str, Any], acao: str) -> PlanoEspecial:
    categorias = dados.pop("categorias", None)
    with transaction.atomic(), auditar(plano, acao, Categoria.CONFIGURACOES, regra="LOC-01"):
        for campo, valor in dados.items():
            setattr(plano, campo, valor)
        plano.save()
        if categorias is not None:
            plano.categorias.set(categorias)
    return plano


def criar_plano(dados: dict[str, Any]) -> PlanoEspecial:
    """Vale para locações novas (LOC-15)."""
    dados = _validar_plano(dict(dados))
    _nome_do_plano_em_uso(dados["nome"])
    return _gravar_plano(PlanoEspecial(), dados, "plano_especial.criar")


def editar_plano(plano: PlanoEspecial, dados: dict[str, Any]) -> PlanoEspecial:
    """A mudança vale para locações novas; quem já confirmou mantém o preço (LOC-15)."""
    completos = {
        "regra": plano.regra,
        "preco_centavos": plano.preco_centavos,
        "desconto_pct": plano.desconto_pct,
        "a_partir_do_periodo": plano.a_partir_do_periodo,
        **dados,
    }
    completos = _validar_plano(completos)
    if "nome" in dados:
        _nome_do_plano_em_uso(dados["nome"], exceto=plano.pk)
    return _gravar_plano(plano, completos, "plano_especial.editar")
