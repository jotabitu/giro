# ruff: noqa: F811 - as fixtures importadas voltam como parâmetro dos testes
"""T-532 · Contrato de compra e venda igual à referência do dono, e o layout dela na locação.

O pronto `compra_venda` traz as 8 cláusulas com o texto do dono e os pontos decididos por ele em
07 dez 2026 (#834, opção A nos quatro): garantia de 90 dias da entrega ou até o km da geração +
3.000; transferência e taxas a cargo do comprador; as 2 testemunhas em linhas em branco; RG/IE
com "—" fixo. Marcadores novos só com dado que já existe. O layout da referência (cabeçalho com
iniciais ou logo e "Data do contrato", blocos, faixa da garantia, assinaturas e rodapé com a
empresa) vale para a venda e para a locação; os modelos salvos não mudam (`LOC-15`).
"""

from datetime import date

import pytest

from apps.contratos import marcadores, pdf, prontos, sanitizacao
from apps.contratos.models import ModeloContrato
from apps.locacoes import contrato as contrato_da_locacao
from apps.vendas import contrato as contrato_da_venda

from .test_t015_locacoes import cenario  # noqa: F401 - fixture
from .test_t090_contratos import _contrato, _gerar, moto  # noqa: F401 - fixture
from .test_t502b_assinatura_e_vendida import _contrato as _contrato_da_venda
from .test_t502b_assinatura_e_vendida import (
    _preparada,
    modelo_de_venda,  # noqa: F401 - fixture
)
from .test_t530_design_do_contrato import _Espiao

CLAUSULAS = (
    "Cláusula Primeira — Do Objeto",
    "Cláusula Segunda — Do Preço e Forma de Pagamento",
    "Cláusula Terceira — Da Vistoria e Avaliação do Veículo",
    "Cláusula Quarta — Da Responsabilidade Civil e Criminal",
    "Cláusula Quinta — Da Garantia",
    "Cláusula Sexta — Da Transferência do Bem",
    "Cláusula Sétima — Cláusula Resolutiva",
    "Cláusula Oitava — Foro de Eleição",
)


def test_ven_15_pronto_compra_venda_com_as_8_clausulas_e_as_decisoes_do_dono():
    texto = prontos.POR_CHAVE["compra_venda"].texto
    assert prontos.POR_CHAVE["compra_venda"].finalidade == "venda"
    assert [t for t in CLAUSULAS if f"<h3>{t}</h3>" in texto] == list(CLAUSULAS)
    for trecho in (
        "<h1>Contrato de Compra e Venda</h1>",
        "As partes acima referidas e qualificadas resolvem entabular a presente compra e venda",
        "O COMPRADOR declara ter vistoriado e avaliado o estado em que se encontra o veículo",
        "A partir desta data {{contrato.data_extenso}}, o COMPRADOR se responsabiliza",
        "garantia pelo tempo exigido por lei de 90 (Noventa) dias ou 3.000 (Três Mil) quilômetros",
        "COMPONENTES COBERTOS PELA GARANTIA:",
        "Rolamentos internos da caixa.",
        # Decisões do dono (#834): garantia da entrega, transferência, testemunhas e RG/IE.
        "<strong>Garantia específica desta venda:</strong> 90 dias a contar da entrega do veículo "
        "ou até {{venda.garantia_km}} km, o que vier primeiro.",
        "<p>A transferência no Detran e as taxas ficam a cargo do COMPRADOR.</p>",
        "na presença de 2 (duas) testemunhas.",
        "<strong>Testemunha 1</strong><br>RG/CPF",
        "<strong>Testemunha 2</strong><br>RG/CPF",
        "<tr><th>RG/IE n.</th><td>—</td></tr>",
        "nos termos do que reza o artigo 475 do Código Civil.",
        "o foro da Comarca de {{contrato.cidade_assinatura}}.",
    ):
        assert trecho in texto, trecho
    assert "____" not in texto and "garantia_ate" not in texto
    assert sanitizacao.limpar(texto) == texto  # S-09: só tags e atributos da lista branca
    assert set(marcadores.conferir(texto, "venda")) >= {
        "venda.km_veiculo",
        "venda.forma_pagamento",
        "venda.garantia_km",
        "veiculo.combustivel",
        "cliente.cep",
        "contrato.data_extenso",
    }


def test_ven_15_marcadores_novos_so_com_dado_que_existe():
    """Os da venda (`venda.km_veiculo`, `venda.forma_pagamento`, `venda.garantia_km`) só valem
    no modelo de venda; os comuns valem na locação também."""
    assert {"venda.km_veiculo", "venda.forma_pagamento", "venda.garantia_km"} <= (
        marcadores.CHAVES_VENDA - marcadores.CHAVES
    )
    assert {"filial.email", "cliente.cep", "veiculo.combustivel", "contrato.data_extenso"} <= (
        marcadores.CHAVES
    )
    with pytest.raises(marcadores.MarcadorInvalido):
        marcadores.conferir("<p>{{venda.garantia_km}}</p>", "locacao")
    assert contrato_da_locacao.data_por_extenso(date(2026, 10, 7)) == ("07 de outubro de 2026")


def test_ven_15_valores_da_venda_para_o_pronto_do_dono(cenario, modelo_de_venda, relogio):
    venda = _preparada(cenario)
    veiculo = venda.veiculo
    valores = contrato_da_venda.valores(venda)
    km = f"{veiculo.km_atual:,}".replace(",", ".")
    assert valores["venda.km_veiculo"] == km
    assert valores["venda.garantia_km"] == f"{veiculo.km_atual + 3000:,}".replace(",", ".")
    # VEN-15 (T-544): sem juros, sem a parte dos juros, com o total a prazo.
    assert valores["venda.forma_pagamento"] == (
        "entrada de R$ 5.000,00 e 12 parcelas mensais de R$ 1.339,00, a primeira um mês depois "
        "da conclusão da venda, total a prazo de R$ 21.068,00"
    )
    assert valores["contrato.data_extenso"] == "07 de outubro de 2026"
    assert valores["filial.email"] == venda.filial.email
    assert not any(v.startswith("v1:") for v in valores.values())  # T-531

    # O contrato gravado leva o km da geração (LOC-15): o km que sobe depois não muda o texto.
    texto = _contrato_da_venda(venda).versao_texto_html
    assert f"ou até {valores['venda.garantia_km']} km, o que vier primeiro." in texto
    veiculo.km_atual += 500
    veiculo.save(update_fields=["km_atual"])
    assert _contrato_da_venda(venda).versao_texto_html == texto


def test_ven_15_a_vista_com_o_valor_da_venda(cenario, modelo_de_venda):
    venda = _preparada(cenario)
    venda.forma = "a_vista"
    assert contrato_da_venda._forma_pagamento(venda, None) == (  # type: ignore[arg-type]
        f"à vista ({contrato_da_venda.formatar_reais(venda.preco_final_centavos)})"
    )


def test_ven_15_pdf_da_venda_no_layout_da_referencia(
    cenario, modelo_de_venda, django_capture_on_commit_callbacks, monkeypatch
):
    espiao = _Espiao(monkeypatch)
    with django_capture_on_commit_callbacks(execute=True):
        venda = _preparada(cenario)
    contrato = _contrato_da_venda(venda)
    assert contrato.pdf.open().read().startswith(b"%PDF-")
    # A proposta (VEN-13) também é PDF; o do contrato é o que tem a variante da referência.
    (html,) = [h for h in espiao.htmls if '<body class="contrato referencia">' in h]
    assert '<body class="contrato referencia">' in html
    assert "<span>Data do contrato</span>" in html
    assert venda.codigo not in html.split("<main>")[0]  # igual à referência: sem o código
    assert "CNPJ: " in html and "Tel: " in html
    assert "table:has(thead th + th):not(:has(thead th + th + th))" in html
    assert "Garantia específica desta venda" in html


def test_loc_15_locacao_no_layout_da_referencia_com_os_textos_dela(
    moto, django_capture_on_commit_callbacks, monkeypatch
):
    """O dono decidiu que o layout vale para a locação: o pronto mantém as cláusulas, com as
    partes em blocos; o PDF ganha o cabeçalho da referência e o código da locação."""
    texto = prontos.POR_CHAVE["locacao_semanal_moto"].texto
    for trecho in (
        '<th colspan="2">Locadora</th>',
        '<th colspan="2">Locatário</th>',
        "<h3>Cláusula 1 · Objeto</h3>",
        "multa de {{cobranca.multa_atraso_pct}} e juros",
    ):
        assert trecho in texto, trecho
    espiao = _Espiao(monkeypatch)
    locacao = moto.confirmada()
    _gerar(moto, django_capture_on_commit_callbacks, locacao["id"])
    (html,) = espiao.htmls
    assert '<body class="contrato referencia">' in html
    assert '<span class="mono">LOC-2856</span>' in html
    # O modelo salvo da empresa não mudou (LOC-15): o texto é o da versão dele.
    assert _contrato(locacao["id"]).versao_texto_html == "<p>Lucas Ferreira</p>"
    assert ModeloContrato.objects.get(pk=moto.modelo.pk).texto == "<p>{{cliente.nome}}</p>"


def test_imp_marca_iniciais_e_faixa_so_com_preenchimento_e_borda():
    """White label: a cor da marca preenche as iniciais (texto na cor calculada) e a borda da
    faixa da garantia; nunca é cor de texto."""
    marca = pdf.Marca(nome="Moto Rápida", cor="#C8F04A")
    cabecalho = pdf.Cabecalho(
        codigo="07/10/2026", rotulo="Data do contrato", variante="referencia", iniciais="MR"
    )
    html = pdf.documento("<ul><li>x</li></ul><p>faixa</p>", marca, cabecalho=cabecalho)
    assert '<span class="iniciais">MR</span>' in html
    assert "background: #C8F04A; color: #111114;" in html
    assert "border-left: 3pt solid #C8F04A;" in html
    assert "color: #C8F04A" not in html
    com_logo = pdf.documento(
        "<p>x</p>", pdf.Marca(nome="M", logo_svg=b"<svg/>"), cabecalho=cabecalho
    )
    assert f'<img src="{pdf.URL_DO_LOGO}"' in com_logo and 'class="iniciais"' not in com_logo


def test_s_09_rodape_da_referencia_escapado():
    html = pdf.documento(
        "<p>x</p>",
        pdf.Marca(nome="M"),
        cabecalho=pdf.Cabecalho(
            codigo="07/10/2026",
            variante="referencia",
            rodape='MOTO | (85) 3333-1200 | a@b.com"; } body { x: "',
            linhas_da_marca=("<b>CNPJ</b>",),
        ),
    )
    assert 'content: "MOTO | (85) 3333-1200 | a@b.com  body  x ";' in html
    assert "<b>CNPJ</b>" not in html


def test_ven_15_empresa_sem_dados_fiscais_assina_com_o_nome(cenario, modelo_de_venda):
    """Sem razão social, a assinatura e o bloco do vendedor levam o nome de exibição; sem CNPJ
    da empresa, o da filial (o mesmo do cabeçalho do PDF). Pedido do Design System no #838."""
    from django.db import connection

    from comum.empresa import nome_da_empresa

    assert not getattr(connection.tenant, "razao_social", "")  # a empresa do cenário
    venda = _preparada(cenario)
    valores = contrato_da_venda.valores(venda)
    assert valores["empresa.razao_social"] == nome_da_empresa()
    assert valores["empresa.cnpj"] == contrato_da_locacao._cpf_ou_cnpj(venda.filial.cnpj)
    texto = _contrato_da_venda(venda).versao_texto_html
    assert f"<strong>{nome_da_empresa()}</strong><br>CNPJ: {valores['empresa.cnpj']}" in texto


def test_fin_03_pronto_compra_venda_tem_multa_e_juros(cenario, modelo_de_venda):
    """Ponto T-532 · 5 (#839): a frase de multa e juros dos prontos de locação entra na Cláusula
    Segunda, logo depois da forma de pagamento; a venda parcelada cobra multa e juros."""
    texto = prontos.POR_CHAVE["compra_venda"].texto
    assert marcadores.tem_clausula_juros(texto)
    forma = texto.index("{{venda.forma_pagamento}}.</p>")
    assert forma < texto.index(prontos._ATRASO_NO_PAGAMENTO) < texto.index("Cláusula Terceira")
    contrato = _contrato_da_venda(_preparada(cenario))
    assert contrato.clausula_juros is True
    assert "multa de 2,00% e juros de 1,00% ao mês, calculados por dia" in (
        contrato.versao_texto_html.replace("\n", " ")
    )
