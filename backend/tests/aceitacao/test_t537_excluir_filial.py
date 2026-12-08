"""T-537 · Excluir a filial nunca usada (FIL-07; critérios em docs/qa/criterios/T-537.md).

Moto Rápida com a Filial Centro (matriz) e as pessoas do seed. A Mariana cria a Filial Messejana
pela API (e fica ligada a ela, como quem cria) e a desativa com o motivo "Criada por engano".
Excluir guarda a filial, marcada, e ela some de tudo para a locadora; o nome fica livre.
"""

import logging
import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from django.apps import apps
from django.conf import settings
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.auditoria import selectors as auditoria_selectors
from apps.auditoria.models import EventoAuditoria
from apps.contas.models import Usuario
from apps.filiais import exclusao, services, tasks
from apps.filiais.models import FeriadoFilial, Filial, UsuarioFilial
from apps.plataforma.models import UsoEmpresa
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import Veiculo
from apps.vendas.models import ConfiguracaoVitrine
from comum import leituras
from comum.auditoria import Ator, TipoAtor, usar_ator
from comum.erros import Conflito, ErroDeRegra, NaoEncontrado

from .frota import STREET, criar_veiculo
from .test_t012_filiais import MotoRapida, _em_outra_conexao, _filial
from .test_t012_filiais import moto as moto
from .test_t014_clientes import _suporte

FILIAIS = "/api/filiais/"
MOTIVO = "Criada por engano"
FRASE_ATIVA = "Desative a filial antes de excluir."
USO_SIMULADO = [tipo for tipo, _ in exclusao.USO if tipo != "usuario_ligado"]


def _messejana(moto: MotoRapida, *pessoas: str, desativar: bool = True, **extra: Any) -> Filial:
    """A Filial Messejana criada pela Mariana, com as `pessoas` ligadas antes de desativar."""
    resposta = moto.criar(_filial("Filial Messejana", cidade="Fortaleza", cep="60840000", **extra))
    assert resposta.status_code == 201, resposta.json()
    messejana = Filial.objects.get(pk=resposta.json()["id"])
    for nome in pessoas:
        _ligar(moto, nome, messejana)
    if desativar:
        desativada = moto.api().post(
            f"{FILIAIS}{messejana.pk}/desativar/", {"motivo": MOTIVO}, format="json"
        )
        assert desativada.status_code == 200, desativada.json()
    messejana.refresh_from_db()
    return messejana


def _ligar(moto: MotoRapida, nome: str, filial: Filial) -> None:
    pessoa = moto.pessoas[nome]
    atuais = set(UsuarioFilial.ativos.filter(usuario=pessoa).values_list("filial_id", flat=True))
    services.definir_filiais_do_usuario(pessoa.pk, atuais | {filial.pk})


def _detalhe(moto: MotoRapida, filial: Filial, quem: str = "Mariana") -> Any:
    return moto.api(quem).get(f"{FILIAIS}{filial.pk}/")


def _excluir(
    moto: MotoRapida, filial: Filial, nome: Any = "Filial Messejana", quem: str = "Mariana"
):
    corpo = {} if nome is None else {"nome_confirmacao": nome}
    return moto.api(quem).post(f"{FILIAIS}{filial.pk}/excluir/", corpo, format="json")


def _nomes_da_lista(moto: MotoRapida, **parametros: str) -> set[str]:
    resposta = moto.api().get(FILIAIS, parametros)
    assert resposta.status_code == 200, resposta.json()
    return {f["nome"] for f in resposta.json()["resultados"]}


def _recusa(resposta: Any) -> dict[str, Any]:
    assert resposta.status_code == 409, resposta.json()
    corpo = resposta.json()
    assert corpo["codigo"] == "FIL-07"
    return dict(corpo)


@pytest.fixture
def centro(moto: MotoRapida) -> Filial:
    return moto.centro()


# --- CA-537-01 ---


def test_fil_07_exclui_filial_nunca_usada(moto, centro):
    messejana = _messejana(moto)
    acoes = _detalhe(moto, messejana).json()["acoes"]
    assert acoes == {
        "excluir": {
            "permitido": True,
            "motivo": None,
            "uso": [],
            "explicacao": "Só para filial criada por engano e nunca usada",
            "titulo": "Excluir a Filial Messejana?",
            "texto": (
                "A filial sai de todas as listas e do seletor de filial, com o horário e os"
                " feriados. O nome fica livre para uma filial nova. Não dá para desfazer."
            ),
            "rotulo_confirmacao": "Digite o nome da filial para confirmar",
            "nome_confirmacao": "Filial Messejana",
        }
    }

    resposta = _excluir(moto, messejana, "filial messejana ")
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json() == {"id": messejana.pk, "mensagem": "Filial Messejana excluída."}
    assert "Filial Messejana" not in _nomes_da_lista(moto)

    guardada = Filial.todas.get(pk=messejana.pk)
    assert guardada.excluido_em is not None
    assert guardada.excluido_por_id == moto.pessoas["Mariana"].pk
    assert (guardada.ativo, guardada.matriz, guardada.nome) == (False, False, "Filial Messejana")


# --- CA-537-02 ---


def test_fil_07_excluida_some_e_libera_o_nome(moto, centro):
    messejana = _messejana(moto)
    usado_antes = UsoEmpresa.objects.get(empresa=moto.empresa).filiais
    assert _excluir(moto, messejana).status_code == 200

    # Lista (também a das inativas), detalhe e as rotas da filial: 404.
    assert "Filial Messejana" not in _nomes_da_lista(moto, ativo="false")
    assert _detalhe(moto, messejana).status_code == 404
    for acao in ("reativar", "desativar"):
        url = f"{FILIAIS}{messejana.pk}/{acao}/"
        assert moto.api().post(url, {"motivo": "x"}, format="json").status_code == 404
    assert moto.api().patch(f"{FILIAIS}{messejana.pk}/", {}, format="json").status_code == 404
    assert moto.api().get(f"{FILIAIS}{messejana.pk}/feriados/").status_code == 404
    assert _excluir(moto, messejana).status_code == 404
    # Seletor e eu.filiais.
    minhas = moto.api().get(f"{FILIAIS}minhas/").json()["resultados"]
    assert [f["nome"] for f in minhas] == ["Filial Centro"]
    eu = moto.api().get("/api/auth/eu/").json()
    assert [f["id"] for f in eu["filiais"]] == [centro.pk]
    # X-Filial com o id dela: 404, para o administrador e para o gerente.
    for quem in ("Mariana", "Rodrigo"):
        api = moto.api(quem, HTTP_X_FILIAL=str(messejana.pk))
        resposta = api.get(f"{FILIAIS}minhas/")
        assert resposta.status_code == 404, resposta.json()
        assert resposta.json()["codigo"] == "nao_encontrado"
    # O id que nunca existiu também responde 404.
    assert moto.api("Rodrigo", HTTP_X_FILIAL="999999").get(f"{FILIAIS}minhas/").status_code == 404
    # O nome fica livre, e a contagem do plano não muda com a exclusão.
    assert UsoEmpresa.objects.get(empresa=moto.empresa).filiais == usado_antes
    nova = moto.criar(_filial("Filial Messejana", cidade="Fortaleza", cep="60840000"))
    assert nova.status_code == 201, nova.json()
    assert nova.json()["id"] != messejana.pk


def test_fil_07_x_filial_fora_do_escopo_continua_403(moto, centro):
    caucaia = moto.criar(_filial("Filial Caucaia")).json()
    resposta = moto.api("Rodrigo", HTTP_X_FILIAL=str(caucaia["id"])).get(f"{FILIAIS}minhas/")
    assert resposta.status_code == 403
    assert resposta.json()["codigo"] == "USR-07"


# --- CA-537-03 ---


def test_fil_07_auditoria_da_exclusao(moto, centro):
    messejana = _messejana(moto, nome_curto="Messejana", cnpj="11.222.333/0001-81")
    assert _excluir(moto, messejana).status_code == 200

    evento = EventoAuditoria.objects.get(acao="filial.excluir", objeto_id=messejana.pk)
    assert evento.categoria == "configuracoes"
    assert evento.regra == "FIL-07"
    assert evento.ator_id == moto.pessoas["Mariana"].pk
    assert evento.objeto_id == messejana.pk
    assert evento.antes == {
        "nome": "Filial Messejana",
        "nome_curto": "Messejana",
        "cnpj": "11222333000181",
        "cep": "60840000",
        "logradouro": "Av. Bezerra de Menezes",
        "numero": "1200",
        "complemento": "",
        "bairro": "São Gerardo",
        "cidade": "Fortaleza",
        "uf": "CE",
    }
    assert evento.depois["feriados"] == 0
    assert evento.depois["vinculos_encerrados"] == 1
    assert evento.depois["usuarios_dos_vinculos"] == [moto.pessoas["Mariana"].pk]
    # Sem evento de alteração de filiais por pessoa (B-2 da Segurança no #855).
    assert not EventoAuditoria.objects.filter(
        acao="usuario.alterar_filiais", ocorrido_em__gte=evento.ocorrido_em
    ).exists()
    (linha,) = auditoria_selectors.representar([evento])
    assert (linha["resumo"], linha["detalhe"]) == ("Excluiu a filial", "Filial Messejana")
    # Os eventos anteriores continuam, com o nome e o motivo.
    anteriores = EventoAuditoria.objects.filter(objeto_tipo="filial", objeto_id=messejana.pk)
    assert {"filial.criar", "filial.desativar", "filial.excluir"} <= set(
        anteriores.values_list("acao", flat=True)
    )
    assert anteriores.get(acao="filial.desativar").motivo == MOTIVO


# --- CA-537-04 ---


def test_fil_07_filial_ativa_nao_exclui(moto, centro):
    messejana = _messejana(moto, desativar=False)
    excluir = _detalhe(moto, messejana).json()["acoes"]["excluir"]
    assert (excluir["permitido"], excluir["motivo"], excluir["uso"]) == (False, FRASE_ATIVA, [])
    assert excluir["titulo"] is None and excluir["nome_confirmacao"] is None

    corpo = _recusa(_excluir(moto, messejana))
    assert corpo["mensagem"] == FRASE_ATIVA
    assert corpo["detalhes"] == {"ativa": True, "uso": [], "pessoas_ligadas": 0}
    # A matriz está sempre ativa: nunca tem o botão.
    assert _detalhe(moto, centro).json()["acoes"]["excluir"]["permitido"] is False
    assert _recusa(_excluir(moto, centro, "Filial Centro"))["mensagem"] == FRASE_ATIVA


def test_fil_07_matriz_recusada_pelo_servico(moto, centro):
    """Defesa: a matriz não chega inativa, mas o serviço recusa pela mesma frase."""
    Filial.objects.filter(pk=centro.pk).update(ativo=False)
    with pytest.raises(Conflito) as recusa:
        services.excluir(Filial.objects.get(pk=centro.pk), "Filial Centro", por=None)
    assert recusa.value.mensagem == FRASE_ATIVA


# --- CA-537-05 e 06 ---


def _simular_uso(monkeypatch: pytest.MonkeyPatch, *tipos: str) -> None:
    """O contador do tipo achando um registro; o real volta no fim do teste."""
    for tipo in tipos:
        monkeypatch.setitem(
            leituras._contadores[exclusao.ALVO], exclusao.contador(tipo), lambda _: 1
        )


def test_fil_07_filial_usada_nao_exclui(moto, centro, monkeypatch):
    messejana = _messejana(moto, desativar=False)
    sak = criar_veiculo(1, STREET, messejana, placa="SAK1D39")
    # Depois volta para a Centro, e a Messejana é desativada: a passagem conta como uso.
    Veiculo.objects.filter(pk=sak.pk).update(filial=centro)
    _simular_uso(monkeypatch, "movimentacao")
    assert services.desativar(messejana, MOTIVO).ativo is False
    assert _detalhe(moto, messejana).json()["acoes"]["excluir"] == {
        "permitido": False,
        "motivo": "Esta filial já tem movimentação. Ela fica desativada e não pode ser excluída.",
        "uso": ["movimentacao"],
        "explicacao": None,
        "titulo": None,
        "texto": None,
        "rotulo_confirmacao": None,
        "nome_confirmacao": None,
    }
    corpo = _recusa(_excluir(moto, messejana))
    assert corpo["detalhes"] == {"ativa": False, "uso": ["movimentacao"], "pessoas_ligadas": 0}
    assert Filial.objects.get(pk=messejana.pk).excluido_em is None


@pytest.mark.parametrize("tipo", USO_SIMULADO)
def test_fil_07_cada_tipo_de_uso_recusa(moto, centro, tipo, monkeypatch):
    """Cada tipo recusa sozinho, com o nome dele na frase. O contador de cada app é conferido
    em `test_fil_07_contadores_consultam_o_campo_da_filial`."""
    messejana = _messejana(moto)
    _simular_uso(monkeypatch, tipo)
    corpo = _recusa(_excluir(moto, messejana))
    nome = exclusao.NOME_DO_TIPO[tipo]
    assert corpo["mensagem"] == (
        f"Esta filial já tem {nome}. Ela fica desativada e não pode ser excluída."
    )
    assert corpo["detalhes"] == {"ativa": False, "uso": [tipo], "pessoas_ligadas": 0}


@pytest.mark.parametrize("status", ["baixado", "vendido", "disponivel"])
def test_fil_07_cada_tipo_de_uso_recusa_veiculo_em_qualquer_status(moto, centro, status):
    messejana = _messejana(moto, desativar=False)
    criar_veiculo(1, STREET, messejana, status, placa="SAK1D39")
    Filial.objects.filter(pk=messejana.pk).update(ativo=False)  # o veículo segura a desativação
    corpo = _recusa(_excluir(moto, messejana))
    assert corpo["mensagem"] == (
        "Esta filial já tem veículo. Ela fica desativada e não pode ser excluída."
    )


def test_fil_07_cada_tipo_de_uso_recusa_na_ordem_da_regra(moto, centro, monkeypatch):
    messejana = _messejana(moto, desativar=False)
    criar_veiculo(1, STREET, messejana, "vendido", placa="SAK1D39")
    services.desativar(messejana, MOTIVO)
    _simular_uso(monkeypatch, "despesa")
    corpo = _recusa(_excluir(moto, messejana))
    assert corpo["mensagem"] == (
        "Esta filial já tem veículo e despesa. Ela fica desativada e não pode ser excluída."
    )
    assert corpo["detalhes"]["uso"] == ["veiculo", "despesa"]


FK_PARA_FILIAL = {
    # FK → tipo da FIL-07 (o contador `uso_<tipo>` que conta o registro).
    "veiculos.Veiculo.filial": "veiculo",
    "veiculos.TransferenciaVeiculo.filial_origem": "transferencia",
    "veiculos.TransferenciaVeiculo.filial_destino": "transferencia",
    "movimentacoes.Movimentacao.filial_saida": "movimentacao",
    "movimentacoes.Movimentacao.destino": "movimentacao",
    "locacoes.Locacao.filial": "locacao",
    "contratos.Contrato.filial": "contrato",
    "vendas.Venda.filial": "venda",
    "vendas.MetaVenda.filial": "meta_venda",
    "financeiro.Caixa.filial": "caixa",
    "financeiro.ContaReceber.filial": "conta_receber",
    "financeiro.Reembolso.filial": "reembolso",
    "financeiro.Despesa.filial": "despesa",
    "aprovacoes.PedidoAprovacao.filial": "aprovacao",
    "importacao.Importacao.filial_padrao": "importacao",
    "filiais.UsuarioFilial.filial": "usuario_ligado",
}
# Não contam (FIL-07): o cadastro, os feriados, a vitrine e a categoria antiga (ADR 0043).
FK_QUE_NAO_CONTAM = {
    "filiais.FeriadoFilial.filial",
    "vendas.ConfiguracaoVitrine.filial_exibida",
    "veiculos.Categoria.filial",
}


def _fks_para_filial() -> set[str]:
    return {
        f"{modelo._meta.label}.{campo.name}"
        for modelo in apps.get_models()
        for campo in modelo._meta.concrete_fields
        if campo.is_relation and campo.related_model is Filial
    }


def test_fil_07_todo_fk_de_filial_tem_contador():
    """Todo registro de negócio que passar a apontar para a filial entra na lista (FIL-07)."""
    sem_contador = _fks_para_filial() - set(FK_PARA_FILIAL) - FK_QUE_NAO_CONTAM
    assert not sem_contador, f"FK para Filial sem contador uso_<tipo>: {sorted(sem_contador)}"
    registrados = leituras._contadores[exclusao.ALVO]
    assert {exclusao.contador(tipo) for tipo, _ in exclusao.USO} <= set(registrados)
    assert set(FK_PARA_FILIAL.values()) == {tipo for tipo, _ in exclusao.USO}


def test_fil_07_contadores_consultam_o_campo_da_filial(moto, centro):
    """Cada contador consulta a tabela do model pelo campo que aponta para a filial, sem filtro
    de status (o uso vale em qualquer estado). O veículo e o usuário ligado têm o registro real
    nos testes acima."""
    messejana = _messejana(moto)
    for chave, tipo in FK_PARA_FILIAL.items():
        if tipo == "usuario_ligado":
            continue
        rotulo, campo = chave.rsplit(".", 1)
        modelo = apps.get_model(rotulo)
        contador = leituras._contadores[exclusao.ALVO][exclusao.contador(tipo)]
        with CaptureQueriesContext(connection) as consultas:
            assert contador(messejana.pk) == 0, chave
        tabela = modelo._meta.db_table
        coluna = modelo._meta.get_field(campo).column
        sqls = [c["sql"] for c in consultas.captured_queries]
        assert any(tabela in sql and coluna in sql for sql in sqls), (chave, sqls)
        assert not any("status" in sql.split("WHERE", 1)[-1] for sql in sqls if tabela in sql), (
            chave,
            sqls,
        )


# --- CA-537-07 ---


def test_fil_07_veiculo_excluido_nao_conta(moto, centro):
    messejana = _messejana(moto, desativar=False)
    errado = criar_veiculo(1, STREET, messejana, placa="SAK1D39")
    mariana = moto.pessoas["Mariana"]
    with usar_ator(Ator(tipo=TipoAtor.USUARIO, nome=mariana.nome, id=mariana.pk)):
        veiculos_services.excluir(errado)
    services.desativar(messejana, MOTIVO)
    assert _excluir(moto, messejana).status_code == 200


# --- CA-537-08 ---


def test_fil_07_usuario_ligado_recusa(moto, centro):
    messejana = _messejana(moto, "Rodrigo", "Bruna")
    corpo = _recusa(_excluir(moto, messejana))
    assert corpo["mensagem"] == (
        "Esta filial está ligada a 2 pessoas. Tire a filial delas em Usuários para excluir."
    )
    assert corpo["detalhes"] == {"ativa": False, "uso": ["usuario_ligado"], "pessoas_ligadas": 2}
    excluir = _detalhe(moto, messejana).json()["acoes"]["excluir"]
    assert excluir["permitido"] is False and excluir["motivo"] == corpo["mensagem"]

    # Só o Rodrigo.
    bruna = moto.pessoas["Bruna"]
    UsuarioFilial.objects.filter(usuario=bruna, filial=messejana).update(ativo=False)
    assert _recusa(_excluir(moto, messejana))["mensagem"] == (
        "Esta filial está ligada a 1 pessoa. Tire a filial dela em Usuários para excluir."
    )
    # Com veículo e o Rodrigo, a frase é a geral.
    criar_veiculo(1, STREET, messejana, "vendido", placa="SAK1D39")
    corpo = _recusa(_excluir(moto, messejana))
    assert corpo["mensagem"] == (
        "Esta filial já tem veículo e usuário ligado. Ela fica desativada e não pode ser excluída."
    )
    assert corpo["detalhes"]["pessoas_ligadas"] == 1


@pytest.mark.parametrize("quem", ["João", "convite"])
def test_fil_07_usuario_ligado_recusa_vistoriador_e_convite(moto, centro, quem):
    if quem == "convite":
        moto.pessoas["convite"] = Usuario.objects.create_user(
            "nova@motorapida.com.br",
            "senha-forte-123",
            nome="Nova Vendedora",
            perfil="vendedor",
            status="convite_pendente",
        )
    messejana = _messejana(moto, quem)
    assert _recusa(_excluir(moto, messejana))["detalhes"]["pessoas_ligadas"] == 1


# --- CA-537-09 ---


def test_fil_07_vinculos_que_nao_contam(moto, centro):
    # A vendedora desativada (o vínculo ficou de antes da desativação dela).
    desativada = Usuario.objects.create_user(
        "ex@motorapida.com.br",
        "senha-forte-123",
        nome="Ex Vendedora",
        perfil="vendedor",
        status="desativado",
    )
    moto.pessoas["Ex"] = desativada
    messejana = _messejana(moto, "Lúcia", "Rodrigo", "Ex")
    rodrigo = moto.pessoas["Rodrigo"]
    services.definir_filiais_do_usuario(rodrigo.pk, [centro.pk])  # tirado em Admin-Usuarios

    assert _excluir(moto, messejana).status_code == 200
    assert not UsuarioFilial.ativos.filter(filial_id=messejana.pk).exists()
    for nome in ("Mariana", "Lúcia", "Rodrigo"):
        ligadas = UsuarioFilial.ativos.filter(usuario=moto.pessoas[nome])
        assert list(ligadas.values_list("filial_id", flat=True)) == [centro.pk], nome
    evento = EventoAuditoria.objects.get(acao="filial.excluir", objeto_id=messejana.pk)
    assert evento.depois["vinculos_encerrados"] == 3
    assert evento.depois["usuarios_dos_vinculos"] == sorted(
        moto.pessoas[n].pk for n in ("Mariana", "Lúcia", "Ex")
    )


# --- CA-537-10 ---


def test_fil_07_cadastro_feriados_e_vitrine(moto, centro):
    messejana = _messejana(moto, desativar=False, preco_litro_centavos=590)
    feriados = [
        {"data": date(2026, 11, 20), "nome": "Feriado local A", "origem": "local"},
        {"data": date(2026, 12, 8), "nome": "Feriado local B", "origem": "local"},
    ]
    assert len(services.confirmar_feriados(messejana, feriados)) == 2
    ConfiguracaoVitrine.objects.update_or_create(pk=1, defaults={"filial_exibida": messejana})
    services.desativar(messejana, MOTIVO)

    assert _excluir(moto, messejana).status_code == 200
    assert not FeriadoFilial.ativos.filter(filial_id=messejana.pk).exists()
    assert ConfiguracaoVitrine.objects.get(pk=1).filial_exibida_id == centro.pk
    assert (
        EventoAuditoria.objects.get(acao="filial.excluir", objeto_id=messejana.pk).depois[
            "feriados"
        ]
        == 2
    )


# --- CA-537-11 ---


@pytest.mark.parametrize("digitado", ["Filial Mesejana", "Messejana", "", None])
def test_fil_07_nome_de_confirmacao(moto, centro, digitado):
    messejana = _messejana(moto)
    resposta = _excluir(moto, messejana, digitado)
    assert resposta.status_code == 400, resposta.json()
    assert resposta.json()["campos"] == {
        "nome_confirmacao": ["O nome não confere. Digite Filial Messejana."]
    }
    assert Filial.objects.filter(pk=messejana.pk).exists()


@pytest.mark.parametrize("digitado", ["FILIAL MESSEJANA", " Filial Messejana  "])
def test_fil_07_nome_de_confirmacao_sem_maiusculas_nem_pontas(moto, centro, digitado):
    messejana = _messejana(moto)
    assert _excluir(moto, messejana, digitado).status_code == 200


def test_fil_07_nome_de_confirmacao_acento_nfc():
    filial = Filial(nome="Filial São José")
    decomposto = "filial são josé"  # o acento digitado em separado, no celular
    assert exclusao.nome_confere(filial, decomposto)
    assert not exclusao.nome_confere(filial, "Filial Sao Jose")


# --- CA-537-12 ---


def test_fil_07_quem_pode_excluir(relogio_jwt, moto, centro):
    messejana = _messejana(moto)
    for quem in ("Rodrigo", "Bruna", "João", "Lúcia"):
        assert _excluir(moto, messejana, quem=quem).status_code == 403, quem
        assert _detalhe(moto, centro, quem).json()["acoes"] == {"excluir": None}, quem
    for permissao in ("ver", "ver_editar"):
        api = _suporte(moto, permissao)
        resposta = api.post(
            f"{FILIAIS}{messejana.pk}/excluir/",
            {"nome_confirmacao": "Filial Messejana"},
            format="json",
        )
        assert resposta.status_code == 403, resposta.json()
        assert resposta.json()["codigo"] == "PLT-07"
    assert Filial.objects.filter(pk=messejana.pk).exists()
    assert _excluir(moto, messejana).status_code == 200
    assert _excluir(moto, messejana).status_code == 404


# --- CA-537-13 ---


def test_fil_07_exclusao_e_reativacao_ao_mesmo_tempo(moto, centro):
    # A reativação entra antes: a exclusão vê a filial ativa.
    messejana = _messejana(moto)
    assert services.reativar(messejana, "Voltou").ativo is True
    assert _recusa(_excluir(moto, messejana))["mensagem"] == FRASE_ATIVA
    services.desativar(messejana, MOTIVO)
    # Ligar o Rodrigo à filial inativa já é recusado (422 filial_invalida).
    rodrigo = moto.pessoas["Rodrigo"]
    with pytest.raises(ErroDeRegra) as recusa:
        services.definir_filiais_do_usuario(rodrigo.pk, [centro.pk, messejana.pk])
    assert recusa.value.codigo == "filial_invalida"
    # A exclusão entra antes: a reativação relê pelo manager e recebe 404.
    parada = Filial.objects.get(pk=messejana.pk)  # a leitura da outra requisição
    assert _excluir(moto, messejana).status_code == 200
    with pytest.raises(NaoEncontrado):
        services.reativar(parada, "Voltou")
    with pytest.raises(NaoEncontrado):
        services.editar_filial(parada, {"nome_curto": "M"})
    with pytest.raises(NaoEncontrado):
        services.confirmar_feriados(parada, [])
    with pytest.raises(ErroDeRegra) as recusa:
        services.definir_filiais_do_usuario(rodrigo.pk, [centro.pk, messejana.pk])
    assert recusa.value.codigo == "filial_invalida"
    assert Filial.todas.get(pk=messejana.pk).ativo is False


def test_fil_07_exclusao_e_reativacao_em_conexoes_simultaneas(empresa_a, monkeypatch):
    """Conexões próprias, fora da transação do teste: nunca ficam as duas."""
    monkeypatch.setattr(services, "exigir_limite", lambda *_: None)
    monkeypatch.setattr(services, "atualizar_uso", lambda *_: None)
    ids: list[int] = []
    resultados: dict[str, Any] = {}
    estado: dict[str, Any] = {}

    def preparar() -> None:
        for nome, matriz, ativo in (("Corrida Centro", True, True), ("Corrida M", False, False)):
            ids.append(
                Filial.objects.create(
                    nome=nome, matriz=matriz, ativo=ativo, cep="60325000", logradouro="Rua",
                    numero="1", bairro="Centro", cidade="Fortaleza", uf="CE", horario={},
                ).pk
            )  # fmt: skip

    def excluir() -> None:
        try:
            services.excluir(Filial.objects.get(pk=ids[1]), "Corrida M", por=None)
            resultados["excluir"] = "ok"
        except (Conflito, NaoEncontrado) as erro:
            resultados["excluir"] = type(erro).__name__

    def reativar() -> None:
        try:
            services.reativar(Filial.objects.get(pk=ids[1]), "Voltou")
            resultados["reativar"] = "ok"
        except (ErroDeRegra, NaoEncontrado, Filial.DoesNotExist) as erro:
            resultados["reativar"] = type(erro).__name__

    def ler_e_apagar() -> None:
        filial = Filial.todas.get(pk=ids[1])
        estado.update(ativo=filial.ativo, excluida=filial.excluido_em is not None)
        Filial.todas.filter(pk__in=ids).delete()

    if Filial.todas.exists():
        pytest.skip("empresa_a precisa começar sem filiais gravadas")
    thread, erros = _em_outra_conexao(preparar)
    thread.join(timeout=20)
    assert not erros, erros
    try:
        corridas = [_em_outra_conexao(excluir), _em_outra_conexao(reativar)]
        for corrida, _ in corridas:
            corrida.join(timeout=20)
        assert not [e for _, lista in corridas for e in lista]
    finally:
        thread, erros = _em_outra_conexao(ler_e_apagar)
        thread.join(timeout=20)
        assert not erros, erros
    assert list(resultados.values()).count("ok") == 1, resultados
    assert not (estado["ativo"] and estado["excluida"])


# --- B-1 e B-3 da Segurança no #855 ---


def test_fil_07_excluida_nao_aparece_pela_locadora():
    """Rotas, serializers, selectors e leituras da locadora não abrem as excluídas."""
    raiz = Path(settings.BASE_DIR) / "apps"
    proibido = re.compile(r"Filial\s*\.\s*(todas|_base_manager)\b")
    arquivos = [
        *raiz.glob("*/api/*.py"),
        *raiz.glob("*/selectors.py"),
        *raiz.glob("*/leituras.py"),
    ]
    assert arquivos
    achados = [
        str(arquivo.relative_to(raiz))
        for arquivo in arquivos
        if proibido.search(arquivo.read_text(encoding="utf-8"))
    ]
    assert not achados, achados


def test_fil_07_conferencia_alerta_uso_em_excluida(moto, centro, caplog):
    messejana = _messejana(moto)
    assert _excluir(moto, messejana).status_code == 200
    schema = connection.schema_name
    assert tasks.conferir_excluidas(schema) == []

    # Um veículo gravado na janela da corrida aponta para a excluída.
    criar_veiculo(1, STREET, centro, placa="SAK1D39")
    Veiculo.objects.filter(placa="SAK1D39").update(filial_id=messejana.pk)
    with caplog.at_level(logging.ERROR, logger="apps.filiais.tasks"):
        achadas = tasks.conferir_excluidas(schema)
    assert achadas == [{"filial_id": messejana.pk, "uso": ["veiculo"]}]
    (registro,) = [r for r in caplog.records if "filial_excluida_com_uso" in r.getMessage()]
    assert registro.levelno == logging.ERROR
    assert str(messejana.pk) in registro.getMessage()
    # Não muda nada.
    assert Veiculo.objects.get(placa="SAK1D39").filial_id == messejana.pk
    assert "filiais_conferir_filiais_excluidas" in settings.CELERY_BEAT_SCHEDULE
