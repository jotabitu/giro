"""T-522 · Moto ou carro nos textos dos preços por veículo (VEI-11, VEI-15).

O aviso da tabela não preenchida segue o tipo gravado no veículo: "desta moto" ou "deste carro",
na ficha, na lista, na tela de preços e na recusa 409 `VEI-15`. Não há texto neutro.
"""

from typing import Any

import pytest

from apps.veiculos import services
from apps.veiculos.models import Veiculo

from .frota import Frota, criar_veiculo, montar_frota
from .test_t012_filiais import MotoRapida

VEICULOS = "/api/veiculos/"
AVISO_MOTO = (
    "A tabela de preços desta moto não está preenchida. Preencha para alugar ou colocar à venda."
)
AVISO_CARRO = (
    "A tabela de preços deste carro não está preenchida. Preencha para alugar ou colocar à venda."
)


@pytest.fixture
def moto(empresa_a, planos, relogio) -> MotoRapida:
    return MotoRapida(empresa_a, planos["Profissional"])


@pytest.fixture
def frota(moto) -> Frota:
    return montar_frota(moto)


def _sem_plano(frota: Frota, numero: int, tipo: str) -> Veiculo:
    veiculo = criar_veiculo(numero, "Street 150–160", frota.centro, tipo_veiculo=tipo)
    assert not services.tem_plano_ligado(veiculo)
    return veiculo


def _colocar_a_venda(moto: MotoRapida, veiculo: Veiculo) -> Any:
    return moto.api("Rodrigo").post(
        f"{VEICULOS}{veiculo.pk}/colocar-a-venda/", {"valor_venda_centavos": 1500000}, format="json"
    )


def test_vei_11_aviso_sem_preco_segue_o_tipo() -> None:
    assert services.aviso_sem_preco(Veiculo(tipo_veiculo="moto")) == AVISO_MOTO
    assert services.aviso_sem_preco(Veiculo(tipo_veiculo="carro")) == AVISO_CARRO
    assert services.AVISO_PRECO == AVISO_MOTO


def test_vei_11_carro_sem_preco_diz_deste_carro(moto, frota) -> None:
    carro = _sem_plano(frota, 931, "carro")
    ficha = moto.api("Mariana").get(f"{VEICULOS}{carro.pk}/").json()
    assert ficha["aviso_preco"] == AVISO_CARRO
    lista = moto.api("Mariana").get(VEICULOS, {"busca": carro.placa}).json()["resultados"]
    assert lista[0]["aviso_preco"] == AVISO_CARRO
    precos = moto.api("Mariana").get(f"{VEICULOS}{carro.pk}/precos/").json()
    assert precos["aviso_preco"] == AVISO_CARRO
    assert precos["veiculo"]["tipo_veiculo"] == "carro"

    resposta = _colocar_a_venda(moto, carro)
    assert resposta.status_code == 409
    assert (resposta.json()["codigo"], resposta.json()["mensagem"]) == ("VEI-15", AVISO_CARRO)


def test_vei_11_moto_sem_preco_continua_desta_moto(moto, frota) -> None:
    pop = _sem_plano(frota, 932, "moto")
    assert moto.api("Mariana").get(f"{VEICULOS}{pop.pk}/").json()["aviso_preco"] == AVISO_MOTO
    resposta = _colocar_a_venda(moto, pop)
    assert (resposta.json()["codigo"], resposta.json()["mensagem"]) == ("VEI-15", AVISO_MOTO)


def test_vei_11_trocar_o_tipo_troca_o_aviso(moto, frota) -> None:
    """A moto que vira carro no editar passa a dizer "deste carro" na hora."""
    veiculo = _sem_plano(frota, 933, "moto")
    resposta = moto.api("Mariana").patch(
        f"{VEICULOS}{veiculo.pk}/", {"tipo_veiculo": "carro"}, format="json"
    )
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json()["aviso_preco"] == AVISO_CARRO
