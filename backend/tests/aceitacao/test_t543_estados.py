"""T-543 · Todo veículo é vendável: sem o estado `a_venda` (decisões do dono de 16 dez 2026,
pontos 1 a 9; `veiculos.md`, `vendas.md`, `automacoes.md`).

Cenário da T-015 (Moto Rápida, Filial Centro, 07 out 2026, 10:00) e a VEN-0177 da T-502 (CB 300F,
R$ 22.900,00 com 8% aprovado). O veículo só para venda é o `disponivel` com o aluguel desativado
(`VEI-21`), como os 12 que estavam `a_venda` ficaram no seed.
"""

from importlib import import_module
from typing import Any

import pytest
from django.conf import settings
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from apps.auditoria.models import EventoAuditoria
from apps.veiculos import selectors as veiculos_selectors
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import (
    MOVIMENTAVEIS,
    VENDAVEIS,
    HistoricoPrecoVeiculo,
    HistoricoStatusVeiculo,
    PlanoCompraVeiculo,
    StatusVeiculo,
    Veiculo,
)
from apps.vendas import mostruario, services
from apps.vendas.models import Venda

from .test_t015_locacoes import Cenario, cenario  # noqa: F401
from .test_t502_fluxo_de_venda import _cb, _criada, _criar, _post
from .test_t502b_assinatura_e_vendida import (
    _assinar,
    _assinatura,
    _detalhe,
    _pagar_entrada,
    _preparada,
    modelo_de_venda,  # noqa: F401 - fixture
)

pytestmark = pytest.mark.usefixtures("modelo_de_venda")

S = StatusVeiculo


def _veiculo(pk: int) -> Veiculo:
    return Veiculo.objects.get(pk=pk)


def _forcar_status(ids: list[int], status: str, valor_venda_centavos: int | None = None) -> None:
    """Direto no banco, como o dado de antes da T-543 (a máquina de estados recusa o `update`)."""
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE veiculos_veiculo SET status = %s,"
            " valor_venda_centavos = COALESCE(%s, valor_venda_centavos) WHERE id = ANY(%s)",
            [status, valor_venda_centavos, ids],
        )


def _ficha(cenario: Cenario, veiculo: Veiculo, quem: str = "Rodrigo") -> dict[str, Any]:  # noqa: F811
    resposta = cenario.moto.api(quem).get(f"/api/veiculos/{veiculo.pk}/")
    assert resposta.status_code == 200
    return dict(resposta.json())


# --- Estados (veiculos.md: 8 estados, sem `a_venda`) ---


def test_ven_01_estados_sem_a_venda():
    assert "a_venda" not in S.values
    assert len(S.values) == 8
    assert {S.DISPONIVEL, S.INDISPONIVEL, S.EM_MANUTENCAO, S.EM_MOVIMENTACAO} == VENDAVEIS
    assert "a_venda" not in MOVIMENTAVEIS  # MOV-03


def test_aut_18_rotina_saiu():
    """AUT-18 substituída (T-543 · 8): sem tarefa e sem agenda."""
    assert "aut_18_veiculos_parados" not in settings.CELERY_BEAT_SCHEDULE
    tarefas = import_module("apps.veiculos.tasks")
    assert not hasattr(tarefas, "aut_18_veiculos_parados")


def test_vei_18_ficha_e_frota_sem_dias_em_estoque(cenario):  # noqa: F811
    veiculo = _cb(cenario)
    ficha = _ficha(cenario, veiculo)
    for campo in ("a_venda_desde", "dias_em_estoque", "parado", "limite_dias_parado"):
        assert campo not in ficha
    assert "colocar_a_venda" not in ficha["acoes"]
    assert "voltar_para_frota" not in ficha["acoes"]
    frota = cenario.moto.api("Rodrigo").get("/api/veiculos/").json()
    assert "a_venda" not in frota["contagens"]
    rota = cenario.moto.api("Mariana").post(f"/api/veiculos/{veiculo.pk}/colocar-a-venda/")
    assert rota.status_code == 404


# --- VEN-01: todo veículo é vendável, menos alugado, reservado, vendido e baixado ---


def test_ven_01_indisponivel_e_em_manutencao_recebem_proposta(cenario):  # noqa: F811
    bloqueado = _cb(cenario)
    veiculos_services.bloquear(bloqueado, "Documento em análise")
    assert _criar(cenario, "enviar", veiculo=bloqueado, forma="a_vista").status_code == 201
    oficina = _cb(cenario, 1)
    veiculos_services.transicionar(
        oficina, S.EM_MANUTENCAO, origem=veiculos_services.MANUAL, motivo="Revisão"
    )
    assert _criar(cenario, "enviar", veiculo=oficina, forma="a_vista").status_code == 201


def test_ven_01_reservado_nao_se_vende(cenario):  # noqa: F811
    reservado = Veiculo.objects.filter(filial=cenario.frota.centro, status="reservado").first()
    assert reservado is not None
    reservado.valor_venda_centavos = 2290000
    reservado.save(update_fields=["valor_venda_centavos"])
    resposta = _criar(cenario, "enviar", veiculo=reservado, forma="a_vista")
    assert (resposta.status_code, resposta.json()["codigo"]) == (409, "VEN-01")


# --- VEN-10: a assinatura reserva o veículo, e ele volta ao estado de antes ---


def test_ven_10_assinatura_reserva_e_cancelar_devolve(cenario):  # noqa: F811
    venda = _preparada(cenario)
    veiculo = _veiculo(venda.veiculo_id)
    assert veiculo.status == "reservado"
    assert (venda.veiculo_status_antes, venda.veiculo_motivo_antes) == ("disponivel", "")
    ficha = _ficha(cenario, veiculo)
    assert ficha["situacao"]["rotulo"] == f"Reservado na {venda.codigo}"
    assert ficha["reserva"] == {
        "locacao_id": None,
        "venda_id": venda.pk,
        "codigo": venda.codigo,
        "motivo": "venda",
    }
    # Fora do mostruário e da Nova locação enquanto reservado (VEN-10, VEN-20).
    assert veiculo.pk not in {v.pk for v in mostruario.no_mostruario([veiculo.filial_id])}
    resposta = _assinatura(cenario, venda, "delete")
    assert resposta.status_code == 200, resposta.json()
    assert _veiculo(veiculo.pk).status == "disponivel"
    assert Venda.objects.get(pk=venda.pk).veiculo_status_antes == ""
    historico = HistoricoStatusVeiculo.objects.filter(veiculo=veiculo).order_by("-em", "-id")
    assert [(h.de, h.para, h.origem_tipo) for h in historico[:2]] == [
        ("reservado", "disponivel", "venda"),
        ("disponivel", "reservado", "venda"),
    ]


def test_ven_10_volta_ao_indisponivel_com_o_motivo_de_antes(cenario):  # noqa: F811
    veiculo = _cb(cenario)
    veiculos_services.bloquear(veiculo, "Documento em análise")
    venda = _preparada(cenario, veiculo)
    assert _veiculo(veiculo.pk).status == "reservado"
    assert (venda.veiculo_status_antes, venda.veiculo_motivo_antes) == (
        "indisponivel",
        "Documento em análise",
    )
    _post(cenario, venda.pk, "perder", motivo="Desistiu")
    depois = _veiculo(veiculo.pk)
    assert (depois.status, depois.motivo_status) == ("indisponivel", "Documento em análise")


def test_ven_10_venda_perdida_solta_o_veiculo(cenario):  # noqa: F811
    venda = _preparada(cenario)
    assert _post(cenario, venda.pk, "perder", motivo="Desistiu").status_code == 200
    assert _veiculo(venda.veiculo_id).status == "disponivel"


def test_ven_19_recusas_da_assinatura(cenario):  # noqa: F811
    veiculo = _cb(cenario)
    venda = _criada(cenario, "enviar", veiculo=veiculo, forma="a_vista")
    venda_obj = Venda.objects.get(pk=venda["id"])
    veiculos_services.transicionar(
        veiculo, S.EM_MANUTENCAO, origem=veiculos_services.MANUAL, motivo="Revisão"
    )
    resposta = _assinatura(cenario, venda_obj)
    assert (resposta.status_code, resposta.json()["codigo"]) == (409, "VEN-01")
    assert resposta.json()["mensagem"] == (
        "Este veículo está na oficina. Prepare a assinatura depois da OS."
    )
    assert _veiculo(veiculo.pk).status == "em_manutencao"  # nada muda
    assert Venda.objects.get(pk=venda_obj.pk).contrato_id is None


def test_ven_19_reservado_em_outra_venda(cenario):  # noqa: F811
    veiculo = _cb(cenario)
    primeira = _preparada(cenario, veiculo)
    assert services.motivo_de_nao_vender(_veiculo(veiculo.pk)) == (
        f"Este veículo está reservado na {primeira.codigo}."
    )


def test_ven_15_conclusao_do_reservado_para_vendido(cenario):  # noqa: F811
    venda = _preparada(cenario)
    _assinar(venda)
    _pagar_entrada(venda)
    venda = Venda.objects.get(pk=venda.pk)
    assert venda.status == "vendida"
    assert venda.veiculo_status_antes == ""
    assert _veiculo(venda.veiculo_id).status == "vendido"


def test_ven_10_aviso_da_venda_aberta_na_nova_locacao(cenario):  # noqa: F811
    veiculo = _cb(cenario)
    criada = _criada(cenario, "enviar", veiculo=veiculo, forma="a_vista")
    ficha = _ficha(cenario, veiculo, "Bruna")
    assert ficha["venda_em_andamento"] == {
        "venda_id": criada["id"],
        "codigo": criada["codigo"],
        "aviso": f"Este veículo tem a venda {criada['codigo']} em andamento.",
    }
    # A venda aberta não muda o status: o veículo segue livre para a locação.
    assert _veiculo(veiculo.pk).status == "disponivel"
    assert _detalhe(cenario, Venda.objects.get(pk=criada["id"]))["status"] == "proposta"


def test_ven_07_vendido_volta_disponivel_ou_sem_preco(cenario):  # noqa: F811
    """A venda cancelada leva `vendido` a `disponivel` (antes da T-543, a `a_venda`); sem plano
    de aluguel ligado, a `indisponivel` "sem preço" (`VEI-15`)."""
    veiculo = _cb(cenario)
    origem = veiculos_services.OrigemDaMudanca("venda", 1, "VEN-0001")
    _forcar_status([veiculo.pk], "vendido")
    veiculos_services.transicionar(veiculo, S.DISPONIVEL, origem=origem, motivo="Venda cancelada")
    assert _veiculo(veiculo.pk).status == "disponivel"


# --- VEN-20, VEN-22: mostruário e "No site" ---


def test_ven_20_mostruario_tem_os_vendaveis_com_valor_de_venda(cenario):  # noqa: F811
    centro = cenario.frota.centro.pk
    so_venda = _cb(cenario)
    livre = cenario.veiculo("Urbana 110–125")
    livre.valor_venda_centavos = 990000
    livre.save(update_fields=["valor_venda_centavos"])
    sem_valor = cenario.veiculo("Street 150–160")
    alugado = Veiculo.objects.filter(filial_id=centro, status="alugado").first()
    assert alugado is not None
    alugado.valor_venda_centavos = 990000
    alugado.save(update_fields=["valor_venda_centavos"])
    ids = {v.pk for v in mostruario.no_mostruario([centro])}
    assert {so_venda.pk, livre.pk} <= ids
    assert sem_valor.pk not in ids or sem_valor.valor_venda_centavos
    assert alugado.pk not in ids
    ordem = [(v.marca, v.modelo, v.placa) for v in mostruario.no_mostruario([centro])]
    assert ordem == sorted(ordem)  # marca e modelo, depois a placa (T-543 · 8)


# --- Migração dos veículos que estavam `a_venda` (T-543 · 6) ---


def _migrar() -> None:
    """Pelos models históricos, como na migração (o model de hoje recusa mudar o status fora do
    serviço)."""
    nome = "0018_a_venda_volta_para_a_frota"
    modulo = import_module(f"apps.veiculos.migrations.{nome}")
    estado = MigrationExecutor(connection).loader.project_state(("veiculos", nome))
    modulo.migrar(estado.apps, None)


def test_ven_01_migracao_dos_a_venda(cenario):  # noqa: F811
    com_plano = cenario.veiculo("Urbana 110–125")
    sem_plano = cenario.veiculo("Street 150–160")
    sem_plano.planos.update(ligado=False)
    _forcar_status([com_plano.pk, sem_plano.pk], "a_venda", valor_venda_centavos=1290000)
    _migrar()
    a, b = _veiculo(com_plano.pk), _veiculo(sem_plano.pk)
    assert (a.status, a.motivo_status, a.aluguel_ligado) == ("disponivel", "", False)
    assert (b.status, b.motivo_status, b.aluguel_ligado) == (
        "indisponivel",
        "Sem preço · ligue um plano",
        False,
    )
    assert a.valor_venda_centavos == 1290000  # o valor de venda fica
    historico = HistoricoStatusVeiculo.objects.filter(veiculo=a).order_by("-id").first()
    assert historico is not None
    assert (historico.de, historico.para, historico.origem_tipo) == (
        "a_venda",
        "disponivel",
        "migracao",
    )
    eventos = EventoAuditoria.objects.filter(objeto_tipo="veiculo", objeto_id=a.pk).order_by("id")
    ultimos = [(e.acao, e.ator_tipo) for e in eventos][-2:]
    assert ultimos == [("veiculo.disponivel", "sistema"), ("veiculo.precos_salvar", "sistema")]
    assert HistoricoPrecoVeiculo.objects.filter(
        veiculo=a, campo="aluguel_ligado", de=True, para=False
    ).exists()
    # Idempotente: rodar de novo não muda nada.
    _migrar()
    assert HistoricoStatusVeiculo.objects.filter(veiculo=a, de="a_venda").count() == 1


def test_vei_06_dias_em_a_venda_de_antes_continuam_fora(cenario):  # noqa: F811
    assert "a_venda" in veiculos_selectors.FORA_DA_OCUPACAO
    assert connection.schema_name  # na empresa


def test_ven_01_filtro_vendavel_da_nova_venda(cenario):  # noqa: F811
    resposta = cenario.moto.api("Bruna").get("/api/veiculos/", {"vendavel": "true"})
    assert resposta.status_code == 200
    status = {v["status"] for v in resposta.json()["resultados"]}
    assert status and status <= {"disponivel", "indisponivel", "em_manutencao", "em_movimentacao"}


def test_vei_15_migracao_so_com_a_compra_ligada_fica_sem_preco(cenario):  # noqa: F811
    """CA-543-18: o plano de compra não conta como preço na migração; o veículo que só tinha a
    locação com compra ligada vai para `indisponivel` "sem preço", e não para `disponivel`."""
    so_compra = cenario.veiculo("Street 150–160")
    so_compra.planos.update(ligado=False)
    PlanoCompraVeiculo.objects.create(
        veiculo=so_compra,
        ligado=True,
        periodicidade="semanal",
        parcelas=104,
        modo="digitar",
        parcela_moto_centavos=16124,
    )
    _forcar_status([so_compra.pk], "a_venda", valor_venda_centavos=1290000)
    _migrar()
    depois = _veiculo(so_compra.pk)
    assert (depois.status, depois.motivo_status, depois.aluguel_ligado) == (
        "indisponivel",
        "Sem preço · ligue um plano",
        False,
    )


def test_vei_15_reservado_que_perdeu_o_ultimo_plano_volta_sem_preco(cenario):  # noqa: F811
    """VEN-10 com a VEI-15: o veículo era `disponivel`, ficou `reservado` na assinatura e perdeu o
    último plano de aluguel durante a reserva; ao soltar da venda, volta `indisponivel` "sem
    preço", e não `disponivel`."""
    venda = _preparada(cenario)
    veiculo = _veiculo(venda.veiculo_id)
    assert (veiculo.status, venda.veiculo_status_antes) == ("reservado", "disponivel")
    veiculo.planos.update(ligado=False)
    assert _post(cenario, venda.pk, "perder", motivo="Desistiu").status_code == 200
    depois = _veiculo(veiculo.pk)
    assert (depois.status, depois.motivo_status) == ("indisponivel", "Sem preço · ligue um plano")
