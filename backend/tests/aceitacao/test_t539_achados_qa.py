"""T-539: achados baixos da conferência do QA (`docs/qa/conferencia-T-539.md`, #888).

- Achado 2: o `PATCH` de "Avisos para mim" do painel com um grupo que não existe no painel
  (`resumo_do_dia`) devolve a frase do contrato, como os outros grupos de fora.
- Achado 5: o limite do sino e de "Avisos para mim" do painel é por pessoa, não por IP.
- Achado 6: o provedor de pagamento falso não repete o id de cobrança depois de reiniciar.
"""

from itertools import count
from typing import Any

import pytest

from apps.plataforma import avisos
from comum.limites import AvisosDaEquipePorUsuario
from integracoes.pagamentos import falso

from .conftest import HOST_PLATAFORMA, cliente, entrar

AVISOS = "/api/plataforma/auth/eu/avisos/"
SINO = "/api/plataforma/notificacoes/"


@pytest.fixture
def time(equipe, relogio, relogio_jwt) -> dict[str, tuple[Any, Any]]:
    relogio.em("2026-10-07 09:00")
    return equipe


def _api(time: dict[str, tuple[Any, Any]], nome: str) -> Any:
    return cliente(HOST_PLATAFORMA, entrar(*time[nome]))


def test_plt_22_avisos_grupo_que_nao_existe_tem_a_frase_do_contrato(time):
    """Achado 2: `resumo_do_dia` (só da locadora), um nome inventado, um urgente e um de outra
    função recebem a mesma frase, no campo `grupo`."""
    diego = _api(time, "Diego Santos")
    for grupo in ("resumo_do_dia", "inventado", "compra_espera", "fatura_atrasada"):
        resposta = diego.patch(AVISOS, {"grupo": grupo, "ligado": False}, format="json")
        assert resposta.status_code == 400, grupo
        assert resposta.json()["campos"] == {"grupo": [avisos.FORA_DA_FUNCAO]}, grupo
    certo = diego.patch(AVISOS, {"grupo": "empresa_suspensa", "ligado": False}, format="json")
    assert certo.status_code == 200


def test_plt_23_limite_do_sino_e_por_pessoa_e_nao_por_ip(time, monkeypatch):
    """Achado 5: com o limite em 2 por minuto, o Dono chega ao 429 e a Paula, do mesmo IP, lê o
    sino dela normalmente."""
    monkeypatch.setattr(
        AvisosDaEquipePorUsuario, "THROTTLE_RATES", {"avisos_equipe_usuario": "2/min"}
    )
    dono, paula = _api(time, "Você"), _api(time, "Paula Andrade")
    assert [dono.get(SINO).status_code for _ in range(2)] == [200, 200]
    bloqueado = dono.get(SINO)
    assert bloqueado.status_code == 429
    assert bloqueado.json()["codigo"] == "muitas_requisicoes"
    assert paula.get(SINO).status_code == 200  # o mesmo IP (10.0.0.5), outra pessoa
    assert paula.get(AVISOS).status_code == 200


def test_plt_14_pagamento_falso_nao_repete_id_depois_de_reiniciar(monkeypatch):
    """Achado 6: a numeração do falso fica na memória e recomeça quando o backend é recriado
    (a troca de data simulada); o sufixo do processo impede o `pay_falso_000001` de novo, que o
    `cobranca_externa_id` único recusaria."""
    monkeypatch.setattr(falso, "_numeros", count(1))
    antes = falso._numero()
    # O backend recriado: a contagem volta a 1, e o processo é outro.
    monkeypatch.setattr(falso, "_numeros", count(1))
    monkeypatch.setattr(falso, "_PROCESSO", "outroproc")
    depois = falso._numero()
    assert antes.startswith("000001_")
    assert depois == "000001_outroproc"
    assert antes != depois
