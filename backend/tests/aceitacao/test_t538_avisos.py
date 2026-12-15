"""T-538 · Backend 3: "Avisos para mim" (USR-17), aviso de aprovação pedida, parcela atrasada
(AUT-21) e resumo do dia (AUT-20). Critérios CA-538-18 a CA-538-21 (`docs/qa/criterios/T-538.md`)
e as leituras do Produto no #861.

Moto Rápida com a Filial Centro e as pessoas do seed: Mariana (administradora), Rodrigo
(gerente), Bruna (vendedora), João (vistoriador) e Lúcia (financeiro).
"""

from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.core import mail

from apps.aprovacoes.models import PedidoAprovacao
from apps.clientes.models import Cliente
from apps.filiais.models import Filial
from apps.financeiro.models import ContaReceber
from apps.financeiro.tasks import aut_21_parcelas_atrasadas
from apps.notificacoes import services as notificacoes
from apps.notificacoes.models import Notificacao, PreferenciaAviso
from apps.notificacoes.tasks import aut_20_resumo_do_dia
from comum import aprovacoes
from comum.resumo_do_dia import montar

from .test_t012_filiais import MotoRapida
from .test_t012_filiais import moto as moto
from .test_t014_clientes import _suporte

AVISOS = "/api/auth/eu/avisos/"
SP = ZoneInfo("America/Sao_Paulo")
QUATRO = ["parcela_atrasada", "aprovacao_pedida", "documento_vencendo", "resumo_do_dia"]


@pytest.fixture
def centro(moto: MotoRapida) -> Filial:
    return moto.centro()


def _grupos(moto: MotoRapida, quem: str) -> list[tuple[str, bool]]:
    resposta = moto.api(quem).get(AVISOS)
    assert resposta.status_code == 200, resposta.json()
    return [(a["grupo"], a["ligado"]) for a in resposta.json()["resultados"]]


def _ligar(moto: MotoRapida, quem: str, grupo: str, ligado: bool) -> Any:
    return moto.api(quem).patch(AVISOS, {"grupo": grupo, "ligado": ligado}, format="json")


def _do(moto: MotoRapida, quem: str, tipo: str) -> list[str]:
    return list(
        Notificacao.objects.filter(destinatario=moto.pessoas[quem], tipo=tipo)
        .order_by("id")
        .values_list("titulo", flat=True)
    )


def _cliente() -> Cliente:
    return Cliente.objects.create(
        tipo="pf",
        nome="Carlos Lima",
        documento="52998224725",
        celular="85985554433",
        email="carlos@exemplo.com",
        cliente_desde=date(2026, 3, 10),
    )


def _conta(filial: Filial, vencimento: date, codigo: str, **extra: Any) -> ContaReceber:
    cliente = Cliente.objects.first() or _cliente()
    dados: dict[str, Any] = {
        "tipo": "parcela",
        "numero_parcela": 2,
        "total_parcelas": 4,
        "valor_centavos": 29940,
        "origem_tipo": "locacao",
        "origem_id": 1,
        **extra,
    }
    return ContaReceber.objects.create(
        filial=filial, cliente=cliente, vencimento=vencimento, origem_codigo=codigo, **dados
    )


# --- Chaves por perfil (CA-538-18) ---


def test_usr_17_grupos_por_perfil(moto, centro):
    """Sem o módulo de manutenção com preventivas, `manutencao_chegando` não vem (decisão do
    dono de 08 dez 2026: fica sem chave)."""
    padrao = [(g, g != "resumo_do_dia") for g in QUATRO]
    assert _grupos(moto, "Mariana") == padrao
    assert _grupos(moto, "Rodrigo") == padrao
    assert _grupos(moto, "Lúcia") == [("parcela_atrasada", True), ("resumo_do_dia", False)]
    assert _grupos(moto, "Bruna") == []
    assert _grupos(moto, "João") == []

    # Bruna com a extra de aprovar descontos (USR-03) vê só "Aprovação pedida".
    bruna = moto.pessoas["Bruna"]
    bruna.permissoes_extras = ["aprovar_desconto"]
    bruna.save(update_fields=["permissoes_extras"])
    assert _grupos(moto, "Bruna") == [("aprovacao_pedida", True)]

    resposta = _ligar(moto, "Mariana", "manutencao_chegando", False)
    assert resposta.status_code == 400
    assert resposta.json()["codigo"] == "validacao"
    assert "grupo" in resposta.json()["campos"]


def test_usr_17_patch_muda_na_hora_sem_auditoria(moto, centro):
    from apps.auditoria.models import EventoAuditoria

    eventos = EventoAuditoria.objects.count()
    resposta = _ligar(moto, "Mariana", "resumo_do_dia", True)
    assert resposta.status_code == 200, resposta.json()
    assert ("resumo_do_dia", True) in [
        (a["grupo"], a["ligado"]) for a in resposta.json()["resultados"]
    ]
    assert _ligar(moto, "Mariana", "resumo_do_dia", False).status_code == 200
    assert PreferenciaAviso.objects.filter(usuario=moto.pessoas["Mariana"]).count() == 1
    assert EventoAuditoria.objects.count() == eventos

    # Grupo que o perfil não recebe e grupo inexistente: 400.
    assert _ligar(moto, "Lúcia", "documento_vencendo", False).status_code == 400
    assert _ligar(moto, "João", "parcela_atrasada", False).status_code == 400
    assert _ligar(moto, "Mariana", "outro", False).status_code == 400


def test_plt_07_suporte_recebe_403_em_eu_avisos(moto, centro, relogio_jwt):
    for permissao in ("ver", "ver_editar"):
        api = _suporte(moto, permissao)
        assert api.get(AVISOS).status_code == 403
        corpo = {"grupo": "resumo_do_dia", "ligado": True}
        resposta = api.patch(AVISOS, corpo, format="json")
        assert resposta.status_code == 403
        assert resposta.json()["codigo"] == "PLT-07"


# --- Como a preferência vale (CA-538-19) ---


def test_usr_17_preferencia_desligada_nao_grava_no_sino_nem_manda_email(
    moto, centro, django_capture_on_commit_callbacks
):
    ids = [moto.pessoas["Mariana"].pk, moto.pessoas["Rodrigo"].pk]
    _ligar(moto, "Rodrigo", "documento_vencendo", False)
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        criados = notificacoes.avisar(
            ids,
            tipo="documento_vencendo",
            titulo="CRLV da CDL-0B10 vence em 06/11/2026",
            por_email=True,
            grupo="documento_vencendo",
        )
    assert criados == 1
    assert _do(moto, "Rodrigo", "documento_vencendo") == []
    assert _do(moto, "Mariana", "documento_vencendo") == ["CRLV da CDL-0B10 vence em 06/11/2026"]
    assert [m.to for m in mail.outbox] == [["mariana@motorapida.com.br"]]


def test_usr_17_aviso_urgente_ignora_preferencia(moto, centro):
    _ligar(moto, "Rodrigo", "documento_vencendo", False)
    notificacoes.avisar(
        [moto.pessoas["Rodrigo"].pk],
        tipo="documento_vencido_alugado",
        titulo="CRLV da CDL-0B10 venceu com o veículo alugado. Regularize o documento.",
        urgente=True,
        grupo="documento_vencendo",
    )
    assert len(_do(moto, "Rodrigo", "documento_vencido_alugado")) == 1


def test_usr_17_sem_grupo_chega_sempre(moto, centro):
    for grupo in QUATRO:
        _ligar(moto, "Rodrigo", grupo, False)
    notificacoes.avisar([moto.pessoas["Rodrigo"].pk], tipo="caixa_com_diferenca", titulo="Caixa")
    assert len(_do(moto, "Rodrigo", "caixa_com_diferenca")) == 1


# --- Aprovação pedida (CA-538-20) ---


def _pedir_desconto(moto: MotoRapida, centro: Filial, origem_id: int = 1) -> Any:
    return aprovacoes.pedir(
        tipo="APR-01",
        origem_tipo="locacao",
        origem_id=origem_id,
        origem_codigo=f"LOC-{2855 + origem_id}",
        filial_id=centro.pk,
        solicitante=moto.pessoas["Bruna"],
        titulo="Desconto acima do limite",
        detalhe="Desconto de 8%",
    )


def test_usr_17_aviso_de_aprovacao(moto, centro):
    _pedir_desconto(moto, centro)
    titulo = "Aprovação pedida: Desconto acima do limite da LOC-2856"
    assert _do(moto, "Rodrigo", "aprovacao_pedida") == [titulo]
    assert _do(moto, "Mariana", "aprovacao_pedida") == [titulo]
    assert _do(moto, "Bruna", "aprovacao_pedida") == []  # APR-09: quem pediu não
    assert _do(moto, "Lúcia", "aprovacao_pedida") == []  # financeiro não aprova desconto
    assert _do(moto, "João", "aprovacao_pedida") == []
    aviso = Notificacao.objects.get(destinatario=moto.pessoas["Rodrigo"], tipo="aprovacao_pedida")
    assert aviso.link == "/aprovacoes"

    # Com a chave desligada, o Rodrigo não recebe, e o pedido continua em Aprovações.
    _ligar(moto, "Rodrigo", "aprovacao_pedida", False)
    _pedir_desconto(moto, centro, origem_id=2)
    assert len(_do(moto, "Rodrigo", "aprovacao_pedida")) == 1
    assert len(_do(moto, "Mariana", "aprovacao_pedida")) == 2
    assert PedidoAprovacao.objects.filter(status="pendente").count() == 2
    pendentes = moto.api("Rodrigo", HTTP_X_FILIAL=str(centro.pk)).get("/api/aprovacoes/")
    assert len(pendentes.json()["resultados"]) == 2


def test_usr_17_aviso_de_aprovacao_so_de_quem_tem_a_filial(moto, centro):
    """O gerente de outra filial não decide o pedido da Centro, então não recebe."""
    outra = Filial.objects.create(**{**_dados_da_filial(centro), "nome": "Filial Messejana"})
    from apps.filiais import services as filiais_services

    filiais_services.definir_filiais_do_usuario(moto.pessoas["Rodrigo"].pk, [outra.pk])
    _pedir_desconto(moto, centro)
    assert _do(moto, "Rodrigo", "aprovacao_pedida") == []
    assert len(_do(moto, "Mariana", "aprovacao_pedida")) == 1


def _dados_da_filial(filial: Filial) -> dict[str, Any]:
    campos = [
        f.name
        for f in Filial._meta.concrete_fields
        if f.name not in {"id", "criado_em", "atualizado_em", "nome", "matriz", "nome_curto"}
    ]
    return {campo: getattr(filial, campo) for campo in campos}


# --- Parcela atrasada (AUT-21, CA-538-19) ---


def test_aut_21_parcela_atrasada_uma_vez_por_parcela(moto, centro, relogio):
    ontem = _conta(centro, date(2026, 10, 7), "LOC-2856")
    _conta(centro, date(2026, 9, 30), "LOC-2841")  # Carlos, vencida há 8 dias
    _conta(centro, date(2026, 10, 7), "LOC-2857", status="paga")
    _conta(centro, date(2026, 10, 7), "LOC-2858", tipo="caucao")
    relogio.em("2026-10-08 09:00")

    assert aut_21_parcelas_atrasadas("empresa_a") == 3  # Mariana, Lúcia e Rodrigo
    titulo = "Parcela 2/4 da LOC-2856 de R$ 299,40 venceu em 07/10 e segue em aberto"
    for quem in ("Mariana", "Lúcia", "Rodrigo"):
        assert _do(moto, quem, "parcela_atrasada") == [titulo]
    assert _do(moto, "Bruna", "parcela_atrasada") == []
    assert _do(moto, "João", "parcela_atrasada") == []
    aviso = Notificacao.objects.get(destinatario=moto.pessoas["Mariana"], tipo="parcela_atrasada")
    assert aviso.link == f"/financeiro/receber?conta={ontem.pk}"
    assert aviso.chave == f"parcela_atrasada:{ontem.pk}"

    # De novo no mesmo dia e no dia seguinte: nada repete.
    assert aut_21_parcelas_atrasadas("empresa_a") == 0
    relogio.em("2026-10-09 09:00")
    assert aut_21_parcelas_atrasadas("empresa_a") == 0


def test_aut_21_janela_de_7_dias(moto, centro, relogio):
    """Leitura do Produto no #861: a execução perdida pega o que ainda está na janela; a parcela
    vencida há mais de 7 dias nunca gera aviso, nem na primeira execução."""
    dentro = _conta(centro, date(2026, 10, 1), "LOC-2850")  # 7 dias antes de 08 out
    _conta(centro, date(2026, 9, 30), "LOC-2841")  # 8 dias
    relogio.em("2026-10-08 09:00")
    aut_21_parcelas_atrasadas("empresa_a")
    chaves = set(
        Notificacao.objects.filter(tipo="parcela_atrasada").values_list("chave", flat=True)
    )
    assert chaves == {f"parcela_atrasada:{dentro.pk}"}


def test_aut_21_parcela_atrasada_respeita_a_chave(moto, centro, relogio):
    _ligar(moto, "Lúcia", "parcela_atrasada", False)
    _conta(centro, date(2026, 10, 7), "LOC-2856")
    relogio.em("2026-10-08 09:00")
    aut_21_parcelas_atrasadas("empresa_a")
    assert _do(moto, "Lúcia", "parcela_atrasada") == []
    assert len(_do(moto, "Mariana", "parcela_atrasada")) == 1


# --- Parcela atrasada agrupada acima de 5 (AUT-21, CA-538-28, T-538 · 6, B) ---

TRES = ("Mariana", "Rodrigo", "Lúcia")
AGRUPADO = "/financeiro/receber?aba=atrasadas"


def _parcelas(filial: Filial, vencimento: date, quantas: int, desde: int = 2900) -> list[Any]:
    return [_conta(filial, vencimento, f"LOC-{desde + i}") for i in range(quantas)]


def test_aut_21_ate_5_um_aviso_por_parcela(moto, centro, relogio):
    """CA-538-28 (a): 5 parcelas, 5 avisos para cada um."""
    _parcelas(centro, date(2026, 10, 7), 5)
    relogio.em("2026-10-08 09:00")
    assert aut_21_parcelas_atrasadas("empresa_a") == 15
    for quem in TRES:
        titulos = _do(moto, quem, "parcela_atrasada")
        assert len(titulos) == 5
        assert all(t.startswith("Parcela 2/4 da LOC-29") for t in titulos)


def test_aut_21_agrupa_acima_de_5(moto, centro, relogio):
    """CA-538-28 (b): 6 parcelas, um aviso só para cada um; o sino sobe 1, o aviso abre a aba
    "Em atraso" e é lido; no dia seguinte, nenhuma das 6 gera aviso próprio."""
    contas = _parcelas(centro, date(2026, 10, 7), 6)
    relogio.em("2026-10-08 09:00")
    antes = moto.api().get("/api/notificacoes/").json()["nao_lidas"]
    assert aut_21_parcelas_atrasadas("empresa_a") == 3
    for quem in TRES:
        assert _do(moto, quem, "parcela_atrasada") == ["6 parcelas atrasadas hoje"]
    aviso = Notificacao.objects.get(destinatario=moto.pessoas["Mariana"], tipo="parcela_atrasada")
    assert aviso.link == AGRUPADO
    assert set(aviso.chaves_cobertas) == {f"parcela_atrasada:{c.pk}" for c in contas}

    sino = moto.api().get("/api/notificacoes/").json()
    assert sino["nao_lidas"] == antes + 1
    item = next(a for a in sino["resultados"] if a["id"] == aviso.pk)
    assert item["link"] == AGRUPADO
    assert moto.api().post(f"/api/notificacoes/{aviso.pk}/ler/").status_code == 204
    assert moto.api().get("/api/notificacoes/").json()["nao_lidas"] == antes

    # De novo no mesmo dia e no dia seguinte: nenhuma das 6 gera aviso próprio.
    assert aut_21_parcelas_atrasadas("empresa_a") == 0
    relogio.em("2026-10-09 09:00")
    assert aut_21_parcelas_atrasadas("empresa_a") == 0
    for quem in TRES:
        assert _do(moto, quem, "parcela_atrasada") == ["6 parcelas atrasadas hoje"]


def test_aut_21_agrupa_por_pessoa(moto, centro, relogio):
    """CA-538-28 (c): 4 parcelas na Centro e 2 na outra. Quem vê as duas filiais recebe o
    agrupado; o Rodrigo, só da Centro, recebe 4 avisos."""
    outra = Filial.objects.create(**{**_dados_da_filial(centro), "nome": "Filial Messejana"})
    _parcelas(centro, date(2026, 10, 7), 4)
    _parcelas(outra, date(2026, 10, 7), 2, desde=2950)
    relogio.em("2026-10-08 09:00")
    assert aut_21_parcelas_atrasadas("empresa_a") == 6  # 1 + 1 + 4
    for quem in ("Mariana", "Lúcia"):
        assert _do(moto, quem, "parcela_atrasada") == ["6 parcelas atrasadas hoje"]
    rodrigo = _do(moto, "Rodrigo", "parcela_atrasada")
    assert len(rodrigo) == 4
    assert all(t.startswith("Parcela 2/4 da LOC-290") for t in rodrigo)


def test_aut_21_agrupa_por_pessoa_com_a_chave_desligada(moto, centro, relogio):
    """CA-538-28 (c), com a chave do Rodrigo desligada: ele não recebe nenhum."""
    _ligar(moto, "Rodrigo", "parcela_atrasada", False)
    outra = Filial.objects.create(**{**_dados_da_filial(centro), "nome": "Filial Messejana"})
    _parcelas(centro, date(2026, 10, 7), 4)
    _parcelas(outra, date(2026, 10, 7), 2, desde=2950)
    relogio.em("2026-10-08 09:00")
    aut_21_parcelas_atrasadas("empresa_a")
    assert _do(moto, "Rodrigo", "parcela_atrasada") == []
    assert _do(moto, "Mariana", "parcela_atrasada") == ["6 parcelas atrasadas hoje"]


def test_aut_21_agrupa_execucao_perdida(moto, centro, relogio):
    """CA-538-28 (d): a tarefa não roda de 08 a 10 out; a de 11 out junta as 7 parcelas da
    janela de 04 a 10 out ainda não avisadas. A de Carlos (30 set) não entra na conta."""
    _conta(centro, date(2026, 9, 30), "LOC-2841")
    for dia in (4, 5, 6, 7, 8, 9, 10):
        _conta(centro, date(2026, 10, dia), f"LOC-29{dia:02d}")
    relogio.em("2026-10-11 09:00")
    assert aut_21_parcelas_atrasadas("empresa_a") == 3
    for quem in TRES:
        assert _do(moto, quem, "parcela_atrasada") == ["7 parcelas atrasadas hoje"]
    aviso = Notificacao.objects.get(destinatario=moto.pessoas["Lúcia"], tipo="parcela_atrasada")
    assert len(aviso.chaves_cobertas) == 7


def test_aut_21_agrupa_so_as_ainda_nao_avisadas(moto, centro, relogio):
    """Quem já recebeu o aviso próprio de uma parcela não a conta de novo: 3 avisadas em 08 out
    e mais 3 em 09 out dão 3 avisos soltos no dia 09, não um agrupado de 6."""
    _parcelas(centro, date(2026, 10, 7), 3)
    relogio.em("2026-10-08 09:00")
    aut_21_parcelas_atrasadas("empresa_a")
    _parcelas(centro, date(2026, 10, 8), 3, desde=2910)
    relogio.em("2026-10-09 09:00")
    assert aut_21_parcelas_atrasadas("empresa_a") == 9
    titulos = _do(moto, "Mariana", "parcela_atrasada")
    assert len(titulos) == 6
    assert not any("parcelas atrasadas hoje" in t for t in titulos)


# --- Resumo do dia (AUT-20, CA-538-21) ---


def _paga(filial: Filial, vencimento: date, codigo: str, quando: str) -> ContaReceber:
    """Nasce paga: só o preparo do cenário (a baixa de verdade é testada no financeiro)."""
    momento = datetime.fromisoformat(quando).replace(tzinfo=SP)
    return _conta(filial, vencimento, codigo, status="paga", forma="pix", pago_em=momento)


def test_aut_20_resumo_uma_vez_por_dia_e_nao_sai_sem_movimento(moto, centro, relogio):
    _ligar(moto, "Mariana", "resumo_do_dia", True)
    _conta(centro, date(2026, 10, 3), "LOC-2850")  # em atraso, um saldo
    relogio.em("2026-10-07 19:00")
    mail.outbox.clear()

    # Sem movimento do dia: o saldo em atraso sozinho não faz o e-mail sair.
    assert aut_20_resumo_do_dia("empresa_a") == 0
    assert mail.outbox == []

    _paga(centro, date(2026, 10, 7), "LOC-2856", "2026-10-07 11:30")
    assert aut_20_resumo_do_dia("empresa_a") == 1
    assert [m.to for m in mail.outbox] == [["mariana@motorapida.com.br"]]  # Rodrigo desligado
    email = mail.outbox[0]
    assert email.subject == "Resumo do dia 07/10 · todas as filiais"
    assert email.body.split("\n") == [
        "Locações abertas hoje: 0",
        "Devoluções concluídas hoje: 0",
        "Devoluções atrasadas: 0",
        "Recebido hoje: R$ 299,40",
        "Parcelas em atraso: 1 (R$ 299,40)",
        "Aprovações esperando: 0",
    ]

    # Uma vez por pessoa por dia.
    assert aut_20_resumo_do_dia("empresa_a") == 0
    assert len(mail.outbox) == 1


def test_aut_20_resumo_nao_sai_sem_movimento_do_dia(moto, centro, relogio):
    """Leitura do Produto no #861: só sai com algum número do dia diferente de zero; os saldos
    (atrasadas, aprovações esperando) não fazem o e-mail sair sozinhos."""
    for quem in ("Mariana", "Rodrigo", "Lúcia"):
        _ligar(moto, quem, "resumo_do_dia", True)
    _conta(centro, date(2026, 10, 3), "LOC-2850")
    _pedir_desconto(moto, centro)
    _paga(centro, date(2026, 10, 6), "LOC-2851", "2026-10-06 15:00")  # ontem
    relogio.em("2026-10-07 19:00")
    mail.outbox.clear()
    assert aut_20_resumo_do_dia("empresa_a") == 0
    assert mail.outbox == []


def test_aut_20_erro_de_email_nao_para_as_outras_pessoas(
    moto, centro, relogio, caplog, monkeypatch
):
    """B2 da Segurança no #865: um erro do servidor de e-mail numa pessoa não deixa as seguintes
    sem o resumo; o registro não leva o endereço nem a mensagem do servidor."""
    import smtplib

    from django.core.mail import send_mail as enviar_de_verdade

    for quem in ("Mariana", "Rodrigo", "Lúcia"):
        _ligar(moto, quem, "resumo_do_dia", True)
    _paga(centro, date(2026, 10, 7), "LOC-2856", "2026-10-07 11:30")
    relogio.em("2026-10-07 19:00")
    mail.outbox.clear()

    def falha_na_mariana(**kwargs: Any) -> int:
        if kwargs["recipient_list"] == ["mariana@motorapida.com.br"]:
            raise smtplib.SMTPRecipientsRefused({"mariana@motorapida.com.br": (550, b"recusado")})
        return enviar_de_verdade(**kwargs)

    monkeypatch.setattr(notificacoes, "send_mail", falha_na_mariana)
    with caplog.at_level("WARNING", logger="apps.notificacoes.services"):
        assert aut_20_resumo_do_dia("empresa_a") == 2
    assert sorted(m.to[0] for m in mail.outbox) == [
        "lucia@motorapida.com.br",
        "rodrigo@motorapida.com.br",
    ]
    registros = [r for r in caplog.records if r.getMessage() == "Resumo do dia não enviado"]
    assert len(registros) == 1
    assert registros[0].usuario_id == moto.pessoas["Mariana"].pk
    assert registros[0].erro == "SMTPRecipientsRefused"
    assert "mariana@" not in caplog.text

    # A marca da Mariana saiu: uma nova execução do mesmo dia tenta de novo só para ela.
    monkeypatch.setattr(notificacoes, "send_mail", enviar_de_verdade)
    assert aut_20_resumo_do_dia("empresa_a") == 1
    assert mail.outbox[-1].to == ["mariana@motorapida.com.br"]


def test_aut_20_resumo_so_para_quem_recebe_e_no_escopo(moto, centro, relogio):
    relogio.em("2026-10-07 19:00")
    outra = Filial.objects.create(**{**_dados_da_filial(centro), "nome": "Filial Messejana"})
    _paga(outra, date(2026, 10, 7), "LOC-2900", "2026-10-07 10:00")
    dia = date(2026, 10, 7)

    # Rodrigo só tem a Centro: o recebido da Messejana não entra.
    rodrigo = montar(moto.pessoas["Rodrigo"], dia)
    assert rodrigo is not None
    assert rodrigo.assunto == "Resumo do dia 07/10 · Filial Centro"
    assert rodrigo.tem_movimento is False
    assert "Recebido hoje: R$ 0,00" in rodrigo.linhas

    lucia = montar(moto.pessoas["Lúcia"], dia)
    assert lucia is not None
    assert lucia.tem_movimento is True
    assert lucia.linhas == [
        "Recebido hoje: R$ 299,40",
        "A receber amanhã: R$ 0,00 (0 parcelas)",
        "Em atraso: R$ 0,00 (0 parcelas)",
    ]
    assert montar(moto.pessoas["Bruna"], dia) is None
    assert montar(moto.pessoas["João"], dia) is None
