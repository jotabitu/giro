"""Entrada e saída das vendas (`docs/api/vendas.md`): a venda da quitação (T-420) e o fluxo de
balcão das fases 1a e 1b da T-502 (ADR 0042, item 14)."""

from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.contratos.api.serializers import ContratoResumoSerializer
from apps.financeiro.models import StatusConta

from ..models import (
    DescontoPor,
    FormaVenda,
    OrigemVenda,
    SituacaoAprovacao,
    StatusVenda,
    TipoContrato,
)
from ..services import Acao

PCT = {"max_digits": 5, "decimal_places": 2, "min_value": Decimal("0")}


class RefDaVendaSerializer(serializers.Serializer[Any]):
    class Meta:
        ref_name = "RefDaVenda"

    id = serializers.IntegerField()
    nome = serializers.CharField()


class VeiculoDaVendaSerializer(serializers.Serializer[Any]):
    class Meta:
        ref_name = "VeiculoDaVenda"

    id = serializers.IntegerField()
    placa = serializers.CharField()
    modelo = serializers.CharField()


class LocacaoDaVendaSerializer(serializers.Serializer[Any]):
    class Meta:
        ref_name = "LocacaoDaVenda"

    id = serializers.IntegerField()
    codigo = serializers.CharField()


class InteressadoSerializer(serializers.Serializer[Any]):
    class Meta:
        ref_name = "InteressadoDaVenda"

    nome = serializers.CharField(max_length=150)
    celular = serializers.CharField(max_length=20)


class TransferenciaSerializer(serializers.Serializer[Any]):
    feita_em = serializers.DateField(allow_null=True)
    registrada_por = RefDaVendaSerializer(allow_null=True)
    pendente = serializers.BooleanField()


class AcaoDaVendaSerializer(serializers.Serializer[Any]):
    permitido = serializers.BooleanField()
    motivo = serializers.CharField(allow_null=True)


class VendaDoInteressadoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    codigo = serializers.CharField()
    veiculo = serializers.CharField(help_text='"Honda Biz 125"')


class JanelaApagarDadosSerializer(serializers.Serializer[Any]):
    titulo = serializers.CharField()
    texto = serializers.CharField(help_text="com o nome do interessado")
    vendas = VendaDoInteressadoSerializer(many=True)
    em_andamento = serializers.CharField(
        allow_null=True, help_text="a frase da venda em andamento; null sem nenhuma"
    )
    aviso = serializers.CharField()


class AcaoApagarDadosSerializer(AcaoDaVendaSerializer):
    janela = JanelaApagarDadosSerializer(
        allow_null=True, help_text="só no detalhe e com `permitido`; null na lista"
    )


class PessoaDaTrocaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    texto = serializers.CharField(
        help_text='"Carlos Lima passa a ser o vendedor desta venda e recebe a comissão dela."'
    )
    atual = serializers.BooleanField(help_text="o vendedor de agora: o botão fica desligado")


class JanelaTrocarVendedorSerializer(serializers.Serializer[Any]):
    titulo = serializers.CharField()
    texto = serializers.CharField(help_text="a frase antes de escolher (sem nome)")
    pessoas = PessoaDaTrocaSerializer(many=True)
    botao = serializers.CharField()


class AcaoTrocarVendedorSerializer(AcaoDaVendaSerializer):
    janela = JanelaTrocarVendedorSerializer(
        allow_null=True, help_text="só no detalhe e com `permitido`; null na lista"
    )


class AcoesDaVendaSerializer(serializers.Serializer[Any]):
    editar = serializers.BooleanField()
    enviar = serializers.BooleanField()
    registrar_resposta = serializers.BooleanField()
    pedir_aprovacao = serializers.BooleanField()
    perder = serializers.BooleanField()
    cancelar = serializers.BooleanField()
    registrar_transferencia = serializers.BooleanField()
    # Fase 1b (VEN-15, VEN-19): a etapa "Assinatura".
    preparar_assinatura = serializers.BooleanField()
    cancelar_assinatura = serializers.BooleanField()
    copiar_link_contrato = serializers.BooleanField()
    reenviar_contrato = serializers.BooleanField()
    # T-543 (VEN-29): "Gerar locação" e a seção "Modalidade" da venda já salva.
    gerar_locacao = serializers.BooleanField()
    mudar_modalidade = serializers.BooleanField()
    # T-483 (VEN-28): a venda do site sem vendedor.
    assumir = AcaoDaVendaSerializer()
    # T-483 (VEN-28, AUD-06): "Apagar dados do interessado", do administrador.
    apagar_dados_interessado = AcaoApagarDadosSerializer()
    # T-483 (VEN-28): "Trocar vendedor", do gerente e do administrador.
    trocar_vendedor = AcaoTrocarVendedorSerializer()


class OrigemSiteSerializer(serializers.Serializer[Any]):
    texto = serializers.CharField(help_text='"Contato pelo site em 07 out, 10:15" (VEN-28)')


class VendaSerializer(serializers.Serializer[Any]):
    """O item da lista."""

    id = serializers.IntegerField()
    codigo = serializers.CharField()
    status = serializers.ChoiceField(choices=StatusVenda.choices)
    origem = serializers.ChoiceField(choices=OrigemVenda.choices)
    origem_rotulo = serializers.CharField()
    tipo_contrato = serializers.ChoiceField(
        choices=TipoContrato.choices,
        help_text="VEN-29: a etiqueta do tipo de contrato, outra coisa que a origem.",
    )
    tipo_contrato_rotulo = serializers.CharField(help_text='"Venda" ou "Locação com compra".')
    # VEN-01 (T-543): travado quando veio do veículo; quem digitou, quando não veio.
    preco_tabela_travado = serializers.BooleanField()
    preco_tabela_digitado_por = RefDaVendaSerializer(allow_null=True)
    modalidade = serializers.ChoiceField(choices=["venda", "locacao_compra"])  # VEN-29
    condicoes_compra = serializers.JSONField(
        allow_null=True, help_text="VEN-30: as condições da locação com compra; nulo na venda."
    )
    parcelamento = serializers.JSONField(
        allow_null=True,
        help_text="VEN-04 (T-544): o parcelamento gravado da entrada + parcelas, com"
        " `juros_confirmados`; nulo nas outras formas e na locação com compra.",
    )
    motivo_cancelamento = serializers.CharField(
        allow_null=True, help_text="Na cancelada (VEN-29: a locação encerrada antes do fim)."
    )
    descricao = serializers.CharField()
    cliente = RefDaVendaSerializer(allow_null=True)
    interessado = InteressadoSerializer(allow_null=True)
    comprador_nome = serializers.CharField()
    comprador_celular = serializers.CharField(
        help_text="VEN-16: só dígitos, do cliente ou do interessado; vazio sem celular"
    )
    veiculo = VeiculoDaVendaSerializer()
    filial = RefDaVendaSerializer()
    vendedor = RefDaVendaSerializer(allow_null=True)
    locacao = LocacaoDaVendaSerializer(allow_null=True)
    valor = serializers.IntegerField()
    preco_final_centavos = serializers.IntegerField()
    forma = serializers.CharField()
    forma_texto = serializers.CharField()
    situacao_texto = serializers.CharField()
    motivo_perda = serializers.CharField(allow_null=True)
    proposta_enviada_em = serializers.DateTimeField(allow_null=True)
    proposta_vence_em = serializers.DateField(allow_null=True)
    ultimo_contato_em = serializers.DateTimeField(allow_null=True)
    perdida_em = serializers.DateTimeField(allow_null=True)
    vendida_em = serializers.DateTimeField(allow_null=True)
    comissao_centavos = serializers.IntegerField(allow_null=True)
    transferencia = TransferenciaSerializer()
    contrato_pdf_disponivel = serializers.BooleanField(
        help_text="O contrato da venda tem PDF (o mesmo `contrato.pdf_disponivel` do detalhe)."
    )
    origem_site = OrigemSiteSerializer(
        allow_null=True, help_text="VEN-28: a venda nasceu do formulário da vitrine"
    )
    nome_no_site = serializers.CharField(
        allow_null=True, help_text="VEN-28: o nome digitado, só quando difere do cadastro"
    )
    acoes = AcoesDaVendaSerializer()


class PrecoTabelaSobeSerializer(serializers.Serializer[Any]):
    """VEN-02 (T-545, ponto 4B): o preço de tabela que o preço final digitado sobe."""

    de_centavos = serializers.IntegerField(allow_null=True, help_text="Nulo sem preço de tabela.")
    para_centavos = serializers.IntegerField()
    veiculo_sobe = serializers.BooleanField(
        help_text="O veículo não tem valor de venda, ou tem um menor que o novo."
    )


class CalculoDaVendaSerializer(serializers.Serializer[Any]):
    """O que a API calcula (ADR 0042, item 4); a tela só mostra."""

    class Meta:
        ref_name = "CalculoDaVenda"

    preco_tabela_centavos = serializers.IntegerField()
    desconto_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    desconto_centavos = serializers.IntegerField()
    preco_final_centavos = serializers.IntegerField()
    forma = serializers.CharField()
    entrada_centavos = serializers.IntegerField(allow_null=True)
    saldo_centavos = serializers.IntegerField()
    num_parcelas = serializers.IntegerField(allow_null=True)
    juros_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    parcela_centavos = serializers.IntegerField(allow_null=True)
    ultima_parcela_centavos = serializers.IntegerField(allow_null=True)
    total_parcelas_centavos = serializers.IntegerField()
    compra = serializers.JSONField(
        allow_null=True, required=False, help_text="VEN-30: a conta da locação com compra."
    )
    parcelamento = serializers.JSONField(
        allow_null=True,
        required=False,
        help_text="VEN-04 (T-544): a conta da entrada + parcelas; nula nas outras formas.",
    )
    comissao_centavos = serializers.IntegerField()
    comissao_pct = serializers.DecimalField(
        max_digits=5, decimal_places=2, help_text="FIN-09: o percentual da comissão (3,00)"
    )
    precisa_aprovacao = serializers.BooleanField()
    limite_desconto_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    # VEN-02 (T-545): qual dos dois foi digitado e, ao vivo, o preço de tabela que sobe (4B).
    desconto_por = serializers.ChoiceField(
        choices=DescontoPor.choices,
        help_text="VEN-02 (T-545): `preco_final` quando o preço final foi o digitado; o"
        " `desconto_pct` é então só exibição, com 2 casas para cima.",
    )
    preco_tabela_sobe = PrecoTabelaSobeSerializer(
        allow_null=True,
        help_text="VEN-02 (T-545, ponto 4B): o preço final acima da tabela, ao vivo no `simular`;"
        " nulo fora disso e no detalhe.",
    )
    aviso_preco_tabela = serializers.CharField(
        allow_null=True,
        help_text='"O preço de tabela passa a R$ 23.000,00, e o valor de venda do veículo também."',
    )


class AprovacaoDaVendaSerializer(serializers.Serializer[Any]):
    situacao = serializers.ChoiceField(choices=SituacaoAprovacao.choices)
    pedido_id = serializers.IntegerField(allow_null=True)
    desconto_pedido_pct = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)
    desconto_aprovado_pct = serializers.DecimalField(
        max_digits=5, decimal_places=2, allow_null=True
    )
    desconto_aprovado_centavos = serializers.IntegerField(
        allow_null=True, help_text="APR-01 (T-545): o desconto aprovado em reais."
    )
    motivo_recusa = serializers.CharField(allow_null=True)
    texto = serializers.CharField(allow_null=True)


class ContratoDaVendaSerializer(ContratoResumoSerializer):
    class Meta:
        ref_name = "ContratoDaVenda"

    situacao_texto = serializers.CharField()
    enviado_para = serializers.CharField(
        allow_null=True,
        help_text="O e-mail do cliente para onde o link foi. O suporte vê mascarado (AUD-09).",
    )
    enviado_texto = serializers.CharField(
        allow_null=True,
        help_text='"Contrato enviado · 07 out, 10:20 · diego@exemplo.com.br". Nulo antes do envio.',
    )


class ContaEntradaSerializer(serializers.Serializer[Any]):
    """A entrada (ou o total à vista) em Contas a receber (VEN-15): "Entrada de R$ 5.000,00",
    "Aguardando pagamento · vence hoje"."""

    class Meta:
        ref_name = "ContaEntradaDaVenda"

    id = serializers.IntegerField()
    status = serializers.ChoiceField(choices=StatusConta.choices)
    valor_centavos = serializers.IntegerField()
    vencimento = serializers.DateField()
    rotulo = serializers.CharField()
    texto = serializers.CharField(help_text='"Paga em 07 out, 11:02 · Pix" quando paga.')
    pago_em = serializers.DateTimeField(allow_null=True)
    forma_texto = serializers.CharField(
        allow_null=True, help_text='A forma do pagamento ("Pix"). Nula antes de pagar.'
    )


class DocumentosDaVendaSerializer(serializers.Serializer[Any]):
    """A etapa "Documentos" (VEN-14, VEN-19): as pendências do cadastro (`CLI-03`, os códigos
    de `clientes`) e o texto pronto do cliente bloqueado ou inativo (`CLI-05`)."""

    class Meta:
        ref_name = "DocumentosDaVenda"

    pendencias = serializers.ListField(child=serializers.CharField())
    # Texto, não enum: a lista `critica`/`alerta` colidiria com o `GravidadeEnum` do painel.
    gravidade = serializers.CharField(
        allow_null=True, help_text="`critica` (CLI-05) ou `alerta` (CLI-03)"
    )
    texto = serializers.CharField(allow_null=True)
    pode_preparar = serializers.BooleanField()


class VendaDetalheSerializer(VendaSerializer):
    calculo = CalculoDaVendaSerializer(allow_null=True)
    condicoes_texto = serializers.CharField(
        allow_null=True, help_text='VEN-30: "entrada + 104× semanais de R$ 191,01".'
    )
    preco_tabela_digitado_texto = serializers.CharField(
        allow_null=True, help_text='VEN-01: "Preço de tabela digitado por Bruna Alves".'
    )
    # VEN-02 (T-545, ponto 4B): quem subiu o preço de tabela pelo preço final acima dele.
    preco_tabela_aumentado_por = RefDaVendaSerializer(allow_null=True)
    preco_tabela_aumentado_texto = serializers.CharField(
        allow_null=True,
        help_text='VEN-02 (T-545): "Preço de tabela aumentado por Bruna Alves na VEN-0177".',
    )
    aprovacao = AprovacaoDaVendaSerializer(allow_null=True)
    # Fase 1b (VEN-15, VEN-19): assinatura e entrada, com os textos prontos.
    contrato = ContratoDaVendaSerializer(allow_null=True)
    conta_entrada = ContaEntradaSerializer(allow_null=True)
    documentos = DocumentosDaVendaSerializer(allow_null=True)
    perder_texto = serializers.CharField(allow_null=True)
    conclusao_texto = serializers.CharField(allow_null=True)
    envio_texto = serializers.CharField(
        allow_null=True,
        help_text=(
            'VEN-19 (T-503): o texto do envio em `proposta` ("Proposta enviada para ... Sem '
            'resposta do cliente, ela vence em 14 out.") e em `negociacao` (só a primeira '
            "frase), ou a variante sem e-mail; nulo nos outros estados"
        ),
    )


class VendaCriadaSerializer(VendaDetalheSerializer):
    """`POST /api/vendas/` (T-503, VEN-15, VEN-19): o detalhe e, com `acao=enviar`, o mesmo
    `email_enviado` e `texto` do `POST /enviar/`; nas outras ações, nulos."""

    email_enviado = serializers.BooleanField(allow_null=True)
    texto = serializers.CharField(allow_null=True)


class ListaDeVendasSerializer(serializers.Serializer[Any]):
    proximo = serializers.CharField(allow_null=True)
    anterior = serializers.CharField(allow_null=True)
    resultados = VendaSerializer(many=True)


class TransferenciaEntradaSerializer(serializers.Serializer[Any]):
    feita_em = serializers.DateField()


# --- Entrada do fluxo de balcão (T-502, fase 1a) ---


class CondicoesCompraSerializer(serializers.Serializer[Any]):
    """VEN-30 (T-543): as condições da locação com compra na proposta."""

    class Meta:
        ref_name = "CondicoesCompraEntrada"

    periodicidade = serializers.ChoiceField(
        choices=["diaria", "semanal", "quinzenal", "mensal"], required=False, allow_null=True
    )
    parcelas = serializers.IntegerField(required=False, allow_null=True)
    entrada_centavos = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    modo = serializers.ChoiceField(choices=["calcular", "digitar"], required=False, allow_null=True)
    juros_mes_pct = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True, min_value=0
    )
    parcela_moto_centavos = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    adicional_centavos = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    caucao_centavos = serializers.IntegerField(required=False, allow_null=True, min_value=0)


class ParcelamentoSerializer(serializers.Serializer[Any]):
    """VEN-04 (T-544): a entrada + parcelas da venda normal, com as chaves de `condicoes_compra`
    sem adicional e caução. No `calcular`, `juros_mes_pct`; no `digitar`, `parcela_centavos`."""

    class Meta:
        ref_name = "ParcelamentoEntrada"

    periodicidade = serializers.ChoiceField(
        choices=["diaria", "semanal", "quinzenal", "mensal"], required=False, allow_null=True
    )
    parcelas = serializers.IntegerField(required=False, allow_null=True)
    entrada_centavos = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    modo = serializers.ChoiceField(choices=["calcular", "digitar"], required=False, allow_null=True)
    juros_mes_pct = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True, min_value=0
    )
    parcela_centavos = serializers.IntegerField(required=False, allow_null=True, min_value=0)


class PropostaSerializer(serializers.Serializer[Any]):
    """Os campos da proposta que a pessoa digita (VEN-02, VEN-03, VEN-04)."""

    forma = serializers.ChoiceField(choices=FormaVenda.choices, required=False, allow_blank=True)
    desconto_pct = serializers.DecimalField(required=False, **PCT)  # type: ignore[arg-type]
    # VEN-02 (T-545, ponto 3A): o preço final digitado, no lugar do desconto; um ou outro.
    preco_final_centavos = serializers.IntegerField(
        required=False,
        allow_null=True,
        help_text="VEN-02 (T-545): o preço final digitado, no lugar do `desconto_pct`.",
    )
    # VEN-04 (T-544): a entrada e as parcelas vêm no `parcelamento`; soltos, 400.
    entrada_centavos = serializers.IntegerField(
        required=False, allow_null=True, help_text='Saiu na T-544: 400 "Use o parcelamento."'
    )
    num_parcelas = serializers.IntegerField(
        required=False, allow_null=True, help_text='Saiu na T-544: 400 "Use o parcelamento."'
    )
    parcelamento = ParcelamentoSerializer(required=False, allow_null=True)
    # VEN-01 (T-543): só quando o veículo não tem valor de venda.
    preco_tabela_centavos = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    # VEN-29, VEN-30 (T-543): a modalidade, as condições e a confirmação dos juros acima de 1%.
    modalidade = serializers.ChoiceField(choices=["venda", "locacao_compra"], required=False)
    condicoes_compra = CondicoesCompraSerializer(required=False, allow_null=True)
    confirmar_juros = serializers.BooleanField(required=False)

    def validate_preco_final_centavos(self, valor: int | None) -> int | None:
        return validar_preco_final(valor)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        return um_ou_outro(attrs)


def validar_preco_final(valor: int | None) -> int | None:
    """VEN-02 (T-545, CA-545-08): o preço final digitado é maior que zero."""
    if valor is not None and valor <= 0:
        raise serializers.ValidationError("Informe o preço final.")
    return valor


def um_ou_outro(attrs: dict[str, Any]) -> dict[str, Any]:
    """VEN-02 (T-545, ponto 3A): a tela manda só o último digitado."""
    if attrs.get("preco_final_centavos") is not None and attrs.get("desconto_pct") is not None:
        raise serializers.ValidationError(
            {"preco_final_centavos": ["Mande o desconto ou o preço final, não os dois."]}
        )
    return attrs


class SimularVendaSerializer(PropostaSerializer):
    """`venda_id` (a venda que se edita) ou `veiculo_id` (a Nova venda)."""

    venda_id = serializers.IntegerField(required=False)
    veiculo_id = serializers.IntegerField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs.get("venda_id") and not attrs.get("veiculo_id"):
            raise serializers.ValidationError({"veiculo_id": ["Escolha um veículo à venda."]})
        return super().validate(attrs)


class SimulacaoSerializer(CalculoDaVendaSerializer):
    class Meta:
        ref_name = "SimulacaoDaVenda"

    preco_tabela_centavos = serializers.IntegerField(allow_null=True)
    preco_tabela_travado = serializers.BooleanField()  # VEN-01 (T-543)
    aviso_preco = serializers.CharField(allow_null=True)
    erros = serializers.DictField(child=serializers.ListField(child=serializers.CharField()))


class CriarVendaSerializer(PropostaSerializer):
    veiculo_id = serializers.IntegerField()
    cliente_id = serializers.IntegerField(required=False, allow_null=True)
    interessado = InteressadoSerializer(required=False, allow_null=True)
    acao = serializers.ChoiceField(choices=list(Acao.TODAS))
    motivo = serializers.CharField(max_length=300, required=False, allow_blank=True)


class EditarVendaSerializer(PropostaSerializer):
    cliente_id = serializers.IntegerField(required=False, allow_null=True)
    interessado = InteressadoSerializer(required=False, allow_null=True)


class RespostaSerializer(serializers.Serializer[Any]):
    nota = serializers.CharField(max_length=300, required=False, allow_blank=True)


class PedirAprovacaoSerializer(serializers.Serializer[Any]):
    """O desconto em percentual ou o preço final digitado (T-545); sem nenhum dos dois, vale o
    gravado na venda."""

    desconto_pct = serializers.DecimalField(required=False, **PCT)  # type: ignore[arg-type]
    preco_final_centavos = serializers.IntegerField(
        required=False, allow_null=True, help_text="VEN-02 (T-545): o preço final digitado."
    )
    motivo = serializers.CharField(max_length=300, required=False, allow_blank=True)
    confirmar_juros = serializers.BooleanField(required=False)  # VEN-30 (T-543)

    def validate_preco_final_centavos(self, valor: int | None) -> int | None:
        return validar_preco_final(valor)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        return um_ou_outro(attrs)


class ConfirmarJurosSerializer(serializers.Serializer[Any]):
    """VEN-30 (T-543): `POST /enviar/` e `POST /locacao/`; só pesa com juros acima de 1%."""

    confirmar_juros = serializers.BooleanField(required=False)


class LocacaoGeradaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    codigo = serializers.CharField()
    link = serializers.CharField(help_text='"/locacoes/2910"')


class GerarLocacaoRespostaSerializer(serializers.Serializer[Any]):
    """`POST /api/vendas/{id}/locacao/` (VEN-29, T-543)."""

    venda = VendaDetalheSerializer()
    locacao = LocacaoGeradaSerializer()


class PerderSerializer(serializers.Serializer[Any]):
    motivo = serializers.CharField(max_length=200, required=False, allow_blank=True)


class VendaEnviadaSerializer(serializers.Serializer[Any]):
    """VEN-15, VEN-19 (fase 1c): `email_enviado` falso sem e-mail no cadastro; `texto` pronto
    para a tela."""

    email_enviado = serializers.BooleanField()
    texto = serializers.CharField(
        help_text=(
            '"Proposta enviada para diego@exemplo.com em 07 out. Sem resposta do cliente, ela '
            'vence em 14 out." ou a variante sem e-mail'
        )
    )
    venda = VendaDetalheSerializer()


class TrocarVendedorSerializer(serializers.Serializer[Any]):
    """VEN-28: o vendedor novo, ativo e da filial da venda (validado no serviço)."""

    vendedor_id = serializers.IntegerField(
        error_messages={"invalid": "Escolha uma pessoa ativa que vende nesta filial."}
    )


class ApagarDadosInteressadoSerializer(serializers.Serializer[Any]):
    motivo = serializers.CharField(required=False, allow_blank=True)


class DadosApagadosSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField(help_text='"Dados do interessado apagados em 2 vendas."')
    venda = VendaDetalheSerializer()


class VendedorTrocadoSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField(help_text='"Vendedor trocado para Mariana Costa."')
    venda = VendaDetalheSerializer()


# --- Seção "Modalidade" da Nova venda (VEN-29, T-523) ---


class OpcaoDeModalidadeSerializer(serializers.Serializer[Any]):
    valor = serializers.ChoiceField(
        choices=[("venda", "Venda normal"), ("locacao_compra", "Locação com intenção de compra")]
    )
    rotulo = serializers.CharField()
    ajuda = serializers.CharField()


class ModalidadesSerializer(serializers.Serializer[Any]):
    mostrar = serializers.BooleanField(
        help_text="Falso com a LOC-18 desligada: a seção não aparece."
    )
    titulo = serializers.CharField()
    padrao = serializers.CharField()
    opcoes = OpcaoDeModalidadeSerializer(many=True)
