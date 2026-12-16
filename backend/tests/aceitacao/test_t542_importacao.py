"""T-542 · Importar veículos e clientes (docs/qa/criterios/T-542.md, IMP-09 a IMP-16).

Roda na `empresa_a` com a Filial Centro, o plano Profissional (150 veículos) e o relógio em
07 out 2026, 10:00. As planilhas são as dos casos dos critérios, montadas aqui:

- lote-honda-dezembro.csv (veículos, 24 linhas): 22 prontas; a linha 6 com a placa "TBF1C"
  (incompleta) e a linha 19 com o chassi do QXA-4B21. Traz também `filial`, `finalidade` e
  `modelo_de_preco`, que ficam de fora.
- clientes-indicacoes.csv (clientes, 58 linhas, cabeçalho `NOME;CPF;WHATSAPP;...;INDICOU`):
  linha 4 com CPF de dígito errado; 17 sem celular; 31 com a CNH vencida em 15/02/2026; 45, 46
  e 47 com o CPF de três clientes já cadastrados.
"""

from datetime import date
from typing import Any

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.auditoria.models import EventoAuditoria
from apps.clientes import services as clientes_services
from apps.clientes.models import Cliente
from apps.financeiro import services as financeiro
from apps.importacao import services
from apps.importacao.models import Importacao, LinhaImportacao
from apps.plataforma.models import UsoEmpresa
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import Veiculo
from comum.auditoria import Ator, TipoAtor, usar_ator

from .frota import criar_veiculo
from .test_t012_filiais import MotoRapida
from .test_t027_importacao import _rodando, _suporte

URL = "/api/importacoes/"


@pytest.fixture
def moto(empresa_a, planos, relogio_jwt) -> MotoRapida:
    moto = MotoRapida(empresa_a, planos["Profissional"])
    moto.filial = moto.centro()
    return moto


# --- Planilhas ---


def cpf(n: int) -> str:
    """Um CPF válido a partir de um número (dígitos verificadores calculados)."""
    base = [int(c) for c in f"{n:09d}"]
    for tamanho in (9, 10):
        soma = sum(d * (tamanho + 1 - i) for i, d in enumerate(base[:tamanho]))
        resto = soma % 11
        base.append(0 if resto < 2 else 11 - resto)
    texto = "".join(map(str, base))
    return f"{texto[:3]}.{texto[3:6]}.{texto[6:9]}-{texto[9:]}"


def _csv(cabecalho: list[str], linhas: list[list[Any]]) -> bytes:
    texto = [";".join(cabecalho)] + [
        ";".join("" if v is None else str(v) for v in li) for li in linhas
    ]
    return ("\n".join(texto) + "\n").encode()


COLUNAS_LOTE = [
    "placa",
    "chassi",
    "renavam",
    "marca",
    "modelo",
    "ano_fabricacao",
    "ano_modelo",
    "km_atual",
    "cor",
    "filial",
    "finalidade",
    "modelo_de_preco",
]
QXA = {"placa": "QXA4B21", "chassi": "9C2KC2210PR004417"}


def _lote() -> list[list[Any]]:
    """lote-honda-dezembro.csv: 12 Pop 110i ES e 10 CG 160 Fan prontas, mais as linhas 6 e 19
    com erro. A linha i da lista é a linha i + 2 da planilha."""
    modelos = ["Honda Pop 110i ES"] * 13 + ["Honda CG 160 Fan"] * 11
    linhas = []
    for i, nome in enumerate(modelos):
        marca, modelo = nome.split(" ", 1)
        linhas.append(
            [
                f"TBF{i:04d}",
                f"9C2JC3110SR{i:06d}",
                "",
                marca,
                modelo,
                2025,
                2026,
                0,
                "Preta",
                "Filial Centro",
                "Locação",
                "Urbana 110–125",
            ]
        )
    linhas[4][0] = "TBF1C"  # linha 6: placa incompleta
    linhas[17][1] = QXA["chassi"]  # linha 19: o chassi do QXA-4B21
    return linhas


CABECALHO_CLIENTES = [
    "NOME",
    "CPF",
    "WHATSAPP",
    "E-MAIL",
    "NASCIMENTO",
    "CNH",
    "CATEGORIA",
    "VALIDADE",
    "CEP",
    "INDICOU",
]


def _ja_clientes() -> list[Cliente]:
    """Os três clientes já cadastrados das linhas 45 a 47. O primeiro tem e-mail e não tem
    endereço; o segundo, o cadastro completo de contato e endereço; o terceiro, só o básico."""
    return [
        clientes_services.cadastrar(
            {
                "tipo": "pf",
                "nome": "Paula Martins",
                "documento": cpf(900000001),
                "celular": "85988770001",
                "email": "paula@cadastro.com",
            }
        ),
        clientes_services.cadastrar(
            {
                "tipo": "pf",
                "nome": "Otávio Reis",
                "documento": cpf(900000002),
                "celular": "85988770002",
                "email": "otavio@cadastro.com",
                "nascimento": "1990-01-01",
                "cnh": {"numero": "11122233344", "categoria": "A", "validade": "2029-01-01"},
                "endereco": {
                    "cep": "60000000",
                    "logradouro": "Rua A",
                    "numero": "1",
                    "bairro": "Centro",
                    "cidade": "Fortaleza",
                    "uf": "CE",
                },
            }
        ),
        clientes_services.cadastrar(
            {
                "tipo": "pf",
                "nome": "Sérgio Lima",
                "documento": cpf(900000003),
                "celular": "85988770003",
            }
        ),
    ]


def _indicacoes() -> list[list[Any]]:
    """clientes-indicacoes.csv. A linha i da lista é a linha i + 2 da planilha."""
    linhas = []
    for i in range(58):
        linhas.append(
            [
                f"Cliente {i:02d}",
                cpf(100000000 + i),
                f"(85) 9{i:04d}-1234",
                "",
                "14/03/1998",
                "",
                "",
                "",
                "",
                "Maria Souza" if i == 0 else "",
            ]
        )
    linhas[2][1] = "052.218.330-19"  # linha 4: dígito errado
    linhas[15][2] = ""  # linha 17: sem celular
    linhas[29][5:8] = ["04512345678", "A", "15/02/2026"]  # linha 31: CNH vencida
    for n, i in enumerate((43, 44, 45)):  # linhas 45 a 47: já são clientes
        linhas[i][1] = cpf(900000001 + n)
        linhas[i][3] = f"outro{n}@planilha.com"
        linhas[i][8] = "60115-000"
    # Com endereço completo na planilha: o CEP chega com cidade e UF pelas colunas antigas não
    # vem aqui; o bloco do endereço é o que a planilha traz.
    return linhas


def _enviar(api, capturar, conteudo: bytes, nome: str, tipo: str, **mais: Any) -> int:
    arquivo = SimpleUploadedFile(nome, conteudo)
    resposta = _rodando(
        capturar, api.post, URL, {"tipo": tipo, "arquivo": arquivo, **mais}, format="multipart"
    )
    assert resposta.status_code == 202, resposta.json()
    return int(resposta.json()["id"])


def _importacao(api, imp: int) -> dict[str, Any]:
    resposta = api.get(f"{URL}{imp}/")
    assert resposta.status_code == 200, resposta.json()
    return dict(resposta.json())


def _linhas(api, imp: int, status: str = "") -> dict[int, dict[str, Any]]:
    consulta = f"?status={status}&tamanho=100" if status else "?tamanho=100"
    resposta = api.get(f"{URL}{imp}/linhas/{consulta}")
    assert resposta.status_code == 200, resposta.json()
    return {li["numero"]: li for li in resposta.json()["resultados"]}


def _importar(api, capturar, imp: int) -> dict[str, Any]:
    resposta = _rodando(capturar, api.post, f"{URL}{imp}/importar/", {}, format="json")
    assert resposta.status_code == 202, resposta.json()
    return _importacao(api, imp)


def _desfazer(api, capturar, imp: int) -> Any:
    return _rodando(capturar, api.post, f"{URL}{imp}/desfazer/", {}, format="json")


def _lote_enviado(moto: MotoRapida, capturar) -> int:
    criar_veiculo(1, "Urbana 110–125", moto.filial, **QXA)
    return _enviar(
        moto.api(), capturar, _csv(COLUNAS_LOTE, _lote()), "lote-honda-dezembro.csv", "veiculos"
    )


def _indicacoes_enviada(moto: MotoRapida, capturar) -> tuple[int, list[Cliente]]:
    ja = _ja_clientes()
    imp = _enviar(
        moto.api(),
        capturar,
        _csv(CABECALHO_CLIENTES, _indicacoes()),
        "clientes-indicacoes.csv",
        "clientes",
    )
    return imp, ja


# --- Caminhos e permissão (IMP-09) ---


def test_imp_09_quem_importa(moto, django_capture_on_commit_callbacks):
    conteudo = _csv(COLUNAS_LOTE, _lote()[:2])
    for nome in ("Rodrigo", "Bruna"):
        api = moto.api(nome)
        arquivo = SimpleUploadedFile("lote.csv", conteudo)
        envio = api.post(URL, {"tipo": "veiculos", "arquivo": arquivo}, format="multipart")
        assert envio.status_code == 403, nome
        assert api.get(URL).status_code == 403, nome

    imp = _enviar(moto.api(), django_capture_on_commit_callbacks, conteudo, "lote.csv", "veiculos")
    so_ver = _suporte(moto, "ver")
    assert so_ver.get(f"{URL}{imp}/").status_code == 200
    for metodo, rota in (
        ("post", f"{URL}{imp}/importar/"),
        ("post", f"{URL}{imp}/desfazer/"),
        ("post", f"{URL}{imp}/colunas/"),
        ("patch", f"{URL}{imp}/"),
    ):
        resposta = getattr(so_ver, metodo)(rota, {}, format="json")
        assert resposta.status_code == 403, rota
        assert resposta.json()["codigo"] == "PLT-07"
    ver_editar = _suporte(moto, "ver_editar")
    assert (
        _rodando(
            django_capture_on_commit_callbacks,
            ver_editar.post,
            f"{URL}{imp}/importar/",
            {},
            format="json",
        ).status_code
        == 202
    )


def test_imp_09_modelos_csv(moto):
    api = moto.api()
    veiculos = api.get(f"{URL}modelo/?tipo=veiculos")
    assert veiculos.status_code == 200
    assert veiculos["Content-Type"] == "text/csv; charset=utf-8"
    assert veiculos["Content-Disposition"] == 'attachment; filename="modelo-veiculos.csv"'
    assert veiculos.content.decode() == (
        "placa;chassi;renavam;marca;modelo;ano_fabricacao;ano_modelo;km_atual;cor;valor_compra;"
        "data_compra;imei_rastreador\n"
        "ABC-1D23;9C2KC2210PR009999;01289934410;Honda;CG 160 Fan;2023;2023;18950;Vermelha;"
        "13900,00;15/03/2023;862104059871111\n"
    )
    clientes = api.get(f"{URL}modelo/?tipo=clientes")
    assert clientes.content.decode().splitlines()[0] == (
        "nome;cpf_cnpj;celular;email;data_nascimento;cnh_numero;cnh_categoria;cnh_validade;cep;"
        "endereco;numero;bairro;cidade;uf;observacoes"
    )
    assert len(clientes.content.decode().splitlines()) == 2


# --- Colunas (IMP-10) ---


def test_imp_10_colunas_reconhecidas(moto, django_capture_on_commit_callbacks):
    imp, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    colunas = _importacao(api, imp)["colunas"]
    ligacoes = {lig["cabecalho"]: lig["campo"] for lig in colunas["ligacoes"]}
    assert ligacoes == {
        "NOME": "nome",
        "CPF": "cpf_cnpj",
        "WHATSAPP": "celular",
        "E-MAIL": "email",
        "NASCIMENTO": "data_nascimento",
        "CNH": "cnh_numero",
        "CATEGORIA": "cnh_categoria",
        "VALIDADE": "cnh_validade",
        "CEP": "cep",
        "INDICOU": "observacoes",
    }
    assert (colunas["reconhecidas"], colunas["total"]) == (9, 10)
    assert colunas["para_observacoes"] == ["INDICOU"]
    assert colunas["problemas"] == []
    assert colunas["pode_ajustar"] is True
    rotulos = {lig["cabecalho"]: lig["rotulo"] for lig in colunas["ligacoes"]}
    assert (rotulos["CPF"], rotulos["WHATSAPP"], rotulos["VALIDADE"]) == (
        "CPF ou CNPJ",
        "Celular",
        "CNH · validade",
    )
    assert _linhas(api, imp)[2]["dados"]["observacoes"] == "INDICOU: Maria Souza"

    # "Nº Chassi" e "nº chassi" são o Chassi.
    for cabecalho in ("Nº Chassi", "nº chassi"):
        conteudo = _csv(
            ["Placa", cabecalho, "Marca", "Modelo", "Ano", "KM", "Cor"],
            [["QAA0001", "9C2KC2210PR000001", "Honda", "CG", "2024", "10", "Preta"]],
        )
        Importacao.objects.all().delete()
        outra = _enviar(api, django_capture_on_commit_callbacks, conteudo, "f.csv", "veiculos")
        corpo = _importacao(api, outra)
        assert corpo["colunas"]["ligacoes"][1]["campo"] == "chassi"
        assert corpo["colunas"]["reconhecidas"] == 7
        assert corpo["contagens"]["prontas"] == 1


def test_imp_10_ajustar_colunas(moto, django_capture_on_commit_callbacks):
    imp, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    url = f"{URL}{imp}/colunas/"
    indicou = 9
    ajustada = _rodando(
        django_capture_on_commit_callbacks,
        api.post,
        url,
        {"ligacoes": [{"indice": indicou, "campo": None}]},
        format="json",
    )
    assert ajustada.status_code == 202, ajustada.json()
    corpo = _importacao(api, imp)
    assert corpo["status"] == "validada"
    assert (corpo["colunas"]["reconhecidas"], corpo["colunas"]["total"]) == (9, 10)
    assert corpo["colunas"]["para_observacoes"] == []
    assert "observacoes" not in _linhas(api, imp)[2]["dados"]

    duas = api.post(url, {"ligacoes": [{"indice": 0, "campo": "celular"}]}, format="json")
    assert duas.status_code == 400
    assert duas.json()["campos"]["ligacoes"] == [
        "Duas colunas vão para Celular. Escolha uma.",
        "Falta a coluna Nome.",
    ]
    sem_celular = api.post(url, {"ligacoes": [{"indice": 2, "campo": None}]}, format="json")
    assert sem_celular.status_code == 400
    assert sem_celular.json()["campos"]["ligacoes"] == ["Falta a coluna Celular."]
    fora = api.post(url, {"ligacoes": [{"indice": 2, "campo": "placa"}]}, format="json")
    assert fora.json()["campos"]["ligacoes"] == ["Escolha um campo da lista."]

    # Cabeçalho desconhecido para o celular: a planilha entra, a falta vira problema e o
    # "Ajustar" resolve.
    Importacao.objects.all().delete()
    conteudo = _csv(["NOME", "CPF", "FONE CEL"], [["Ana", cpf(200000001), "85999990000"]])
    nova = _enviar(api, django_capture_on_commit_callbacks, conteudo, "c.csv", "clientes")
    corpo = _importacao(api, nova)
    assert corpo["colunas"]["problemas"] == ["Falta a coluna Celular."]
    assert corpo["colunas"]["para_observacoes"] == ["FONE CEL"]
    recusada = api.post(f"{URL}{nova}/importar/", {}, format="json")
    assert recusada.status_code == 422
    assert (recusada.json()["codigo"], recusada.json()["mensagem"]) == (
        "ajustar_colunas",
        "Falta a coluna Celular.",
    )
    _rodando(
        django_capture_on_commit_callbacks,
        api.post,
        f"{URL}{nova}/colunas/",
        {"ligacoes": [{"indice": 2, "campo": "celular"}]},
        format="json",
    )
    corpo = _importacao(api, nova)
    assert corpo["colunas"]["problemas"] == []
    assert corpo["contagens"]["prontas"] == 1

    # Depois do primeiro Importar, as colunas não mudam mais.
    _importar(api, django_capture_on_commit_callbacks, nova)
    fixa = api.post(
        f"{URL}{nova}/colunas/", {"ligacoes": [{"indice": 2, "campo": "celular"}]}, format="json"
    )
    assert (fixa.status_code, fixa.json()["codigo"]) == (409, "colunas_fixas")


def test_imp_10_ano_numa_coluna(moto, django_capture_on_commit_callbacks):
    api = moto.api()
    conteudo = _csv(
        ["PLACA", "CHASSI", "MARCA", "MODELO", "ANO FAB/MOD", "KM", "COR"],
        [
            ["QAA0001", "9C2KC2210PR000001", "Honda", "CG 160", "2023/2024", "10", "Preta"],
            ["QAA0002", "9C2KC2210PR000002", "Honda", "CG 160", "2026", "10", "Preta"],
        ],
    )
    imp = _enviar(api, django_capture_on_commit_callbacks, conteudo, "anos.csv", "veiculos")
    linhas = _linhas(api, imp)
    assert (linhas[2]["dados"]["ano_fabricacao"], linhas[2]["dados"]["ano_modelo"]) == (
        "2023",
        "2024",
    )
    assert (linhas[3]["dados"]["ano_fabricacao"], linhas[3]["dados"]["ano_modelo"]) == (
        "2026",
        "2026",
    )
    _importar(api, django_capture_on_commit_callbacks, imp)
    qaa = Veiculo.objects.get(placa="QAA0001")
    assert (qaa.ano_fabricacao, qaa.ano_modelo) == (2023, 2024)

    # Com as duas colunas separadas, valem as separadas.
    Importacao.objects.all().delete()
    conteudo = _csv(
        ["placa", "chassi", "marca", "modelo", "ano_fabricacao", "ano_modelo", "km_atual", "cor"],
        [["QAA0003", "9C2KC2210PR000003", "Honda", "CG", "2024", "2025", "1", "Azul"]],
    )
    imp = _enviar(api, django_capture_on_commit_callbacks, conteudo, "s.csv", "veiculos")
    assert _linhas(api, imp)[2]["dados"]["ano_modelo"] == "2025"


def test_imp_10_colunas_de_fora_e_planilha_antiga(moto, django_capture_on_commit_callbacks):
    imp = _lote_enviado(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    corpo = _importacao(api, imp)
    fora = [lig for lig in corpo["colunas"]["ligacoes"] if lig["campo"] is None]
    assert [lig["cabecalho"] for lig in fora] == ["filial", "finalidade", "modelo_de_preco"]
    assert corpo["colunas"]["para_observacoes"] == []
    assert corpo["contagens"]["com_erro"] == 2  # só as linhas 6 e 19

    # A planilha antiga, com km e documento, é aceita.
    conteudo = _csv(
        ["placa", "chassi", "marca", "modelo", "ano_fabricacao", "ano_modelo", "cor", "km"],
        [["QAA0001", "9C2KC2210PR000001", "Honda", "CG", "2024", "2024", "Preta", "1.200"]],
    )
    antiga = _enviar(api, django_capture_on_commit_callbacks, conteudo, "a.csv", "veiculos")
    assert _linhas(api, antiga)[2]["dados"]["km_atual"] == "1.200"
    assert _importacao(api, antiga)["contagens"]["prontas"] == 1
    clientes = _csv(["nome", "documento", "celular"], [["Ana", cpf(300000001), "85999990000"]])
    velha = _enviar(api, django_capture_on_commit_callbacks, clientes, "v.csv", "clientes")
    assert _linhas(api, velha)[2]["dados"]["cpf_cnpj"] == cpf(300000001)
    assert _importacao(api, velha)["contagens"]["prontas"] == 1


# --- Conferir e corrigir (IMP-11) e veículos (IMP-08, IMP-14) ---


def test_imp_11_filtros_veiculos(moto, django_capture_on_commit_callbacks):
    imp = _lote_enviado(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    contagens = _importacao(api, imp)["contagens"]
    assert (contagens["linhas"], contagens["prontas"], contagens["com_erro"]) == (24, 22, 2)
    com_erro = _linhas(api, imp, "com_erro")
    assert com_erro[6]["situacao"] == "placa incompleta"
    assert com_erro[6]["erros"][0]["campo"] == "placa"
    assert com_erro[19]["situacao"] == "chassi já é da QXA-4B21"
    assert com_erro[19]["erros"][0]["campo"] == "chassi"
    assert _linhas(api, imp, "pronta")[2]["situacao"] == "pronto"


def test_imp_11_corrigir_na_celula(moto, django_capture_on_commit_callbacks):
    imp = _lote_enviado(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    corrigida = api.patch(f"{URL}{imp}/linhas/6/", {"dados": {"placa": "TBF1C11"}}, format="json")
    assert corrigida.status_code == 200, corrigida.json()
    assert (corrigida.json()["status"], corrigida.json()["situacao"]) == ("pronta", "pronto")
    contagens = _importacao(api, imp)["contagens"]
    assert (contagens["prontas"], contagens["com_erro"]) == (23, 1)
    de_novo = api.patch(f"{URL}{imp}/linhas/6/", {"dados": {"placa": "QXA4B21"}}, format="json")
    assert de_novo.json()["status"] == "com_erro"
    assert de_novo.json()["erros"][0]["mensagem"] == "Placa QXA-4B21 já cadastrada"
    assert de_novo.json()["situacao"] == "placa já cadastrada"


def test_imp_11_linha_corrigida_depois(moto, django_capture_on_commit_callbacks):
    imp = _lote_enviado(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    _importar(api, django_capture_on_commit_callbacks, imp)
    assert Veiculo.objects.count() == 23  # o QXA-4B21 e os 22
    api.patch(f"{URL}{imp}/linhas/6/", {"dados": {"placa": "TBF1C11"}}, format="json")
    corpo = _importar(api, django_capture_on_commit_callbacks, imp)
    assert Veiculo.objects.count() == 24
    assert corpo["contagens"]["importadas"] == 23
    assert _linhas(api, imp, "importada")[6]["objeto"]["tipo"] == "veiculo"


def test_imp_08_veiculo_de_cada_modelo_na_tela_nova(moto, django_capture_on_commit_callbacks):
    imp = _lote_enviado(moto, django_capture_on_commit_callbacks)
    corpo = _importacao(moto.api(), imp)
    assert corpo["tipos"] == [
        {"marca": "Honda", "modelo": "Pop 110i ES", "veiculos": 12, "tipo_veiculo": "moto"},
        {"marca": "Honda", "modelo": "CG 160 Fan", "veiculos": 10, "tipo_veiculo": "moto"},
    ]
    assert corpo["filial_padrao"]["nome"] == "Filial Centro"


def test_imp_14_resumo_veiculos(moto, django_capture_on_commit_callbacks):
    UsoEmpresa.objects.filter(empresa=moto.empresa).update(veiculos=86)
    imp = _lote_enviado(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    assert _importacao(api, imp)["resumo"] == {
        "a_importar": 22,
        "novos": 22,
        "ja_cadastrados": 0,
        "cnh_vencida": 0,
        "com_erro": 2,
        "frota_antes": 86,
        "frota_depois": 108,
        "limite": 150,
        "acima_do_limite": 0,
    }
    _importar(api, django_capture_on_commit_callbacks, imp)
    novos = Veiculo.objects.filter(placa__startswith="TBF")
    assert novos.count() == 22
    assert set(novos.values_list("status", "motivo_status")) == {
        ("indisponivel", "Sem preço · ligue um plano")
    }
    assert EventoAuditoria.objects.filter(acao="veiculo.cadastrar").count() == 22


def test_imp_03_limite_na_tela_nova(moto, django_capture_on_commit_callbacks):
    UsoEmpresa.objects.filter(empresa=moto.empresa).update(veiculos=140)
    imp = _lote_enviado(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    resumo = _importacao(api, imp)["resumo"]
    assert (resumo["frota_antes"], resumo["frota_depois"], resumo["acima_do_limite"]) == (
        140,
        150,
        12,
    )
    corpo = _importar(api, django_capture_on_commit_callbacks, imp)
    assert (corpo["contagens"]["importadas"], corpo["contagens"]["acima_do_limite"]) == (10, 12)
    assert corpo["aviso"]["codigo"] == "IMP-03"


# --- Clientes (IMP-11, IMP-12, IMP-13, IMP-14) ---


def test_imp_11_filtros_clientes(moto, django_capture_on_commit_callbacks):
    imp, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    corpo = _importacao(api, imp)
    contagens = corpo["contagens"]
    assert (
        contagens["linhas"],
        contagens["prontas"],
        contagens["com_erro"],
        contagens["ja_cadastrados"],
        contagens["com_aviso"],
        contagens["para_ver"],
    ) == (58, 53, 2, 3, 1, 5)
    linhas = _linhas(api, imp)
    assert linhas[4]["situacao"] == "CPF inválido"
    assert linhas[17]["situacao"] == "sem celular"
    for erro in linhas[4]["erros"] + linhas[17]["erros"]:
        assert "052.218.330-19" not in erro["mensagem"] + erro["resumo"]
    assert (linhas[31]["status"], linhas[31]["situacao"]) == ("pronta", "CNH vencida em 02/2026")
    assert linhas[31]["avisos"] == [
        {"campo": "cnh_validade", "codigo": "IMP-13", "mensagem": "CNH vencida em 02/2026"}
    ]
    for numero in (45, 46, 47):
        assert (linhas[numero]["status"], linhas[numero]["situacao"]) == (
            "ja_cadastrado",
            "já é cliente",
        )
    assert set(_linhas(api, imp, "ja_cadastrado")) == {45, 46, 47}
    assert corpo["resumo"] == {
        "a_importar": 56,
        "novos": 53,
        "ja_cadastrados": 3,
        "cnh_vencida": 1,
        "com_erro": 2,
        "frota_antes": None,
        "frota_depois": None,
        "limite": None,
        "acima_do_limite": 0,
    }
    assert (corpo["ja_cadastrados"], corpo["plano"], corpo["tipos"]) == ("completar", None, None)


def test_imp_12_completar_so_o_vazio(moto, django_capture_on_commit_callbacks):
    imp, (paula, otavio, sergio) = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    antes = EventoAuditoria.objects.filter(acao="cliente.editar").count()
    corpo = _importar(api, django_capture_on_commit_callbacks, imp)
    assert corpo["contagens"]["importadas"] == 56
    paula.refresh_from_db()
    assert paula.email == "paula@cadastro.com"  # o campo com valor fica
    assert paula.cep == "60115000"  # o endereço vazio recebe o da planilha
    assert paula.nascimento == date(1998, 3, 14)
    otavio.refresh_from_db()
    assert (otavio.email, otavio.cep, otavio.nascimento) == (
        "otavio@cadastro.com",
        "60000000",
        date(1990, 1, 1),
    )
    eventos = EventoAuditoria.objects.filter(acao="cliente.editar").order_by("id")[antes:]
    assert {e.objeto_id for e in eventos} == {paula.pk, sergio.pk}
    evento = next(e for e in eventos if e.objeto_id == paula.pk)
    assert evento.motivo == "Importação de planilha"
    assert evento.regra == "IMP-12"
    assert "cep" in evento.depois and "cep" in evento.antes
    assert _linhas(api, imp)[45]["objeto"] == {"tipo": "cliente", "id": paula.pk}


def test_imp_12_endereco_e_cnh_em_bloco(moto, django_capture_on_commit_callbacks):
    rui = clientes_services.cadastrar(
        {
            "tipo": "pf",
            "nome": "Rui Alves",
            "documento": cpf(910000001),
            "celular": "85988770011",
            "cnh": {"numero": "99988877766", "categoria": "A", "validade": "2030-01-01"},
            "endereco": {"cep": "60150160", "cidade": "Fortaleza"},
        }
    )
    conteudo = _csv(
        [
            "nome",
            "cpf_cnpj",
            "celular",
            "email",
            "cnh_numero",
            "cnh_categoria",
            "cnh_validade",
            "cep",
            "endereco",
            "numero",
            "bairro",
            "cidade",
            "uf",
        ],
        [
            [
                "Rui",
                cpf(910000001),
                "85900000000",
                "rui@planilha.com",
                "11111111111",
                "B",
                "10/10/2031",
                "60000000",
                "Rua B",
                "20",
                "Meireles",
                "Fortaleza",
                "CE",
            ]
        ],
    )
    api = moto.api()
    imp = _enviar(api, django_capture_on_commit_callbacks, conteudo, "r.csv", "clientes")
    _importar(api, django_capture_on_commit_callbacks, imp)
    rui.refresh_from_db()
    assert (rui.cep, rui.cidade, rui.numero, rui.logradouro) == ("60150160", "Fortaleza", "", "")
    assert (rui.cnh_numero_claro(), rui.cnh_categoria) == ("99988877766", "A")
    assert rui.email == "rui@planilha.com"


def test_imp_12_pular(moto, django_capture_on_commit_callbacks):
    imp, ja = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    resposta = api.patch(f"{URL}{imp}/", {"ja_cadastrados": "pular"}, format="json")
    assert resposta.status_code == 200, resposta.json()
    assert resposta.json()["ja_cadastrados"] == "pular"
    assert resposta.json()["resumo"]["a_importar"] == 53
    antes = EventoAuditoria.objects.filter(acao="cliente.editar").count()
    corpo = _importar(api, django_capture_on_commit_callbacks, imp)
    assert corpo["contagens"]["importadas"] == 53
    assert set(_linhas(api, imp, "ignorada")) == {45, 46, 47}
    assert EventoAuditoria.objects.filter(acao="cliente.editar").count() == antes
    ja[0].refresh_from_db()
    assert ja[0].cep == ""
    # Veículos não têm quem já é cliente.
    veiculos = _enviar(
        api,
        django_capture_on_commit_callbacks,
        _csv(COLUNAS_LOTE, _lote()[:1]),
        "l.csv",
        "veiculos",
    )
    recusa = api.patch(f"{URL}{veiculos}/", {"ja_cadastrados": "pular"}, format="json")
    assert (recusa.status_code, recusa.json()["codigo"]) == (422, "so_clientes")


def test_imp_12_so_pelo_cpf(moto, django_capture_on_commit_callbacks):
    lia = clientes_services.cadastrar(
        {"tipo": "pf", "nome": "Lia Rocha", "documento": cpf(920000001), "celular": "85988770021"}
    )
    excluida = clientes_services.cadastrar(
        {"tipo": "pf", "nome": "Ex", "documento": cpf(920000002), "celular": "85988770022"}
    )
    clientes_services.excluir(excluida)
    conteudo = _csv(
        ["nome", "cpf_cnpj", "celular"],
        [
            ["Lia Rocha", cpf(920000003), "85988770021"],  # mesmo nome e celular, outro CPF
            ["Nova", cpf(920000002), "85988770022"],  # CPF do excluído
            ["Dupla", cpf(920000004), "85988770023"],
            ["Dupla de novo", cpf(920000004), "85988770024"],
        ],
    )
    api = moto.api()
    imp = _enviar(api, django_capture_on_commit_callbacks, conteudo, "d.csv", "clientes")
    linhas = _linhas(api, imp)
    assert [linhas[n]["status"] for n in (2, 3, 4, 5)] == ["pronta", "pronta", "pronta", "com_erro"]
    assert linhas[5]["situacao"] == "CPF repetido na linha 4"
    _importar(api, django_capture_on_commit_callbacks, imp)
    assert Cliente.objects.filter(nome="Lia Rocha").count() == 2
    assert lia.pk in Cliente.objects.values_list("pk", flat=True)


def test_imp_13_cliente_importado_incompleto(moto, django_capture_on_commit_callbacks):
    imp, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    _importar(api, django_capture_on_commit_callbacks, imp)
    novos = Cliente.objects.filter(nome__startswith="Cliente ")
    assert novos.count() == 53
    assert set(novos.values_list("status", flat=True)) == {"incompleto"}
    assert mail.outbox == []


def test_imp_13_cnh_vencida_entra_com_aviso(moto, django_capture_on_commit_callbacks):
    imp, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    _importar(api, django_capture_on_commit_callbacks, imp)
    vencida = Cliente.objects.get(nome="Cliente 29")
    assert (vencida.status, vencida.cnh_validade) == ("incompleto", date(2026, 2, 15))
    ficha = api.get(f"/api/clientes/{vencida.pk}/").json()
    assert ficha["cnh"]["situacao"] == "vencida_impede"


def test_imp_10_coluna_desconhecida_em_observacoes(moto, django_capture_on_commit_callbacks):
    imp, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    _importar(api, django_capture_on_commit_callbacks, imp)
    maria = Cliente.objects.get(nome="Cliente 00")
    ficha = api.get(f"/api/clientes/{maria.pk}/").json()
    assert ficha["observacoes"] == "INDICOU: Maria Souza"

    conteudo = _csv(
        ["nome", "cpf_cnpj", "celular", "INDICOU"],
        [["Longa", cpf(930000001), "85988770031", "x" * 500]],
    )
    outra = _enviar(api, django_capture_on_commit_callbacks, conteudo, "o.csv", "clientes")
    linha = _linhas(api, outra)[2]
    assert linha["status"] == "com_erro"
    assert linha["erros"][0]["campo"] == "observacoes"
    assert linha["erros"][0]["mensagem"] == "Observações com mais de 500 caracteres"
    # No editar do cliente, o mesmo limite.
    resposta = api.patch(f"/api/clientes/{maria.pk}/", {"observacoes": "y" * 501}, format="json")
    assert resposta.status_code == 400
    assert resposta.json()["campos"]["observacoes"] == ["Use até 500 caracteres."]


def test_imp_13_clientes_sem_limite(moto, planos, django_capture_on_commit_callbacks):
    moto.empresa.plano = planos["Essencial"]
    moto.empresa.save(update_fields=["plano"])
    linhas = [[f"Pessoa {i}", cpf(400000000 + i), f"8598877{i:04d}"] for i in range(300)]
    api = moto.api()
    imp = _enviar(
        api,
        django_capture_on_commit_callbacks,
        _csv(["nome", "cpf_cnpj", "celular"], linhas),
        "muitos.csv",
        "clientes",
    )
    corpo = _importar(api, django_capture_on_commit_callbacks, imp)
    assert (corpo["contagens"]["importadas"], corpo["aviso"], corpo["plano"]) == (300, None, None)


def test_imp_14_sem_aviso_de_privacidade_proprio(moto, django_capture_on_commit_callbacks):
    imp, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    _importar(moto.api(), django_capture_on_commit_callbacks, imp)
    assert mail.outbox == []
    from integracoes.whatsapp.falso import caixa_de_saida

    assert list(caixa_de_saida) == []


# --- Desfazer (IMP-15) ---


def test_imp_15_desfazer_veiculos(moto, django_capture_on_commit_callbacks):
    UsoEmpresa.objects.filter(empresa=moto.empresa).update(veiculos=65)
    imp = _lote_enviado(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    _importar(api, django_capture_on_commit_callbacks, imp)
    assert UsoEmpresa.objects.get(empresa=moto.empresa).veiculos == 87
    corpo = _importacao(api, imp)
    assert corpo["desfazer"]["pode"] is True
    # Um deles já tem histórico (uma despesa, VEI-22 e FIN-17).
    com_historico = Veiculo.objects.get(placa="TBF0000")
    mariana = moto.pessoas["Mariana"]
    with usar_ator(Ator(tipo=TipoAtor.USUARIO, nome=mariana.nome, id=mariana.pk)):
        financeiro.lancar_despesa(
            filial=moto.filial,
            usuario=mariana,
            descricao="Troca de óleo",
            valor_centavos=8000,
            data=date(2026, 10, 7),
            vencimento=date(2026, 10, 7),
            categoria="manutencao",
            veiculo_id=com_historico.pk,
        )

    resposta = _desfazer(api, django_capture_on_commit_callbacks, imp)
    assert resposta.status_code == 202, resposta.json()
    corpo = _importacao(api, imp)
    assert corpo["status"] == "desfeita"
    assert corpo["desfeita"]["sairam"] == 21
    assert corpo["desfeita"]["ficaram"] == 1
    assert corpo["desfeita"]["mensagem"] == "1 veículo ficou porque já tem despesa."
    assert corpo["desfeita"]["por"] == "Mariana"
    assert corpo["contagens"]["desfeitas"] == 21
    assert corpo["desfazer"]["pode"] is False
    assert Veiculo.objects.filter(placa__startswith="TBF").count() == 1
    assert UsoEmpresa.objects.get(empresa=moto.empresa).veiculos == 66
    assert EventoAuditoria.objects.filter(acao="veiculo.excluir").count() == 21
    evento = EventoAuditoria.objects.get(acao="importacao.desfazer")
    assert evento.depois["resultado_desfazer"]["sairam"] == 21
    # A placa e o chassi ficam livres.
    erros = veiculos_services.validar_novo({"placa": "TBF0001", "chassi": "9C2JC3110SR000001"})
    assert [e for e in erros if e["codigo"] == "VEI-01"] == []
    # Desfeita, não aceita mais nada.
    assert api.post(f"{URL}{imp}/importar/", {}, format="json").status_code == 409


def test_imp_15_desfazer_clientes(moto, django_capture_on_commit_callbacks):
    imp, (paula, _, _) = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    _importar(api, django_capture_on_commit_callbacks, imp)
    paula.refresh_from_db()
    assert (paula.cep, paula.nascimento) == ("60115000", date(1998, 3, 14))
    # O nascimento mudado na ficha depois da importação fica.
    clientes_services.editar(paula, {"nascimento": date(1997, 1, 1)})
    novo = Cliente.objects.get(nome="Cliente 10")
    documento = novo.documento_claro()

    resposta = _desfazer(api, django_capture_on_commit_callbacks, imp)
    assert resposta.status_code == 202, resposta.json()
    corpo = _importacao(api, imp)
    assert (corpo["desfeita"]["sairam"], corpo["desfeita"]["completados_desfeitos"]) == (53, 2)
    assert Cliente.objects.filter(nome__startswith="Cliente ").count() == 0
    excluido = Cliente.todos.get(pk=novo.pk)
    assert excluido.excluido_em is not None
    assert (
        clientes_services.validar_novo(
            {"tipo": "pf", "nome": "X", "documento": documento, "celular": "85999990000"}
        )
        == []
    )  # o CPF ficou livre
    paula.refresh_from_db()
    assert paula.cep == ""
    assert paula.nascimento == date(1997, 1, 1)
    assert paula.email == "paula@cadastro.com"
    assert EventoAuditoria.objects.filter(acao="cliente.excluir").count() == 53
    assert LinhaImportacao.objects.get(importacao_id=imp, numero=12).status == "desfeita"


def test_imp_15_prazo_de_24_horas(moto, relogio, django_capture_on_commit_callbacks):
    imp = _lote_enviado(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    corpo = _importar(api, django_capture_on_commit_callbacks, imp)
    assert corpo["desfazer"]["ate"] == "2026-10-08T13:00:00Z"
    relogio.em("2026-10-08 10:01")
    moto._tokens.clear()  # o token de antes venceu
    api = moto.api()
    corpo = _importacao(api, imp)
    assert corpo["desfazer"] == {
        "pode": False,
        "ate": "2026-10-08T13:00:00Z",
        "motivo": "Não dá mais para desfazer.",
    }
    resposta = api.post(f"{URL}{imp}/desfazer/", {}, format="json")
    assert resposta.status_code == 409
    assert resposta.json()["codigo"] == "IMP-15"
    # Fora do prazo, a importação continua aceitando correções.
    corrigida = api.patch(f"{URL}{imp}/linhas/6/", {"dados": {"placa": "TBF1C11"}}, format="json")
    assert corrigida.json()["status"] == "pronta"


def test_imp_15_importacoes_anteriores(moto, relogio, django_capture_on_commit_callbacks):
    api = moto.api()
    criar_veiculo(1, "Urbana 110–125", moto.filial, **QXA)
    veiculos = _enviar(
        api,
        django_capture_on_commit_callbacks,
        _csv(COLUNAS_LOTE, _lote()),
        "frota-moto-rapida.csv",
        "veiculos",
        origem="implantacao",
    )
    _importar(api, django_capture_on_commit_callbacks, veiculos)
    clientes = _enviar(
        api,
        django_capture_on_commit_callbacks,
        _csv(["nome", "cpf_cnpj", "celular"], [["Ana", cpf(500000001), "85999990000"]]),
        "c.csv",
        "clientes",
    )
    lista = api.get(f"{URL}?tipo=veiculos").json()["resultados"]
    assert [i["id"] for i in lista] == [veiculos]
    item = lista[0]
    assert (item["arquivo"], item["contagens"]["importadas"], item["enviada_por"]) == (
        "frota-moto-rapida.csv",
        22,
        "Mariana",
    )
    assert item["origem"] == "implantacao"
    assert [i["id"] for i in api.get(f"{URL}?tipo=clientes").json()["resultados"]] == [clientes]

    # Depois dos 30 dias, a que gravou cadastros fica, sem as linhas; a outra sai.
    relogio.em("2026-11-06 10:00")
    moto._tokens.clear()
    api = moto.api()
    services.limpar_vencidas()
    assert Importacao.objects.filter(pk=veiculos).exists()
    assert not LinhaImportacao.objects.filter(importacao_id=veiculos).exists()
    assert not Importacao.objects.filter(pk=clientes).exists()
    assert api.get(f"{URL}?tipo=veiculos").json()["resultados"][0]["contagens"]["importadas"] == 22


# --- Assistente (IMP-16) ---


def test_imp_16_passo_importar_duas_abas(moto, django_capture_on_commit_callbacks):
    imp_v = _lote_enviado(moto, django_capture_on_commit_callbacks)
    imp_c, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    veiculos = _importacao(api, imp_v)["contagens"]
    clientes = _importacao(api, imp_c)["contagens"]
    assert (veiculos["linhas"], veiculos["prontas"], veiculos["para_ver"]) == (24, 22, 2)
    assert (clientes["linhas"], clientes["prontas"], clientes["para_ver"]) == (58, 53, 5)
    passo = api.get("/api/implantacao/").json()
    assert "importar" not in [p["passo"] for p in passo["passos"] if p["feito"]]
    _importar(api, django_capture_on_commit_callbacks, imp_c)
    passo = api.get("/api/implantacao/").json()
    assert "importar" in [p["passo"] for p in passo["passos"] if p["feito"]]


def test_imp_16_sem_contratos_por_planilha(moto, django_capture_on_commit_callbacks):
    from apps.financeiro.models import ContaReceber
    from apps.locacoes.models import Locacao
    from apps.vendas.models import Venda

    imp_v = _lote_enviado(moto, django_capture_on_commit_callbacks)
    imp_c, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    api = moto.api()
    _importar(api, django_capture_on_commit_callbacks, imp_v)
    _importar(api, django_capture_on_commit_callbacks, imp_c)
    assert (Locacao.objects.count(), Venda.objects.count(), ContaReceber.objects.count()) == (
        0,
        0,
        0,
    )


# --- Revisão da Segurança no #907 ---


def test_imp_10_coluna_de_documento_nao_vai_para_observacoes(
    moto, django_capture_on_commit_callbacks
):
    """Médio 1: coluna que parece documento nasce em "Não importar"; CPF que chega a
    Observações entra mascarado (AUD-04)."""
    cpf_conjuge = cpf(940000002)
    conteudo = _csv(
        ["NOME", "CPF", "WHATSAPP", "CPF do responsável", "RG", "CPF CÔNJUGE", "INDICOU"],
        [
            [
                "Ana",
                cpf(940000001),
                "85988770041",
                cpf(940000003),
                "2004010123456",
                cpf_conjuge,
                f"indicada por {cpf(940000004)}",
            ]
        ],
    )
    api = moto.api()
    imp = _enviar(api, django_capture_on_commit_callbacks, conteudo, "d.csv", "clientes")
    colunas = _importacao(api, imp)["colunas"]
    assert colunas["parecem_documento"] == ["CPF do responsável", "RG", "CPF CÔNJUGE"]
    assert [lig["campo"] for lig in colunas["ligacoes"][3:6]] == [None, None, None]
    assert colunas["para_observacoes"] == ["INDICOU"]
    meio = cpf(940000004)[3:11]
    assert _linhas(api, imp)[2]["dados"]["observacoes"] == f"INDICOU: indicada por ***{meio}-**"

    # O "Ajustar" pode mandar para Observações; o CPF entra mascarado.
    _rodando(
        django_capture_on_commit_callbacks,
        api.post,
        f"{URL}{imp}/colunas/",
        {"ligacoes": [{"indice": 5, "campo": "observacoes"}]},
        format="json",
    )
    observacoes = _linhas(api, imp)[2]["dados"]["observacoes"]
    assert f"CPF CÔNJUGE: ***{cpf_conjuge[3:11]}-**" in observacoes
    assert cpf_conjuge not in observacoes
    _importar(api, django_capture_on_commit_callbacks, imp)
    gravadas = Cliente.objects.get(nome="Ana").observacoes
    for documento in (cpf_conjuge, cpf(940000003), cpf(940000004), "2004010123456"):
        assert documento not in gravadas


def test_imp_10_planilha_sem_cabecalho(moto, django_capture_on_commit_callbacks):
    """Médio 2, item 3: a primeira linha de dados no lugar do cabeçalho trava a importação."""
    conteudo = _csv(
        ["Maria Souza", cpf(950000001), "(85) 99876-1234"],
        [["Ana", cpf(950000002), "(85) 99876-1235"]],
    )
    api = moto.api()
    imp = _enviar(api, django_capture_on_commit_callbacks, conteudo, "s.csv", "clientes")
    problemas = _importacao(api, imp)["colunas"]["problemas"]
    assert (
        problemas[0] == "A primeira linha parece ser de dados. Inclua o cabeçalho e envie de novo."
    )
    recusa = api.post(f"{URL}{imp}/importar/", {}, format="json")
    assert (recusa.status_code, recusa.json()["codigo"]) == (422, "ajustar_colunas")


def test_aud_09_suporte_ve_colunas_de_clientes_resumidas(moto, django_capture_on_commit_callbacks):
    """Médio 2: para o suporte, cabeçalhos e nome do arquivo de clientes não trazem o texto da
    planilha."""
    imp, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    suporte = _suporte(moto, "ver")
    corpo = suporte.get(f"{URL}{imp}/").json()
    assert corpo["arquivo"] == "planilha de clientes.csv"
    cabecalhos = [lig["cabecalho"] for lig in corpo["colunas"]["ligacoes"]]
    assert cabecalhos[:3] == ["Nome", "CPF ou CNPJ", "Celular"]
    assert cabecalhos[9] == "Coluna 10"
    assert corpo["colunas"]["para_observacoes"] == ["Coluna 10"]
    lista = suporte.get(f"{URL}?tipo=clientes").json()["resultados"]
    assert "INDICOU" not in str(lista) and "indicacoes" not in str(lista)
    # O administrador vê como veio.
    assert _importacao(moto.api(), imp)["arquivo"] == "clientes-indicacoes.csv"


def test_imp_15_limpeza_tira_os_nomes_de_clientes(
    moto, relogio, django_capture_on_commit_callbacks
):
    """Médio 2: na importação de clientes que fica depois dos 30 dias, o nome do arquivo e os
    cabeçalhos saem; as ligações ficam."""
    imp, _ = _indicacoes_enviada(moto, django_capture_on_commit_callbacks)
    _importar(moto.api(), django_capture_on_commit_callbacks, imp)
    relogio.em("2026-11-06 10:00")
    services.limpar_vencidas()
    importacao = Importacao.objects.get(pk=imp)
    ligacoes = importacao.colunas or []
    assert importacao.arquivo_nome == "planilha de clientes.csv"
    assert [lig["cabecalho"] for lig in ligacoes][:2] == ["Coluna 1", "Coluna 2"]
    assert [lig["campo"] for lig in ligacoes][:3] == ["nome", "cpf_cnpj", "celular"]
    assert "INDICOU" not in str(importacao.colunas)
    assert services.limpar_vencidas() == 0  # já limpa, nada muda


def test_imp_15_desfazer_so_exclui_o_que_a_importacao_criou(
    moto, django_capture_on_commit_callbacks
):
    """Baixo 1: a exclusão vem da ação gravada na linha (`criado`) e de o cadastro ter nascido
    depois da importação; linha sem ação ou apontando para um cliente antigo não exclui."""
    antigo = clientes_services.cadastrar(
        {"tipo": "pf", "nome": "Antigo", "documento": cpf(960000001), "celular": "85988770051"}
    )
    conteudo = _csv(
        ["nome", "cpf_cnpj", "celular"],
        [[f"Novo {i}", cpf(960000010 + i), f"8598877006{i}"] for i in range(3)],
    )
    api = moto.api()
    imp = _enviar(api, django_capture_on_commit_callbacks, conteudo, "n.csv", "clientes")
    _importar(api, django_capture_on_commit_callbacks, imp)
    linhas = LinhaImportacao.objects.filter(importacao_id=imp).order_by("numero")
    assert set(linhas.values_list("acao", flat=True)) == {"criado"}
    sem_acao, para_o_antigo, normal = list(linhas)
    LinhaImportacao.objects.filter(pk=sem_acao.pk).update(acao="")
    LinhaImportacao.objects.filter(pk=para_o_antigo.pk).update(objeto_id=antigo.pk)
    _desfazer(api, django_capture_on_commit_callbacks, imp)
    assert Cliente.objects.filter(pk=antigo.pk).exists()
    assert Cliente.objects.filter(pk=int(sem_acao.objeto_id or 0)).exists()
    assert not Cliente.objects.filter(pk=int(normal.objeto_id or 0)).exists()
    assert _importacao(api, imp)["desfeita"]["sairam"] == 1


def test_cli_13_excluir_limpa_as_linhas_com_o_mesmo_cpf(moto, django_capture_on_commit_callbacks):
    """Baixo 2: a linha com erro e o mesmo CPF, que não virou cadastro, também é limpa."""
    documento = cpf(970000001)
    bia = clientes_services.cadastrar(
        {"tipo": "pf", "nome": "Bia", "documento": documento, "celular": "85988770071"}
    )
    conteudo = _csv(
        ["nome", "cpf_cnpj", "celular", "email"], [["Bia", documento, "85988770071", "bia@"]]
    )
    api = moto.api()
    imp = _enviar(api, django_capture_on_commit_callbacks, conteudo, "b.csv", "clientes")
    linha = LinhaImportacao.objects.get(importacao_id=imp, numero=2)
    assert linha.status == "com_erro" and linha.celulas and linha.objeto_id is None
    clientes_services.excluir(bia)
    linha.refresh_from_db()
    assert (linha.celulas, linha.dados_cifrados, linha.chave_documento) == ("", "", "")
