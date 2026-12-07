"""T-525 leva 1 · backend do painel da plataforma (`docs/api/plataforma.md`, "Painel da
plataforma · leva 1"; ADR 0046).

Login e sessão (A1, A2, M1, M2, M4, B3), menu e contadores, Visão geral (`PLT-10`, `IMP-05`),
detalhe e lista (T-236), acesso de suporte e indicadores da auditoria.

Caso da `PLT-10` (`docs/regras/dados-de-teste.md`, "Indicadores da plataforma em 07 out"): as 5
empresas do seed no mensal, Pedalada `ativa` (Essencial, R$ 130,00), Roda Vida `inadimplente`
(Profissional, R$ 160,00), Moto Rápida, Vento Sul e Estrada Fácil `em_teste`; a foto de 01 out
com 2 pagantes: receita R$ 290,00, 2 pagantes, 3 em teste, 1 inadimplente, taxa "0.00".
"""

from datetime import date, datetime, timedelta
from typing import Any

import pytest
from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.core import mail
from django.core.management import call_command
from django.db import connection
from django.test import Client, override_settings
from django.utils import timezone

from apps.auditoria.models import EventoAuditoria
from apps.contas.models import Sessao, StatusUsuario, TipoSessao, Usuario
from apps.contas.services import convidar_equipe_plataforma
from apps.plataforma import selectors
from apps.plataforma.models import (
    Empresa,
    FaturaAssinatura,
    FotoMensalPlataforma,
    Plano,
    UsoEmpresa,
)
from apps.plataforma.services import fotografar_mes
from comum import relogio as relogio_do_giro
from comum.autenticacao import COOKIE_REFRESH
from comum.estados import transicionar

from .conftest import HOST_PLATAFORMA, SENHA, cliente, codigo_atual, entrar, liberar_codigo

ENTRAR = "/api/plataforma/auth/entrar/"
RENOVAR = "/api/plataforma/auth/renovar/"
RECONFIRMAR = "/api/plataforma/auth/2fa/reconfirmar/"
EU = "/api/plataforma/auth/eu/"
VISAO_GERAL = "/api/plataforma/visao-geral/"


def _login(pessoa: Any, dispositivo: Any, **extra: Any) -> tuple[Any, str]:
    """O navegador (com o cookie do refresh) e o access."""
    liberar_codigo(dispositivo)
    navegador = cliente(HOST_PLATAFORMA)
    resposta = navegador.post(
        ENTRAR,
        {"email": pessoa.email, "senha": SENHA, "codigo": codigo_atual(dispositivo), **extra},
        format="json",
    )
    assert resposta.status_code == 200, resposta.content
    return navegador, resposta.json()["access"]


def _renovar(navegador: Any) -> Any:
    return navegador.post(RENOVAR, HTTP_X_REQUESTED_WITH="giro")


def _api(token: str) -> Any:
    return cliente(HOST_PLATAFORMA, token)


def _ultimo(acao: str) -> EventoAuditoria:
    evento = EventoAuditoria.objects.filter(acao=acao).order_by("-id").first()
    assert evento is not None, acao
    return evento


# --- Login e sessão ---


def test_plt_08_sessao_do_painel_sem_30_dias(equipe, relogio, relogio_jwt):
    """A2: o `aparelho` é ignorado; 1 hora sem `renovar` derruba; o teto de 12 horas do login não
    se estende com o uso."""
    pessoa, dispositivo = equipe["Você"]
    relogio.em("2026-10-07 09:00")
    navegador, _ = _login(pessoa, dispositivo, aparelho="celular")
    sessao = Sessao.objects.filter(usuario=pessoa).latest("id")
    assert sessao.tipo == TipoSessao.PAINEL
    assert sessao.expira_em - sessao.ultimo_uso == timedelta(hours=1)
    assert sessao.teto_em is not None
    assert sessao.teto_em - sessao.ultimo_uso == timedelta(hours=12)

    relogio.em("2026-10-07 09:59")
    assert _renovar(navegador).status_code == 200
    relogio.em("2026-10-07 11:00")  # 61 minutos sem renovar
    assert _renovar(navegador).json()["codigo"] == "sessao_encerrada"

    relogio.em("2026-10-08 08:00")
    navegador, _ = _login(pessoa, dispositivo)
    momento = datetime(2026, 10, 8, 8, 0)
    while momento < datetime(2026, 10, 8, 19, 40):
        momento += timedelta(minutes=50)
        relogio.em(momento.strftime("%Y-%m-%d %H:%M"))
        assert _renovar(navegador).status_code == 200, momento
    relogio.em("2026-10-08 20:00")  # 12 horas depois do login, mesmo em uso
    assert _renovar(navegador).json()["codigo"] == "sessao_encerrada"


def test_plt_08_trocar_senha_encerra_painel_e_admin(
    equipe, relogio, relogio_jwt, django_capture_on_commit_callbacks
):
    """M4: a senha nova encerra as sessões do painel e as do Django no `public` (Admin), por
    qualquer caminho; desativar também."""
    pessoa, dispositivo = equipe["Você"]
    relogio.em("2026-10-07 09:00")
    _login(pessoa, dispositivo)
    admin = SessionStore()
    admin[SESSION_KEY] = str(pessoa.pk)
    admin.create()
    with django_capture_on_commit_callbacks(execute=True):
        pessoa.set_password("outra-senha-forte-2026")
        pessoa.save()
        # B1 (revisão da segurança): no commit, a conexão pode estar no schema de uma empresa.
        connection.set_tenant(Empresa.objects.get(schema_name="empresa_a"))
    connection.set_schema_to_public()
    assert not Sessao.objects.filter(usuario=pessoa, revogada_em__isnull=True).exists()
    encerrar = _ultimo("sessao.encerrar")
    assert encerrar.depois["motivo_revogacao"] == "senha_alterada"
    assert encerrar.regra == "PLT-08"  # B3: a equipe da plataforma não segue a USR-06
    assert not Session.objects.filter(pk=admin.session_key).exists()

    diego, dispositivo_diego = equipe["Diego Santos"]
    _login(diego, dispositivo_diego)
    with django_capture_on_commit_callbacks(execute=True):
        transicionar(diego, StatusUsuario.DESATIVADO, acao="usuario.desativar", regra="USR-04")
    assert not Sessao.objects.filter(usuario=diego, revogada_em__isnull=True).exists()
    assert _ultimo("sessao.encerrar").regra == "PLT-08"


def _errar_codigo(pessoa: Any, vezes: int) -> Any:
    resposta = None
    for _ in range(vezes):
        resposta = cliente(HOST_PLATAFORMA).post(
            ENTRAR, {"email": pessoa.email, "senha": SENHA, "codigo": "000000"}, format="json"
        )
    return resposta


def _errar_no_admin(pessoa: Any) -> None:
    Client(HTTP_HOST=HOST_PLATAFORMA, REMOTE_ADDR="10.0.0.5", HTTP_USER_AGENT="pytest").post(
        "/admin/login/",
        {"username": pessoa.email, "password": SENHA, "otp_token": "000000", "next": "/admin/"},
    )
    connection.set_schema_to_public()


def test_plt_08_painel_e_admin_contam_as_mesmas_tentativas(
    equipe, relogio, django_capture_on_commit_callbacks
):
    """2 códigos errados no painel e 1 no Admin bloqueiam os dois por 15 minutos (`PLT-08`)."""
    pessoa, _ = equipe["Você"]
    relogio.em("2026-10-07 09:00")
    with django_capture_on_commit_callbacks(execute=True):
        _errar_codigo(pessoa, 2)
        _errar_no_admin(pessoa)
    pessoa.refresh_from_db()
    assert pessoa.bloqueado_ate is not None
    assert _errar_codigo(pessoa, 1).json()["codigo"] == "PLT-08"


def test_plt_08_canal_no_evento_de_login(equipe, relogio, django_capture_on_commit_callbacks):
    """B3: `usuario.entrar`, `usuario.entrar_falhou` e `usuario.bloqueado` dizem o canal."""
    pessoa, dispositivo = equipe["Você"]
    diego, _ = equipe["Diego Santos"]
    relogio.em("2026-10-07 09:00")
    _login(pessoa, dispositivo)
    assert _ultimo("usuario.entrar").depois["canal"] == "painel"
    _errar_codigo(pessoa, 1)
    assert _ultimo("usuario.entrar_falhou").depois["canal"] == "painel"
    cliente(HOST_PLATAFORMA).post(
        ENTRAR, {"email": "ninguem@giro.example", "senha": SENHA}, format="json"
    )
    assert _ultimo("usuario.entrar_falhou").depois == {"canal": "painel"}
    with django_capture_on_commit_callbacks(execute=True):
        for _ in range(3):
            _errar_no_admin(diego)
    assert _ultimo("usuario.entrar_falhou").depois["canal"] == "admin"
    assert _ultimo("usuario.bloqueado").depois["canal"] == "admin"


def test_plt_08_bloqueio_avisa_o_dono(equipe, relogio, django_capture_on_commit_callbacks):
    """M1: cada bloqueio vai por e-mail aos donos ativos (e-mail, canal, IP /24 e fim)."""
    diego, _ = equipe["Diego Santos"]
    relogio.em("2026-10-07 09:00")
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        assert _errar_codigo(diego, 3).json()["codigo"] == "PLT-08"
    avisos = [m for m in mail.outbox if "bloqueado" in m.subject]
    assert [m.to for m in avisos] == [["dono@girolocadoras.com.br"]]
    assert avisos[0].subject == "Giro: acesso da equipe bloqueado por tentativas erradas"
    assert avisos[0].body.splitlines() == [
        f"O acesso de {diego.email} foi bloqueado por 15 minutos.",
        "Onde: painel da plataforma",
        "IP: 10.0.0.0/24",
        "Bloqueado até: 07/10/2026 09:15",
        "Se não foi essa pessoa tentando entrar, confira a auditoria da plataforma. Para destravar "
        "antes dos 15 minutos, rode no servidor: python manage.py destravar_login_plataforma "
        f"{diego.email}.",
    ]


def test_plt_08_destravar_pelo_servidor(equipe, relogio):
    """M2: o comando zera as duas contagens e grava o evento de segurança."""
    diego, dispositivo = equipe["Diego Santos"]
    relogio.em("2026-10-07 09:00")
    _errar_codigo(diego, 3)
    call_command("destravar_login_plataforma", diego.email.upper())
    diego.refresh_from_db()
    assert (diego.bloqueado_ate, diego.senhas_erradas, diego.tentativas_erradas) == (None, 0, 0)
    evento = _ultimo("usuario.destravar")
    assert (evento.categoria, evento.regra) == ("seguranca", "PLT-08")
    _login(diego, dispositivo)


def test_plt_08_token_de_empresa_no_host_admin_401(criar_empresa, equipe):
    """O token emitido no schema de uma empresa não serve no host admin (ADR 0046, item 2)."""
    from django_tenants.utils import tenant_context

    from comum.autenticacao import emitir_tokens

    empresa = criar_empresa()
    with tenant_context(empresa):
        usuario = Usuario.objects.create_user(
            "a@empresa.com", SENHA, nome="A", perfil="administrador"
        )
        token = str(emitir_tokens(usuario).access_token)
    connection.set_schema_to_public()
    assert _api(token).get(EU).status_code == 401


def test_plt_08_reconfirmar_na_plataforma(equipe, relogio, relogio_jwt):
    """A1: o código certo devolve um access novo da mesma sessão; o errado, 401 e conta."""
    pessoa, dispositivo = equipe["Você"]
    relogio.em("2026-10-07 09:00")
    _, access = _login(pessoa, dispositivo)
    errado = _api(access).post(RECONFIRMAR, {"codigo": "000000"}, format="json")
    assert errado.json()["codigo"] == "credenciais_invalidas"
    assert errado.status_code == 401
    pessoa.refresh_from_db()
    assert pessoa.tentativas_erradas == 1
    liberar_codigo(dispositivo)
    certo = _api(access).post(RECONFIRMAR, {"codigo": codigo_atual(dispositivo)}, format="json")
    assert certo.status_code == 200 and "no-store" in certo["Cache-Control"]
    assert COOKIE_REFRESH not in certo.cookies
    assert _ultimo("usuario.reconfirmar_2fa").regra == "USR-02"


def test_plt_07_suporte_pede_2fa_recente(equipe, criar_empresa, relogio, relogio_jwt):
    """A1: com mais de 15 minutos do login, "Entrar como suporte" pede a reconfirmação; depois
    dela, o mesmo pedido abre o acesso. `chamado_id` não faz parte do corpo."""
    pessoa, dispositivo = equipe["Você"]
    empresa = criar_empresa()
    connection.set_schema_to_public()
    relogio.em("2026-10-07 09:00")
    navegador, _ = _login(pessoa, dispositivo)
    rota = f"/api/plataforma/empresas/{empresa.pk}/acessos-suporte/"
    corpo = {"motivo": "Chamado 1042", "duracao_minutos": 30, "permissao": "ver"}
    relogio.em("2026-10-07 09:16")
    access = _renovar(navegador).json()["access"]  # a rotação não renova o `auth_time`
    recusa = _api(access).post(rota, corpo, format="json")
    assert recusa.status_code == 403 and recusa.json()["codigo"] == "2fa_recente"
    liberar_codigo(dispositivo)
    novo = _api(access).post(RECONFIRMAR, {"codigo": codigo_atual(dispositivo)}, format="json")
    aberto = _api(novo.json()["access"]).post(rota, {**corpo, "chamado_id": 7}, format="json")
    assert aberto.status_code == 201, aberto.content
    assert aberto["Cache-Control"] == "no-store"  # o link de uso único (achado do QA, T-525)


def test_plt_07_acesso_sem_chamado_id():
    """`chamado_id` saiu do corpo da rota (PLT-07, "Sem chamados no Giro")."""
    from apps.plataforma.api.suporte import AbrirAcessoSerializer

    assert "chamado_id" not in AbrirAcessoSerializer().fields


def test_plt_09_link_do_convite_da_equipe(publico):
    """O link do convite da equipe abre a página do painel, na raiz do host admin (ADR 0046,
    item 3 e adendo de 07 dez 2026)."""
    _, link = convidar_equipe_plataforma("larissa@giro.example", "suporte", "Larissa Melo")
    assert link.startswith(f"https://{HOST_PLATAFORMA}/convite#") or (
        "admin.localhost" in link and "/convite#" in link
    )
    assert "/plataforma/" not in link


# --- Menu e contadores ---


def _menu(token: str) -> list[str]:
    navegacao = _api(token).get(EU).json()["navegacao"]
    assert navegacao["inicio"] == {"rota": "/"}
    return [i["chave"] for grupo in navegacao["menu"] for i in grupo["itens"]]


def test_plt_09_menu_da_plataforma(equipe, relogio, relogio_jwt):
    relogio.em("2026-10-07 09:00")
    dono = entrar(*equipe["Você"])
    # As telas da leva 1; as da leva 2 (`cobranca`, `cancelamentos`) estão em
    # test_plt_09_menu_da_leva_2.
    with override_settings(GIRO_TELAS_PLATAFORMA=["visao_geral", "empresas", "auditoria"]):
        assert _menu(dono) == ["visao_geral", "empresas", "auditoria"]
        assert _menu(entrar(*equipe["Diego Santos"])) == ["visao_geral", "empresas"]
        contadores = _api(dono).get("/api/plataforma/contadores/").json()
        assert set(contadores["contadores"]) == {"empresas"}
    with override_settings(GIRO_TELAS_PLATAFORMA=["visao_geral", "empresas"]):
        assert "auditoria" not in _menu(dono)


# --- Visão geral (PLT-10, IMP-05) ---


@pytest.fixture(autouse=True)
def _so_as_empresas_do_teste(db: Any) -> None:
    """As empresas A e B do isolamento (criadas uma vez por sessão, ficam no banco) saem das
    contas da Visão geral e da lista; o rollback do teste as devolve."""
    Empresa.objects.filter(schema_name__in=("empresa_a", "empresa_b")).update(schema_pronto_em=None)


_cnpj = iter(range(10_000_000, 99_999_999))


def _empresa(nome: str, status: str, plano: Plano, **campos: Any) -> Empresa:
    """Linha de empresa no `public`, sem schema: a Visão geral não entra em nenhum."""
    numero = next(_cnpj)
    sub = f"e{numero}"
    dados = {
        "schema_name": sub,
        "subdominio": sub,
        "cnpj": f"{numero:08d}000100",
        "nome_exibicao": nome,
        "razao_social": nome,
        "plano": plano,
        "status": status,
        "ciclo": "mensal",
        "preco_contratado_centavos": plano.preco_mensal_centavos,
        "schema_pronto_em": timezone.now(),
        **campos,
    }
    (empresa,) = Empresa.objects.bulk_create([Empresa(**dados)])
    return empresa


def _caso_do_seed(planos: dict[str, Plano]) -> dict[str, Empresa]:
    return {
        "pedalada": _empresa("Pedalada Motos", "ativa", planos["Essencial"]),
        "rodavida": _empresa("Roda Vida Locações", "inadimplente", planos["Profissional"]),
        **{
            nome: _empresa(nome, "em_teste", planos["Profissional"])
            for nome in ("Moto Rápida", "Vento Sul", "Estrada Fácil")
        },
    }


def _fatura(empresa: Empresa, status: str, vencimento: date) -> None:
    assert empresa.plano is not None
    FaturaAssinatura.objects.bulk_create(
        [
            FaturaAssinatura(
                empresa=empresa,
                numero=1,
                codigo=f"FAT-{empresa.pk}",
                tipo="mensalidade",
                competencia=vencimento.replace(day=1),
                periodo_inicio=vencimento,
                periodo_fim=vencimento + timedelta(days=30),
                plano=empresa.plano,
                ciclo="mensal",
                valor_centavos=empresa.preco_contratado_centavos,
                vencimento=vencimento,
                status=status,
            )
        ]
    )


def test_plt_10_receita_recorrente(equipe, planos, relogio, relogio_jwt):
    """O caso dos dados de teste; depois o anual (÷ 12), o cancelamento marcado (ainda conta) e
    a apagada (fora)."""
    relogio.em("2026-10-07 09:00")
    _caso_do_seed(planos)
    FotoMensalPlataforma.objects.create(
        mes=date(2026, 10, 1),
        empresas_pagantes=2,
        receita_recorrente_centavos=29000,
        tirada_em=timezone.now(),
    )
    dono = entrar(*equipe["Você"])
    corpo = _api(dono).get(VISAO_GERAL).json()
    assert corpo["mes"] == "2026-10-01"
    assert corpo["receita_recorrente"] == {"valor_centavos": 29000, "empresas_pagantes": 2}
    assert corpo["em_teste"]["empresas"] == 3
    assert corpo["inadimplentes"]["empresas"] == 1
    assert corpo["cancelamentos"] == {"no_mes": 0, "taxa_percentual": "0.00"}

    profissional = planos["Profissional"]
    _empresa("Anual", "ativa", profissional, ciclo="anual", preco_contratado_centavos=160000)
    _empresa("Saindo", "ativa", planos["Essencial"], acesso_ate=date(2026, 10, 29))
    _empresa("Apagada", "inadimplente", profissional, apagada_em=timezone.now())
    _empresa("Suspensa", "suspensa", profissional)
    # 290,00 + 133,333... + 130,00 = 553,33
    assert selectors.indicadores() == selectors.Indicadores(4, 55333)


def test_plt_10_taxa_de_cancelamento_pela_foto(equipe, planos, relogio, relogio_jwt):
    """2 cancelamentos no mês sobre 125 pagantes da foto = "1.60"; a que cancelou no teste sem
    pagar não conta; sem a foto, `null`."""
    relogio.em("2026-10-20 09:00")
    profissional = planos["Profissional"]
    agora = relogio_do_giro.agora()
    for nome in ("A", "B"):
        cancelada = _empresa(nome, "cancelada", profissional, cancelada_em=agora)
        _fatura(cancelada, "paga", date(2026, 9, 1))
    _empresa("No teste", "cancelada", profissional, cancelada_em=agora)
    _empresa("Setembro", "cancelada", profissional, cancelada_em=agora - timedelta(30))
    dono = entrar(*equipe["Você"])
    assert _api(dono).get(VISAO_GERAL).json()["cancelamentos"] == {
        "no_mes": 2,
        "taxa_percentual": None,
    }
    FotoMensalPlataforma.objects.create(
        mes=date(2026, 10, 1),
        empresas_pagantes=125,
        receita_recorrente_centavos=0,
        tirada_em=timezone.now(),
    )
    assert _api(dono).get(VISAO_GERAL).json()["cancelamentos"]["taxa_percentual"] == "1.60"


def test_plt_10_foto_do_mes_idempotente(planos, publico, relogio):
    relogio.em("2026-10-01 00:10")
    _caso_do_seed(planos)
    foto, tirada = fotografar_mes()
    assert tirada and (foto.mes, foto.empresas_pagantes, foto.receita_recorrente_centavos) == (
        date(2026, 10, 1),
        2,
        29000,
    )
    _empresa("Nova", "ativa", planos["Essencial"])
    relogio.em("2026-10-02 00:10")
    de_novo, tirada = fotografar_mes()
    assert not tirada and de_novo.pk == foto.pk and de_novo.empresas_pagantes == 2
    assert FotoMensalPlataforma.objects.count() == 1


def test_imp_05_funil_da_visao_geral(equipe, planos, relogio, relogio_jwt):
    """23 em teste: 23 → 19 → 17 → 11 → 8 (`IMP-05`, sem a etapa Preços)."""
    relogio.em("2026-10-07 09:00")
    etapas = {"marca": 4, "filial": 2, "dados": 6, "primeira_locacao": 3, "concluida": 8}
    for etapa, quantas in etapas.items():
        for _ in range(quantas):
            _empresa(etapa, "em_teste", planos["Profissional"], etapa_implantacao=etapa)
    corpo = _api(entrar(*equipe["Você"])).get(VISAO_GERAL).json()
    assert [e["empresas"] for e in corpo["funil"]["etapas"]] == [23, 19, 17, 11, 8]
    assert corpo["em_teste"] == {"empresas": 23, "com_primeira_locacao": 8}


def test_plt_09_visao_geral_sem_numeros_financeiros(equipe, planos, relogio, relogio_jwt):
    """Sem `cobranca_e_faturas`, os números financeiros vêm nulos e sem o cartão das atrasadas;
    o cartão das atrasadas diz quantas suspendem em 3 dias."""
    relogio.em("2026-10-20 09:00")
    for vencimento in (date(2026, 10, 6), date(2026, 10, 9)):  # D+15 em 21 e 24 out
        _fatura(_empresa("Atrasada", "inadimplente", planos["Essencial"]), "atrasada", vencimento)
    suporte = _api(entrar(*equipe["Diego Santos"])).get(VISAO_GERAL).json()
    assert (suporte["receita_recorrente"], suporte["inadimplentes"]) == (None, None)
    assert suporte["cancelamentos"] is None
    assert [c["codigo"] for c in suporte["precisam_de_voce"]] == [
        "implantacao_parada",
        "perto_do_limite",
    ]
    dono = _api(entrar(*equipe["Você"])).get(VISAO_GERAL).json()
    assert dono["inadimplentes"] == {"empresas": 2, "suspendem_em_3_dias": 1}
    atrasadas = dono["precisam_de_voce"][1]
    assert (atrasadas["empresas"], atrasadas["detalhe"]) == (2, "1 será suspensa em 3 dias")
    lista = _api(entrar(*equipe["Você"])).get("/api/plataforma/empresas/?codigo=fatura_atrasada")
    assert len(lista.json()["resultados"]) == 2
    assert lista.json()["contagens"]["pagantes"] == 2
    invalido = _api(entrar(*equipe["Você"])).get("/api/plataforma/empresas/?codigo=xyz")
    assert invalido.status_code == 400


# --- Detalhe e lista ---


def test_plt_07_acao_entrar_como_suporte_no_detalhe(equipe, planos, relogio, relogio_jwt):
    relogio.em("2026-10-07 09:00")
    empresa = _empresa("Moto Rápida", "em_teste", planos["Profissional"])
    UsoEmpresa.objects.create(empresa=empresa)
    rota = f"/api/plataforma/empresas/{empresa.pk}/"
    dono = entrar(*equipe["Você"])

    def acoes(token: str) -> dict[str, bool]:
        resultado: dict[str, bool] = _api(token).get(rota).json()["acoes"]
        return resultado

    assert acoes(dono)["entrar_como_suporte"] is True  # as outras: leva 2
    assert not acoes(entrar(*equipe["Paula Andrade"]))["entrar_como_suporte"]  # financeiro
    Empresa.objects.filter(pk=empresa.pk).update(suporte_bloqueado=True)
    assert not acoes(dono)["entrar_como_suporte"]
    cancelada = _empresa("Saiu", "cancelada", planos["Profissional"])
    UsoEmpresa.objects.create(empresa=cancelada)
    rota = f"/api/plataforma/empresas/{cancelada.pk}/"
    assert not acoes(dono)["entrar_como_suporte"]


def test_plt_07_detalhe_sem_chamados(equipe, planos, relogio, relogio_jwt):
    relogio.em("2026-10-07 09:00")
    empresa = _empresa("Moto Rápida", "em_teste", planos["Profissional"])
    corpo = _api(entrar(*equipe["Você"])).get(f"/api/plataforma/empresas/{empresa.pk}/").json()
    assert "chamados_abertos" not in corpo
    assert (corpo["apagada"], corpo["ja_foi_cliente"]) == (False, None)


def test_aud_08_empresa_apagada_na_lista_e_no_detalhe(equipe, planos, relogio, relogio_jwt):
    relogio.em("2027-01-20 09:00")
    apagada = _empresa(
        "",
        "cancelada",
        planos["Profissional"],
        apagada_em=relogio_do_giro.agora(),
        cidade="Fortaleza",
        uf="CE",
    )
    nova = _empresa("De volta", "ativa", planos["Profissional"], empresa_anterior=apagada)
    dono = _api(entrar(*equipe["Você"]))
    linhas = {e["id"]: e for e in dono.get("/api/plataforma/empresas/").json()["resultados"]}
    linha = linhas[apagada.pk]
    assert (linha["nome_exibicao"], linha["apagada"], linha["uso"]) == (None, True, None)
    assert linha["cnpj"] == apagada.cnpj and linha["situacao"]["rotulo"] == "Dados apagados"
    assert linhas[nova.pk]["ja_foi_cliente"] is True
    detalhe = dono.get(f"/api/plataforma/empresas/{apagada.pk}/").json()
    assert detalhe["apagada"] is True
    assert [detalhe[c] for c in ("razao_social", "nome_exibicao", "responsavel", "uso")] == [
        None
    ] * 4
    assert detalhe["implantacao"] is None and not any(detalhe["acoes"].values())
    assert dono.get(f"/api/plataforma/empresas/{nova.pk}/").json()["ja_foi_cliente"] == {
        "empresa_id": apagada.pk,
        "apagada_em": "2027-01-20",
    }


# --- Auditoria ---


def test_aud_02_filtro_empresa_pela_busca_de_empresas(equipe, planos, relogio, relogio_jwt):
    """T-525, leva 1: o filtro "Empresa" da auditoria busca pelo `GET empresas/?busca=`, e o id
    achado filtra os eventos por `?empresa=` (`plataforma.md`, "Auditoria da plataforma")."""
    relogio.em("2026-10-07 09:00")
    roda = _empresa("Roda Vida Locações", "inadimplente", planos["Profissional"])
    _empresa("Pedalada Motos", "ativa", planos["Essencial"])
    EventoAuditoria.objects.create(
        ator_tipo="sistema",
        ator_nome="Sistema",
        acao="empresa.reativar",
        categoria="configuracoes",
        objeto_tipo="empresa",
        objeto_id=roda.pk,
    )
    dono = _api(entrar(*equipe["Você"]))
    achadas = dono.get("/api/plataforma/empresas/", {"busca": "roda", "ordem": "nome"}).json()
    assert [(e["id"], e["nome_exibicao"]) for e in achadas["resultados"]] == [
        (roda.pk, "Roda Vida Locações")
    ]
    eventos = dono.get("/api/plataforma/auditoria/eventos/", {"empresa": roda.pk}).json()
    assert [e["empresa"]["id"] for e in eventos["resultados"]] == [roda.pk]


@pytest.mark.usefixtures("relogio_jwt")
def test_aud_02_indicadores_da_plataforma_com_os_momentos(equipe, relogio):
    """Em 2027, depois de qualquer evento que a suíte deixe no banco com a hora real (o evento
    de auditoria não se apaga): antes do bloqueio, nenhum momento é de hoje."""
    relogio.em("2027-03-10 09:00")
    dono = _api(entrar(*equipe["Você"]))
    indicadores = dono.get("/api/plataforma/auditoria/eventos/").json()["indicadores"]
    assert indicadores["logins_bloqueados_hoje"] == 0
    for momento in ("ultimo_login_bloqueado_em", "ultima_mudanca_de_preco_em"):
        assert indicadores[momento] is None or indicadores[momento] < "2027-03-10", momento
    relogio.em("2027-03-10 10:00")
    _errar_codigo(equipe["Diego Santos"][0], 3)
    dono = _api(entrar(*equipe["Você"]))  # o access dura 5 minutos
    indicadores = dono.get("/api/plataforma/auditoria/eventos/").json()["indicadores"]
    assert indicadores["logins_bloqueados_hoje"] == 1
    assert indicadores["ultimo_login_bloqueado_em"].startswith("2027-03-10T13:00")
