# ruff: noqa: F811 - as fixtures importadas voltam como parâmetro dos testes
"""T-531 · Hotfix: CPF, CNH e CPF do responsável legíveis no contrato.

Os montadores dos marcadores (`locacoes/contrato.py` e `vendas/contrato.py`) liam o atributo do
`CampoCifrado`, que é o cifrado (`v1:...`), e o contrato saía com ele no lugar dos números.
Agora leem o claro (`documento_claro()`, `cnh_numero_claro()`, `responsavel_cpf_claro()`), com a
mesma formatação. Contrato já gerado não muda: o texto fica como foi gravado (`LOC-15`).
"""

from apps.clientes.models import Cliente
from apps.contratos import services as contratos_services
from apps.vendas import contrato as contrato_da_venda

from .test_t015_locacoes import cenario  # noqa: F401 - fixture
from .test_t090_contratos import _contrato, _gerar, moto  # noqa: F401 - fixture
from .test_t502b_assinatura_e_vendida import _contrato as _contrato_da_venda
from .test_t502b_assinatura_e_vendida import (
    _preparada,
    modelo_de_venda,  # noqa: F401 - fixture
)

TEXTO = (
    "<p>CPF {{cliente.cpf}}</p><p>CNH {{cliente.cnh_numero}}</p>"
    "<p>Responsável {{cliente.responsavel_cpf}}</p>"
)


def test_loc_15_cli_01_contrato_da_loc_2856_com_cpf_e_cnh_legiveis(
    moto, django_capture_on_commit_callbacks
):
    lucas = Cliente.objects.get(pk=moto.clientes["Lucas"].pk)
    lucas.definir_responsavel_cpf("98765432100")
    lucas.save()
    assert lucas.cnh_numero.startswith("v1:")  # o atributo é o cifrado
    cnh = lucas.cnh_numero_claro()
    assert cnh and not cnh.startswith("v1:")
    contratos_services.publicar_modelo(
        contratos_services.criar_modelo("Com documentos", "locacao", TEXTO)
    )

    locacao = moto.confirmada()
    assert locacao["codigo"] == "LOC-2856"
    _gerar(moto, django_capture_on_commit_callbacks, locacao["id"])

    texto = _contrato(locacao["id"]).versao_texto_html
    assert "v1:" not in texto
    assert texto == (f"<p>CPF 123.456.789-09</p><p>CNH {cnh}</p><p>Responsável 987.654.321-00</p>")


def test_loc_15_contrato_ja_gerado_nao_muda(moto, django_capture_on_commit_callbacks):
    """O hotfix não regera nada: o texto e o PDF de um contrato gravado ficam como estão."""
    locacao = moto.confirmada()
    _gerar(moto, django_capture_on_commit_callbacks, locacao["id"])
    contrato = _contrato(locacao["id"])
    antes = (contrato.versao_texto_html, contrato.pdf.name, contrato.hash_pdf)
    contratos_services.publicar_modelo(
        contratos_services.criar_modelo("Com documentos", "locacao", TEXTO)
    )
    contrato.refresh_from_db()
    assert (contrato.versao_texto_html, contrato.pdf.name, contrato.hash_pdf) == antes


def test_ven_15_cli_01_contrato_da_venda_com_cpf_e_cnh_legiveis(cenario, modelo_de_venda):
    venda = _preparada(cenario)
    contrato = _contrato_da_venda(venda)
    cliente = contrato.cliente
    cpf = cliente.documento_claro()
    assert cpf and contrato.cliente.documento.startswith("v1:")
    texto = contrato.versao_texto_html
    assert "v1:" not in texto
    assert f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}" in texto

    cliente.definir_responsavel_cpf("98765432100")
    cliente.save()
    valores = contrato_da_venda.valores(venda)
    assert not any(v.startswith("v1:") for v in valores.values())
    assert valores["cliente.cnh_numero"] == cliente.cnh_numero_claro()
    assert valores["cliente.responsavel_cpf"] == "987.654.321-00"
