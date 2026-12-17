"""Estoque à venda parado da Moto Rápida (T-499): os casos das T-486 e T-487 de
`docs/regras/dados-de-teste.md` ("Dias em estoque em 07 out" e "Estoque à venda em 07 out").

Três veículos da Filial Centro com valor de venda gravado em 15 ago, 06 set e 07 set de 2026, pelo
serviço de domínio com o relógio do seed nessas datas, com valor de compra e as despesas ligadas ao
veículo (`FIN-17`). Desde a T-543 (ponto 6) não há `a_venda`: eles ficam na frota com o aluguel
desativado (`VEI-21`), como os outros 9 só para venda da montagem da frota.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from apps.aprovacoes import services as aprovacoes
from apps.aprovacoes.models import PedidoAprovacao
from apps.contas.models import Usuario
from apps.filiais.models import Filial
from apps.financeiro import services as financeiro
from apps.plataforma.models import Empresa
from apps.plataforma.services import recalcular_uso
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import Veiculo

from .ator import administradora, como
from .financeiro import _nota
from .frota import PRECOS_SEED, cadastrar_veiculo
from .relogio import RelogioDoSeed


@dataclass(frozen=True)
class Parado:
    placa: str
    categoria: str
    marca: str
    modelo: str
    chassi: str
    cor: str
    km: int
    entrada_em: str  # dia em que o veículo vai à venda (VEI-18)
    compra_em: str
    compra_centavos: int
    venda_centavos: int
    # (descrição, valor, dia) das despesas ligadas ao veículo que contam no custo.
    despesas: tuple[tuple[str, int, str], ...] = ()
    # VEI-08: vazio fica sem combustível (caso "Site da vitrine em 07 out": flex no PVE-1A07).
    combustivel: str = ""


URBANA = "Urbana 110–125"
STREET = "Street 150–160"

PARADOS: tuple[Parado, ...] = (
    Parado(
        "PVE1A07",
        URBANA,
        "Honda",
        "Biz 125",
        "9C2JC4810PR200107",
        "branca",
        9120,
        "2026-08-15",
        "2026-08-03",
        1120000,
        1290000,
        (("Revisão e pneu traseiro", 45000, "2026-08-10"),),
        "flex",
    ),
    Parado(
        "PVF2B18",
        STREET,
        "Honda",
        "CG 160 Fan",
        "9C2KC2210PR200218",
        "vermelha",
        12480,
        "2026-09-06",
        "2026-08-28",
        1390000,
        1550000,
    ),
    Parado(
        "PVG3C29",
        STREET,
        "Yamaha",
        "Factor 150",
        "9C6RG3110PR200329",
        "azul",
        15360,
        "2026-09-07",
        "2026-08-25",
        1280000,
        1320000,
        (
            ("Troca de kit de transmissão", 50000, "2026-08-27"),
            ("Pintura do tanque", 40000, "2026-08-29"),
            ("Revisão geral", 25000, "2026-08-30"),
        ),
    ),
)
# Despesa que o gerente recusou no PVG-3C29 e que não entra no custo (`VEI-20`).
# Acima de R$ 500,00, passa pela aprovação (`APR-03`); a recusa cai em setembro, fora da janela de
# outubro dos números da tela Aprovações (`APR-12`).
RECUSADA = ("PVG3C29", "Carenagem lateral", 60000, "2026-09-15")
# A partir daqui, só o que o seed usa para gerar os números dos veículos extras (placa e chassi
# vêm da tabela acima; o número só serve ao km e à cor padrão).
NUMERO_BASE = 900


def _lancar_e_pagar(
    veiculo: Veiculo,
    quem: Usuario,
    pagador: Usuario,
    centro: Filial,
    relogio: RelogioDoSeed,
    descricao: str,
    valor: int,
    dia: str,
) -> None:
    """Despesa ligada ao veículo (`FIN-17`). Até R$ 500,00 nasce `a_pagar`; o financeiro paga no
    dia, pelo boleto, e a despesa não fica pendente nas telas de outubro."""
    relogio.em(f"{dia} 09:00")
    with como(quem):
        despesa = financeiro.lancar_despesa(
            filial=centro,
            usuario=quem,
            descricao=descricao,
            valor_centavos=valor,
            data=date.fromisoformat(dia),
            vencimento=date.fromisoformat(dia),
            categoria="manutencao",
            veiculo_id=veiculo.pk,
            nota=_nota(),
        )
    relogio.em(f"{dia} 15:00")
    with como(pagador):
        financeiro.pagar_despesa(despesa, pagador, forma="boleto", pago_em=relogio.agora)


def _despesa_recusada(
    veiculo: Veiculo,
    joao: Usuario,
    rodrigo: Usuario,
    centro: Filial,
    relogio: RelogioDoSeed,
) -> None:
    """A despesa de R$ 600,00 que o gerente recusou, pelo fluxo normal: acima de R$ 500,00 nasce
    `aguardando_aprovacao` com o pedido `APR-03`, e o Rodrigo recusa pelo serviço, com o motivo."""
    _, descricao, valor, dia = RECUSADA
    relogio.em(f"{dia} 09:00")
    with como(joao):
        despesa = financeiro.lancar_despesa(
            filial=centro,
            usuario=joao,
            descricao=descricao,
            valor_centavos=valor,
            data=date.fromisoformat(dia),
            vencimento=date.fromisoformat(dia),
            categoria="manutencao",
            veiculo_id=veiculo.pk,
            nota=_nota(),
        )
    despesa.refresh_from_db()
    pedido = PedidoAprovacao.objects.get(pk=despesa.pedido_aprovacao_id or 0)
    relogio.em(f"{dia} 11:00")
    with como(rodrigo):
        aprovacoes.recusar(pedido, rodrigo, "Peça já coberta pela garantia da revenda.")


def _preencher_tabela(veiculo: Veiculo, categoria: str) -> None:
    """VEI-15 (T-494): "Colocar à venda" pede um plano ligado. O cadastro deixou os três "sem
    preço", com os planos em R$ 0,00 desligados (ADR 0043, item 5). A Mariana preenche a tabela
    da moto com os valores da tabela do seed, pela tela de preços; nada muda nos números do
    estoque (`dados-de-teste.md`)."""
    if veiculos_services.tem_plano_ligado(veiculo):
        return
    _, diaria, semanal, mensal, caucao = PRECOS_SEED[categoria]
    planos = [
        {
            "tipo": tipo,
            "valor_centavos": valor,
            "caucao_centavos": caucao,
            "ligado": True,
            "agendado": None,
        }
        for tipo, valor in (("diaria", diaria), ("semanal", semanal), ("mensal", mensal))
    ]
    veiculos_services.salvar_precos(veiculo, {"planos": planos})


def garantir_estoque_parado(
    empresa: Empresa,
    centro: Filial,
    pessoas: dict[str, Usuario],
    relogio: RelogioDoSeed,
) -> bool:
    """Põe à venda PVE-1A07, PVF-2B18 e PVG-3C29 com as despesas dos casos das T-486 e T-487.
    Antes de pôr à venda, a Mariana preenche a tabela de preços da moto (VEI-15, T-494).
    Idempotente: quem já existe fica como está. Devolve se criou algo."""
    lucia, rodrigo = pessoas["Lúcia Freitas"], pessoas["Rodrigo Pinheiro"]
    joao = pessoas["João Silva"]
    criou = False
    for posicao, dados in enumerate(PARADOS):
        if Veiculo.objects.filter(placa=dados.placa).exists():
            continue
        criou = True
        extras: dict[str, Any] = {}
        if dados.categoria == STREET:
            extras["capacidade_tanque_litros"] = Decimal("16.0")
        if dados.combustivel:
            extras["combustivel"] = dados.combustivel
        relogio.em(f"{dados.compra_em} 09:00")
        veiculo = cadastrar_veiculo(
            NUMERO_BASE + posicao,
            dados.categoria,
            centro,
            "disponivel",
            com_precos=False,
            placa=dados.placa,
            chassi=dados.chassi,
            marca=dados.marca,
            modelo=dados.modelo,
            ano_fabricacao=2023,
            ano_modelo=2023,
            cor=dados.cor,
            km_atual=dados.km,
            valor_compra_centavos=dados.compra_centavos,
            data_compra=date.fromisoformat(dados.compra_em),
            entrou_na_frota_em=date.fromisoformat(dados.compra_em),
            **extras,
        )
        for descricao, valor, dia in dados.despesas:
            _lancar_e_pagar(veiculo, lucia, lucia, centro, relogio, descricao, valor, dia)
        relogio.em(f"{dados.entrada_em} 10:00")
        with como(administradora()):
            _preencher_tabela(veiculo, dados.categoria)
            # T-543 · 6: sem o `a_venda`, o veículo fica na frota com o valor de venda e o
            # aluguel desativado (VEI-21), como a migração deixou os que estavam à venda.
            veiculos_services.salvar_precos(
                veiculo,
                {"valor_venda_centavos": dados.venda_centavos, "aluguel_ligado": False},
            )
        if dados.placa == RECUSADA[0]:
            _despesa_recusada(veiculo, joao, rodrigo, centro, relogio)
    if criou:
        recalcular_uso(empresa)
        relogio.em("2026-10-07 10:00")
    return criou
