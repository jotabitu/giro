# ruff: noqa: F811 - as fixtures importadas voltam como parâmetro dos testes
"""T-418 · Veículos à venda: mostruário e controles da vitrine (`VEN-20` a `VEN-23`, ADR 0044).

Sobre o seed da Moto Rápida em 07 out 2026, caso "Veículos à venda em 07 out" de
`docs/regras/dados-de-teste.md`: 12 só para venda na Filial Centro (antes `a_venda`, T-543;
PVE-1A07, PVF-2B18, PVG-3C29 e 9 pela placa); galeria do PVE-1A07 (frente, capa, e lateral) e do
PVF-2B18 (lateral); vitrine publicada, "No site" no PVE-1A07 e no PVF-2B18, destaque no PVF-2B18.
O seed está no Profissional; os casos "no Completo" mudam o plano como no caso "Mudança de
plano" (a).
Critérios: `docs/qa/criterios/T-418.md` (CA-418-01 a 23).
"""

import io
import re
from typing import Any
from urllib.parse import unquote

import pytest
from django.db import connection
from django_tenants.utils import schema_context
from PIL import Image
from pypdf import PdfReader

from apps.auditoria.models import EventoAuditoria
from apps.contas.models import Usuario
from apps.filiais.models import Filial
from apps.plataforma.models import Empresa, Plano
from apps.plataforma.selectors import recursos_para
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import Veiculo
from apps.vendas import folheto, mostruario, vitrine
from apps.vendas.models import ConfiguracaoVitrine, SelecaoVitrine, VeiculoNaVitrine
from comum.auditoria import formatador
from seed.ator import como
from seed.fotos import imagem_ficticia
from tests.suporte import abrir_e_entrar_como_suporte

from .conftest import cliente as cliente_http
from .test_t019_seed_completo import EMAILS, HOST, _api, seed  # noqa: F401 - fixture
from .test_t127_seed import _seed_do_modulo, semeado  # noqa: F401 - fixtures

MOSTRUARIO = "/api/vendas/mostruario/"
PDF = "/api/vendas/mostruario/pdf/"
SELECAO = "/api/vendas/mostruario/selecao/"
VITRINE = "/api/vendas/vitrine/"
PUBLICACAO = "/api/vendas/vitrine/publicacao/"
PARADOS = ["PVE-1A07", "PVF-2B18", "PVG-3C29"]
PROIBIDOS = {"valor_compra_centavos", "custo_centavos", "margem", "fipe", "referencia_fipe"}
SEM_CAPA = "Envie uma foto do veículo antes de colocá-lo no site."
INCOMPLETA = "Preencha o título e o WhatsApp da vitrine antes de publicar."
SUPORTE_SEM_LINK = "No modo suporte você não gera link para o cliente."


# --- Apoio ---


def _veiculo(placa: str) -> Veiculo:
    return Veiculo.objects.get(placa=placa.replace("-", ""))


def _reservar_e_soltar(placa: str) -> None:
    """Reservado para uma venda e de volta (VEN-10): deixa de ser vendável e volta."""
    origem = veiculos_services.OrigemDaMudanca("venda", 1, "VEN-0001")
    veiculos_services.reservar_para_venda(_veiculo(placa), origem)
    antes = veiculos_services.EstadoAntes("disponivel", "")
    veiculos_services.soltar_da_venda(_veiculo(placa), antes, origem)


def _no_plano(nome: str) -> None:
    empresa = Empresa.objects.get(subdominio="motorapida")
    empresa.plano = Plano.objects.get(nome=nome)
    empresa.save(update_fields=["plano"])


@pytest.fixture(autouse=True)
def so_os_12_com_valor_de_venda(request: Any) -> None:
    """Caso "Veículos à venda em 07 out": nos testes dele, só os 12 que estavam à venda têm valor
    de venda (T-543 · 7); os da frota de aluguel com valor (QXA-4B21, TBC-5H21) também entrariam."""
    if "seed" in request.fixturenames or "completo" in request.fixturenames:
        request.getfixturevalue("seed")
        Veiculo.objects.filter(aluguel_ligado=True).update(valor_venda_centavos=None)


@pytest.fixture
def completo(seed):
    _no_plano("Completo")
    return seed


def _mostruario(cenario: Any, quem: str = "Mariana") -> dict[str, Any]:
    resposta = _api(cenario, quem).get(MOSTRUARIO)
    assert resposta.status_code == 200, resposta.json()
    return dict(resposta.json())


def _cartoes(dados: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["placa"]: c for c in dados["veiculos"]}


def _no_site(cenario: Any, placa: str, ligar: bool, quem: str = "Mariana") -> Any:
    return _api(cenario, quem).post(
        f"{VITRINE}veiculos/{_veiculo(placa).pk}/no-site/", {"no_site": ligar}, format="json"
    )


def _destacar(cenario: Any, placa: str, quem: str = "Mariana") -> Any:
    return _api(cenario, quem).post(f"{VITRINE}veiculos/{_veiculo(placa).pk}/destacar/")


def _ids(*placas: str) -> dict[str, list[int]]:
    return {"veiculos": [_veiculo(p).pk for p in placas]}


def _linha(placa: str) -> VeiculoNaVitrine | None:
    return VeiculoNaVitrine.objects.filter(veiculo__placa=placa.replace("-", "")).first()


def _usuario(nome: str) -> Usuario:
    return Usuario.objects.get(email=EMAILS[nome])


def _texto(acao: str) -> tuple[str, str]:
    evento = EventoAuditoria.objects.filter(acao=acao).order_by("-id").first()
    assert evento is not None, acao
    funcao = formatador(acao)
    assert funcao is not None
    texto = funcao(evento, {})
    assert texto is not None
    return texto.resumo, texto.detalhe


def _foto(placa: str) -> None:
    with como(_usuario("Mariana")):
        veiculos_services.enviar_foto(_veiculo(placa), imagem_ficticia("Frente", "f.jpg", placa))


def _suporte(permissao: str = "ver_editar") -> Any:
    empresa = Empresa.objects.get(subdominio="motorapida")
    with schema_context("public"):
        diego = Usuario.objects.filter(email="diego@girolocadoras.com.br").first()
        if diego is None:
            diego = Usuario.objects.create_user(
                "diego@girolocadoras.com.br",
                "senha-forte-123",
                nome="Diego Santos",
                funcao_plataforma="suporte",
            )
    _, token = abrir_e_entrar_como_suporte(
        Empresa.objects.get(pk=empresa.pk),
        diego,
        motivo="Chamado #1042",
        duracao_minutos=30,
        permissao=permissao,
    )
    connection.set_tenant(empresa)
    return cliente_http(HOST, str(token))


def _segunda_filial(nome: str = "Filial Messejana") -> Filial:
    centro = Filial.objects.get(matriz=True)
    return Filial.objects.create(
        nome=nome,
        cep="60840000",
        logradouro="Av. Frei Cirilo",
        numero="3000",
        bairro="Messejana",
        cidade=centro.cidade,
        uf=centro.uf,
        telefone="8532221000",
    )


# --- Plano e migração (VEN-23, ADR 0044, item 2) ---


def test_ven_23_recurso_vitrine_so_no_completo(seed):
    planos = {p.nome: p.recursos for p in Plano.objects.all()}
    assert "vitrine" in planos["Completo"]
    assert "vitrine" not in planos["Profissional"]
    assert "vitrine" not in planos["Essencial"]
    completo = Plano.objects.get(nome="Completo")
    assert "vitrine" in recursos_para(completo, "ambos")
    assert "vitrine" not in recursos_para(completo, "aluga")  # sem vendas, sem vitrine


# --- VEN-20: quem vê e o que entra ---


def test_ven_20_quem_tem_a_tela(seed):
    for quem in ("Mariana", "Rodrigo", "Bruna"):
        assert _api(seed, quem).get(MOSTRUARIO).status_code == 200
    for quem in ("João", "Lúcia"):
        assert _api(seed, quem).get(MOSTRUARIO).status_code == 403
        assert _api(seed, quem).post(PDF, _ids("PVE-1A07"), format="json").status_code == 403


def test_ven_20_sem_o_modulo_de_vendas(seed):
    _no_plano("Essencial")
    resposta = _api(seed, "Mariana").get(MOSTRUARIO)
    assert resposta.status_code == 403 and resposta.json()["codigo"] == "PLT-12"


def test_ven_20_doze_cartoes_na_ordem_sem_custo(seed):
    dados = _mostruario(seed)
    placas = [c["placa"] for c in dados["veiculos"]]
    assert len(placas) == 12
    # T-543 · 8: por marca e modelo, depois a placa (antes, o mais parado primeiro).
    ordem = [(_veiculo(p).marca, _veiculo(p).modelo, p) for p in placas]
    assert ordem == sorted(ordem)
    assert set(PARADOS) <= set(placas)
    assert all(_veiculo(p).status == "disponivel" for p in placas)
    assert dados["texto_topo"] == (
        "Entram aqui os veículos livres com valor de venda. "
        "Mostre ao cliente, mande o link ou o PDF."
    )
    assert dados["vazio"] is None
    cartoes = _cartoes(dados)
    biz = cartoes["PVE-1A07"]
    assert (biz["marca_modelo"], biz["ano_modelo"], biz["km_texto"]) == (
        "Honda Biz 125",
        2023,
        "9.120 km",
    )
    assert biz["valor_venda_centavos"] == 1290000
    assert biz["capa"]["url"]
    assert cartoes["PVG-3C29"]["capa"] is None  # "Sem foto"
    assert (cartoes["PVF-2B18"]["marca_modelo"], cartoes["PVF-2B18"]["km_atual"]) == (
        "Honda CG 160 Fan",
        12480,
    )
    for quem in ("Mariana", "Rodrigo", "Bruna"):
        for cartao in _mostruario(seed, quem)["veiculos"]:
            assert not PROIBIDOS & set(cartao)
            assert set(cartao) == {
                "id",
                "marca_modelo",
                "placa",
                "ano_modelo",
                "km_atual",
                "km_texto",
                "valor_venda_centavos",
                "capa",
                "acoes",
            }  # no Profissional, sem o bloco da vitrine


def test_ven_20_quem_deixa_de_ser_vendavel_sai_do_mostruario(seed):
    with como(_usuario("Mariana")):
        veiculos_services.baixar(_veiculo("PVG-3C29"), "roubo", "")
    placas = [c["placa"] for c in _mostruario(seed)["veiculos"]]
    assert len(placas) == 11 and "PVG-3C29" not in placas


def test_ven_20_mostruario_vazio(seed):
    assert mostruario.montar(_usuario("Mariana"), [])["vazio"] == (
        "Nenhum veículo com valor de venda livre agora."
    )
    assert mostruario.montar(_usuario("Bruna"), [])["vazio"] == (
        "Nenhum veículo com valor de venda livre agora."
    )


def test_ven_20_filial_do_mostruario_e_dos_controles(completo):
    """CA-418-18: o gerente vê e controla só a filial dele; a configuração é da empresa."""
    messejana = _segunda_filial()
    Veiculo.objects.filter(placa="PVG3C29").update(filial=messejana)
    placas = [c["placa"] for c in _mostruario(completo, "Rodrigo")["veiculos"]]
    assert len(placas) == 11 and "PVG-3C29" not in placas
    todas = _api(completo, "Mariana", HTTP_X_FILIAL="todas").get(MOSTRUARIO).json()
    assert len(todas["veiculos"]) == 12
    so_messejana = (
        _api(completo, "Mariana", HTTP_X_FILIAL="todas")
        .get(MOSTRUARIO, {"filial": messejana.pk})
        .json()
    )
    assert [c["placa"] for c in so_messejana["veiculos"]] == ["PVG-3C29"]
    resposta = _no_site(completo, "PVG-3C29", True, "Rodrigo")
    assert resposta.status_code == 403 and resposta.json()["codigo"] == "VEN-22"
    assert _destacar(completo, "PVG-3C29", "Rodrigo").status_code == 403
    assert _api(completo, "Rodrigo").post(PDF, _ids("PVG-3C29"), format="json").status_code == 404
    patch = _api(completo, "Rodrigo").patch(VITRINE, {"titulo": "Novo título"}, format="json")
    assert patch.status_code == 200
    assert _api(completo, "Rodrigo").post(PUBLICACAO, {"publicada": False}).status_code == 200


# --- VEN-21: PDF, link e seleção ---


def test_ven_21_pdf_de_um_veiculo(seed):
    antes = EventoAuditoria.objects.count()
    resposta = _api(seed, "Bruna").post(PDF, _ids("PVE-1A07"), format="json")
    assert resposta.status_code == 200
    assert resposta["Content-Type"] == "application/pdf"
    assert resposta["Cache-Control"] == "no-store"
    assert resposta["Content-Disposition"] == 'attachment; filename="honda-biz-125-1a07.pdf"'
    assert unquote(resposta["Giro-Mensagem"]) == "PDF de Honda Biz 125 (PVE-1A07) baixado."
    leitor = PdfReader(io.BytesIO(resposta.content))
    assert len(leitor.pages) == 1
    texto = leitor.pages[0].extract_text()
    for trecho in ("Moto Rápida", "Honda Biz 125", "2023", "9.120 km", "branca", "1A07"):
        assert trecho in texto, trecho
    assert "R$ 12.900,00" in texto
    assert "PVE-1A07" not in texto and "PVE1A07" not in texto  # só o final da placa
    assert "11.200" not in texto and "FIPE" not in texto  # nem compra nem FIPE
    centro = Filial.objects.get(matriz=True)
    assert centro.logradouro in texto
    assert EventoAuditoria.objects.count() == antes  # o PDF não grava evento


def test_ven_21_pagina_do_pdf_com_as_fotos_e_sem_foto(seed):
    imagens: dict[str, Any] = {}
    pagina = folheto._pagina(_veiculo("PVE-1A07"), imagens, "")
    # O rótulo aparece uma vez só: "Placa final" na célula do rótulo e "…1A07" na do valor (VEN-21).
    assert "<td>Placa final</td><td>…1A07</td>" in pagina and "R$ 12.900,00" in pagina
    assert pagina.count("Placa") == 1
    assert len(imagens) == 2  # frente (capa) e lateral
    assert pagina.index(next(iter(imagens))) < pagina.index(list(imagens)[1])
    vazias: dict[str, Any] = {}
    assert "<img" not in folheto._pagina(_veiculo("PVG-3C29"), vazias, "")
    assert vazias == {}


def test_ven_21_pdf_de_varios_na_ordem(seed):
    resposta = _api(seed, "Bruna").post(
        PDF, _ids("PVE-1A07", "PVF-2B18", "PVG-3C29"), format="json"
    )
    assert resposta.status_code == 200
    assert unquote(resposta["Giro-Mensagem"]) == "PDF com 3 veículos baixado."
    assert resposta["Content-Disposition"] == 'attachment; filename="veiculos-a-venda.pdf"'
    paginas = PdfReader(io.BytesIO(resposta.content)).pages
    assert len(paginas) == 3
    assert ["Biz 125" in p.extract_text() for p in paginas] == [True, False, False]
    assert "Factor 150" in paginas[2].extract_text()


def test_ven_21_pdf_lista_vazia_e_fora_do_mostruario(seed):
    api = _api(seed, "Bruna")
    vazia = api.post(PDF, {"veiculos": []}, format="json")
    assert vazia.status_code == 400
    assert vazia.json()["campos"]["veiculos"] == ["Escolha ao menos um veículo."]
    alugado = Veiculo.objects.filter(status="alugado").first()
    assert alugado is not None
    assert api.post(PDF, {"veiculos": [alugado.pk]}, format="json").status_code == 404


def test_ven_21_foto_reduzida_na_hora(seed):
    original = Image.new("RGB", (4000, 3000), (120, 130, 140))
    saida = io.BytesIO()
    original.save(saida, format="PNG")
    reduzida = Image.open(io.BytesIO(folheto.reduzir(saida.getvalue())))
    assert reduzida.format == "JPEG" and max(reduzida.size) == 1600


def test_ven_21_link_de_um_veiculo(completo):
    cartoes = _cartoes(_mostruario(completo, "Bruna"))
    link = cartoes["PVF-2B18"]["acoes"]["enviar_link"]
    assert link["permitido"] is True and link["motivo"] is None
    assert re.fullmatch(
        r"https://motorapida\.localhost/vitrine/honda-cg-160-fan-2023-[a-hjkmnp-z2-9]{8}",
        link["link"],
    ), link["link"]
    assert "PVF" not in link["link"] and "2B18" not in link["link"]
    assert cartoes["PVG-3C29"]["acoes"]["enviar_link"] == {
        "permitido": False,
        "motivo": "Este veículo não está no site.",
        "link": None,
    }
    assert not SelecaoVitrine.objects.exists() and VeiculoNaVitrine.objects.count() == 2
    vitrine.publicar(False)
    for cartao in _mostruario(completo, "Bruna")["veiculos"]:
        assert cartao["acoes"]["enviar_link"]["motivo"] == "A vitrine está fora do ar."


def test_ven_21_link_de_varios(completo):
    antes = EventoAuditoria.objects.count()
    resposta = _api(completo, "Bruna").post(
        SELECAO, _ids("PVE-1A07", "PVF-2B18", "PVG-3C29"), format="json"
    )
    assert resposta.status_code == 201, resposta.json()
    corpo = resposta.json()
    assert (corpo["levados"], corpo["fora"]) == (2, 1)
    assert corpo["mensagem"] == (
        "Link copiado com 2 veículos. 1 escolhido não está no site e ficou fora."
    )
    assert re.fullmatch(
        r"https://motorapida\.localhost/vitrine/selecao/[a-hjkmnp-z2-9]{12}", corpo["link"]
    )
    selecao = SelecaoVitrine.objects.get()
    assert [i.veiculo.veiculo.placa for i in selecao.itens.select_related("veiculo__veiculo")] == [
        "PVE1A07",
        "PVF2B18",
    ]
    assert selecao.criada_por == _usuario("Bruna")
    assert EventoAuditoria.objects.count() == antes  # sem evento (CA-418-17)
    so_fora = _api(completo, "Bruna").post(SELECAO, _ids("PVG-3C29"), format="json")
    assert so_fora.status_code == 409
    assert so_fora.json() | {"detalhes": None} == {
        "codigo": "VEN-21",
        "mensagem": "Nenhum dos escolhidos está no site.",
        "detalhes": None,
    }
    vitrine.publicar(False)
    fora_do_ar = _api(completo, "Bruna").post(SELECAO, _ids("PVE-1A07"), format="json")
    assert fora_do_ar.status_code == 409
    assert fora_do_ar.json()["mensagem"] == "A vitrine está fora do ar."


def test_ven_21_mensagens_da_selecao():
    assert vitrine.mensagem_da_selecao(3, 0) == "Link copiado com 3 veículos."
    assert vitrine.mensagem_da_selecao(1, 0) == "Link copiado com 1 veículo."
    assert vitrine.mensagem_da_selecao(3, 2) == (
        "Link copiado com 3 veículos. 2 escolhidos não estão no site e ficaram fora."
    )


def test_ven_21_codigo_do_veiculo_nao_muda(completo):
    codigo = _linha("PVF-2B18").codigo  # type: ignore[union-attr]
    _reservar_e_soltar("PVF-2B18")
    assert _linha("PVF-2B18").codigo == codigo  # type: ignore[union-attr]


def test_ven_21_suporte_nao_gera_link(completo):
    """CA-418-21: o suporte com "ver e editar" muda os controles e baixa o PDF, mas não copia
    link; com "só ver", nada muda."""
    api = _suporte()
    cartoes = _cartoes(api.get(MOSTRUARIO).json())
    assert cartoes["PVF-2B18"]["acoes"]["enviar_link"]["motivo"] == SUPORTE_SEM_LINK
    resposta = api.post(SELECAO, _ids("PVE-1A07", "PVF-2B18"), format="json")
    assert resposta.status_code == 403
    assert (resposta.json()["codigo"], resposta.json()["mensagem"]) == ("PLT-07", SUPORTE_SEM_LINK)
    assert api.post(PDF, _ids("PVE-1A07"), format="json").status_code == 200
    pk = _veiculo("PVE-1A07").pk
    url = f"{VITRINE}veiculos/{pk}/no-site/"
    assert api.post(url, {"no_site": False}, format="json").status_code == 200
    assert api.post(f"{VITRINE}veiculos/{pk}/destacar/").status_code == 200
    assert api.patch(VITRINE, {"titulo": "Título do suporte"}, format="json").status_code == 200
    for acao in ("vitrine.tirar_do_site", "vitrine.destacar", "vitrine.configurar"):
        evento = EventoAuditoria.objects.filter(acao=acao).order_by("-id").first()
        assert evento is not None and evento.ator_tipo == "suporte", acao
    so_ver = _suporte("ver")
    assert so_ver.get(MOSTRUARIO).status_code == 200
    assert so_ver.get(VITRINE).status_code == 200
    assert so_ver.post(url, {"no_site": True}, format="json").status_code == 403
    assert so_ver.post(PUBLICACAO, {"publicada": False}).status_code == 403


# --- VEN-22: controles da vitrine ---


def test_ven_22_faixa_e_controles_do_gerente(completo):
    dados = _mostruario(completo, "Mariana")
    faixa = dados["vitrine"]
    assert faixa == {
        "publicada": True,
        "titulo_faixa": "Vitrine publicada",
        "endereco": "motorapida.localhost/vitrine",
        "url": "https://motorapida.localhost/vitrine",
        "aparecem": 2,
        "total": 12,
        "contatos_7_dias": 0,
        "texto": "2 de 12 veículos do mostruário aparecem no site · 0 contatos nos últimos 7 dias",
        "acoes": {"publicar": True, "configurar": True},
    }
    cartoes = _cartoes(dados)
    assert cartoes["PVF-2B18"]["vitrine"] == {"no_site": True, "destaque": True}
    assert cartoes["PVE-1A07"]["vitrine"] == {"no_site": True, "destaque": False}
    assert sum(1 for c in cartoes.values() if not c["vitrine"]["no_site"]) == 10
    assert cartoes["PVG-3C29"]["acoes"]["destacar"] == {"permitido": False, "motivo": SEM_CAPA}
    assert cartoes["PVG-3C29"]["acoes"]["no_site"] == {"permitido": True, "motivo": None}
    assert "vitrine" in _mostruario(completo, "Rodrigo")


def test_ven_22_vendedor_sem_os_controles(completo):
    dados = _mostruario(completo, "Bruna")
    assert "vitrine" not in dados
    cartao = _cartoes(dados)["PVE-1A07"]
    assert cartao["vitrine"] == {"no_site": True}
    assert set(cartao["acoes"]) == {"mostrar_ao_cliente", "pdf", "enviar_link"}
    api = _api(completo, "Bruna")
    assert _no_site(completo, "PVE-1A07", False, "Bruna").status_code == 403
    assert _destacar(completo, "PVE-1A07", "Bruna").status_code == 403
    assert api.get(VITRINE).status_code == 403
    assert api.post(PUBLICACAO, {"publicada": False}).status_code == 403


def test_ven_22_chave_do_site_guarda_as_marcas(completo):
    api = _api(completo, "Mariana")
    desligada = api.post(PUBLICACAO, {"publicada": False})
    assert desligada.status_code == 200
    assert desligada.json()["titulo_faixa"] == "Vitrine fora do ar"
    assert _linha("PVF-2B18").destaque and _linha("PVE-1A07").no_site  # type: ignore[union-attr]
    assert _texto("vitrine.desligar")[0] == "Desligou a vitrine"
    ligada = api.post(PUBLICACAO, {"publicada": True})
    assert ligada.json()["texto"].startswith("2 de 12")
    assert _texto("vitrine.ligar")[0] == "Ligou a vitrine"
    antes = EventoAuditoria.objects.count()
    assert api.post(PUBLICACAO, {"publicada": True}).status_code == 200
    assert EventoAuditoria.objects.count() == antes  # o mesmo estado, sem evento


def test_ven_22_no_site(completo):
    desligado = _no_site(completo, "PVE-1A07", False, "Rodrigo")
    assert desligado.status_code == 200
    assert desligado.json()["vitrine"] == {"no_site": False, "destaque": False}
    assert _mostruario(completo)["vitrine"]["texto"].startswith("1 de 12")
    assert _texto("vitrine.tirar_do_site") == ("Tirou PVE-1A07 do site", "")
    sem_foto = _no_site(completo, "PVG-3C29", True, "Rodrigo")
    assert sem_foto.status_code == 409
    assert (sem_foto.json()["codigo"], sem_foto.json()["mensagem"]) == ("VEN-22", SEM_CAPA)
    assert _linha("PVG-3C29") is None  # a recusa não cria a linha
    _foto("PVG-3C29")
    assert _no_site(completo, "PVG-3C29", True, "Rodrigo").status_code == 200
    assert _texto("vitrine.colocar_no_site") == ("Colocou PVG-3C29 no site", "")


def test_ven_22_destacar(completo):
    resposta = _destacar(completo, "PVE-1A07")
    assert resposta.status_code == 200
    cartoes = _cartoes(resposta.json())
    assert cartoes["PVE-1A07"]["vitrine"]["destaque"] is True
    assert cartoes["PVF-2B18"]["vitrine"]["destaque"] is False
    assert VeiculoNaVitrine.objects.filter(destaque=True).count() == 1
    assert _texto("vitrine.destacar") == ("Destacou PVE-1A07 no lugar de PVF-2B18", "")
    sem_foto = _destacar(completo, "PVG-3C29")
    assert sem_foto.status_code == 409 and sem_foto.json()["mensagem"] == SEM_CAPA
    _foto("PVG-3C29")
    assert _destacar(completo, "PVG-3C29").status_code == 200
    assert _linha("PVG-3C29").no_site  # type: ignore[union-attr]
    assert _texto("vitrine.destacar") == (
        "Destacou PVG-3C29 no lugar de PVE-1A07",
        "e colocou no site",
    )
    _no_site(completo, "PVG-3C29", False)
    assert not VeiculoNaVitrine.objects.filter(destaque=True).exists()
    assert _texto("vitrine.tirar_do_site") == ("Tirou PVG-3C29 do site", "e tirou o destaque")


def test_ven_22_destaque_e_da_empresa(completo):
    """CA-418-23: o gerente da Centro destaca um veículo da Centro no lugar do da Messejana."""
    messejana = _segunda_filial()
    Veiculo.objects.filter(placa="PVF2B18").update(filial=messejana)
    assert _destacar(completo, "PVE-1A07", "Rodrigo").status_code == 200
    assert not _linha("PVF-2B18").destaque  # type: ignore[union-attr]
    assert _texto("vitrine.destacar")[0] == "Destacou PVE-1A07 no lugar de PVF-2B18"


def test_ven_22_veiculo_que_deixa_de_ser_vendavel_guarda_o_no_site(completo):
    """T-543 · 7: reservado (ou alugado), sai do site, mas o "No site" e o destaque ficam
    guardados e voltam sozinhos quando ele volta a ser vendável."""
    veiculo = _veiculo("PVF-2B18")
    origem = veiculos_services.OrigemDaMudanca("venda", 1, "VEN-0001")
    veiculos_services.reservar_para_venda(veiculo, origem)
    assert "PVF-2B18" not in _cartoes(_mostruario(completo))
    assert _linha("PVF-2B18").no_site and _linha("PVF-2B18").destaque  # type: ignore[union-attr]
    veiculos_services.soltar_da_venda(
        veiculo, veiculos_services.EstadoAntes("disponivel", ""), origem
    )
    assert _cartoes(_mostruario(completo))["PVF-2B18"]["vitrine"] == {
        "no_site": True,
        "destaque": True,
    }


def test_ven_22_vendido_ou_baixado_perde_o_no_site(completo):
    """CA-418-15: em nome do Sistema, de vez (T-543 · 7)."""
    with como(_usuario("Mariana")):
        veiculos_services.baixar(_veiculo("PVF-2B18"), "roubo", "")
    linha = _linha("PVF-2B18")
    assert linha is not None and not linha.no_site and not linha.destaque
    evento = EventoAuditoria.objects.filter(acao="vitrine.saiu_do_site").get()
    assert (evento.ator_tipo, evento.ator_nome) == ("sistema", "Sistema")
    resumo, detalhe = _texto("vitrine.saiu_do_site")
    assert resumo == "PVF-2B18 saiu do site" and detalhe.startswith("Status novo:")


def test_ven_22_baixado_sai_tambem_fora_do_completo(seed):
    with como(_usuario("Mariana")):
        veiculos_services.baixar(_veiculo("PVE-1A07"), "roubo", "")
    assert not _linha("PVE-1A07").no_site  # type: ignore[union-attr]


def test_ven_22_configurar_vitrine(completo):
    api = _api(completo, "Mariana")
    centro = Filial.objects.get(matriz=True)
    assert api.get(VITRINE).json() == {
        "etiqueta": "Seminovas revisadas da nossa frota",
        "titulo": "Moto revisada, com histórico de cada quilômetro",
        "texto_apoio": "Todas passaram pela nossa oficina e têm manutenções registradas.",
        "mostrar_km_revisoes": True,
        "whatsapp": "85999990000",
        "whatsapp_texto": "(85) 99999-0000",
        "filial_exibida": {"id": centro.pk, "nome": centro.nome},
        "filiais": [{"id": centro.pk, "nome": centro.nome}],
        "publicada": True,
    }
    novo = api.patch(VITRINE, {"titulo": "Motos revisadas"}, format="json")
    assert novo.status_code == 200 and novo.json()["titulo"] == "Motos revisadas"
    resumo, detalhe = _texto("vitrine.configurar")
    assert resumo == "Mudou a configuração da vitrine"
    assert detalhe == (
        "Título: “Moto revisada, com histórico de cada quilômetro” → “Motos revisadas”"
    )
    erros = api.patch(
        VITRINE,
        {"titulo": "x" * 81, "etiqueta": "x" * 41, "texto_apoio": "x" * 201, "whatsapp": "8599"},
        format="json",
    )
    assert erros.status_code == 400
    assert erros.json()["campos"] == {
        "titulo": ["Use até 80 caracteres."],
        "etiqueta": ["Use até 40 caracteres."],
        "texto_apoio": ["Use até 200 caracteres."],
        "whatsapp": ["Informe o WhatsApp com DDD e 9 dígitos."],
    }
    mascarado = api.patch(VITRINE, {"whatsapp": "(85) 98888-1111"}, format="json")
    assert mascarado.json()["whatsapp"] == "85988881111"
    apagar = api.patch(VITRINE, {"titulo": ""}, format="json")
    assert apagar.status_code == 409 and apagar.json()["mensagem"] == INCOMPLETA
    inativa = _segunda_filial("Filial Parangaba")
    inativa.ativo = False
    inativa.save(update_fields=["ativo"])
    assert api.patch(VITRINE, {"filial_exibida": inativa.pk}, format="json").json()["campos"] == {
        "filial_exibida": ["Escolha uma filial ativa."]
    }


def test_ven_22_publicar_pede_titulo_e_whatsapp(completo):
    ConfiguracaoVitrine.objects.update(publicada=False, titulo="", whatsapp="")
    resposta = _api(completo, "Mariana").post(PUBLICACAO, {"publicada": True})
    assert resposta.status_code == 409
    assert (resposta.json()["codigo"], resposta.json()["mensagem"]) == ("VEN-22", INCOMPLETA)


def test_ven_22_filial_exibida_desativada(completo):
    """CA-418-22: inativa, vale a matriz, sem gravar nada; reativada, volta."""
    messejana = _segunda_filial()
    _api(completo, "Mariana").patch(VITRINE, {"filial_exibida": messejana.pk}, format="json")
    antes = EventoAuditoria.objects.count()
    Filial.objects.filter(pk=messejana.pk).update(ativo=False)
    tela = _api(completo, "Mariana").get(VITRINE).json()
    centro = Filial.objects.get(matriz=True)
    assert tela["filial_exibida"] == {"id": centro.pk, "nome": centro.nome}
    assert ConfiguracaoVitrine.objects.get().filial_exibida_id == messejana.pk
    assert EventoAuditoria.objects.count() == antes
    assert centro.logradouro in folheto._contato(folheto.selectors.filial_exibida())
    Filial.objects.filter(pk=messejana.pk).update(ativo=True)
    assert _api(completo, "Mariana").get(VITRINE).json()["filial_exibida"]["id"] == messejana.pk


# --- VEN-23: sem o Completo e saindo dele ---


def test_ven_23_profissional_sem_a_vitrine(seed):
    dados = _mostruario(seed, "Mariana")
    assert "vitrine" not in dados
    for cartao in dados["veiculos"]:
        assert cartao["acoes"] == {"mostrar_ao_cliente": True, "pdf": True}
    api = _api(seed, "Mariana")
    pk = _veiculo("PVE-1A07").pk
    for resposta in (
        api.post(f"{VITRINE}veiculos/{pk}/no-site/", {"no_site": False}, format="json"),
        api.post(f"{VITRINE}veiculos/{pk}/destacar/"),
        api.get(VITRINE),
        api.patch(VITRINE, {"titulo": "x"}, format="json"),
        api.post(PUBLICACAO, {"publicada": False}),
        api.post(SELECAO, _ids("PVE-1A07"), format="json"),
    ):
        assert resposta.status_code == 403 and resposta.json()["codigo"] == "PLT-12"
    assert api.post(PDF, _ids("PVE-1A07"), format="json").status_code == 200


def test_ven_23_saindo_e_voltando_ao_completo(completo):
    antes = EventoAuditoria.objects.count()
    _no_plano("Profissional")
    assert "vitrine" not in _mostruario(completo)
    assert ConfiguracaoVitrine.objects.get().publicada is True  # nada gravado no downgrade
    _no_plano("Completo")
    dados = _mostruario(completo)
    assert dados["vitrine"]["titulo_faixa"] == "Vitrine publicada"
    assert _cartoes(dados)["PVF-2B18"]["vitrine"] == {"no_site": True, "destaque": True}
    assert EventoAuditoria.objects.count() == antes


def test_ven_22_seed_da_vitrine(seed):
    assert [
        (p, _linha(p).no_site, _linha(p).destaque)  # type: ignore[union-attr]
        for p in ("PVE-1A07", "PVF-2B18")
    ] == [("PVE-1A07", True, False), ("PVF-2B18", True, True)]
    assert VeiculoNaVitrine.objects.count() == 2
    configuracao = ConfiguracaoVitrine.objects.get()
    assert (configuracao.publicada, configuracao.whatsapp) == (True, "85999990000")


def test_ven_22_isolamento_entre_empresas(empresa_a):
    ConfiguracaoVitrine.objects.create(pk=1, titulo="Só da A")
    connection.set_tenant(Empresa.objects.get(schema_name="empresa_b"))
    assert not ConfiguracaoVitrine.objects.exists()
