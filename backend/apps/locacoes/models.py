"""Planos especiais e de compra, locações, extras e trechos (modelo de dados, itens 12, 12a e
13; LOC-01 a LOC-16).

Muda só por `locacoes.services`; o status da locação, só por `comum.estados.transicionar`.
"""

from decimal import Decimal
from typing import ClassVar

from django.db import models

from comum.campos import CentavosComSinalField, CentavosField, PercentualField
from comum.estados import MaquinaDeEstados
from comum.models import ModeloAtivavel, ModeloBase, ModeloComCodigo


class Periodicidade(models.TextChoices):
    DIARIA = "diaria", "Diária"
    SEMANAL = "semanal", "Semanal"
    MENSAL = "mensal", "Mensal"
    # Só na locação com compra, a cada 14 dias (VEI-16, LOC-05; ADR 0041, item 2).
    QUINZENAL = "quinzenal", "Quinzenal"


class PlanoEspecial(ModeloBase, ModeloAtivavel):
    """LOC-01: substitui o preço do período (`preco_fixo`) ou desconta a partir de um período
    (`desconto`). Sem categorias, vale para todas."""

    class Regra(models.TextChoices):
        PRECO_FIXO = "preco_fixo", "Preço fixo"
        DESCONTO = "desconto", "Desconto"

    nome = models.CharField(max_length=60, unique=True)
    periodicidade = models.CharField(max_length=10, choices=Periodicidade.choices)
    regra = models.CharField(max_length=12, choices=Regra.choices)
    preco_centavos = CentavosField(null=True, blank=True)
    desconto_pct = PercentualField(null=True, blank=True)
    a_partir_do_periodo = models.PositiveSmallIntegerField(null=True, blank=True)
    categorias = models.ManyToManyField("veiculos.Categoria", blank=True, related_name="+")
    condicoes = models.TextField(blank=True, default="")

    # Nome de coisa, não de pessoa (R-02 da T-050): vai inteiro para a auditoria.
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"inteiro": ["nome"]}

    class Meta:
        verbose_name = "plano especial"
        verbose_name_plural = "planos especiais"
        ordering = ["nome"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        regra="preco_fixo",
                        preco_centavos__isnull=False,
                        desconto_pct__isnull=True,
                    )
                    | models.Q(
                        regra="desconto",
                        desconto_pct__isnull=False,
                        preco_centavos__isnull=True,
                    )
                ),
                name="plano_especial_campo_da_regra",
            )
        ]

    def __str__(self) -> str:
        return self.nome


class PlanoCompra(ModeloBase, ModeloAtivavel):
    """LOC-16 (T-420, ADR 0037, item 2): o valor e o prazo da locação com intenção de compra,
    cadastrados pelo administrador em `Precos`. Mudar ou desativar não muda locação confirmada
    (os campos congelados da `Locacao`, LOC-15)."""

    class PeriodicidadeCompra(models.TextChoices):
        SEMANAL = "semanal", "Semanal"
        MENSAL = "mensal", "Mensal"

    nome = models.CharField(max_length=60, unique=True)
    categoria = models.ForeignKey("veiculos.Categoria", on_delete=models.PROTECT, related_name="+")
    periodicidade = models.CharField(max_length=10, choices=PeriodicidadeCompra.choices)
    parcelas = models.PositiveSmallIntegerField()
    valor_parcela_centavos = CentavosField()
    condicoes = models.TextField(blank=True, default="")

    # Nome de coisa, não de pessoa (R-02 da T-050): vai inteiro para a auditoria.
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"inteiro": ["nome"]}

    class Meta:
        verbose_name = "plano de compra"
        verbose_name_plural = "planos de compra"
        ordering = ["nome"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(parcelas__gte=2, parcelas__lte=260),
                name="plano_compra_parcelas_2_a_260",
            ),
            models.CheckConstraint(
                condition=models.Q(valor_parcela_centavos__gt=0),
                name="plano_compra_valor_positivo",
            ),
        ]

    def __str__(self) -> str:
        return self.nome


class TipoLocacao(models.TextChoices):
    """LOC-16: a comum e a com intenção de compra. Muda só no rascunho."""

    COMUM = "comum", "Comum"
    INTENCAO_COMPRA = "intencao_compra", "Com intenção de compra"


class StatusLocacao(models.TextChoices):
    RASCUNHO = "rascunho", "Rascunho"
    AGUARDANDO_RETIRADA = "aguardando_retirada", "Aguardando retirada"
    ATIVA = "ativa", "Ativa"
    DEVOLUCAO_ATRASADA = "devolucao_atrasada", "Devolução atrasada"
    ENCERRADA = "encerrada", "Encerrada"
    CANCELADA = "cancelada", "Cancelada"


S = StatusLocacao
# Ocupam o veículo: uma por veículo (restrição do banco, LOC-03).
ABERTAS = (S.AGUARDANDO_RETIRADA, S.ATIVA, S.DEVOLUCAO_ATRASADA)
TRANSICOES_LOCACAO: dict[str, set[str]] = {
    S.RASCUNHO: {S.AGUARDANDO_RETIRADA, S.CANCELADA},
    S.AGUARDANDO_RETIRADA: {S.ATIVA, S.CANCELADA},
    S.ATIVA: {S.DEVOLUCAO_ATRASADA, S.ENCERRADA, S.CANCELADA},
    S.DEVOLUCAO_ATRASADA: {S.ATIVA, S.ENCERRADA, S.CANCELADA},
    S.ENCERRADA: set(),
    S.CANCELADA: set(),
}


class FormaPagamento(models.TextChoices):
    PIX = "pix", "Pix"
    PIX_AUTOMATICO = "pix_automatico", "Pix automático"
    CARTAO = "cartao", "Cartão"
    BOLETO = "boleto", "Boleto"
    DINHEIRO = "dinheiro", "Dinheiro"


class ParcelamentoMensal(models.TextChoices):
    A_VISTA = "a_vista", "À vista"
    QUATRO_SEMANAIS = "quatro_semanais", "4 parcelas semanais"
    # VEI-12: o mensal em "2 quinzenais", a cada 15 dias do começo de cada mês (LOC-05).
    DUAS_QUINZENAIS = "duas_quinzenais", "2 parcelas quinzenais"


# Em quantas parcelas o mês se divide e de quantos em quantos dias elas vencem (LOC-05, VEI-12).
PARTES_DO_MES: dict[str, tuple[int, int]] = {
    ParcelamentoMensal.QUATRO_SEMANAIS: (4, 7),
    ParcelamentoMensal.DUAS_QUINZENAIS: (2, 15),
}


class StatusDesconto(models.TextChoices):
    """Pedido `APR-01` do desconto acima do limite (`LOC-03`) e `APR-02` do cancelamento
    (`LOC-12`). Vazio: sem pedido."""

    PENDENTE = "pendente", "Pendente"
    APROVADO = "aprovado", "Aprovado"
    RECUSADO = "recusado", "Recusado"
    CANCELADO = "cancelado", "Cancelado"


class Locacao(ModeloComCodigo, MaquinaDeEstados, ModeloBase):
    PREFIXO_CODIGO: ClassVar[str] = "LOC"

    filial = models.ForeignKey("filiais.Filial", on_delete=models.PROTECT, related_name="+")
    cliente = models.ForeignKey("clientes.Cliente", on_delete=models.PROTECT, related_name="+")
    veiculo = models.ForeignKey("veiculos.Veiculo", on_delete=models.PROTECT, related_name="+")
    vendedor = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")
    periodicidade = models.CharField(max_length=10, choices=Periodicidade.choices)
    plano_especial = models.ForeignKey(
        PlanoEspecial, on_delete=models.PROTECT, null=True, blank=True, related_name="locacoes"
    )
    periodos = models.PositiveSmallIntegerField(default=1)
    inicio = models.DateTimeField()
    fim_previsto = models.DateTimeField()
    devolvida_em = models.DateTimeField(null=True, blank=True)
    # Preço do período pela tabela ou pelo plano de preço fixo, sem descontos; congelado na
    # confirmação (LOC-15). Base de LOC-12.
    valor_periodo_centavos = CentavosField(default=0)
    diaria_centavos = CentavosField(default=0)  # base de LOC-10 e da multa mínima (LOC-12)
    caucao_centavos = CentavosField(default=0)  # LOC-04
    precos_de = models.DateField(null=True, blank=True)  # data da tabela congelada
    desconto_pct = PercentualField(default=Decimal("0.00"))  # o que vale nas parcelas
    desconto_pedido_pct = PercentualField(null=True, blank=True)  # APR-01
    desconto_status = models.CharField(
        max_length=10, choices=StatusDesconto.choices, blank=True, default=""
    )
    pedido_desconto_id = models.BigIntegerField(null=True, blank=True)  # ADR 0019, sem FK
    forma_pagamento = models.CharField(max_length=15, choices=FormaPagamento.choices)
    parcelamento_mensal = models.CharField(
        max_length=15, choices=ParcelamentoMensal.choices, blank=True, default=""
    )
    primeiro_vencimento = models.DateField(null=True, blank=True)
    # Formulário do rascunho: [{extra_id, quantidade}]. Na confirmação vira `ExtraLocacao`.
    extras_rascunho = models.JSONField(default=list, blank=True)
    # Último uso do rascunho, pelo relógio do domínio; com 24 h sem uso ele é cancelado.
    usado_em = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=StatusLocacao.choices, default=S.RASCUNHO)
    vistoria_saida_ok_em = models.DateTimeField(null=True, blank=True)
    contrato_assinado_em = models.DateTimeField(null=True, blank=True)
    primeiro_pagamento_em = models.DateTimeField(null=True, blank=True)
    # LOC-17: a retirada, sozinha (os três passos) ou à mão ("Registrar retirada", com motivo).
    # Na à mão, o que faltava fica como pendência da locação até se cumprir.
    retirada_em = models.DateTimeField(null=True, blank=True)
    retirada_a_mao = models.BooleanField(default=False)
    retirada_motivo = models.CharField(max_length=200, blank=True, default="")
    # Contrato não assinado 7 dias depois da retirada à mão: uma tarefa aos gerentes, uma vez.
    aviso_assinatura_retirada_em = models.DateTimeField(null=True, blank=True)
    renovacoes = models.PositiveSmallIntegerField(default=0)  # LOC-08
    cancelada_em = models.DateTimeField(null=True, blank=True)
    motivo_cancelamento = models.TextField(blank=True, default="")
    km_saida = models.PositiveIntegerField(null=True, blank=True)
    encerramento_antecipado_aprovado_em = models.DateTimeField(null=True, blank=True)
    multa_encerramento_centavos = CentavosField(null=True, blank=True)
    # Pedido `APR-02` (LOC-12), como o do desconto: vazio sem pedido; sem FK (ADR 0019).
    cancelamento_status = models.CharField(
        max_length=10, choices=StatusDesconto.choices, blank=True, default=""
    )
    pedido_cancelamento_id = models.BigIntegerField(null=True, blank=True)
    cancelamento_data = models.DateField(null=True, blank=True)  # dia do encerramento
    cancelamento_forma = models.CharField(max_length=15, blank=True, default="")  # da devolução
    # LOC-13: semanas (ou diárias) não usadas, a creditar no acerto da devolução (T-016). No
    # mensal em 4 semanais, menos as parcelas canceladas: é um saldo e pode ser negativo.
    credito_encerramento_centavos = CentavosComSinalField(null=True, blank=True)
    # LOC-08: o atraso já corrido quando a locação é renovada depois do prazo; continua cobrado.
    atraso_anterior_dias = models.PositiveSmallIntegerField(default=0)
    atraso_anterior_centavos = CentavosField(default=0)
    # LOC-16 (T-420, ADR 0037): o tipo e o plano de compra congelado na confirmação (LOC-15).
    tipo = models.CharField(max_length=16, choices=TipoLocacao.choices, default=TipoLocacao.COMUM)
    plano_compra = models.ForeignKey(
        PlanoCompra, on_delete=models.PROTECT, null=True, blank=True, related_name="locacoes"
    )
    compra_parcelas = models.PositiveSmallIntegerField(null=True, blank=True)
    compra_valor_parcela_centavos = CentavosField(null=True, blank=True)
    quitada_em = models.DateTimeField(null=True, blank=True)
    encerrada_por_atraso = models.BooleanField(default=False)
    # ADR 0041, item 5: o plano do veículo e as regras dele, congelados na confirmação (LOC-15).
    # Nulos ou com padrão nas locações de antes, que seguem com os valores delas.
    plano_veiculo = models.ForeignKey(
        "veiculos.PlanoVeiculo",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="locacoes",
    )
    # LOC-16, VEN-29 (T-543): a locação com intenção de compra gerada pela venda, com as condições
    # da proposta (VEN-30) congeladas nos `compra_*`, sem plano de compra.
    compra_da_venda = models.BooleanField(default=False)
    plano_compra_veiculo = models.ForeignKey(
        "veiculos.PlanoCompraVeiculo",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="locacoes",
    )
    caucao_parcelas = models.PositiveSmallIntegerField(default=1)  # LOC-04
    franquia_km = models.PositiveIntegerField(null=True, blank=True)  # VEI-12; nulo = livre
    km_excedente_centavos = CentavosField(default=0)  # só guardado (VEI-14, padrão B)
    desconto_sem_aprovacao_pct = PercentualField(null=True, blank=True)  # LOC-03; nulo = 5.00
    multa_minima_centavos = CentavosField(null=True, blank=True)  # LOC-12; nulo = a diária
    prazo_devolucao_caucao_dias = models.PositiveSmallIntegerField(null=True, blank=True)
    compra_entrada_centavos = CentavosField(null=True, blank=True)  # LOC-16
    compra_adicional_centavos = CentavosField(null=True, blank=True)
    compra_valor_venda_centavos = CentavosField(null=True, blank=True)  # VEI-16
    compra_juros_mes_pct = PercentualField(null=True, blank=True)

    TRANSICOES: ClassVar[dict[str, set[str]]] = TRANSICOES_LOCACAO
    REGRA_TRANSICAO: ClassVar[str] = "transicao_locacao"

    class Meta:
        verbose_name = "locação"
        verbose_name_plural = "locações"
        ordering = ["-numero"]
        indexes = [
            models.Index(fields=["filial", "status"], name="locacao_filial_status"),
            models.Index(fields=["status", "fim_previsto"], name="locacao_status_fim"),
            models.Index(fields=["cliente", "filial"], name="locacao_cliente_filial"),
            models.Index(fields=["veiculo"], name="locacao_veiculo"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["veiculo"],
                condition=models.Q(status__in=ABERTAS),
                name="uma_locacao_aberta_por_veiculo",
            ),
            models.CheckConstraint(
                condition=models.Q(fim_previsto__gt=models.F("inicio")),
                name="locacao_fim_depois_do_inicio",
            ),
            models.CheckConstraint(
                condition=models.Q(caucao_parcelas__gte=1, caucao_parcelas__lte=12),
                name="locacao_caucao_parcelas_1_a_12",
            ),
            # LOC-16 (modelo de dados, item 13): os campos da compra só no tipo dela; fora do
            # rascunho, congelados; sem desconto; `quitada_em` só na encerrada.
            models.CheckConstraint(
                condition=(
                    models.Q(
                        tipo="comum",
                        plano_compra__isnull=True,
                        plano_compra_veiculo__isnull=True,
                        compra_parcelas__isnull=True,
                        compra_valor_parcela_centavos__isnull=True,
                        quitada_em__isnull=True,
                        encerrada_por_atraso=False,
                    )
                    | (
                        models.Q(tipo="intencao_compra", desconto_pct=Decimal("0.00"))
                        # ADR 0041, item 2: as antigas têm o plano da categoria; as novas, o
                        # do veículo.
                        & (
                            models.Q(plano_compra__isnull=False)
                            | models.Q(plano_compra_veiculo__isnull=False)
                            | models.Q(compra_da_venda=True)
                        )
                        & (
                            models.Q(status="rascunho")
                            | models.Q(
                                compra_parcelas__isnull=False,
                                compra_valor_parcela_centavos__isnull=False,
                            )
                        )
                        & (models.Q(quitada_em__isnull=True) | models.Q(status="encerrada"))
                    )
                ),
                name="locacao_tipo_campos",
            ),
        ]

    def __str__(self) -> str:
        return self.codigo


class ExtraLocacao(ModeloBase):
    """LOC-02: valor do cadastro congelado na confirmação."""

    locacao = models.ForeignKey(Locacao, on_delete=models.PROTECT, related_name="extras")
    extra = models.ForeignKey("veiculos.Extra", on_delete=models.PROTECT, related_name="+")
    nome = models.CharField(max_length=60)
    quantidade = models.PositiveSmallIntegerField(default=1)
    valor_centavos = CentavosField()
    cobranca = models.CharField(max_length=12)  # por_periodo ou unica, como no cadastro

    # Nome do extra, não de pessoa (R-02 da T-050).
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"inteiro": ["nome"]}

    class Meta:
        verbose_name = "extra da locação"
        verbose_name_plural = "extras da locação"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.locacao_id}: {self.nome} × {self.quantidade}"


class TrechoLocacao(ModeloBase):
    """Cada veículo da locação (LOC-09). Um trecho aberto por vez."""

    locacao = models.ForeignKey(Locacao, on_delete=models.PROTECT, related_name="trechos")
    veiculo = models.ForeignKey("veiculos.Veiculo", on_delete=models.PROTECT, related_name="+")
    inicio = models.DateTimeField()
    fim = models.DateTimeField(null=True, blank=True)
    valor_periodo_centavos = CentavosField()
    diaria_centavos = CentavosField()

    class Meta:
        verbose_name = "trecho da locação"
        verbose_name_plural = "trechos da locação"
        ordering = ["inicio", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["locacao"],
                condition=models.Q(fim__isnull=True),
                name="um_trecho_aberto_por_locacao",
            )
        ]

    def __str__(self) -> str:
        return f"{self.locacao_id}: {self.veiculo_id}"


class StatusTroca(models.TextChoices):
    PENDENTE = "pendente", "Pendente"
    CONCLUIDA = "concluida", "Concluída"
    CANCELADA = "cancelada", "Cancelada"


class TrocaVeiculo(MaquinaDeEstados, ModeloBase):
    """LOC-09: a devolução do veículo antigo e a saída do novo, na mesma locação. Pendente até as
    duas vistorias serem concluídas. Uma pendente por locação."""

    locacao = models.ForeignKey(Locacao, on_delete=models.PROTECT, related_name="trocas")
    veiculo_antigo = models.ForeignKey(
        "veiculos.Veiculo", on_delete=models.PROTECT, related_name="+"
    )
    veiculo_novo = models.ForeignKey("veiculos.Veiculo", on_delete=models.PROTECT, related_name="+")
    motivo = models.TextField()
    status = models.CharField(max_length=10, choices=StatusTroca.choices, default="pendente")
    pedida_por = models.ForeignKey(
        "contas.Usuario", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # As vistorias ficam em `vistorias`, acima de `locacoes` (ADR 0011): só os ids, sem FK.
    vistoria_devolucao_id = models.BigIntegerField(null=True, blank=True)
    vistoria_saida_id = models.BigIntegerField(null=True, blank=True)
    # A diferença de caução cobrada na troca, quando a nova categoria pede mais (LOC-09).
    conta_caucao_id = models.BigIntegerField(null=True, blank=True)
    # O preço da nova categoria no dia do pedido (LOC-09, LOC-15): a diferença de caução, as
    # parcelas refeitas e a conclusão saem dele, mesmo que a tabela mude até lá.
    valor_periodo_centavos = CentavosField(default=0)  # sem descontos, como na locação
    diaria_centavos = CentavosField(default=0)
    caucao_centavos = CentavosField(default=0)
    preco_do_dia = models.DateField(null=True, blank=True)  # data local da filial
    # A diferença do período em curso, guardada na conclusão (LOC-09, DEV-01). Sem período em
    # curso (no dia do fim previsto ou depois), as datas ficam nulas e a diferença é 0.
    concluida_em = models.DateTimeField(null=True, blank=True)
    periodo_inicio = models.DateField(null=True, blank=True)
    periodo_fim = models.DateField(null=True, blank=True)
    dias_do_periodo = models.PositiveIntegerField(default=0)
    dias_restantes = models.PositiveIntegerField(default=0)
    periodo_antigo_centavos = CentavosField(default=0)  # com os descontos do período
    periodo_novo_centavos = CentavosField(default=0)
    ja_refeito_centavos = CentavosComSinalField(default=0)  # mensal em 4 semanais
    diferenca_centavos = CentavosComSinalField(default=0)  # positivo cobra, negativo é crédito
    cancelada_em = models.DateTimeField(null=True, blank=True)
    cancelada_por = models.ForeignKey(
        "contas.Usuario", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    motivo_cancelamento = models.TextField(blank=True, default="")

    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        StatusTroca.PENDENTE: {StatusTroca.CONCLUIDA, StatusTroca.CANCELADA},
        StatusTroca.CONCLUIDA: set(),
        StatusTroca.CANCELADA: set(),
    }
    REGRA_TRANSICAO: ClassVar[str] = "transicao_troca"

    class Meta:
        verbose_name = "troca de veículo"
        verbose_name_plural = "trocas de veículo"
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["locacao"],
                condition=models.Q(status="pendente"),
                name="uma_troca_pendente_por_locacao",
            )
        ]

    def __str__(self) -> str:
        return f"{self.locacao_id}: {self.veiculo_antigo_id} → {self.veiculo_novo_id}"
