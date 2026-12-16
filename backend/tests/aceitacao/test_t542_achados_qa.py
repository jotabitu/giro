"""T-542 · Achados da conferência do QA (docs/qa/conferencia-T-542.md, PR 915).

- D1 (IMP-15): as canceladas tomavam as 20 vagas de "Importações anteriores" e a tela não
  achava a importação aberta.
- D2: a auditoria da importação saía com texto de programador ("Importacao: enviar") e o
  detalhe do "Completar" mostrava `cnh_hash`.
- D3 (IMP-15): o desfazer só de cadastros completados dizia "Desfeita: 0 saíram.".
"""

from typing import Any

import pytest

from apps.auditoria import textos as textos_da_auditoria
from apps.auditoria.models import EventoAuditoria
from apps.importacao.selectors import frase_do_desfazer

from .test_t012_filiais import MotoRapida
from .test_t027_importacao import _rodando
from .test_t542_importacao import (
    CABECALHO_CLIENTES,
    COLUNAS_LOTE,
    URL,
    _csv,
    _desfazer,
    _enviar,
    _importacao,
    _importar,
    _indicacoes_enviada,
    _ja_clientes,
    _lote,
    _lote_enviado,
    cpf,
)


@pytest.fixture
def moto(empresa_a, planos, relogio_jwt) -> MotoRapida:
    moto = MotoRapida(empresa_a, planos["Profissional"])
    moto.filial = moto.centro()
    return moto


def _lista(api, tipo: str) -> list[dict[str, Any]]:
    resposta = api.get(f"{URL}?tipo={tipo}")
    assert resposta.status_code == 200, resposta.json()
    return list(resposta.json()["resultados"])


def test_imp_15_canceladas_nao_tomam_as_vagas_das_anteriores(
    moto, django_capture_on_commit_callbacks
):
    capturar = django_capture_on_commit_callbacks
    api = moto.api()
    importada = _lote_enviado(moto, capturar)
    _importar(api, capturar, importada)
    aberta = _enviar(api, capturar, _csv(COLUNAS_LOTE, _lote()[:2]), "aberta.csv", "veiculos")
    # Cada "Trocar" cria uma cancelada, mais nova que as duas de cima.
    for n in range(21):
        trocada = _enviar(api, capturar, _csv(COLUNAS_LOTE, _lote()[:1]), f"{n}.csv", "veiculos")
        resposta = _rodando(capturar, api.post, f"{URL}{trocada}/cancelar/", {}, format="json")
        assert resposta.status_code == 200, resposta.json()

    lista = _lista(api, "veiculos")
    assert [i["id"] for i in lista] == [aberta, importada]  # a aberta na frente, sempre
    assert all(i["status"] != "cancelada" for i in lista)
    assert lista[1]["contagens"]["importadas"] == 22


def test_imp_15_frase_do_desfazer():
    def frase(tipo: str, sairam: int, ficaram: int, completados: int, msg: str | None) -> str:
        resultado = {
            "sairam": sairam,
            "ficaram": ficaram,
            "completados_desfeitos": completados,
            "mensagem": msg,
        }
        return frase_do_desfazer(tipo, resultado)

    ficou = "1 veículo ficou porque já tem locação."
    assert frase("veiculos", 21, 1, 0, ficou) == f"21 veículos saíram. {ficou}"
    assert frase("veiculos", 1, 0, 0, None) == "1 veículo saiu."
    assert frase("clientes", 0, 0, 3, None) == "3 cadastros voltaram ao que eram."
    assert frase("clientes", 0, 0, 1, None) == "1 cadastro voltou ao que era."
    assert (
        frase("clientes", 50, 0, 3, None)
        == "50 clientes saíram e 3 cadastros voltaram ao que eram."
    )
    assert frase("clientes", 0, 0, 0, None) == "Nenhum cliente saiu."


def _so_ja_cadastrados() -> bytes:
    """Três linhas, todas de quem já é cliente: o CEP completa o endereço de quem não tem, e a
    CNH, a de quem está sem CNH."""
    linhas = [
        [
            f"Já Cliente {n}",
            cpf(900000001 + n),
            f"(85) 98877-000{n}",
            "",
            "",
            "04512345678",
            "A",
            "15/02/2030",
            "60115-000",
            "",
        ]
        for n in range(3)
    ]
    return _csv(CABECALHO_CLIENTES, linhas)


def test_imp_15_desfeita_so_de_completados_diz_o_que_voltou(
    moto, django_capture_on_commit_callbacks
):
    capturar = django_capture_on_commit_callbacks
    api = moto.api()
    _ja_clientes()
    imp = _enviar(api, capturar, _so_ja_cadastrados(), "completar.csv", "clientes")
    _importar(api, capturar, imp)
    assert _desfazer(api, capturar, imp).status_code == 202
    desfeita = _importacao(api, imp)["desfeita"]
    completados = desfeita["completados_desfeitos"]
    assert (desfeita["sairam"], completados > 1) == (0, True)
    assert desfeita["frase"] == f"{completados} cadastros voltaram ao que eram."
    anteriores = _lista(api, "clientes")
    assert anteriores[0]["desfeita"]["frase"] == desfeita["frase"]

    # D2: o detalhe do "Completar" na Auditoria não mostra a chave interna `cnh_hash`.
    evento = EventoAuditoria.objects.filter(
        acao="cliente.editar", motivo="Importação de planilha"
    ).first()
    assert evento is not None and "cnh_hash" in evento.depois  # gravado como sempre (AUD-01)
    detalhe = api.get(f"/api/auditoria/eventos/{evento.pk}/")
    assert detalhe.status_code == 200, detalhe.json()
    chaves = set(detalhe.json()["antes"]) | set(detalhe.json()["depois"])
    assert not [c for c in chaves if c.endswith("_hash")]
    assert detalhe.json()["depois"]["cnh_numero"] == {"alterado": True}


def test_imp_15_auditoria_da_importacao_em_portugues(moto, django_capture_on_commit_callbacks):
    capturar = django_capture_on_commit_callbacks
    api = moto.api()
    imp = _lote_enviado(moto, capturar)
    _importar(api, capturar, imp)
    assert _desfazer(api, capturar, imp).status_code == 202
    trocada = _enviar(api, capturar, _csv(COLUNAS_LOTE, _lote()[:1]), "t.csv", "veiculos")
    _rodando(capturar, api.post, f"{URL}{trocada}/cancelar/", {}, format="json")

    textos: dict[str, tuple[str, str]] = {}
    for evento in EventoAuditoria.objects.filter(acao__startswith="importacao.").order_by("id"):
        texto = textos_da_auditoria.texto(evento, {})
        textos.setdefault(evento.acao, (texto.resumo, texto.detalhe))
    assert textos == {
        "importacao.enviar": ("Enviou uma planilha de veículos", ""),
        "importacao.validar": ("Conferiu a planilha de veículos", "22 prontas, 2 com erro"),
        "importacao.importar": ("Começou a importar a planilha de veículos", ""),
        "importacao.concluir": ("Importou 22 veículos", ""),
        "importacao.pedir_desfazer": ("Pediu para desfazer a importação de veículos", ""),
        "importacao.desfazer": ("Desfez a importação de veículos", "22 veículos saíram."),
        "importacao.cancelar": ("Descartou a planilha de veículos", "Nada foi importado."),
    }
    # Pela API, como a tela de Auditoria lê.
    resposta = api.get("/api/auditoria/eventos/?busca=importa")
    assert resposta.status_code == 200, resposta.json()
    resumos = [e["resumo"] for e in resposta.json()["resultados"]]
    assert {"Enviou uma planilha de veículos", "Desfez a importação de veículos"} <= set(resumos)
    assert not [r for r in resumos if "Importacao" in r or "o importacao" in r]


# --- "Todas" sem as linhas excluídas (IMP-11, CA-542-09d, PR 918) ---


def _excluir(api, capturar, imp: int, numero: int) -> None:
    resposta = _rodando(
        capturar, api.post, f"{URL}{imp}/linhas/{numero}/ignorar/", {}, format="json"
    )
    assert resposta.status_code == 200, resposta.json()


def test_imp_11_todas_sem_a_linha_excluida(moto, django_capture_on_commit_callbacks):
    capturar = django_capture_on_commit_callbacks
    api = moto.api()
    imp = _lote_enviado(moto, capturar)
    _excluir(api, capturar, imp, 19)  # "chassi já é da QXA-4B21"
    contagens = _importacao(api, imp)["contagens"]
    assert (contagens["linhas"], contagens["prontas"], contagens["com_erro"]) == (23, 22, 1)
    assert contagens["ignoradas"] == 1


def test_imp_11_todas_sem_o_ja_cadastrado_excluido(moto, django_capture_on_commit_callbacks):
    capturar = django_capture_on_commit_callbacks
    api = moto.api()
    imp, _ = _indicacoes_enviada(moto, capturar)
    _excluir(api, capturar, imp, 45)  # "já é cliente"
    contagens = _importacao(api, imp)["contagens"]
    assert (contagens["linhas"], contagens["ja_cadastrados"], contagens["ignoradas"]) == (57, 2, 1)


# --- 2ª rodada do QA: N1, o "Excluir" do desfazer em português (IMP-15, CLI-13, VEI-22) ---


def _textos(acao: str) -> set[tuple[str, str]]:
    return {
        (t.resumo, t.detalhe)
        for t in (
            textos_da_auditoria.texto(e, {}) for e in EventoAuditoria.objects.filter(acao=acao)
        )
    }


def test_imp_15_cli_13_desfazer_clientes_exclui_com_frase(moto, django_capture_on_commit_callbacks):
    capturar = django_capture_on_commit_callbacks
    api = moto.api()
    imp, _ = _indicacoes_enviada(moto, capturar)
    _importar(api, capturar, imp)
    assert _desfazer(api, capturar, imp).status_code == 202
    assert _textos("cliente.excluir") == {("Excluiu o cliente", "Importação desfeita")}


def test_imp_15_vei_22_desfazer_veiculos_exclui_com_o_motivo(
    moto, django_capture_on_commit_callbacks
):
    capturar = django_capture_on_commit_callbacks
    api = moto.api()
    imp = _lote_enviado(moto, capturar)
    _importar(api, capturar, imp)
    assert _desfazer(api, capturar, imp).status_code == 202
    textos = _textos("veiculo.excluir")
    assert len(textos) == 22
    assert {detalhe for _, detalhe in textos} == {"Importação desfeita"}
    assert ("Excluiu o veículo TBF-0000", "Importação desfeita") in textos
