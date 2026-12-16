"""T-542 · Repetição de placa, chassi e CPF/CNPJ ao corrigir na célula (IMP-11, VEI-01, CLI-01).

Defeito achado na stack: com as linhas 5 e 8 com o mesmo chassi e a 8 também com o Renavam
errado, a 8 ficava só com o erro do Renavam, e corrigir uma linha não conferia de novo as
outras com a chave antiga ou a nova. A repetição vale entre todas as linhas não ignoradas nem
desfeitas, qualquer que seja o status: a primeira ocorrência fica sem o erro e as seguintes
com ele.

Planilhas pequenas, montadas aqui. A linha i da lista é a linha i + 2 da planilha.
"""

from typing import Any

import pytest

from .test_t012_filiais import MotoRapida
from .test_t542_importacao import (
    CABECALHO_CLIENTES,
    URL,
    _csv,
    _enviar,
    _importacao,
    _linhas,
    cpf,
)

COLUNAS = ["placa", "chassi", "renavam", "marca", "modelo", "ano_fabricacao", "ano_modelo"]
COLUNAS += ["km_atual", "cor"]
CHASSI_DA_8 = "9C2KC2200PR304716"


@pytest.fixture
def moto(empresa_a, planos, relogio_jwt) -> MotoRapida:
    moto = MotoRapida(empresa_a, planos["Profissional"])
    moto.filial = moto.centro()
    return moto


def _frota(repetida: bool = False) -> list[list[Any]]:
    """Linhas 2 a 9. A 8 tem o Renavam com 3 dígitos; com `repetida`, a 5 e a 8 vêm com o
    mesmo chassi, como na importação do dono."""
    linhas: list[list[Any]] = [
        [f"TBG{i:04d}", f"9C2JC3110SR{i:06d}", "", "Honda", "CG 160 Fan", 2025, 2026, 0, "Preta"]
        for i in range(8)
    ]
    linhas[6][1] = CHASSI_DA_8
    linhas[6][2] = "123"  # linha 8: Renavam errado
    if repetida:
        linhas[3][1] = CHASSI_DA_8
    return linhas


def _enviada(moto: MotoRapida, capturar, repetida: bool = False) -> int:
    return _enviar(moto.api(), capturar, _csv(COLUNAS, _frota(repetida)), "frota.csv", "veiculos")


def _mensagens(linha: dict[str, Any]) -> list[str]:
    return [e["mensagem"] for e in linha["erros"]]


def _corrigir(api, imp: int, numero: int, dados: dict[str, str]) -> dict[str, Any]:
    resposta = api.patch(f"{URL}{imp}/linhas/{numero}/", {"dados": dados}, format="json")
    assert resposta.status_code == 200, resposta.json()
    return dict(resposta.json())


def _contagens(api, imp: int) -> tuple[int, int]:
    contagens = _importacao(api, imp)["contagens"]
    return contagens["prontas"], contagens["com_erro"]


def test_vei_01_imp_11_chassi_repetido_com_outro_erro_na_planilha(
    moto,
    django_capture_on_commit_callbacks,
):
    imp = _enviada(moto, django_capture_on_commit_callbacks, repetida=True)
    api = moto.api()
    linhas = _linhas(api, imp)
    assert linhas[5]["status"] == "pronta"
    assert _mensagens(linhas[8]) == ["O Renavam tem 11 dígitos", "Chassi repetido na linha 5"]

    # Corrigir outro campo da 5 não tira a repetição da 8.
    _corrigir(api, imp, 5, {"modelo": "CG 160 Start"})
    assert "Chassi repetido na linha 5" in _mensagens(_linhas(api, imp)[8])

    # O chassi da 5 corrigido: a 8 fica só com o Renavam.
    assert _corrigir(api, imp, 5, {"chassi": "9C2JC3110SR000099"})["status"] == "pronta"
    assert _mensagens(_linhas(api, imp)[8]) == ["O Renavam tem 11 dígitos"]
    assert _contagens(api, imp) == (7, 1)


def test_vei_01_imp_11_editar_a_5_para_o_chassi_da_8_com_outro_erro(
    moto,
    django_capture_on_commit_callbacks,
):
    imp = _enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    assert _mensagens(_linhas(api, imp)[8]) == ["O Renavam tem 11 dígitos"]

    corrigida = _corrigir(api, imp, 5, {"chassi": CHASSI_DA_8})
    assert corrigida["status"] == "pronta"  # a primeira ocorrência
    oito = _linhas(api, imp)[8]
    assert oito["status"] == "com_erro"
    assert _mensagens(oito) == ["O Renavam tem 11 dígitos", "Chassi repetido na linha 5"]
    assert _contagens(api, imp) == (7, 1)

    # Com o Renavam da 8 corrigido, ela continua com o chassi repetido.
    oito = _corrigir(api, imp, 8, {"renavam": ""})
    assert _mensagens(oito) == ["Chassi repetido na linha 5"]

    # Desfazer a repetição: a 5 volta ao chassi dela e a 8 fica pronta.
    _corrigir(api, imp, 5, {"chassi": "9C2JC3110SR000003"})
    assert _linhas(api, imp)[8]["status"] == "pronta"
    assert _contagens(api, imp) == (8, 0)


def test_vei_01_imp_11_a_seguinte_recebe_o_chassi_da_anterior_com_erro(
    moto,
    django_capture_on_commit_callbacks,
):
    imp = _enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    # A 9 com o chassi da 8, que tem outro erro: a 8 é a primeira e a 9 fica repetida.
    nove = _corrigir(api, imp, 9, {"chassi": CHASSI_DA_8})
    assert _mensagens(nove) == ["Chassi repetido na linha 8"]
    assert _mensagens(_linhas(api, imp)[8]) == ["O Renavam tem 11 dígitos"]

    # Ignorar a 8 libera a 9.
    resposta = api.post(f"{URL}{imp}/linhas/8/ignorar/", {}, format="json")
    assert resposta.status_code == 200, resposta.json()
    assert _linhas(api, imp)[9]["status"] == "pronta"
    assert _contagens(api, imp) == (7, 0)


def test_vei_01_imp_11_placa_repetida_na_edicao(
    moto,
    django_capture_on_commit_callbacks,
):
    imp = _enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    assert _corrigir(api, imp, 5, {"placa": "TBG0006"})["status"] == "pronta"
    oito = _linhas(api, imp)[8]
    assert _mensagens(oito) == ["O Renavam tem 11 dígitos", "Placa repetida na linha 5"]

    _corrigir(api, imp, 5, {"placa": "TBG0003"})
    assert _mensagens(_linhas(api, imp)[8]) == ["O Renavam tem 11 dígitos"]
    assert _contagens(api, imp) == (7, 1)


def _clientes() -> list[list[Any]]:
    """Linhas 2 a 7, todas prontas; a 6 sem celular."""
    linhas: list[list[Any]] = [
        [f"Cliente {i}", cpf(200000000 + i), f"(85) 9{i:04d}-5678", "", "", "", "", "", "", ""]
        for i in range(6)
    ]
    linhas[4][2] = ""  # linha 6: sem celular
    return linhas


def test_cli_01_imp_11_cpf_repetido_na_edicao(
    moto,
    django_capture_on_commit_callbacks,
):
    api = moto.api()
    imp = _enviar(
        api,
        django_capture_on_commit_callbacks,
        _csv(CABECALHO_CLIENTES, _clientes()),
        "clientes.csv",
        "clientes",
    )
    assert _contagens(api, imp) == (5, 1)

    # A 3 com o CPF da 6, que está sem celular: a 3 vem antes e fica pronta.
    assert _corrigir(api, imp, 3, {"cpf_cnpj": cpf(200000004)})["status"] == "pronta"
    seis = _linhas(api, imp)[6]
    assert seis["status"] == "com_erro"
    assert "CPF repetido na linha 3" in _mensagens(seis)

    # Desfazer: a 3 volta ao CPF dela e a 6 fica só sem o celular.
    _corrigir(api, imp, 3, {"cpf_cnpj": cpf(200000001)})
    assert "CPF repetido na linha 3" not in _mensagens(_linhas(api, imp)[6])
    assert _contagens(api, imp) == (5, 1)

    # A 7 com o CPF da 2, e a 2 ignorada: a 7 volta a ficar pronta.
    assert _mensagens(_corrigir(api, imp, 7, {"cpf_cnpj": cpf(200000000)})) == [
        "CPF repetido na linha 2"
    ]
    api.post(f"{URL}{imp}/linhas/2/ignorar/", {}, format="json")
    assert _linhas(api, imp)[7]["status"] == "pronta"
    assert _contagens(api, imp) == (4, 1)
