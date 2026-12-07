"""Modelos prontos (passo 9 da implantação e "Novo modelo") e o texto padrão do aditivo.

Todos usam só marcadores da lista e já trazem a cláusula de multa e juros (`FIN-03`).

Estrutura (T-530, `docs/telas/html/Contrato-Documento.dc.html`), só com as tags da lista branca
(`sanitizacao.TAGS`), sem atributos; o `pdf.py` dá o desenho:

- `h1` com o título e a abertura num `<p><em>` (o PDF a mostra em cinza, sem itálico);
- as partes numa tabela de duas colunas (`thead` com "Locadora" e "Locatário");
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

_PARTES = """<table><thead><tr><th>{rotulo_empresa}</th><th>{rotulo_cliente}</th></tr></thead>
<tbody><tr><td><strong>{{{{empresa.razao_social}}}}</strong><br>CNPJ {{{{empresa.cnpj}}}}<br>\
{{{{empresa.endereco}}}}, {{{{empresa.cidade}}}}<br>\
{{{{filial.nome}}}}, {{{{filial.endereco}}}}<br>Telefone {{{{filial.telefone}}}}</td>
<td><strong>{{{{cliente.nome}}}}</strong><br>CPF ou CNPJ {{{{cliente.cpf}}}}<br>\
{cliente_extra}{{{{cliente.endereco}}}}<br>\
{{{{cliente.celular}}}} · {{{{cliente.email}}}}{cnh}</td>\
</tr></tbody></table>"""
_CNH = (
    "<br>CNH {{cliente.cnh_numero}}, categoria {{cliente.cnh_categoria}}, válida até "
    "{{cliente.cnh_validade}}"
)


def _partes(rotulo_empresa: str, rotulo_cliente: str, *, locacao: bool = True) -> str:
    return _PARTES.format(
        rotulo_empresa=rotulo_empresa,
        rotulo_cliente=rotulo_cliente,
        cliente_extra="Nascido em {{cliente.nascimento}}<br>" if locacao else "",
        cnh=_CNH if locacao else "",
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

# VEN-15 (T-502, fase 1b; ADR 0042, item 6): RASCUNHO do backend, só com os marcadores e as
# cláusulas mínimas. O texto é do dono do produto com o advogado; o pronto vira um modelo em
# rascunho na empresa e nunca se publica sozinho.
TEXTO_COMPRA_E_VENDA = (
    "<h1>Contrato de compra e venda de veículo</h1>\n"
    "<p><em>As partes abaixo firmam este contrato de compra e venda de veículo, nas condições a "
    "seguir.</em></p>\n"
    + _partes("Vendedora", "Comprador", locacao=False)
    + "\n<h2>Veículo</h2>\n<table><tbody>\n"
    "<tr><th>Veículo</th><td>{{veiculo.marca}} {{veiculo.modelo}}, ano {{veiculo.ano}}, cor "
    "{{veiculo.cor}}</td></tr>\n"
    "<tr><th>Placa</th><td>{{veiculo.placa}}</td></tr>\n"
    "<tr><th>Chassi</th><td>{{veiculo.chassi}}</td></tr>\n"
    "<tr><th>Renavam</th><td>{{veiculo.renavam}}</td></tr>\n"
    "<tr><th>Venda</th><td>{{venda.codigo}}</td></tr>\n"
    "</tbody></table>\n"
    "<h2>Valores</h2>\n<table><tbody>\n"
    "<tr><th>Preço de tabela</th><td>{{venda.preco_tabela}}</td></tr>\n"
    "<tr><th>Desconto</th><td>{{venda.desconto}}</td></tr>\n"
    "<tr><th>Preço final</th><td><strong>{{venda.preco_final}}</strong></td></tr>\n"
    "<tr><th>Forma de pagamento</th><td>{{venda.forma}}</td></tr>\n"
    "<tr><th>Entrada</th><td>{{venda.entrada}}</td></tr>\n"
    "<tr><th>Parcelas</th><td>{{venda.parcelas}}, juros de {{venda.juros_mes}} ao mês</td></tr>\n"
    "<tr><th>Primeiro vencimento</th><td>{{venda.primeiro_vencimento}}</td></tr>\n"
    "</tbody></table>\n"
    "<h2>Cláusulas</h2>\n"
    "<h3>Cláusula 1 · Objeto</h3>\n"
    "<p>A vendedora vende ao comprador o veículo {{veiculo.marca}} {{veiculo.modelo}}, placa "
    "{{veiculo.placa}}, no estado em que se encontra, na venda {{venda.codigo}}.</p>\n"
    "<h3>Cláusula 2 · Preço</h3>\n"
    "<p>O preço de tabela é {{venda.preco_tabela}}, com desconto de {{venda.desconto}}. O preço "
    "final é {{venda.preco_final}}, pago por {{venda.forma}}.</p>\n"
    "<h3>Cláusula 3 · Pagamento</h3>\n"
    "<p>A entrada (ou o valor à vista) é de {{venda.entrada}}, paga antes da entrega. O saldo, "
    "quando houver, é pago em {{venda.parcelas}}, com juros de {{venda.juros_mes}} ao mês. O "
    "primeiro vencimento é {{venda.primeiro_vencimento}}, e os outros no mesmo dia dos meses "
    "seguintes.</p>\n"
    "<h3>Cláusula 4 · Atraso no pagamento</h3>\n" + _ATRASO_NO_PAGAMENTO + "\n"
    "<h3>Cláusula 5 · Entrega e transferência</h3>\n"
    "<p>A venda se conclui com este contrato assinado e a entrada paga. A vendedora faz a "
    "transferência no Detran para o nome do comprador.</p>\n"
    + _assinaturas("Vendedora", "Comprador")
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
