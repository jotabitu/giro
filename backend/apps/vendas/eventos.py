"""Assinantes de `vendas` (ADR 0011, item 3): rodam na transação de quem publica."""

from datetime import datetime
from typing import Any

from comum.eventos import assinante

from . import services


@assinante("locacoes.compra_retirada")
def compra_retirada(
    *,
    locacao_id: int,
    codigo: str,
    filial_id: int,
    cliente_id: int,
    veiculo_id: int,
    vendedor_id: int | None,
    valor_venda_centavos: int | None,
    retirada_em: datetime,
    **_: Any,
) -> None:
    """VEN-29 (T-523): a retirada da locação com intenção de compra cria a venda dela, já
    `vendida`, na mesma transação; erro aqui desfaz a retirada."""
    services.criar_venda_da_locacao(
        locacao_id=locacao_id,
        codigo=codigo,
        filial_id=filial_id,
        cliente_id=cliente_id,
        veiculo_id=veiculo_id,
        vendedor_id=vendedor_id,
        valor_venda_centavos=valor_venda_centavos,
        retirada_em=retirada_em,
    )


@assinante("locacoes.locacao_quitada")
def locacao_quitada(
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
    **_: Any,
) -> None:
    """VEN-29 e o resto da VEN-11 (T-420, ADR 0037, item 4): a quitação não cria venda nova; a
    venda da locação recebe a quitação, e o veículo passa a `vendido`, na mesma transação."""
    services.registrar_quitacao_da_locacao(
        locacao_id=locacao_id,
        codigo=codigo,
        filial_id=filial_id,
        cliente_id=cliente_id,
        veiculo_id=veiculo_id,
        vendedor_id=vendedor_id,
        quitada_em=quitada_em,
        valor_venda_centavos=valor_venda_centavos,
        retirada_em=retirada_em,
    )


@assinante("locacoes.compra_encerrada_antes_do_fim")
def compra_encerrada_antes_do_fim(*, locacao_id: int, codigo: str, **_: Any) -> None:
    """VEN-29: a locação com intenção de compra encerrada antes do fim cancela a venda dela."""
    services.cancelar_venda_da_locacao(locacao_id, codigo)


@assinante("contratos.contrato_assinado")
def contrato_assinado(
    *,
    origem_tipo: str,
    origem_id: int,
    tipo: str = "contrato",
    contrato_id: int | None = None,
    assinado_em: datetime | None = None,
    **_: Any,
) -> None:
    """VEN-15 (ADR 0042, item 1): uma das duas condições da conclusão; o aditivo não conta."""
    if origem_tipo == services.ORIGEM and tipo == "contrato":
        services.registrar_contrato_assinado(origem_id, contrato_id, assinado_em)


@assinante("financeiro.parcela_paga")
def entrada_paga(
    *,
    origem_tipo: str = "",
    origem_id: int | None = None,
    tipo: str = "",
    conta_id: int | None = None,
    pago_em: datetime | None = None,
    **_: Any,
) -> None:
    """VEN-15 (ADR 0042, item 1): a entrada (ou o total à vista) paga, a outra condição."""
    if origem_tipo == services.ORIGEM and tipo == "entrada" and origem_id is not None:
        services.registrar_entrada_paga(origem_id, conta_id, pago_em)


@assinante("aprovacoes.pedido_decidido")
def decisao_do_pedido(
    *,
    tipo: str,
    status: str,
    origem_tipo: str,
    origem_id: int,
    motivo: str = "",
    decidido_por_id: int | None = None,
    **_: Any,
) -> None:
    """APR-01 da venda (ADR 0042, item 5): aprovado, recusado ou cancelado volta a venda ao
    estado de antes do pedido (`VEN-13`), na transação da decisão."""
    if origem_tipo == services.ORIGEM and tipo == "APR-01":
        services.aplicar_decisao_desconto(origem_id, status, motivo, decidido_por_id)


@assinante("veiculos.saiu_da_frota")
def saiu_da_frota(*, veiculo_id: int, para: str, **_: Any) -> None:
    """VEN-22 (ADR 0044, item 4; T-543 · 7): o veículo vendido ou baixado sai do site e perde o
    destaque de vez, em nome do Sistema, na transação de quem mudou o status."""
    from . import vitrine

    vitrine.tirar_da_vitrine_ao_sair(veiculo_id, para)


@assinante("veiculos.foto_apagada")
def foto_apagada(*, veiculo_id: int, restantes: int, **_: Any) -> None:
    """VEN-25 (ADR 0045, item 8; ponto T-483 · 6): a última foto do veículo no site não se apaga.
    A exceção desfaz a transação de quem apagou. A troca não publica este evento."""
    from . import vitrine_publica

    vitrine_publica.recusar_apagar_ultima_foto(veiculo_id, restantes)


@assinante("filiais.filial_excluida")
def filial_excluida(*, filial_id: int, matriz_id: int | None, **_: Any) -> None:
    """FIL-07 e VEN-22 (T-537): a vitrine que guardava a filial excluída passa a guardar a matriz,
    que ela já mostrava enquanto a filial estava inativa. Na transação da exclusão."""
    from .models import ConfiguracaoVitrine

    ConfiguracaoVitrine.objects.filter(filial_exibida_id=filial_id).update(
        filial_exibida_id=matriz_id
    )


@assinante("locacoes.compra_cancelada_antes_da_retirada")
def compra_cancelada_antes_da_retirada(*, locacao_id: int, codigo: str, **_: Any) -> None:
    """VEN-29 (T-543): a locação gerada pela venda, cancelada antes da retirada, leva a venda a
    `perdida`, na transação do cancelamento."""
    services.perder_venda_da_locacao(locacao_id, codigo)
