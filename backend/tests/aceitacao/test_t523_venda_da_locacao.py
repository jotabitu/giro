"""T-523 · A locação com intenção de compra é uma venda (`VEN-29`) e a chave dela (`LOC-18`).

Critérios em `docs/qa/criterios/T-523.md` (CA-523-01 a 17). Cenário da T-420: a Moto Rápida,
Filial Centro, em 10 nov 2026; a Mariana liga a locação com compra do SAK-1D39 (mensal, 24
parcelas de R$ 1.190,00, caução R$ 300,00) com o valor de venda R$ 15.900,00 (o da TBC-5H21 do
caso de teste) e publica o modelo; a Bruna cria e confirma a locação do Lucas, que é retirada no
mesmo dia. A venda nasce na retirada, em novembro.
"""

import importlib
from datetime import date
from typing import Any

import pytest
from django.apps import apps as registro
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor

from apps.auditoria.models import EventoAuditoria
from apps.empresas import selectors as empresas_selectors
from apps.empresas import services as empresas_services
from apps.financeiro.models import Comissao, ContaReceber
from apps.locacoes import selectors as locacoes_selectors
from apps.locacoes import services as locacoes_services
from apps.locacoes.models import Locacao
from apps.veiculos.models import PlanoVeiculo, Veiculo
from apps.vendas import resumo, selectors, services
from apps.vendas.models import Venda
from comum import relogio
from comum.erros import Conflito

from .test_t014_clientes import _suporte
from .test_t015_locacoes import LISTA, Cenario
from .test_t015_locacoes import cenario as cenario
from .test_t181_configuracoes import moto_rapida as moto_rapida
from .test_t420_locacao_com_compra import (
    _compra,
    _confirmada,
    _corpo,
    _criar_plano,
    _em,
    _pagar,
    _retirada,
    nova_locacao_de_agora,
)
from .test_t420_locacao_com_compra import compra as compra

VALOR_DE_VENDA = 1590000  # R$ 15.900,00 (VEI-13, o da TBC-5H21)
VENDAS = "/api/vendas/"
REGRAS = "/api/regras-de-negocio/"
SEGUE = "Esta venda segue a locação {}. Mude pela locação."
DESLIGADA = "A locação com intenção de compra está desligada em Configurações › Regras de negócio."
NOVEMBRO = date(2026, 11, 1)


@pytest.fixture
def plano(compra: Cenario) -> dict[str, Any]:
    criado = _criar_plano(compra)
    Veiculo.objects.filter(pk=compra.sak.pk).update(valor_venda_centavos=VALOR_DE_VENDA)
    return criado


@pytest.fixture
def ativa(compra: Cenario, plano: dict[str, Any]) -> Locacao:
    return _retirada(_confirmada(compra, plano["id"]))


def _venda(locacao: Locacao) -> Venda:
    return Venda.objects.select_related("filial", "locacao").get(locacao_id=locacao.pk)


def _filiais(cenario: Cenario) -> list[int]:
    return [cenario.sak.filial_id]


# --- VEN-29: a retirada cria a venda (CA-523-02 a 04) ---


def test_ven_29_retirada_cria_a_venda_vendida(compra: Cenario, plano: dict[str, Any]) -> None:
    """CA-523-02: antes da retirada, não há venda; na retirada nasce a venda `vendida`, com a
    data da retirada, cliente, veículo, filial e vendedora da locação, ligada a ela, pelo
    Sistema. Sem contrato de compra e venda nem conta a receber; o veículo segue `alugado`."""
    confirmada = _confirmada(compra, plano["id"])
    assert not Venda.objects.exists()
    locacao = _retirada(confirmada)
    venda = _venda(locacao)
    assert (venda.status, venda.origem, venda.preco_final_centavos) == (
        "vendida",
        "locacao_compra",
        VALOR_DE_VENDA,
    )
    assert venda.vendida_em == locacao.retirada_em
    assert venda.locacao_quitada_em is None
    assert venda.cliente is not None and venda.cliente.nome == "Lucas Ferreira"
    assert (venda.veiculo_id, venda.filial_id) == (locacao.veiculo_id, locacao.filial_id)
    assert venda.vendedor == compra.pessoas["Bruna"]
    assert venda.descricao == f"Locação com compra da {locacao.codigo}"
    assert venda.contrato_id is None
    assert not ContaReceber.objects.filter(origem_tipo="venda").exists()
    assert Veiculo.objects.get(pk=locacao.veiculo_id).status == "alugado"
    evento = EventoAuditoria.objects.get(acao="venda.criar_da_locacao")
    assert (evento.ator_tipo, evento.regra, evento.objeto_id) == ("sistema", "VEN-29", venda.pk)


def test_ven_29_ficha_da_locacao_mostra_a_venda_desde_a_retirada(
    compra: Cenario, plano: dict[str, Any]
) -> None:
    """CA-523-05: a ficha da locação ativa mostra "Venda VEN-x" desde a retirada (`compra.venda`
    no detalhe), sem a transferência pendente nem o botão antes da quitação; o andamento segue o
    das parcelas. Antes da retirada, não há venda."""
    confirmada = _confirmada(compra, plano["id"])
    assert _compra(compra, confirmada, "Rodrigo")["venda"] is None
    ativa = _retirada(confirmada)
    bloco = _compra(compra, ativa, "Rodrigo")
    venda = _venda(ativa)
    assert (bloco["venda"]["id"], bloco["venda"]["codigo"]) == (venda.pk, venda.codigo)
    assert bloco["venda"]["transferencia"] == {
        "feita_em": None,
        "registrada_por": None,
        "pendente": False,
    }
    assert bloco["venda"]["acoes"] == {"registrar_transferencia": False}
    assert bloco["quitada_em"] is None
    assert bloco["andamento"] == "Parcela 1 de 24 · faltam 23 para a transferência"
    assert _compra(compra, ativa, "Bruna")["venda"]["codigo"] == venda.codigo


def test_ven_29_sem_comissao_de_venda(ativa: Locacao) -> None:
    """CA-523-04: nenhuma comissão de venda; a da locação continua (FIN-09)."""
    venda = _venda(ativa)
    assert not Comissao.objects.filter(origem_tipo="venda").exists()
    assert Comissao.objects.filter(origem_tipo="locacao", origem_id=ativa.pk).exists()
    assert selectors.comissoes([venda]).get(venda.pk) is None


def test_ven_29_valor_gravado_na_confirmacao(compra: Cenario, plano: dict[str, Any]) -> None:
    """CA-523-03: mudar o valor de venda do veículo depois da confirmação não muda a venda."""
    confirmada = _confirmada(compra, plano["id"])
    Veiculo.objects.filter(pk=compra.sak.pk).update(valor_venda_centavos=1700000)
    locacao = _retirada(confirmada)
    assert _venda(locacao).preco_final_centavos == VALOR_DE_VENDA


def test_ven_29_cancelada_antes_da_retirada_nunca_tem_venda(
    compra: Cenario, plano: dict[str, Any]
) -> None:
    """CA-523-02: a locação cancelada antes da retirada (LOC-12) não tem venda."""
    confirmada = _confirmada(compra, plano["id"])
    locacoes_services.cancelar(confirmada, compra.pessoas["Rodrigo"], motivo="Desistiu")
    confirmada.refresh_from_db()
    assert confirmada.status == "cancelada"
    assert not Venda.objects.exists()


def test_ven_29_conta_no_mes_da_retirada(compra: Cenario, ativa: Locacao) -> None:
    """CA-523-03 e CA-523-15: conta em vendido, no ticket e na meta do mês da retirada, e em
    Interessados (ponto T-523 · 6, opção A); não entra em "Em negociação"."""
    filiais = _filiais(compra)
    vendidas = resumo.vendidas_do_mes(filiais, NOVEMBRO)
    assert vendidas == {
        "quantidade": 1,
        "soma_centavos": VALOR_DE_VENDA,
        "ticket_centavos": VALOR_DE_VENDA,
    }
    bruna = compra.pessoas["Bruna"].pk
    assert resumo.vendidas_do_mes(filiais, NOVEMBRO, bruna)["soma_centavos"] == VALOR_DE_VENDA
    funil = resumo.funil(filiais, NOVEMBRO)
    assert (funil["interessados"], funil["vendido"]) == (1, 1)
    assert (funil["proposta"], funil["negociacao"]) == (0, 0)
    assert resumo.conversao(filiais)["pct"] == 100
    assert resumo.em_negociacao(filiais)["quantidade"] == 0
    assert resumo.vendidas_do_mes(filiais, date(2026, 10, 1))["quantidade"] == 0


def test_ven_29_interessados_conta_pela_retirada(compra: Cenario, ativa: Locacao) -> None:
    """Ponto T-523 · 6 (opção A): a venda conta em Interessados pela data em que nasce, a
    retirada, e não pelo `criado_em` (a migrada tem o dia da migração)."""
    Venda.objects.filter(locacao_id=ativa.pk).update(criado_em=relogio.agora().replace(month=12))
    assert resumo.funil(_filiais(compra), NOVEMBRO)["interessados"] == 1
    assert resumo.funil(_filiais(compra), date(2026, 12, 1))["interessados"] == 0


# --- Lista, detalhe e as ações recusadas (CA-523-05, 06 e 16) ---


def test_ven_29_lista_com_a_etiqueta_do_tipo(compra: Cenario, ativa: Locacao) -> None:
    """CA-523-05 e 16: um registro, com a etiqueta "Locação com compra", o plano abaixo do valor,
    "Vendida 10 nov", sem comissão e sem ações; fora das abertas; em "Vendidas em novembro"."""
    api = compra.moto.api("Rodrigo")
    [item] = api.get(VENDAS).json()["resultados"]
    assert item["codigo"] == _venda(ativa).codigo
    assert (item["tipo_contrato"], item["tipo_contrato_rotulo"]) == (
        "locacao_compra",
        "Locação com compra",
    )
    assert item["locacao"] == {"id": ativa.pk, "codigo": ativa.codigo}
    assert item["preco_final_centavos"] == VALOR_DE_VENDA
    assert item["forma_texto"] == "24× mensais"
    assert item["situacao_texto"] == "Vendida 10 nov"
    assert item["comissao_centavos"] is None
    assert item["transferencia"]["pendente"] is False
    assert not any(v for k, v in item["acoes"].items() if isinstance(v, bool))
    assert item["acoes"]["trocar_vendedor"]["permitido"] is False
    assert api.get(VENDAS, {"aba": "abertas"}).json()["resultados"] == []
    vendidas = api.get(VENDAS, {"aba": "vendidas", "mes": "2026-11"}).json()["resultados"]
    assert [v["id"] for v in vendidas] == [item["id"]]
    assert api.get(VENDAS, {"aba": "vendidas", "mes": "2026-10"}).json()["resultados"] == []


def test_ven_29_venda_de_balcao_leva_a_etiqueta_venda() -> None:
    assert selectors.tipo_contrato(Venda(origem="balcao")) == "venda"


def test_ven_29_acoes_da_venda_recusadas(compra: Cenario, ativa: Locacao) -> None:
    """CA-523-06: editar, enviar, pedir desconto, preparar a assinatura, marcar como perdida,
    cancelar e trocar o vendedor: 409 `VEN-29`."""
    venda = _venda(ativa)
    rodrigo = compra.pessoas["Rodrigo"]
    texto = SEGUE.format(ativa.codigo)
    chamadas = [
        lambda: services.editar(venda, {"desconto_pct": "1.00"}, rodrigo),
        lambda: services.enviar_proposta(venda, rodrigo),
        lambda: services.pedir_desconto(venda, services.Decimal("8"), "margem", rodrigo),
        lambda: services.preparar_assinatura(venda, rodrigo),
        lambda: services.perder(venda, "Desistiu", rodrigo),
        lambda: services.cancelar(venda, "Desistiu", rodrigo),
        lambda: services.trocar_vendedor(venda, rodrigo.pk, rodrigo),
    ]
    for chamada in chamadas:
        with pytest.raises(Conflito) as erro, transaction.atomic():
            chamada()
        assert (erro.value.codigo, erro.value.mensagem) == ("VEN-29", texto)
    resposta = compra.moto.api("Rodrigo").patch(
        f"{VENDAS}{venda.pk}/", {"desconto_pct": "1.00"}, format="json"
    )
    assert (resposta.status_code, resposta.json()["codigo"]) == (409, "VEN-29")
    assert resposta.json()["mensagem"] == texto


# --- Quitação e encerramento (CA-523-07 e 08) ---


def test_ven_29_quitacao_nao_cria_outra_venda(
    compra: Cenario, ativa: Locacao, django_capture_on_commit_callbacks
) -> None:
    """CA-523-07: na quitação não nasce a venda de R$ 0,00; a da retirada recebe a quitação, o
    veículo vai para `vendido` e a transferência fica pendente; registrar duas vezes, 409."""
    with django_capture_on_commit_callbacks(execute=True):
        _pagar(ativa, *range(2, 25))
    ativa.refresh_from_db()
    assert ativa.quitada_em is not None
    [venda] = Venda.objects.all()
    assert (venda.status, venda.vendida_em, venda.locacao_quitada_em) == (
        "vendida",
        ativa.retirada_em,
        ativa.quitada_em,
    )
    assert venda.preco_final_centavos == VALOR_DE_VENDA
    assert Veiculo.objects.get(pk=ativa.veiculo_id).status == "vendido"
    assert services.transferencia_pendente(venda) is True
    assert [p["venda_id"] for p in selectors.transferencias_pendentes(_filiais(compra))] == [
        venda.pk
    ]
    rodrigo = compra.pessoas["Rodrigo"]
    services.registrar_transferencia(venda, relogio.hoje(), rodrigo)
    with pytest.raises(Conflito) as erro:
        services.registrar_transferencia(venda, relogio.hoje(), rodrigo)
    assert erro.value.mensagem == "A transferência desta venda já foi registrada."


def test_ven_29_transferencia_so_depois_da_quitacao(compra: Cenario, ativa: Locacao) -> None:
    venda = _venda(ativa)
    assert selectors.transferencias_pendentes(_filiais(compra)) == []
    with pytest.raises(Conflito) as erro:
        services.registrar_transferencia(venda, relogio.hoje(), compra.pessoas["Rodrigo"])
    assert (erro.value.codigo, erro.value.mensagem) == (
        "VEN-29",
        f"A transferência sai depois da quitação da {ativa.codigo}.",
    )


def _encerrar_por_atraso(compra: Cenario, relogio_fixture: Any, locacao: Locacao) -> None:
    _em(compra, relogio_fixture, "2026-12-26 10:00")
    resposta = compra.moto.api("Rodrigo").post(
        f"{LISTA}{locacao.pk}/encerrar-por-atraso/",
        {"motivo": "Parcela 2 com 16 dias de atraso"},
        format="json",
    )
    assert resposta.status_code == 200, resposta.json()


def test_ven_29_encerrada_antes_do_fim_cancela_a_venda(
    compra: Cenario, ativa: Locacao, relogio
) -> None:
    """CA-523-08: encerrada por atraso, a venda vai para `cancelada` com o motivo, pelo Sistema,
    e sai do mês dela; nada de estorno nem de veículo pela VEN-07."""
    _encerrar_por_atraso(compra, relogio, ativa)
    venda = _venda(ativa)
    assert venda.status == "cancelada"
    assert venda.motivo_cancelamento == f"Locação {ativa.codigo} encerrada antes da quitação"
    assert services.situacao_texto(venda) == "Cancelada · locação encerrada antes da quitação"
    evento = EventoAuditoria.objects.get(acao="venda.cancelar_da_locacao")
    assert (evento.ator_tipo, evento.regra) == ("sistema", "VEN-29")
    assert resumo.vendidas_do_mes(_filiais(compra), NOVEMBRO)["quantidade"] == 0
    assert Veiculo.objects.get(pk=ativa.veiculo_id).status == "alugado"
    assert not ContaReceber.objects.filter(origem_tipo="venda").exists()
    # Idempotente.
    assert services.cancelar_venda_da_locacao(ativa.pk, ativa.codigo) is not None
    assert EventoAuditoria.objects.filter(acao="venda.cancelar_da_locacao").count() == 1


# --- As que já existem (CA-523-09) ---


def _migrar() -> None:
    migracao = importlib.import_module("apps.vendas.migrations.0006_venda_da_locacao")
    migracao.migrar(registro, None)


def test_ven_29_migracao_da_ativa_sem_venda(ativa: Locacao) -> None:
    """A locação retirada antes da regra ganha a venda `vendida`, com a data da retirada e o
    valor gravado; rodar de novo não cria outra."""
    Venda.objects.all().delete()  # o estado de antes da VEN-29
    _migrar()
    _migrar()
    [venda] = Venda.objects.all()
    assert (venda.status, venda.origem, venda.preco_final_centavos) == (
        "vendida",
        "locacao_compra",
        VALOR_DE_VENDA,
    )
    assert venda.vendida_em == ativa.retirada_em
    assert venda.codigo.startswith("VEN-")


def test_ven_29_migracao_0006_aplica_no_schema_com_locacao(ativa: Locacao) -> None:
    """T-534 (hotfix da v0.3.0): a 0006 de verdade, pelo executor, no schema de uma empresa com
    uma locação com intenção de compra retirada e sem venda. Em produção, o `RunPython` gravava
    a venda (FK adiada) e o `AddIndex` seguinte, na mesma transação, caía em "cannot CREATE INDEX
    vendas_venda because it has pending trigger events". Sem o `SET CONSTRAINTS ALL IMMEDIATE`
    depois do `RunPython`, este teste falha com esse erro."""
    alvo_antes = ("vendas", "0005_contato_pelo_site")
    alvo = ("vendas", "0006_venda_da_locacao")
    Venda.objects.all().delete()  # o estado de antes da VEN-29
    with connection.cursor() as cursor:
        # O que o cenário gravou fica conferido; daqui em diante, as FKs voltam a ser adiadas,
        # como numa transação de migração nova.
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    MigrationExecutor(connection).migrate([alvo_antes])
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL DEFERRED")
    MigrationExecutor(connection).migrate([alvo])
    assert alvo in MigrationExecutor(connection).loader.applied_migrations
    # Só as colunas da 0006: as migrações seguintes (a 0007 da T-543) ainda não foram aplicadas.
    vendas = list(Venda.objects.values_list("status", "origem", "locacao_id"))
    assert vendas == [("vendida", "locacao_compra", ativa.pk)]


def test_ven_29_migracao_da_venda_de_zero_da_quitacao(ativa: Locacao) -> None:
    """A venda de R$ 0,00 da VEN-11 passa a ser a venda da locação: o valor, a data da retirada
    e a quitação guardada; não ganha outra."""
    quitada_em = relogio.agora().replace(year=2028)
    Venda.objects.filter(locacao_id=ativa.pk).update(
        origem="quitacao_locacao",
        preco_final_centavos=0,
        preco_tabela_centavos=None,
        vendida_em=quitada_em,
        descricao=f"Quitação da {ativa.codigo}",
    )
    _migrar()
    [venda] = Venda.objects.all()
    assert (venda.origem, venda.preco_final_centavos) == ("locacao_compra", VALOR_DE_VENDA)
    assert (venda.vendida_em, venda.locacao_quitada_em) == (ativa.retirada_em, quitada_em)
    assert venda.descricao == f"Locação com compra da {ativa.codigo}"


def test_ven_29_migracao_da_encerrada_antes_do_fim(
    compra: Cenario, ativa: Locacao, relogio
) -> None:
    _encerrar_por_atraso(compra, relogio, ativa)
    Venda.objects.all().delete()
    _migrar()
    [venda] = Venda.objects.all()
    assert venda.status == "cancelada"
    assert venda.motivo_cancelamento == f"Locação {ativa.codigo} encerrada antes da quitação"


# --- Seção "Modalidade" da Nova venda (CA-523-01) ---


def test_ven_29_modalidade_na_nova_venda(compra: Cenario) -> None:
    resposta = compra.moto.api("Bruna").get(f"{VENDAS}modalidades/")
    assert resposta.status_code == 200, resposta.json()
    corpo = resposta.json()
    assert (corpo["mostrar"], corpo["titulo"], corpo["padrao"]) == (True, "Modalidade", "venda")
    # T-543: sem o `destino`; a modalidade fica gravada na venda.
    assert [o for o in corpo["opcoes"]] == [
        {
            "valor": "venda",
            "rotulo": "Venda normal",
            "ajuda": "Proposta, assinatura e pagamento da venda.",
        },
        {
            "valor": "locacao_compra",
            "rotulo": "Locação com intenção de compra",
            "ajuda": (
                "O cliente paga as parcelas e fica com o veículo ao quitar. A proposta leva as "
                "parcelas, e a locação sai daqui."
            ),
        },
    ]
    assert not Venda.objects.exists()
    empresas_services.mudar_locacao_compra(False)
    corpo = compra.moto.api("Bruna").get(f"{VENDAS}modalidades/").json()
    assert (corpo["mostrar"], corpo["opcoes"]) == (False, [])


# --- LOC-18: ligar e desligar (CA-523-10 a 14 e 17) ---


def test_loc_18_nasce_ligada_e_o_cartao(moto_rapida: Cenario) -> None:
    """CA-523-10, 11 e 17: ligada; o cartão vem logo depois de "O que a empresa faz"."""
    assert empresas_selectors.locacao_compra_ligada() is True
    corpo = moto_rapida.moto.api("Mariana").get("/api/configuracoes/").json()
    chaves = [c["chave"] for c in corpo["cartoes"]]
    assert chaves[chaves.index("ramo") + 1] == "regras_negocio"
    cartao = next(c for c in corpo["cartoes"] if c["chave"] == "regras_negocio")
    assert (cartao["titulo"], cartao["resumo"]) == (
        "Regras de negócio",
        "Locação com intenção de compra ligada",
    )
    tela = moto_rapida.moto.api("Mariana").get(REGRAS)
    assert tela.status_code == 200, tela.json()
    assert tela.json()["subtitulo"] == "Ligue ou desligue partes do sistema na sua empresa."
    [regra] = tela.json()["regras"]
    assert (regra["chave"], regra["ligada"], regra["explicacao"]) == (
        "locacao_compra",
        True,
        "O cliente paga um número fixo de parcelas e fica com o veículo ao quitar. Cada locação "
        "desse tipo também aparece em Vendas.",
    )
    assert regra["desligar"]["titulo"] == "Desligar a locação com intenção de compra?"
    assert (tela.json()["pode_mudar"], tela.json()["aviso"]) == (True, None)


@pytest.mark.parametrize("quem", ["Rodrigo", "Bruna"])
def test_loc_18_so_o_administrador(moto_rapida: Cenario, quem: str) -> None:
    api = moto_rapida.moto.api(quem)
    for resposta in (api.get(REGRAS), api.patch(REGRAS, {"locacao_compra": False}, format="json")):
        assert resposta.status_code == 403
        assert resposta.json()["mensagem"] == "Seu perfil não tem acesso a esta página"
    assert empresas_selectors.locacao_compra_ligada() is True


@pytest.mark.parametrize("permissao", ["ver_editar", "ver"])
def test_loc_18_suporte_ve_e_nao_muda(moto_rapida: Cenario, relogio_jwt, permissao: str) -> None:
    """CA-523-14: o suporte lê a chave travada, com o aviso; mudar, 403 `PLT-07`."""
    suporte = _suporte(moto_rapida.moto, permissao)
    tela = suporte.get(REGRAS)
    assert tela.status_code == 200, tela.json()
    assert (tela.json()["pode_mudar"], tela.json()["aviso"]) == (
        False,
        "No modo suporte você não muda as regras de negócio da empresa.",
    )
    resposta = suporte.patch(REGRAS, {"locacao_compra": False}, format="json")
    assert resposta.status_code == 403
    assert (resposta.json()["codigo"], resposta.json()["mensagem"]) == (
        "PLT-07",
        "No modo suporte você não muda as regras de negócio da empresa.",
    )
    assert empresas_selectors.locacao_compra_ligada() is True


def test_loc_18_desligar_e_ligar(
    compra: Cenario, plano: dict[str, Any], ativa_e_rascunho: tuple[Locacao, int]
) -> None:
    """CA-523-12 e 13: desligada, criar e confirmar (também o rascunho) a locação com compra é
    409 `LOC-18`; a Nova locação só oferece a comum; a aberta segue. Ligar de novo volta tudo,
    sem diálogo. Cada mudança grava a auditoria de ligada para desligada (e o contrário)."""
    ativa, rascunho = ativa_e_rascunho
    api = compra.moto.api("Mariana")
    desligou = api.patch(REGRAS, {"locacao_compra": False}, format="json")
    assert desligou.status_code == 200, desligou.json()
    assert desligou.json()["mensagem"] == "Locação com intenção de compra desligada."
    assert desligou.json()["regras"][0]["ligada"] is False
    evento = EventoAuditoria.objects.get(acao="empresa.mudar_locacao_compra")
    assert (evento.regra, evento.ator_nome) == ("LOC-18", compra.pessoas["Mariana"].nome)
    assert evento.antes == {"locacao_compra_ligada": True}
    assert evento.depois == {"locacao_compra_ligada": False}

    bruna = compra.moto.api("Bruna")
    tipos = bruna.get(f"{LISTA}tipos/").json()
    assert tipos == {"compra_ligada": False, "tipos": [{"valor": "comum", "rotulo": "Comum"}]}
    criada = bruna.post(LISTA, _corpo(compra, plano["id"]), format="json")
    assert (criada.status_code, criada.json()["codigo"]) == (409, "LOC-18")
    assert criada.json()["mensagem"] == DESLIGADA
    confirmar = bruna.post(f"{LISTA}{rascunho}/confirmar/", {}, format="json")
    assert (confirmar.status_code, confirmar.json()["codigo"]) == (409, "LOC-18")
    ativa.refresh_from_db()
    assert ativa.status == "ativa"
    assert _venda(ativa).status == "vendida"

    ligou = api.patch(REGRAS, {"locacao_compra": True}, format="json")
    assert ligou.json()["mensagem"] == "Locação com intenção de compra ligada."
    assert EventoAuditoria.objects.filter(acao="empresa.mudar_locacao_compra").count() == 2
    assert bruna.get(f"{LISTA}tipos/").json()["compra_ligada"] is True
    confirmar = bruna.post(f"{LISTA}{rascunho}/confirmar/", {}, format="json")
    assert confirmar.status_code == 200, confirmar.json()


def test_loc_18_texto_da_auditoria_de_ligada_para_desligada(moto_rapida: Cenario) -> None:
    """CA-523-12 e 13 (T-524): a auditoria mostra o texto pronto, e não "Empresa: mudar
    locacao compra"."""
    api = moto_rapida.moto.api("Mariana")
    assert api.patch(REGRAS, {"locacao_compra": False}, format="json").status_code == 200
    assert api.patch(REGRAS, {"locacao_compra": True}, format="json").status_code == 200
    eventos = api.get("/api/auditoria/eventos/").json()["resultados"]
    textos = [
        (item["resumo"], item["detalhe"])
        for item in eventos
        if item["acao"] == "empresa.mudar_locacao_compra"
    ]
    assert textos == [
        ("Locação com intenção de compra ligada", "De desligada para ligada"),
        ("Locação com intenção de compra desligada", "De ligada para desligada"),
    ]


# LOC-16 (T-543, CA-543-40): o rascunho com compra que já existia, com a chave ligada ou não.
RASCUNHO_DESLIGADO = (
    "A locação com intenção de compra agora começa em Vendas. "
    "Mude para Comum ou descarte este rascunho."
)


def _desligar(compra: Cenario, ligada: bool = False) -> None:
    api = compra.moto.api("Mariana")
    assert api.patch(REGRAS, {"locacao_compra": ligada}, format="json").status_code == 200


def test_loc_16_rascunho_com_compra_de_antes_trava_o_tipo_e_o_confirmar(
    compra: Cenario, ativa_e_rascunho: tuple[Locacao, int], monkeypatch
) -> None:
    """CA-543-40 (antes, CA-523-18): o rascunho com compra que já existia vem com o aviso da API,
    o tipo travado (só a comum no lugar) e o Confirmar travado, com a chave ligada ou desligada;
    confirmar e manter o tipo é 409 `LOC-16`. Nada muda nem se descarta."""
    _, rascunho = ativa_e_rascunho
    nova_locacao_de_agora(monkeypatch)
    for ligada in (True, False):
        _desligar(compra, ligada=ligada)
        detalhe = compra.detalhe(rascunho)
        assert detalhe["tipo"] == "intencao_compra"
        assert detalhe["compra_desligada"] == {
            "aviso": RASCUNHO_DESLIGADO,
            "mudar_para": {"valor": "comum", "rotulo": "Comum"},
        }
        assert (detalhe["acoes"]["confirmar"], detalhe["acoes"]["editar"]) == (False, True)
        confirmar = compra.confirmar(rascunho)
        assert (confirmar.status_code, confirmar.json()["codigo"]) == (409, "LOC-16")
        assert confirmar.json()["mensagem"] == RASCUNHO_DESLIGADO
        mantem = compra.moto.api("Bruna").patch(
            f"{LISTA}{rascunho}/", {"tipo": "intencao_compra"}, format="json"
        )
        assert (mantem.status_code, mantem.json()["codigo"]) == (409, "LOC-16")
    assert Locacao.objects.get(pk=rascunho).status == "rascunho"


def test_loc_18_rascunho_com_compra_desligada_muda_para_comum(
    compra: Cenario, ativa_e_rascunho: tuple[Locacao, int]
) -> None:
    """CA-523-18: com a chave desligada, o rascunho muda para Comum com o veículo novo (escolhido
    na lista da comum); o cliente fica, a compra some e o Confirmar destrava."""
    _, rascunho = ativa_e_rascunho
    _desligar(compra)
    aluguel = _so_aluguel(compra)
    corpo = compra.corpo("Juliana", veiculo=aluguel, tipo="comum")
    mudou = compra.moto.api("Bruna").patch(f"{LISTA}{rascunho}/", corpo, format="json")
    assert mudou.status_code == 200, mudou.json()
    detalhe = mudou.json()
    assert (detalhe["tipo"], detalhe["cliente"]["id"]) == ("comum", compra.cliente("Juliana").pk)
    assert detalhe["veiculo"]["id"] == aluguel.pk
    assert (detalhe["compra"], detalhe["compra_desligada"]) == (None, None)
    assert detalhe["acoes"]["confirmar"] is True
    salvo = Locacao.objects.get(pk=rascunho)
    assert (salvo.plano_compra_veiculo_id, salvo.compra_parcelas) == (None, None)


def test_loc_18_rascunho_com_compra_desligada_sem_mudar_para_quem_nao_edita(
    compra: Cenario, ativa_e_rascunho: tuple[Locacao, int]
) -> None:
    """CA-523-18: quem não edita o rascunho vê o aviso, sem a opção de mudar o tipo."""
    _, rascunho = ativa_e_rascunho
    _desligar(compra)
    locacao = Locacao.objects.get(pk=rascunho)
    assert locacoes_selectors.compra_desligada(locacao, {"editar": False}) == {
        "aviso": RASCUNHO_DESLIGADO,
        "mudar_para": None,
    }


@pytest.fixture
def ativa_e_rascunho(compra: Cenario, plano: dict[str, Any]) -> tuple[Locacao, int]:
    """A LOC ativa do SAK-1D39 e o rascunho de outra locação com compra, de outro veículo."""
    ativa = _retirada(_confirmada(compra, plano["id"]))
    outro = compra.veiculo(compra.frota.grupos[compra.sak.pk], exceto=("SAK1D39",))
    _criar_plano(compra, outro)
    corpo = _corpo(
        compra, plano["id"], veiculo_id=outro.pk, cliente_id=compra.cliente("Juliana").pk
    )
    criado = compra.moto.api("Bruna").post(LISTA, corpo, format="json")
    assert criado.status_code == 201, criado.json()
    return ativa, int(criado.json()["id"])


# --- A lista da Nova locação pelo tipo: `?para_locacao=` (CA-523-01 e 12) ---

FROTA = "/api/veiculos/"


@pytest.fixture
def so_compra(compra: Cenario, plano: dict[str, Any]) -> Veiculo:
    """Outra moto `disponivel` só com o plano de compra, o da TBC-5H21 do caso de teste (semanal,
    104 parcelas de R$ 191,01), com os planos de aluguel desligados."""
    outro = compra.veiculo(compra.frota.grupos[compra.sak.pk], exceto=("SAK1D39",))
    _criar_plano(compra, outro, periodicidade="semanal", parcelas=104, valor_parcela_centavos=19101)
    PlanoVeiculo.objects.filter(veiculo=outro).update(ligado=False)
    outro.refresh_from_db()
    assert outro.status == "disponivel"
    return outro


def _so_aluguel(compra: Cenario) -> Veiculo:
    """Uma moto `disponivel` com plano de aluguel e sem o de compra."""
    veiculo = (
        Veiculo.objects.filter(status="disponivel", planos__ligado=True, planos__ativo=True)
        .exclude(plano_compra__ligado=True)
        .order_by("placa")
        .first()
    )
    assert veiculo is not None
    return veiculo


def _aparece(compra: Cenario, veiculo: Veiculo, para_locacao: str | None) -> bool:
    filtros = {"status": "disponivel", "busca": veiculo.placa}
    if para_locacao:
        filtros["para_locacao"] = para_locacao
    resposta = compra.moto.api("Bruna").get(FROTA, filtros)
    assert resposta.status_code == 200, resposta.json()
    return veiculo.pk in {v["id"] for v in resposta.json()["resultados"]}


def test_loc_16_nova_locacao_com_compra_lista_so_os_com_plano_de_compra(
    compra: Cenario, so_compra: Veiculo
) -> None:
    """CA-523-01: com o tipo "Com intenção de compra", a lista da Nova locação traz só os
    disponíveis com o plano de compra ligado. Na comum, o que só tem o plano de compra não
    aparece (VEI-15); o com aluguel aparece."""
    aluguel = _so_aluguel(compra)
    assert _aparece(compra, so_compra, "intencao_compra")
    assert _aparece(compra, compra.sak, "intencao_compra")
    assert not _aparece(compra, aluguel, "intencao_compra")
    assert not _aparece(compra, so_compra, "comum")
    assert _aparece(compra, compra.sak, "comum")
    assert _aparece(compra, aluguel, "comum")
    # Sem o filtro (a Frota), todos aparecem.
    assert _aparece(compra, so_compra, None)


def test_loc_18_desligada_tira_da_nova_locacao_o_veiculo_so_com_compra(
    compra: Cenario, so_compra: Veiculo
) -> None:
    """CA-523-12 e 13: desligada, a lista da compra vem vazia e a moto só com o plano de compra
    não aparece na Nova locação, mas continua `disponivel` na Frota, com o plano guardado. Ligar
    de novo volta tudo."""
    empresas_services.mudar_locacao_compra(False)
    assert not _aparece(compra, so_compra, "intencao_compra")
    assert not _aparece(compra, compra.sak, "intencao_compra")
    assert not _aparece(compra, so_compra, "comum")
    assert _aparece(compra, compra.sak, "comum")
    so_compra.refresh_from_db()
    assert so_compra.status == "disponivel"
    assert so_compra.plano_compra.ligado is True
    assert _aparece(compra, so_compra, None)

    empresas_services.mudar_locacao_compra(True)
    assert _aparece(compra, so_compra, "intencao_compra")
    assert _aparece(compra, compra.sak, "intencao_compra")


def test_loc_18_vei_21_aluguel_desligado_sai_da_comum_e_some_com_a_chave(
    compra: Cenario, plano: dict[str, Any]
) -> None:
    """QA #760, Produto #762: o SAK-1D39 com o aluguel desligado e a compra ligada aparece só na
    lista da compra; com a LOC-18 desligada, em lista nenhuma da Nova locação, como o que só tem
    o plano de compra. Na Frota continua `disponivel`."""
    resposta = compra.moto.api("Mariana").put(
        f"{FROTA}{compra.sak.pk}/precos/",
        {"aluguel_ligado": False, "confirmar_juros": True},  # os juros do plano de compra (VEI-16)
        format="json",
    )
    assert resposta.status_code == 200, resposta.json()
    assert not _aparece(compra, compra.sak, "comum")
    assert _aparece(compra, compra.sak, "intencao_compra")

    empresas_services.mudar_locacao_compra(False)
    assert not _aparece(compra, compra.sak, "comum")
    assert not _aparece(compra, compra.sak, "intencao_compra")
    assert _aparece(compra, compra.sak, None)
    assert Veiculo.objects.get(pk=compra.sak.pk).status == "disponivel"


# --- `empresas` no padrão de GIRO_MODULOS_ATIVOS (decisão do dono de 05 dez 2026, CA-523-10) ---


def _administracao(cenario: Cenario, quem: str) -> list[str]:
    eu = cenario.moto.api(quem).get("/api/auth/eu/").json()
    return next(
        (
            [i["chave"] for i in g["itens"]]
            for g in eu["navegacao"]["menu_completo"]
            if g["grupo"] == "Administração"
        ),
        [],
    )


def test_loc_18_empresas_no_padrao_dos_modulos(cenario: Cenario) -> None:
    """Com a lista padrão (sem sobrescrever), o administrador vê em Configurações os cartões
    Empresa e marca, O que a empresa faz e Regras de negócio, e o item "Empresa e marca" do menu;
    as rotas de `empresas` respondem. O gerente não tem nada disso (403 em Configurações)."""
    from config.settings import base

    assert "empresas" in base.GIRO_MODULOS_ATIVOS
    mariana = cenario.moto.api("Mariana")
    configuracoes = mariana.get("/api/configuracoes/")
    assert configuracoes.status_code == 200, configuracoes.json()
    chaves = [c["chave"] for c in configuracoes.json()["cartoes"]]
    assert chaves[:3] == ["marca", "ramo", "regras_negocio"]
    assert "marca" in _administracao(cenario, "Mariana")
    for rota in ("/api/marca/", "/api/ramo/", REGRAS):
        resposta = mariana.get(rota)
        assert resposta.status_code == 200, (rota, resposta.json())

    rodrigo = cenario.moto.api("Rodrigo")
    assert rodrigo.get("/api/configuracoes/").status_code == 403
    assert "marca" not in _administracao(cenario, "Rodrigo")
    assert rodrigo.get(REGRAS).status_code == 403
