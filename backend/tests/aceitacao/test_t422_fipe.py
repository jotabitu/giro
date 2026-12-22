"""T-422 · Referência FIPE automática (ADR 0038; `VEN-01`, `VEI-08`, `VEI-13`).

Moto Rápida em 07 out 2026, com o provedor FIPE falso (nenhum teste chama a Parallelum). O
catálogo é trocado por linhas fictícias com os ids da Parallelum; o SAK-1D39 vira uma Honda CG
160 Fan 2023 flex. O provedor falso responde outubro de 2026 (referência 338) como o mês mais novo.
"""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from django.test import override_settings
from django_tenants.utils import schema_context

from apps.auditoria.models import EventoAuditoria
from apps.plataforma.models import PrecoFipe, RodadaFipe
from apps.veiculos import catalogo
from apps.veiculos.catalogo import Modelo
from apps.veiculos.fipe import bloco_referencia_fipe
from apps.veiculos.models import Veiculo
from apps.veiculos.rotina_fipe import rodada_do_dia
from comum.sentry import limpar_rastro
from integracoes import fipe
from integracoes.fipe import ErroDoProvedor, LimiteDaApi, cache_publico
from integracoes.fipe.falso import FipeFalsa, codigo_do_modelo, valor_ficticio

from .test_t015_locacoes import Cenario
from .test_t015_locacoes import cenario as cenario

VEICULOS = "/api/veiculos/"
OUTUBRO = date(2026, 10, 1)
FLEXONE = Modelo("Honda", "CG 160 FAN ESDi FLEXONE", "moto", 80, 7329)
FAN_FLEX = Modelo("Honda", "CG 160 FAN Flex", "moto", 80, 7330)
POP = Modelo("Honda", "Pop 110i", "moto")  # da lista própria, sem ids


class Contadora(FipeFalsa):
    """O falso, contando os pedidos e com falhas programadas."""

    def __init__(self, falhar: dict[str, Exception] | None = None) -> None:
        super().__init__()
        self.pedidos: list[str] = []
        self.falhar = falhar or {}

    def _contar(self, nome: str) -> None:
        self.pedidos.append(nome)
        if nome in self.falhar:
            raise self.falhar.pop(nome)

    def referencias(self) -> Any:
        self._contar("referencias")
        return super().referencias()

    def anos_do_modelo(self, *args: Any) -> Any:
        self._contar("anos")
        return super().anos_do_modelo(*args)

    def preco_do_modelo(self, *args: Any) -> Any:
        self._contar("preco")
        return super().preco_do_modelo(*args)


@pytest.fixture
def com_catalogo(monkeypatch: pytest.MonkeyPatch) -> list[Modelo]:
    linhas = [FLEXONE, POP]
    monkeypatch.setattr(catalogo, "modelos", lambda: tuple(linhas))
    return linhas


def _cg(veiculo: Veiculo, **campos: Any) -> Veiculo:
    padrao = {
        "marca": "Honda",
        "modelo": "CG 160 Fan",
        "ano_modelo": 2023,
        "ano_fabricacao": 2023,
        "combustivel": "flex",
        "tipo_veiculo": "moto",
    }
    Veiculo.objects.filter(pk=veiculo.pk).update(**{**padrao, **campos})
    return Veiculo.objects.get(pk=veiculo.pk)


def _rodar(provedor: FipeFalsa | None = None) -> dict[str, Any]:
    return rodada_do_dia(provedor or Contadora(), esperar=lambda _: None)


def _ficha(cenario: Cenario, veiculo: Veiculo, quem: str = "Mariana") -> dict[str, Any]:
    resposta = cenario.moto.api(quem).get(f"{VEICULOS}{veiculo.pk}/")
    assert resposta.status_code == 200, resposta.json()
    return resposta.json()


def test_ven_01_uma_versao_casada_recebe_o_preco_com_o_mes(
    cenario: Cenario, com_catalogo: list[Modelo]
) -> None:
    sak = _cg(cenario.sak)
    assert _ficha(cenario, sak)["referencia_fipe"]["situacao"] == "sem_versao"
    _rodar()
    sak.refresh_from_db()
    codigo = codigo_do_modelo(80, 7329)
    valor = valor_ficticio(codigo, "2023-5", fipe.Referencia("338", OUTUBRO))
    assert (sak.fipe_situacao, sak.fipe_codigo, sak.fipe_ano_codigo) == ("ok", codigo, "2023-5")
    assert (sak.referencia_fipe_centavos, sak.referencia_fipe_origem) == (valor, "fipe")
    bloco = _ficha(cenario, sak)["referencia_fipe"]
    assert bloco["rotulo"] == "Referência FIPE · outubro de 2026"
    assert (bloco["mes"], bloco["valor_centavos"], bloco["aviso"]) == ("2026-10", valor, None)
    assert bloco["versao"] == "CG 160 FAN ESDi FLEXONE"
    assert bloco["ano"] == "2023 Flex"
    # O vistoriador recebe o bloco sem o valor (USR-09).
    assert "valor_centavos" not in _ficha(cenario, sak, "João")["referencia_fipe"]
    # Auditoria: um evento de lote, do Sistema.
    lote = EventoAuditoria.objects.filter(acao="veiculo.referencia_fipe_rotina").last()
    assert lote is not None
    assert any(v["placa"] == "SAK-1D39" for v in lote.depois["veiculos"])


def test_ven_01_varias_versoes_pedem_a_escolha(
    cenario: Cenario, com_catalogo: list[Modelo]
) -> None:
    com_catalogo.append(FAN_FLEX)
    sak = _cg(cenario.sak)
    _rodar()
    sak.refresh_from_db()
    assert sak.fipe_situacao == "escolher_versao"
    assert sak.referencia_fipe_centavos is None
    bloco = _ficha(cenario, sak)["referencia_fipe"]
    assert bloco["aviso"] == "Escolha a versão FIPE para ver a referência."
    assert [v["modelo_id"] for v in bloco["versoes"]] == [7329, 7330]
    assert _ficha(cenario, sak, "Bruna")["referencia_fipe"]["aviso"] == (
        "Falta escolher a versão FIPE. O gerente ou o administrador escolhe."
    )
    # A escolha pela ficha: aguardando, e a próxima rodada traz o preço.
    resposta = cenario.moto.api("Rodrigo").post(
        f"{VEICULOS}{sak.pk}/fipe/", {"marca_id": 80, "modelo_id": 7330}, format="json"
    )
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json()["referencia_fipe"]["situacao"] == "aguardando"
    assert resposta.json()["referencia_fipe"]["aviso"] == (
        "A referência FIPE chega na próxima atualização, feita de madrugada."
    )
    assert EventoAuditoria.objects.filter(acao="veiculo.editar", objeto_id=str(sak.pk)).exists()
    _rodar()
    sak.refresh_from_db()
    assert (sak.fipe_situacao, sak.fipe_codigo) == ("ok", codigo_do_modelo(80, 7330))


def test_ven_01_nenhuma_versao_fica_nao_encontrada(
    cenario: Cenario, com_catalogo: list[Modelo]
) -> None:
    sak = _cg(cenario.sak, modelo="Titan 150")
    _rodar()
    assert _ficha(cenario, sak)["referencia_fipe"]["aviso"] == (
        "Versão FIPE não encontrada. Escolha a versão ou digite o código."
    )


def test_ven_01_um_pedido_por_codigo_e_ano_repetido(
    cenario: Cenario, com_catalogo: list[Modelo]
) -> None:
    outros = list(Veiculo.objects.exclude(pk=cenario.sak.pk)[:3])
    for veiculo in [cenario.sak, *outros]:
        _cg(veiculo)
    provedor = Contadora()
    _rodar(provedor)
    assert provedor.pedidos.count("anos") == 1
    assert provedor.pedidos.count("preco") == 1
    pks = [v.pk for v in [cenario.sak, *outros]]
    assert Veiculo.objects.filter(pk__in=pks, fipe_situacao="ok").count() == 4
    # Rodada concluída: no dia seguinte, só o pedido das referências.
    _rodar(provedor)
    assert provedor.pedidos[-1] == "referencias"
    assert RodadaFipe.objects.get(referencia_codigo="338").concluida_em is not None


def test_ven_01_parada_no_429_e_retomada_no_dia_seguinte(
    cenario: Cenario, com_catalogo: list[Modelo], relogio: Any
) -> None:
    sak = _cg(cenario.sak)
    provedor = Contadora({"preco": LimiteDaApi(3600)})
    assert _rodar(provedor)["situacao"] == "429"
    rodada = RodadaFipe.objects.get(referencia_codigo="338")
    assert rodada.parada_ate is not None and rodada.ultimo_erro == "HTTPError 429"
    assert _rodar(provedor)["situacao"] == "parada"
    relogio.em("2026-10-08 04:30")
    _rodar(provedor)
    sak.refresh_from_db()
    assert sak.fipe_situacao == "ok"


@override_settings(GIRO_FIPE_PEDIDOS_POR_DIA=2)
def test_ven_01_orcamento_do_dia(cenario: Cenario, com_catalogo: list[Modelo]) -> None:
    _cg(cenario.sak)
    assert _rodar()["situacao"] == "orcamento"
    assert RodadaFipe.objects.get(referencia_codigo="338").pedidos_no_dia == 2


def _avisos_da_rodada(caplog: pytest.LogCaptureFixture) -> int:
    return sum("não foi concluída" in r.getMessage() for r in caplog.records)


def test_ven_01_modelo_sem_preco_nao_volta_a_fila(
    cenario: Cenario, com_catalogo: list[Modelo], relogio: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """Revisão do Arquiteto no #934: o 404 do preço pelo modelo fica guardado pelos ids, sem
    código; a chave não volta à fila, a rodada conclui e o dia 15 não avisa o Sentry."""
    sak = _cg(cenario.sak)
    provedor = Contadora({"preco": fipe.NaoEncontrado("HTTPError 404")})
    assert _rodar(provedor)["situacao"] == "concluida"
    falta = PrecoFipe.objects.get(marca_id=80, modelo_id=7329, ano_codigo="2023-5")
    assert (falta.codigo_fipe, falta.valor_centavos, falta.referencia_codigo) == ("", None, "338")
    sak.refresh_from_db()
    assert sak.fipe_situacao == "nao_encontrado"
    relogio.em("2026-10-20 04:30")
    assert _rodar(provedor)["situacao"] == "concluida"
    assert provedor.pedidos.count("preco") == 1  # não pediu de novo
    assert _avisos_da_rodada(caplog) == 0


@override_settings(GIRO_FIPE_PEDIDOS_POR_DIA=2)
def test_ven_01_aviso_do_dia_15_so_para_a_rodada_aberta(
    cenario: Cenario, com_catalogo: list[Modelo], relogio: Any, caplog: pytest.LogCaptureFixture
) -> None:
    _cg(cenario.sak)
    relogio.em("2026-10-16 04:30")
    assert _rodar()["situacao"] == "orcamento"
    assert _avisos_da_rodada(caplog) == 1
    _rodar()  # mesmo dia: o aviso é um só
    assert _avisos_da_rodada(caplog) == 1


@override_settings(GIRO_FIPE_PEDIDOS_POR_DIA=2)
def test_ven_01_orcamento_do_dia_soma_a_rodada_do_mes_anterior(
    cenario: Cenario, com_catalogo: list[Modelo], relogio: Any
) -> None:
    """Na virada do mês, a rodada nova começa do zero, mas o orçamento é do dia."""
    _cg(cenario.sak)
    relogio.em("2026-10-07 04:30")
    with schema_context("public"):
        RodadaFipe.objects.create(
            referencia_codigo="337",
            referencia_mes=date(2026, 9, 1),
            aberta_em=datetime(2026, 10, 7, 7, 0, tzinfo=UTC),
            dia_dos_pedidos=date(2026, 10, 7),
            pedidos_no_dia=2,
        )
    assert _rodar() == {"situacao": "orcamento", "pedidos": 0}


def test_ven_01_ultimo_valor_quando_a_api_cai(
    cenario: Cenario, com_catalogo: list[Modelo], relogio: Any
) -> None:
    sak = _cg(cenario.sak)
    _rodar()
    sak.refresh_from_db()
    valor = sak.referencia_fipe_centavos
    relogio.em("2026-12-10 04:30")
    assert _rodar(Contadora({"referencias": ErroDoProvedor("HTTPError 503")}))["situacao"] == (
        "fora_do_ar"
    )
    sak.refresh_from_db()  # o token da API venceu com o relógio; o bloco pela função
    bloco = bloco_referencia_fipe(sak, True, date(2026, 12, 10))
    assert (bloco["valor_centavos"], bloco["mes"], bloco["situacao"]) == (valor, "2026-10", "ok")
    assert bloco["aviso"] == "Esta referência é de outubro de 2026 e não foi atualizada."


def test_ven_01_referencia_digitada_antes_fica_informada_a_mao(
    cenario: Cenario, com_catalogo: list[Modelo]
) -> None:
    sak = _cg(cenario.sak, referencia_fipe_centavos=1450000, referencia_fipe_origem="manual")
    bloco = _ficha(cenario, sak)["referencia_fipe"]
    assert (bloco["rotulo"], bloco["origem"], bloco["mes"]) == (
        "Referência FIPE · informada à mão",
        "manual",
        None,
    )
    _rodar()
    assert _ficha(cenario, sak)["referencia_fipe"]["origem"] == "fipe"


def test_vei_08_codigo_fipe_fora_do_formato_recusado(cenario: Cenario) -> None:
    api = cenario.moto.api("Mariana")
    resposta = api.patch(
        f"{VEICULOS}{cenario.sak.pk}/", {"fipe": {"codigo_fipe": "../811134"}}, format="json"
    )
    assert resposta.status_code == 400
    assert resposta.json()["campos"] == {
        "fipe.codigo_fipe": ["Digite o código FIPE no formato 811134-0."]
    }
    resposta = api.patch(
        f"{VEICULOS}{cenario.sak.pk}/", {"fipe": {"marca_id": 1, "modelo_id": 2}}, format="json"
    )
    assert resposta.json()["campos"] == {"fipe": ["Escolha uma versão da lista FIPE."]}
    # O cliente recusa, sem pedido, o que não está no formato (M-01).
    with pytest.raises(ErroDoProvedor):
        FipeFalsa().anos_do_codigo("moto", "../1")
    with pytest.raises(ErroDoProvedor):
        FipeFalsa().anos_do_codigo("caminhao", "811134-0")


def test_vei_08_codigo_digitado_e_situacao_so_pelo_servidor(cenario: Cenario) -> None:
    api = cenario.moto.api("Mariana")
    resposta = api.patch(
        f"{VEICULOS}{cenario.sak.pk}/",
        {"fipe": {"codigo_fipe": "811134-0"}, "fipe_situacao": "ok"},
        format="json",
    )
    assert resposta.status_code == 200, resposta.json()
    bloco = resposta.json()["referencia_fipe"]
    assert (bloco["situacao"], bloco["codigo_fipe"]) == ("aguardando", "811134-0")
    # Mudar o modelo sem mandar `fipe` limpa a versão.
    resposta = api.patch(f"{VEICULOS}{cenario.sak.pk}/", {"modelo": "Titan 160"}, format="json")
    assert resposta.json()["referencia_fipe"]["situacao"] == "sem_versao"
    # O vendedor não escolhe a versão.
    proibido = cenario.moto.api("Bruna").post(
        f"{VEICULOS}{cenario.sak.pk}/fipe/", {"codigo_fipe": "811134-0"}, format="json"
    )
    assert proibido.status_code == 403
    assert _ficha(cenario, cenario.sak, "Bruna")["acoes"]["escolher_versao_fipe"] is False


def test_vei_08_catalogo_traz_os_ids(cenario: Cenario, com_catalogo: list[Modelo]) -> None:
    resposta = cenario.moto.api("Mariana").get(f"{VEICULOS}modelos/?busca=cg 160")
    assert resposta.json()["resultados"] == [
        {
            "marca": "Honda",
            "modelo": "CG 160 FAN ESDi FLEXONE",
            "tipo": "moto",
            "marca_id": 80,
            "modelo_id": 7329,
        }
    ]


def test_vei_08_cota_da_placa_e_unica_entre_empresas(empresa_a: Any, empresa_b: Any) -> None:
    with schema_context(empresa_a.schema_name):
        cache_publico.marcar_cota_da_placa_acabou(60)
    with schema_context(empresa_b.schema_name):
        assert cache_publico.cota_da_placa_acabou()
    with schema_context(empresa_b.schema_name):
        assert cache_publico.add(cache_publico.TRAVA_DA_ROTINA, 1, 60)
    with schema_context(empresa_a.schema_name):
        assert not cache_publico.add(cache_publico.TRAVA_DA_ROTINA, 1, 60)


def test_vei_08_consulta_por_placa(cenario: Cenario) -> None:
    api = cenario.moto.api("Mariana")
    assert api.get(f"{VEICULOS}consulta-placa/").json() == {"ativa": False}
    desligada = api.post(f"{VEICULOS}consulta-placa/", {"placa": "QXA-4B21"}, format="json")
    assert desligada.json()["disponivel"] is False
    with override_settings(GIRO_FIPE_PLACA_ATIVA=True):
        corpo = api.post(f"{VEICULOS}consulta-placa/", {"placa": "QXA4B21"}, format="json").json()
        assert corpo["disponivel"] is True
        assert corpo["versoes"][0]["codigo_fipe"] == "811134-0"
        assert "chassi" not in corpo
        api.post(f"{VEICULOS}consulta-placa/", {"placa": "QXA4B21"}, format="json")
        api.post(f"{VEICULOS}consulta-placa/", {"placa": "QXA4B21"}, format="json")
        # O limite de 3 por dia da empresa: a mesma resposta, sem o motivo.
        quarta = api.post(f"{VEICULOS}consulta-placa/", {"placa": "QXA4B21"}, format="json")
        assert quarta.json() == {
            "disponivel": False,
            "mensagem": "A busca pela placa não está disponível agora. Preencha pelo CRLV-e ou "
            "escolha a versão na lista FIPE.",
        }
        assert api.get(f"{VEICULOS}consulta-placa/").json() == {"ativa": True, "restantes_hoje": 0}
        ruim = api.post(f"{VEICULOS}consulta-placa/", {"placa": "12345"}, format="json")
        assert ruim.status_code == 400
        vendedor = cenario.moto.api("Bruna")
        assert vendedor.post(f"{VEICULOS}consulta-placa/", {"placa": "QXA4B21"}).status_code == 403


def test_sentry_breadcrumb_sem_placa() -> None:
    rastro = {
        "category": "httplib",
        "data": {"url": "https://fipe.parallelum.com.br/api/v2/plates/QXA4B21", "http.query": ""},
    }
    limpo = limpar_rastro(rastro, {})
    assert "QXA4B21" not in str(limpo)
    assert limpo["data"]["url"] == "https://fipe.parallelum.com.br/[Filtrado]"


def test_ven_01_resposta_da_fipe_validada() -> None:
    assert fipe.preco_em_centavos("R$ 13.023,00") == 1302300
    for ruim in ("13023.00", "R$ 0,00", "R$ 13.023,0", "R$ 99.999.999,00", 13023):
        with pytest.raises(ErroDoProvedor):
            fipe.preco_em_centavos(ruim)
    assert fipe.mes_da_referencia("outubro de 2026") == OUTUBRO
    assert fipe.mes_da_referencia("outubro/2026") == OUTUBRO
    referencia = fipe.Referencia("338", OUTUBRO)
    resposta = {
        "price": "R$ 13.023,00",
        "model": "CG 160 FAN ESDi FLEXONE",
        "modelYear": 2017,
        "fuel": "Flex",
        "codeFipe": "811134-0",
        "referenceMonth": "setembro de 2026",
    }
    with pytest.raises(ErroDoProvedor):  # mês diferente do pedido
        fipe.preco_da_resposta(resposta, "811134-0", referencia)
    with pytest.raises(ErroDoProvedor):  # código diferente do pedido
        fipe.preco_da_resposta(
            {**resposta, "referenceMonth": "outubro/2026"}, "811135-0", referencia
        )
    with pytest.raises(ErroDoProvedor):  # caractere de controle
        fipe.texto("CG\x00160", 120, "model")
    assert fipe.inteiro_do_cabecalho("-5", 86400) is None
    assert fipe.inteiro_do_cabecalho("abc", 86400) is None
    assert PrecoFipe.__name__ == "PrecoFipe"
