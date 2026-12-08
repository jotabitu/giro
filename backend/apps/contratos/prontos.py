"""Modelos prontos (passo 9 da implantação e "Novo modelo") e o texto padrão do aditivo.

Todos usam só marcadores da lista e trazem a cláusula de multa e juros (`FIN-03`); no de compra e
venda (o texto do dono, T-532), ela entra logo depois da forma de pagamento (ponto 5, #839).

Estrutura (T-530 e T-532, layout da referência do dono), só com as tags da lista branca
(`sanitizacao.TAGS`), sem atributos além de `colspan`; o `pdf.py` dá o desenho:

- `h1` com o título e a abertura num `<p><em>` (o PDF a mostra em cinza, sem itálico);
- cada parte num bloco: `thead` com uma célula (`colspan="2"`, o rótulo), a linha do nome
  (`colspan="2"`) e as linhas de rótulo (`th`) e valor;
- o veículo e o período, e o quadro-resumo de valores, em tabelas de rótulo (`th`) e valor;
- "Vencimentos" com a tabela montada pelo sistema (`{{locacao.parcelas}}`);
- "Cláusulas" com cada cláusula num `h3` numerado ("Cláusula 1 · Objeto");
- a cidade e a data, um `hr` e a tabela das assinaturas, que o PDF desenha como linhas.

Os modelos que as empresas já salvaram são versionados (`LOC-15`) e não mudam com estes textos.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModeloPronto:
    chave: str
    nome: str
    texto: str
    finalidade: str = "locacao"


_PERIODO = {
    "diaria": ("diária", "por dia"),
    "semanal": ("semanal", "por semana"),
    "mensal": ("mensal", "por mês"),
}
_VEICULO = {"moto": ("moto", "a motocicleta"), "carro": ("carro", "o automóvel")}


def _partes(rotulo_empresa: str, rotulo_cliente: str) -> str:
    """As partes da locação em dois blocos, como os de VENDEDOR e COMPRADOR da referência do dono
    (T-532), com os mesmos dados de antes."""
    return (
        f'<table><thead><tr><th colspan="2">{rotulo_empresa}</th></tr></thead><tbody>\n'
        '<tr><td colspan="2"><strong>{{empresa.razao_social}}</strong></td></tr>\n'
        "<tr><th>CNPJ</th><td>{{empresa.cnpj}}</td></tr>\n"
        "<tr><th>Endereço</th><td>{{empresa.endereco}}</td></tr>\n"
        "<tr><th>Filial</th><td>{{filial.nome}}, {{filial.endereco}}</td></tr>\n"
        "<tr><th>Telefone</th><td>{{filial.telefone}}</td></tr>\n"
        "</tbody></table>\n"
        f'<table><thead><tr><th colspan="2">{rotulo_cliente}</th></tr></thead><tbody>\n'
        '<tr><td colspan="2"><strong>{{cliente.nome}}</strong></td></tr>\n'
        "<tr><th>CPF ou CNPJ</th><td>{{cliente.cpf}}</td></tr>\n"
        "<tr><th>Nascimento</th><td>{{cliente.nascimento}}</td></tr>\n"
        "<tr><th>Endereço</th><td>{{cliente.endereco}}</td></tr>\n"
        "<tr><th>Contato</th><td>{{cliente.celular}} · {{cliente.email}}</td></tr>\n"
        "<tr><th>CNH</th><td>{{cliente.cnh_numero}}, categoria {{cliente.cnh_categoria}}, "
        "válida até {{cliente.cnh_validade}}</td></tr>\n"
        "</tbody></table>"
    )


def _assinaturas(rotulo_empresa: str, rotulo_cliente: str) -> str:
    return (
        "<p>{{contrato.cidade_assinatura}}, {{contrato.data}}.</p>\n<hr>\n"
        f"<table><tbody><tr><td><strong>{{{{empresa.razao_social}}}}</strong><br>"
        f"{rotulo_empresa}</td><td><strong>{{{{cliente.nome}}}}</strong><br>"
        f"{rotulo_cliente}</td></tr></tbody></table>\n"
    )


_VEICULO_E_PERIODO = """<h2>Veículo e período</h2>
<table><tbody>
<tr><th>Veículo</th><td>{{veiculo.marca}} {{veiculo.modelo}}, ano {{veiculo.ano}}, \
cor {{veiculo.cor}}</td></tr>
<tr><th>Placa</th><td>{{veiculo.placa}}</td></tr>
<tr><th>Chassi</th><td>{{veiculo.chassi}}</td></tr>
<tr><th>Renavam</th><td>{{veiculo.renavam}}</td></tr>
<tr><th>Km na saída</th><td>{{veiculo.km_saida}} km</td></tr>
<tr><th>Locação</th><td>{{locacao.codigo}}</td></tr>
<tr><th>Retirada</th><td>{{locacao.inicio}}</td></tr>
<tr><th>Devolução prevista</th><td>{{locacao.fim_previsto}}</td></tr>
"""

_ATRASO_NO_PAGAMENTO = """<p>A parcela paga depois do vencimento tem multa de \
{{cobranca.multa_atraso_pct}} e juros de {{cobranca.juros_mes_pct}} ao mês, calculados por dia \
de atraso.</p>"""


def _texto(periodo: str, veiculo: str) -> str:
    nome_periodo, por = _PERIODO[periodo]
    _, artigo = _VEICULO[veiculo]
    return (
        f"<h1>Contrato de locação {nome_periodo}</h1>\n"
        "<p><em>As partes abaixo firmam este contrato de locação de veículo por prazo determinado, "
        "nas condições a seguir.</em></p>\n"
        + _partes("Locadora", "Locatário")
        + "\n"
        + _VEICULO_E_PERIODO
        + "<tr><th>Tolerância na devolução</th><td>{{locacao.tolerancia_atraso}}</td></tr>\n"
        "</tbody></table>\n"
        "<h2>Valores</h2>\n<table><tbody>\n"
        f"<tr><th>Aluguel</th><td>{{{{locacao.valor}}}} {por}, plano {{{{locacao.plano}}}}"
        "</td></tr>\n"
        "<tr><th>Forma de pagamento</th><td>{{locacao.forma_pagamento}}</td></tr>\n"
        "<tr><th>Caução</th><td>{{locacao.caucao}}, paga na retirada</td></tr>\n"
        "<tr><th>Extras</th><td>{{locacao.extras}}</td></tr>\n"
        "<tr><th>Diária de atraso</th><td>{{locacao.diaria_atraso}}</td></tr>\n"
        "<tr><th>Atraso no pagamento</th><td>multa de {{cobranca.multa_atraso_pct}} e juros "
        "de {{cobranca.juros_mes_pct}} ao mês</td></tr>\n"
        "</tbody></table>\n<h2>Vencimentos</h2>\n{{locacao.parcelas}}\n"
        "<h2>Cláusulas</h2>\n"
        "<h3>Cláusula 1 · Objeto</h3>\n"
        f"<p>A locadora aluga ao locatário {artigo} {{{{veiculo.marca}}}} {{{{veiculo.modelo}}}}, "
        "placa {{veiculo.placa}}, com {{veiculo.km_saida}} km na saída, conforme a vistoria de "
        "saída, que faz parte deste contrato.</p>\n"
        "<h3>Cláusula 2 · Prazo</h3>\n"
        "<p>A locação {{locacao.codigo}} começa em {{locacao.inicio}} e a devolução está "
        "prevista para {{locacao.fim_previsto}}. Há uma tolerância de "
        "{{locacao.tolerancia_atraso}} na devolução. Depois dela, cada dia a mais custa "
        "{{locacao.diaria_atraso}}.</p>\n"
        "<h3>Cláusula 3 · Preço e pagamento</h3>\n"
        f"<p>O locatário paga {{{{locacao.valor}}}} {por}, no plano {{{{locacao.plano}}}}, por "
        "{{locacao.forma_pagamento}}. Extras: {{locacao.extras}}.</p>\n"
        "<p>A caução de {{locacao.caucao}} é paga na retirada e devolvida no acerto da "
        "devolução, descontado o que for devido.</p>\n"
        "<h3>Cláusula 4 · Atraso no pagamento</h3>\n" + _ATRASO_NO_PAGAMENTO + "\n"
        "<h3>Cláusula 5 · Uso do veículo</h3>\n"
        "<p>O locatário usa o veículo com cuidado, só ele dirige e responde pelas multas de "
        "trânsito e pelos danos do período da locação.</p>\n"
        + _assinaturas("Locadora", "Locatário")
    )


PRONTOS: tuple[ModeloPronto, ...] = tuple(
    ModeloPronto(
        f"locacao_{periodo}_{veiculo}",
        f"Locação {_PERIODO[periodo][0]} de {_VEICULO[veiculo][0]}",
        _texto(periodo, veiculo),
    )
    for veiculo in _VEICULO
    for periodo in _PERIODO
)

# LOC-16 (T-420, ADR 0037): o modelo da locação com intenção de compra, um só para moto e carro.
# Traz o prazo, as parcelas, a caução e o abatimento, a transferência na quitação sem valor
# extra, a perda do que foi pago no encerramento antes do fim e os custos com a locadora.
TEXTO_COMPRA = (
    "<h1>Contrato de locação com intenção de compra</h1>\n"
    "<p><em>As partes abaixo firmam este contrato de locação de veículo com intenção de compra, "
    "por prazo fixo, nas condições a seguir.</em></p>\n"
    + _partes("Locadora", "Locatário")
    + "\n"
    + _VEICULO_E_PERIODO
    + "<tr><th>Plano de compra</th><td>{{compra.plano}}</td></tr>\n"
    "</tbody></table>\n"
    "<h2>Valores</h2>\n<table><tbody>\n"
    "<tr><th>Prazo</th><td>{{compra.prazo}}</td></tr>\n"
    "<tr><th>Parcelas</th><td>{{compra.parcelas}} parcelas antecipadas de "
    "{{compra.valor_parcela}}</td></tr>\n"
    "<tr><th>Última parcela</th><td>{{compra.ultima_parcela}}, com a caução abatida</td></tr>\n"
    "<tr><th>Forma de pagamento</th><td>{{locacao.forma_pagamento}}</td></tr>\n"
    "<tr><th>Caução</th><td>{{locacao.caucao}}, paga na retirada</td></tr>\n"
    "<tr><th>Atraso no pagamento</th><td>multa de {{cobranca.multa_atraso_pct}} e juros de "
    "{{cobranca.juros_mes_pct}} ao mês</td></tr>\n"
    "</tbody></table>\n<h2>Vencimentos</h2>\n{{locacao.parcelas}}\n"
    "<h2>Cláusulas</h2>\n"
    "<h3>Cláusula 1 · Objeto</h3>\n"
    "<p>A locadora aluga ao locatário o veículo {{veiculo.marca}} {{veiculo.modelo}}, placa "
    "{{veiculo.placa}}, com {{veiculo.km_saida}} km na saída, conforme a vistoria de saída, que "
    "faz parte deste contrato, no plano {{compra.plano}}.</p>\n"
    "<h3>Cláusula 2 · Prazo e parcelas</h3>\n"
    "<p>A locação {{locacao.codigo}} começa em {{locacao.inicio}} e dura {{compra.prazo}}, até "
    "{{locacao.fim_previsto}}. O locatário paga {{compra.parcelas}} parcelas antecipadas de "
    "{{compra.valor_parcela}}, por {{locacao.forma_pagamento}}, nos vencimentos acima. O prazo "
    "é fixo: este contrato não se renova e o veículo não se troca.</p>\n"
    "<h3>Cláusula 3 · Caução</h3>\n"
    "<p>A caução de {{locacao.caucao}} é paga na retirada e abatida na última parcela, que fica "
    "em {{compra.ultima_parcela}}. Se a caução for maior que a parcela, a diferença volta ao "
    "locatário na quitação.</p>\n"
    "<h3>Cláusula 4 · Quitação e transferência</h3>\n"
    "<p>Pagas todas as parcelas e sem outra conta da locação em aberto, a locação fica quitada "
    "e o veículo passa ao locatário, sem nenhum valor extra. A locadora faz a transferência no "
    "Detran.</p>\n"
    "<h3>Cláusula 5 · Encerramento antes do fim</h3>\n"
    "<p>Se a locação for encerrada antes da quitação, a pedido do locatário ou pela locadora "
    "por atraso no pagamento, o que foi pago fica como aluguel do período usado, sem crédito, "
    "sem devolução de parcela e sem multa de encerramento. O veículo volta com a vistoria de "
    "devolução; as parcelas vencidas e não pagas entram no acerto, e a caução cobre o acerto. "
    "Se o veículo não voltar no dia do encerramento, cada dia a mais custa "
    "{{locacao.diaria_atraso}}.</p>\n"
    "<h3>Cláusula 6 · Atraso no pagamento</h3>\n" + _ATRASO_NO_PAGAMENTO + "\n"
    "<h3>Cláusula 7 · Custos durante o contrato</h3>\n"
    "<p>Até a quitação, o veículo é da locadora, que paga o IPVA, o seguro, os documentos e a "
    "manutenção. O locatário usa o veículo com cuidado, só ele dirige e responde pelas multas "
    "de trânsito e pelos danos do período.</p>\n" + _assinaturas("Locadora", "Locatário")
)
PRONTOS = (
    *PRONTOS,
    ModeloPronto(
        "locacao_compra", "Locação com intenção de compra", TEXTO_COMPRA, "locacao_compra"
    ),
)

# VEN-15 (T-532): o contrato de compra e venda do dono, com o texto das 8 cláusulas igual ao da
# referência dele (transcrita sem dados pessoais). O pronto vira um modelo em rascunho na empresa
# e nunca se publica sozinho. Os pontos que a referência deixava para preencher seguem o padrão
# do Produto até a decisão do dono: a garantia conta 90 dias da entrega ou o km da geração +
# 3.000; a transferência é uma frase fixa, sem valor; as testemunhas são linhas em branco; sem
# RG (CLI-11). O desenho (cabeçalho, blocos, faixa da garantia e assinaturas) é o do `pdf.py`,
# variante `venda`: os blocos são as tabelas com `thead` de uma célula, a tabela com duas no
# `thead` é a do preço (sem caixa), o parágrafo logo depois da lista é a faixa da garantia.
TEXTO_COMPRA_E_VENDA = (
    "<h1>Contrato de Compra e Venda</h1>\n"
    "<p><em>As partes acima referidas e qualificadas resolvem entabular a presente compra e venda "
    "na forma e termos a seguir expostos:</em></p>\n"
    '<table><thead><tr><th colspan="2">Vendedor</th></tr></thead><tbody>\n'
    '<tr><td colspan="2"><strong>{{empresa.razao_social}}</strong></td></tr>\n'
    "<tr><th>Qualificação</th><td>Pessoa jurídica de direito privado</td></tr>\n"
    "<tr><th>CNPJ</th><td>{{empresa.cnpj}}</td></tr>\n"
    "<tr><th>Sede</th><td>{{empresa.endereco}}</td></tr>\n"
    "<tr><th>Telefone</th><td>{{filial.telefone}}</td></tr>\n"
    "</tbody></table>\n"
    '<table><thead><tr><th colspan="2">Comprador</th></tr></thead><tbody>\n'
    '<tr><td colspan="2"><strong>{{cliente.nome}}</strong></td></tr>\n'
    "<tr><th>RG/IE n.</th><td>—</td></tr>\n"  # decisão do dono (#834, ponto 4): sem campo
    "<tr><th>CPF/CNPJ n.</th><td>{{cliente.cpf}}</td></tr>\n"
    "<tr><th>Endereço</th><td>{{cliente.endereco}}, CEP {{cliente.cep}}</td></tr>\n"
    "<tr><th>E-mail</th><td>{{cliente.email}}</td></tr>\n"
    "<tr><th>Telefone</th><td>{{cliente.celular}}</td></tr>\n"
    "</tbody></table>\n"
    "<h3>Cláusula Primeira — Do Objeto</h3>\n"
    "<table><tbody>\n"
    "<tr><th>Marca / Modelo</th><td><strong>{{veiculo.marca}}</strong> · {{veiculo.modelo}}"
    "</td></tr>\n"
    "<tr><th>Cor / Combustível</th><td>{{veiculo.cor}} · {{veiculo.combustivel}}</td></tr>\n"
    "<tr><th>Ano Fab/Mod</th><td>{{veiculo.ano}}</td></tr>\n"
    "<tr><th>Chassi</th><td>{{veiculo.chassi}}</td></tr>\n"
    "<tr><th>Placa</th><td>{{veiculo.placa}}</td></tr>\n"
    "<tr><th>Renavam</th><td>{{veiculo.renavam}}</td></tr>\n"
    "<tr><th>KM</th><td>{{venda.km_veiculo}}</td></tr>\n"
    "</tbody></table>\n"
    "<h3>Cláusula Segunda — Do Preço e Forma de Pagamento</h3>\n"
    "<table><thead><tr><th>Descrição</th><th>Valor</th></tr></thead><tbody>\n"
    "<tr><td>Valor do veículo</td><td>{{venda.preco_tabela}}</td></tr>\n"
    "<tr><td>Valor do desconto</td><td>{{venda.desconto}}</td></tr>\n"
    "<tr><td><strong>Valor da venda</strong></td><td><strong>{{venda.preco_final}}</strong>"
    "</td></tr>\n"
    "</tbody></table>\n"
    "<p><strong>Forma de pagamento:</strong> O pagamento se dará da seguinte forma: "
    "{{venda.forma_pagamento}}.</p>\n" + _ATRASO_NO_PAGAMENTO + "\n"
    # FIN-03 (ponto T-532 · 5, #839): a mesma frase dos prontos de locação; a venda parcelada
    # cobra multa e juros. O resto é o texto da referência do dono.
    "<h3>Cláusula Terceira — Da Vistoria e Avaliação do Veículo</h3>\n"
    "<p>O COMPRADOR declara ter vistoriado e avaliado o estado em que se encontra o veículo ora "
    "negociado, estando o mesmo em perfeitas condições de funcionamento e estado de "
    "conservação.</p>\n"
    "<h3>Cláusula Quarta — Da Responsabilidade Civil e Criminal</h3>\n"
    "<p>A partir desta data {{contrato.data_extenso}}, o COMPRADOR se responsabiliza por "
    "quaisquer danos, seja no âmbito civil ou penal, decorrente da utilização do veículo ora "
    "adquirido, inclusive multas e pontuações na CNH decorrentes de tais infrações, sejam elas "
    "de âmbito Municipal, Estadual e ou Federal, bem como, fica responsável também, nos mesmos "
    "termos acima, até a presente data e hora, por eventual veículo dado na compra do objeto do "
    "presente, respondendo ainda o comprador, pela evicção e eventuais vícios redibitórios do "
    "mesmo.</p>\n"
    "<h3>Cláusula Quinta — Da Garantia</h3>\n"
    "<p>Para os veículos usados a VENDEDORA fornece a garantia pelo tempo exigido por lei de 90 "
    "(Noventa) dias ou 3.000 (Três Mil) quilômetros (O QUE OCORRER PRIMEIRO), e somente para os "
    "componentes internos de motor e caixa de câmbio.</p>\n"
    "<p>COMPONENTES COBERTOS PELA GARANTIA:</p>\n"
    "<ul>\n"
    "<li>MOTOR DA MOTO: Cilindro, pistão, anéis, pino; Biela, virabrequim, rolamentos do "
    "virabrequim; Bloco e cabeçote; Válvulas, comando de válvulas, corrente de comando, "
    "tensionador; Bomba de óleo; Vira e junta do cabeçote.</li>\n"
    "<li>CAIXA DE MARCHA: Engrenagens da caixa (1ª a 6ª); Eixo primário e secundário; Tambor "
    "seletor e garfos; Eixo seletor de marchas; Rolamentos internos da caixa.</li>\n"
    "</ul>\n"
    "<p><strong>Garantia específica desta venda:</strong> 90 dias a contar da entrega do veículo "
    "ou até {{venda.garantia_km}} km, o que vier primeiro.</p>\n"
    "<h3>Cláusula Sexta — Da Transferência do Bem</h3>\n"
    "<p>A transferência do bem objeto do presente instrumento para o nome do comprador ou de "
    "alguém por ele determinado, só se dará após a total quitação do bem descrito na cláusula "
    "primeira deste.</p>\n"
    "<p>A transferência no Detran e as taxas ficam a cargo do COMPRADOR.</p>\n"
    "<h3>Cláusula Sétima — Cláusula Resolutiva</h3>\n"
    "<p>As partes VENDEDOR(A) e COMPRADOR(A), estabelecem desde já, que no caso de não "
    "cumprimento do presente, quanto aos pagamentos devidos pelo COMPRADOR ao VENDEDOR, na forma "
    "e prazos estabelecidos no bojo deste instrumento particular de contrato, permitirá ao "
    "VENDEDOR, como melhor lhe aprouver, pedir a resolução do contrato ou, se preferir, exigir o "
    "cumprimento do mesmo, independentemente de notificação ou interpelação, nos termos do que "
    "reza o artigo 475 do Código Civil.</p>\n"
    "<h3>Cláusula Oitava — Foro de Eleição</h3>\n"
    "<p>Para dirimir quaisquer dúvidas decorrentes do presente, as partes estabelecem desde já, "
    "com exclusividade, o foro da Comarca de {{contrato.cidade_assinatura}}.</p>\n"
    "<p>E, para que produza seus legais efeitos, firmo o presente termo, na presença de 2 (duas) "
    "testemunhas.</p>\n"
    "<p>{{contrato.cidade_assinatura}}, {{contrato.data_extenso}}.</p>\n"
    "<hr>\n"
    "<table><tbody>\n"
    "<tr><td><strong>{{empresa.razao_social}}</strong><br>CNPJ: {{empresa.cnpj}} · Vendedor</td>"
    "<td><strong>{{cliente.nome}}</strong><br>CPF: {{cliente.cpf}} · Comprador</td></tr>\n"
    "<tr><td><strong>Testemunha 1</strong><br>RG/CPF</td>"
    "<td><strong>Testemunha 2</strong><br>RG/CPF</td></tr>\n"
    "</tbody></table>\n"
)
PRONTOS = (
    *PRONTOS,
    ModeloPronto("compra_venda", "Compra e venda", TEXTO_COMPRA_E_VENDA, "venda"),
)
POR_CHAVE = {pronto.chave: pronto for pronto in PRONTOS}

# LOC-08: o aditivo da renovação não tem modelo da locadora; usa este texto do sistema.
TEXTO_ADITIVO = (
    "<h1>Aditivo de renovação</h1>\n"
    "<p>Aditivo ao contrato da locação {{locacao.codigo}}, entre {{empresa.razao_social}}, CNPJ "
    "{{empresa.cnpj}}, e {{cliente.nome}}, CPF ou CNPJ {{cliente.cpf}}.</p>\n"
    "<h2>Renovação</h2>\n<table><tbody>\n"
    "<tr><th>Veículo</th><td>{{veiculo.marca}} {{veiculo.modelo}}, placa {{veiculo.placa}}"
    "</td></tr>\n"
    "<tr><th>Devolução prevista</th><td>{{locacao.fim_previsto}}</td></tr>\n"
    "<tr><th>Valor por período</th><td>{{locacao.valor}}</td></tr>\n"
    "</tbody></table>\n<h2>Vencimentos</h2>\n{{locacao.parcelas}}\n"
    "<p>A locação do veículo {{veiculo.marca}} {{veiculo.modelo}}, placa {{veiculo.placa}}, fica "
    "renovada. A devolução passa a ser prevista para {{locacao.fim_previsto}}, com "
    "{{locacao.valor}} por período.</p>\n"
    "<p>As demais cláusulas do contrato continuam valendo.</p>\n"
    + _assinaturas("Locadora", "Locatário")
)
