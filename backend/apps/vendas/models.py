"""Vendas (modelo de dados, item 17; ADR 0037, item 5; ADR 0042, itens 2 e 3).

A tabela nasceu inteira na T-420; a T-502 acrescenta os campos do fluxo da venda de balcão:
interessado sem cadastro, desconto e aprovação, as datas do funil e o último contato. A venda da
locação com intenção de compra (`VEN-29`, T-523) toma o lugar da venda da quitação (`VEN-11`).
Muda só por `vendas.services`; o status, só por `comum.estados.transicionar`.
"""

from decimal import Decimal
from typing import Any, ClassVar

from django.db import models

from apps.veiculos.models import ModoParcela, Periodicidade
from comum import arquivos
from comum.campos import CentavosField, PercentualField
from comum.estados import MaquinaDeEstados
from comum.models import ModeloBase, ModeloComCodigo


class StatusVenda(models.TextChoices):
    INTERESSADO = "interessado", "Interessado"
    PROPOSTA = "proposta", "Proposta"
    NEGOCIACAO = "negociacao", "Negociação"
    AGUARDANDO_APROVACAO = "aguardando_aprovacao", "Aguardando aprovação"
    VENDIDA = "vendida", "Vendida"
    PERDIDA = "perdida", "Perdida"
    CANCELADA = "cancelada", "Cancelada"


class FormaVenda(models.TextChoices):
    A_VISTA = "a_vista", "À vista"
    ENTRADA_PARCELAS = "entrada_parcelas", "Entrada e parcelas"
    FINANCIAMENTO = "financiamento", "Financiamento"


class AntesDaAprovacao(models.TextChoices):
    """O estado de antes do pedido de desconto, para onde a decisão volta (`VEN-13`)."""

    INTERESSADO = "interessado", "Interessado"
    PROPOSTA = "proposta", "Proposta"
    NEGOCIACAO = "negociacao", "Negociação"


class SituacaoAprovacao(models.TextChoices):
    """A situação do último pedido de desconto (`APR-01`)."""

    PENDENTE = "pendente", "Pendente"
    APROVADO = "aprovado", "Aprovado"
    RECUSADO = "recusado", "Recusado"
    CANCELADO = "cancelado", "Cancelado"


class DescontoPor(models.TextChoices):
    """`VEN-02` (T-545, ponto 1A): qual dos dois a pessoa digitou por último."""

    PERCENTUAL = "percentual", "Percentual"
    PRECO_FINAL = "preco_final", "Preço final"


class Modalidade(models.TextChoices):
    """VEN-29 (T-543): a seção "Modalidade" gravada na venda. A `locacao_compra` leva as condições
    da VEN-30 no lugar do pagamento e gera a locação; sem comissão de venda (FIN-09)."""

    VENDA = "venda", "Venda"
    LOCACAO_COMPRA = "locacao_compra", "Locação com compra"


class OrigemVenda(models.TextChoices):
    """De onde a venda vem. `locacao_compra` é a venda da locação com intenção de compra
    (`VEN-29`, T-523), que nasce na retirada e segue a locação; antes era a `quitacao_locacao`
    de R$ 0,00 da `VEN-11`, migrada para ela. As duas contam em vendido, meta e ticket; só a
    `balcao` tem comissão de venda e passa pelo fluxo."""

    BALCAO = "balcao", "Balcão"
    LOCACAO_COMPRA = "locacao_compra", "Locação com compra"


class TipoContrato(models.TextChoices):
    """A etiqueta do tipo de contrato da lista (`VEN-29`): outra coisa que a origem (balcão ou
    site, `VEN-28`). Não é guardada: sai da `origem`."""

    VENDA = "venda", "Venda"
    LOCACAO_COMPRA = "locacao_compra", "Locação com compra"


S = StatusVenda
# Uma venda aberta por veículo (VEN-10); `interessado` não conta.
ABERTAS = (S.PROPOSTA, S.NEGOCIACAO, S.AGUARDANDO_APROVACAO)
# O que ainda não fechou: pode ser perdido (VEN-13).
EM_ANDAMENTO = (S.INTERESSADO, *ABERTAS)


class Venda(ModeloComCodigo, MaquinaDeEstados, ModeloBase):
    PREFIXO_CODIGO: ClassVar[str] = "VEN"

    filial = models.ForeignKey("filiais.Filial", on_delete=models.PROTECT, related_name="+")
    # Nulo só no `interessado` sem cadastro (e na `perdida` que veio dele), `VEN-14`.
    cliente = models.ForeignKey(
        "clientes.Cliente", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    interessado_nome = models.CharField(max_length=150, blank=True, default="")
    interessado_celular = models.CharField(max_length=13, blank=True, default="")  # só dígitos
    veiculo = models.ForeignKey("veiculos.Veiculo", on_delete=models.PROTECT, related_name="+")
    vendedor = models.ForeignKey(
        "contas.Usuario", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    preco_tabela_centavos = CentavosField(null=True, blank=True)  # VEN-01
    desconto_pct = PercentualField(default=Decimal("0"))
    desconto_centavos = CentavosField(default=0)  # VEN-02
    preco_final_centavos = CentavosField(default=0)
    # VEN-02 (T-545, ponto 1A): no `preco_final`, o preço final é o digitado, exato, e a fonte; o
    # desconto em reais é a diferença e o percentual, só exibição (2 casas, para cima).
    desconto_por = models.CharField(
        max_length=12, choices=DescontoPor.choices, default=DescontoPor.PERCENTUAL
    )
    # Vazio na venda da quitação, que não tem forma (VEN-11).
    forma = models.CharField(max_length=20, choices=FormaVenda.choices, blank=True, default="")
    entrada_centavos = CentavosField(null=True, blank=True)
    num_parcelas = models.PositiveSmallIntegerField(null=True, blank=True)
    # VEN-04 (T-544): os juros da proposta (nascem 0; no `digitar`, os da bisseção).
    juros_pct = PercentualField(default=Decimal("0"))
    # No `calcular`, a do PMT (com juros 0, `financiado // n`, e a última leva a diferença); no
    # `digitar`, a digitada.
    parcela_centavos = CentavosField(null=True, blank=True)
    # VEN-04 (T-544): só na entrada + parcelas; as vendas de antes, `mensal` e `calcular`.
    periodicidade = models.CharField(  # noqa: DJ001 (nulo = sem parcelamento)
        max_length=10, choices=Periodicidade.choices, null=True, blank=True
    )
    parcela_modo = models.CharField(  # noqa: DJ001
        max_length=8, choices=ModoParcela.choices, null=True, blank=True
    )
    troca_veiculo = models.ForeignKey(
        "veiculos.Veiculo", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    troca_valor_centavos = CentavosField(null=True, blank=True)
    status = models.CharField(max_length=25, choices=StatusVenda.choices)
    cancelada_em = models.DateTimeField(null=True, blank=True)
    motivo_cancelamento = models.CharField(max_length=200, blank=True, default="")
    cancelada_por = models.ForeignKey(
        "contas.Usuario", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    motivo_perda = models.CharField(max_length=200, blank=True, default="")
    # Desconto acima do limite (VEN-02, APR-01, ADR 0042, item 3).
    status_antes_aprovacao = models.CharField(
        max_length=12, choices=AntesDaAprovacao.choices, blank=True, default=""
    )
    aprovacao = models.CharField(
        max_length=10, choices=SituacaoAprovacao.choices, blank=True, default=""
    )
    pedido_aprovacao_id = models.BigIntegerField(null=True, blank=True)  # origem genérica, sem FK
    desconto_aprovado_pct = PercentualField(null=True, blank=True)
    # APR-01 (T-545): o aprovado em reais; o pedido seguinte se compara com ele, não com o
    # percentual (o do preço final é arredondado para cima).
    desconto_aprovado_centavos = CentavosField(null=True, blank=True)
    # Guardados na venda para o texto do VEN-19 sem ler `aprovacoes` (ADR 0019): o desconto do
    # último pedido e quem o decidiu (vem no evento `aprovacoes.pedido_decidido`).
    desconto_pedido_pct = PercentualField(null=True, blank=True)
    # VEN-02 (T-545): o pedido veio do preço final digitado; os textos do pedido e da recusa
    # trazem o percentual com 2 casas ("8,30%"), e o do pendente, o preço final.
    desconto_pedido_por = models.CharField(
        max_length=12, choices=DescontoPor.choices, blank=True, default=""
    )
    aprovacao_decidida_por = models.ForeignKey(
        "contas.Usuario", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    motivo_recusa = models.CharField(max_length=300, blank=True, default="")
    # Datas do funil (VEN-08): a primeira entrada, nunca reescrita.
    entrou_proposta_em = models.DateTimeField(null=True, blank=True)
    entrou_negociacao_em = models.DateTimeField(null=True, blank=True)
    proposta_enviada_em = models.DateTimeField(null=True, blank=True)  # o último envio (VEN-13)
    perdida_em = models.DateTimeField(null=True, blank=True)
    ultimo_contato_em = models.DateTimeField(null=True, blank=True)  # VEN-16
    # Assinatura e entrada (VEN-15), usados a partir da fase 1b.
    contrato = models.ForeignKey(
        "contratos.Contrato", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    contrato_assinado_em = models.DateTimeField(null=True, blank=True)
    conta_entrada = models.ForeignKey(
        "financeiro.ContaReceber",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    entrada_paga_em = models.DateTimeField(null=True, blank=True)
    # VEN-10 (T-543): o veículo fica `reservado` para a venda com a assinatura preparada; aqui o
    # estado e o motivo dele antes, para a volta (assinatura cancelada ou venda perdida). Vazio:
    # a venda não segura o veículo.
    veiculo_status_antes = models.CharField(max_length=15, blank=True, default="")
    veiculo_motivo_antes = models.CharField(max_length=200, blank=True, default="")
    # VEN-29, VEN-30 (T-543): a modalidade e as condições da locação com compra na proposta. Na
    # `venda`, os `compra_*` ficam nulos (a restrição do Meta).
    modalidade = models.CharField(
        max_length=15, choices=Modalidade.choices, default=Modalidade.VENDA
    )
    compra_periodicidade = models.CharField(  # noqa: DJ001 (nulo = sem condição)
        max_length=10, choices=Periodicidade.choices, null=True, blank=True
    )
    compra_parcelas = models.PositiveSmallIntegerField(null=True, blank=True)
    compra_entrada_centavos = CentavosField(null=True, blank=True)
    compra_modo = models.CharField(  # noqa: DJ001
        max_length=8, choices=ModoParcela.choices, null=True, blank=True
    )
    compra_juros_mes_pct = PercentualField(null=True, blank=True)
    compra_parcela_moto_centavos = CentavosField(null=True, blank=True)
    compra_adicional_centavos = CentavosField(null=True, blank=True)  # por parcela
    compra_caucao_centavos = CentavosField(null=True, blank=True)
    # VEN-04, VEN-30 (T-544): a confirmação dos juros acima de 1%, nas duas modalidades.
    juros_confirmados_pct = PercentualField(null=True, blank=True)
    juros_confirmados_por = models.ForeignKey(
        "contas.Usuario", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    juros_confirmados_em = models.DateTimeField(null=True, blank=True)
    # VEN-01 (T-543): quem digitou o preço de tabela; nulo quando ele veio do veículo.
    preco_tabela_digitado_por = models.ForeignKey(
        "contas.Usuario", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # VEN-02 (T-545, ponto 4B): quem subiu o preço de tabela pelo preço final acima dele.
    preco_tabela_aumentado_por = models.ForeignKey(
        "contas.Usuario", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    vendida_em = models.DateTimeField(null=True, blank=True)
    origem = models.CharField(
        max_length=20, choices=OrigemVenda.choices, default=OrigemVenda.BALCAO
    )
    locacao = models.OneToOneField(
        "locacoes.Locacao",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    descricao = models.CharField(max_length=120, blank=True, default="")
    # VEN-29: a quitação da locação, gravada pelo assinante de `locacoes.locacao_quitada`. A
    # transferência no Detran da venda da locação só fica pendente depois dela.
    locacao_quitada_em = models.DateTimeField(null=True, blank=True)
    transferencia_feita_em = models.DateField(null=True, blank=True)
    transferencia_registrada_por = models.ForeignKey(
        "contas.Usuario", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # Fase 1c (VEN-15, ADR 0042, item 8): o PDF da proposta enviada, no armazenamento privado
    # (AUD-05), sem versão (o envio novo substitui), e o link público copiado (S-15): o banco
    # guarda só o hash do token, por 7 dias, um vivo por venda.
    proposta_pdf = models.FileField(
        storage=arquivos.armazenamento_privado,
        upload_to=arquivos.caminho_privado,
        max_length=200,
        null=True,
        blank=True,
    )
    token_proposta_hash = models.CharField(max_length=64, unique=True, null=True, blank=True)
    token_proposta_expira_em = models.DateTimeField(null=True, blank=True)
    # T-483 (VEN-28, ADR 0045, item 9): a venda que nasceu do formulário da vitrine. O "Site" da
    # lista e do detalhe vem daqui; `origem` continua `balcao`, para contar no funil, na meta e
    # no ticket. `nome_no_site` é o nome digitado pelo visitante.
    contato_site_em = models.DateTimeField(null=True, blank=True)
    nome_no_site = models.CharField(max_length=80, blank=True, default="")

    # ADR 0042, item 2 (VEN-13). `aguardando_aprovacao` volta ao estado de antes do pedido; a
    # que vinha de `interessado` volta a ele só na recusa (aprovada, vira `proposta`). Reenviar a
    # proposta em `negociacao` não muda o estado. `vendida` só pela conclusão (fase 1b).
    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        S.INTERESSADO: {S.PROPOSTA, S.AGUARDANDO_APROVACAO, S.PERDIDA},
        S.PROPOSTA: {S.NEGOCIACAO, S.AGUARDANDO_APROVACAO, S.VENDIDA, S.PERDIDA},
        S.NEGOCIACAO: {S.AGUARDANDO_APROVACAO, S.VENDIDA, S.PERDIDA},
        S.AGUARDANDO_APROVACAO: {S.INTERESSADO, S.PROPOSTA, S.NEGOCIACAO, S.PERDIDA},
        S.VENDIDA: {S.CANCELADA},
        S.PERDIDA: set(),
        S.CANCELADA: set(),
    }
    REGRA_TRANSICAO: ClassVar[str] = "transicao_venda"

    # O interessado sem cadastro é dado pessoal: mascarado na auditoria, como o do cliente. O
    # `token_proposta_hash` sai sozinho (termina em `_hash`); o vencimento do link vai inteiro.
    CAMPOS_AUDITORIA: ClassVar[dict[str, Any]] = {
        "mascarar": {
            "interessado_nome": "nome",
            "interessado_celular": "telefone",
            "nome_no_site": "nome",
        },
        "inteiro": ["token_proposta_expira_em"],
    }

    class Meta:
        verbose_name = "venda"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["filial", "status"], name="venda_filial_status"),
            models.Index(fields=["vendedor", "status"], name="venda_vendedor_status"),
            # As duas origens (VEN-17, VEN-29).
            models.Index(
                fields=["filial"],
                condition=models.Q(status="vendida", transferencia_feita_em__isnull=True),
                name="venda_transferencia_pendente",
            ),
            # Ticket, meta e o vendido do funil (VEN-08, VEN-09, VEN-12, VEN-29).
            models.Index(fields=["filial", "vendida_em"], name="venda_filial_vendida_em"),
            models.Index(
                fields=["filial", "criado_em"],
                condition=models.Q(origem="balcao"),
                name="venda_balcao_criado_em",
            ),
            # A faixa da vitrine, "contatos nos últimos 7 dias" (VEN-22, T-483).
            models.Index(
                fields=["contato_site_em"],
                condition=models.Q(contato_site_em__isnull=False),
                name="venda_contato_site",
            ),
            # A rotina do vencimento (AUT-19).
            models.Index(
                fields=["proposta_enviada_em"],
                condition=models.Q(status="proposta"),
                name="venda_proposta_enviada",
            ),
        ]
        constraints = [
            # VEN-29, VEN-30 (T-543): na venda normal, nenhuma condição da locação com compra.
            models.CheckConstraint(
                condition=models.Q(modalidade__in=["venda", "locacao_compra"]),
                name="venda_modalidade_valida",
            ),
            models.CheckConstraint(
                condition=models.Q(modalidade="locacao_compra")
                | models.Q(
                    compra_periodicidade__isnull=True,
                    compra_parcelas__isnull=True,
                    compra_modo__isnull=True,
                    compra_parcela_moto_centavos__isnull=True,
                ),
                name="venda_compra_so_na_modalidade",
            ),
            models.CheckConstraint(
                condition=models.Q(compra_parcelas__isnull=True)
                | models.Q(compra_parcelas__gte=2, compra_parcelas__lte=1000),
                name="venda_compra_parcelas_2_a_1000",
            ),
            models.UniqueConstraint(
                fields=["veiculo"],
                condition=models.Q(status__in=["proposta", "negociacao", "aguardando_aprovacao"]),
                name="uma_venda_aberta_por_veiculo",
            ),
            # VEN-29: a venda da locação nasce `vendida` e só vai para `cancelada`.
            models.CheckConstraint(
                condition=~models.Q(origem="locacao_compra")
                | models.Q(locacao__isnull=False, status__in=["vendida", "cancelada"]),
                name="venda_locacao_compra_campos",
            ),
            models.CheckConstraint(
                # VEN-29 (T-543): só a locação com compra de balcão liga a locação gerada.
                condition=~models.Q(origem="balcao")
                | models.Q(locacao__isnull=True)
                | models.Q(modalidade="locacao_compra"),
                name="venda_balcao_sem_locacao",
            ),
            # VEN-14: sem cadastro, só `interessado` (ou a `perdida` que veio dele), com o nome.
            models.CheckConstraint(
                condition=models.Q(cliente__isnull=False)
                | models.Q(status__in=["interessado", "perdida"]),
                name="venda_sem_cliente_so_interessado",
            ),
            models.CheckConstraint(
                condition=models.Q(cliente__isnull=False) | ~models.Q(interessado_nome=""),
                name="venda_sem_cliente_com_nome",
            ),
            models.CheckConstraint(
                condition=models.Q(desconto_pct__gte=0, desconto_pct__lte=100),
                name="venda_desconto_0_a_100",
            ),
            # VEN-02 (T-545): o preço final digitado é maior que zero.
            models.CheckConstraint(
                condition=~models.Q(desconto_por="preco_final")
                | models.Q(preco_final_centavos__gt=0),
                name="venda_preco_final_digitado_positivo",
            ),
            models.CheckConstraint(
                condition=~models.Q(forma="entrada_parcelas")
                | models.Q(num_parcelas__gte=2, num_parcelas__lte=1000),
                name="venda_parcelas_2_a_1000",
            ),
            # VEN-04 (T-544): o parcelamento só na entrada + parcelas da venda normal; fora do
            # `interessado`, completo.
            models.CheckConstraint(
                condition=~models.Q(forma="entrada_parcelas")
                | models.Q(status__in=["interessado", "perdida"])
                | models.Q(periodicidade__isnull=False, parcela_modo__isnull=False),
                name="venda_parcelamento_completo",
            ),
            models.CheckConstraint(
                condition=models.Q(forma="entrada_parcelas", modalidade="venda")
                | models.Q(periodicidade__isnull=True, parcela_modo__isnull=True),
                name="venda_parcelamento_so_na_entrada_parcelas",
            ),
        ]

    def __str__(self) -> str:
        return self.codigo


class MetaVenda(ModeloBase):
    """Meta de vendas do vendedor na filial e no mês (`VEN-09`, ADR 0042, item 3). Muda só por
    `vendas.metas.definir_metas` (fase 1c). "Sem meta" é não ter linha."""

    vendedor = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")
    filial = models.ForeignKey("filiais.Filial", on_delete=models.PROTECT, related_name="+")
    mes = models.DateField()  # dia 1
    valor_centavos = CentavosField()
    definida_por = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")

    class Meta:
        verbose_name = "meta de vendas"
        verbose_name_plural = "metas de vendas"
        constraints = [
            models.UniqueConstraint(
                fields=["vendedor", "filial", "mes"], name="meta_venda_vendedor_filial_mes"
            ),
            models.CheckConstraint(
                condition=models.Q(valor_centavos__gt=0), name="meta_venda_valor_positivo"
            ),
        ]

    def __str__(self) -> str:
        return f"Meta de {self.mes:%m/%Y}"


# --- Vitrine (T-418, ADR 0044, item 3; modelo de dados, itens 17a a 17c) ---

# 8 (veículo) e 12 (seleção) caracteres deste alfabeto, sem 0, o, 1, i, l (ADR 0044, item 3).
ALFABETO_DO_CODIGO = "abcdefghjkmnpqrstuvwxyz23456789"
TAMANHO_CODIGO_VEICULO = 8
TAMANHO_CODIGO_SELECAO = 12
WHATSAPP_VALIDO = r"^[1-9][0-9]9[0-9]{8}$"  # DDD + 9 dígitos, só dígitos


class ConfiguracaoVitrine(models.Model):
    """A configuração da vitrine, uma por empresa (`VEN-22`). Linha única (`pk = 1`), criada vazia
    na primeira leitura de quem tem o recurso (`selectors.configuracao_vitrine`). Muda só por
    `vendas.vitrine`."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    publicada = models.BooleanField(default=False)
    etiqueta = models.CharField(max_length=40, blank=True, default="")
    titulo = models.CharField(max_length=80, blank=True, default="")
    texto_apoio = models.CharField(max_length=200, blank=True, default="")
    mostrar_km_revisoes = models.BooleanField(default=False)
    whatsapp = models.CharField(max_length=11, blank=True, default="")
    # Nula = a matriz atual; inativa vale a matriz, sem gravar nada (ADR 0044, item 10, caso 2).
    filial_exibida = models.ForeignKey(
        "filiais.Filial", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    alterada_em = models.DateTimeField(null=True, blank=True)
    alterada_por = models.ForeignKey(
        "contas.Usuario", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    # O WhatsApp da vitrine é da empresa, como o da filial: vai inteiro.
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"inteiro": ["whatsapp"]}

    class Meta:
        verbose_name = "configuração da vitrine"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="vitrine_uma_configuracao"),
            models.CheckConstraint(
                condition=models.Q(whatsapp="") | models.Q(whatsapp__regex=WHATSAPP_VALIDO),
                name="vitrine_whatsapp_valido",
            ),
            models.CheckConstraint(
                condition=models.Q(publicada=False)
                | (~models.Q(titulo="") & ~models.Q(whatsapp="")),
                name="vitrine_publicada_completa",
            ),
        ]

    def __str__(self) -> str:
        return "Configuração da vitrine"


class VeiculoNaVitrine(ModeloBase):
    """As marcas da vitrine de um veículo (`VEN-22`). Sem linha = fora do site e sem destaque; a
    linha nasce no primeiro "No site" ou "Destacar" e o `codigo` público nunca muda (ADR 0044,
    item 3). Muda só por `vendas.vitrine`."""

    veiculo = models.OneToOneField(
        "veiculos.Veiculo", on_delete=models.PROTECT, related_name="na_vitrine"
    )
    codigo = models.CharField(max_length=TAMANHO_CODIGO_VEICULO, unique=True)
    no_site = models.BooleanField(default=False)
    destaque = models.BooleanField(default=False)
    alterado_em = models.DateTimeField(null=True, blank=True)
    alterado_por = models.ForeignKey(
        "contas.Usuario", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        verbose_name = "veículo na vitrine"
        verbose_name_plural = "veículos na vitrine"
        constraints = [
            models.UniqueConstraint(
                fields=["destaque"], condition=models.Q(destaque=True), name="vitrine_um_destaque"
            ),
            models.CheckConstraint(
                condition=models.Q(destaque=False) | models.Q(no_site=True),
                name="vitrine_destaque_no_site",
            ),
        ]

    def __str__(self) -> str:
        return self.codigo


class SelecaoVitrine(ModeloBase):
    """A página de vários veículos (`/vitrine/selecao/<código>`, `VEN-21`): sem prazo, nunca
    editada. Não guarda preço nem dado do veículo; a T-483 filtra na hora os que continuam à venda
    e no site."""

    codigo = models.CharField(max_length=TAMANHO_CODIGO_SELECAO, unique=True)
    veiculos: "models.ManyToManyField[VeiculoNaVitrine, ItemSelecaoVitrine]" = (
        models.ManyToManyField(
            VeiculoNaVitrine, through="ItemSelecaoVitrine", related_name="selecoes"
        )
    )
    criada_por = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")
    criada_em = models.DateTimeField()

    class Meta:
        verbose_name = "seleção da vitrine"
        verbose_name_plural = "seleções da vitrine"

    def __str__(self) -> str:
        return self.codigo


class ItemSelecaoVitrine(models.Model):
    """Um veículo da seleção, na ordem do mostruário."""

    id = models.BigAutoField(primary_key=True)
    selecao = models.ForeignKey(SelecaoVitrine, on_delete=models.PROTECT, related_name="itens")
    veiculo = models.ForeignKey(VeiculoNaVitrine, on_delete=models.PROTECT, related_name="+")
    ordem = models.PositiveSmallIntegerField()

    class Meta:
        verbose_name = "veículo da seleção"
        ordering = ["selecao", "ordem"]
        constraints = [
            models.UniqueConstraint(fields=["selecao", "veiculo"], name="selecao_veiculo_unico"),
            models.UniqueConstraint(fields=["selecao", "ordem"], name="selecao_ordem_unica"),
        ]

    def __str__(self) -> str:
        return f"{self.selecao_id}:{self.ordem}"
