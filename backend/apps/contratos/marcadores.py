"""Marcadores do modelo de contrato: lista fechada, troca por texto já escapado (S-09).

O texto da locadora nunca passa por motor de template: `{{grupo.campo}}` é procurado por
expressão regular e trocado pelo valor que a origem do contrato manda, escapado. Marcador fora
da lista é recusado ao salvar e ao publicar (`marcador_invalido`).
"""

import html
import re
from dataclasses import dataclass

from comum.erros import ErroDeValidacao


@dataclass(frozen=True)
class Marcador:
    chave: str
    rotulo: str
    exemplo: str


MARCADORES: tuple[Marcador, ...] = (
    Marcador("empresa.nome", "Nome da locadora", "Moto Rápida"),
    Marcador("empresa.razao_social", "Razão social da locadora", "Moto Rápida Locações Ltda"),
    Marcador("empresa.cnpj", "CNPJ da locadora", "12.345.678/0001-90"),
    Marcador("empresa.endereco", "Endereço da locadora", "Av. Bezerra de Menezes, 1200"),
    Marcador("empresa.cidade", "Cidade da locadora", "Fortaleza/CE"),
    Marcador("filial.nome", "Nome da filial", "Filial Centro"),
    Marcador("filial.cnpj", "CNPJ da filial", "12.345.678/0001-90"),
    Marcador("filial.endereco", "Endereço da filial", "Av. Bezerra de Menezes, 1200, Centro"),
    Marcador("filial.telefone", "Telefone da filial", "(85) 3333-1200"),
    Marcador("filial.email", "E-mail da filial", "centro@motorapida.com.br"),  # T-532
    Marcador("cliente.nome", "Nome do cliente", "Lucas Ferreira"),
    Marcador("cliente.cpf", "CPF ou CNPJ do cliente", "123.456.789-09"),
    Marcador("cliente.nascimento", "Nascimento do cliente", "14/03/1995"),
    Marcador("cliente.endereco", "Endereço do cliente", "Rua das Flores, 45, Fortaleza/CE"),
    Marcador("cliente.cep", "CEP do cliente", "60110-000"),  # T-532
    Marcador("cliente.celular", "Celular do cliente", "(85) 98877-1203"),
    Marcador("cliente.email", "E-mail do cliente", "lucas@exemplo.com.br"),
    Marcador("cliente.cnh_numero", "Número da CNH", "01234567890"),
    Marcador("cliente.cnh_categoria", "Categoria da CNH", "A"),
    Marcador("cliente.cnh_validade", "Validade da CNH", "20/05/2029"),
    Marcador("cliente.responsavel_nome", "Responsável (empresa)", "Ana Souza"),
    Marcador("cliente.responsavel_cpf", "CPF do responsável", "987.654.321-00"),
    Marcador("veiculo.marca", "Marca do veículo", "Honda"),
    Marcador("veiculo.modelo", "Modelo do veículo", "CG 160 Start"),
    Marcador("veiculo.placa", "Placa", "SAK-1D39"),
    Marcador("veiculo.chassi", "Chassi", "9C2KC2200RR012345"),
    Marcador("veiculo.renavam", "Renavam", "01234567890"),
    Marcador("veiculo.ano", "Ano", "2024/2024"),
    Marcador("veiculo.cor", "Cor", "Vermelha"),
    Marcador("veiculo.combustivel", "Combustível", "Gasolina"),  # T-532
    Marcador("veiculo.km_saida", "Km na saída", "18.402"),
    Marcador("locacao.codigo", "Código da locação", "LOC-2856"),
    Marcador("locacao.inicio", "Início", "07/10/2026 12:30"),
    Marcador("locacao.fim_previsto", "Devolução prevista", "14/10/2026 12:30"),
    Marcador("locacao.periodicidade", "Periodicidade", "semanal"),
    Marcador("locacao.plano", "Plano", "Tabela"),
    Marcador("locacao.valor", "Valor por período", "R$ 329,00"),
    Marcador("locacao.caucao", "Caução", "R$ 300,00"),
    Marcador("locacao.diaria_atraso", "Diária de atraso", "R$ 54,90"),
    Marcador("locacao.extras", "Extras", "Capacete extra (1)"),
    Marcador("locacao.forma_pagamento", "Forma de pagamento", "Pix"),
    Marcador("locacao.parcelas", "Tabela de vencimentos", "1ª parcela: 07/10/2026, R$ 329,00"),
    Marcador("locacao.tolerancia_atraso", "Tolerância de atraso", "60 minutos"),
    Marcador("cobranca.multa_atraso_pct", "Multa por atraso", "2,00%"),
    Marcador("cobranca.juros_mes_pct", "Juros por mês", "1,00%"),
    Marcador("contrato.data", "Data do contrato", "07/10/2026"),
    Marcador("contrato.data_extenso", "Data do contrato por extenso", "07 de outubro de 2026"),
    Marcador("contrato.cidade_assinatura", "Cidade da assinatura", "Fortaleza/CE"),
)
# LOC-16 (T-420): só no modelo de finalidade `locacao_compra`; em outro, `marcador_invalido`.
MARCADORES_COMPRA: tuple[Marcador, ...] = (
    Marcador("compra.plano", "Plano de compra", "Compra Street 24 meses"),
    Marcador("compra.parcelas", "Número de parcelas", "24"),
    Marcador("compra.valor_parcela", "Valor da parcela", "R$ 1.190,00"),
    Marcador("compra.ultima_parcela", "Última parcela (com a caução abatida)", "R$ 890,00"),
    Marcador("compra.prazo", "Prazo da compra", "24 meses"),
)
# VEN-15 (T-502, fase 1b; ADR 0042, item 6): só no modelo de finalidade `venda`. Os valores vêm
# do montador que `vendas` registra em `origens`. A troca (`venda.troca`) entra na fase 2.
MARCADORES_VENDA: tuple[Marcador, ...] = (
    Marcador("venda.codigo", "Código da venda", "VEN-0177"),
    Marcador("venda.preco_tabela", "Preço de tabela", "R$ 22.900,00"),
    Marcador("venda.desconto", "Desconto", "R$ 1.832,00 (8,00%)"),
    Marcador("venda.preco_final", "Preço final", "R$ 21.068,00"),
    Marcador("venda.forma", "Forma de pagamento", "Entrada e parcelas"),
    Marcador("venda.entrada", "Entrada", "R$ 5.000,00"),
    Marcador("venda.parcelas", "Parcelas", "12 parcelas mensais de R$ 1.339,00"),
    Marcador("venda.juros_mes", "Juros das parcelas por mês", "0,00%"),
    Marcador(
        "venda.primeiro_vencimento",
        "Primeiro vencimento",
        "um mês depois da conclusão da venda",
    ),
    # T-532: o modelo pronto de compra e venda do dono.
    Marcador("venda.km_veiculo", "Km do veículo na venda", "3.120"),
    Marcador(
        "venda.forma_pagamento",
        "Forma de pagamento com os valores",
        "entrada de R$ 5.000,00 e 52 parcelas semanais de R$ 328,19, a primeira 7 dias depois "
        "da conclusão da venda, com juros de 1,00% ao mês (12,68% ao ano), total a prazo de "
        "R$ 22.065,88",
    ),
    # VEN-04, VEN-15 (T-544): a periodicidade, os juros ao ano e o total a prazo (CDC art. 52).
    Marcador("venda.periodicidade", "Periodicidade das parcelas", "semanais"),
    Marcador("venda.juros_ano", "Juros das parcelas por ano", "12,68%"),
    Marcador("venda.total_a_prazo", "Total a prazo", "R$ 22.065,88"),
    # Km do veículo ao gerar o contrato + 3.000 (texto do dono; ponto em aberto da T-532).
    Marcador("venda.garantia_km", "Km limite da garantia", "6.120"),
)
FINALIDADE_COMPRA = "locacao_compra"
FINALIDADE_VENDA = "venda"
CHAVES = frozenset(m.chave for m in MARCADORES)
CHAVES_COMPRA = CHAVES | frozenset(m.chave for m in MARCADORES_COMPRA)
CHAVES_VENDA = CHAVES | frozenset(m.chave for m in MARCADORES_VENDA)
EXEMPLOS = {m.chave: m.exemplo for m in (*MARCADORES, *MARCADORES_COMPRA, *MARCADORES_VENDA)}


def chaves_da_finalidade(finalidade: str) -> frozenset[str]:
    if finalidade == FINALIDADE_COMPRA:
        return CHAVES_COMPRA
    if finalidade == FINALIDADE_VENDA:
        return CHAVES_VENDA
    return CHAVES


# FIN-03: o contrato só permite cobrar juros e multa se o modelo usa os dois.
CLAUSULA_JUROS = frozenset({"cobranca.multa_atraso_pct", "cobranca.juros_mes_pct"})

# Valores que já vêm em HTML montado pelo sistema (a tabela de vencimentos), não pelo usuário.
EM_HTML = frozenset({"locacao.parcelas"})

_MARCADOR = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")


class MarcadorInvalido(ErroDeValidacao):
    """400 `marcador_invalido` (S-09), com a lista em `campos.texto`."""

    def __init__(self, invalidos: list[str]) -> None:
        mensagens = [f"Campo desconhecido: {{{{{chave}}}}}" for chave in invalidos]
        super().__init__({"texto": mensagens})
        self.codigo = "marcador_invalido"
        self.mensagem = mensagens[0]


def usados(texto: str) -> list[str]:
    """Os marcadores do texto, sem repetir, na ordem em que aparecem."""
    vistos: dict[str, None] = {}
    for achado in _MARCADOR.finditer(texto):
        vistos.setdefault(achado.group(1), None)
    return list(vistos)


def conferir(texto: str, finalidade: str = "locacao") -> list[str]:
    """Levanta `MarcadorInvalido` se houver marcador fora da lista da finalidade (o grupo
    `compra` só vale na `locacao_compra`, LOC-16). Devolve os usados."""
    lista = usados(texto)
    validas = chaves_da_finalidade(finalidade)
    invalidos = [chave for chave in lista if chave not in validas]
    if invalidos:
        raise MarcadorInvalido(invalidos)
    return lista


def tem_clausula_juros(texto: str) -> bool:
    return set(usados(texto)) >= CLAUSULA_JUROS


def substituir(texto: str, valores: dict[str, str]) -> str:
    """Troca cada marcador pelo valor escapado. Sem valor, fica vazio. Só a tabela de
    vencimentos (montada pelo sistema) entra como HTML."""

    def trocar(achado: re.Match[str]) -> str:
        chave = achado.group(1)
        valor = valores.get(chave, "")
        return valor if chave in EM_HTML else html.escape(valor)

    return _MARCADOR.sub(trocar, texto)
