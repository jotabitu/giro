"""T-525, rodada de planos, PR 2 do backend: planos pelo painel (`PLT-21`, `PLT-11`, `PLT-12`,
`PLT-09`, `PLT-05`; ADR 0047, itens 3 e 4; CA-525-28 a 35; B-1 e B-2 da Segurança no #836).

Os planos são os da migração (Essencial R$ 130,00, Profissional R$ 160,00, Completo R$ 899,00
fora da venda), com os textos do catálogo e o selo no Profissional.
"""

from typing import Any

import pytest
from django.db import connection
from django.test import override_settings

from apps.auditoria.models import EventoAuditoria
from apps.plataforma import services
from apps.plataforma.models import Empresa, FaturaAssinatura, PedidoCompra, Plano

from .conftest import HOST_PLATAFORMA, cliente, entrar
from .test_t435_compra_publica import BASE, _cnpj
from .test_t435_compra_publica import _api as _api_publica
from .test_t435_compra_publica import _corpo as _corpo_da_compra
from .test_t525_l1_painel import _login, _renovar
from .test_t525_l2_empresa import EMPRESAS, _corpo_da_criacao

PLANOS = "/api/plataforma/planos/"
CNPJ_NOVO = "11222333000181"


@pytest.fixture(autouse=True)
def _so_as_empresas_do_teste(db: Any) -> None:
    """As empresas A e B do isolamento (criadas uma vez por sessão) saem da conta das empresas
    no plano; o rollback do teste as devolve."""
    Empresa._base_manager.filter(schema_name__in=("empresa_a", "empresa_b")).update(
        status="cancelada"
    )


@pytest.fixture
def dono(equipe, relogio, relogio_jwt) -> Any:
    relogio.em("2026-10-07 09:00")
    return _api(equipe, "Você")


def _api(equipe: Any, nome: str) -> Any:
    return cliente(HOST_PLATAFORMA, entrar(*equipe[nome]))


def _plano(nome: str) -> Plano:
    return Plano.objects.get(nome=nome)


def _detalhe(api: Any, nome: str) -> dict[str, Any]:
    resposta = api.get(f"{PLANOS}{_plano(nome).pk}/")
    assert resposta.status_code == 200, resposta.content
    corpo: dict[str, Any] = resposta.json()
    return corpo


def _patch(api: Any, qual: str, **campos: Any) -> Any:
    atualizado_em = _detalhe(api, qual)["atualizado_em"]
    return api.patch(
        f"{PLANOS}{_plano(qual).pk}/", {**campos, "atualizado_em": atualizado_em}, format="json"
    )


def _eventos(acao: str) -> list[EventoAuditoria]:
    return list(EventoAuditoria.objects.filter(acao=acao).order_by("id"))


def _novo(**mudar: Any) -> dict[str, Any]:
    """CA-525-34: "Frota grande", em branco."""
    return {
        "nome": "Frota grande",
        "preco_mensal_centavos": 30000,
        "meses_cobrados_no_anual": 10,
        "limite_veiculos": 300,
        "limite_filiais": 5,
        "limite_usuarios": 20,
        "recursos": [
            "locacoes_vistoria",
            "contas_receber",
            "contrato_digital",
            "manutencao_despesas",
            "recebimento_parceiro",
        ],
        "a_venda": False,
        **mudar,
    }


# --- Ver os planos, menu e permissão (CA-525-28, PLT-09) ---


def test_plt_11_lista_de_planos_com_textos_e_rotulos(dono, criar_empresa, planos):
    criar_empresa()
    corpo = dono.get(PLANOS).json()
    assert [p["nome"] for p in corpo["resultados"]] == ["Essencial", "Profissional", "Completo"]
    essencial, profissional, completo = corpo["resultados"]
    assert (profissional["empresas_no_plano"], essencial["empresas_no_plano"]) == (1, 0)
    assert (profissional["destaque"], profissional["a_venda"], completo["a_venda"]) == (
        True,
        True,
        False,
    )
    assert profissional["inclui"] == [
        "Tudo do Essencial, mais despesas",
        "Pix e boleto automáticos",
    ]
    assert profissional["descricao"] == "Para locadoras com equipe e mais de uma loja."
    assert profissional["preco_anual_centavos"] == 160000 and profissional["atualizado_em"]
    assert corpo["rotulos_recursos"]["recebimento_parceiro"] == "Pix e boleto automáticos"
    assert corpo["rotulos_recursos"]["vitrine"] == "Vitrine de vendas"


def test_plt_09_so_o_dono_edita_planos(equipe, relogio, relogio_jwt, planos):
    relogio.em("2026-10-07 09:00")
    rota = f"{PLANOS}{planos['Profissional'].pk}/"
    for nome in ("Diego Santos", "Paula Andrade", "Caio Ribeiro"):
        api = _api(equipe, nome)
        assert api.get(PLANOS).status_code == 200  # `ver_empresas`, como na fase 1
        for resposta in (
            api.get(rota),
            api.post(PLANOS, _novo(), format="json"),
            api.patch(rota, {"preco_mensal_centavos": 1}, format="json"),
        ):
            assert (resposta.status_code, resposta.json()["codigo"]) == (403, "PLT-09"), nome
    assert not Plano.objects.filter(nome="Frota grande").exists()


def test_plt_09_menu_com_planos(equipe, relogio, relogio_jwt):
    relogio.em("2026-10-07 09:00")

    def menu(nome: str) -> list[str]:
        eu = _api(equipe, nome).get("/api/plataforma/auth/eu/").json()
        return [i["chave"] for g in eu["navegacao"]["menu"] for i in g["itens"]]

    with override_settings(GIRO_TELAS_PLATAFORMA=["visao_geral", "planos", "auditoria"]):
        assert menu("Você") == ["visao_geral", "planos", "auditoria"]
        assert "planos" not in menu("Paula Andrade")
    with override_settings(GIRO_TELAS_PLATAFORMA=["visao_geral", "auditoria"]):
        assert "planos" not in menu("Você")


@pytest.mark.parametrize("metodo", ["post", "patch"])
def test_plt_08_planos_pedem_2fa_recente(metodo, equipe, relogio, relogio_jwt, planos):
    pessoa, dispositivo = equipe["Você"]
    relogio.em("2026-10-07 09:00")
    navegador, _ = _login(pessoa, dispositivo)
    relogio.em("2026-10-07 09:16")
    api = cliente(HOST_PLATAFORMA, _renovar(navegador).json()["access"])
    rota = PLANOS if metodo == "post" else f"{PLANOS}{planos['Profissional'].pk}/"
    recusa = getattr(api, metodo)(rota, {}, format="json")
    assert (recusa.status_code, recusa.json()["codigo"]) == (403, "2fa_recente")
    assert api.get(f"{PLANOS}{planos['Profissional'].pk}/").status_code == 200


# --- Editar o preço (CA-525-29, PLT-05) ---


def test_plt_05_editar_preco_nao_muda_quem_assina(
    dono, criar_empresa, relogio, django_capture_on_commit_callbacks
):
    """Profissional de R$ 160,00 para R$ 180,00 com a Moto Rápida no plano: ela continua com
    16000, e a FAT-0001 também. Um pedido novo e a simulação de mudança para ele dão 18000."""
    moto = criar_empresa()
    vento = criar_empresa(subdominio="ventosul", cnpj=CNPJ_NOVO, plano="Essencial")
    antes = _detalhe(dono, "Profissional")
    assert antes["mensagem_do_preco"] == (
        "Preço novo vale só para novas assinaturas. "
        "A empresa que já assina continua com o preço que contratou."
    )
    salvo = _patch(dono, "Profissional", preco_mensal_centavos=18000)
    assert salvo.status_code == 200, salvo.content
    assert salvo.json()["mensagem"] == antes["mensagem_do_preco"]
    assert salvo.json()["plano"]["preco_anual_centavos"] == 180000

    moto.refresh_from_db()
    assert moto.preco_contratado_centavos == 16000
    assert FaturaAssinatura.objects.get(empresa=moto).valor_centavos == 16000
    simulado = services.simular_mudanca_plano(vento, _plano("Profissional"), "mensal")
    assert simulado.preco_novo_centavos == 18000

    with django_capture_on_commit_callbacks(execute=True):
        pedido = _api_publica().post(
            f"{BASE}pedidos/",
            _corpo_da_compra(
                administrador={
                    "nome": "Fernanda Lima",
                    "email": "fernanda@litoral.com.br",
                    "celular": "84998124410",
                },
                empresa={
                    "cnpj": _cnpj("457231740001"),
                    "razao_social": "Motos Litoral Ltda",
                    "nome_exibicao": "Motos Litoral",
                    "cidade": "Natal",
                    "uf": "RN",
                    "subdominio": "motoslitoral",
                },
            ),
            format="json",
        )
    connection.set_schema_to_public()
    assert pedido.status_code == 202, pedido.content
    assert PedidoCompra.objects.get().preco_centavos == 18000


def test_plt_05_preco_novo_so_para_novas_assinaturas(dono, planos):
    """CA-525-29: sem empresas, a frase do preço não aparece; a auditoria grava 16000 e 18000."""
    assert _detalhe(dono, "Profissional")["mensagem_do_preco"] is None
    salvo = _patch(dono, "Profissional", preco_mensal_centavos=18000, meses_cobrados_no_anual=11)
    assert salvo.json()["mensagem"] == "Plano Profissional salvo."
    assert salvo.json()["plano"]["preco_anual_centavos"] == 198000
    (evento,) = _eventos("plano.editar")
    assert evento.antes == {"preco_mensal_centavos": 16000, "meses_cobrados_no_anual": 10}
    assert evento.depois == {
        "preco_mensal_centavos": 18000,
        "meses_cobrados_no_anual": 11,
        "canal": "painel",
    }
    assert (evento.categoria, evento.regra, evento.objeto_id) == (
        "configuracoes",
        "PLT-11",
        planos["Profissional"].pk,
    )


# --- Limites e módulos (CA-525-32, PLT-12, PLT-03) ---


def test_plt_12_plano_com_empresas_nao_baixa_limite_nem_tira_modulo(dono, criar_empresa):
    criar_empresa(plano="Essencial")
    criar_empresa(subdominio="pedalada", cnpj=CNPJ_NOVO, plano="Essencial")
    detalhe = _detalhe(dono, "Essencial")
    mensagem = (
        "Este plano tem 2 empresas. Para baixar limite ou tirar módulo, crie um plano novo e "
        "mude as empresas para ele."
    )
    assert detalhe["travas"] == {"empresas": 2, "mensagem": mensagem, "nome": True}

    for campos, travados in (
        ({"limite_veiculos": 20}, ["limite_veiculos"]),
        ({"recursos": ["locacoes_vistoria", "contas_receber", "contrato_digital"]}, None),
        (
            {"limite_filiais": 2, "recursos": ["locacoes_vistoria", "contas_receber"]},
            "fixos",
        ),
    ):
        recusa = _patch(dono, "Essencial", **campos)
        if travados == "fixos":
            assert recusa.status_code == 400
            continue
        if travados is None:  # nada mudou: os três de hoje
            assert recusa.status_code == 200
            continue
        assert recusa.status_code == 409
        assert recusa.json() == {
            "codigo": "plano_com_empresas",
            "mensagem": mensagem,
            "detalhes": {"empresas": 2, "campos": travados},
        }
    essencial = _plano("Essencial")
    assert (essencial.limite_veiculos, essencial.limite_filiais) == (30, 1)

    tirar = _patch(
        dono, "Essencial", recursos=["locacoes_vistoria", "contas_receber", "contrato_digital"]
    )
    assert tirar.status_code == 200
    ligado = [*_plano("Essencial").recursos, "manutencao_despesas"]
    subir = _patch(dono, "Essencial", limite_filiais=2, recursos=ligado)
    assert subir.status_code == 200, subir.content
    essencial = _plano("Essencial")
    assert essencial.limite_filiais == 2 and "manutencao_despesas" in essencial.recursos
    desligar = _patch(
        dono, "Essencial", recursos=["locacoes_vistoria", "contas_receber", "contrato_digital"]
    )
    assert desligar.json()["detalhes"]["campos"] == ["recursos"]
    sem_limite_para_numero = _patch(dono, "Completo", limite_veiculos=500)
    assert sem_limite_para_numero.status_code == 200  # sem empresas, tudo muda


def test_plt_12_pedido_aberto_trava_o_plano(dono, relogio, django_capture_on_commit_callbacks):
    """B-2 (#836), CA-525-32: o pedido aguardando o código conta no {N}, no singular."""
    assert _patch(dono, "Completo", a_venda=True).status_code == 200
    with django_capture_on_commit_callbacks(execute=True):
        pedido = _api_publica().post(
            f"{BASE}pedidos/", _corpo_da_compra(plano="completo"), format="json"
        )
    connection.set_schema_to_public()
    assert pedido.status_code == 202, pedido.content
    completo = next(p for p in dono.get(PLANOS).json()["resultados"] if p["nome"] == "Completo")
    assert completo["empresas_no_plano"] == 1
    recusa = _patch(dono, "Completo", limite_veiculos=100)
    assert recusa.status_code == 409
    assert recusa.json()["mensagem"] == (
        "Este plano tem 1 empresa. Para baixar limite ou tirar módulo, crie um plano novo e "
        "mude as empresas para ele."
    )
    assert _patch(dono, "Completo", nome="Rede").json()["mensagem"] == (
        "O nome não muda com empresas no plano."
    )


def test_plt_11_nome_travado_com_empresas(dono, criar_empresa):
    assert _detalhe(dono, "Completo")["travas"]["nome"] is False
    assert _detalhe(dono, "Essencial")["travas"]["nome"] is True  # a oferta do cancelamento
    renomeado = _patch(dono, "Completo", nome="Rede")
    assert renomeado.status_code == 200 and _plano("Rede").pk
    criar_empresa()
    recusa = _patch(dono, "Profissional", nome="Profissional Plus")
    assert (recusa.status_code, recusa.json()["mensagem"]) == (
        409,
        "O nome não muda com empresas no plano.",
    )
    assert _patch(dono, "Essencial", nome="Inicial").status_code == 409


# --- À venda e selo (CA-525-33, PLT-11) ---


def test_plt_11_ultimo_a_venda(dono):
    assert _patch(dono, "Essencial", a_venda=False).status_code == 200
    recusa = _patch(dono, "Profissional", a_venda=False)
    assert recusa.status_code == 409
    assert recusa.json()["mensagem"] == "Deixe pelo menos um plano na página de compra."
    assert _plano("Profissional").a_venda


def test_plt_11_um_selo_so(dono):
    """Ligar o selo no Completo tira do Profissional, e a auditoria grava os dois. Desligar o
    `a_venda` tira o selo. Selo fora da venda e à venda sem textos são recusados."""
    recusa = _patch(dono, "Completo", destaque=True)
    assert recusa.json()["campos"] == {"destaque": ["O selo só vai num plano à venda."]}
    assert _patch(dono, "Completo", a_venda=True, destaque=True).status_code == 200
    assert list(Plano.objects.filter(destaque=True).values_list("nome", flat=True)) == ["Completo"]
    selos = [
        (e.objeto_id, e.antes.get("destaque"), e.depois.get("destaque"))
        for e in _eventos("plano.editar")
    ]
    assert (_plano("Profissional").pk, True, False) in selos
    assert (_plano("Completo").pk, False, True) in selos

    assert _patch(dono, "Completo", a_venda=False).status_code == 200
    assert not Plano.objects.filter(destaque=True).exists()

    sem_textos = _patch(dono, "Essencial", descricao="", inclui=[])
    assert sem_textos.json()["campos"] == {
        "a_venda": ["Para pôr à venda, escreva a frase curta e o que o plano inclui."]
    }


def test_plt_11_plano_fora_da_venda_nao_recebe_ninguem(dono, equipe, criar_empresa, planos):
    """Essencial fora da venda: some da compra, do Criar empresa e do Mudar plano; quem já está
    nele continua."""
    pedalada = criar_empresa(plano="Essencial")
    assert _patch(dono, "Essencial", a_venda=False).status_code == 200
    compra = _api_publica().post(
        f"{BASE}pedidos/", _corpo_da_compra(plano="essencial"), format="json"
    )
    assert (compra.status_code, compra.json()["codigo"]) == (400, "plano_fora_da_venda")
    catalogo = _api_publica().get(f"{BASE}planos/").json()["planos"]
    assert [p["codigo"] for p in catalogo] == ["profissional"]
    painel = dono.post(
        EMPRESAS, _corpo_da_criacao(planos, plano_id=planos["Essencial"].pk), format="json"
    )
    assert painel.status_code == 400 and "plano_id" in painel.json()["campos"]
    outra = criar_empresa(subdominio="outra", cnpj=CNPJ_NOVO)
    with pytest.raises(services.PlanoForaDaVenda):
        services.plano_para_mudar(planos["Essencial"].pk, outra)
    assert services.plano_para_mudar(planos["Essencial"].pk, pedalada) == planos["Essencial"]
    pedalada.refresh_from_db()
    assert pedalada.plano_id == planos["Essencial"].pk


def test_plt_11_textos_do_plano_na_compra(dono):
    """A compra lê os textos e o selo do plano (a migração copiou os de hoje); o que o Dono
    escreve aparece lá."""
    catalogo = _api_publica().get(f"{BASE}planos/").json()["planos"]
    profissional = catalogo[1]
    assert profissional["destaque"] is True
    assert profissional["descricao"] == "Para locadoras com equipe e mais de uma loja."
    assert (
        _patch(
            dono,
            "Profissional",
            descricao="  Para quem tem equipe.  ",
            inclui=["Despesas", "Pix e boleto automáticos"],
        ).status_code
        == 200
    )
    profissional = _api_publica().get(f"{BASE}planos/").json()["planos"][1]
    assert profissional["descricao"] == "Para quem tem equipe."
    assert profissional["inclui"] == ["Despesas", "Pix e boleto automáticos"]


# --- Campos e textos (PLT-21, B-1) ---


def test_plt_11_texto_do_plano_recusa_controle_e_bidi(dono):
    """B-1 (#836): C0, C1 (o NEL), U+2028, U+2029 e os controles bidi são recusados no nome e nos
    textos; espaços nas pontas saem, e o texto é gravado em NFC."""
    for ruim in (
        "R$ 99\u202e",
        "a\u0085b",
        "a\u2028b",
        "a\u2029b",
        "a\u2066b",
        "a\u200fb",
        "a\u061cb",
        "a\nb",
        "a\x00",
    ):
        recusa = _patch(dono, "Completo", descricao=ruim, inclui=[ruim], nome=ruim)
        assert recusa.status_code == 400, repr(ruim)
        assert set(recusa.json()["campos"]) == {"descricao", "inclui", "nome"}, repr(ruim)
    salvo = _patch(dono, "Completo", descricao="Operações maiores")
    assert salvo.status_code == 200
    assert _plano("Completo").descricao == "Operações maiores"


def test_plt_21_validacoes_do_plano(dono):
    """Os erros de campo do CA-525 e os tipos estritos, num 400 só."""
    recusa = dono.post(
        PLANOS,
        _novo(
            nome="  ",
            preco_mensal_centavos=99,
            meses_cobrados_no_anual=13,
            limite_veiculos=0,
            limite_filiais="5",
            recursos=["locacoes_vistoria"],
            inclui=["x"] * 9,
            descricao="x" * 121,
            a_venda="sim",
        ),
        format="json",
    )
    assert recusa.status_code == 400
    assert recusa.json()["campos"] == {
        "nome": ["Escreva o nome do plano."],
        "preco_mensal_centavos": ["Use um preço de R$ 1,00 a R$ 100.000,00."],
        "meses_cobrados_no_anual": ["Use de 1 a 12 meses."],
        "limite_veiculos": ["Use um número de 1 a 100.000, ou marque Sem limite."],
        "limite_filiais": ["Use um número de 1 a 100.000, ou marque Sem limite."],
        "recursos": [
            "Locação e vistoria, Contas a receber e Contrato digital estão em todo plano."
        ],
        "inclui": ["Use até 8 itens."],
        "descricao": ["Use até 120 letras, sem quebra de linha."],
        "a_venda": ["Escolha sim ou não."],
    }
    for preco in (True, 16000.0, "16000"):
        assert _patch(dono, "Completo", preco_mensal_centavos=preco).status_code == 400
    repetido = dono.post(PLANOS, _novo(nome=" profissional "), format="json")
    assert repetido.json()["campos"] == {"nome": ["Já existe um plano com esse nome."]}
    assert not Plano.objects.filter(nome="Frota grande").exists()


# --- Criar, duplicar e concorrência (CA-525-34, 35) ---


def test_plt_21_criar_plano(dono):
    criado = dono.post(PLANOS, _novo(), format="json")
    assert criado.status_code == 201, criado.content
    assert criado.json()["mensagem"] == "Plano Frota grande criado."
    plano = criado.json()["plano"]
    assert (plano["ordem"], plano["empresas_no_plano"], plano["a_venda"], plano["ativo"]) == (
        4,
        0,
        False,
        True,
    )
    assert plano["preco_anual_centavos"] == 300000
    assert plano["travas"] == {"empresas": 0, "mensagem": None, "nome": False}
    assert [p["nome"] for p in dono.get(PLANOS).json()["resultados"]][-1] == "Frota grande"
    assert "frota-grande" not in [
        p["codigo"] for p in _api_publica().get(f"{BASE}planos/").json()["planos"]
    ]


def test_plt_11_auditoria_do_plano(dono, planos):
    """criar e duplicar com todos os campos; editar só com o que mudou."""
    assert dono.post(PLANOS, _novo(), format="json").status_code == 201
    copia = dono.post(
        PLANOS,
        _novo(nome="Profissional (cópia)", duplicado_de=planos["Profissional"].pk),
        format="json",
    )
    assert copia.status_code == 201, copia.content
    (criar,) = _eventos("plano.criar")
    assert criar.depois["nome"] == "Frota grande" and criar.depois["preco_mensal_centavos"] == 30000
    assert criar.depois["canal"] == "painel" and criar.antes == {}
    (duplicar,) = _eventos("plano.duplicar")
    assert duplicar.depois["duplicado_de"] == planos["Profissional"].pk
    assert _patch(dono, "Frota grande", limite_usuarios=None).status_code == 200
    (editar,) = _eventos("plano.editar")
    assert (editar.antes, editar.depois) == (
        {"limite_usuarios": 20},
        {"limite_usuarios": None, "canal": "painel"},
    )


def test_plt_11_editar_plano_concorrente(dono, planos):
    rota = f"{PLANOS}{planos['Completo'].pk}/"
    aberto = _detalhe(dono, "Completo")["atualizado_em"]
    primeiro = dono.patch(rota, {"limite_veiculos": 500, "atualizado_em": aberto}, format="json")
    assert primeiro.status_code == 200
    segundo = dono.patch(rota, {"limite_veiculos": 600, "atualizado_em": aberto}, format="json")
    assert segundo.status_code == 409
    assert segundo.json()["mensagem"] == (
        "Este plano mudou depois que você abriu. Abra de novo para ver como ficou."
    )
    assert _plano("Completo").limite_veiculos == 500
    sem_data = dono.patch(rota, {"limite_veiculos": 600}, format="json")
    assert sem_data.status_code == 400


def test_plt_21_plano_inexistente(dono):
    assert dono.get(f"{PLANOS}9999/").status_code == 404
    assert dono.patch(f"{PLANOS}9999/", {"atualizado_em": "x"}, format="json").status_code == 404
