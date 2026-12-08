"""T-525 leva 0 · Ações da lista de Empresa no Django Admin (`docs/qa/criterios/T-525.md`).

- CA-525-01: "Entrar como suporte" (PLT-07, T-358; `plataforma.md`, "Abrir o acesso de suporte
  pelo Django Admin"), pelo `abrir_acesso_suporte`.
- CA-525-02: "Mudar plano ou ciclo" (PLT-04; `assinatura.md`, "Mudança de ciclo e reativação
  pela equipe"), pelo `mudar_plano` com `POR_EQUIPE`.
- Achado B-01 da Segurança: o formulário das duas ações é de uso único (nonce na sessão); o
  reenvio (F5, voltar e reenviar) não chama o serviço de novo.

Seed Moto Rápida: plano Profissional mensal, teste de 07 a 21 out 2026, FAT-0001 de R$ 160,00
vencendo em 22 out; o anual do Profissional custa R$ 1.600,00.
"""

import hashlib
from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
from django.contrib.admin.models import LogEntry
from django.core import mail
from django.db import connection
from django.test import Client
from django_tenants.utils import schema_context

from apps.auditoria.models import EventoAuditoria
from apps.contas.models import Usuario
from apps.plataforma import services
from apps.plataforma.admin import FORMULARIO_JA_USADO
from apps.plataforma.models import AcessoSuporte, Empresa, FaturaAssinatura, Plano
from comum.erros import Conflito
from integracoes.pagamentos import falso as pagamentos

from .test_t185_assinatura import MotoRapida
from .test_t195_cancelar_pausar import _eventos
from .test_t365_reativar_empresa import EMPRESAS_NO_ADMIN, _admin

MOTIVO = "Chamado 1042"
ASSINATURA = "/api/assinatura/"


@pytest.fixture
def moto(criar_empresa, relogio_jwt) -> Iterator[MotoRapida]:
    pagamentos.limpar()
    yield MotoRapida(criar_empresa())
    pagamentos.limpar()


@pytest.fixture
def dono(equipe) -> tuple[Any, Any]:
    pessoa, dispositivo = equipe["Você"]
    Usuario.objects.filter(pk=pessoa.pk).update(is_staff=True, is_superuser=True)
    pessoa.refresh_from_db()
    return pessoa, dispositivo


def _post(navegador: Client, dados: dict[str, Any]) -> Any:
    resposta = navegador.post(EMPRESAS_NO_ADMIN, dados)
    connection.set_schema_to_public()
    return resposta


def _abrir(navegador: Client, acao: str, empresa_id: int) -> str:
    """Abre o formulário da ação, como pela lista, e devolve o nonce de uso único dele."""
    resposta = _post(navegador, {"action": acao, "_selected_action": [empresa_id]})
    return str((resposta.context or {}).get("uso_unico", ""))


def _suporte(navegador: Client, empresa_id: int, **campos: Any) -> Any:
    dados = {
        "action": "entrar_como_suporte",
        "_selected_action": [empresa_id],
        "aplicar": "1",
        "uso_unico": _abrir(navegador, "entrar_como_suporte", empresa_id),
        "motivo": MOTIVO,
        "duracao_minutos": "30",
        "permissao": "ver",
    }
    return _post(navegador, {**dados, **campos})


def _mudar(navegador: Client, empresa_id: int, plano: Plano, ciclo: str, motivo: str) -> Any:
    return _post(
        navegador,
        {
            "action": "mudar_plano_ou_ciclo",
            "_selected_action": [empresa_id],
            "aplicar": "1",
            "uso_unico": _abrir(navegador, "mudar_plano_ou_ciclo", empresa_id),
            "plano": plano.pk,
            "ciclo": ciclo,
            "motivo": motivo,
        },
    )


def _erros(resposta: Any) -> list[str]:
    assert resposta.status_code == 200
    form = resposta.context["form"]
    return [str(m) for mensagens in form.errors.values() for m in mensagens]


def _acessos(empresa: Empresa) -> int:
    with schema_context("public"):
        return AcessoSuporte.objects.filter(empresa=empresa).count()


def test_plt_07_admin_abre_suporte_pelo_servico(
    moto, relogio, dono, django_capture_on_commit_callbacks
):
    """CA-525-01: o acesso nasce pelo serviço, a Mariana recebe o e-mail, o evento fica nas duas
    auditorias, e o link aparece só na página de resposta (no-store), fora das mensagens, da
    sessão, dos cookies e do LogEntry. Com o suporte bloqueado, a recusa fica no formulário."""
    pessoa, dispositivo = dono
    relogio.em("2026-10-10 15:00")
    navegador = _admin(pessoa, dispositivo)
    pk = moto.empresa.pk

    # Da lista, a ação abre o formulário, com o motivo da barra de ações.
    formulario = _post(
        navegador,
        {"action": "entrar_como_suporte", "_selected_action": [pk], "motivo": MOTIVO},
    )
    assert formulario.status_code == 200
    assert formulario.context["form"].initial["motivo"] == MOTIVO
    assert _acessos(moto.empresa) == 0
    assert _erros(_suporte(navegador, pk, motivo="")) == [
        "Informe o motivo, de preferência o chamado."
    ]
    assert _erros(_suporte(navegador, pk, duracao_minutos="45"))  # só 15, 30 ou 60

    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        resposta = _suporte(navegador, pk)
    connection.set_schema_to_public()
    assert resposta.status_code == 200
    assert "no-store" in resposta["Cache-Control"].split(", ")
    with schema_context("public"):
        acesso = AcessoSuporte.objects.get(empresa=moto.empresa)
    assert (acesso.usuario_id, acesso.motivo, acesso.permissao, acesso.status) == (
        pessoa.pk,
        MOTIVO,
        "ver",
        "ativo",
    )
    assert (acesso.fim - acesso.inicio).total_seconds() == 30 * 60
    url = resposta.context["url_entrada"]
    assert url.startswith("https://motorapida.localhost/suporte/entrar#")
    codigo = url.split("#", 1)[1]
    pagina = resposta.content.decode()
    assert url in pagina and "Abrir" in pagina and "10/10/2026 15:30" in pagina
    # PLT-07, link de uso único: o banco guarda só o hash do código, e a página avisa.
    assert "O link vale para uma entrada só." in pagina
    assert acesso.codigo_entrada_hash == hashlib.sha256(codigo.encode()).hexdigest()
    assert (acesso.entrada_usada_em, acesso.token_jti) == (None, None)

    # E-mail ao administrador, na hora.
    avisos = [m for m in mail.outbox if "o suporte entrou" in m.subject]
    assert [m.to for m in avisos] == [["mariana@motorapida.com.br"]]
    assert MOTIVO in avisos[0].body

    # Auditoria: na plataforma com o Dono; na empresa com destaque (ator suporte) e o motivo.
    publico = _eventos("suporte.entrar", "public")[-1]
    assert (publico.ator_tipo, publico.ator_id, publico.motivo) == ("usuario", pessoa.pk, MOTIVO)
    na_empresa = _eventos("suporte.entrar", moto.empresa.schema_name)[-1]
    assert (na_empresa.ator_tipo, na_empresa.motivo) == ("suporte", MOTIVO)

    # O link não vai para mensagens, sessão, cookies nem histórico do Admin.
    assert list(resposta.context["messages"]) == []
    assert codigo not in str(dict(navegador.session.items()))
    assert codigo not in str(navegador.cookies)
    with schema_context("public"):
        historico = list(LogEntry.objects.values_list("change_message", flat=True))
    assert historico == [f"Abriu acesso de suporte {acesso.pk}"]
    assert all(codigo not in texto for texto in historico)

    # Bloqueado pela Moto Rápida: a recusa PLT-07 no formulário e nenhum acesso novo.
    services.definir_bloqueio_do_suporte(moto.recarregar(), bloquear=True)
    connection.set_schema_to_public()
    recusa = _suporte(navegador, pk, motivo="Chamado 1043")
    assert _erros(recusa) == ["O administrador da empresa bloqueou o acesso do suporte"]
    assert "url_entrada" not in recusa.context
    assert _acessos(moto.empresa) == 1


def test_plt_04_admin_muda_o_ciclo_pelo_servico(moto, relogio, dono):
    """CA-525-02: Moto Rápida ativa, FAT-0001 paga; em 10 nov o Dono muda para o anual, com
    motivo. Vale na próxima fatura (22 nov, anual, R$ 1.600,00), pelo `mudar_plano`, com o Dono
    e o motivo nas duas auditorias. Sem motivo, recusada; as recusas do serviço ficam no
    formulário."""
    pessoa, dispositivo = dono
    moto.pagar_fat_0001()
    moto.estado(status="ativa")
    relogio.em("2026-11-10 09:00")
    navegador = _admin(pessoa, dispositivo)
    pk = moto.empresa.pk
    profissional = Plano.objects.get(nome="Profissional")

    formulario = _post(navegador, {"action": "mudar_plano_ou_ciclo", "_selected_action": [pk]})
    assert formulario.status_code == 200
    assert formulario.context["form"].initial["ciclo"] == "mensal"
    assert _erros(_mudar(navegador, pk, profissional, "anual", "")) == [
        "Informe o motivo para mudar o plano ou o ciclo."
    ]
    assert _erros(_mudar(navegador, pk, profissional, "mensal", MOTIVO)) == [
        "Este já é o seu plano."
    ]
    assert not moto.recarregar().ciclo_proximo

    resposta = navegador.post(
        EMPRESAS_NO_ADMIN,
        {
            "action": "mudar_plano_ou_ciclo",
            "_selected_action": [pk],
            "aplicar": "1",
            "uso_unico": _abrir(navegador, "mudar_plano_ou_ciclo", pk),
            "plano": profissional.pk,
            "ciclo": "anual",
            "motivo": MOTIVO,
        },
        follow=True,
    )
    connection.set_schema_to_public()
    assert [str(m) for m in resposta.context["messages"]] == [
        "Moto Rápida: O plano Profissional anual vale a partir de 22 nov."
    ]
    empresa = moto.recarregar()
    assert (empresa.ciclo, empresa.ciclo_proximo, empresa.plano_proximo) == (
        "mensal",
        "anual",
        profissional,
    )
    corpo = moto.api().get(ASSINATURA).json()
    assert corpo["proxima_fatura"] == {
        "vencimento": "2026-11-22",
        "valor_centavos": 160000,
        "descricao": "Plano Profissional anual · nov 2026 a nov 2027",
    }
    for schema in ("public", moto.empresa.schema_name):
        evento = _eventos("empresa.mudar_ciclo", schema)[-1]
        assert (evento.ator_id, evento.motivo, evento.regra) == (pessoa.pk, MOTIVO, "PLT-04")

    # Outra mudança já agendada: a recusa do serviço, sem gravar nada.
    # O ciclo já agendado, pedido de novo: recusado, sem gravar nada (PLT-04).
    assert _erros(_mudar(navegador, pk, profissional, "anual", MOTIVO)) == [
        "O ciclo anual já está agendado a partir de 22 nov."
    ]
    assert len(_eventos("empresa.mudar_ciclo", "public")) == 1


def _agendar_o_anual(navegador: Client, moto: MotoRapida) -> Plano:
    profissional = Plano.objects.get(nome="Profissional")
    assert _mudar(navegador, moto.empresa.pk, profissional, "anual", MOTIVO).status_code == 302
    assert moto.recarregar().ciclo_proximo == "anual"
    return profissional


def _mensagens(resposta: Any) -> list[str]:
    return [str(m) for m in resposta.context["messages"]]


def test_plt_04_desfazer_ciclo_agendado_moto_rapida(moto, relogio, dono):
    """PLT-04, "Desfazer o ciclo agendado" (exemplo da regra): Moto Rápida, Profissional mensal,
    com o anual agendado a partir de 22 nov. O formulário mostra o agendado e abre nele; pedir de
    novo o anual é recusado; pedir o mensal, com motivo, desfaz. Nenhuma fatura muda, e a
    auditoria da plataforma grava `empresa.desfazer_ciclo` com quem, o motivo, o antes e o
    depois. Desfeito, pedir o mensal volta a ser "Este já é o seu plano."."""
    pessoa, dispositivo = dono
    moto.pagar_fat_0001()
    moto.estado(status="ativa")
    relogio.em("2026-11-10 09:00")
    navegador = _admin(pessoa, dispositivo)
    pk = moto.empresa.pk
    profissional = _agendar_o_anual(navegador, moto)
    faturas = list(FaturaAssinatura.objects.filter(empresa_id=pk).values_list("pk", "status"))

    formulario = _post(navegador, {"action": "mudar_plano_ou_ciclo", "_selected_action": [pk]})
    form = formulario.context["form"]
    assert form.agendado == "Ciclo anual agendado a partir de 22 nov."
    assert "Ciclo anual agendado a partir de 22 nov." in formulario.content.decode()
    assert (form.initial["plano"], form.initial["ciclo"]) == (profissional.pk, "anual")

    assert _erros(_mudar(navegador, pk, profissional, "anual", MOTIVO)) == [
        "O ciclo anual já está agendado a partir de 22 nov."
    ]
    assert _erros(_mudar(navegador, pk, profissional, "mensal", "")) == [
        "Informe o motivo para mudar o plano ou o ciclo."
    ]
    assert moto.recarregar().ciclo_proximo == "anual"

    resposta = navegador.post(
        EMPRESAS_NO_ADMIN,
        {
            "action": "mudar_plano_ou_ciclo",
            "_selected_action": [pk],
            "aplicar": "1",
            "uso_unico": _abrir(navegador, "mudar_plano_ou_ciclo", pk),
            "plano": profissional.pk,
            "ciclo": "mensal",
            "motivo": "Cliente desistiu do anual",
        },
        follow=True,
    )
    connection.set_schema_to_public()
    assert _mensagens(resposta) == [
        "Moto Rápida: A mudança para o anual foi desfeita. A empresa continua no mensal."
    ]
    empresa = moto.recarregar()
    assert (empresa.ciclo, empresa.ciclo_proximo, empresa.plano_proximo) == ("mensal", "", None)
    assert int(empresa.preco_contratado_centavos) == 16000
    novas = list(FaturaAssinatura.objects.filter(empresa_id=pk).values_list("pk", "status"))
    assert novas == faturas  # nenhuma fatura cancelada nem refeita
    assert moto.api().get(ASSINATURA).json()["plano_proximo"] is None

    eventos = _eventos("empresa.desfazer_ciclo", "public")
    assert len(eventos) == 1
    evento = eventos[0]
    assert (evento.ator_tipo, evento.ator_id, evento.motivo, evento.regra) == (
        "usuario",
        pessoa.pk,
        "Cliente desistiu do anual",
        "PLT-04",
    )
    assert evento.antes == {
        "plano": "Profissional",
        "ciclo": "anual",
        "vale_em": "2026-11-22",
        "preco_centavos": 160000,
    }
    assert evento.depois == {
        "plano": "Profissional",
        "ciclo": "mensal",
        "preco_contratado_centavos": 16000,
    }
    assert len(_eventos("empresa.desfazer_ciclo", moto.empresa.schema_name)) == 1

    # Sem nada agendado, o formulário abre no ciclo de hoje e o mensal é recusado.
    formulario = _post(navegador, {"action": "mudar_plano_ou_ciclo", "_selected_action": [pk]})
    assert formulario.context["form"].agendado == ""
    assert formulario.context["form"].initial["ciclo"] == "mensal"
    assert _erros(_mudar(navegador, pk, profissional, "mensal", MOTIVO)) == [
        "Este já é o seu plano."
    ]
    assert len(_eventos("empresa.desfazer_ciclo", "public")) == 1


def test_plt_04_desfazer_ciclo_recusado_depois_da_fatura(moto, relogio, dono):
    """PLT-04: em 17 nov a fatura de 22 nov sai no anual (R$ 1.600,00), e o desfazer é recusado
    com "A fatura de 22 nov já saiu no ciclo anual. A mudança não se desfaz mais."; a mudança
    continua agendada e a fatura fica como está."""
    pessoa, dispositivo = dono
    moto.pagar_fat_0001()
    moto.estado(status="ativa")
    relogio.em("2026-11-10 09:00")
    navegador = _admin(pessoa, dispositivo)
    pk = moto.empresa.pk
    profissional = _agendar_o_anual(navegador, moto)

    # Na véspera da geração, a fatura de 22 nov ainda não saiu: ainda se desfaz.
    relogio.em("2026-11-16 18:00")
    assert services.gerar_fatura_do_periodo(pk, date(2026, 11, 16)) is None
    agendado = services.ciclo_agendado(moto.recarregar())
    assert agendado is not None and not agendado.fatura_saiu

    relogio.em("2026-11-17 06:00")
    fatura = services.gerar_fatura_do_periodo(pk, date(2026, 11, 17))
    connection.set_schema_to_public()
    assert fatura is not None
    assert (fatura.vencimento, fatura.ciclo, fatura.valor_centavos) == (
        date(2026, 11, 22),
        "anual",
        160000,
    )

    relogio.em("2026-11-17 09:00")
    formulario = _post(navegador, {"action": "mudar_plano_ou_ciclo", "_selected_action": [pk]})
    assert formulario.context["form"].agendado == "Ciclo anual agendado a partir de 22 nov."
    assert _erros(_mudar(navegador, pk, profissional, "mensal", MOTIVO)) == [
        "A fatura de 22 nov já saiu no ciclo anual. A mudança não se desfaz mais."
    ]
    empresa = moto.recarregar()
    assert (empresa.ciclo, empresa.ciclo_proximo) == ("mensal", "anual")
    fatura.refresh_from_db()
    assert (fatura.status, fatura.ciclo, fatura.valor_centavos) == ("aberta", "anual", 160000)
    assert _eventos("empresa.desfazer_ciclo", "public") == []
    with pytest.raises(Conflito):
        services.desfazer_ciclo(empresa, MOTIVO)


def test_plt_04_desfazer_ciclo_no_teste(moto, relogio, dono):
    """PLT-04 no teste (a base do QA): com a FAT-0001 de 22 out ainda em aberto, o anual vale a
    partir da fatura seguinte, 22 nov; o formulário e a mensagem dizem 22 nov, e o desfazer
    vale até essa fatura sair."""
    pessoa, dispositivo = dono
    relogio.em("2026-10-10 09:00")
    navegador = _admin(pessoa, dispositivo)
    pk = moto.empresa.pk
    profissional = Plano.objects.get(nome="Profissional")
    resposta = navegador.post(
        EMPRESAS_NO_ADMIN,
        {
            "action": "mudar_plano_ou_ciclo",
            "_selected_action": [pk],
            "aplicar": "1",
            "uso_unico": _abrir(navegador, "mudar_plano_ou_ciclo", pk),
            "plano": profissional.pk,
            "ciclo": "anual",
            "motivo": MOTIVO,
        },
        follow=True,
    )
    connection.set_schema_to_public()
    assert _mensagens(resposta) == [
        "Moto Rápida: O plano Profissional anual vale a partir de 22 nov."
    ]
    assert moto.api().get(ASSINATURA).json()["plano_proximo"]["vale_em"] == "2026-11-22"
    formulario = _post(navegador, {"action": "mudar_plano_ou_ciclo", "_selected_action": [pk]})
    assert formulario.context["form"].agendado == "Ciclo anual agendado a partir de 22 nov."

    assert _erros(_mudar(navegador, pk, profissional, "mensal", "")) == [
        "Informe o motivo para mudar o plano ou o ciclo."
    ]
    mensagem = services.mudar_plano_pela_equipe(
        moto.recarregar(), profissional, "mensal", "Pedido do cliente"
    )
    assert mensagem == "A mudança para o anual foi desfeita. A empresa continua no mensal."
    assert not moto.recarregar().ciclo_proximo


def test_plt_04_desfazer_ciclo_isolado_por_empresa(moto, criar_empresa, relogio, dono):
    """O desfazer mexe só na empresa escolhida: o ciclo agendado da outra continua."""
    outra = criar_empresa(subdominio="outra", cnpj="11.222.333/0001-81", nome_exibicao="Outra")
    relogio.em("2026-10-10 09:00")
    profissional = Plano.objects.get(nome="Profissional")
    for empresa in (moto.recarregar(), Empresa.objects.get(pk=outra.pk)):
        services.mudar_plano(empresa, profissional, "anual", services.POR_EQUIPE, MOTIVO)
    services.desfazer_ciclo(moto.recarregar(), MOTIVO)
    assert not moto.recarregar().ciclo_proximo
    assert Empresa.objects.get(pk=outra.pk).ciclo_proximo == "anual"
    with schema_context(outra.schema_name):
        assert not EventoAuditoria.objects.filter(acao="empresa.desfazer_ciclo").exists()


def _reenviado(resposta: Any) -> None:
    """O reenvio volta ao formulário com o aviso, sem erro de campo e sem chamar o serviço."""
    assert resposta.status_code == 200
    assert resposta.context["aviso"] == FORMULARIO_JA_USADO
    assert FORMULARIO_JA_USADO in resposta.content.decode()
    assert not resposta.context["form"].is_bound
    assert "url_entrada" not in resposta.context


def test_plt_07_admin_reenvio_nao_abre_segundo_acesso(
    moto, relogio, dono, django_capture_on_commit_callbacks
):
    """B-01: F5 na página do link (o mesmo POST com aplicar=1) não cria um segundo
    `AcessoSuporte`, nem outro token, nem outro e-mail à Mariana; o primeiro segue o único.
    Sem nonce, ou com um nonce que não é o do formulário aberto, também não."""
    pessoa, dispositivo = dono
    relogio.em("2026-10-10 15:00")
    navegador = _admin(pessoa, dispositivo)
    pk = moto.empresa.pk
    dados = {
        "action": "entrar_como_suporte",
        "_selected_action": [pk],
        "aplicar": "1",
        "uso_unico": _abrir(navegador, "entrar_como_suporte", pk),
        "motivo": MOTIVO,
        "duracao_minutos": "60",
        "permissao": "ver",
    }
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        primeira = _post(navegador, dados)
        assert "url_entrada" in primeira.context
        reenvio = _post(navegador, dados)
    _reenviado(reenvio)
    # Os dados enviados voltam no formulário, para conferir e reenviar de propósito.
    assert reenvio.context["form"].initial["motivo"] == MOTIVO
    assert reenvio.context["form"].initial["duracao_minutos"] == "60"
    assert _acessos(moto.empresa) == 1
    assert len([m for m in mail.outbox if "o suporte entrou" in m.subject]) == 1
    assert len(_eventos("suporte.entrar", "public")) == 1

    # Sem nonce, ou com outro nonce: a mesma coisa.
    _reenviado(_post(navegador, {**dados, "uso_unico": ""}))
    _abrir(navegador, "entrar_como_suporte", pk)
    _reenviado(_post(navegador, {**dados, "uso_unico": "outro"}))
    assert _acessos(moto.empresa) == 1

    # Reenviar de propósito, pelo formulário novo da resposta, abre outro acesso.
    novo = reenvio.context["uso_unico"]
    assert novo and novo != dados["uso_unico"]
    assert "url_entrada" in _suporte(navegador, pk).context
    assert _acessos(moto.empresa) == 2


def test_plt_04_admin_reenvio_nao_muda_de_novo(moto, relogio, dono):
    """B-01 em "Mudar plano ou ciclo": o reenvio de uma página antiga não chama o
    `mudar_plano` de novo (sem outra auditoria), mesmo depois de a mudança ser desfeita."""
    pessoa, dispositivo = dono
    moto.pagar_fat_0001()
    moto.estado(status="ativa")
    relogio.em("2026-11-10 09:00")
    navegador = _admin(pessoa, dispositivo)
    pk = moto.empresa.pk
    profissional = Plano.objects.get(nome="Profissional")
    dados = {
        "action": "mudar_plano_ou_ciclo",
        "_selected_action": [pk],
        "aplicar": "1",
        "uso_unico": _abrir(navegador, "mudar_plano_ou_ciclo", pk),
        "plano": profissional.pk,
        "ciclo": "anual",
        "motivo": MOTIVO,
    }
    assert _post(navegador, dados).status_code == 302
    assert moto.recarregar().ciclo_proximo == "anual"
    Empresa.objects.filter(pk=pk).update(
        ciclo_proximo="", plano_proximo=None, preco_proximo_centavos=None
    )  # desfeita

    reenvio = _post(navegador, dados)
    _reenviado(reenvio)
    assert reenvio.context["form"].initial["ciclo"] == "anual"
    assert not moto.recarregar().ciclo_proximo
    assert len(_eventos("empresa.mudar_ciclo", "public")) == 1


def test_plt_07_plt_04_so_o_dono_ve_as_acoes(moto, relogio, equipe):
    """Quem entra no Admin sem ser o dono não vê nem roda as ações (`plataforma.md`)."""
    pessoa, dispositivo = equipe["Paula Andrade"]  # financeiro
    Usuario.objects.filter(pk=pessoa.pk).update(is_staff=True, is_superuser=True)
    pessoa.refresh_from_db()
    relogio.em("2026-10-10 15:00")
    navegador = _admin(pessoa, dispositivo)
    lista = navegador.get(EMPRESAS_NO_ADMIN)
    connection.set_schema_to_public()
    seletor = lista.context["action_form"]
    acoes = dict(seletor.fields["action"].choices) if seletor else {}
    assert "entrar_como_suporte" not in acoes and "mudar_plano_ou_ciclo" not in acoes
    resposta = _suporte(navegador, moto.empresa.pk)
    assert "url_entrada" not in (resposta.context or {})
    assert _acessos(moto.empresa) == 0
    _mudar(navegador, moto.empresa.pk, Plano.objects.get(nome="Profissional"), "anual", MOTIVO)
    assert not moto.recarregar().ciclo_proximo
