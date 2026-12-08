"""USR-14, ADR 0048: cidade do IP pela base local. Leitor trocado por um falso, sem arquivo."""

import http.client
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from django.test import override_settings

from comum import geoip


def _registro(cidade: str, pais: str, iso: str, estado: str | None = None) -> dict[str, Any]:
    registro: dict[str, Any] = {
        "city": {"names": {"en": cidade}},
        "country": {"iso_code": iso, "names": {"en": pais, "pt-BR": pais}},
        "location": {"latitude": -3.7, "longitude": -38.5},
    }
    if estado:
        registro["subdivisions"] = [{"names": {"en": estado}}]
    return registro


class LeitorFalso:
    def __init__(self, registros: dict[str, Any]) -> None:
        self.registros = registros
        self.consultas: list[str] = []

    def get(self, ip: str) -> Any:
        self.consultas.append(ip)
        return self.registros.get(ip)


@pytest.fixture
def base(monkeypatch: pytest.MonkeyPatch) -> LeitorFalso:
    leitor = LeitorFalso(
        {
            "200.1.1.1": _registro("Fortaleza", "Brazil", "BR", "Ceará"),
            "200.1.1.2": _registro("São Paulo", "Brazil", "BR", "São Paulo"),
            "200.1.1.3": _registro("Brasília", "Brazil", "BR", "Federal District"),
            "200.1.1.4": _registro("Cidade Sem Estado", "Brazil", "BR"),
            "85.240.1.1": _registro("Lisboa", "Portugal", "PT", "Lisboa"),
            "8.8.8.8": {"country": {"iso_code": "US", "names": {"en": "United States"}}},
        }
    )
    monkeypatch.setattr(geoip, "_leitor", lambda: leitor)
    return leitor


def test_usr_14_cidade_da_sessao_pela_base_local(base: LeitorFalso) -> None:
    assert geoip.cidade_do_ip("200.1.1.1") == "Fortaleza, CE"
    assert geoip.cidade_do_ip("200.1.1.2") == "São Paulo, SP"
    assert geoip.cidade_do_ip("200.1.1.3") == "Brasília, DF"
    assert geoip.cidade_do_ip("200.1.1.4") == "Cidade Sem Estado"
    assert geoip.cidade_do_ip("85.240.1.1") == "Lisboa, Portugal"


def test_usr_14_base_que_so_sabe_o_pais_ou_nao_acha_fica_sem_cidade(base: LeitorFalso) -> None:
    assert geoip.cidade_do_ip("8.8.8.8") == ""
    assert geoip.cidade_do_ip("9.9.9.9") == ""


def test_usr_14_ip_privado_sem_cidade(base: LeitorFalso) -> None:
    for ip in (
        "10.0.0.5",
        "192.168.1.10",
        "172.30.0.7",
        "127.0.0.1",
        "169.254.1.1",
        "::1",
        "fd00::1",
    ):
        assert geoip.cidade_do_ip(ip) == "", ip
    assert geoip.cidade_do_ip(None) == ""
    assert geoip.cidade_do_ip("nao-e-ip") == ""
    assert base.consultas == []


def test_usr_14_so_o_texto_da_cidade_sai_da_base(base: LeitorFalso) -> None:
    cidade = geoip.cidade_do_ip("200.1.1.1")
    assert "-3.7" not in cidade and "location" not in cidade


def test_usr_14_sem_base_a_sessao_nasce_sem_cidade(tmp_path: Any) -> None:
    with override_settings(GIRO_GEOIP_ARQUIVO=""):
        assert geoip.cidade_do_ip("200.1.1.1") == ""
    with override_settings(GIRO_GEOIP_ARQUIVO=str(tmp_path / "nao-existe.mmdb")):
        assert geoip.cidade_do_ip("200.1.1.1") == ""
    ilegivel = tmp_path / "quebrado.mmdb"
    ilegivel.write_bytes(b"isto nao e uma base")
    with override_settings(GIRO_GEOIP_ARQUIVO=str(ilegivel)):
        assert geoip.cidade_do_ip("200.1.1.1") == ""


def test_usr_14_erro_inesperado_da_base_nao_vira_500(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    class Quebrado:
        def get(self, ip: str) -> Any:
            raise RuntimeError("leitor fechado por outra thread")

    monkeypatch.setattr(geoip, "_leitor", lambda: Quebrado())
    assert geoip.cidade_do_ip("200.1.1.1") == ""
    monkeypatch.setattr(geoip, "_leitor", lambda: LeitorFalso({"200.1.1.1": {"city": 1}}))
    assert geoip.cidade_do_ip("200.1.1.1") == ""
    assert "200.1.1.1" not in caplog.text


def test_usr_14_download_da_base_tem_teto_de_tamanho() -> None:
    import io
    import sys

    sys.path.insert(0, str(Path(geoip.__file__).parents[1] / "scripts"))
    import atualizar_geoip

    saida = io.BytesIO()
    atualizar_geoip.copiar_com_teto(io.BytesIO(b"x" * 10), saida, 10)
    assert len(saida.getvalue()) == 10
    with pytest.raises(SystemExit):
        atualizar_geoip.copiar_com_teto(io.BytesIO(b"x" * 11), io.BytesIO(), 10)


def test_usr_14_geoip_nao_usa_cliente_http(
    monkeypatch: pytest.MonkeyPatch, base: LeitorFalso
) -> None:
    def proibido(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("A busca da cidade não pode abrir conexão de rede.")

    monkeypatch.setattr(urllib.request, "urlopen", proibido)
    monkeypatch.setattr(http.client.HTTPConnection, "request", proibido)
    monkeypatch.setattr(http.client.HTTPSConnection, "request", proibido)
    assert geoip.cidade_do_ip("200.1.1.1") == "Fortaleza, CE"
    fonte = Path(geoip.__file__).read_text(encoding="utf-8")
    assert "requests" not in fonte and "urllib" not in fonte and "socket" not in fonte
