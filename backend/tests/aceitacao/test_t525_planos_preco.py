"""T-525, rodada de planos, PR 1 do backend: o preço vale pela fotografia (`PLT-05`, `PLT-04`; ADR
0047, itens 1 e 2; M-1 e M-2 da Segurança no #836).

O Profissional custa R$ 160,00 (R$ 1.600,00 no anual). Os testes mudam o preço de tabela direto
no banco, como o `PATCH planos/{id}/` do PR 2 vai fazer.
"""

from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
from django.db import IntegrityError, connection, transaction

from apps.auditoria.models import EventoAuditoria
from apps.plataforma import compra, services, tasks
from apps.plataforma.models import Empresa, FaturaAssinatura, PedidoCompra, Plano
from integracoes.pagamentos import falso as pagamentos

from .test_t185_assinatura import MUDANCA, SIMULAR, MotoRapida
from .test_t186b_faturas_cobranca import _completo_com_profissional_agendado, _gerar, _virar
from .test_t435_compra_publica import BASE, _api, _codigo_do_email, _confirmar, _corpo
from .test_t525_l2_empresa import EMPRESAS, _corpo_da_criacao
from .test_t525_l2_empresa import _api as _api_da_equipe


def _novo_preco(nome: str, mensal: int) -> None:
    Plano.objects.filter(nome=nome).update(preco_mensal_centavos=mensal)


@pytest.fixture
def moto(criar_empresa, relogio, relogio_jwt) -> Iterator[MotoRapida]:
    relogio.em("2026-10-07 09:00")
    pagamentos.limpar()
    yield MotoRapida(criar_empresa())
    pagamentos.limpar()


def _pedir(api: Any, capturar: Any, **mudar: Any) -> Any:
    with capturar(execute=True):
        resposta = api.post(f"{BASE}pedidos/", _corpo(**mudar), format="json")
    connection.set_schema_to_public()
    return resposta


# --- Compra pública e criar empresa pelo painel ---


def test_plt_05_preco_novo_nao_muda_o_que_foi_prometido_no_pedido(
    publico, relogio, planos, django_capture_on_commit_callbacks
):
    """O pedido de 07 out guarda R$ 160,00. O Profissional passa a R$ 180,00 antes do código: a
    Moto Rápida nasce com R$ 160,00, e a FAT-0001 também."""
    api = _api()
    pedido = _pedir(api, django_capture_on_commit_callbacks, preco_centavos=16000)
    assert pedido.status_code == 202, pedido.json()
    chave, codigo = pedido.json()["chave"], _codigo_do_email()
    assert PedidoCompra.objects.get(chave=chave).preco_centavos == 16000

    _novo_preco("Profissional", 18000)
    assert _confirmar(api, django_capture_on_commit_callbacks, chave, codigo).status_code == 202
    empresa = Empresa.objects.get(subdominio="motorapida")
    assert empresa.preco_contratado_centavos == 16000
    assert FaturaAssinatura.objects.get(empresa=empresa).valor_centavos == 16000


def test_plt_05_compra_com_preco_velho_409(
    publico, relogio, planos, django_capture_on_commit_callbacks
):
    """A tela mostrou R$ 160,00, e o preço já é R$ 180,00: 409 `preco_mudou` com o preço de agora
    nos dois ciclos, e nenhum pedido. Sem `preco_centavos` (frontend de hoje), vale o de agora."""
    _novo_preco("Profissional", 18000)
    api = _api()
    resposta = _pedir(api, django_capture_on_commit_callbacks, preco_centavos=16000)
    assert resposta.status_code == 409
    assert resposta.json() == {
        "codigo": "preco_mudou",
        "mensagem": (
            "O preço do plano Profissional mudou para R$ 180,00. Confira antes de continuar."
        ),
        "detalhes": {"mensal_centavos": 18000, "anual_centavos": 180000},
    }
    assert not PedidoCompra.objects.exists()

    sem_preco = _pedir(api, django_capture_on_commit_callbacks)
    assert sem_preco.status_code == 202
    assert PedidoCompra.objects.get().preco_centavos == 18000


def test_plt_05_catalogo_da_compra_em_cache_por_60_segundos(publico, relogio, planos):
    resposta = _api().get(f"{BASE}planos/")
    assert resposta["Cache-Control"] == "public, max-age=60"


def test_plt_05_criar_empresa_pelo_painel_confere_o_preco(
    equipe, planos, relogio, relogio_jwt, monkeypatch, django_capture_on_commit_callbacks
):
    """O `POST empresas/` com o preço velho: 409 e nenhum pedido. Com o de agora, o pedido guarda
    o preço do ciclo, e a empresa nasce com ele."""
    relogio.em("2026-10-07 09:00")
    enfileirados: list[int] = []
    monkeypatch.setattr(tasks.plataforma_criar_empresa, "delay", enfileirados.append)
    dono = _api_da_equipe(equipe, "Você")
    _novo_preco("Profissional", 18000)

    def _post(corpo: dict[str, Any]) -> Any:
        with django_capture_on_commit_callbacks(execute=True):
            resposta = dono.post(EMPRESAS, corpo, format="json")
        connection.set_schema_to_public()
        return resposta

    velho = _post(_corpo_da_criacao(planos, ciclo="anual", preco_centavos=160000))
    assert (velho.status_code, velho.json()["codigo"]) == (409, "preco_mudou")
    assert velho.json()["detalhes"] == {"mensal_centavos": 18000, "anual_centavos": 180000}
    assert not PedidoCompra.objects.exists() and not enfileirados

    novo = _post(_corpo_da_criacao(planos, ciclo="anual", preco_centavos=180000))
    assert novo.status_code == 202, novo.content
    pedido = PedidoCompra.objects.get()
    assert (pedido.ciclo, pedido.preco_centavos) == ("anual", 180000)

    _novo_preco("Profissional", 20000)
    assert tasks.plataforma_criar_empresa.run(pedido.pk) == "pronto"
    connection.set_schema_to_public()
    empresa = Empresa.objects.get(subdominio="motoslitoral")
    assert (empresa.ciclo, empresa.preco_contratado_centavos) == ("anual", 180000)


def test_plt_05_preco_gravado_e_o_lido_na_conferencia(
    publico, relogio, planos, monkeypatch, django_capture_on_commit_callbacks
):
    """M-1 (#836): o pedido grava a leitura que foi conferida, nunca o corpo nem uma segunda
    leitura. Aqui o preço muda logo depois da conferência, na mesma transação: o pedido fica com
    o valor conferido. Corpo de tipo errado: 400 `validacao`."""
    api = _api()
    for errado in (True, "160000", 160000.0, -1):
        resposta = _pedir(
            api, django_capture_on_commit_callbacks, ciclo="anual", preco_centavos=errado
        )
        assert resposta.status_code == 400, errado
        assert resposta.json()["campos"]["preco_centavos"] == [compra.PRECO_INVALIDO], errado
    assert not PedidoCompra.objects.exists()

    original = services.conferir_preco_mostrado

    def conferir_e_mudar(plano: Plano, ciclo: str, mostrado: int | None) -> int:
        preco = original(plano, ciclo, mostrado)
        _novo_preco(plano.nome, 99900)
        return preco

    monkeypatch.setattr(services, "conferir_preco_mostrado", conferir_e_mudar)
    resposta = _pedir(api, django_capture_on_commit_callbacks, ciclo="anual", preco_centavos=160000)
    assert resposta.status_code == 202, resposta.json()
    pedido = PedidoCompra.objects.get()
    assert (pedido.ciclo, pedido.preco_centavos) == ("anual", 160000)
    assert Plano.objects.get(nome="Profissional").preco_mensal_centavos == 99900


# --- Mudar plano: simular e confirmar ---


def test_plt_05_preco_novo_nao_muda_o_que_foi_prometido_entre_simular_e_confirmar(
    criar_empresa, relogio, relogio_jwt
):
    """No teste, Essencial para Profissional: a diferença é 0, e só o preço mostra a mudança. O
    simular disse R$ 160,00; o Profissional passa a R$ 180,00: 409 `valor_mudou` com o preço
    novo, nada gravado. Simulando de novo, vale R$ 180,00."""
    relogio.em("2026-10-07 09:00")
    moto = MotoRapida(criar_empresa(plano="Essencial"))
    api = moto.api()
    profissional = Plano.objects.get(nome="Profissional").pk
    simulado = api.post(SIMULAR, {"plano_id": profissional, "ciclo": "mensal"}, format="json")
    assert simulado.json()["preco_novo_centavos"] == 16000

    _novo_preco("Profissional", 18000)
    corpo = {
        "plano_id": profissional,
        "ciclo": "mensal",
        "confirmar_valor_centavos": 0,
        "confirmar_preco_centavos": 16000,
    }
    recusa = api.post(MUDANCA, corpo, format="json")
    assert recusa.status_code == 409
    assert recusa.json() == {
        "codigo": "valor_mudou",
        "mensagem": (
            "O preço do plano Profissional mudou para R$ 180,00. Confira antes de confirmar."
        ),
        "detalhes": {"diferenca_centavos": 0, "preco_novo_centavos": 18000},
    }
    assert moto.recarregar().plano_id == Plano.objects.get(nome="Essencial").pk
    assert moto.fatura("FAT-0001").valor_centavos == 13000

    for errado in (True, "18000", 18000.0):
        invalido = api.post(MUDANCA, {**corpo, "confirmar_preco_centavos": errado}, format="json")
        assert invalido.status_code == 400, errado

    feito = api.post(MUDANCA, {**corpo, "confirmar_preco_centavos": 18000}, format="json")
    assert feito.status_code == 200, feito.json()
    assert moto.recarregar().preco_contratado_centavos == 18000
    assert moto.fatura("FAT-0001").valor_centavos == 18000


def test_plt_05_painel_confere_o_preco_e_agenda_o_ciclo_pelo_preco_mostrado(
    moto, equipe, relogio, django_capture_on_commit_callbacks
):
    """Pela equipe, mensal para anual: o preço velho dá 409; o de agora (R$ 1.600,00) fica em
    `preco_proximo_centavos`, e o ciclo agendado continua nele mesmo se a tabela mudar."""
    dono = _api_da_equipe(equipe, "Você")
    rota = f"{EMPRESAS}{moto.empresa.pk}/mudar-plano/"
    corpo = {
        "plano_id": moto.empresa.plano_id,
        "ciclo": "anual",
        "motivo": "Pedido",
        "confirmar_valor_centavos": 0,
        "confirmar_preco_centavos": 150000,
    }
    recusa = dono.post(rota, corpo, format="json")
    assert (recusa.status_code, recusa.json()["codigo"]) == (409, "valor_mudou")
    assert recusa.json()["detalhes"]["preco_novo_centavos"] == 160000
    assert moto.recarregar().plano_proximo is None

    with django_capture_on_commit_callbacks(execute=True):
        feito = dono.post(rota, {**corpo, "confirmar_preco_centavos": 160000}, format="json")
    connection.set_schema_to_public()
    assert feito.status_code == 200, feito.content
    assert moto.recarregar().preco_proximo_centavos == 160000

    _novo_preco("Profissional", 18000)
    agendado = services.ciclo_agendado(moto.recarregar())
    assert agendado is not None and agendado.valor_centavos == 160000
    assert dono.get(rota).json()["ciclo_agendado"]["texto"] == (
        "Ciclo anual agendado a partir de 22 nov."
    )


# --- Downgrade agendado e a virada (M-2) ---


def test_plt_05_preco_novo_nao_muda_o_que_foi_prometido_no_agendamento(
    moto, relogio, django_capture_on_commit_callbacks
):
    """Completo com o Profissional agendado em 01 nov, por R$ 160,00. O Profissional passa a
    R$ 180,00: a FAT-0002 de 22 nov sai por R$ 160,00, e a virada grava R$ 160,00."""
    _completo_com_profissional_agendado(moto, relogio)
    assert moto.recarregar().preco_proximo_centavos == 16000
    _novo_preco("Profissional", 18000)

    proxima = services.proxima_mensalidade(moto.recarregar())
    assert proxima is not None and proxima.valor_centavos == 16000
    assert _gerar(relogio, "2026-11-17", django_capture_on_commit_callbacks).faturas == 1
    assert moto.fatura("FAT-0002").valor_centavos == 16000

    assert _virar(relogio, "2026-11-22").mudancas_de_plano == 1
    empresa = moto.recarregar()
    assert (empresa.plano.nome, empresa.preco_contratado_centavos) == ("Profissional", 16000)
    assert (empresa.plano_proximo, empresa.preco_proximo_centavos) == (None, None)


def test_plt_05_virada_usa_preco_proximo_e_confere_a_fatura(
    moto, relogio, planos, django_capture_on_commit_callbacks
):
    """M-2 (#836): a fatura da virada com outro valor que o agendado não aplica a mudança, e a
    auditoria registra uma vez por fatura. A `CheckConstraint` recusa o agendamento sem preço, e
    desfazer limpa os dois."""
    _completo_com_profissional_agendado(moto, relogio)
    assert _gerar(relogio, "2026-11-17", django_capture_on_commit_callbacks).faturas == 1
    FaturaAssinatura._base_manager.filter(empresa=moto.empresa, codigo="FAT-0002").update(
        valor_centavos=17000
    )

    assert _virar(relogio, "2026-11-22").mudancas_de_plano == 0
    assert _virar(relogio, "2026-11-23").mudancas_de_plano == 0
    empresa = moto.recarregar()
    assert (empresa.plano.nome, empresa.preco_contratado_centavos) == ("Completo", 89900)
    assert empresa.preco_proximo_centavos == 16000
    (evento,) = EventoAuditoria.objects.filter(acao="empresa.mudar_plano_divergente")
    assert (evento.ator_tipo, evento.regra) == ("sistema", "PLT-04")
    assert evento.antes == {"preco_proximo_centavos": 16000}
    assert evento.depois == {"fatura": "FAT-0002", "valor_centavos": 17000}

    with pytest.raises(IntegrityError), transaction.atomic():
        Empresa._base_manager.filter(pk=moto.empresa.pk).update(preco_proximo_centavos=None)
    with pytest.raises(IntegrityError), transaction.atomic():
        Empresa._base_manager.filter(pk=moto.empresa.pk).update(plano_proximo=None)


def test_plt_05_desfazer_o_downgrade_limpa_o_preco(moto, relogio):
    _completo_com_profissional_agendado(moto, relogio)
    assert moto.api().delete(MUDANCA).status_code == 200
    empresa = moto.recarregar()
    assert (empresa.plano_proximo, empresa.preco_proximo_centavos) == (None, None)
    assert moto.fatura("FAT-0001").vencimento == date(2026, 10, 22)
