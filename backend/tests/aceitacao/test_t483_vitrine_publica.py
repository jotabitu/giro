# ruff: noqa: F811 - as fixtures importadas voltam como parâmetro dos testes
"""T-483 · Site público da vitrine (`VEN-24` a `VEN-28`, ADR 0045, `docs/api/vitrine.md`).

Sobre o seed da Moto Rápida em 07 out 2026, casos "Site da vitrine em 07 out" e "Contato pelo
site em 07 out" de `docs/regras/dados-de-teste.md`, no Completo (caso "Mudança de plano" (a)).
Critérios: `docs/qa/criterios/T-483.md` (CA-483-01 a 27). O app de manutenção ainda não tem as
ordens de serviço: as "4 revisões registradas" do PVE-1A07 ficam em `xfail` (como o `test_man_03`),
e o texto da revisão é conferido com o selector simulado.
"""

import hashlib
import io
import json
import secrets
import unicodedata
from datetime import timedelta
from typing import Any
from urllib.parse import unquote

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext
from PIL import Image

from apps.auditoria.models import EventoAuditoria
from apps.clientes.models import Cliente
from apps.notificacoes.models import Notificacao
from apps.plataforma.models import Empresa
from apps.veiculos import fotos as veiculos_fotos
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import FotoVeiculo, Veiculo
from apps.vendas import services as vendas_services
from apps.vendas import vitrine, vitrine_publica
from apps.vendas.models import VeiculoNaVitrine, Venda
from comum import arquivos
from comum.erros import Conflito
from comum.limites import (
    VitrineContatoPorEmpresa,
    VitrineContatoPorIPHora,
    VitrineContatoPorWhatsappDia,
)
from seed.ator import como

from .conftest import cliente as cliente_http
from .test_t019_seed_completo import HOST, _api, seed  # noqa: F401 - fixture
from .test_t127_seed import _seed_do_modulo, semeado  # noqa: F401 - fixtures
from .test_t418_vitrine import _foto, _no_plano, _suporte, _texto, _usuario, _veiculo

BASE = "/api/publico/vitrine/"
CABECALHO = f"{BASE}cabecalho/"
CONTATOS = f"{BASE}contatos/"
BIZ, FAN = "k7q2mx4p", "r3t8wd2n"
NAO_ENCONTRADA_ABERTA = {"codigo": "nao_encontrada", "aberta": True}
NAO_ENCONTRADA_FECHADA = {"codigo": "nao_encontrada", "aberta": False}
ENVIADO = "Recebemos seu contato. A Moto Rápida vai chamar você no WhatsApp."
CARLA = {"nome": "Carla Souza", "whatsapp": "85988881234"}
CHAVES_DO_VEICULO = {
    "codigo",
    "caminho",
    "titulo",
    "tipo",
    "ano_modelo",
    "anos",
    "km",
    "cor",
    "combustivel",
    "linha_de_dados",
    "placa_final",
    "revisoes",
    "preco",
    "destaque",
    "rotulo_quero",
    "capa",
    "whatsapp",
}


# --- Apoio ---


@pytest.fixture
def site(seed):
    """No Completo, com as variantes das fotos geradas (a tarefa roda depois do commit, que o
    seed do módulo não faz)."""
    _no_plano("Completo")
    # O schema da conexão guarda a empresa lida antes da mudança de plano: lê de novo.
    connection.set_tenant(Empresa.objects.get(subdominio="motorapida"))
    for foto in veiculos_fotos.sem_variante():
        veiculos_fotos.gerar_variantes(foto)
    return seed


def _publico() -> Any:
    return cliente_http(HOST)


def _get(caminho: str) -> Any:
    return _publico().get(caminho)


def _ok(caminho: str) -> dict[str, Any]:
    resposta = _get(caminho)
    assert resposta.status_code == 200, resposta.content
    assert resposta["Cache-Control"] == "no-store"
    return dict(resposta.json())


def _marca(idade: int = 60) -> str:
    emitida = vitrine_publica._agora_em_segundos() - idade
    return vitrine_publica._assinador().sign(f"{secrets.token_urlsafe(12)}.{emitida}")


def _contato(**campos: Any) -> dict[str, Any]:
    return {
        **CARLA,
        "veiculo": BIZ,
        "autorizo": True,
        "marca": _marca(),
        "site": "",
        **campos,
    }


def _enviar(dados: dict[str, Any], capturar: Any = None) -> Any:
    if capturar is None:
        return _publico().post(CONTATOS, dados, format="json")
    with capturar(execute=True):
        return _publico().post(CONTATOS, dados, format="json")


def _tirar(placa: str) -> None:
    with como(_usuario("Mariana")):
        vitrine.ligar_no_site(_veiculo(placa), False)


def _por(placa: str) -> None:
    with como(_usuario("Mariana")):
        vitrine.ligar_no_site(_veiculo(placa), True)


def _sem_ids(dados: Any) -> bool:
    if isinstance(dados, dict):
        return "id" not in dados and all(_sem_ids(v) for v in dados.values())
    if isinstance(dados, list):
        return all(_sem_ids(v) for v in dados)
    return True


def _do_site() -> list[Venda]:
    return list(Venda.objects.filter(contato_site_em__isnull=False).order_by("pk"))


# --- VEN-24: quando abre e a "não encontrada" ---


def test_ven_24_no_profissional_nada_abre(seed):
    for caminho in (BASE, f"{BASE}veiculos/{BIZ}/"):
        resposta = _get(caminho)
        assert resposta.status_code == 404
        assert resposta.json() == NAO_ENCONTRADA_FECHADA
        assert resposta["Cache-Control"] == "no-store"
    assert _ok(CABECALHO)["aberta"] is False


def test_ven_24_no_completo_as_paginas_abrem(site):
    assert _ok(CABECALHO)["aberta"] is True
    assert _ok(BASE)["lista"]["contagem"] == "2 de 2 motos"
    assert _ok(f"{BASE}veiculos/{BIZ}/")["veiculo"]["codigo"] == BIZ


def _resposta_e_consultas(caminho: str) -> tuple[int, Any, dict[str, str], int]:
    with CaptureQueriesContext(connection) as consultas:
        resposta = _get(caminho)
    # O tamanho muda só com `aberta` (true ou false); o resto é igual.
    cabecalhos = {k: v for k, v in resposta.items() if k.lower() not in ("date", "content-length")}
    return resposta.status_code, resposta.json(), cabecalhos, len(consultas)


def test_ven_24_uma_nao_encontrada_so(site):
    """CA-483-02: fora do site, código que não existe, tirado do site e de volta à frota dão a
    mesma resposta, com o mesmo número de consultas; fechada, a mesma, com `aberta` falso."""
    abertos = [
        _resposta_e_consultas(f"{BASE}veiculos/zzzzzzzz/"),
        _resposta_e_consultas(f"{BASE}veiculos/nao-existe-codigo-longo/"),
    ]
    _tirar("PVE-1A07")
    abertos.append(_resposta_e_consultas(f"{BASE}veiculos/{BIZ}/"))
    _por("PVE-1A07")
    # Deixa de ser vendável (reservado para uma venda, VEN-10): o site o esconde (T-543 · 7).
    veiculos_services.reservar_para_venda(
        _veiculo("PVE-1A07"), veiculos_services.OrigemDaMudanca("venda", 1, "VEN-0001")
    )
    abertos.append(_resposta_e_consultas(f"{BASE}veiculos/{BIZ}/"))
    assert {a[0] for a in abertos} == {404}
    assert all(a[1] == NAO_ENCONTRADA_ABERTA for a in abertos)
    assert len({json.dumps(a[2], sort_keys=True) for a in abertos}) == 1
    assert len({a[3] for a in abertos}) == 1

    with como(_usuario("Mariana")):
        vitrine.publicar(False)
    fechada = _resposta_e_consultas(f"{BASE}veiculos/{FAN}/")
    with como(_usuario("Mariana")):
        vitrine.publicar(True)
    Empresa._base_manager.filter(subdominio="motorapida").update(status="suspensa")
    suspensa = _resposta_e_consultas(f"{BASE}veiculos/{FAN}/")
    Empresa._base_manager.filter(subdominio="motorapida").update(status="em_teste")
    assert fechada[:2] == suspensa[:2] == (404, NAO_ENCONTRADA_FECHADA)
    assert fechada[2] == suspensa[2] == abertos[0][2]


def test_ven_24_so_o_codigo_identifica(site):
    """CA-483-03: o Next separa o código; a API devolve o caminho atual."""
    veiculo = _ok(f"{BASE}veiculos/{BIZ}/")["veiculo"]
    assert veiculo["caminho"] == "/vitrine/honda-biz-125-2023-k7q2mx4p"
    Veiculo.objects.filter(placa="PVE1A07").update(modelo="Biz 125 ES")
    assert _ok(f"{BASE}veiculos/{BIZ}/")["veiculo"]["caminho"] == (
        "/vitrine/honda-biz-125-es-2023-k7q2mx4p"
    )


def test_ven_24_na_hora(site):
    """CA-483-04: sem cache; o preço novo e o "No site" valem no próximo acesso."""
    Veiculo.objects.filter(placa="PVF2B18").update(valor_venda_centavos=1520000)
    pagina = _ok(BASE)
    assert pagina["destaque"]["veiculo"]["preco"] == "R$ 15.200,00"
    _tirar("PVE-1A07")
    assert _get(f"{BASE}veiculos/{BIZ}/").status_code == 404
    assert _ok(BASE)["destaque"]["contagem"] == "1 moto à venda"


def test_ven_24_outra_empresa_nao_ve(site):
    """CA-483-26: o código da Moto Rápida no host de outra empresa é a "não encontrada"."""
    resposta = cliente_http("pedalada.localhost").get(f"{BASE}veiculos/{BIZ}/")
    assert resposta.status_code == 404
    assert resposta.json()["codigo"] == "nao_encontrada"


# --- VEN-25: o que o site mostra ---


def test_ven_25_vitrine_do_seed(site):
    pagina = _ok(BASE)
    assert set(pagina) == {
        "empresa",
        "whatsapp",
        "destaque",
        "lista",
        "contato",
        "formulario",
        "metadados",
    }
    assert pagina["empresa"]["nome_exibicao"] == "Moto Rápida"
    assert "CNPJ" in pagina["empresa"]["rodape"]
    destaque = pagina["destaque"]
    assert destaque["etiqueta"] == "Seminovas revisadas da nossa frota"
    assert destaque["titulo"] == "Moto revisada, com histórico de cada quilômetro"
    assert destaque["contagem"] == "2 motos à venda"
    fan = destaque["veiculo"]
    assert (fan["titulo"], fan["linha_de_dados"], fan["preco"], fan["rotulo_quero"]) == (
        "Honda CG 160 Fan",
        "2023 · 12.480 km · vermelha",
        "R$ 15.500,00",
        "Quero esta moto",
    )
    lista = pagina["lista"]
    assert (lista["titulo"], lista["contagem"], lista["filtros"], lista["vazia"]) == (
        "Motos à venda",
        "2 de 2 motos",
        None,
        None,
    )
    assert [v["codigo"] for v in lista["veiculos"]] == [BIZ, FAN]
    assert [v["destaque"] for v in lista["veiculos"]] == [False, True]
    biz = lista["veiculos"][0]
    assert set(biz) == CHAVES_DO_VEICULO
    assert (biz["titulo"], biz["linha_de_dados"], biz["placa_final"], biz["preco"]) == (
        "Honda Biz 125",
        "2023 · 9.120 km · branca",
        "Placa final …1A07",
        "R$ 12.900,00",
    )
    assert biz["capa"] == {
        "cartao": f"{BASE}veiculos/{BIZ}/fotos/1/cartao/",
        "grande": f"{BASE}veiculos/{BIZ}/fotos/1/grande/",
    }
    assert pagina["contato"]["titulo"] == "Venha ver de perto"
    assert pagina["contato"]["filial"] == "Filial Centro"
    assert pagina["metadados"]["og_titulo"] == "Moto Rápida"
    assert pagina["metadados"]["indexar"] is True


def test_ven_25_nunca_saem(site):
    """CA-483-11: nem placa inteira, chassi, compra, custo, `id` ou dias em estoque."""
    for caminho in (BASE, f"{BASE}veiculos/{BIZ}/"):
        pagina = _ok(caminho)
        texto = json.dumps(pagina, ensure_ascii=False)
        for proibido in ("PVE1A07", "PVE-1A07", "PVF-2B18", "9C2JC4810PR200107", "11.200"):
            assert proibido not in texto, (caminho, proibido)
        assert "1120000" not in texto and "valor_compra" not in texto
        assert _sem_ids(pagina)


@pytest.mark.xfail(
    reason="T-483: o app manutencao ainda não tem as ordens de serviço (como o test_man_03); "
    "o seed fica sem as 4 OS concluídas do PVE-1A07",
    strict=True,
)
def test_ven_25_revisoes_do_seed(site):
    assert _ok(BASE)["lista"]["veiculos"][0]["revisoes"] == "4 revisões registradas"


def test_ven_25_revisoes_e_km(site, monkeypatch):
    """CA-483-09, com o número de ordens concluídas simulado."""
    pve = _veiculo("PVE-1A07").pk
    contagem = {pve: 4}
    monkeypatch.setattr(
        vitrine_publica.manutencao_selectors,
        "concluidas_por_veiculo",
        lambda ids: {i: contagem[i] for i in ids if i in contagem},
    )
    veiculos = _ok(BASE)["lista"]["veiculos"]
    assert (veiculos[0]["revisoes"], veiculos[1]["revisoes"]) == ("4 revisões registradas", None)
    contagem[pve] = 1
    assert _ok(BASE)["lista"]["veiculos"][0]["revisoes"] == "1 revisão registrada"
    with como(_usuario("Mariana")):
        vitrine.configurar({"mostrar_km_revisoes": False})
    biz = _ok(BASE)["lista"]["veiculos"][0]
    assert (biz["linha_de_dados"], biz["km"], biz["revisoes"]) == ("2023 · branca", None, None)


def test_ven_25_pagina_do_veiculo(site):
    pagina = _ok(f"{BASE}veiculos/{BIZ}/")
    assert set(pagina) == {"empresa", "veiculo", "contato", "formulario", "whatsapp", "metadados"}
    veiculo = pagina["veiculo"]
    assert set(veiculo) == CHAVES_DO_VEICULO | {"fotos"}
    assert (veiculo["anos"], veiculo["combustivel"], veiculo["km"]) == (
        "2023/2023",
        "flex",
        "9.120 km",
    )
    assert [f["grande"] for f in veiculo["fotos"]] == [
        f"{BASE}veiculos/{BIZ}/fotos/1/grande/",
        f"{BASE}veiculos/{BIZ}/fotos/2/grande/",
    ]
    meta = pagina["metadados"]
    assert meta["titulo"] == "Honda Biz 125 2023 · Moto Rápida"
    assert meta["og_titulo"] == "Honda Biz 125 2023 · R$ 12.900,00"
    assert meta["og_imagem"].endswith(f"{BASE}veiculos/{BIZ}/fotos/1/cartao/")
    assert meta["canonico"].endswith("/vitrine/honda-biz-125-2023-k7q2mx4p")
    assert pagina["formulario"]["escolhido"] == BIZ


def test_ven_25_consultas_fixas(site):
    """ADR 0045, item 5: a vitrine com mais veículos faz o mesmo número de consultas."""
    _ok(BASE)  # a marca da empresa entra no cache na primeira leitura
    with CaptureQueriesContext(connection) as com_dois:
        _ok(BASE)
    for placa in (
        "PVG-3C29",
        *[
            v.placa
            for v in Veiculo.objects.filter(aluguel_ligado=False, status="disponivel").exclude(
                placa__in=["PVE1A07", "PVF2B18", "PVG3C29"]
            )[:2]
        ],
    ):
        _foto(placa)
        _por(placa)
    for foto in veiculos_fotos.sem_variante():
        veiculos_fotos.gerar_variantes(foto)
    with CaptureQueriesContext(connection) as com_cinco:
        pagina = _ok(BASE)
    assert pagina["lista"]["contagem"] == "5 de 5 motos"
    sql = [[q["sql"][:120] for q in c.captured_queries] for c in (com_dois, com_cinco)]
    assert len(com_cinco) == len(com_dois), "\n".join([*sql[0], "----", *sql[1]])


def test_ven_25_lista_com_carro_tem_filtro(site):
    pvg = _veiculo("PVG-3C29")
    Veiculo.objects.filter(pk=pvg.pk).update(tipo_veiculo="carro")
    _foto("PVG-3C29")
    _por("PVG-3C29")
    pagina = _ok(BASE)
    assert pagina["lista"]["titulo"] == "Veículos à venda"
    assert pagina["destaque"]["contagem"] == "3 veículos à venda"
    assert pagina["lista"]["filtros"] == [
        {"valor": "todos", "rotulo": "Todos", "contagem": "3 de 3 veículos"},
        {"valor": "moto", "rotulo": "Motos", "contagem": "2 de 3 veículos"},
        {"valor": "carro", "rotulo": "Carros", "contagem": "1 de 3 veículos"},
    ]
    carro = next(v for v in pagina["lista"]["veiculos"] if v["tipo"] == "carro")
    assert carro["rotulo_quero"] == "Quero este carro"


def test_ven_25_lista_vazia(site):
    _tirar("PVE-1A07")
    _tirar("PVF-2B18")
    pagina = _ok(BASE)
    assert pagina["lista"]["veiculos"] == []
    assert pagina["lista"]["vazia"]["texto"] == (
        "Nenhum veículo à venda agora. Fale com a gente pelo WhatsApp."
    )
    assert pagina["destaque"]["veiculo"] is None
    assert pagina["contato"] is not None


def test_ven_25_textos_da_locadora_como_texto(site):
    """CA-483-07: o título vai como foi digitado; quem escapa é a página."""
    titulo = "<b>Promoção</b> <script>alert(1)</script>"
    with como(_usuario("Mariana")):
        vitrine.configurar({"titulo": titulo})
    pagina = _ok(BASE)
    assert pagina["destaque"]["titulo"] == titulo
    assert pagina["metadados"]["og_descricao"] == titulo


# --- Fotos (VEN-25, ADR 0045, item 8) ---


def test_ven_25_foto_302_para_a_variante(site):
    resposta = _get(f"{BASE}veiculos/{BIZ}/fotos/1/cartao/")
    assert resposta.status_code == 302
    assert resposta["Cache-Control"] == "no-store"
    capa = FotoVeiculo.ativos.get(veiculo__placa="PVE1A07", capa=True)
    destino = resposta["Location"]
    assert capa.variante_cartao.name.split("/")[-1] in destino
    assert capa.arquivo.name.split("/")[-1] not in destino
    for errado in ("fotos/3/cartao/", "fotos/1/enorme/", "fotos/0/grande/"):
        nao = _get(f"{BASE}veiculos/{BIZ}/{errado}")
        assert (nao.status_code, nao.json()) == (404, NAO_ENCONTRADA_ABERTA), errado
    _tirar("PVE-1A07")
    assert _get(f"{BASE}veiculos/{BIZ}/fotos/1/cartao/").status_code == 404


def test_ven_25_url_assinada_de_120_segundos(site, relogio):
    url = vitrine_publica.url_da_foto(BIZ, 1, "grande")
    assert "expira=" in url
    expira = int(url.split("expira=")[1].split("&")[0])
    agora = int(relogio.agora.timestamp())
    assert expira - agora == 120


def _jpeg_com_exif() -> bytes:
    imagem = Image.new("RGB", (2400, 1800), (120, 30, 30))
    exif = Image.Exif()
    exif[0x010F] = "CameraFicticia"  # Make
    exif[0x0110] = "Modelo X"  # Model
    exif[0x9003] = "2026:10:01 10:00:00"  # DateTimeOriginal
    saida = io.BytesIO()
    imagem.save(saida, format="JPEG", exif=exif.tobytes())
    return saida.getvalue()


def test_ven_25_variantes_sem_metadados(site):
    """CA-483-12: as variantes não levam EXIF nem perfil de cor, e têm 640 e 1600 px."""
    pvg = _veiculo("PVG-3C29")
    with como(_usuario("Mariana")):
        foto = veiculos_services.enviar_foto(
            pvg, SimpleUploadedFile("camera.jpg", _jpeg_com_exif(), content_type="image/jpeg")
        )
    assert veiculos_fotos.gerar_variantes(foto) is True
    assert veiculos_fotos.gerar_variantes(foto) is False  # idempotente
    for campo, lado in (("variante_cartao", 640), ("variante_grande", 1600)):
        conteudo = arquivos.provedor().ler(getattr(foto, campo).name)
        with Image.open(io.BytesIO(conteudo)) as variante:
            assert variante.format == "JPEG"
            assert max(variante.size) == lado
            assert not variante.getexif()
            assert "icc_profile" not in variante.info and "exif" not in variante.info


def test_ven_25_ultima_foto_do_veiculo_no_site(site):
    """CA-483-25: a última foto do PVF-2B18 no site não sai; trocar pode; fora do site, sai."""
    pvf = _veiculo("PVF-2B18")
    foto = FotoVeiculo.ativos.get(veiculo=pvf)
    with como(_usuario("Mariana")), pytest.raises(Conflito) as erro:
        veiculos_services.apagar_foto(pvf, foto.pk)
    assert (erro.value.codigo, erro.value.mensagem) == (
        "VEN-25",
        "Tire o veículo do site antes de apagar a última foto.",
    )
    assert FotoVeiculo.ativos.filter(veiculo=pvf).count() == 1
    with como(_usuario("Mariana")):
        nova = veiculos_services.trocar_foto(
            pvf, foto.pk, SimpleUploadedFile("n.jpg", _jpeg_com_exif(), content_type="image/jpeg")
        )
    _tirar("PVF-2B18")
    with como(_usuario("Mariana")):
        veiculos_services.apagar_foto(pvf, nova.pk)
    assert FotoVeiculo.ativos.filter(veiculo=pvf).count() == 0


# --- Seleção (VEN-21, VEN-24) ---


def test_ven_24_selecao(site):
    selecao = vitrine.criar_selecao(
        [_veiculo("PVE-1A07"), _veiculo("PVF-2B18")], _usuario("Bruna")
    ).selecao
    caminho = f"{BASE}selecoes/{selecao.codigo}/"
    pagina = _ok(caminho)
    assert [v["codigo"] for v in pagina["veiculos"]] == [BIZ, FAN]
    assert set(pagina["veiculos"][0]) == CHAVES_DO_VEICULO
    assert pagina["metadados"]["titulo"] == "Veículos escolhidos para você · Moto Rápida"
    assert (pagina["metadados"]["indexar"], pagina["metadados"]["og_imagem"]) == (False, None)
    _tirar("PVF-2B18")
    assert [v["codigo"] for v in _ok(caminho)["veiculos"]] == [BIZ]
    _tirar("PVE-1A07")
    vazia = _ok(caminho)
    assert vazia["veiculos"] == [] and vazia["vazia"]["texto"] == (
        "Estes veículos não estão mais à venda."
    )
    assert vazia["contagem"] is None
    assert vazia["contato"]["filial"] == "Filial Centro"
    _por("PVE-1A07")
    assert [v["codigo"] for v in _ok(caminho)["veiculos"]] == [BIZ]
    nao = _get(f"{BASE}selecoes/naoexiste123/")
    assert (nao.status_code, nao.json()) == (404, NAO_ENCONTRADA_ABERTA)


CHAVES_DA_SELECAO = {
    "empresa",
    "titulo",
    "contagem",
    "whatsapp",
    "veiculos",
    "vazia",
    "contato",
    "metadados",
}


def test_ven_25_pagina_da_selecao(site):
    """CA-483-15, ponto T-483 qa · 1 (opção C): a contagem e o "Venha ver de perto" da filial
    exibida, sem o formulário; lista fechada de chaves."""
    selecao = vitrine.criar_selecao(
        [_veiculo("PVE-1A07"), _veiculo("PVF-2B18")], _usuario("Bruna")
    ).selecao
    caminho = f"{BASE}selecoes/{selecao.codigo}/"
    pagina = _ok(caminho)
    assert set(pagina) == CHAVES_DA_SELECAO
    assert "formulario" not in pagina
    assert pagina["contagem"] == "Moto Rápida · 2 motos"
    assert set(pagina["contato"]) == {"titulo", "filial", "endereco", "horario", "telefone"}
    assert pagina["contato"] == _ok(BASE)["contato"]
    assert (pagina["contato"]["titulo"], pagina["contato"]["filial"]) == (
        "Venha ver de perto",
        "Filial Centro",
    )
    assert pagina["contato"]["telefone"] == "(85) 3212-3344"
    assert _sem_ids(pagina)
    _tirar("PVF-2B18")
    assert _ok(caminho)["contagem"] == "Moto Rápida · 1 moto"


def test_ven_25_contagem_da_selecao_com_moto_e_carro(site):
    pvg = _veiculo("PVG-3C29")
    Veiculo.objects.filter(pk=pvg.pk).update(tipo_veiculo="carro")
    _foto("PVG-3C29")
    _por("PVG-3C29")
    selecao = vitrine.criar_selecao(
        [_veiculo("PVE-1A07"), _veiculo("PVF-2B18"), _veiculo("PVG-3C29")], _usuario("Bruna")
    ).selecao
    assert _ok(f"{BASE}selecoes/{selecao.codigo}/")["contagem"] == "Moto Rápida · 3 veículos"


def test_ven_25_selecao_consultas_fixas(site):
    """ADR 0045, item 5: a seleção com mais veículos faz as mesmas consultas, e a que não abre
    (código que não existe, vitrine fechada) dá o mesmo 404 com as mesmas consultas."""
    for placa in (
        "PVG-3C29",
        *[
            v.placa
            for v in Veiculo.objects.filter(aluguel_ligado=False, status="disponivel").exclude(
                placa__in=["PVE1A07", "PVF2B18", "PVG3C29"]
            )[:2]
        ],
    ):
        _foto(placa)
        _por(placa)
    for foto in veiculos_fotos.sem_variante():
        veiculos_fotos.gerar_variantes(foto)
    no_site = list(VeiculoNaVitrine.objects.filter(no_site=True).select_related("veiculo"))
    assert len(no_site) == 5
    bruna = _usuario("Bruna")
    dois = vitrine.criar_selecao([n.veiculo for n in no_site[:2]], bruna).selecao
    cinco = vitrine.criar_selecao([n.veiculo for n in no_site], bruna).selecao
    _ok(f"{BASE}selecoes/{dois.codigo}/")  # a marca da empresa entra no cache
    with CaptureQueriesContext(connection) as com_dois:
        _ok(f"{BASE}selecoes/{dois.codigo}/")
    with CaptureQueriesContext(connection) as com_cinco:
        pagina = _ok(f"{BASE}selecoes/{cinco.codigo}/")
    assert pagina["contagem"] == "Moto Rápida · 5 motos"
    sql = [[q["sql"][:120] for q in c.captured_queries] for c in (com_dois, com_cinco)]
    assert len(com_cinco) == len(com_dois), "\n".join([*sql[0], "----", *sql[1]])

    inexistente = _resposta_e_consultas(f"{BASE}selecoes/naoexiste123/")
    with como(_usuario("Mariana")):
        vitrine.publicar(False)
    fechada = _resposta_e_consultas(f"{BASE}selecoes/{dois.codigo}/")
    assert inexistente[:2] == (404, NAO_ENCONTRADA_ABERTA)
    assert fechada[:2] == (404, NAO_ENCONTRADA_FECHADA)
    assert fechada[3] == inexistente[3]


# --- VEN-26: WhatsApp ---


def test_ven_26_mensagens_do_whatsapp(site):
    pagina = _ok(BASE)
    assert pagina["whatsapp"]["rotulo"] == "Falar no WhatsApp"
    assert pagina["whatsapp"]["link"].startswith("https://wa.me/5585999990000?text=")
    geral = unquote(pagina["whatsapp"]["link"].split("text=")[1])
    assert geral == "Olá, vi o site da Moto Rápida e quero saber dos veículos à venda."
    biz = unquote(pagina["lista"]["veiculos"][0]["whatsapp"]["link"].split("text=")[1])
    assert biz.startswith(
        "Olá, vi no site da Moto Rápida o Honda Biz 125 2023, placa final 1A07, por "
        "R$ 12.900,00, e quero saber mais. http"
    )
    assert biz.endswith("/vitrine/honda-biz-125-2023-k7q2mx4p")
    assert not _do_site()


# --- VEN-27: o formulário ---


def test_ven_27_formulario_da_vitrine(site):
    formulario = _ok(BASE)["formulario"]
    assert formulario["veiculos"] == [
        {"codigo": BIZ, "rotulo": "Honda Biz 125 2023 · …1A07"},
        {"codigo": FAN, "rotulo": "Honda CG 160 Fan 2023 · …2B18"},
    ]
    assert formulario["escolhido"] is None
    assert formulario["autorizacao"] == (
        "Autorizo a Moto Rápida a usar meu nome e WhatsApp para falar comigo sobre este veículo."
    )
    assert formulario["aviso"].startswith(
        "Seus dados ficam só com a Moto Rápida, para este atendimento."
    )
    assert formulario["botao"] == "Quero ser chamado"


def test_ven_27_recusas_no_campo(site):
    vazio = _enviar({"marca": _marca()})
    assert vazio.status_code == 400
    assert vazio.json()["campos"] == {
        "nome": ["Digite seu nome."],
        "whatsapp": ["Digite o WhatsApp com DDD, só números."],
        "veiculo": ["Escolha o veículo."],
        "autorizo": ["Marque a autorização para enviarmos seu contato."],
    }
    longo = _enviar(_contato(nome="A" * 81, whatsapp="988881234"))
    assert set(longo.json()["campos"]) == {"nome", "whatsapp"}
    assert not _do_site()


def test_ven_27_marca_vencida_ou_falsa(site):
    for numero, marca in enumerate((_marca(idade=25 * 3600), "falsa", "")):
        resposta = _enviar(_contato(marca=marca, whatsapp=f"8597777000{numero}"))
        assert resposta.status_code == 400
        assert resposta.json()["campos"] == {
            "marca": ["A página ficou aberta muito tempo. Atualize e envie de novo."]
        }
    assert _enviar(_contato()).status_code == 201  # depois de atualizar, passa
    assert len(_do_site()) == 1


def test_ven_27_robos_recebem_sucesso_falso(site):
    for dados in (_contato(site="http://spam"), _contato(marca=_marca(idade=1))):
        resposta = _enviar(dados)
        assert (resposta.status_code, resposta.json()) == (201, {"mensagem": ENVIADO})
    assert not _do_site()
    marca = _marca()
    assert _enviar(_contato(marca=marca)).status_code == 201
    repetida = _enviar(_contato(marca=marca, veiculo=FAN, whatsapp="85977776666"))
    assert repetida.status_code == 201
    assert len(_do_site()) == 1  # o nonce é de uso único


def test_ven_27_veiculo_saiu_do_site(site):
    _tirar("PVE-1A07")
    resposta = _enviar(_contato())
    assert resposta.status_code == 409
    assert resposta.json()["codigo"] == "VEN-27"
    assert resposta.json()["mensagem"] == (
        "Este veículo não está mais à venda. Escolha outro ou fale pelo WhatsApp."
    )
    assert _enviar(_contato(veiculo="zzzzzzzz")).status_code == 409
    assert not _do_site()


def test_ven_27_vitrine_fechada(site):
    with como(_usuario("Mariana")):
        vitrine.publicar(False)
    resposta = _enviar(_contato())
    assert (resposta.status_code, resposta.json()) == (404, NAO_ENCONTRADA_FECHADA)


def test_ven_27_limites(site, monkeypatch):
    taxas = VitrineContatoPorIPHora.THROTTLE_RATES
    assert (taxas["vitrine_contato_ip_hora"], taxas["vitrine_contato_ip_dia"]) == (
        "5/hour",
        "20/day",
    )
    assert taxas["vitrine_contato_whatsapp_dia"] == "3/day"
    assert taxas["vitrine_contato_empresa_hora"] == "100/hour"
    assert (taxas["vitrine_pagina_ip"], taxas["vitrine_foto_ip"]) == ("120/min", "600/min")
    monkeypatch.setitem(VitrineContatoPorIPHora.THROTTLE_RATES, "vitrine_contato_ip_hora", "2/hour")
    assert _enviar(_contato()).status_code == 201
    assert _enviar({"marca": _marca()}).status_code == 400  # recusa também conta
    estourou = _enviar(_contato(veiculo=FAN))
    assert estourou.status_code == 429
    assert estourou.json()["mensagem"] == (
        "Recebemos muitos contatos deste aparelho agora. Tente de novo mais tarde ou fale pelo "
        "WhatsApp."
    )
    assert len(_do_site()) == 1


def test_ven_27_limite_por_numero(site, monkeypatch):
    monkeypatch.setitem(
        VitrineContatoPorWhatsappDia.THROTTLE_RATES, "vitrine_contato_whatsapp_dia", "1/day"
    )
    assert _enviar(_contato()).status_code == 201
    assert _enviar(_contato(veiculo=FAN)).status_code == 429
    assert _enviar(_contato(veiculo=FAN, whatsapp="85977776666")).status_code == 201
    chaves = [str(k) for k in getattr(cache, "_cache", {})]
    assert chaves and not any("85988881234" in k for k in chaves)


def test_ven_27_limite_da_empresa(site, monkeypatch):
    monkeypatch.setitem(
        VitrineContatoPorEmpresa.THROTTLE_RATES, "vitrine_contato_empresa_hora", "1/hour"
    )
    assert _enviar(_contato(site="robo")).status_code == 201  # o robô não conta
    assert _enviar(_contato()).status_code == 201
    assert _enviar(_contato(veiculo=FAN, whatsapp="85977776666")).status_code == 429
    assert len(_do_site()) == 1


# --- VEN-28: o contato vira interessado ---


def test_ven_28_contato_vira_interessado(site, relogio, django_capture_on_commit_callbacks):
    """CA-483-19: sem cadastro, a venda guarda o nome e o celular; aviso no sino; auditoria do
    Sistema com o consentimento e sem o nome nem o celular."""
    relogio.em("2026-10-07 10:15")
    clientes = Cliente.objects.count()
    resposta = _enviar(_contato(), django_capture_on_commit_callbacks)
    assert (resposta.status_code, resposta.json()) == (201, {"mensagem": ENVIADO})
    assert resposta["Cache-Control"] == "no-store"
    (venda,) = _do_site()
    assert Cliente.objects.count() == clientes
    assert (venda.status, venda.cliente_id, venda.vendedor_id, venda.origem) == (
        "interessado",
        None,
        None,
        "balcao",
    )
    assert (venda.interessado_nome, venda.interessado_celular, venda.nome_no_site) == (
        "Carla Souza",
        "85988881234",
        "Carla Souza",
    )
    assert venda.veiculo.placa == "PVE1A07" and venda.filial.nome == "Filial Centro"
    avisos = Notificacao.objects.filter(tipo="contato_site")
    assert sorted(a.destinatario.nome for a in avisos) == [
        "Bruna Alves",
        "Mariana Costa",
        "Rodrigo Pinheiro",
    ]
    assert {a.titulo for a in avisos} == {"Novo contato pelo site: Honda Biz 125 (PVE-1A07)."}
    assert {a.link for a in avisos} == {f"/vendas/{venda.pk}"}
    evento = EventoAuditoria.objects.get(acao="venda.criar_pelo_site")
    assert evento.ator_tipo == "sistema"
    autorizacao = (
        "Autorizo a Moto Rápida a usar meu nome e WhatsApp para falar comigo sobre este veículo."
    )
    assert evento.depois["origem"] == "Formulário do site"
    assert evento.depois["autorizacao"] == autorizacao
    assert evento.depois["autorizacao_sha256"] == hashlib.sha256(autorizacao.encode()).hexdigest()
    texto = json.dumps([evento.antes, evento.depois], ensure_ascii=False)
    assert "Carla" not in texto and "98888" not in texto
    faixa = _api(site, "Mariana").get("/api/vendas/mostruario/").json()["vitrine"]
    assert faixa["contatos_7_dias"] == 1
    assert faixa["texto"].endswith("1 contato nos últimos 7 dias")
    detalhe = _api(site, "Bruna").get(f"/api/vendas/{venda.pk}/").json()
    assert detalhe["origem_site"] == {"texto": "Contato pelo site em 07 out, 10:15"}
    assert detalhe["acoes"]["assumir"] == {"permitido": True, "motivo": None}


def test_ven_28_repetido_nao_cria_nem_avisa(site, django_capture_on_commit_callbacks):
    """CA-483-21."""
    _enviar(_contato(), django_capture_on_commit_callbacks)
    avisos = Notificacao.objects.count()
    de_novo = _enviar(_contato(), django_capture_on_commit_callbacks)
    assert (de_novo.status_code, de_novo.json()) == (201, {"mensagem": ENVIADO})
    assert len(_do_site()) == 1 and Notificacao.objects.count() == avisos
    _enviar(_contato(veiculo=FAN), django_capture_on_commit_callbacks)
    assert len(_do_site()) == 2 and Notificacao.objects.count() == avisos + 3


def test_ven_28_cliente_que_ja_existe(site):
    """CA-483-22: o celular do Lucas usa o cadastro dele, que não muda."""
    lucas = Cliente.objects.get(nome="Lucas Ferreira")
    antes = (lucas.nome, lucas.documento, lucas.status, lucas.atualizado_em)
    assert _enviar(_contato(nome="Lucas F.", whatsapp=lucas.celular)).status_code == 201
    (venda,) = _do_site()
    lucas.refresh_from_db()
    assert (lucas.nome, lucas.documento, lucas.status, lucas.atualizado_em) == antes
    assert (venda.cliente_id, venda.interessado_nome, venda.nome_no_site) == (
        lucas.pk,
        "",
        "Lucas F.",
    )
    detalhe = _api(site, "Mariana").get(f"/api/vendas/{venda.pk}/").json()
    assert detalhe["nome_no_site"] == "Lucas F."


def test_ven_28_mais_de_um_cliente_com_o_celular(site):
    """Caso 2 da ADR: o mais recente entre `ativo` e `incompleto`; senão, entre `bloqueado` e
    `inativo`."""
    from apps.clientes.selectors import pelo_celular

    tres = list(Cliente.objects.filter(status="ativo").order_by("pk")[:3])
    numero = "85911112222"
    datas = ("2025-03-01", "2026-01-10", "2026-09-05")
    for cliente, status, dia in zip(tres, ("inativo", "ativo", "incompleto"), datas, strict=True):
        Cliente._base_manager.filter(pk=cliente.pk).update(
            celular=numero, status=status, criado_em=f"{dia}T12:00:00Z"
        )
    achado = pelo_celular(numero)
    assert achado is not None and achado.pk == tres[2].pk
    Cliente._base_manager.filter(pk=tres[2].pk).update(status="bloqueado", bloqueio_motivo="manual")
    Cliente._base_manager.filter(pk=tres[1].pk).update(status="inativo")
    achado = pelo_celular(numero)
    assert achado is not None and achado.pk == tres[2].pk
    Cliente._base_manager.filter(pk=tres[2].pk).update(criado_em="2024-01-01T12:00:00Z")
    achado = pelo_celular(numero)
    assert achado is not None and achado.pk == tres[1].pk


def test_ven_28_assumir(site, relogio):
    """CA-483-20: a Bruna assume; o Rodrigo, depois, recebe o 409 com o nome dela."""
    assert _enviar(_contato()).status_code == 201
    (venda,) = _do_site()
    lista = _api(site, "Bruna").get("/api/vendas/").json()["resultados"]
    assert venda.pk in [v["id"] for v in lista]
    assumida = _api(site, "Bruna").post(f"/api/vendas/{venda.pk}/assumir/")
    assert assumida.status_code == 200, assumida.json()
    assert assumida.json()["vendedor"]["nome"] == "Bruna Alves"
    assert assumida.json()["acoes"]["assumir"]["permitido"] is False
    depois = _api(site, "Rodrigo").post(f"/api/vendas/{venda.pk}/assumir/")
    assert depois.status_code == 409
    assert depois.json()["codigo"] == "VEN-28"
    assert depois.json()["mensagem"] == "Esta venda já foi assumida por Bruna Alves."
    venda.refresh_from_db()
    assert venda.vendedor is not None and venda.vendedor.nome == "Bruna Alves"
    assert EventoAuditoria.objects.filter(acao="venda.assumir", objeto_id=venda.pk).count() == 1


def test_ven_28_suporte_nao_assume(site):
    assert _enviar(_contato()).status_code == 201
    (venda,) = _do_site()
    resposta = _suporte().post(f"/api/vendas/{venda.pk}/assumir/")
    assert resposta.status_code == 403
    assert resposta.json()["codigo"] == "PLT-07"


def test_ven_28_agir_sem_assumir(site):
    """ADR 0045, item 12: a primeira ação que edita a venda grava quem agiu como vendedor."""
    assert _enviar(_contato()).status_code == 201
    (venda,) = _do_site()
    bruna = _usuario("Bruna")
    with como(bruna):
        vendas_services.editar(venda, {}, bruna)
    venda.refresh_from_db()
    assert venda.vendedor_id == bruna.pk
    assert EventoAuditoria.objects.filter(acao="venda.assumir", objeto_id=venda.pk).exists()


def test_ven_28_trocar_vendedor(site):
    assert _enviar(_contato()).status_code == 201
    (venda,) = _do_site()
    assert _api(site, "Bruna").post(f"/api/vendas/{venda.pk}/assumir/").status_code == 200
    mariana = _usuario("Mariana")
    pela_bruna = _api(site, "Bruna").patch(
        f"/api/vendas/{venda.pk}/vendedor/", {"vendedor_id": mariana.pk}, format="json"
    )
    assert pela_bruna.status_code == 403
    pelo_rodrigo = _api(site, "Rodrigo").patch(
        f"/api/vendas/{venda.pk}/vendedor/", {"vendedor_id": mariana.pk}, format="json"
    )
    assert pelo_rodrigo.status_code == 200, pelo_rodrigo.json()
    assert pelo_rodrigo.json()["mensagem"] == "Vendedor trocado para Mariana Costa."
    assert pelo_rodrigo.json()["venda"]["vendedor"]["nome"] == "Mariana Costa"
    joao = _usuario("João")
    errado = _api(site, "Rodrigo").patch(
        f"/api/vendas/{venda.pk}/vendedor/", {"vendedor_id": joao.pk}, format="json"
    )
    assert errado.status_code == 400


def test_ven_28_site_sem_vendedor_nao_troca(site):
    """Ponto T-483 qa · 3 (A): sem vendedor, só "Assumir"; a troca é recusada (409 VEN-28)."""
    assert _enviar(_contato()).status_code == 201
    (venda,) = _do_site()
    detalhe = _api(site, "Rodrigo").get(f"/api/vendas/{venda.pk}/").json()
    assert detalhe["acoes"]["assumir"]["permitido"] is True
    assert detalhe["acoes"]["trocar_vendedor"] == {
        "permitido": False,
        "motivo": None,
        "janela": None,
    }
    resposta = _api(site, "Rodrigo").patch(
        f"/api/vendas/{venda.pk}/vendedor/", {"vendedor_id": _usuario("Bruna").pk}, format="json"
    )
    assert resposta.status_code == 409
    assert (resposta.json()["codigo"], resposta.json()["mensagem"]) == (
        "VEN-28",
        "Esta venda ainda não tem vendedor. Toque em Assumir.",
    )
    venda.refresh_from_db()
    assert venda.vendedor_id is None
    assert _api(site, "Rodrigo").post(f"/api/vendas/{venda.pk}/assumir/").status_code == 200
    depois = _api(site, "Rodrigo").get(f"/api/vendas/{venda.pk}/").json()
    assert depois["acoes"]["trocar_vendedor"]["permitido"] is True


def test_ven_28_suporte_nao_troca_vendedor(site):
    """Ponto T-483 qa · 4 (A): nem com "ver e editar"; a ação não aparece e a API recusa."""
    assert _enviar(_contato()).status_code == 201
    (venda,) = _do_site()
    assert _api(site, "Bruna").post(f"/api/vendas/{venda.pk}/assumir/").status_code == 200
    suporte = _suporte()
    detalhe = suporte.get(f"/api/vendas/{venda.pk}/")
    assert detalhe.status_code == 200
    assert detalhe.json()["acoes"]["trocar_vendedor"]["permitido"] is False
    resposta = suporte.patch(
        f"/api/vendas/{venda.pk}/vendedor/", {"vendedor_id": _usuario("Rodrigo").pk}, format="json"
    )
    assert resposta.status_code == 403
    assert (resposta.json()["codigo"], resposta.json()["mensagem"]) == (
        "PLT-07",
        "No modo suporte você não troca o vendedor.",
    )
    venda.refresh_from_db()
    assert venda.vendedor is not None and venda.vendedor.nome == "Bruna Alves"


def test_ven_28_conta_no_funil_como_balcao(site):
    assert _enviar(_contato()).status_code == 201
    (venda,) = _do_site()
    assert venda.origem == "balcao"
    assert (
        VeiculoNaVitrine.objects.get(codigo=BIZ).veiculo.status == "disponivel"
    )  # VEN-10: a proposta não reserva


def test_ven_28_seed_do_caso_contato_pelo_site(site, relogio, django_capture_on_commit_callbacks):
    """O caso "Contato pelo site em 07 out" do seed (`seed_moto_rapida --caso contato-site`)."""
    from seed import contato_site

    with django_capture_on_commit_callbacks(execute=True):
        assert contato_site.simular_contatos(relogio) is True
    vendas = _do_site()
    assert len(vendas) == 3
    carla_biz, carla_fan, lucas = vendas
    assert (carla_biz.veiculo.placa, carla_fan.veiculo.placa) == ("PVE1A07", "PVF2B18")
    assert carla_biz.vendedor is not None and lucas.cliente is not None
    assert carla_biz.vendedor.nome == "Bruna Alves" and carla_fan.vendedor_id is None
    assert lucas.cliente.nome == "Lucas Ferreira" and lucas.nome_no_site == "Lucas F."
    assert contato_site.simular_contatos(relogio) is False
    faixa = _api(site, "Mariana").get("/api/vendas/mostruario/").json()["vitrine"]
    assert faixa["contatos_7_dias"] == 3


def test_ven_28_contato_conta_so_7_dias(site, relogio):
    assert _enviar(_contato()).status_code == 201
    relogio.em("2026-10-15 12:00")
    from apps.vendas import selectors

    assert selectors.contatos_da_vitrine(relogio.agora - timedelta(days=7)) == 0


# --- Revisão da segurança de 01 dez 2026 (docs/seguranca/2026-12-01-t483-vitrine-publica.md) ---


def test_ven_24_nul_no_codigo_e_a_nao_encontrada(site):
    """S2: o NUL no código do veículo, da seleção e da foto dá o 404 único (mesmo corpo,
    cabeçalhos e consultas do código que não existe), e não 500."""
    for nul, inexistente in (
        (f"{BASE}veiculos/ab%00cd/", f"{BASE}veiculos/zzzzzzzz/"),
        (f"{BASE}selecoes/ab%00/", f"{BASE}selecoes/naoexiste123/"),
        (f"{BASE}veiculos/ab%00/fotos/1/cartao/", f"{BASE}veiculos/zzzzzzzz/fotos/1/cartao/"),
        (f"{BASE}veiculos/{BIZ}%00/", f"{BASE}veiculos/zzzzzzzz/"),
    ):
        assert _resposta_e_consultas(nul) == _resposta_e_consultas(inexistente), nul
        assert _resposta_e_consultas(nul)[:2] == (404, NAO_ENCONTRADA_ABERTA)


def test_ven_27_nul_no_contato_nao_queima_a_marca(site):
    """S2: o NUL no veículo responde o 409 da regra e, no nome, a recusa do campo; nenhum dos
    dois grava o nonce, e a mesma marca passa no envio certo."""
    marca = _marca()
    veiculo = _enviar(_contato(marca=marca, veiculo=f"{BIZ}\x00"))
    assert (veiculo.status_code, veiculo.json()["codigo"]) == (409, "VEN-27")
    nome = _enviar(_contato(marca=marca, nome="Carla\x00"))
    assert (nome.status_code, nome.json()["campos"]) == (400, {"nome": ["Digite seu nome."]})
    assert not _do_site()
    assert _enviar(_contato(marca=marca)).status_code == 201
    assert len(_do_site()) == 1


@pytest.mark.parametrize(
    "nome",
    [
        "Carla‮ Souza",  # inverte a direção do texto (Cf)
        "Carla\nLigue (11) 90000-0000",  # quebra de linha (Cc)
        "Carla\tSouza",  # tabulação (Cc)
        "Carla​Souza",  # largura zero (Cf)
        "Carla Souza",  # separador de linha (Zl)
        "Carla Souza",  # separador de parágrafo (Zp)
        "   ",
    ],
)
def test_ven_27_nome_sem_controle(site, nome):
    """S3: caractere de controle, de formato ou separador de linha no nome é "Digite seu
    nome.", e nada é gravado."""
    resposta = _enviar(_contato(nome=nome))
    assert (resposta.status_code, resposta.json()["campos"]) == (
        400,
        {"nome": ["Digite seu nome."]},
    )
    assert not _do_site()


def test_ven_27_nome_normalizado(site):
    """S3: o nome vai em NFC, com os espaços repetidos juntados; o limite de 80 vale depois."""
    decomposto = "  José   da  Silva  "  # "e" + acento combinado, espaço duro
    assert _enviar(_contato(nome=decomposto)).status_code == 201
    (venda,) = _do_site()
    assert venda.nome_no_site == venda.interessado_nome == "José da Silva"
    assert vitrine_publica.nome_limpo("A" * 40 + "    " + "B" * 39) == "A" * 40 + " " + "B" * 39
    assert vitrine_publica.nome_limpo("A" * 81) is None


def test_ven_27_piso_de_tempo_em_todo_201(site, settings, monkeypatch):
    """S4: o verdadeiro, o repetido e o robô terminam no mesmo piso desde o início do pedido;
    a recusa não espera, e o pedido que já passou do piso não dorme. Relógio simulado."""
    from apps.vendas.api import vitrine_publica as api

    settings.GIRO_VITRINE_PISO_DO_CONTATO_MS = 300
    tempos: list[float] = []
    dormidas: list[float] = []
    monkeypatch.setattr(api, "_relogio", lambda: tempos.pop(0))
    monkeypatch.setattr(api, "_dormir", dormidas.append)

    def enviar(dados: dict[str, Any], gasto: float) -> int:
        tempos.extend([10.0, 10.0 + gasto])
        return int(_enviar(dados).status_code)

    assert enviar(_contato(), 0.07) == 201  # verdadeiro
    assert enviar(_contato(), 0.03) == 201  # repetido
    assert enviar(_contato(site="robo", veiculo=FAN), 0.02) == 201  # robô
    assert len(_do_site()) == 1
    assert [round(g + d, 6) for g, d in zip((0.07, 0.03, 0.02), dormidas, strict=True)] == [0.3] * 3
    tempos.clear()
    tempos.extend([10.0, 10.0])
    assert _enviar({"marca": _marca()}).status_code == 400
    assert len(dormidas) == 3  # a recusa não chega ao piso
    tempos.clear()
    assert enviar(_contato(veiculo=FAN, whatsapp="85977776666"), 0.5) == 201
    assert len(dormidas) == 3  # já passou do piso


def test_ven_25_rodape_so_com_a_vitrine_aberta(seed):
    """S5: fechada, o cabeçalho manda a marca sem a razão social e o CNPJ."""
    fechada = _ok(CABECALHO)
    assert fechada["aberta"] is False
    assert fechada["empresa"]["rodape"] is None
    assert fechada["empresa"]["nome_exibicao"] == "Moto Rápida"
    _no_plano("Completo")
    connection.set_tenant(Empresa.objects.get(subdominio="motorapida"))
    aberta = _ok(CABECALHO)
    assert aberta["aberta"] is True
    assert aberta["empresa"]["rodape"] == "Moto Rápida Locações Ltda · CNPJ 12.345.678/0001-95"


def test_ven_24_cabecalho_tem_limite_proprio(site, monkeypatch):
    """O cabeçalho (pedido pelo Next em toda visita, para a "não encontrada") não gasta o limite
    das páginas, e tem o dele."""
    taxas = VitrineContatoPorIPHora.THROTTLE_RATES
    assert taxas["vitrine_cabecalho_ip"] == "120/min"
    monkeypatch.setitem(taxas, "vitrine_pagina_ip", "1/min")
    monkeypatch.setitem(taxas, "vitrine_cabecalho_ip", "2/min")
    assert _get(BASE).status_code == 200
    assert _get(BASE).status_code == 429
    assert _get(CABECALHO).status_code == 200
    assert _get(CABECALHO).status_code == 200
    assert _get(CABECALHO).status_code == 429


# --- Decisões do dono sobre a revisão de segurança (01 dez 2026, #736) ---


@pytest.mark.parametrize(
    "nome", ["Carla Souza", "D'Ávila", "Ana-Maria", "J. Pereira", "Zoë Müller"]
)
def test_ven_27_nome_so_com_letras_aceitos(site, nome):
    """CA-483-18b: letras de qualquer alfabeto, espaço, apóstrofo, hífen e ponto."""
    assert _enviar(_contato(nome=nome)).status_code == 201
    (venda,) = _do_site()
    assert venda.nome_no_site == nome


@pytest.mark.parametrize(
    "nome",
    [
        "Carla 2",
        "Ligue (11) 90000-0000",
        "carla@exemplo.com",
        "www.exemplo.com",
        "Carla/Souza",
    ],
)
def test_ven_27_nome_so_com_letras_recusados(site, nome):
    """CA-483-18b: número, arroba, barra, parêntese e link são "Digite seu nome."."""
    resposta = _enviar(_contato(nome=nome))
    assert (resposta.status_code, resposta.json()["campos"]) == (
        400,
        {"nome": ["Digite seu nome."]},
    )
    assert not _do_site()


@pytest.mark.parametrize(
    "nome",
    ["Zoë", "Nguyễn Văn An", "Ştefan", "अनिल कुमार", "Иван Петров", "José Lima"],
)
def test_ven_27_nome_com_acento_aceito(site, nome):
    """Segurança B1 (03 dez 2026): o nome real com acento, de qualquer alfabeto, segue aceito; o
    acento digitado separado é juntado à letra (NFC)."""
    assert _enviar(_contato(nome=nome)).status_code == 201
    (venda,) = _do_site()
    assert venda.nome_no_site == unicodedata.normalize("NFC", nome)


@pytest.mark.parametrize(
    "nome",
    [
        "ㅤㅤ ㅤ",  # preenchimento do coreano, invisível
        "ᅟᅠ",
        "Ana ﾠ",
        "Ana️",  # seletor de variação
        "A͏na",  # junção de grafemas
        "Ana\U000e0100",
        "a" + "́" * 60,  # acentos empilhados
        "x̀́̂̃",  # 4 marcas sobre a mesma letra
        "́Ana",  # marca fora de uma letra
        "Ana ́",
        ".",
        "-",
        "'",
        ". . .",
    ],
)
def test_ven_27_nome_invisivel_empilhado_ou_sem_letra_recusado(site, nome):
    """Segurança B1 (03 dez 2026): letra ou marca invisível, marcas empilhadas e nome sem nenhuma
    letra são "Digite seu nome." (`VEN-27`)."""
    resposta = _enviar(_contato(nome=nome))
    assert (resposta.status_code, resposta.json()["campos"]) == (
        400,
        {"nome": ["Digite seu nome."]},
    )
    assert not _do_site()


def test_ven_28_aviso_sem_nome_nem_whatsapp(site, django_capture_on_commit_callbacks):
    """CA-483-19 (ponto T-483 seg · 3): o aviso não leva o nome nem o WhatsApp do visitante."""
    assert _enviar(_contato(), django_capture_on_commit_callbacks).status_code == 201
    titulos = set(Notificacao.objects.filter(tipo="contato_site").values_list("titulo", flat=True))
    assert titulos == {"Novo contato pelo site: Honda Biz 125 (PVE-1A07)."}


def test_ven_28_perder_sem_assumir(site):
    """CA-483-20b (ponto T-483 seg · 4): o vendedor assume antes de marcar como perdida; o gerente
    marca sem assumir, e a venda fica perdida sem vendedor."""
    assert _enviar(_contato()).status_code == 201
    assert _enviar(_contato(veiculo=FAN)).status_code == 201
    biz, fan = _do_site()
    bruna, rodrigo = _api(site, "Bruna"), _api(site, "Rodrigo")
    sem_assumir = bruna.get(f"/api/vendas/{biz.pk}/").json()
    assert sem_assumir["acoes"]["perder"] is False
    assert sem_assumir["perder_texto"] is None
    recusada = bruna.post(f"/api/vendas/{biz.pk}/perder/", {"motivo": "Desistiu"}, format="json")
    assert recusada.status_code == 403
    assert recusada.json()["codigo"] == "VEN-28"
    assert recusada.json()["mensagem"] == "Assuma a venda antes de marcar como perdida."
    biz.refresh_from_db()
    assert (biz.status, biz.vendedor_id) == ("interessado", None)
    assert bruna.post(f"/api/vendas/{biz.pk}/assumir/").status_code == 200
    assumida = bruna.get(f"/api/vendas/{biz.pk}/").json()
    assert assumida["acoes"]["perder"] is True
    assert assumida["perder_texto"] == (
        "A venda sai das abertas e o veículo fica livre para outra proposta."
    )
    perdida = bruna.post(f"/api/vendas/{biz.pk}/perder/", {"motivo": "Desistiu"}, format="json")
    assert perdida.status_code == 200, perdida.json()

    do_gerente = rodrigo.get(f"/api/vendas/{fan.pk}/").json()
    assert do_gerente["acoes"]["perder"] is True
    assert do_gerente["perder_texto"] is not None
    pelo_gerente = rodrigo.post(
        f"/api/vendas/{fan.pk}/perder/", {"motivo": "Não atende"}, format="json"
    )
    assert pelo_gerente.status_code == 200, pelo_gerente.json()
    fan.refresh_from_db()
    assert (fan.status, fan.vendedor_id) == ("perdida", None)
    evento = EventoAuditoria.objects.filter(objeto_id=fan.pk, acao="venda.perder").get()
    assert evento.ator_nome == "Rodrigo Pinheiro"


def _vendas_da_carla(site: Any) -> tuple[Venda, Venda, Venda]:
    """As duas vendas do site da Carla (PVE-1A07 em `interessado`, PVF-2B18 já `perdida`) e a do
    interessado rápido do balcão com o mesmo celular (CA-483-20c)."""
    assert _enviar(_contato()).status_code == 201
    assert _enviar(_contato(veiculo=FAN)).status_code == 201
    biz, fan = _do_site()
    with como(_usuario("Rodrigo")):
        vendas_services.perder(fan, "Comprou em outra loja", _usuario("Rodrigo"))
    balcao = _api(site, "Bruna").post(
        "/api/vendas/",
        {
            "veiculo_id": _veiculo("PVE-1A07").pk,
            "acao": "interessado",
            "interessado": {"nome": "Carla S.", "celular": "85988881234"},
        },
        format="json",
    )
    assert balcao.status_code == 201, balcao.json()
    return biz, fan, Venda.objects.get(pk=balcao.json()["id"])


def test_ven_28_apagar_dados_do_interessado(site):
    """CA-483-20c (pontos T-483 seg · 1 e 2): o administrador apaga o nome e o celular de todas
    as vendas sem cadastro com aquele celular; a em andamento vai para perdida."""
    biz, fan, balcao = _vendas_da_carla(site)
    mariana = _api(site, "Mariana")
    acao = mariana.get(f"/api/vendas/{biz.pk}/").json()["acoes"]["apagar_dados_interessado"]
    assert acao["permitido"] is True and acao["motivo"] is None
    assert acao["janela"] == {
        "titulo": "Apagar dados do interessado",
        "texto": "O nome e o celular de Carla Souza saem destas vendas, sem volta:",
        "vendas": [
            {"id": biz.pk, "codigo": biz.codigo, "veiculo": "Honda Biz 125"},
            {"id": fan.pk, "codigo": fan.codigo, "veiculo": "Honda CG 160 Fan"},
            {"id": balcao.pk, "codigo": balcao.codigo, "veiculo": "Honda Biz 125"},
        ],
        "em_andamento": "A venda em andamento vai para perdida.",
        "aviso": "Use só quando a pessoa pedir.",
    }
    na_lista = mariana.get("/api/vendas/").json()["resultados"]
    item = next(v for v in na_lista if v["id"] == biz.pk)
    assert item["acoes"]["apagar_dados_interessado"]["janela"] is None
    rota = f"/api/vendas/{biz.pk}/apagar-dados-interessado/"
    sem_motivo = mariana.post(rota, {"motivo": " "}, format="json")
    assert sem_motivo.status_code == 400
    assert sem_motivo.json()["campos"] == {"motivo": ["Informe o motivo."]}

    feito = mariana.post(rota, {"motivo": "Pedido por telefone em 08 out"}, format="json")
    assert feito.status_code == 200, feito.json()
    assert feito.json()["mensagem"] == "Dados do interessado apagados em 3 vendas."
    assert feito.json()["venda"]["acoes"]["apagar_dados_interessado"]["permitido"] is False
    for venda in (biz, fan, balcao):
        venda.refresh_from_db()
        assert (venda.interessado_nome, venda.interessado_celular, venda.nome_no_site) == (
            "Interessado anonimizado",
            "",
            "",
        )
    assert (biz.status, biz.motivo_perda) == ("perdida", "Dados apagados a pedido do titular")
    assert (balcao.status, balcao.motivo_perda) == (
        "perdida",
        "Dados apagados a pedido do titular",
    )
    assert (fan.status, fan.motivo_perda) == ("perdida", "Comprou em outra loja")
    assert biz.contato_site_em is not None and biz.veiculo.placa == "PVE1A07"
    eventos = EventoAuditoria.objects.filter(acao="venda.anonimizar_interessado")
    assert sorted(e.objeto_id or 0 for e in eventos) == sorted([biz.pk, fan.pk, balcao.pk])
    for evento in eventos:
        assert (evento.ator_nome, evento.motivo, evento.regra) == (
            "Mariana Costa",
            "Pedido por telefone em 08 out",
            "AUD-06",
        )
        assert evento.ip
        texto = json.dumps([evento.antes, evento.depois], ensure_ascii=False)
        assert "Carla" not in texto and "98888" not in texto
        assert evento.depois == {"nome": {"alterado": True}, "celular": {"alterado": True}}
    assert EventoAuditoria.objects.filter(
        acao="venda.perder", objeto_id=biz.pk, motivo="Dados apagados a pedido do titular"
    ).exists()
    resumo, detalhe = _texto("venda.anonimizar_interessado")
    assert resumo == f"Apagou os dados do interessado da {balcao.codigo}"
    assert detalhe == "Pedido por telefone em 08 out"

    de_novo = mariana.post(rota, {"motivo": "Outra tela aberta"}, format="json")
    assert de_novo.status_code == 409
    assert (de_novo.json()["codigo"], de_novo.json()["mensagem"]) == (
        "VEN-28",
        "Os dados deste interessado já foram apagados.",
    )


def test_ven_28_apagar_dados_so_o_administrador(site):
    """CA-483-20c: vendedor e gerente recebem 403; o suporte, 403 com o texto da regra; a venda
    com cadastro não tem a ação."""
    biz, _, _ = _vendas_da_carla(site)
    rota = f"/api/vendas/{biz.pk}/apagar-dados-interessado/"
    for nome in ("Bruna", "Rodrigo"):
        api = _api(site, nome)
        assert api.get(f"/api/vendas/{biz.pk}/").json()["acoes"]["apagar_dados_interessado"] == {
            "permitido": False,
            "motivo": None,
            "janela": None,
        }
        assert api.post(rota, {"motivo": "Pedido"}, format="json").status_code == 403
    suporte = _suporte().post(rota, {"motivo": "Pedido"}, format="json")
    assert suporte.status_code == 403
    assert suporte.json()["mensagem"] == "No modo suporte você não apaga dados do interessado."
    lucas = Cliente.objects.get(nome="Lucas Ferreira")
    assert _enviar(_contato(nome="Lucas F.", whatsapp=lucas.celular)).status_code == 201
    do_lucas = Venda.objects.get(cliente=lucas, contato_site_em__isnull=False)
    acao = _api(site, "Mariana").get(f"/api/vendas/{do_lucas.pk}/").json()["acoes"]
    assert acao["apagar_dados_interessado"]["permitido"] is False
    biz.refresh_from_db()
    assert biz.interessado_nome == "Carla Souza"


def test_aud_06_anonimizar_apaga_o_nome_no_site(site, django_capture_on_commit_callbacks):
    """CA-483-20c (ponto T-483 seg · 2): a anonimização do cliente apaga o "Nome no site" das
    vendas dele."""
    from django_tenants.utils import schema_context

    from apps.clientes import services as clientes_services
    from apps.clientes import titular
    from apps.contas.models import Usuario

    with como(_usuario("Mariana")):
        paula = clientes_services.cadastrar(
            {
                "tipo": "pf",
                "nome": "Paula Souza",
                "documento": "52998224725",
                "celular": "85977770011",
                "email": "paula@exemplo.test",
            }
        )
    assert _enviar(_contato(nome="Paula S.", whatsapp="85977770011")).status_code == 201
    venda = Venda.objects.get(cliente=paula)
    assert venda.nome_no_site == "Paula S."
    with como(_usuario("Rodrigo")):
        vendas_services.perder(venda, "Desistiu", _usuario("Rodrigo"))
    with schema_context("public"):
        dono = Usuario.objects.create_user(
            "dono-483@giro.test",
            "senha-longa-2026",
            nome="Ana Dono",
            funcao_plataforma="dono",
            status="ativo",
        )
    empresa = Empresa.objects.get(subdominio="motorapida")
    pedido = titular.Pedido(dono=dono, motivo="Chamado 4801: pedido da titular")
    with django_capture_on_commit_callbacks(execute=True):
        titular.anonimizar(empresa, paula.pk, pedido, "Paula Souza")
    connection.set_tenant(empresa)
    venda.refresh_from_db()
    assert venda.nome_no_site == ""
