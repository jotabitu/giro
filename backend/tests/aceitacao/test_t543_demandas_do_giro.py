"""T-543: Demandas do Giro no painel da plataforma (PLT-24 a PLT-28)."""

import io
from datetime import UTC, datetime
from typing import Any

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

from integracoes.github import Branch, Commit, PullRequest
from integracoes.github.falso import GitHubFalso

from .conftest import HOST_PLATAFORMA, cliente, entrar

GITHUB = {"GIRO_GITHUB_REPOSITORIO": "equipe/giro", "GIRO_PROVEDOR_GITHUB": "falso"}


@pytest.fixture
def dono(equipe, relogio_jwt) -> Any:
    return cliente(HOST_PLATAFORMA, entrar(*equipe["Você"]))


@pytest.fixture
def github() -> Any:
    GitHubFalso.limpar()
    cache.clear()
    with override_settings(**GITHUB):
        yield GitHubFalso.atual("equipe/giro")
    GitHubFalso.limpar()
    cache.clear()


def _criar(api: Any, **dados: Any) -> str:
    resposta = api.post("/api/plataforma/demandas/", {"titulo": "Demanda", **dados}, format="json")
    assert resposta.status_code == 201, resposta.json()
    return str(resposta.json()["codigo"])


def _demanda(api: Any, codigo: str) -> dict[str, Any]:
    resposta = api.get(f"/api/plataforma/demandas/{codigo}/")
    assert resposta.status_code == 200, resposta.json()
    return dict(resposta.json())


def _commit(sha: str, mensagem: str, hora: int) -> Commit:
    return Commit(
        sha=sha * 40 if len(sha) == 1 else sha,
        mensagem=mensagem,
        autor_nome="Diego Santos",
        autor_login="diego",
        data=datetime(2026, 10, 7, hora, tzinfo=UTC),
        url=f"https://github.com/equipe/giro/commit/{sha}",
    )


def _sincronizar(api: Any) -> dict[str, Any]:
    resposta = api.post("/api/plataforma/demandas/git/sincronizar/")
    assert resposta.status_code == 200, resposta.json()
    return dict(resposta.json())


# --- PLT-24: a demanda ---


@pytest.mark.django_db
def test_plt_24_cria_com_codigo_dem_e_menu_com_contador(dono):
    codigo = _criar(
        dono,
        titulo="Aceitar placa Mercosul com hífen",
        tipo="ajuste",
        prioridade="alta",
        area="veiculos_importacao",
        criterios=[{"texto": "Aceita ABC-1D23"}, {"texto": "  "}],
    )
    assert codigo == "DEM-001"
    d = _demanda(dono, codigo)
    assert d["status"] == "ideias"
    assert d["criterios"] == [{"texto": "Aceita ABC-1D23", "feito": False}]
    assert d["branch_sugerida"] == "ajuste/DEM-001-aceitar-placa-mercosul-com-hifen"
    assert d["git_detalhe"]["linha_do_tempo"][0]["texto"] == "Criada por você"

    _criar(dono, status="em_andamento")
    menu = dono.get("/api/plataforma/auth/eu/").json()["navegacao"]["menu"]
    itens = {i["chave"]: i for g in menu for i in g["itens"]}
    assert itens["demandas"] == {
        "chave": "demandas",
        "rotulo": "Demandas do Giro",
        "contador": "demandas",
    }
    cache.clear()
    assert dono.get("/api/plataforma/contadores/").json()["contadores"]["demandas"] == 1


@pytest.mark.django_db
def test_plt_24_origem_empresa_e_responsavel_da_equipe(dono, equipe, criar_empresa):
    empresa = criar_empresa()
    diego = equipe["Diego Santos"][0]
    codigo = _criar(dono, empresa_id=empresa.pk, responsavel_id=diego.pk)
    d = _demanda(dono, codigo)
    assert d["empresa"]["id"] == empresa.pk
    assert d["responsavel"] == {"id": diego.pk, "nome": "Diego Santos", "iniciais": "DS"}

    resposta = dono.post(
        "/api/plataforma/demandas/", {"titulo": "X", "responsavel_id": 999999}, format="json"
    )
    assert resposta.status_code == 400


@pytest.mark.django_db
def test_plt_24_comentario_e_criterio_marcado(dono):
    codigo = _criar(dono, criterios=[{"texto": "A"}, {"texto": "B"}])
    r = dono.post(
        f"/api/plataforma/demandas/{codigo}/comentarios/", {"texto": "Vi no chamado"}, format="json"
    )
    assert r.status_code == 201
    r = dono.patch(
        f"/api/plataforma/demandas/{codigo}/",
        {"criterios": [{"texto": "A", "feito": True}, {"texto": "B", "feito": False}]},
        format="json",
    )
    assert r.status_code == 200
    d = _demanda(dono, codigo)
    assert d["comentarios"][0]["texto"] == "Vi no chamado"
    assert d["comentarios"][0]["autor"]["nome"] == "Você"
    assert d["criterios_feitos"] == {"total": 2, "feitos": 1}


def _foto_com_gps(nome: str = "erro-importacao.jpg") -> SimpleUploadedFile:
    saida = io.BytesIO()
    exif = Image.Exif()
    exif[0x8825] = {1: "S", 2: (3.0, 43.0, 12.0), 3: "W", 4: (38.0, 32.0, 6.0)}
    Image.new("RGB", (16, 12), "red").save(saida, format="JPEG", exif=exif.tobytes())
    return SimpleUploadedFile(nome, saida.getvalue(), content_type="image/jpeg")


def _webp() -> SimpleUploadedFile:
    saida = io.BytesIO()
    Image.new("RGB", (16, 12), "blue").save(saida, format="WEBP")
    return SimpleUploadedFile("image.webp", saida.getvalue(), content_type="image/webp")


@pytest.mark.django_db
def test_plt_24_imagens_de_referencia(dono):
    from apps.plataforma.models import ImagemDaDemanda
    from comum import arquivos

    codigo = _criar(dono)
    url = f"/api/plataforma/demandas/{codigo}/imagens/"
    r = dono.post(url, {"arquivo": _foto_com_gps()}, format="multipart")
    assert r.status_code == 201, r.json()
    assert r.json()["imagem"]["nome"] == "erro-importacao.jpg"
    assert dono.post(url, {"arquivo": _webp()}, format="multipart").status_code == 201

    d = _demanda(dono, codigo)
    imagens = d["imagens_de_referencia"]
    assert [i["nome"] for i in imagens] == ["erro-importacao.jpg", "image.webp"]
    assert imagens[0]["url"] and imagens[0]["enviada_por"]["nome"] == "Você"
    assert d["imagens"] == 2
    quadro = dono.get("/api/plataforma/demandas/").json()
    assert quadro["demandas"][0]["imagens"] == 2

    # Sem GPS nem EXIF no que foi gravado; o WebP vira PNG.
    primeira, segunda = ImagemDaDemanda.objects.order_by("pk")
    assert primeira.arquivo.name.startswith("public/plataforma/imagemdademanda/")
    with Image.open(io.BytesIO(arquivos.provedor().ler(primeira.arquivo.name))) as gravada:
        assert not gravada.getexif()
    assert segunda.arquivo.name.endswith(".png")

    pdf = SimpleUploadedFile("nota.pdf", b"%PDF-1.4 x", content_type="application/pdf")
    r = dono.post(url, {"arquivo": pdf}, format="multipart")
    assert r.status_code == 400
    assert r.json()["campos"]["arquivo"] == ["Envie uma imagem PNG, JPG ou WebP de até 10 MB."]

    r = dono.post(f"{url}{primeira.pk}/tirar/")
    assert r.json()["mensagem"] == "Imagem tirada da demanda."
    assert [i["nome"] for i in _demanda(dono, codigo)["imagens_de_referencia"]] == ["image.webp"]
    primeira.refresh_from_db()
    assert primeira.ativo is False and arquivos.provedor().existe(primeira.arquivo.name)
    assert dono.post(f"{url}{primeira.pk}/tirar/").status_code == 404

    dono.patch(f"/api/plataforma/demandas/{codigo}/", {"status": "cancelada"}, format="json")
    assert dono.post(url, {"arquivo": _webp()}, format="multipart").status_code == 409


# --- PLT-25: colunas ---


@pytest.mark.django_db
def test_plt_25_move_livre_e_grava_entrega(dono):
    codigo = _criar(dono)
    for coluna in ("em_revisao", "priorizado", "entregue"):
        r = dono.patch(f"/api/plataforma/demandas/{codigo}/", {"status": coluna}, format="json")
        assert r.status_code == 200, r.json()
    d = _demanda(dono, codigo)
    assert d["status"] == "entregue"
    assert d["entregue_em"].startswith("2026-10-07")


@pytest.mark.django_db
def test_plt_25_cancelada_so_reabre_em_ideias(dono):
    codigo = _criar(dono, status="priorizado")
    url = f"/api/plataforma/demandas/{codigo}/"
    assert dono.patch(url, {"status": "cancelada"}, format="json").status_code == 200
    assert dono.patch(url, {"titulo": "Outro"}, format="json").status_code == 409
    assert dono.patch(url, {"status": "em_andamento"}, format="json").status_code == 409
    assert dono.patch(url, {"status": "ideias"}, format="json").status_code == 200
    quadro = dono.get("/api/plataforma/demandas/").json()
    assert [d["status"] for d in quadro["demandas"]] == ["ideias"]


# --- PLT-26: versões do app ---

VERSOES = "/api/plataforma/demandas/versoes/"
CONFIGURACAO = "/api/plataforma/demandas/configuracao/"


def _versao(api: Any, numero: str, **dados: Any) -> int:
    r = api.post(VERSOES, {"numero": numero, **dados}, format="json")
    assert r.status_code == 201, r.json()
    return next(v["id"] for v in api.get(CONFIGURACAO).json()["versoes"] if v["numero"] in numero)


@pytest.mark.django_db
def test_plt_26_numero_da_versao_e_ordem(dono):
    _versao(dono, "v0.5.1", objetivo="Importação")
    _versao(dono, "0.9.0")
    _versao(dono, "0.10.0")
    assert dono.post(VERSOES, {"numero": "0.5.1"}, format="json").status_code == 400
    r = dono.post(VERSOES, {"numero": "1.2"}, format="json")
    assert r.json()["campos"]["numero"] == ["Use maior.menor.correção, como 0.5.1."]
    config = dono.get(CONFIGURACAO).json()
    assert [v["numero"] for v in config["versoes"]] == ["0.10.0", "0.9.0", "0.5.1"]
    assert config["proxima_versao"] == "0.10.1"


@pytest.mark.django_db
def test_plt_26_uma_em_desenvolvimento_e_abertas_voltam_ao_backlog(dono):
    atual = _versao(dono, "0.5.1")
    proxima = _versao(dono, "0.5.2")
    assert dono.post(f"{VERSOES}{atual}/iniciar/").status_code == 200
    r = dono.post(f"{VERSOES}{proxima}/iniciar/")
    assert r.status_code == 409
    assert r.json()["mensagem"] == "Lance a versão 0.5.1 antes de começar outra."

    aberta = _criar(dono, versao_id=atual)
    _criar(dono, versao_id=atual, status="entregue")
    assert _demanda(dono, aberta)["versao"] == {"id": atual, "numero": "0.5.1"}
    quadro = dono.get("/api/plataforma/demandas/").json()
    assert [v["numero"] for v in quadro["versoes"]] == ["0.5.1", "0.5.2"]
    assert quadro["versoes"][0]["totais"]["demandas"] == 2

    r = dono.post(f"{VERSOES}{atual}/lancar/")
    assert r.json()["mensagem"] == "Versão 0.5.1 lançada. 1 demanda voltou ao backlog."
    assert _demanda(dono, aberta)["versao_id"] is None
    lancada = next(v for v in dono.get(CONFIGURACAO).json()["versoes"] if v["id"] == atual)
    assert lancada["status"] == "lancada"
    assert lancada["lancada_em"] == "2026-10-07"
    r = dono.post("/api/plataforma/demandas/", {"titulo": "X", "versao_id": atual}, format="json")
    assert r.status_code == 400
    assert dono.post(f"{VERSOES}{proxima}/iniciar/").status_code == 200


# --- PLT-27: auditoria ---


@pytest.mark.django_db
def test_plt_27_so_status_nao_gera_evento_de_edicao(dono):
    from apps.auditoria.models import EventoAuditoria

    codigo = _criar(dono)
    dono.patch(f"/api/plataforma/demandas/{codigo}/", {"status": "priorizado"}, format="json")
    acoes = list(
        EventoAuditoria.objects.filter(objeto_codigo=codigo)
        .order_by("id")
        .values_list("acao", flat=True)
    )
    assert acoes == ["demanda.criar", "demanda.mover"]


# --- PLT-28: GitHub ---


@pytest.mark.django_db
def test_plt_28_desligada_sem_repositorio(dono):
    quadro = dono.get("/api/plataforma/demandas/").json()
    assert quadro["git"]["ligada"] is False
    r = _sincronizar(dono)
    assert r["mensagem"] == "A integração com o GitHub está desligada."


@pytest.mark.django_db
def test_plt_28_branch_pr_e_merge_movem_a_demanda(dono, github):
    codigo = _criar(dono, titulo="Importar planilha", status="priorizado")
    branch = f"feat/{codigo}-importacao"

    github.lista_de_branches = [Branch("develop", "d" * 40), Branch(branch, "a" * 40)]
    github.commits_por_branch[branch] = [_commit("a", "feat(importacao): lê a planilha", 10)]
    r = _sincronizar(dono)
    assert r["mensagem"] == "Sincronizado com o GitHub. 1 demanda mudou de coluna."
    d = _demanda(dono, codigo)
    assert d["status"] == "em_andamento"
    assert d["git"]["branch"] == branch
    linha = d["git_detalhe"]["linha_do_tempo"]
    commit = next(x for x in linha if x["tipo"] == "commit")
    assert commit["sha"] == "aaaaaaa"
    assert commit["texto"] == "feat(importacao): lê a planilha"
    assert commit["autor"] == "Diego Santos"
    movida = next(x for x in linha if x.get("automatico"))
    assert movida["texto"] == "Branch criada → movida para Em andamento"

    pr = PullRequest(
        numero=7,
        titulo=f"{codigo} importação",
        url="https://github.com/equipe/giro/pull/7",
        branch=branch,
        base="develop",
        estado="aberto",
        atualizado_em=datetime(2026, 10, 7, 11, tzinfo=UTC),
        merge_sha="",
    )
    github.lista_de_prs = [pr]
    github.commits_por_pr[7] = [
        _commit("a", "feat(importacao): lê a planilha", 10),
        _commit("b", "test(importacao): cobre a planilha", 11),
    ]
    _sincronizar(dono)
    d = _demanda(dono, codigo)
    assert d["status"] == "em_revisao"
    assert d["commits"] == 2
    assert d["git_detalhe"]["pr"]["url"] == "https://github.com/equipe/giro/pull/7"

    # Mesclado na develop: segue em revisão até o merge chegar à main.
    mesclado = PullRequest(**{**pr.__dict__, "estado": "mesclado", "merge_sha": "m" * 40})
    github.lista_de_prs = [mesclado]
    _sincronizar(dono)
    assert _demanda(dono, codigo)["status"] == "em_revisao"

    github.contidos["m" * 40] = {"main"}
    _sincronizar(dono)
    d = _demanda(dono, codigo)
    assert d["status"] == "entregue"
    assert d["entregue_em"] is not None


@pytest.mark.django_db
def test_plt_28_nunca_volta_nem_mexe_na_cancelada(dono, github):
    entregue = _criar(dono, status="entregue")
    cancelada = _criar(dono)
    dono.patch(f"/api/plataforma/demandas/{cancelada}/", {"status": "cancelada"}, format="json")
    github.lista_de_branches = [
        Branch(f"fix/{entregue}-x", "a" * 40),
        Branch(f"fix/{cancelada}-y", "b" * 40),
    ]
    r = _sincronizar(dono)
    assert r["mensagem"] == "Sincronizado com o GitHub."
    assert _demanda(dono, entregue)["status"] == "entregue"
    assert _demanda(dono, cancelada)["status"] == "cancelada"


@pytest.mark.django_db
def test_plt_28_github_fora_do_ar_guarda_o_erro(dono, github):
    github.fora_do_ar = True
    r = _sincronizar(dono)
    assert r["mensagem"] == "Sem conexão com o GitHub."
    assert r["estado"]["erro"] == "Sem conexão com o GitHub."
    assert r["estado"]["sincronizado_em"] is None


@pytest.mark.django_db
def test_plt_28_tarefa_sem_token_espera_entre_leituras(github):
    from apps.plataforma.tasks import plataforma_sincronizar_demandas_git

    plataforma_sincronizar_demandas_git()
    consultas = github.consultas
    plataforma_sincronizar_demandas_git()
    assert github.consultas == consultas


GITHUB_DA_TELA = "/api/plataforma/demandas/configuracao/github/"


@pytest.mark.django_db
def test_plt_28_configuracao_da_tela_vale_no_lugar_do_ambiente(dono, github):
    from apps.auditoria.models import EventoAuditoria
    from apps.plataforma.models import ConfiguracaoDasDemandas

    config = dono.get(CONFIGURACAO).json()
    assert config["git"]["origem"] == "ambiente"
    assert config["git"]["repositorio"] == "equipe/giro"
    assert config["pode_configurar_github"] is True

    r = dono.patch(
        GITHUB_DA_TELA,
        {"repositorio": "https://github.com/equipe/outro.git", "token": "ghp_segredo123"},
        format="json",
    )
    assert r.status_code == 200, r.json()
    assert "ghp_segredo123" not in r.content.decode()
    config = dono.get(CONFIGURACAO)
    assert "ghp_segredo123" not in config.content.decode()
    git = config.json()["git"]
    assert (git["origem"], git["repositorio"], git["token_de"]) == ("tela", "equipe/outro", "tela")
    salva = ConfiguracaoDasDemandas.objects.get()
    assert "ghp_segredo123" not in salva.token_cifrado
    assert salva.token_cifrado_claro() == "ghp_segredo123"
    evento = EventoAuditoria.objects.get(acao="demandas.configurar_github")
    assert "ghp_segredo123" not in str(evento.depois)

    assert dono.patch(GITHUB_DA_TELA, {"token": ""}, format="json").status_code == 200
    assert dono.get(CONFIGURACAO).json()["git"]["token_de"] == ""
    r = dono.patch(GITHUB_DA_TELA, {"repositorio": "so-um-nome"}, format="json")
    assert r.status_code == 400
    r = dono.patch(GITHUB_DA_TELA, {"branch_entrega": "develop"}, format="json")
    assert r.json()["campos"]["branch_entrega"] == [
        "A branch de entrega é outra, não a de trabalho."
    ]

    assert dono.patch(GITHUB_DA_TELA, {"repositorio": ""}, format="json").status_code == 200
    assert dono.get("/api/plataforma/demandas/").json()["git"]["ligada"] is False


@pytest.mark.django_db
def test_plt_28_so_o_dono_configura_o_github(equipe, relogio_jwt):
    suporte = cliente(HOST_PLATAFORMA, entrar(*equipe["Diego Santos"]))
    assert suporte.get(CONFIGURACAO).json()["pode_configurar_github"] is False
    r = suporte.patch(GITHUB_DA_TELA, {"repositorio": "equipe/giro"}, format="json")
    assert r.status_code == 403
    assert suporte.post(VERSOES, {"numero": "0.5.1"}, format="json").status_code == 201


@pytest.mark.django_db
def test_plt_28_testar_a_ligacao(dono, github):
    r = dono.post("/api/plataforma/demandas/configuracao/github/testar/").json()
    assert r["ok"] is True
    assert r["repositorio"]["nome"] == "equipe/giro"
    dono.patch(GITHUB_DA_TELA, {"branch_entrega": "producao"}, format="json")
    r = dono.post("/api/plataforma/demandas/configuracao/github/testar/").json()
    assert r == {"ok": False, "mensagem": "A branch producao não existe em equipe/giro."}


def test_plt_28_branch_sugerida_pelo_tipo():
    from apps.plataforma.demandas import branch_sugerida

    assert branch_sugerida("correcao", "DEM-152", "Placa Mercosul: hífen!") == (
        "fix/DEM-152-placa-mercosul-hifen"
    )
    assert branch_sugerida("nova_funcao", "DEM-003", "") == "feat/DEM-003"
