"""O que `vendas` fornece aos apps de baixo (ADR 0015, ADR 0037), no `ready()`.

- `locacoes.Locacao`: bloco `compra_venda` (o `compra.venda` do detalhe da locação, desde a
  retirada, VEN-29; sem as `acoes`, que `locacoes` monta).
- `veiculos.Veiculo:ficha`: bloco `vendas` (`{ "itens": [...] }`), as vendas do veículo com a
  transferência no Detran (CA-420-16).
- `veiculos.Veiculo`: bloco `reserva` da venda com a assinatura preparada (VEN-10, T-543).
- `veiculos.Veiculo` e `clientes.Cliente`: o contador de histórico `historico_venda` (VEI-22,
  CLI-13): venda ou proposta em qualquer estado, inclusive a recompra numa troca e o interessado.
"""

from typing import Any

from django.db.models import OuterRef, Q, QuerySet, Subquery

from comum import leituras

from . import selectors
from .models import ABERTAS, Venda

LOCACAO = "locacoes.Locacao"
FICHA = "veiculos.Veiculo:ficha"
VEICULO = "veiculos.Veiculo"
CLIENTE = "clientes.Cliente"


def _sem_anotar(queryset: QuerySet[Any]) -> QuerySet[Any]:
    return queryset


def montar_compra_venda(locacao: Any) -> dict[str, Any] | None:
    return selectors.venda_da_locacao(locacao.pk)


def montar_vendas(veiculo: Any) -> dict[str, Any] | None:
    itens = selectors.vendas_do_veiculo(veiculo.pk)
    return {"itens": itens} if itens else None


def _reserva_da_venda() -> QuerySet[Venda]:
    return Venda.objects.filter(
        veiculo_id=OuterRef("pk"), status__in=ABERTAS, veiculo_status_antes__gt=""
    ).order_by("-id")


def anotar_reserva(queryset: QuerySet[Any]) -> QuerySet[Any]:
    """VEN-10 (T-543): a venda com a assinatura preparada que segura o veículo, sem N+1."""
    reserva = _reserva_da_venda()
    return queryset.annotate(  # type: ignore[no-any-return]
        res_venda_id=Subquery(reserva.values("pk")[:1]),
        res_venda_codigo=Subquery(reserva.values("codigo")[:1]),
    )


def montar_reserva(veiculo: Any) -> dict[str, Any] | None:
    """`{ venda_id, codigo, motivo: "venda" }` do veículo `reservado` para uma venda ("Reservado
    na VEN-0177", `VEN-10`). Fora disso, `None`, e vale a reserva da locação."""
    if veiculo.status != "reservado":
        return None
    if not hasattr(veiculo, "res_venda_id"):
        veiculo = anotar_reserva(type(veiculo).objects.filter(pk=veiculo.pk)).get()
    if veiculo.res_venda_id is None:
        return None
    return {
        "locacao_id": None,
        "venda_id": veiculo.res_venda_id,
        "codigo": veiculo.res_venda_codigo,
        "motivo": "venda",
    }


def anotar_venda_aberta(queryset: QuerySet[Any]) -> QuerySet[Any]:
    """VEN-10 (T-543): a venda aberta do veículo, para o aviso da Nova locação, sem N+1."""
    aberta = Venda.objects.filter(veiculo_id=OuterRef("pk"), status__in=ABERTAS).order_by("id")
    return queryset.annotate(  # type: ignore[no-any-return]
        aberta_venda_id=Subquery(aberta.values("pk")[:1]),
        aberta_venda_codigo=Subquery(aberta.values("codigo")[:1]),
    )


def montar_venda_aberta(veiculo: Any) -> dict[str, Any] | None:
    """`{ venda_id, codigo, aviso }`: "Este veículo tem a venda VEN-0177 em andamento." A venda
    em andamento não trava a locação (`VEN-10`); sem venda aberta, `None`."""
    if not hasattr(veiculo, "aberta_venda_id"):
        veiculo = anotar_venda_aberta(type(veiculo).objects.filter(pk=veiculo.pk)).get()
    if veiculo.aberta_venda_id is None:
        return None
    codigo = veiculo.aberta_venda_codigo
    return {
        "venda_id": veiculo.aberta_venda_id,
        "codigo": codigo,
        "aviso": f"Este veículo tem a venda {codigo} em andamento.",
    }


def historico_do_veiculo(veiculo_id: int) -> int:
    return int(
        Venda.objects.filter(Q(veiculo_id=veiculo_id) | Q(troca_veiculo_id=veiculo_id)).exists()
    )


def historico_do_cliente(cliente_id: int) -> int:
    return int(Venda.objects.filter(cliente_id=cliente_id).exists())


def registrar() -> None:
    leituras.registrar_contador(VEICULO, "historico_venda", historico_do_veiculo)
    leituras.registrar_contador(CLIENTE, "historico_venda", historico_do_cliente)
    leituras.registrar_anotacao(LOCACAO, "compra_venda", _sem_anotar, montar_compra_venda)
    leituras.registrar_anotacao(FICHA, "vendas", _sem_anotar, montar_vendas)
    leituras.registrar_anotacao(VEICULO, "reserva", anotar_reserva, montar_reserva)
    leituras.registrar_anotacao(
        VEICULO, "venda_em_andamento", anotar_venda_aberta, montar_venda_aberta
    )
