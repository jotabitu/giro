"""Regras das vendas: o único lugar que cria venda e muda o status dela (ADR 0009).

- Venda da locação com intenção de compra (`VEN-29`, T-523): nasce na retirada, recebe a
  quitação (o resto da `VEN-11`, `LOC-16`, ADR 0037, itens 4 a 6) e é cancelada com a locação
  encerrada antes do fim. Não passa pelo fluxo de balcão (409 `VEN-29`).
- Venda de balcão, fase 1a da T-502 (ADR 0042, itens 2, 5, 9 e 11): `simular`, `criar`,
  `editar`, `enviar_proposta` (só o estado e a data; o e-mail é da 1c), `registrar_resposta`,
  `pedir_desconto`, `aplicar_decisao_desconto`, `perder` e `vencer_propostas` (`AUT-19`).
- Fase 1b (ADR 0042, itens 6, 6a e 7): `preparar_assinatura`, `cancelar_assinatura`, os
  assinantes da assinatura e da entrada, `concluir_se_pronto` e a perda com a entrada paga.
"""

import hashlib
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.db.models import Q
from django_tenants.utils import tenant_context

from apps.clientes import selectors as clientes_selectors
from apps.clientes import services as clientes_services
from apps.clientes.models import Cliente, StatusCliente
from apps.contas import selectors as contas_selectors
from apps.contratos import selectors as contratos_selectors
from apps.contratos import services as contratos_services
from apps.contratos.models import Contrato, StatusContrato
from apps.empresas import selectors as empresas_selectors
from apps.filiais import selectors as filiais_selectors
from apps.filiais.models import Filial
from apps.financeiro import services as financeiro
from apps.financeiro.models import (
    ContaReceber,
    FormaReembolso,
    RegraComissao,
    StatusConta,
    TipoConta,
)
from apps.notificacoes import services as notificacoes
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import VENDAVEIS, StatusVeiculo, Veiculo
from comum import aprovacoes, arquivos, estados, leituras, painel, relogio
from comum.auditoria import (
    ATOR_SISTEMA,
    Categoria,
    ator_atual,
    auditar,
    registrar_evento,
    usar_ator,
)
from comum.conexao import conexao
from comum.dinheiro import formatar_reais
from comum.documentos import placa_com_hifen, so_digitos
from comum.erros import Conflito, ErroDeRegra, ErroDeValidacao, SemPermissao
from comum.permissoes import filiais_permitidas

from . import calculo, compra
from . import contrato as contrato_da_venda
from .models import (
    ABERTAS,
    EM_ANDAMENTO,
    AntesDaAprovacao,
    DescontoPor,
    FormaVenda,
    Modalidade,
    OrigemVenda,
    SituacaoAprovacao,
    StatusVenda,
    Venda,
)

logger = logging.getLogger(__name__)

REGRA = "VEN-11"
# Quem registra a transferência no Detran (`vendas.md`, "Quem pode").
REGISTRAM_TRANSFERENCIA = frozenset({"administrador", "gerente"})
TRANSFERENCIA_JA_REGISTRADA = "A transferência desta venda já foi registrada."
REGRA_DA_LOCACAO = "VEN-29"
# VEN-29: os textos da venda da locação com intenção de compra.
SEGUE_A_LOCACAO = "Esta venda segue a locação {codigo}. Mude pela locação."
ENCERRADA_ANTES = "Locação {codigo} encerrada antes da quitação"
TRANSFERENCIA_DEPOIS_DA_QUITACAO = "A transferência sai depois da quitação da {codigo}."


def _data_local(filial: Filial, momento: datetime) -> date:
    return momento.astimezone(ZoneInfo(filial.fuso)).date()


def data_da_quitacao(venda: Venda) -> date:
    """O dia de onde a transferência conta, no fuso da filial: a quitação da locação, na venda
    da locação (`VEN-29`); o dia da venda, na de balcão (`VEN-17`)."""
    momento = venda.vendida_em
    if venda.origem == OrigemVenda.LOCACAO_COMPRA and venda.locacao_quitada_em is not None:
        momento = venda.locacao_quitada_em
    if momento is None:
        raise ValueError(f"{venda.codigo} sem vendida_em.")
    return _data_local(venda.filial, momento)


def _titulo_do_aviso(venda: Venda) -> str:
    """O texto da `LOC-16` (CA-420-11), com a placa com hífen e a data no fuso da filial."""
    quitada = data_da_quitacao(venda).strftime("%d/%m/%Y")
    codigo = venda.locacao.codigo if venda.locacao is not None else ""
    return (
        f"Fazer a transferência no Detran: {placa_com_hifen(venda.veiculo.placa)} para "
        f"{nome_do_comprador(venda)}. {codigo} quitada em {quitada}."
    )


def nome_do_comprador(venda: Venda) -> str:
    """O cliente ou, no interessado sem cadastro, o nome digitado (`VEN-14`)."""
    return venda.cliente.nome if venda.cliente is not None else venda.interessado_nome


def destinatarios_da_transferencia(filial: Filial) -> list[int]:
    """`LOC-16` (B-04, decisão do dono em 12 nov 2026): os gerentes ativos da filial (`FIL-02`)
    e os administradores ativos da empresa, com ou sem gerente na filial, sem repetir. Vale só
    para este aviso; os outros avisos "para o gerente" seguem a `FIL-02`."""
    ids = [g["id"] for g in filiais_selectors.gerentes(filial)]
    ids += contas_selectors.administradores().order_by("id").values_list("id", flat=True)
    return list(dict.fromkeys(ids))


def _avisar_gerentes(venda_id: int) -> None:
    """Depois do commit (ADR 0037, item 6): gerentes da filial e administradores, no sino e por
    e-mail. A chave faz a mesma venda avisar uma vez só."""
    venda = Venda.objects.select_related("filial", "veiculo", "cliente", "locacao").get(pk=venda_id)
    notificacoes.avisar(
        destinatarios_da_transferencia(venda.filial),
        tipo="transferencia_quitacao",
        titulo=_titulo_do_aviso(venda),
        link=f"/locacoes/{venda.locacao_id}",
        urgente=False,
        chave=f"quitacao-transferencia-{venda.pk}",
        por_email=True,
    )


def _perder_interessados(veiculo_id: int, exceto: int) -> None:
    """`VEN-10`: o veículo vendido leva os outros `interessado` dele para `perdida`."""
    interessados = Venda.objects.filter(veiculo_id=veiculo_id, status=StatusVenda.INTERESSADO)
    for outra in interessados.exclude(pk=exceto):
        _perder(outra, "veículo vendido", regra="VEN-10", acao="venda.perdida")


def descricao_da_locacao(codigo: str) -> str:
    """`VEN-29`: a descrição da venda da locação ("Locação com compra da LOC-2910")."""
    return f"{OrigemVenda.LOCACAO_COMPRA.label} da {codigo}"


def segue_a_locacao(venda: Venda) -> Conflito:
    """`VEN-29`: a venda da locação não muda pela tela de vendas (409)."""
    codigo = venda.locacao.codigo if venda.locacao is not None else ""
    return Conflito(REGRA_DA_LOCACAO, SEGUE_A_LOCACAO.format(codigo=codigo))


def criar_venda_da_locacao(
    *,
    locacao_id: int,
    codigo: str,
    filial_id: int,
    cliente_id: int,
    veiculo_id: int,
    vendedor_id: int | None,
    valor_venda_centavos: int | None,
    retirada_em: datetime,
) -> Venda:
    """`VEN-29`: a venda da locação com intenção de compra, que nasce na retirada já `vendida`,
    com a data da retirada e o valor de venda do veículo gravado na locação na confirmação.

    Idempotente pela locação (única): a segunda chamada devolve a venda que já existe. Sem
    contas a receber, sem contrato de compra e venda e sem comissão de venda (`FIN-09`: fica a
    da locação). O veículo continua `alugado` até a quitação. O ator é o Sistema."""
    with transaction.atomic():
        existente: Venda | None = (
            Venda.objects.select_for_update(of=("self",)).filter(locacao_id=locacao_id).first()
        )
        if existente is not None:
            if existente.origem != OrigemVenda.LOCACAO_COMPRA and retirada_em is not None:
                # VEN-29 (T-543): a venda que gerou a locação vira `vendida` na retirada.
                concluir_da_locacao(existente, retirada_em)
            return existente
        with usar_ator(ATOR_SISTEMA):
            venda = Venda(
                filial_id=filial_id,
                cliente_id=cliente_id,
                veiculo_id=veiculo_id,
                vendedor_id=vendedor_id,
                preco_tabela_centavos=valor_venda_centavos,
                preco_final_centavos=valor_venda_centavos or 0,
                status=StatusVenda.VENDIDA,
                vendida_em=retirada_em,
                ultimo_contato_em=retirada_em,
                origem=OrigemVenda.LOCACAO_COMPRA,
                locacao_id=locacao_id,
                descricao=descricao_da_locacao(codigo),
            )
            with auditar(
                venda, "venda.criar_da_locacao", Categoria.OPERACAO, regra=REGRA_DA_LOCACAO
            ):
                venda.save()
        painel.renovar()  # o vendido do mês, a meta e o ticket
    return venda


def registrar_quitacao_da_locacao(
    *,
    locacao_id: int,
    codigo: str,
    filial_id: int,
    cliente_id: int,
    veiculo_id: int,
    vendedor_id: int | None,
    quitada_em: datetime,
    valor_venda_centavos: int | None = None,
    retirada_em: datetime | None = None,
) -> Venda:
    """`VEN-29` (o resto da `VEN-11`): a quitação não cria venda nova. Na venda da locação, grava
    a quitação, passa o veículo de `alugado` para `vendido` (`VEN-06`), leva os interessados do
    veículo a `perdida` (`VEN-10`) e avisa os gerentes e administradores da transferência no
    Detran depois do commit. A venda que faltar (locação retirada antes da `VEN-29` e não
    migrada) nasce aqui, com a data da retirada. Idempotente pela data da quitação."""
    with transaction.atomic():
        venda = criar_venda_da_locacao(
            locacao_id=locacao_id,
            codigo=codigo,
            filial_id=filial_id,
            cliente_id=cliente_id,
            veiculo_id=veiculo_id,
            vendedor_id=vendedor_id,
            valor_venda_centavos=valor_venda_centavos,
            retirada_em=retirada_em or quitada_em,
        )
        travada: Venda = Venda.objects.select_for_update(of=("self",)).get(pk=venda.pk)
        venda = travada
        if venda.locacao_quitada_em is not None:
            return venda
        with usar_ator(ATOR_SISTEMA):
            with auditar(
                venda, "venda.quitacao_da_locacao", Categoria.OPERACAO, regra=REGRA_DA_LOCACAO
            ):
                venda.locacao_quitada_em = quitada_em
                venda.save(update_fields=["locacao_quitada_em", "atualizado_em"])
            veiculo = Veiculo.objects.get(pk=veiculo_id)
            if veiculo.status != StatusVeiculo.ALUGADO:
                # VEN-11: a quitação só vende o veículo `alugado`; o `reservado` → `vendido` é da
                # conclusão da venda com a assinatura (VEN-10, T-543).
                raise veiculos_services.transicao_invalida(veiculo.status, StatusVeiculo.VENDIDO)
            veiculos_services.transicionar(
                veiculo,
                StatusVeiculo.VENDIDO,
                origem=veiculos_services.OrigemDaMudanca("venda", venda.pk, venda.codigo),
                motivo=f"Quitação da {codigo}",
            )
            _perder_interessados(veiculo_id, venda.pk)
        # Na empresa da quitação, mesmo que o commit chegue com a conexão em outro schema: a
        # tarefa do Pix (`AUT-05`) volta ao public ao terminar (T-420).
        empresa = conexao().tenant
        venda_id = venda.pk

        def _depois() -> None:
            with tenant_context(empresa):
                _avisar_gerentes(venda_id)

        transaction.on_commit(_depois)
        painel.renovar()  # a pendência da transferência no Início, na hora
    return venda


def cancelar_venda_da_locacao(locacao_id: int, codigo: str) -> Venda | None:
    """`VEN-29`: a locação encerrada antes do fim leva a venda dela a `cancelada`, com o motivo
    "Locação LOC-x encerrada antes da quitação", sem os efeitos da `VEN-07` (não há parcela de
    venda nem comissão de venda, e o veículo segue o caminho da devolução). Sai do mês dela.
    Idempotente: a venda já cancelada, a quitada e a locação sem venda não mudam."""
    with transaction.atomic():
        venda: Venda | None = (
            Venda.objects.select_for_update(of=("self",))
            .filter(locacao_id=locacao_id, origem=OrigemVenda.LOCACAO_COMPRA)
            .first()
        )
        if (
            venda is None
            or venda.status != StatusVenda.VENDIDA
            or venda.locacao_quitada_em is not None
        ):
            return venda
        motivo = ENCERRADA_ANTES.format(codigo=codigo)
        with usar_ator(ATOR_SISTEMA):
            venda.cancelada_em = relogio.agora()
            venda.motivo_cancelamento = motivo
            estados.transicionar(
                venda,
                StatusVenda.CANCELADA,
                motivo=motivo,
                acao="venda.cancelar_da_locacao",
                regra=REGRA_DA_LOCACAO,
                mais_campos=("cancelada_em", "motivo_cancelamento"),
            )
        painel.renovar()
    return venda


def transferencia_pendente(venda: Venda) -> bool:
    """`VEN-11`, `VEN-17`, `VEN-29`: a venda `vendida` sem a transferência no Detran. A da
    locação, só depois da quitação: até lá o veículo é da locadora."""
    if venda.origem == OrigemVenda.LOCACAO_COMPRA and venda.locacao_quitada_em is None:
        return False
    return venda.status == StatusVenda.VENDIDA and venda.transferencia_feita_em is None


def q_transferencia_pendente() -> Q:
    """A mesma conta de `transferencia_pendente`, para filtrar no banco."""
    return Q(status=StatusVenda.VENDIDA, transferencia_feita_em__isnull=True) & (
        Q(origem=OrigemVenda.BALCAO) | Q(locacao_quitada_em__isnull=False)
    )


def pode_registrar_transferencia(venda: Venda, usuario: Any) -> bool:
    return (
        transferencia_pendente(venda)
        and getattr(usuario, "perfil", "") in REGISTRAM_TRANSFERENCIA
        and venda.filial_id in filiais_permitidas(usuario)
    )


def registrar_transferencia(venda: Venda, feita_em: date, usuario: Any) -> Venda:
    """ "Transferência feita" (`LOC-16`, CA-420-16; `VEN-17` na venda de balcão): fecha a tarefa
    da transferência no Detran.

    Só administrador e gerente da filial; a data não pode ser depois de hoje nem antes da venda
    (a quitação, na da locação). Registrar de novo é 409 (`VEN-11`; `VEN-17` na de balcão). O
    veículo continua `vendido`."""
    if getattr(usuario, "perfil", "") not in REGISTRAM_TRANSFERENCIA:
        raise SemPermissao("permissao", "Seu perfil não tem acesso a esta ação.")
    if venda.filial_id not in filiais_permitidas(usuario):
        raise SemPermissao("USR-07", "Você não tem acesso a esta filial")
    with transaction.atomic():
        venda = (
            Venda.objects.select_for_update(of=("self",))
            .select_related("filial", "locacao")
            .get(pk=venda.pk)
        )
        da_quitacao = venda.origem == OrigemVenda.LOCACAO_COMPRA
        regra = REGRA if da_quitacao else "VEN-17"
        if venda.transferencia_feita_em is not None:
            raise Conflito(regra, TRANSFERENCIA_JA_REGISTRADA)
        if venda.status != StatusVenda.VENDIDA:
            raise Conflito(regra, "A transferência sai depois de a venda ser concluída.")
        if da_quitacao and venda.locacao_quitada_em is None:
            codigo = venda.locacao.codigo if venda.locacao is not None else ""
            raise Conflito(REGRA_DA_LOCACAO, TRANSFERENCIA_DEPOIS_DA_QUITACAO.format(codigo=codigo))
        if feita_em > _data_local(venda.filial, relogio.agora()):
            raise ErroDeValidacao({"feita_em": ["A data não pode ser depois de hoje."]})
        if feita_em < data_da_quitacao(venda):
            antes = "da quitação" if da_quitacao else "da venda"
            raise ErroDeValidacao({"feita_em": [f"A data não pode ser antes {antes}."]})
        with auditar(venda, "venda.registrar_transferencia", Categoria.OPERACAO, regra=regra):
            venda.transferencia_feita_em = feita_em
            venda.transferencia_registrada_por = usuario
            venda.save(
                update_fields=[
                    "transferencia_feita_em",
                    "transferencia_registrada_por",
                    "atualizado_em",
                ]
            )
        painel.renovar()  # a pendência sai do Início na hora
    return venda


def cancelar(venda: Venda, motivo: str, usuario: Any) -> Venda:
    """`VEN-07`. O cancelamento da venda de balcão é da fase 2 (ADR 0042, item 10); a venda da
    locação segue a locação (409 `VEN-29`)."""
    if venda.origem == OrigemVenda.LOCACAO_COMPRA:
        raise segue_a_locacao(venda)
    raise Conflito("VEN-07", "O cancelamento de venda ainda não está disponível.")


# --- Venda de balcão: fase 1a da T-502 (ADR 0042) ---

ORIGEM = "venda"
LIMITE_DESCONTO_PCT = calculo.LIMITE_DESCONTO_PCT  # VEN-02
VENCE_EM_DIAS = 7  # VEN-13, AUT-19
# Quem cria e mexe na venda (ADR 0042, item 2); o financeiro só lê e o vistoriador nem vê.
CRIAM = frozenset({"administrador", "gerente", "vendedor"})
# VEN-19: a venda com a entrada paga só o gerente ou o administrador marca como perdida.
PERDEM_COM_ENTRADA_PAGA = frozenset({"administrador", "gerente"})
SO_GERENTE_PERDE = (
    "Só o gerente ou o administrador marca como perdida uma venda com a entrada paga."
)
MOTIVO_DO_REEMBOLSO = "Venda perdida com a entrada paga"  # VEN-19, DEV-02
# VEN-19 e ADR 0042, item 6a: os 409 VEN-06 do "Cancelar a assinatura".
ENTRADA_JA_PAGA = "A entrada já foi paga. Para desfazer, marque a venda como perdida."
CONTRATO_JA_ASSINADO = (
    "O cliente já assinou o contrato. Para mudar a proposta, marque esta venda como perdida e "
    "faça uma nova."
)
COM_ASSINATURA = "Cancele a assinatura para mudar a proposta."


class Acao:
    """O botão da Nova venda (`POST /api/vendas/`, campo `acao`)."""

    INTERESSADO = "interessado"
    ENVIAR = "enviar"
    PEDIR_APROVACAO = "pedir_aprovacao"
    TODAS = (INTERESSADO, ENVIAR, PEDIR_APROVACAO)


# Os campos que o cálculo grava (VEN-02, VEN-04).
CAMPOS_DO_CALCULO = (
    "desconto_por",  # VEN-02 (T-545)
    "preco_tabela_centavos",  # VEN-02 (T-545, ponto 4B): o preço final acima dele o sobe
    "desconto_pct",
    "desconto_centavos",
    "preco_final_centavos",
    "forma",
    "entrada_centavos",
    "num_parcelas",
    "juros_pct",
    "parcela_centavos",
    "periodicidade",  # VEN-04 (T-544)
    "parcela_modo",
    *compra.CAMPOS_DA_CONFIRMACAO,  # a edição que muda os juros limpa a confirmação
)
EDITAVEIS = ("forma", "desconto_pct", "preco_final_centavos", "parcelamento")
CAMPOS_DO_PARCELAMENTO = (
    "periodicidade",
    "parcelas",
    "entrada_centavos",
    "modo",
    "juros_mes_pct",
    "parcela_centavos",
)


def _pct_texto(pct: Decimal) -> str:
    return f"{Decimal(pct):.2f}%".replace(".", ",")


ACIMA_DO_LIMITE = calculo.ACIMA_DO_LIMITE
EM_APROVACAO = "A venda está esperando o gerente. Espere a decisão ou cancele o pedido."


def _origem(venda: Venda) -> financeiro.Origem:
    return financeiro.Origem(ORIGEM, venda.pk, venda.codigo)


def _perfil(usuario: Any) -> str:
    return str(getattr(usuario, "perfil", "") or "")


def _exigir_quem_vende(usuario: Any) -> None:
    if _perfil(usuario) not in CRIAM:
        raise SemPermissao("permissao", "Seu perfil não tem acesso a esta ação.")


def pode_mexer(venda: Venda, usuario: Any) -> bool:
    """O vendedor só nas dele (`USR-08`); gerente e administrador nas da filial (`USR-07`). A
    venda da locação não passa pelo fluxo (`VEN-29`)."""
    perfil = _perfil(usuario)
    return (
        perfil in CRIAM
        and venda.origem == OrigemVenda.BALCAO
        and venda.filial_id in filiais_permitidas(usuario)
        and (
            perfil != "vendedor"
            or venda.vendedor_id == getattr(usuario, "pk", None)
            or _do_site_sem_vendedor(venda)
        )
    )


def _do_site_sem_vendedor(venda: Venda) -> bool:
    """`VEN-28`: a venda do formulário que ninguém assumiu; os vendedores da filial agem nela."""
    return venda.vendedor_id is None and venda.contato_site_em is not None


def _exigir_mexer(venda: Venda, usuario: Any, *, gerando: bool = False) -> None:
    _exigir_quem_vende(usuario)
    if venda.origem != OrigemVenda.BALCAO:
        raise segue_a_locacao(venda)  # VEN-29
    if venda.locacao_id is not None and not gerando:
        raise locacao_ja_gerada(venda)  # VEN-29 (T-543): a proposta não se edita mais
    if venda.filial_id not in filiais_permitidas(usuario):
        raise SemPermissao("USR-07", "Você não tem acesso a esta filial")
    if (
        _perfil(usuario) == "vendedor"
        and venda.vendedor_id != getattr(usuario, "pk", None)
        and not _do_site_sem_vendedor(venda)
    ):
        raise SemPermissao("USR-08", "Você só mexe nas suas vendas.")


def _travar(venda: Venda | int) -> Venda:
    pk = venda if isinstance(venda, int) else venda.pk
    # Só a linha da venda: o cliente é nulo no interessado sem cadastro (junção externa).
    travada: Venda = (
        Venda.objects.select_for_update(of=("self",))
        .select_related("filial", "cliente", "veiculo")
        .get(pk=pk)
    )
    return travada


def _valor(dados: dict[str, Any], campo: str, atual: Any) -> Any:
    return dados.get(campo, atual)


def parcelamento_gravado(venda: Venda) -> dict[str, Any]:
    """O `parcelamento` gravado (`VEN-04`, T-544), com os nomes do contrato."""
    return {
        "periodicidade": venda.periodicidade,
        "parcelas": venda.num_parcelas,
        "entrada_centavos": venda.entrada_centavos,
        "modo": venda.parcela_modo,
        "juros_mes_pct": venda.juros_pct,
        "parcela_centavos": venda.parcela_centavos,
    }


def _parcelamento(venda: Venda, dados: dict[str, Any]) -> dict[str, Any]:
    """O gravado com o `parcelamento` de `dados` por cima. Mudar a forma limpa o gravado: só
    vale o que veio (juros de partida 0%, `VEN-04`, ponto 3B)."""
    forma = _valor(dados, "forma", venda.forma) or ""
    base = parcelamento_gravado(venda) if forma == venda.forma else {"juros_mes_pct": Decimal(0)}
    novos = dados.get("parcelamento") or {}
    return {
        **base,
        **{campo: valor for campo, valor in novos.items() if campo in CAMPOS_DO_PARCELAMENTO},
    }


def _pago_na_moto(venda: Venda) -> int | None:
    """VEI-13: o custo do veículo, para o lucro e a margem de quem vê o custo (`USR-09`)."""
    return compra.precos_pago(venda.veiculo) if venda.veiculo_id is not None else None


def _desconto(venda: Venda, dados: dict[str, Any]) -> tuple[str, Decimal, int | None]:
    """`VEN-02` (T-545, ponto 3A): o último digitado. Com `preco_final_centavos`, o preço; com
    `desconto_pct`, o percentual; sem nenhum dos dois, o que está gravado."""
    if dados.get("preco_final_centavos") is not None:
        return calculo.PRECO_FINAL, Decimal(0), int(dados["preco_final_centavos"])
    if "desconto_pct" in dados:
        return calculo.PERCENTUAL, Decimal(dados["desconto_pct"] or 0), None
    if venda.desconto_por == DescontoPor.PRECO_FINAL:
        return calculo.PRECO_FINAL, Decimal(0), venda.preco_final_centavos
    return calculo.PERCENTUAL, Decimal(venda.desconto_pct or 0), None


def campo_do_desconto(conta: calculo.Calculo) -> str:
    """O campo das recusas do desconto acima do limite: o que foi digitado (`vendas.md`, T-545)."""
    return "preco_final_centavos" if conta.desconto_por == calculo.PRECO_FINAL else "desconto_pct"


def _entrada(venda: Venda, dados: dict[str, Any]) -> calculo.Entrada:
    """A proposta da venda com as mudanças de `dados` por cima (para simular e editar)."""
    configuracao = empresas_selectors.configuracao()
    parcelamento = _parcelamento(venda, dados)
    juros = parcelamento.get("juros_mes_pct")
    desconto_por, pct, preco_final = _desconto(venda, dados)
    return calculo.Entrada(
        preco_tabela_centavos=venda.preco_tabela_centavos or 0,
        desconto_pct=pct,
        desconto_por=desconto_por,
        preco_final_digitado_centavos=preco_final,
        desconto_aprovado_centavos=venda.desconto_aprovado_centavos,
        forma=_valor(dados, "forma", venda.forma) or "",
        entrada_centavos=parcelamento.get("entrada_centavos"),
        num_parcelas=parcelamento.get("parcelas"),
        juros_pct=None if juros is None else Decimal(str(juros)),
        comissao_pct=Decimal(configuracao.comissao_venda_pct),
        desconto_aprovado_pct=venda.desconto_aprovado_pct,
        troca_centavos=venda.troca_valor_centavos or 0,
        periodicidade=parcelamento.get("periodicidade"),
        modo=parcelamento.get("modo"),
        parcela_digitada_centavos=parcelamento.get("parcela_centavos"),
        pago_na_moto_centavos=_pago_na_moto(venda),
    )


def calculo_da_venda(venda: Venda) -> calculo.Calculo:
    """O cálculo com o que está gravado (o detalhe e a lista mostram)."""
    return calculo.calcular(_entrada(venda, {}))


def _aplicar(venda: Venda, conta: calculo.Calculo) -> None:
    """Grava a conta. No `calcular`, a parcela do PMT; no `digitar`, a digitada e os juros da
    bisseção (`VEN-04`). Mudar a forma ou os juros limpa a confirmação dos juros (`VEN-30`)."""
    parcelada = conta.forma == calculo.ENTRADA_PARCELAS
    if conta.forma != venda.forma or Decimal(conta.juros_pct) != Decimal(venda.juros_pct or 0):
        compra.limpar_confirmacao(venda)
    venda.desconto_por = conta.desconto_por
    venda.preco_tabela_centavos = conta.preco_tabela_centavos or venda.preco_tabela_centavos
    venda.desconto_pct = conta.desconto_pct
    venda.desconto_centavos = conta.desconto_centavos
    venda.preco_final_centavos = conta.preco_final_centavos
    venda.forma = conta.forma
    venda.entrada_centavos = conta.entrada_centavos
    venda.num_parcelas = conta.num_parcelas
    venda.juros_pct = conta.juros_pct
    parcela = conta.parcela_centavos
    if parcela is None and conta.modo == calculo.DIGITAR:
        parcela = conta.parcela_digitada_centavos  # o parcelamento parcial do `interessado`
    venda.parcela_centavos = parcela if parcelada else None
    venda.periodicidade = conta.periodicidade if parcelada else None
    venda.parcela_modo = conta.modo if parcelada else None


def _veiculo_para_venda(veiculo_id: Any, usuario: Any, *, travar: bool = False) -> Veiculo:
    """`VEN-01` (T-543): todo veículo vendável (nem `alugado`, nem `reservado`, nem `vendido`,
    nem `baixado`), com o valor de venda, numa filial da pessoa."""
    veiculo: Veiculo | None = Veiculo.objects.filter(
        pk=veiculo_id, filial_id__in=filiais_permitidas(usuario)
    ).first()
    if veiculo is None:
        raise ErroDeValidacao({"veiculo_id": ["Escolha um veículo."]})
    if travar:
        veiculo = veiculos_services.travar(veiculo)
    if veiculo.status not in VENDAVEIS:
        raise Conflito("VEN-01", motivo_de_nao_vender(veiculo) or NAO_PODE_MAIS)
    return veiculo


PRECO_TRAVADO = "O preço de tabela vem do valor de venda do veículo. Use o desconto."
INFORME_O_PRECO = "Informe o preço de tabela."
SEM_VALOR_DE_VENDA = "Este veículo não tem valor de venda. Informe o preço de tabela na proposta."


def preco_travado(venda: Venda) -> bool:
    """VEN-01 (T-543): o preço veio do veículo (o campo vem travado); o digitado se muda."""
    return venda.preco_tabela_digitado_por_id is None and venda.preco_tabela_centavos is not None


def preco_digitado_texto(venda: Venda) -> str | None:
    """VEN-01: "Preço de tabela digitado por Bruna Alves" (detalhe e pedido de desconto)."""
    por = venda.preco_tabela_digitado_por
    return f"Preço de tabela digitado por {por.nome}" if por is not None else None


def _preco_de_tabela(veiculo: Veiculo, dados: dict[str, Any], venda: Venda | None) -> int | None:
    """VEN-01 (T-543): o valor de venda do veículo, travado; sem ele, o digitado na venda. O
    mandado igual ao do veículo é ignorado, e diferente recebe 400 no campo."""
    mandado = dados.get("preco_tabela_centavos")
    if venda is not None and venda.preco_tabela_centavos is not None:
        if not preco_travado(venda):
            return int(mandado) if mandado is not None else venda.preco_tabela_centavos
        # VEN-01: o preço de tabela de cada venda fica gravado nela; o valor de venda do veículo
        # mudado depois (por Planos e preços ou por outra venda, T-545 · 4B) não a muda.
        if mandado is not None and int(mandado) != venda.preco_tabela_centavos:
            raise ErroDeValidacao({"preco_tabela_centavos": [PRECO_TRAVADO]})
        return int(venda.preco_tabela_centavos)
    if veiculo.valor_venda_centavos:
        if mandado is not None and int(mandado) != veiculo.valor_venda_centavos:
            raise ErroDeValidacao({"preco_tabela_centavos": [PRECO_TRAVADO]})
        return int(veiculo.valor_venda_centavos)
    if mandado is not None and int(mandado) <= 0:
        raise ErroDeValidacao({"preco_tabela_centavos": [INFORME_O_PRECO]})
    return int(mandado) if mandado is not None else None


def _exigir_preco(preco: int | None) -> None:
    if not preco:
        raise ErroDeValidacao({"preco_tabela_centavos": [INFORME_O_PRECO]})


def preco_aumentado_texto(venda: Venda) -> str | None:
    """VEN-02 (T-545, ponto 4B): "Preço de tabela aumentado por Bruna Alves na VEN-0177"."""
    por = venda.preco_tabela_aumentado_por
    if por is None:
        return None
    return f"Preço de tabela aumentado por {por.nome} na {venda.codigo}"


def _marcar_subida(venda: Venda, conta: calculo.Calculo, por: Any) -> bool:
    """VEN-02 (T-545, ponto 4B): o preço final acima do preço de tabela vira o preço de tabela.
    Sem preço antes, é o preço digitado da T-543 (`preco_tabela_digitado_por`); com preço, quem o
    aumentou. Devolve se subiu (o veículo sobe junto, ao gravar)."""
    if not conta.preco_tabela_sobe:
        return False
    venda.preco_tabela_centavos = conta.preco_tabela_centavos
    quem = por if getattr(por, "pk", None) else None
    if conta.preco_tabela_antes_centavos is None:
        if venda.preco_tabela_digitado_por_id is None:
            venda.preco_tabela_digitado_por = quem
    else:
        venda.preco_tabela_aumentado_por = quem
    return True


def _gravar_preco_no_veiculo(venda: Venda, por: Any, subiu: bool = False) -> None:
    """VEN-01, VEI-13: o primeiro preço digitado grava o valor de venda do veículo (nada muda
    se ele já tem). VEN-02 (T-545, ponto 4B): o preço final acima da tabela sobe o valor de
    venda do veículo, se ele está vazio ou é menor; ele nunca desce por aqui."""
    if not venda.preco_tabela_centavos:
        return
    if subiu:
        veiculos_services.subir_valor_venda_pela_venda(
            venda.veiculo, venda.preco_tabela_centavos, por, venda.codigo
        )
    elif venda.preco_tabela_digitado_por_id is not None:
        veiculos_services.gravar_valor_venda_pela_venda(
            venda.veiculo, venda.preco_tabela_centavos, por, venda.codigo
        )


AVISO_TABELA_SOBE = "O preço de tabela passa a {valor}, e o valor de venda do veículo também."
AVISO_SO_A_TABELA_SOBE = "O preço de tabela passa a {valor}."


def tabela_sobe(conta: calculo.Calculo, veiculo: Veiculo | None) -> dict[str, Any] | None:
    """VEN-02 (T-545, ponto 4B), ao vivo: `preco_tabela_sobe` do `simular`. `veiculo_sobe`: o
    veículo não tem valor de venda, ou tem um menor que o novo."""
    if not conta.preco_tabela_sobe:
        return None
    atual = getattr(veiculo, "valor_venda_centavos", None)
    return {
        "de_centavos": conta.preco_tabela_antes_centavos,
        "para_centavos": conta.preco_tabela_centavos,
        "veiculo_sobe": not atual or atual < conta.preco_tabela_centavos,
    }


def aviso_tabela_sobe(sobe: dict[str, Any] | None) -> str | None:
    if sobe is None:
        return None
    modelo = AVISO_TABELA_SOBE if sobe["veiculo_sobe"] else AVISO_SO_A_TABELA_SOBE
    return modelo.format(valor=formatar_reais(sobe["para_centavos"]))


NAO_PODE_MAIS = "Este veículo não pode mais ser vendido."


def _codigo_do_bloco(veiculo: Veiculo, bloco: str) -> str | None:
    dados = leituras.bloco("veiculos.Veiculo", bloco, veiculo) or {}
    codigo = dados.get("codigo")
    return str(codigo) if codigo else None


def motivo_de_nao_vender(veiculo: Veiculo, *, assinatura: bool = False) -> str | None:
    """Os textos da `VEN-19` (T-543) para o veículo que não pode ser vendido agora; `None` quando
    pode. `assinatura`: o `em_manutencao` e o `em_movimentacao` recebem proposta, mas a
    assinatura espera a OS ou a chegada (`VEN-01`)."""
    status = veiculo.status
    if status == StatusVeiculo.RESERVADO:
        codigo = _codigo_do_bloco(veiculo, "reserva")
        return f"Este veículo está reservado na {codigo}." if codigo else NAO_PODE_MAIS
    if status == StatusVeiculo.ALUGADO:
        codigo = _codigo_do_bloco(veiculo, "locacao_atual")
        return f"Este veículo está alugado na {codigo}." if codigo else NAO_PODE_MAIS
    if status in (StatusVeiculo.VENDIDO, StatusVeiculo.BAIXADO):
        return NAO_PODE_MAIS
    if assinatura and status == StatusVeiculo.EM_MANUTENCAO:
        return "Este veículo está na oficina. Prepare a assinatura depois da OS."
    if assinatura and status == StatusVeiculo.EM_MOVIMENTACAO:
        return "Este veículo está em movimentação. Prepare a assinatura depois da chegada."
    return None


def _estado_antes(venda: Venda) -> veiculos_services.EstadoAntes | None:
    if not venda.veiculo_status_antes:
        return None
    return veiculos_services.EstadoAntes(venda.veiculo_status_antes, venda.veiculo_motivo_antes)


def _soltar_veiculo(venda: Venda) -> None:
    """`VEN-10` (T-543): a venda que segurava o veículo (assinatura preparada) o devolve ao estado
    de antes, na transação de quem chama: assinatura cancelada ou venda perdida."""
    antes = _estado_antes(venda)
    if antes is None:
        return
    veiculos_services.soltar_da_venda(
        venda.veiculo,
        antes,
        veiculos_services.OrigemDaMudanca(ORIGEM, venda.pk, venda.codigo),
    )
    venda.veiculo_status_antes = ""
    venda.veiculo_motivo_antes = ""
    venda.save(update_fields=["veiculo_status_antes", "veiculo_motivo_antes", "atualizado_em"])


def _cliente(cliente_id: Any) -> Cliente:
    """Sempre dentro da transação do criar e do editar: trava o cliente contra o excluir
    (CLI-13; T-517, Segurança no #679, B2)."""
    return clientes_services.travar_para_vincular(cliente_id)


def _interessado(dados: dict[str, Any]) -> tuple[str, str]:
    """`VEN-14`: o interessado sem cadastro, só nome e celular (como o do catálogo)."""
    nome = str(dados.get("nome") or "").strip()
    celular = so_digitos(str(dados.get("celular") or ""))
    erros: dict[str, list[str]] = {}
    if not nome:
        erros["interessado.nome"] = ["Informe o nome."]
    if not celular:
        erros["interessado.celular"] = ["Informe o celular."]
    elif not 10 <= len(celular) <= 13:
        erros["interessado.celular"] = ["Telefone inválido."]
    if erros:
        raise ErroDeValidacao(erros)
    return nome[:150], celular


def _exigir_proposta_completa(
    cliente: Cliente | None,
    conta: calculo.Calculo,
    compra_erros: dict[str, list[str]] | None = None,
) -> None:
    """`VEN-14`: a proposta pede o cliente cadastrado com CPF (ou CNPJ); `VEN-03`: a forma, ou, na
    locação com compra (`VEN-30`, T-543), as condições completas (`compra_erros` é o que falta)."""
    if cliente is None:
        raise ErroDeValidacao(
            {"cliente_id": ["Cadastre o cliente com o CPF para enviar a proposta."]}
        )
    if not cliente.documento:
        raise ErroDeValidacao({"cliente_id": ["Complete o CPF do cliente para enviar a proposta."]})
    if conta.erros:
        raise ErroDeValidacao(conta.erros)
    if compra_erros is not None:
        if compra_erros:
            raise ErroDeValidacao(compra_erros)
        return
    if not conta.completo:
        raise ErroDeValidacao(conta.faltam or {"forma": ["Escolha a forma de pagamento."]})


def locacao_ja_gerada(venda: Venda) -> Conflito:
    """VEN-29 (T-543): depois do "Gerar locação", a proposta não se edita."""
    codigo = venda.locacao.codigo if venda.locacao is not None else ""
    return Conflito(
        "VEN-29", f"A locação {codigo} já foi gerada. Cancele a locação para mudar a proposta."
    )


def locacao_gerada(venda: Venda) -> bool:
    """VEN-29 (T-543): a venda de balcão que já gerou a locação com compra."""
    return venda.origem == OrigemVenda.BALCAO and venda.locacao_id is not None


def compra_ligada_agora() -> bool:
    """LOC-18: a chave ligada e o módulo de vendas (a mesma conta de `locacoes`)."""
    from apps.locacoes import services as locacoes_services

    return locacoes_services.compra_ligada()


def _exigir_compra_ligada() -> None:
    """LOC-18 (T-543): a locação com compra só com a chave ligada e o módulo de vendas."""
    from apps.locacoes import services as locacoes_services

    if not locacoes_services.compra_ligada():
        raise Conflito("LOC-18", locacoes_services.COMPRA_DESLIGADA)


def bloco_da_compra(venda: Venda, preco_final: int, perfil: str) -> dict[str, Any] | None:
    """`calculo.compra` (VEN-30): a conta das condições gravadas; nulo na venda normal ou com
    as condições incompletas."""
    if not compra.e_compra(venda):
        return None
    condicoes = compra.com_as_novas(venda, None)
    resultado, _ = compra.simular(condicoes, preco_final, venda.veiculo)
    return compra.bloco(resultado, condicoes, perfil) if resultado is not None else None


def _condicoes_da_compra(
    venda: Venda, dados: dict[str, Any], preco_final: int
) -> tuple[dict[str, Any] | None, Any, dict[str, list[str]] | None]:
    """VEN-30: na compra, as condições (gravadas + novas), a conta e o que falta; na venda
    normal, `(None, None, None)`."""
    if not compra.e_compra(venda):
        return None, None, None
    condicoes = compra.com_as_novas(venda, dados.get("condicoes_compra"))
    resultado, erros = compra.simular(condicoes, preco_final, venda.veiculo)
    return condicoes, resultado, erros


def venda_em_andamento(veiculo_id: int, exceto: int | None = None) -> Venda | None:
    """`VEN-10`: a venda aberta do veículo (`interessado` não conta)."""
    abertas = Venda.objects.filter(veiculo_id=veiculo_id, status__in=ABERTAS)
    if exceto is not None:
        abertas = abertas.exclude(pk=exceto)
    venda: Venda | None = abertas.order_by("id").first()
    return venda


def _em_andamento(venda: Venda) -> Conflito:
    # `venda_id` leva o "Ver a venda" do diálogo da ficha do veículo à venda certa (VEI-23).
    return Conflito(
        "VEN-10",
        f"Este veículo tem uma venda em andamento ({venda.codigo}).",
        {"venda_id": venda.pk},
    )


def _conferir_ven_10(veiculo_id: int, exceto: int | None = None) -> None:
    outra = venda_em_andamento(veiculo_id, exceto)
    if outra is not None:
        raise _em_andamento(outra)


def trava_do_estoque(veiculo: Veiculo) -> None:
    """Registrada em `veiculos` no `ready()` (ADR 0042, item 1): o veículo com venda aberta não
    volta para a frota nem é baixado (409 `VEN-10`)."""
    _conferir_ven_10(veiculo.pk)


def _salvar_abrindo(funcao: Any, veiculo_id: int, exceto: int | None) -> None:
    """Grava o que abre a venda; na corrida pelo mesmo veículo, o único do banco responde e a
    resposta é o 409 `VEN-10`, como na conferência."""
    try:
        with transaction.atomic():
            funcao()
    except IntegrityError as erro:
        if "uma_venda_aberta_por_veiculo" not in str(erro):
            raise
        outra = venda_em_andamento(veiculo_id, exceto)
        if outra is None:
            raise
        raise _em_andamento(outra) from erro


def simular(dados: dict[str, Any], usuario: Any) -> tuple[calculo.Calculo, Decimal, dict[str, Any]]:
    """Só a conta, sem gravar (ADR 0005): a tela chama a cada mudança. Com `venda_id`, parte da
    venda (preço de tabela copiado e desconto já aprovado); senão, do veículo. Devolve também o
    limite do desconto sem o gerente."""
    _exigir_quem_vende(usuario)
    if dados.get("venda_id"):
        venda: Venda | None = (
            Venda.objects.filter(pk=dados["venda_id"], origem=OrigemVenda.BALCAO)
            .select_related("filial")
            .first()
        )
        if venda is None or not pode_mexer(venda, usuario):
            raise ErroDeValidacao({"venda_id": ["Venda não encontrada."]})
        if not preco_travado(venda) and dados.get("preco_tabela_centavos") is not None:
            venda.preco_tabela_centavos = int(dados["preco_tabela_centavos"])
        travado = preco_travado(venda)
    else:
        veiculo = _veiculo_para_venda(dados.get("veiculo_id"), usuario)
        venda = Venda(veiculo=veiculo, preco_tabela_centavos=_preco_de_tabela(veiculo, dados, None))
        travado = bool(veiculo.valor_venda_centavos)
    venda.modalidade = dados.get("modalidade") or venda.modalidade
    compra.recusar_pagamento_na_compra(dados, venda.modalidade, venda.forma)
    conta = calculo.calcular(_entrada(venda, dados))
    # VEN-29, VEN-30 (T-543): na compra, a conta das condições, sem 400 (a cada tecla).
    bloco: dict[str, Any] | None = None
    compra_erros: dict[str, list[str]] = {}
    if compra.e_compra(venda):
        condicoes = compra.com_as_novas(venda, dados.get("condicoes_compra"))
        resultado, compra_erros = compra.simular(
            condicoes, conta.preco_final_centavos, getattr(venda, "veiculo", None)
        )
        if resultado is not None:
            bloco = compra.bloco(resultado, condicoes, getattr(usuario, "perfil", ""))
    # VEN-02 (T-545, ponto 4B): o preço final acima da tabela, só a conta e o aviso.
    sobe = tabela_sobe(conta, getattr(venda, "veiculo", None))
    # VEN-01 (T-543): a tela sabe se o campo abre; sem preço, `null` e o aviso.
    extras = {
        "compra": bloco,
        "erros": {**conta.faltam, **conta.erros, **compra_erros},
        # VEN-04 (T-544): a conta da entrada + parcelas; o custo só para quem vê (USR-09).
        "parcelamento": calculo.parcelamento(conta, _perfil(usuario) in compra.VEEM_CUSTO),
        "preco_tabela_travado": travado,
        "aviso_preco": None if travado else SEM_VALOR_DE_VENDA,
        "preco_tabela_centavos": (
            conta.preco_tabela_centavos if sobe is not None else venda.preco_tabela_centavos
        ),
        "preco_tabela_sobe": sobe,
        "aviso_preco_tabela": aviso_tabela_sobe(sobe),
    }
    return conta, calculo.limite_efetivo(venda.desconto_aprovado_pct), extras


def _nota_do_pedido(venda: Venda) -> str:
    """O limite e, com o preço digitado (VEN-01, T-543), quem o digitou: o gerente vê que ele não
    veio de Planos e preços."""
    limite = f"O limite da venda é {_pct_texto(LIMITE_DESCONTO_PCT)}."
    # VEN-02 (T-545, ponto 4B): e quem subiu o preço de tabela pelo preço final.
    quem = [t for t in (preco_digitado_texto(venda), preco_aumentado_texto(venda)) if t]
    return " ".join([*(f"{t}." for t in quem), limite])


def _resumo_do_pedido(venda: Venda) -> aprovacoes.Resumo:
    veiculo = venda.veiculo
    forma = forma_texto(venda)
    return aprovacoes.Resumo(
        [
            ("Veículo", f"{veiculo.marca} {veiculo.modelo} · {placa_com_hifen(veiculo.placa)}"),
            ("Preço de tabela", formatar_reais(venda.preco_tabela_centavos or 0)),
            ("Com desconto", formatar_reais(venda.preco_final_centavos)),
            (
                "Desconto",
                f"{formatar_reais(venda.desconto_centavos)} · {_pct_texto(venda.desconto_pct)}",
            ),
            ("Forma", forma),
        ],
        _nota_do_pedido(venda),
    )


def _abrir_pedido(venda: Venda, por: Any, motivo: str) -> None:
    """`APR-01` pela porta de `comum.aprovacoes` (ADR 0019). O `valor_centavos` é o desconto em
    reais (tabela − com desconto), que os "Descontos aprovados" da `APR-12` somam, como na
    locação; o preço final pedido vai no `resumo`. Com o preço final digitado (`VEN-02`, T-545),
    o `detalhe` e os `dados` levam o preço."""
    por_preco = venda.desconto_por == DescontoPor.PRECO_FINAL
    detalhe = (
        f"{venda.codigo} · {nome_do_comprador(venda)} · "
        f"desconto de {_pct_texto(venda.desconto_pct)}"
    )
    dados: dict[str, Any] = {"desconto_pct": str(venda.desconto_pct)}
    if por_preco:
        detalhe += f" · preço final {formatar_reais(venda.preco_final_centavos)}"
        dados.update(
            desconto_por=venda.desconto_por, preco_final_centavos=venda.preco_final_centavos
        )
    ref = aprovacoes.pedir(
        tipo="APR-01",
        origem_tipo=ORIGEM,
        origem_id=venda.pk,
        origem_codigo=venda.codigo,
        filial_id=venda.filial_id,
        solicitante=por,
        titulo="Desconto acima do limite",
        detalhe=detalhe,
        motivo=motivo or None,
        valor_centavos=venda.desconto_centavos,
        pct=venda.desconto_pct,
        dados=dados,
        resumo=_resumo_do_pedido(venda),
    )
    venda.pedido_aprovacao_id = ref.id
    venda.aprovacao = SituacaoAprovacao.PENDENTE
    venda.desconto_pedido_pct = venda.desconto_pct
    venda.desconto_pedido_por = venda.desconto_por
    venda.aprovacao_decidida_por = None
    venda.save(
        update_fields=[
            "pedido_aprovacao_id",
            "aprovacao",
            "desconto_pedido_pct",
            "desconto_pedido_por",
            "aprovacao_decidida_por",
            "atualizado_em",
        ]
    )


def _comissao(venda: Venda) -> tuple[int, Decimal]:
    pct = Decimal(empresas_selectors.configuracao().comissao_venda_pct)
    return calculo.arredondar(Decimal(venda.preco_final_centavos) * pct / calculo.CEM), pct


def _lancar_comissao_pendente(venda: Venda) -> None:
    """`FIN-09`: o pedido de desconto lança a comissão `pendente` sobre o preço final pedido; se
    já existe (pedido de novo), é recalculada. O vendedor é quem criou a venda."""
    if venda.vendedor_id is None:
        return
    valor, pct = _comissao(venda)
    financeiro.lancar_comissao(
        _origem(venda),
        usuario_id=venda.vendedor_id,
        valor_centavos=valor,
        regra=RegraComissao.PERCENTUAL_VENDA,
        base_centavos=venda.preco_final_centavos,
        pct=pct,
    )
    _recalcular_comissao(venda)


def _recalcular_comissao(venda: Venda) -> None:
    """`FIN-09`: o preço mudou (edição ou recusa); só a `pendente` acompanha."""
    valor, _ = _comissao(venda)
    financeiro.recalcular_comissao(
        _origem(venda), base_centavos=venda.preco_final_centavos, valor_centavos=valor
    )


def criar(dados: dict[str, Any], por: Any, acao: str) -> Venda:
    """A Nova venda (ADR 0042, item 5). `interessado`: aceita cliente incompleto ou só nome e
    celular (`VEN-14`). `enviar` e `pedir_aprovacao` pedem o cliente com CPF e a forma completa,
    e abrem a venda do veículo (409 `VEN-10` se já há outra). O vendedor é quem cria (`FIN-09`);
    o preço de tabela é copiado do veículo (`VEN-01`) e não muda depois."""
    _exigir_quem_vende(por)
    if acao not in Acao.TODAS:
        raise ErroDeValidacao({"acao": ["Escolha interessado, enviar ou pedir_aprovacao."]})
    modalidade = dados.get("modalidade") or Modalidade.VENDA
    compra.recusar_pagamento_na_compra(dados, modalidade)
    if modalidade == Modalidade.LOCACAO_COMPRA:
        _exigir_compra_ligada()
    with transaction.atomic():
        veiculo = _veiculo_para_venda(dados.get("veiculo_id"), por, travar=True)
        cliente: Cliente | None = None
        nome = celular = ""
        if dados.get("cliente_id"):
            cliente = _cliente(dados["cliente_id"])
        elif dados.get("interessado"):
            nome, celular = _interessado(dados["interessado"])
        else:
            raise ErroDeValidacao(
                {"cliente_id": ["Escolha o cliente ou informe o nome e o celular."]}
            )
        venda = Venda(
            filial_id=veiculo.filial_id,
            veiculo=veiculo,
            cliente=cliente,
            interessado_nome=nome,
            interessado_celular=celular,
            vendedor=por if getattr(por, "pk", None) is not None else None,
            preco_tabela_centavos=_preco_de_tabela(veiculo, dados, None),
            origem=OrigemVenda.BALCAO,
            modalidade=modalidade,
        )
        if not veiculo.valor_venda_centavos and venda.preco_tabela_centavos is not None:
            venda.preco_tabela_digitado_por = por if getattr(por, "pk", None) else None
        conta = calculo.calcular(_entrada(venda, dados))
        if conta.erros:
            raise ErroDeValidacao(conta.erros)
        campo = campo_do_desconto(conta)
        if acao != Acao.PEDIR_APROVACAO and conta.precisa_aprovacao:
            raise ErroDeValidacao({campo: [ACIMA_DO_LIMITE]})
        if acao == Acao.PEDIR_APROVACAO and not conta.precisa_aprovacao:
            raise ErroDeValidacao({campo: ["Até 5% você dá sem o gerente. Use Salvar proposta."]})
        subiu = _marcar_subida(venda, conta, por)
        condicoes, resultado, compra_erros = _condicoes_da_compra(
            venda, dados, conta.preco_final_centavos
        )
        if acao != Acao.INTERESSADO:
            _exigir_preco(venda.preco_tabela_centavos)
            _exigir_proposta_completa(cliente, conta, compra_erros)
            _conferir_ven_10(veiculo.pk)
        _aplicar(venda, conta)
        if condicoes is not None:
            compra.aplicar(venda, condicoes, resultado)
        agora = relogio.agora()
        venda.ultimo_contato_em = agora
        if acao == Acao.INTERESSADO:
            venda.status = StatusVenda.INTERESSADO
        elif acao == Acao.ENVIAR:
            venda.status = StatusVenda.PROPOSTA
            venda.proposta_enviada_em = venda.entrou_proposta_em = agora
        else:
            venda.status = StatusVenda.AGUARDANDO_APROVACAO
            venda.status_antes_aprovacao = AntesDaAprovacao.INTERESSADO
            venda.entrou_negociacao_em = agora

        def _gravar() -> None:
            with auditar(venda, "venda.criar", Categoria.OPERACAO, regra="VEN-13"):
                venda.save()

        _salvar_abrindo(_gravar, veiculo.pk, None)
        _gravar_preco_no_veiculo(venda, por, subiu)
        if acao != Acao.INTERESSADO:
            compra.exigir_juros_confirmados(venda, bool(dados.get("confirmar_juros")), por)
        if acao == Acao.ENVIAR:
            _agendar_envio(venda)
        if acao == Acao.PEDIR_APROVACAO:
            _abrir_pedido(venda, por, str(dados.get("motivo") or "").strip())
            if not compra.e_compra(venda):  # VEN-29, FIN-09: sem comissão de venda
                _lancar_comissao_pendente(venda)
    return venda


def editar(venda: Venda, dados: dict[str, Any], por: Any) -> Venda:
    """Os campos da proposta, antes da assinatura (ADR 0042, item 5). Em `aguardando_aprovacao`
    não edita (409 `APR-01`); desconto acima do limite não grava (400 `VEN-02`). Os juros são
    copiados da empresa de novo e a comissão pendente acompanha o preço (`FIN-09`)."""
    _exigir_mexer(venda, por)
    with transaction.atomic():
        venda = _travar(venda)
        _assumir_ao_agir(venda, por)
        if venda.status == StatusVenda.AGUARDANDO_APROVACAO:
            raise Conflito("APR-01", EM_APROVACAO)
        if venda.status not in EM_ANDAMENTO:
            raise Conflito("transicao_venda", "Esta venda não se edita mais.")
        if venda.contrato_id is not None:
            raise Conflito("VEN-06", COM_ASSINATURA)
        cliente = venda.cliente
        nome, celular = venda.interessado_nome, venda.interessado_celular
        quem_antes = (venda.cliente_id, nome, celular)
        if dados.get("cliente_id"):
            cliente = _cliente(dados["cliente_id"])
            nome = celular = ""
        elif dados.get("interessado"):
            if cliente is not None:
                raise ErroDeValidacao({"interessado": ["A venda já tem cliente cadastrado."]})
            nome, celular = _interessado(dados["interessado"])
        modalidade_antes = venda.modalidade
        venda.modalidade = dados.get("modalidade") or venda.modalidade
        compra.recusar_pagamento_na_compra(dados, venda.modalidade, venda.forma)
        mudou_modalidade = venda.modalidade != modalidade_antes
        if venda.modalidade == Modalidade.LOCACAO_COMPRA:
            _exigir_compra_ligada()  # LOC-18: só voltar para a venda normal passa
        if venda.locacao_id is not None:
            raise locacao_ja_gerada(venda)
        if mudou_modalidade and venda.modalidade == Modalidade.LOCACAO_COMPRA:
            venda.forma, venda.entrada_centavos, venda.num_parcelas = "", None, None
        elif mudou_modalidade:
            compra.aplicar(venda, None)  # VEN-29: mudar limpa as condições da compra
        propostos = {campo: dados[campo] for campo in EDITAVEIS if campo in dados}
        veiculo = veiculos_services.travar(venda.veiculo)
        preco_antes = venda.preco_tabela_centavos
        venda.preco_tabela_centavos = _preco_de_tabela(veiculo, dados, venda)
        sem_valor = not veiculo.valor_venda_centavos  # VEN-01: o primeiro preço digitado
        if preco_antes is None and venda.preco_tabela_centavos is not None and sem_valor:
            venda.preco_tabela_digitado_por = por if getattr(por, "pk", None) else None
        conta = calculo.calcular(_entrada(venda, propostos))
        if conta.erros:
            raise ErroDeValidacao(conta.erros)
        if conta.precisa_aprovacao:
            raise ErroDeValidacao({campo_do_desconto(conta): [ACIMA_DO_LIMITE]})
        subiu = _marcar_subida(venda, conta, por)
        condicoes, resultado, compra_erros = _condicoes_da_compra(
            venda, dados, conta.preco_final_centavos
        )
        if venda.status != StatusVenda.INTERESSADO:
            _exigir_preco(venda.preco_tabela_centavos)
            _exigir_proposta_completa(cliente, conta, compra_erros)
        with auditar(venda, "venda.editar", Categoria.OPERACAO, regra="VEN-02"):
            if condicoes is not None:
                compra.aplicar(venda, condicoes, resultado)
            venda.cliente = cliente
            venda.interessado_nome, venda.interessado_celular = nome, celular
            _aplicar(venda, conta)
            venda.motivo_recusa = ""  # o vendedor refez a proposta (VEN-13)
            venda.ultimo_contato_em = relogio.agora()
            # S-15 (revisão da Segurança no #650): a proposta mudou, e o link e o PDF de antes
            # (com o cliente e os valores de antes) deixam de valer. Com o mesmo cliente, o
            # arquivo fica guardado (ADR 0009); só a venda deixa de apontar para ele.
            _soltar_link_e_pdf(venda)
            venda.save(
                update_fields=[
                    "cliente",
                    "interessado_nome",
                    "interessado_celular",
                    "preco_tabela_centavos",
                    "preco_tabela_digitado_por",
                    "preco_tabela_aumentado_por",
                    "modalidade",
                    *compra.CAMPOS_GRAVADOS,
                    *CAMPOS_DO_CALCULO,
                    "motivo_recusa",
                    "ultimo_contato_em",
                    "token_proposta_hash",
                    "token_proposta_expira_em",
                    "proposta_pdf",
                    "atualizado_em",
                ]
            )
        if (venda.cliente_id, nome, celular) != quem_antes:
            # T-517 (Segurança no #650, b): os PDFs de antes têm o nome do cliente de antes, e a
            # anonimização dele procura pelas vendas em que ele está. Saem do armazenamento
            # depois do commit, com as versões antigas (a pasta da venda só guarda a proposta).
            _apagar_pdfs_de_antes(venda.pk)
        _gravar_preco_no_veiculo(venda, por, subiu)
        if compra.e_compra(venda):
            if mudou_modalidade:  # VEN-29, FIN-09: a pendente sai
                financeiro.estornar_comissao(_origem(venda), motivo="Locação com compra")
        else:
            _recalcular_comissao(venda)
    return venda


def _apagar_pdfs_de_antes(venda_id: int) -> None:
    """Só os PDFs que existiam na troca, pelo caminho exato: o PDF novo, gravado pelo "Copiar
    link" ou pelo reenvio antes de a tarefa rodar, fica (T-517, S1 da Segurança no #683). Sem a
    listagem (armazenamento fora do ar), a tarefa apaga da pasta só o gravado antes de agora."""
    from datetime import UTC, datetime

    from comum.tasks import apagar_depois_do_commit

    pasta = pasta_da_venda(venda_id)
    agora = datetime.now(UTC)  # hora real, como a do armazenamento (não a simulada)
    try:
        caminhos = arquivos.provedor().listar(pasta)
    except Exception:
        logger.warning("PDFs da venda %s não listados; a remoção vai pela hora.", venda_id)
        apagar_depois_do_commit([], [pasta], antes_de=agora)
        return
    apagar_depois_do_commit(caminhos)


def pasta_da_venda(venda_id: int) -> str:
    """`<schema>/vendas/venda/<id>/`: só os PDFs da proposta (`proposta_pdf`, todas as versões)."""
    from comum.conexao import schema_atual

    return f"{schema_atual()}/vendas/venda/{venda_id}/"


def _soltar_link_e_pdf(venda: Venda) -> tuple[str, ...]:
    """S-15: a proposta mudou; o link vivo e o PDF de antes deixam de valer (o próximo link grava
    o PDF de agora). Devolve os campos para o `save`."""
    venda.token_proposta_hash = None
    venda.token_proposta_expira_em = None
    venda.proposta_pdf = None
    return ("token_proposta_hash", "token_proposta_expira_em", "proposta_pdf")


def _marcar_envio(venda: Venda) -> tuple[str, ...]:
    """O último envio (o vencimento conta dele) e a primeira entrada em `proposta` (funil)."""
    agora = relogio.agora()
    venda.proposta_enviada_em = agora
    venda.ultimo_contato_em = agora
    if venda.entrou_proposta_em is None:
        venda.entrou_proposta_em = agora
    return ("proposta_enviada_em", "entrou_proposta_em", "ultimo_contato_em")


def _agendar_envio(venda: Venda) -> bool:
    """`VEN-15` (fase 1c): o PDF e o e-mail saem depois do commit (`vendas.envio`)."""
    from . import envio

    return envio.agendar_envio(venda)


def _compra_erros(venda: Venda, conta: calculo.Calculo) -> dict[str, list[str]] | None:
    """VEN-30 (T-543): o que falta nas condições gravadas (nulo na venda normal)."""
    _, _, erros = _condicoes_da_compra(venda, {}, conta.preco_final_centavos)
    return erros


def _refazer_compra(venda: Venda) -> tuple[str, ...]:
    """VEN-30 (T-543): o preço final mudou fora da edição (o desconto recusado ou cancelado);
    a parcela (ou os juros, no `digitar`) acompanha. Devolve os campos a gravar."""
    condicoes, resultado, _ = _condicoes_da_compra(venda, {}, venda.preco_final_centavos)
    if condicoes is None or resultado is None:
        return ()
    compra.aplicar(venda, condicoes, resultado)
    return compra.CAMPOS_GRAVADOS


def enviar_proposta(venda: Venda, por: Any, confirmar_juros: bool = False) -> tuple[Venda, bool]:
    """ "Salvar proposta e enviar ao cliente" (`VEN-15`): `interessado` → `proposta`, ou o
    reenvio em `proposta` e `negociacao` (o estado não muda). O PDF e o e-mail saem depois do
    commit; devolve `email_enviado` (falso sem e-mail no cadastro, para o "Copiar link"). Na
    locação com compra, os juros acima de 1% pedem `confirmar_juros` (`VEN-30`)."""
    _exigir_mexer(venda, por)
    with transaction.atomic():
        venda = _travar(venda)
        _assumir_ao_agir(venda, por)
        if venda.status == StatusVenda.AGUARDANDO_APROVACAO:
            raise Conflito("APR-01", EM_APROVACAO)
        if compra.e_compra(venda):
            _exigir_compra_ligada()  # LOC-18
        if venda.status in (StatusVenda.PROPOSTA, StatusVenda.NEGOCIACAO):
            compra.exigir_juros_confirmados(venda, confirmar_juros, por)
            with auditar(venda, "venda.reenviar_proposta", Categoria.OPERACAO, regra="VEN-15"):
                campos = _marcar_envio(venda)
                venda.save(update_fields=[*campos, "atualizado_em"])
            return venda, _agendar_envio(venda)
        if venda.status == StatusVenda.INTERESSADO:
            conta = calculo_da_venda(venda)
            _exigir_preco(venda.preco_tabela_centavos)
            _exigir_proposta_completa(venda.cliente, conta, _compra_erros(venda, conta))
            if conta.precisa_aprovacao:
                raise ErroDeValidacao({campo_do_desconto(conta): [ACIMA_DO_LIMITE]})
            _conferir_ven_10(venda.veiculo_id, venda.pk)
            compra.exigir_juros_confirmados(venda, confirmar_juros, por)
        campos = _marcar_envio(venda)

        def _transicionar() -> None:
            estados.transicionar(
                venda,
                StatusVenda.PROPOSTA,
                acao="venda.enviar_proposta",
                regra="VEN-13",
                mais_campos=campos,
            )

        _salvar_abrindo(_transicionar, venda.veiculo_id, venda.pk)
        enviado = _agendar_envio(venda)
    return venda, enviado


def registrar_resposta(venda: Venda, por: Any, nota: str = "") -> Venda:
    """ "Registrar resposta do cliente" (`VEN-13`): `proposta` → `negociacao`. A nota vai só
    para a auditoria nesta fase."""
    _exigir_mexer(venda, por)
    with transaction.atomic():
        venda = _travar(venda)
        _assumir_ao_agir(venda, por)
        agora = relogio.agora()
        venda.ultimo_contato_em = agora
        if venda.entrou_negociacao_em is None:
            venda.entrou_negociacao_em = agora
        estados.transicionar(
            venda,
            StatusVenda.NEGOCIACAO,
            motivo=(nota or "").strip()[:300],
            acao="venda.registrar_resposta",
            regra="VEN-13",
            mais_campos=("entrou_negociacao_em", "ultimo_contato_em"),
        )
    return venda


def pedir_desconto(
    venda: Venda,
    pct: Decimal | None,
    motivo: str,
    por: Any,
    confirmar_juros: bool = False,
    preco_final_centavos: int | None = None,
) -> Venda:
    """ "Pedir aprovação do gerente" (`VEN-02`, `VEN-13`, `APR-01`): de `interessado`,
    `proposta` ou `negociacao` para `aguardando_aprovacao`, guardando o estado de antes. Abre o
    pedido e lança a comissão `pendente` sobre o preço final pedido (`FIN-09`); na locação com
    compra, sem comissão de venda e com a confirmação dos juros acima de 1% (`VEN-29`, `VEN-30`).
    O desconto vem em percentual ou pelo preço final digitado (T-545); sem nenhum dos dois, o
    gravado."""
    _exigir_mexer(venda, por)
    with transaction.atomic():
        venda = _travar(venda)
        _assumir_ao_agir(venda, por)
        if venda.status == StatusVenda.AGUARDANDO_APROVACAO:
            raise aprovacoes.PedidoPendente(venda.pedido_aprovacao_id or 0)
        if venda.status not in EM_ANDAMENTO:
            raise Conflito("transicao_venda", "Esta venda não pede mais desconto.")
        if venda.contrato_id is not None:
            raise Conflito("VEN-06", COM_ASSINATURA)
        if compra.e_compra(venda):
            _exigir_compra_ligada()  # LOC-18
        pedido: dict[str, Any] = {}
        if preco_final_centavos is not None:
            pedido["preco_final_centavos"] = preco_final_centavos
        elif pct is not None:
            pedido["desconto_pct"] = pct
        conta = calculo.calcular(_entrada(venda, pedido))
        if conta.erros:
            raise ErroDeValidacao(conta.erros)
        if not conta.precisa_aprovacao:
            limite = _pct_texto(calculo.limite_efetivo(venda.desconto_aprovado_pct))
            raise ErroDeValidacao(
                {
                    campo_do_desconto(conta): [
                        f"Até {limite} você dá sem o gerente. Use Salvar proposta."
                    ]
                }
            )
        _exigir_preco(venda.preco_tabela_centavos)
        condicoes, resultado, compra_erros = _condicoes_da_compra(
            venda, {}, conta.preco_final_centavos
        )
        _exigir_proposta_completa(venda.cliente, conta, compra_erros)
        if condicoes is not None:
            # VEN-30: o preço final pedido refaz a parcela (ou os juros, no `digitar`).
            compra.aplicar(venda, condicoes, resultado)
            compra.exigir_juros_confirmados(venda, confirmar_juros, por)
        if venda.status == StatusVenda.INTERESSADO:
            _conferir_ven_10(venda.veiculo_id, venda.pk)
        antes = venda.status
        _aplicar(venda, conta)
        if condicoes is None:
            # VEN-04 (T-544, ponto 9A): na entrada + parcelas, a mesma confirmação da VEN-30.
            compra.exigir_juros_confirmados(venda, confirmar_juros, por)
        # T-517 (Segurança no #650, a): os valores mudaram, como no `editar`.
        soltos = _soltar_link_e_pdf(venda)
        agora = relogio.agora()
        venda.status_antes_aprovacao = antes
        venda.motivo_recusa = ""
        venda.ultimo_contato_em = agora
        if venda.entrou_negociacao_em is None:
            venda.entrou_negociacao_em = agora

        def _transicionar() -> None:
            estados.transicionar(
                venda,
                StatusVenda.AGUARDANDO_APROVACAO,
                motivo=(motivo or "").strip()[:300],
                acao="venda.pedir_desconto",
                regra="APR-01",
                mais_campos=(
                    *CAMPOS_DO_CALCULO,
                    "status_antes_aprovacao",
                    "motivo_recusa",
                    "entrou_negociacao_em",
                    "ultimo_contato_em",
                    *(compra.CAMPOS_GRAVADOS if condicoes is not None else ()),
                    *soltos,
                ),
            )

        _salvar_abrindo(_transicionar, venda.veiculo_id, venda.pk)
        _abrir_pedido(venda, por, (motivo or "").strip())
        if condicoes is None:  # VEN-29, FIN-09: a locação com compra não tem comissão de venda
            _lancar_comissao_pendente(venda)
    return venda


def aplicar_decisao_desconto(
    venda_id: int, status: str, motivo: str = "", decidido_por_id: int | None = None
) -> None:
    """Volta do `APR-01` (assinante de `aprovacoes.pedido_decidido`, `VEN-13`).

    Aprovado: o desconto fica aprovado e a venda volta ao estado de antes; a que vinha de
    `interessado` vira `proposta` e é enviada. Recusado: o desconto vai a zero, o preço e a
    comissão pendente são refeitos, o motivo fica à vista e o vendedor é avisado. Cancelado (quem
    pediu desistiu): como recusado, sem motivo. Idempotente pela `aprovacao == pendente`."""
    with transaction.atomic():
        if not Venda.objects.filter(pk=venda_id).exists():
            return
        venda = _travar(venda_id)
        if venda.aprovacao != SituacaoAprovacao.PENDENTE:
            return
        if venda.status != StatusVenda.AGUARDANDO_APROVACAO:
            return
        antes = venda.status_antes_aprovacao or StatusVenda.PROPOSTA
        agora = relogio.agora()
        campos: list[str] = [
            "aprovacao",
            "status_antes_aprovacao",
            "ultimo_contato_em",
            "aprovacao_decidida_por",
        ]
        venda.aprovacao_decidida_por_id = decidido_por_id
        if status == "aprovado":
            venda.aprovacao = SituacaoAprovacao.APROVADO
            venda.desconto_aprovado_pct = venda.desconto_pct
            venda.desconto_aprovado_centavos = venda.desconto_centavos  # APR-01 (T-545)
            campos += ["desconto_aprovado_pct", "desconto_aprovado_centavos"]
            destino = antes
            acao = "venda.aprovar_desconto"
            if antes == StatusVenda.INTERESSADO:
                destino = StatusVenda.PROPOSTA
                campos += list(_marcar_envio(venda))
        else:
            recusado = status == "recusado"
            venda.aprovacao = (
                SituacaoAprovacao.RECUSADO if recusado else SituacaoAprovacao.CANCELADO
            )
            venda.motivo_recusa = (motivo or "")[:300] if recusado else ""
            _aplicar(venda, calculo.calcular(_entrada(venda, {"desconto_pct": 0})))
            campos += [*CAMPOS_DO_CALCULO, "motivo_recusa", *_refazer_compra(venda)]
            destino = antes
            acao = "venda.recusar_desconto" if recusado else "venda.cancelar_desconto"
        venda.status_antes_aprovacao = ""
        venda.ultimo_contato_em = agora
        if destino == StatusVenda.PROPOSTA and status in ("aprovado", "recusado"):
            # Decisão do dono de 23 nov 2026 (VEN-13, AUT-19): a volta à `proposta` recomeça os
            # 7 dias, sem reenviar ao cliente; a espera pelo gerente não gasta o prazo.
            venda.proposta_enviada_em = agora
            campos.append("proposta_enviada_em")
        estados.transicionar(
            venda,
            destino,
            motivo=motivo or "",
            acao=acao,
            regra="APR-01",
            mais_campos=tuple(dict.fromkeys(campos)),
        )
        if status != "aprovado" and not compra.e_compra(venda):
            _recalcular_comissao(venda)
        if status == "aprovado" and antes == StatusVenda.INTERESSADO:
            # VEN-13 (decisão do dono de 18 nov 2026, #665): o pedido tomou o lugar do "Salvar
            # proposta e enviar"; o cliente ainda não recebeu nada, e a proposta sai sozinha na
            # aprovação. Sem e-mail, vale o "Cliente sem e-mail" da VEN-19 (só o PDF). A que
            # vinha de `proposta` ou `negociacao` não é reenviada: o vendedor usa "Enviar".
            _agendar_envio(venda)
        if status == "recusado" and venda.vendedor_id is not None:
            notificacoes.avisar(
                [venda.vendedor_id],
                tipo="desconto_recusado",
                titulo=f"Desconto da {venda.codigo} recusado: {motivo}"[:200],
                link=f"/vendas/{venda.pk}",
            )


def _entrada_paga(venda: Venda) -> ContaReceber | None:
    """A conta da entrada já paga (`VEN-15`), ou `None`."""
    if venda.conta_entrada_id is None:
        return None
    conta: ContaReceber | None = ContaReceber.objects.filter(
        pk=venda.conta_entrada_id, status=StatusConta.PAGA
    ).first()
    return conta


def _desfazer_assinatura_da_perdida(venda: Venda, motivo: str) -> None:
    """`VEN-13`, ADR 0042, item 6a (padrão A): o contrato da venda perdida vai para
    `cancelado` (o assinado também, com o PDF e a prova guardados); a conta da entrada em aberto
    vai para `cancelada`; a paga vira um reembolso "a fazer" por Pix (`DEV-02`, `VEN-19`). O
    contrato fica ligado à venda, para a tela mostrar "Cancelado · venda perdida"."""
    texto = f"Venda perdida: {motivo}"[:200]
    if venda.contrato_id is not None:
        contrato = Contrato.objects.select_for_update().get(pk=venda.contrato_id)
        if contrato.status == StatusContrato.ASSINADO:
            contratos_services.cancelar_assinado(contrato, texto)
        elif contrato.status != StatusContrato.CANCELADO:
            contratos_services.cancelar(contrato, texto)
    if venda.conta_entrada_id is None:
        return
    paga = _entrada_paga(venda)
    if paga is None:
        financeiro.cancelar_conta(venda.conta_entrada_id, motivo=texto, regra="VEN-13")
        return
    if venda.cliente_id is None:  # a entrada só existe com o cliente (VEN-14)
        return
    financeiro.devolver_ao_cliente(
        _origem(venda),
        filial_id=venda.filial_id,
        cliente_id=venda.cliente_id,
        valor_centavos=paga.valor_centavos,
        forma=FormaReembolso.PIX,
        motivo=MOTIVO_DO_REEMBOLSO,
        regra="DEV-02",
    )


def _perder(venda: Venda, motivo: str, *, regra: str, acao: str) -> None:
    """Qualquer estado em andamento → `perdida` (`VEN-13`), na transação de quem chama: cancela o
    pedido de desconto pendente (o pedido vai para `cancelado`), o contrato e a conta da entrada
    (ou devolve a entrada paga, fase 1b) e estorna a comissão pendente (`FIN-09`). A `aprovacao`
    muda antes do cancelamento, para o evento de volta não fazer nada."""
    pendente = venda.aprovacao == SituacaoAprovacao.PENDENTE
    agora = relogio.agora()
    venda.motivo_perda = motivo[:200]
    venda.perdida_em = agora
    venda.ultimo_contato_em = agora
    campos = ["motivo_perda", "perdida_em", "ultimo_contato_em"]
    if pendente:
        venda.aprovacao = SituacaoAprovacao.CANCELADO
        venda.status_antes_aprovacao = ""
        campos += ["aprovacao", "status_antes_aprovacao"]
    estados.transicionar(
        venda,
        StatusVenda.PERDIDA,
        motivo=motivo,
        acao=acao,
        regra=regra,
        mais_campos=tuple(campos),
    )
    if pendente:
        aprovacoes.cancelar_pendentes(
            origem_tipo=ORIGEM, origem_id=venda.pk, motivo=f"Venda perdida: {motivo}"[:300]
        )
    _desfazer_assinatura_da_perdida(venda, motivo)
    _soltar_veiculo(venda)
    financeiro.estornar_comissao(_origem(venda), motivo=f"Venda perdida: {motivo}"[:200])


def vendedor_sem_assumir(venda: Venda, usuario: Any) -> bool:
    """`VEN-28` (ponto T-483 seg · 4): o vendedor não marca como perdida a venda do site sem
    vendedor; gerente e administrador marcam as da filial sem assumir (`VEN-13`)."""
    return _perfil(usuario) == "vendedor" and _do_site_sem_vendedor(venda)


def pode_perder(venda: Venda, usuario: Any) -> bool:
    """`VEN-19`: com a entrada paga, só o gerente ou o administrador marca como perdida. A venda
    do site sem vendedor, o vendedor só depois de assumir (`VEN-28`)."""
    if not pode_mexer(venda, usuario) or venda.status not in EM_ANDAMENTO:
        return False
    if locacao_gerada(venda):  # VEN-29: perde pelo cancelamento da locação
        return False
    if vendedor_sem_assumir(venda, usuario):
        return False
    return venda.entrada_paga_em is None or _perfil(usuario) in PERDEM_COM_ENTRADA_PAGA


def perder(venda: Venda, motivo: str, por: Any) -> Venda:
    """ "Marcar como perdida" (`VEN-13`), motivo obrigatório. O vendedor perde as próprias vendas;
    gerente e administrador, as da filial (decisão do dono de 18 nov 2026). Com a entrada paga,
    só o gerente ou o administrador (403 para o vendedor), e o valor vira um reembolso "a fazer"
    (`VEN-19`, `DEV-02`). A venda do site sem vendedor, o vendedor só depois de assumir (403
    `VEN-28`); a perda não assume a venda, como as outras ações."""
    _exigir_mexer(venda, por)
    if vendedor_sem_assumir(venda, por):
        raise SemPermissao(*ASSUMA_ANTES_DE_PERDER)
    texto = (motivo or "").strip()
    if not texto:
        raise ErroDeValidacao({"motivo": ["Informe o motivo."]})
    with transaction.atomic():
        venda = _travar(venda)
        if vendedor_sem_assumir(venda, por):
            raise SemPermissao(*ASSUMA_ANTES_DE_PERDER)
        if venda.entrada_paga_em is not None and _perfil(por) not in PERDEM_COM_ENTRADA_PAGA:
            raise SemPermissao("VEN-19", SO_GERENTE_PERDE)
        _perder(venda, texto, regra="VEN-13", acao="venda.perder")
    return venda


def _vencida(venda: Venda, hoje_utc: datetime) -> bool:
    """Enviada em 07 out, perdida na rodada de 14 out: a data local do último envio + 7 dias
    corridos ≤ hoje, no fuso da filial (`AUT-19`)."""
    if venda.proposta_enviada_em is None:
        return False
    enviada = _data_local(venda.filial, venda.proposta_enviada_em)
    return enviada + timedelta(days=VENCE_EM_DIAS) <= _data_local(venda.filial, hoje_utc)


def vencer_propostas() -> int:
    """`AUT-19`, rotina diária: a `proposta` sem resposta há 7 dias vira `perdida` com o motivo
    "proposta vencida". `interessado`, `negociacao` e `aguardando_aprovacao` não vencem. O ator é
    o Sistema; idempotente, e a rodada perdida pega as vencidas na próxima."""
    agora = relogio.agora()
    # Pré-filtro largo (o fuso da filial fica para a conferência de cada uma).
    candidatas = Venda.objects.filter(
        status=StatusVenda.PROPOSTA,
        origem=OrigemVenda.BALCAO,
        locacao__isnull=True,  # VEN-29 (T-543): com a locação gerada, não vence
        proposta_enviada_em__lte=agora - timedelta(days=VENCE_EM_DIAS - 1),
    ).values_list("pk", flat=True)
    vencidas = 0
    with usar_ator(ATOR_SISTEMA):
        for pk in list(candidatas):
            with transaction.atomic():
                venda = _travar(pk)
                if venda.status != StatusVenda.PROPOSTA or not _vencida(venda, agora):
                    continue
                _perder(venda, "proposta vencida", regra="AUT-19", acao="venda.vencer_proposta")
                vencidas += 1
    return vencidas


# --- Fase 1b: assinatura e `vendida` (ADR 0042, itens 6, 6a e 7) ---

NA_ASSINATURA = (StatusVenda.PROPOSTA, StatusVenda.NEGOCIACAO)
CLIENTE_BLOQUEADO = "O cliente está bloqueado e não pode comprar."
CLIENTE_INATIVO = "O cliente está inativo e não pode comprar."
CADASTRO_INCOMPLETO = "Complete o cadastro do cliente antes da assinatura."
OBSERVACAO_A_VISTA = "Pagamento à vista"


def _exigir_cliente_que_compra(cliente: Cliente) -> None:
    """`VEN-14`: a etapa "Documentos". Bloqueado ou inativo: 409 `CLI-05`; cadastro com
    pendência: 422 `CLI-03` (a lista vem no detalhe, `documentos.pendencias`)."""
    if cliente.status == StatusCliente.BLOQUEADO:
        raise Conflito("CLI-05", CLIENTE_BLOQUEADO)
    if cliente.status == StatusCliente.INATIVO or cliente.anonimizado_em is not None:
        raise Conflito("CLI-05", CLIENTE_INATIVO)
    pendencias = clientes_selectors.pendencias(cliente)
    if pendencias:
        raise ErroDeRegra("CLI-03", CADASTRO_INCOMPLETO, {"pendencias": pendencias})


def preparar_assinatura(venda: Venda, por: Any, confirmar_juros: bool = False) -> Venda:
    """ "Preparar assinatura" (`VEN-15`, ADR 0042, item 6): da etapa "Documentos" para a
    "Assinatura". A venda continua em `proposta` ou `negociacao`.

    Pede a proposta enviada, o desconto dentro do limite (ou aprovado), o cliente sem pendência
    (`CLI-03`), nem bloqueado nem inativo (`CLI-05`), e o veículo que pode ser vendido agora
    (`VEN-01`), que fica `reservado` (`VEN-10`). Na mesma transação: o contrato do modelo
    publicado de compra e venda (422 `IMP-04` sem ele; o PDF e o envio saem depois do commit,
    como na retirada) e a conta da entrada (ou do total à vista) com vencimento hoje, esperando a
    conclusão (`aguarda_retirada`: sem régua, sem bloqueio, sem multa nem juros)."""
    _exigir_mexer(venda, por)
    with transaction.atomic():
        venda = _travar(venda)
        if venda.status == StatusVenda.AGUARDANDO_APROVACAO:
            raise Conflito("APR-01", EM_APROVACAO)
        if venda.status not in NA_ASSINATURA:
            raise Conflito("transicao_venda", "A assinatura sai de uma proposta enviada.")
        if venda.contrato_id is not None:
            raise Conflito("VEN-06", "A assinatura desta venda já foi preparada.")
        conta = calculo_da_venda(venda)
        if conta.precisa_aprovacao:
            raise Conflito("VEN-02", ACIMA_DO_LIMITE)
        _exigir_proposta_completa(venda.cliente, conta)
        cliente = venda.cliente
        if cliente is None:  # já conferido acima; para o mypy
            raise ErroDeValidacao({"cliente_id": ["Cadastre o cliente."]})
        # VEN-04 (T-544): os juros podem ter mudado depois do envio, em `negociacao`.
        compra.exigir_juros_confirmados(venda, confirmar_juros, por)
        _exigir_cliente_que_compra(cliente)
        veiculo = veiculos_services.travar(venda.veiculo)
        motivo = motivo_de_nao_vender(veiculo, assinatura=True)
        if motivo is not None:
            raise Conflito("VEN-01", motivo)
        # VEN-10 (T-543): o veículo fica `reservado` para a venda, e ela guarda o estado de antes.
        antes = veiculos_services.reservar_para_venda(
            veiculo, veiculos_services.OrigemDaMudanca(ORIGEM, venda.pk, venda.codigo)
        )
        contrato = contrato_da_venda.gerar(venda)
        hoje = _data_local(venda.filial, relogio.agora())
        # VEN-04 (T-544, ponto 5B): só a entrada em dinheiro (entrada − troca) maior que zero
        # vira conta; sem ela, a venda conclui só com a assinatura.
        em_dinheiro = (venda.entrada_centavos or 0) - (venda.troca_valor_centavos or 0)
        if venda.forma == FormaVenda.A_VISTA:
            em_dinheiro = venda.entrada_centavos or 0
        contas = financeiro.criar_contas(
            _origem(venda),
            filial_id=venda.filial_id,
            cliente_id=cliente.pk,
            contas=[
                financeiro.NovaConta(
                    tipo=TipoConta.ENTRADA,
                    vencimento=hoje,
                    valor_centavos=em_dinheiro,
                    observacao=OBSERVACAO_A_VISTA if venda.forma == FormaVenda.A_VISTA else "",
                )
            ]
            if em_dinheiro > 0
            else [],
            aguarda_retirada=True,
        )
        with auditar(venda, "venda.preparar_assinatura", Categoria.OPERACAO, regra="VEN-15"):
            venda.contrato = contrato
            venda.conta_entrada = contas[0] if contas else None
            venda.ultimo_contato_em = relogio.agora()
            venda.veiculo_status_antes = antes.status
            venda.veiculo_motivo_antes = antes.motivo[:200]
            venda.save(
                update_fields=[
                    "contrato",
                    "conta_entrada",
                    "ultimo_contato_em",
                    "veiculo_status_antes",
                    "veiculo_motivo_antes",
                    "atualizado_em",
                ]
            )
    return venda


def cancelar_assinatura(venda: Venda, por: Any) -> Venda:
    """ "Cancelar a assinatura" (`VEN-19`): o contrato não assinado vai para `cancelado` e a
    conta da entrada em aberto para `cancelada`, nada se apaga, e a venda volta a se editar no
    estado em que estava. Entrada paga ou contrato assinado: 409 `VEN-06` (ADR 0042, item 6a)."""
    _exigir_mexer(venda, por)
    with transaction.atomic():
        venda = _travar(venda)
        if venda.contrato_id is None or venda.status not in NA_ASSINATURA:
            raise Conflito("transicao_venda", "Esta venda não tem assinatura para cancelar.")
        if venda.entrada_paga_em is not None or _entrada_paga(venda) is not None:
            raise Conflito("VEN-06", ENTRADA_JA_PAGA)
        contrato = Contrato.objects.select_for_update().get(pk=venda.contrato_id)
        if contrato.status == StatusContrato.ASSINADO or venda.contrato_assinado_em is not None:
            raise Conflito("VEN-06", CONTRATO_JA_ASSINADO)
        motivo = "Assinatura cancelada para mudar a proposta"
        if contrato.status != StatusContrato.CANCELADO:
            contratos_services.cancelar(contrato, motivo)
        if venda.conta_entrada_id is not None:
            financeiro.cancelar_conta(venda.conta_entrada_id, motivo=motivo, regra="VEN-19")
        with auditar(venda, "venda.cancelar_assinatura", Categoria.OPERACAO, regra="VEN-19"):
            venda.contrato = None
            venda.conta_entrada = None
            venda.ultimo_contato_em = relogio.agora()
            venda.save(
                update_fields=["contrato", "conta_entrada", "ultimo_contato_em", "atualizado_em"]
            )
        _soltar_veiculo(venda)
    return venda


def _contrato_que_falta_assinar(venda: Venda) -> Contrato:
    contrato = contrato_da_venda.vigente(venda) if venda.status in NA_ASSINATURA else None
    if contrato is None or venda.contrato_id != contrato.pk:
        raise Conflito("sem_contrato", "Esta venda ainda não tem contrato. Prepare a assinatura.")
    return contrato


def copiar_link_do_contrato(venda: Venda, por: Any, ip: str | None) -> tuple[str, Contrato]:
    """ "Copiar link para assinar" (`VEN-15`), como na retirada (T-411): token novo agora; o
    link anterior deixa de valer. Devolve o link e o contrato."""
    _exigir_mexer(venda, por)
    contrato = _contrato_que_falta_assinar(venda)
    token, contrato = contratos_services.gerar_link(contrato, por, ip)
    host = contratos_selectors.marca_e_host()[1]
    return contratos_services.link_de_assinatura(host, token), contrato


def reenviar_contrato(venda: Venda, por: Any) -> Contrato:
    """Reenvia o contrato (novo link; o assinado manda o PDF assinado), como na retirada."""
    _exigir_mexer(venda, por)
    return contratos_services.reenviar(_contrato_que_falta_assinar(venda))


def _venda_da_fase(venda_id: int) -> Venda | None:
    if not Venda.objects.filter(pk=venda_id, origem=OrigemVenda.BALCAO).exists():
        return None
    return _travar(venda_id)


def registrar_contrato_assinado(
    venda_id: int, contrato_id: int | None, assinado_em: datetime | None
) -> None:
    """Assinante de `contratos.contrato_assinado` (ADR 0042, item 1): grava a data e tenta a
    conclusão, na transação da assinatura. Só o contrato vigente da venda conta; idempotente."""
    with transaction.atomic():
        venda = _venda_da_fase(venda_id)
        if venda is None or venda.contrato_assinado_em is not None:
            return
        if contrato_id is not None and venda.contrato_id != contrato_id:
            return
        with (
            usar_ator(ATOR_SISTEMA),
            auditar(venda, "venda.registrar_assinatura", Categoria.OPERACAO, regra="VEN-15"),
        ):
            venda.contrato_assinado_em = assinado_em or relogio.agora()
            venda.ultimo_contato_em = relogio.agora()
            venda.save(update_fields=["contrato_assinado_em", "ultimo_contato_em", "atualizado_em"])
        concluir_se_pronto(venda.pk)


def registrar_entrada_paga(venda_id: int, conta_id: int | None, pago_em: datetime | None) -> None:
    """Assinante de `financeiro.parcela_paga` com `tipo = entrada` (ADR 0042, item 1): grava a
    data e tenta a conclusão, na transação da baixa. Só a conta da entrada da venda conta."""
    with transaction.atomic():
        venda = _venda_da_fase(venda_id)
        if venda is None or venda.entrada_paga_em is not None:
            return
        if venda.conta_entrada_id is None or (
            conta_id is not None and venda.conta_entrada_id != conta_id
        ):
            return
        with auditar(venda, "venda.registrar_entrada", Categoria.OPERACAO, regra="VEN-15"):
            venda.entrada_paga_em = pago_em or relogio.agora()
            venda.ultimo_contato_em = relogio.agora()
            venda.save(update_fields=["entrada_paga_em", "ultimo_contato_em", "atualizado_em"])
        concluir_se_pronto(venda.pk)


def pronta_para_concluir(venda: Venda) -> bool:
    """O contrato assinado e a entrada paga (ou sem conta de entrada), em qualquer ordem, com a
    venda em `proposta` ou `negociacao` (`VEN-15`)."""
    return (
        venda.origem == OrigemVenda.BALCAO
        and venda.status in NA_ASSINATURA
        and venda.contrato_id is not None
        and venda.contrato_assinado_em is not None
        and (venda.conta_entrada_id is None or venda.entrada_paga_em is not None)
    )


def _titulo_da_transferencia(venda: Venda) -> str:
    """`VEN-17` (proposta do arquiteto, ADR 0042, item 7): "Fazer a transferência no Detran:
    RTA-2C55 para Diego Martins. VEN-0177 vendida em 07/10/2026."."""
    vendida = data_da_quitacao(venda).strftime("%d/%m/%Y")
    return (
        f"Fazer a transferência no Detran: {placa_com_hifen(venda.veiculo.placa)} para "
        f"{nome_do_comprador(venda)}. {venda.codigo} vendida em {vendida}."
    )


def _avisar_transferencia(venda_id: int) -> None:
    venda = Venda.objects.select_related("filial", "veiculo", "cliente").get(pk=venda_id)
    notificacoes.avisar(
        destinatarios_da_transferencia(venda.filial),
        tipo="transferencia_venda",
        titulo=_titulo_da_transferencia(venda),
        link=f"/vendas/{venda.pk}",
        urgente=False,
        chave=f"venda-transferencia-{venda.pk}",
        por_email=True,
    )


def _avisar_fora_do_estoque(venda: Venda) -> None:
    """ADR 0042, item 7: o veículo não está reservado para a venda na conclusão (a reserva da
    assinatura, `VEN-10`, impede). A venda fica como está, a baixa e a assinatura gravam e os
    gerentes são avisados."""
    logger.error(
        "Venda %s pronta para concluir com o veículo %s fora da reserva dela.",
        venda.codigo,
        venda.veiculo_id,
    )
    notificacoes.avisar(
        destinatarios_da_transferencia(venda.filial),
        tipo="venda_nao_concluida",
        titulo=(
            f"A {venda.codigo} tem o contrato assinado e a entrada paga, mas o veículo não está "
            "reservado para ela. Confira o veículo."
        )[:200],
        link=f"/vendas/{venda.pk}",
        chave=f"venda-nao-concluida-{venda.pk}",
    )


def _criar_parcelas(venda: Venda, dia: date) -> int:
    """`VEN-04`: as parcelas em Contas a receber, a 1ª um período depois do dia da venda e as
    outras a cada período (T-544, ponto 2A); com juros 0, a diferença de centavos na última.
    Nascem normais, em qualquer periodicidade (régua, multa e juros da `FIN-03`, ponto 6A)."""
    if venda.forma != FormaVenda.ENTRADA_PARCELAS or not venda.num_parcelas:
        return 0
    if venda.cliente_id is None:
        raise ValueError(f"{venda.codigo} sem cliente.")
    conta = calculo_da_venda(venda)
    n = venda.num_parcelas
    parcela = conta.parcela_centavos or 0
    ultima = conta.ultima_parcela_centavos or parcela
    novas = [
        financeiro.NovaConta(
            tipo=TipoConta.PARCELA,
            vencimento=vencimento,
            valor_centavos=ultima if numero == n else parcela,
            numero_parcela=numero,
            total_parcelas=n,
        )
        for numero, vencimento in enumerate(
            calculo.vencimentos(dia, n, venda.periodicidade or "mensal"), start=1
        )
    ]
    criadas = financeiro.criar_contas(
        _origem(venda), filial_id=venda.filial_id, cliente_id=venda.cliente_id, contas=novas
    )
    return len(criadas)


def concluir_se_pronto(venda_id: int) -> bool:
    """`VEN-06`, `VEN-15` (ADR 0042, item 7), na transação do evento que completou a segunda
    condição; idempotente. A venda vira `vendida`; o veículo vai para `vendido` e os outros
    interessados dele, para `perdida` (`VEN-10`); as parcelas entram em Contas a receber; a
    comissão é recalculada e confirmada (`FIN-09`); a transferência no Detran vira tarefa
    (`VEN-17`). O ator é o Sistema. Com o veículo fora do estoque, não conclui e avisa."""
    with transaction.atomic():
        venda = _venda_da_fase(venda_id)
        if venda is None or not pronta_para_concluir(venda):
            return False
        veiculo = veiculos_services.travar(venda.veiculo)
        if veiculo.status != StatusVeiculo.RESERVADO or _estado_antes(venda) is None:
            _avisar_fora_do_estoque(venda)
            return False
        agora = relogio.agora()
        with usar_ator(ATOR_SISTEMA):
            venda.vendida_em = agora
            venda.ultimo_contato_em = agora
            venda.veiculo_status_antes = ""  # a reserva vira a venda (VEN-10)
            venda.veiculo_motivo_antes = ""
            estados.transicionar(
                venda,
                StatusVenda.VENDIDA,
                acao="venda.concluir",
                regra="VEN-06",
                mais_campos=(
                    "vendida_em",
                    "ultimo_contato_em",
                    "veiculo_status_antes",
                    "veiculo_motivo_antes",
                ),
            )
            veiculos_services.transicionar(
                veiculo,
                StatusVeiculo.VENDIDO,
                origem=veiculos_services.OrigemDaMudanca(ORIGEM, venda.pk, venda.codigo),
                motivo=f"Venda {venda.codigo}",
            )
            _perder_interessados(veiculo.pk, venda.pk)
            dia = _data_local(venda.filial, agora)
            _criar_parcelas(venda, dia)
            financeiro.liberar_contas_da_retirada(_origem(venda), dia)
            _lancar_comissao_pendente(venda)
            financeiro.confirmar_comissao(_origem(venda))
        empresa = conexao().tenant

        def _depois() -> None:
            with tenant_context(empresa):
                _avisar_transferencia(venda.pk)

        transaction.on_commit(_depois)
        painel.renovar()  # a transferência pendente no Início, na hora
    return True


# --- Textos prontos da lista e do detalhe (a tela mostra como vêm) ---

SITUACAO = {
    StatusVenda.INTERESSADO: "Interessado",
    StatusVenda.PROPOSTA: "Proposta enviada",
    StatusVenda.NEGOCIACAO: "Em negociação",
    StatusVenda.AGUARDANDO_APROVACAO: "Aguardando gerente",
    StatusVenda.VENDIDA: "Vendida",
    StatusVenda.PERDIDA: "Perdida",
    StatusVenda.CANCELADA: "Cancelada",
}


PERIODICIDADE_NO_PLURAL = {
    "diaria": "diárias",
    "semanal": "semanais",
    "quinzenal": "quinzenais",
    "mensal": "mensais",
}
CANCELADA_COM_A_LOCACAO = "Cancelada · locação encerrada antes da quitação"  # VEN-29


def _plano_da_locacao(venda: Venda) -> str:
    """`VEN-29` (#754): o resumo do plano da locação abaixo do valor, "entrada + 104× semanais"
    (sem entrada, "104× semanais")."""
    locacao = venda.locacao
    if locacao is None or not locacao.compra_parcelas:
        return ""
    plural = PERIODICIDADE_NO_PLURAL.get(locacao.periodicidade, "")
    texto = f"{locacao.compra_parcelas}× {plural}".strip()
    return f"entrada + {texto}" if locacao.compra_entrada_centavos else texto


def forma_texto(venda: Venda) -> str:
    """ "Pix à vista", "entrada + 12× mensais de R$ 1.339,00" (ADR 0042, item 14; `VEN-03`); na
    venda da locação, o plano dela."""
    if venda.origem == OrigemVenda.LOCACAO_COMPRA:
        return _plano_da_locacao(venda)
    if compra.e_compra(venda):  # VEN-30 (T-543): "entrada + 104× semanais"
        return compra.texto_das_condicoes(venda, com_valor=False) or ""
    if venda.forma == FormaVenda.A_VISTA:
        return "Pix à vista"
    if venda.forma == FormaVenda.ENTRADA_PARCELAS:
        # VEN-03 (T-544): "entrada + 52× semanais de R$ 328,19" (sem entrada, sem o "entrada +").
        return compra.texto_do_parcelamento(venda) or ""
    return ""


def situacao_texto(venda: Venda) -> str:
    """A situação da lista (`VEN-19`): "Vendida 06 out", "Perdida · proposta vencida" e, na
    etapa "Assinatura" (a venda ainda em `proposta` ou `negociacao`), "Aguardando assinatura" e
    "Aguardando entrada"."""
    if venda.status == StatusVenda.VENDIDA and venda.vendida_em is not None:
        return f"Vendida {aprovacoes.dia_curto(_data_local(venda.filial, venda.vendida_em))}"
    if venda.status == StatusVenda.PERDIDA and venda.motivo_perda:
        return f"Perdida · {venda.motivo_perda}"
    if venda.status == StatusVenda.CANCELADA and venda.origem == OrigemVenda.LOCACAO_COMPRA:
        return CANCELADA_COM_A_LOCACAO
    if venda.status in NA_ASSINATURA and locacao_gerada(venda) and venda.locacao is not None:
        return f"Aguardando retirada · {venda.locacao.codigo}"  # VEN-29 (T-543)
    if venda.status in NA_ASSINATURA and venda.contrato_id is not None:
        if venda.contrato_assinado_em is None:
            return "Aguardando assinatura"
        if venda.conta_entrada_id is not None and venda.entrada_paga_em is None:
            return "Aguardando entrada"
    return SITUACAO.get(StatusVenda(venda.status), "")


def vence_em(venda: Venda) -> date | None:
    """`VEN-13`: a proposta sem resposta vence 7 dias corridos depois do último envio."""
    if venda.status != StatusVenda.PROPOSTA or venda.proposta_enviada_em is None:
        return None
    return _data_local(venda.filial, venda.proposta_enviada_em) + timedelta(days=VENCE_EM_DIAS)


def textos_da_aprovacao(venda: Venda, gerentes: list[str]) -> str | None:
    """`VEN-19`, montados pela API: "Pedido de 8% enviado para Rodrigo Pinheiro. Você não edita a
    proposta até ele decidir." e "Desconto de 8% recusado por Rodrigo Pinheiro: margem baixa
    neste mês. Dê até 5% ou peça uma nova aprovação." Lê só o que a venda guarda (ADR 0019)."""
    if venda.desconto_pedido_pct is None:
        return None
    por_preco = venda.desconto_pedido_por == DescontoPor.PRECO_FINAL
    if por_preco:  # VEN-02 (T-545): "8,30%", sempre com 2 casas
        pct = _pct_texto(Decimal(venda.desconto_pedido_pct))
    else:
        pct = f"{Decimal(venda.desconto_pedido_pct).normalize():f}".replace(".", ",") + "%"
    limite = f"{LIMITE_DESCONTO_PCT.normalize():f}%"
    if venda.aprovacao == SituacaoAprovacao.PENDENTE:
        para = gerentes[0] if len(gerentes) == 1 else "o gerente"
        if por_preco:
            pct += f" (preço final de {formatar_reais(venda.preco_final_centavos)})"
        return f"Pedido de {pct} enviado para {para}. Você não edita a proposta até ele decidir."
    if venda.aprovacao == SituacaoAprovacao.RECUSADO:
        decisor = venda.aprovacao_decidida_por
        quem = decisor.nome if decisor is not None else "o gerente"
        motivo = (venda.motivo_recusa or "").strip().rstrip(".")
        motivo = f"{motivo[:1].lower()}{motivo[1:]}" if motivo else ""
        return (
            f"Desconto de {pct} recusado por {quem}{': ' + motivo if motivo else ''}. "
            f"Dê até {limite} ou peça uma nova aprovação."
        )
    return None


# --- Vendas que nascem do site da vitrine (T-483, VEN-28, ADR 0045, itens 9 a 12) ---

ORIGEM_DO_FORMULARIO = "Formulário do site"
JA_ASSUMIDA = "Esta venda já foi assumida por {nome}."
SUPORTE_NAO_ASSUME = ("PLT-07", "No modo suporte você não assume a venda.")
ASSUMA_ANTES_DE_PERDER = ("VEN-28", "Assuma a venda antes de marcar como perdida.")
TROCAM_VENDEDOR = frozenset({"administrador", "gerente"})
VENDEDOR_INVALIDO = "Escolha uma pessoa ativa que vende nesta filial."
SUPORTE_NAO_TROCA = ("PLT-07", "No modo suporte você não troca o vendedor.")
SEM_VENDEDOR_ASSUMA = ("VEN-28", "Esta venda ainda não tem vendedor. Toque em Assumir.")
NAO_TROCA_MAIS = ("transicao_venda", "Esta venda não troca mais de vendedor.")


def _veiculo_do_aviso(veiculo: Veiculo) -> str:
    """ "Honda Biz 125 (PVE-1A07)"."""
    return f"{veiculo.marca} {veiculo.modelo}".strip() + f" ({placa_com_hifen(veiculo.placa)})"


def destinatarios_do_contato(filial: Filial) -> list[int]:
    """`VEN-28` (ponto T-483 · 10): os vendedores e os gerentes ativos da filial do veículo e os
    administradores ativos da empresa, sem repetir."""
    ids = [
        u.pk
        for u in contas_selectors.pessoas_da_filial(filial.pk)
        if u.perfil in ("vendedor", "gerente")
    ]
    ids += contas_selectors.administradores().order_by("id").values_list("id", flat=True)
    return list(dict.fromkeys(ids))


def _avisar_contato(venda_id: int) -> None:
    """ "Novo contato pelo site: Honda Biz 125 (PVE-1A07)." (`VEN-28`, ponto T-483 seg · 3): sem
    o nome e o WhatsApp do visitante, que estão na venda. O push que chegou ao celular da equipe
    não se apaga, e o nome é texto livre de qualquer pessoa na internet."""
    venda = Venda.objects.select_related("filial", "veiculo").get(pk=venda_id)
    titulo = f"Novo contato pelo site: {_veiculo_do_aviso(venda.veiculo)}."
    notificacoes.avisar(
        destinatarios_do_contato(venda.filial),
        tipo="contato_site",
        titulo=titulo,
        link=f"/vendas/{venda.pk}",
        chave=f"contato-site-{venda.pk}",
    )


def repetido_do_site(veiculo_id: int, celular: str) -> bool:
    """`VEN-27` (ponto T-483 · 7): já há venda em andamento do veículo com esse celular, no
    cadastro do cliente ou guardado na venda sem cadastro, de qualquer origem."""
    em_andamento = Venda.objects.filter(veiculo_id=veiculo_id, status__in=EM_ANDAMENTO)
    if em_andamento.filter(cliente__isnull=True, interessado_celular=celular).exists():
        return True
    clientes = clientes_selectors.ids_pelo_celular(celular)
    return bool(clientes) and em_andamento.filter(cliente_id__in=clientes).exists()


def criar_interessado_do_site(
    veiculo: Veiculo,
    *,
    nome: str,
    celular: str,
    cliente: Cliente | None,
    autorizacao: str,
) -> Venda:
    """`VEN-28`: a venda `interessado` do formulário da vitrine, com o veículo travado por quem
    chama (`vendas.vitrine_publica.receber_contato`). Sem vendedor e sem preço final, com
    `contato_site_em` e o nome digitado; sem cadastro, o nome e o celular ficam na venda
    (`VEN-14`, caso 1 da ADR). A auditoria vai em nome do Sistema, com o texto da autorização e o
    hash dele, sem copiar o nome nem o celular (`AUD-06`). O aviso sai depois do commit."""
    agora = relogio.agora()
    venda = Venda(
        filial_id=veiculo.filial_id,
        veiculo=veiculo,
        cliente=cliente,
        interessado_nome="" if cliente is not None else nome,
        interessado_celular="" if cliente is not None else celular,
        vendedor=None,
        preco_tabela_centavos=veiculo.valor_venda_centavos,
        origem=OrigemVenda.BALCAO,
        status=StatusVenda.INTERESSADO,
        ultimo_contato_em=agora,
        contato_site_em=agora,
        nome_no_site=nome,
    )
    ator = ator_atual()
    sistema = ator if ator.tipo == ATOR_SISTEMA.tipo else ATOR_SISTEMA
    with usar_ator(sistema), transaction.atomic():
        venda.save()
        registrar_evento(
            "venda.criar_pelo_site",
            Categoria.OPERACAO,
            objeto=venda,
            depois={
                "origem": ORIGEM_DO_FORMULARIO,
                "veiculo": _veiculo_do_aviso(veiculo),
                "autorizacao": autorizacao,
                "autorizacao_sha256": hashlib.sha256(autorizacao.encode()).hexdigest(),
                "cliente_id": cliente.pk if cliente is not None else None,
            },
            regra="VEN-28",
        )
    empresa = conexao().tenant
    pk = venda.pk

    def _depois() -> None:
        with tenant_context(empresa):
            _avisar_contato(pk)

    transaction.on_commit(_depois)
    return venda


def pode_assumir(venda: Venda, usuario: Any) -> bool:
    """ "Assumir" (`VEN-28`): a venda do site sem vendedor, ainda em andamento, para o
    administrador, o gerente e o vendedor da filial dela. O suporte não assume."""
    return (
        _do_site_sem_vendedor(venda)
        and venda.status in EM_ANDAMENTO
        and not getattr(usuario, "e_suporte", False)
        and getattr(usuario, "pk", None) is not None
        and pode_mexer(venda, usuario)
    )


def _gravar_vendedor(venda: Venda, por: Any, acao: str, motivo: str = "") -> None:
    antes = venda.vendedor.nome if venda.vendedor is not None else ""
    venda.vendedor = por
    venda.save(update_fields=["vendedor", "atualizado_em"])
    registrar_evento(
        acao,
        Categoria.OPERACAO,
        objeto=venda,
        antes={"vendedor": antes},
        depois={"vendedor": por.nome},
        motivo=motivo,
        regra="VEN-28",
    )


def _ja_assumida(venda: Venda) -> Conflito:
    nome = venda.vendedor.nome if venda.vendedor is not None else "outra pessoa"
    return Conflito("VEN-28", JA_ASSUMIDA.format(nome=nome))


def assumir(venda: Venda, por: Any) -> Venda:
    """`POST /api/vendas/{id}/assumir/` (`VEN-28`): quem pede vira o vendedor. Já assumida por
    outra pessoa: 409 `VEN-28` com o nome dela (caso 6 da ADR)."""
    if getattr(por, "e_suporte", False):
        raise SemPermissao(*SUPORTE_NAO_ASSUME)
    _exigir_mexer(venda, por)
    with transaction.atomic():
        venda = (
            Venda.objects.select_for_update(of=("self",))
            .select_related("filial", "cliente", "veiculo", "vendedor")
            .get(pk=venda.pk)
        )
        if venda.vendedor_id is not None:
            if venda.vendedor_id == por.pk:
                return venda
            raise _ja_assumida(venda)
        if venda.contato_site_em is None or venda.status not in EM_ANDAMENTO:
            raise Conflito("VEN-28", "Esta venda não se assume.")
        _gravar_vendedor(venda, por, "venda.assumir")
    return venda


def _assumir_ao_agir(venda: Venda, por: Any) -> None:
    """`VEN-28` (ADR 0045, item 12, "agir sem assumir"): a primeira ação que edita a venda do
    site sem vendedor grava quem agiu como vendedor, com o mesmo evento, antes da ação. Assim
    nenhuma venda chega a `vendida` sem vendedor (`FIN-09`). Chamada com a venda travada."""
    if venda.vendedor_id is not None or venda.contato_site_em is None:
        return
    if getattr(por, "e_suporte", False) or getattr(por, "pk", None) is None:
        raise SemPermissao(*SUPORTE_NAO_ASSUME)
    _gravar_vendedor(venda, por, "venda.assumir")


def _quem_vende_na_filial(filial_id: int, vendedor_id: Any) -> Any:
    if not isinstance(vendedor_id, int) or isinstance(vendedor_id, bool):
        raise ErroDeValidacao({"vendedor_id": [VENDEDOR_INVALIDO]})
    for pessoa in contas_selectors.pessoas_da_filial(filial_id):
        if pessoa.pk == vendedor_id and pessoa.perfil in CRIAM:
            return pessoa
    raise ErroDeValidacao({"vendedor_id": [VENDEDOR_INVALIDO]})


def pode_trocar_vendedor(venda: Venda, usuario: Any) -> bool:
    """O botão "Trocar vendedor" (`VEN-28`, "Trocar o vendedor"): o gerente e o administrador da
    filial, fora do modo suporte, na venda de balcão em andamento que já tem vendedor (a do site
    sem vendedor mostra só "Assumir", ponto T-483 qa · 3)."""
    return (
        _perfil(usuario) in TROCAM_VENDEDOR
        and not getattr(usuario, "e_suporte", False)
        and venda.origem == OrigemVenda.BALCAO
        and venda.status in EM_ANDAMENTO
        and venda.vendedor_id is not None
        and not locacao_gerada(venda)  # VEN-29 (T-543)
        and venda.filial_id in filiais_permitidas(usuario)
    )


def quem_pode_vender(venda: Venda) -> list[Any]:
    """A lista da janela: pessoas ativas da filial da venda com o perfil vendedor, gerente ou
    administrador (o administrador em todas, `USR-07`), pelo nome. A mesma que a troca aceita."""
    return [p for p in contas_selectors.pessoas_da_filial(venda.filial_id) if p.perfil in CRIAM]


def frase_da_troca(nome: str | None) -> str:
    """A frase da janela (ponto T-483 qa · 2): com o nome escolhido, ou antes de escolher."""
    quem = nome or "Quem você escolher"
    return f"{quem} passa a ser o vendedor desta venda e recebe a comissão dela."


def mensagem_da_troca(venda: Venda) -> str:
    nome = venda.vendedor.nome if venda.vendedor is not None else ""
    return f"Vendedor trocado para {nome}."


def trocar_vendedor(venda: Venda, vendedor_id: Any, por: Any) -> Venda:
    """`PATCH /api/vendas/{id}/vendedor/` (`VEN-28`): o gerente e o administrador trocam o vendedor
    da venda de balcão ainda em andamento, por uma pessoa ativa que vende na filial dela. A
    comissão `pendente` (do pedido de desconto) passa para o vendedor novo (`FIN-09`). O suporte
    não troca (403 `PLT-07`); a venda do site sem vendedor se assume antes (409 `VEN-28`)."""
    if getattr(por, "e_suporte", False):
        raise SemPermissao(*SUPORTE_NAO_TROCA)
    if _perfil(por) not in TROCAM_VENDEDOR:
        raise SemPermissao("permissao", "Seu perfil não tem acesso a esta ação.")
    _exigir_mexer(venda, por)
    with transaction.atomic():
        venda = (
            Venda.objects.select_for_update(of=("self",))
            .select_related("filial", "cliente", "veiculo", "vendedor")
            .get(pk=venda.pk)
        )
        if venda.status not in EM_ANDAMENTO:
            raise Conflito(*NAO_TROCA_MAIS)
        if venda.vendedor_id is None:
            raise Conflito(*SEM_VENDEDOR_ASSUMA)
        novo = _quem_vende_na_filial(venda.filial_id, vendedor_id)
        if venda.vendedor_id == novo.pk:
            return venda
        estornadas = financeiro.estornar_comissao(_origem(venda), motivo="Troca de vendedor")
        _gravar_vendedor(venda, novo, "venda.trocar_vendedor")
        if estornadas:
            _lancar_comissao_pendente(venda)
    return venda


# --- Apagar dados do interessado (VEN-28, AUD-06; pontos T-483 seg · 1 e 2) ---

NOME_ANONIMIZADO = "Interessado anonimizado"
MOTIVO_DA_EXCLUSAO = "Dados apagados a pedido do titular"
JA_APAGADOS = ("VEN-28", "Os dados deste interessado já foram apagados.")
SUPORTE_NAO_APAGA = ("PLT-07", "No modo suporte você não apaga dados do interessado.")
APAGAM_DADOS = frozenset({"administrador"})


def pode_apagar_dados_interessado(venda: Venda, usuario: Any) -> bool:
    """O botão "Apagar dados do interessado": só o administrador (o suporte, não), na venda sem
    cadastro que ainda tem o celular guardado, em qualquer estado."""
    return (
        _perfil(usuario) in APAGAM_DADOS
        and not getattr(usuario, "e_suporte", False)
        and venda.cliente_id is None
        and bool(venda.interessado_celular)
    )


def vendas_do_interessado(celular: str) -> list[Venda]:
    """Todas as vendas sem cadastro da empresa com o celular, de todas as filiais e de qualquer
    origem e estado (o mesmo visitante pode ter pedido mais de um veículo), na ordem do código."""
    if not celular:
        return []
    return list(
        Venda.objects.filter(cliente__isnull=True, interessado_celular=celular)
        .select_related("veiculo")
        .order_by("pk")
    )


def mensagem_dos_dados_apagados(quantas: int) -> str:
    return f"Dados do interessado apagados em {quantas} {'venda' if quantas == 1 else 'vendas'}."


def apagar_dados_interessado(venda: Venda, motivo: str, por: Any) -> int:
    """ "Apagar dados do interessado" (`VEN-28`, "Correção e exclusão a pedido do visitante";
    `AUD-06`). Todas as vendas sem cadastro com o celular da venda ficam com o nome "Interessado
    anonimizado", sem o celular e sem o nome digitado no site; a que está em andamento vai para
    `perdida` com "Dados apagados a pedido do titular" (o pedido de aprovação pendente vai para
    `cancelado`), e a perdida continua com o motivo de antes. Um evento
    `venda.anonimizar_interessado` por venda, com os campos como "alterado", sem o valor de
    antes. Devolve quantas vendas mudaram."""
    if getattr(por, "e_suporte", False):
        raise SemPermissao(*SUPORTE_NAO_APAGA)
    if _perfil(por) not in APAGAM_DADOS:
        raise SemPermissao("permissao", "Seu perfil não tem acesso a esta ação.")
    texto = (motivo or "").strip()
    if not texto:
        raise ErroDeValidacao({"motivo": ["Informe o motivo."]})
    with transaction.atomic():
        atual = _travar(venda)
        if atual.cliente_id is not None or not atual.interessado_celular:
            raise Conflito(*JA_APAGADOS)
        vendas = list(
            Venda.objects.select_for_update(of=("self",))
            .filter(cliente__isnull=True, interessado_celular=atual.interessado_celular)
            .order_by("pk")
        )
        for alvo in vendas:
            alvo.interessado_nome = NOME_ANONIMIZADO
            alvo.interessado_celular = ""
            alvo.nome_no_site = ""
            alvo.save(
                update_fields=[
                    "interessado_nome",
                    "interessado_celular",
                    "nome_no_site",
                    "atualizado_em",
                ]
            )
            registrar_evento(
                "venda.anonimizar_interessado",
                Categoria.OPERACAO,
                objeto=alvo,
                depois={"nome": {"alterado": True}, "celular": {"alterado": True}},
                motivo=texto,
                regra="AUD-06",
            )
            if alvo.status in EM_ANDAMENTO:
                _perder(alvo, MOTIVO_DA_EXCLUSAO, regra="VEN-28", acao="venda.perder")
    return len(vendas)


# --- Gerar locação (VEN-29, VEN-30; T-543) ---

SO_A_COMPRA_GERA = "Esta venda é uma venda normal e não gera locação."
LOCACAO_JA_GERADA = "A locação desta venda já foi gerada."
LOCACAO_SAI_DA_PROPOSTA = "A locação só sai de uma proposta enviada."
SEM_MODELO_DA_COMPRA = (
    "Publique o modelo de contrato da locação com intenção de compra antes de gerar a locação."
)


def gerar_locacao(venda: Venda, por: Any, confirmar_juros: bool = False) -> Any:
    """`POST /api/vendas/{id}/locacao/` (`VEN-29`): cria a locação com intenção de compra em
    `aguardando_retirada`, com as condições da proposta (`VEN-30`), na mesma transação; a venda
    fica no estado em que estava, ligada à locação. As recusas na ordem do contrato."""
    from apps.contratos.models import Finalidade
    from apps.locacoes import services as locacoes_services

    _exigir_mexer(venda, por, gerando=True)
    with transaction.atomic():
        venda = _travar(venda)
        if not compra.e_compra(venda):
            raise Conflito("VEN-29", SO_A_COMPRA_GERA)
        if venda.locacao_id is not None:
            raise Conflito("VEN-29", LOCACAO_JA_GERADA)
        if venda.status == StatusVenda.AGUARDANDO_APROVACAO:
            raise Conflito("APR-01", EM_APROVACAO)
        if venda.status not in NA_ASSINATURA:
            raise Conflito("transicao_venda", LOCACAO_SAI_DA_PROPOSTA)
        _exigir_compra_ligada()
        if contratos_selectors.modelo_publicado(Finalidade.LOCACAO_COMPRA) is None:
            raise ErroDeRegra("LOC-16", SEM_MODELO_DA_COMPRA, {"link": "/admin/contratos"})
        conta = calculo_da_venda(venda)
        if conta.precisa_aprovacao:
            raise Conflito("VEN-02", ACIMA_DO_LIMITE)
        condicoes, resultado, erros = _condicoes_da_compra(venda, {}, conta.preco_final_centavos)
        if erros or condicoes is None or resultado is None:
            raise ErroDeValidacao(erros or {"condicoes_compra": ["Complete as condições."]})
        compra.exigir_juros_confirmados(venda, confirmar_juros, por)
        cliente = venda.cliente
        if cliente is None:
            raise ErroDeValidacao({"cliente_id": ["Cadastre o cliente."]})
        _exigir_cliente_que_compra(cliente)
        veiculo = veiculos_services.travar(venda.veiculo)
        if _do_site_sem_vendedor(venda):
            # VEN-28 (Produto, 17 dez 2026, #930): quem gera assume a venda do site sem vendedor.
            _gravar_vendedor(venda, por, "venda.assumir")
        motivo = motivo_de_nao_vender(veiculo, assinatura=True)
        if motivo is not None:
            raise Conflito("VEN-01", motivo)
        locacao = locacoes_services.criar_locacao_da_venda(
            filial=venda.filial,
            cliente_id=cliente.pk,
            veiculo_id=veiculo.pk,
            vendedor=venda.vendedor or por,
            usuario=por,
            venda_codigo=venda.codigo,
            condicoes=locacoes_services.CondicoesDaVenda(
                periodicidade=str(condicoes["periodicidade"]),
                parcelas=int(condicoes["parcelas"]),
                entrada_centavos=int(condicoes["entrada_centavos"] or 0),
                juros_mes_pct=resultado.juros_mes_pct,
                parcela_moto_centavos=resultado.parcela_moto_centavos,
                adicional_centavos=int(condicoes["adicional_centavos"] or 0),
                caucao_centavos=int(condicoes["caucao_centavos"] or 0),
                valor_venda_centavos=conta.preco_final_centavos,
            ),
        )
        with auditar(
            venda,
            "venda.gerar_locacao",
            Categoria.OPERACAO,
            regra="VEN-29",
            motivo=f"Gerou a locação {locacao.codigo} da {venda.codigo}",
        ):
            venda.locacao = locacao
            venda.ultimo_contato_em = relogio.agora()
            venda.save(update_fields=["locacao", "ultimo_contato_em", "atualizado_em"])
    return venda, locacao


def perder_venda_da_locacao(locacao_id: int, codigo: str) -> Venda | None:
    """`VEN-29` (T-543): a locação gerada cancelada antes da retirada leva a venda a `perdida`,
    na transação do cancelamento. Idempotente; o veículo volta pelo cancelamento da locação."""
    with transaction.atomic():
        venda: Venda | None = (
            Venda.objects.select_for_update(of=("self",))
            .filter(locacao_id=locacao_id, modalidade=Modalidade.LOCACAO_COMPRA)
            .exclude(origem=OrigemVenda.LOCACAO_COMPRA)
            .first()
        )
        if venda is None or venda.status not in EM_ANDAMENTO:
            return venda
        _perder(
            venda,
            f"Locação {codigo} cancelada antes da retirada",
            regra="VEN-29",
            acao="venda.perder",
        )
    return venda


def concluir_da_locacao(venda: Venda, retirada_em: datetime) -> bool:
    """`VEN-29` (T-543): na retirada, a venda ligada vai de `proposta` ou `negociacao` para
    `vendida`, sem contrato de compra e venda, contas nem comissão de venda. Idempotente."""
    if venda.status not in NA_ASSINATURA:
        return False
    with usar_ator(ATOR_SISTEMA):
        venda.vendida_em = retirada_em
        venda.ultimo_contato_em = retirada_em
        estados.transicionar(
            venda,
            StatusVenda.VENDIDA,
            acao="venda.concluir_da_locacao",
            regra="VEN-29",
            mais_campos=("vendida_em", "ultimo_contato_em"),
        )
    painel.renovar()
    return True
