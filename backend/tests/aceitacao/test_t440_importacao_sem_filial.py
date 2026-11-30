"""T-440 e T-522 · Importação de veículos sem filial e sem veículo na planilha (IMP-08, IMP-02).

Critérios em docs/qa/criterios/T-440.md (CA-440-01 a 13); contrato em docs/api/importacao.md. A
planilha é a `frota-moto-rapida.xlsx` da T-027 sem as colunas categoria e filial: 86 linhas nos
7 modelos do seed (`MODELOS`), com os 3 erros do CA-027-03 nas linhas 14 (Pop 110i), 37 (Biz
125) e 52 (CG 160 Fan). O limite do plano (CA-440-13) segue em `test_imp_03_*` da T-027.

Desde a T-522 (ADR 0043) não há tipo de plano: a tela pede o "Veículo de cada modelo" (Moto ou
Carro, começa em Moto), e o veículo nasce sem preço.
"""

import io
from typing import Any

import pytest
from openpyxl import load_workbook

from apps.veiculos.models import Categoria, Veiculo

from .test_t012_filiais import MotoRapida, _filial
from .test_t027_importacao import (  # noqa: F401
    COLUNAS_CLIENTE,
    COLUNAS_VEICULO,
    JULIANA,
    URL,
    _enviar,
    _frota,
    _frota_com_os_3_erros,
    _importar,
    _linhas,
    _rodando,
    _xlsx,
    escolher_tipos,
)

CARROS = {"Kwid": "carro", "Mobi": "carro"}
PRIMEIRO_KWID = 82  # linhas 82 a 84 da planilha são os 3 Kwid


@pytest.fixture
def moto(empresa_a, planos, relogio_jwt) -> MotoRapida:
    """Como na T-027: Filial Centro, nenhum veículo e nenhum preço cadastrado."""
    moto = MotoRapida(empresa_a, planos["Profissional"])
    moto.filial = moto.centro()
    return moto


def _enviada(moto, capturar, linhas: list[list[Any]] | None = None, **mais) -> int:
    resposta = _rodando(
        capturar,
        _enviar,
        moto.api(),
        _xlsx(COLUNAS_VEICULO, linhas if linhas is not None else _frota_com_os_3_erros()),
        **mais,
    )
    assert resposta.status_code == 202, resposta.json()
    return int(resposta.json()["id"])


def _corpo(moto, imp: int) -> dict[str, Any]:
    resposta = moto.api().get(f"{URL}{imp}/")
    assert resposta.status_code == 200, resposta.json()
    return dict(resposta.json())


def _escolher(moto, imp: int, escolha: dict[str, str]) -> Any:
    modelos = [
        {"marca": m["marca"], "modelo": m["modelo"], "tipo_veiculo": escolha[m["modelo"]]}
        for m in _corpo(moto, imp)["tipos"]
        if m["modelo"] in escolha
    ]
    return moto.api().post(f"{URL}{imp}/tipos/", {"modelos": modelos}, format="json")


def _importar_direto(moto, capturar, imp: int) -> Any:
    """Sem a escolha automática do helper da T-027."""
    return _rodando(capturar, moto.api().post, f"{URL}{imp}/importar/", {}, format="json")


def _por_tipo() -> dict[str, int]:
    """ADR 0043: o veículo importado guarda o Veículo escolhido, e nunca a categoria."""
    contagem: dict[str, int] = {}
    for tipo in Veiculo.objects.values_list("tipo_veiculo", flat=True):
        contagem[tipo] = contagem.get(tipo, 0) + 1
    assert not Veiculo.objects.filter(categoria__isnull=False).exists()
    return contagem


def _messejana(moto) -> int:
    criada = moto.criar(_filial("Filial Messejana"))
    assert criada.status_code == 201, criada.json()
    return int(criada.json()["id"])


# --- Planilha (CA-440-01, 02) ---


def test_imp_08_modelo_sem_filial_e_categoria(moto) -> None:
    """CA-440-01: a planilha modelo de veículos não tem categoria, veículo nem filial."""
    resposta = moto.api().get(f"{URL}modelo/?tipo=veiculos")
    folha = load_workbook(io.BytesIO(resposta.content)).worksheets[0]
    assert [celula.value for celula in folha[1]] == [
        "placa",
        "chassi",
        "renavam",
        "marca",
        "modelo",
        "ano_fabricacao",
        "ano_modelo",
        "cor",
        "km",
        "capacidade_tanque_litros",
        "valor_compra",
        "data_compra",
    ]


def test_imp_08_planilha_antiga_ignora_as_colunas(moto, django_capture_on_commit_callbacks):
    """CA-440-02: "Scooter" e "Filial Norte" são ignoradas; nenhuma linha fica com erro por
    elas, e a filial e o Veículo seguem a escolha da tela."""
    linhas = [[*linha, "Scooter", "Filial Norte"] for linha in _frota(3)]
    resposta = _rodando(
        django_capture_on_commit_callbacks,
        _enviar,
        moto.api(),
        _xlsx([*COLUNAS_VEICULO, "categoria", "filial"], linhas),
    )
    imp = resposta.json()["id"]
    assert _corpo(moto, imp)["contagens"]["prontas"] == 3
    assert "categoria" not in _linhas(moto.api(), imp)[0]["dados"]
    _importar_direto(moto, django_capture_on_commit_callbacks, imp)
    assert set(Veiculo.objects.values_list("filial_id", flat=True)) == {moto.filial.pk}
    assert _por_tipo() == {"moto": 3}


# --- Filial (CA-440-03, 04) ---


def test_imp_08_uma_filial_sem_pergunta(moto, django_capture_on_commit_callbacks):
    """CA-440-03: com só a Filial Centro, nada é perguntado e a conferência dá 83 e 3."""
    preparo = moto.api().get(f"{URL}preparo/").json()
    assert preparo == {
        "filiais": [{"id": moto.filial.pk, "nome": "Filial Centro"}],
        "pede_filial": False,
        "filial": {"id": moto.filial.pk, "nome": "Filial Centro"},
        "pode_importar": True,
        "motivo": None,
    }
    corpo = _corpo(moto, _enviada(moto, django_capture_on_commit_callbacks))
    assert corpo["filial_padrao"] == {"id": moto.filial.pk, "nome": "Filial Centro"}
    assert (corpo["contagens"]["prontas"], corpo["contagens"]["com_erro"]) == (83, 3)


def test_imp_08_mais_de_uma_filial(moto, django_capture_on_commit_callbacks):
    """CA-440-04: com duas filiais, "Filial dos veículos" sem nenhuma marcada; sem a escolha, o
    envio é recusado; com a Messejana, todos ficam nela."""
    messejana = _messejana(moto)
    preparo = moto.api().get(f"{URL}preparo/").json()
    assert preparo["pede_filial"] is True and preparo["filial"] is None
    assert [f["nome"] for f in preparo["filiais"]] == ["Filial Centro", "Filial Messejana"]
    sem = _enviar(moto.api(), _xlsx(COLUNAS_VEICULO, _frota(4)))
    assert sem.status_code == 400
    assert sem.json()["campos"] == {"filial_id": ["Escolha a filial dos veículos."]}
    imp = _enviada(moto, django_capture_on_commit_callbacks, _frota(4), filial_id=messejana)
    _importar(moto.api(), django_capture_on_commit_callbacks, imp)
    assert set(Veiculo.objects.values_list("filial_id", flat=True)) == {messejana}


# --- Veículo de cada modelo (CA-440-05 a 09) ---


def test_imp_08_veiculo_por_modelo(moto, django_capture_on_commit_callbacks):
    """CA-440-05 e 06: os 7 modelos com os prontos de cada um, todos começando em Moto; com
    Kwid e Mobi em Carro, cada veículo nasce com o Veículo do modelo dele e sem preço."""
    imp = _enviada(moto, django_capture_on_commit_callbacks)
    tipos = _corpo(moto, imp)["tipos"]
    assert [(m["marca"], m["modelo"], m["veiculos"], m["tipo_veiculo"]) for m in tipos] == [
        ("Honda", "Pop 110i", 20, "moto"),
        ("Honda", "Biz 125", 20, "moto"),
        ("Honda", "CG 160 Fan", 15, "moto"),
        ("Yamaha", "Factor 150", 16, "moto"),
        ("Yamaha", "NMax 160", 6, "moto"),
        ("Renault", "Kwid", 3, "moto"),
        ("Fiat", "Mobi", 3, "moto"),
    ]
    escolhida = _escolher(moto, imp, CARROS)
    assert escolhida.status_code == 200, escolhida.json()
    kwid = next(m for m in escolhida.json()["tipos"] if m["modelo"] == "Kwid")
    assert kwid["tipo_veiculo"] == "carro"
    assert _importar_direto(moto, django_capture_on_commit_callbacks, imp).status_code == 202
    # ADR 0043, item 5: o importado nasce "sem preço" (VEI-15).
    sem_preco = Veiculo.objects.filter(status="indisponivel", filial=moto.filial)
    assert sem_preco.filter(motivo_status="Sem preço · ligue um plano").count() == 83
    assert _por_tipo() == {"moto": 77, "carro": 6}


def test_imp_08_sem_escolha_vai_como_moto(moto, django_capture_on_commit_callbacks):
    """IMP-08: a escolha começa em Moto; "Importar" sem mexer em nada importa todos como moto."""
    imp = _enviada(moto, django_capture_on_commit_callbacks, _frota(2))
    assert _importar_direto(moto, django_capture_on_commit_callbacks, imp).status_code == 202
    assert _por_tipo() == {"moto": 2}


def test_imp_08_corrigidas_seguem_o_modelo(moto, django_capture_on_commit_callbacks):
    """CA-440-07: corrigidas as 3 e importadas sem escolher de novo, ficam com o Veículo do
    modelo; 86 veículos, os 6 carros no filtro de carros da Frota."""
    imp = _enviada(moto, django_capture_on_commit_callbacks)
    _escolher(moto, imp, CARROS)
    _importar_direto(moto, django_capture_on_commit_callbacks, imp)
    for numero, dados in (
        (14, {"placa": "QXA4B21"}),
        (37, {"chassi": "9C2KC2210PR999999"}),
        (52, {"ano_modelo": "2024"}),
    ):
        linha = moto.api().patch(f"{URL}{imp}/linhas/{numero}/", {"dados": dados}, format="json")
        assert linha.json()["status"] == "pronta", linha.json()
        assert (linha.json()["tipo_veiculo"], linha.json()["tipo_proprio"]) == ("moto", False)
    assert _importar_direto(moto, django_capture_on_commit_callbacks, imp).status_code == 202
    assert _por_tipo() == {"moto": 80, "carro": 6}
    carros = moto.api("Rodrigo").get("/api/veiculos/", {"tipo_veiculo": "carro"}).json()
    assert carros["contagens"]["carros"] == 6


def test_imp_08_modelo_novo_na_correcao(moto, django_capture_on_commit_callbacks):
    """CA-440-08: a linha 52 corrigida para um modelo novo aparece na escolha, em Moto, e
    pode ir para Carro antes de importar."""
    imp = _enviada(moto, django_capture_on_commit_callbacks)
    _escolher(moto, imp, CARROS)
    corrigida = moto.api().patch(
        f"{URL}{imp}/linhas/52/",
        {"dados": {"marca": "Chevrolet", "modelo": "Onix", "ano_modelo": "2024"}},
        format="json",
    )
    assert corrigida.json()["status"] == "pronta"
    assert corrigida.json()["tipo_veiculo"] == "moto"
    onix = [m for m in _corpo(moto, imp)["tipos"] if m["modelo"] == "Onix"]
    assert onix == [{"marca": "Chevrolet", "modelo": "Onix", "veiculos": 1, "tipo_veiculo": "moto"}]
    assert _escolher(moto, imp, {"Onix": "carro"}).status_code == 200
    assert _importar_direto(moto, django_capture_on_commit_callbacks, imp).status_code == 202
    assert Veiculo.objects.get(modelo="Onix").tipo_veiculo == "carro"


def test_imp_08_excecao_numa_linha(moto, django_capture_on_commit_callbacks):
    """CA-440-09: um Kwid em Moto em "Corrigir aqui"; os outros, em Carro. A marca e o modelo
    se comparam sem maiúsculas, acentos e espaços."""
    imp = _enviada(moto, django_capture_on_commit_callbacks)
    excecao = moto.api().patch(
        f"{URL}{imp}/linhas/{PRIMEIRO_KWID}/", {"tipo_veiculo": "moto"}, format="json"
    )
    assert excecao.status_code == 200, excecao.json()
    assert (excecao.json()["tipo_veiculo"], excecao.json()["tipo_proprio"]) == ("moto", True)
    _escolher(moto, imp, CARROS)
    kwid = next(m for m in _corpo(moto, imp)["tipos"] if m["modelo"] == "Kwid")
    assert kwid["veiculos"] == 2  # a exceção sai da conta do modelo
    # A linha 2 (Pop 110i) corrigida para o Kwid escrito de outro jeito segue o modelo dela.
    corrigida = moto.api().patch(
        f"{URL}{imp}/linhas/2/", {"dados": {"marca": "RENAULT", "modelo": " kwid "}}, format="json"
    )
    assert corrigida.json()["tipo_veiculo"] == "carro"
    _importar_direto(moto, django_capture_on_commit_callbacks, imp)
    kwids = Veiculo.objects.filter(modelo__iexact="kwid")
    assert sorted(v.tipo_veiculo for v in kwids) == ["carro", "carro", "carro", "moto"]


def test_imp_08_excecao_volta_a_seguir_o_modelo(moto, django_capture_on_commit_callbacks):
    """`tipo_veiculo: null` em "Corrigir aqui" volta a linha a seguir o modelo."""
    imp = _enviada(moto, django_capture_on_commit_callbacks, _frota(2))
    url = f"{URL}{imp}/linhas/2/"
    assert moto.api().patch(url, {"tipo_veiculo": "carro"}, format="json").json()["tipo_proprio"]
    voltou = moto.api().patch(url, {"tipo_veiculo": None}, format="json").json()
    assert (voltou["tipo_veiculo"], voltou["tipo_proprio"]) == ("moto", False)


def test_imp_08_veiculo_invalido_400(moto, django_capture_on_commit_callbacks):
    imp = _enviada(moto, django_capture_on_commit_callbacks, _frota(1))
    modelo = {"marca": "Honda", "modelo": "Pop 110i", "tipo_veiculo": "caminhao"}
    recusa = moto.api().post(f"{URL}{imp}/tipos/", {"modelos": [modelo]}, format="json")
    assert recusa.status_code == 400
    linha = moto.api().patch(f"{URL}{imp}/linhas/2/", {"tipo_veiculo": "barco"}, format="json")
    assert linha.status_code == 400


# --- Sem preço (CA-440-12) ---


def test_imp_08_importa_sem_tabela_de_preco(moto, django_capture_on_commit_callbacks):
    """CA-440-12 (T-522): sem categoria nem preço cadastrado, a importação de veículos começa;
    uma categoria antiga desativada não muda nada."""
    Categoria.objects.create(nome="Street antiga", tipo_veiculo="moto", ativo=False)
    preparo = moto.api().get(f"{URL}preparo/").json()
    assert (preparo["pode_importar"], preparo["motivo"]) == (True, None)
    imp = _enviada(moto, django_capture_on_commit_callbacks, _frota(2))
    assert _importar_direto(moto, django_capture_on_commit_callbacks, imp).status_code == 202
    assert _por_tipo() == {"moto": 2}
    clientes = _enviar(moto.api(), _xlsx(COLUNAS_CLIENTE, [JULIANA]), "c.xlsx", "clientes")
    assert clientes.status_code == 202


def test_imp_08_rota_de_categorias_saiu(moto, django_capture_on_commit_callbacks):
    imp = _enviada(moto, django_capture_on_commit_callbacks, _frota(1))
    resposta = moto.api().post(f"{URL}{imp}/categorias/", {"modelos": []}, format="json")
    assert resposta.status_code == 404


@pytest.mark.parametrize("quem", ["Rodrigo", "Bruna"])
def test_imp_08_so_administrador_escolhe(moto, quem, django_capture_on_commit_callbacks):
    imp = _enviada(moto, django_capture_on_commit_callbacks, _frota(1))
    resposta = moto.api(quem).post(f"{URL}{imp}/tipos/", {"modelos": []}, format="json")
    assert resposta.status_code == 403
    assert moto.api(quem).get(f"{URL}preparo/").status_code == 403
