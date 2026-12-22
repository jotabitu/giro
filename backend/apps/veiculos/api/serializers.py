"""Entrada e formato de resposta de veículos, categorias, preços e extras (docs/api/veiculos.md).

As regras (placa, chassi, categoria da filial, unicidade, transições) são conferidas no
serviço; aqui só a forma.
"""

from decimal import Decimal
from typing import Any

from rest_framework import serializers

from .. import exclusao
from ..fipe import MENSAGEM_CODIGO as MENSAGEM_CODIGO_FIPE
from ..fipe import MENSAGEM_VERSAO as MENSAGEM_VERSAO_FIPE
from ..models import (
    Combustivel,
    ComoPaga,
    Especie,
    Extra,
    FormaAceita,
    ModoParcela,
    OrigemFipe,
    Periodicidade,
    PeriodoPlano,
    SituacaoFipe,
    StatusVeiculo,
    TipoDocumento,
    TipoPlano,
    TipoVeiculo,
)
from ..services import MENSAGENS_DA_VEI_09, MOTIVOS_DE_BAIXA

# --- Entrada ---


def _mensagens(chave: str) -> dict[str, Any]:
    """A mensagem da VEI-09 para qualquer recusa de forma do campo (CA-421-07)."""
    mensagem = MENSAGENS_DA_VEI_09[chave]
    return dict.fromkeys(
        ("invalid", "min_value", "max_value", "max_string_length", "max_length", "invalid_choice"),
        mensagem,
    )


def _inteiro(chave: str, minimo: int, maximo: int) -> serializers.IntegerField:
    return serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=minimo,
        max_value=maximo,
        error_messages=_mensagens(chave),
    )


def _texto(chave: str, maximo: int | None = None) -> serializers.CharField:
    """Até `maximo` depois de tirar os espaços das pontas; os códigos (motor, rastreador) o
    serviço confere depois de tirar os espaços do meio."""
    opcoes: dict[str, Any] = {"max_length": maximo} if maximo else {}
    return serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True,
        error_messages=_mensagens(chave),
        **opcoes,
    )


class DocumentoDoVeiculoEntradaSerializer(serializers.Serializer[Any]):
    """Bloco `documento` da VEI-09 (T-421). Formato e mensagens em docs/api/veiculos.md."""

    potencia_cv = _inteiro("documento.potencia_cv", 1, 999)
    cilindrada_cc = _inteiro("documento.cilindrada_cc", 1, 9999)
    especie = serializers.ChoiceField(
        choices=Especie.choices,
        required=False,
        allow_null=True,
        allow_blank=True,
        error_messages=_mensagens("documento.especie"),
    )
    tipo = _texto("documento.tipo", 30)
    carroceria = _texto("documento.carroceria", 30)
    lotacao = _inteiro("documento.lotacao", 1, 99)
    peso_bruto_kg = _inteiro("documento.peso_bruto_kg", 1, 99999)
    numero_motor = _texto("documento.numero_motor")
    observacoes = _texto("documento.observacoes", 500)


class RastreadorEntradaSerializer(serializers.Serializer[Any]):
    numero = _texto("rastreador.numero")
    empresa = _texto("rastreador.empresa", 60)


class FipeEntradaSerializer(serializers.Serializer[Any]):
    """O bloco `fipe` (T-422, ADR 0038, item 3): `{marca_id, modelo_id}`, `{codigo_fipe}` ou,
    no atalho da ficha, `{limpar: true}`. O formato do código e a linha do catálogo são
    conferidos no serviço (item 9.1, M-01); o ano e a referência nunca vêm do cliente."""

    marca_id = serializers.IntegerField(required=False, min_value=1)
    modelo_id = serializers.IntegerField(required=False, min_value=1)
    codigo_fipe = serializers.CharField(required=False, allow_blank=True, max_length=20)
    limpar = serializers.BooleanField(required=False)


def _pontuar(erros: Any) -> Any:
    """Erro dos blocos com a chave pontuada: `{"documento.potencia_cv": [...]}` (CA-421-07)."""
    if not isinstance(erros, dict):
        return erros
    achatados: dict[str, Any] = {}
    for chave, valor in erros.items():
        if chave == "fipe" and isinstance(valor, dict):
            # T-422: os textos do produto (VEN-01), não os do DRF.
            if "codigo_fipe" in valor:
                achatados["fipe.codigo_fipe"] = [MENSAGEM_CODIGO_FIPE]
            else:
                achatados["fipe"] = [MENSAGEM_VERSAO_FIPE]
        elif chave in ("documento", "rastreador") and isinstance(valor, dict):
            achatados.update({f"{chave}.{campo}": v for campo, v in valor.items()})
        else:
            achatados[chave] = valor
    return achatados


class ComBlocosDaVei09:
    """Os blocos `documento` e `rastreador` e as `anotacoes` (VEI-09), todos opcionais. Em
    `multipart/form-data` os blocos vão achatados (`documento.potencia_cv`), e o DRF os monta."""

    def to_internal_value(self, data: Any) -> Any:
        try:
            return super().to_internal_value(data)  # type: ignore[misc]
        except serializers.ValidationError as erro:
            raise serializers.ValidationError(_pontuar(erro.detail)) from erro


class VeiculoEntradaSerializer(ComBlocosDaVei09, serializers.Serializer[Any]):
    placa = serializers.CharField(max_length=10)
    chassi = serializers.CharField(max_length=20)
    renavam = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    marca = serializers.CharField(max_length=40)
    modelo = serializers.CharField(max_length=60)
    ano_fabricacao = serializers.IntegerField()
    ano_modelo = serializers.IntegerField()
    cor = serializers.CharField(max_length=30)
    combustivel = serializers.ChoiceField(
        choices=Combustivel.choices, required=False, allow_null=True
    )
    km_atual = serializers.IntegerField(min_value=0, required=False)
    # VEI-11 (ADR 0043): obrigatório, sem padrão; a falta é 400 com a frase da regra.
    tipo_veiculo = serializers.ChoiceField(
        choices=TipoVeiculo.choices,
        error_messages={
            "required": "Escolha moto ou carro.",
            "null": "Escolha moto ou carro.",
            "blank": "Escolha moto ou carro.",
            "invalid_choice": "Escolha moto ou carro.",
        },
    )
    filial_id = serializers.IntegerField()
    capacidade_tanque_litros = serializers.DecimalField(
        max_digits=5, decimal_places=1, required=False, allow_null=True, min_value=0
    )
    valor_compra_centavos = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    data_compra = serializers.DateField(required=False, allow_null=True)
    entrou_na_frota_em = serializers.DateField(required=False)
    documento = DocumentoDoVeiculoEntradaSerializer(required=False)
    rastreador = RastreadorEntradaSerializer(required=False)
    anotacoes = _texto("anotacoes", 500)
    fipe = FipeEntradaSerializer(required=False, allow_null=True)  # T-422


class VeiculoComCrlvEntradaSerializer(VeiculoEntradaSerializer):
    """`multipart/form-data`: o cadastro e o CRLV lido pela leitura (VEI-08, ADR 0026, item 8)."""

    crlv_arquivo = serializers.FileField(required=False, allow_null=True)
    crlv_validade = serializers.DateField(required=False, allow_null=True)
    crlv_exercicio = serializers.IntegerField(
        required=False, allow_null=True, min_value=1900, max_value=2100
    )
    leitura = serializers.CharField(required=False, allow_blank=True, max_length=4000)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs.get("crlv_arquivo") and not attrs.get("crlv_validade"):
            raise serializers.ValidationError({"crlv_validade": "Informe a validade do CRLV."})
        return attrs


class LeituraCrlvEntradaSerializer(serializers.Serializer[Any]):
    """`multipart/form-data`: o PDF do CRLV-e, até 2 MB (ADR 0026, item 6)."""

    arquivo = serializers.FileField()


class CamposDoCrlvNoEditarSerializer(serializers.Serializer[Any]):
    """Os campos lidos no editar (T-421): sem placa e chassi, que no editar não mudam. Os da
    VEI-09 têm a chave pontuada (`documento.potencia_cv`), no formato do corpo do cadastro."""

    renavam = serializers.CharField(allow_null=True)
    marca = serializers.CharField(allow_null=True)
    modelo = serializers.CharField(allow_null=True)
    ano_fabricacao = serializers.IntegerField(allow_null=True)
    ano_modelo = serializers.IntegerField(allow_null=True)
    cor = serializers.CharField(allow_null=True)
    combustivel = serializers.ChoiceField(choices=Combustivel.choices, allow_null=True)

    def get_fields(self) -> dict[str, serializers.Field[Any, Any, Any, Any]]:
        campos = super().get_fields()
        campos.update(
            {
                "documento.potencia_cv": serializers.IntegerField(allow_null=True),
                "documento.cilindrada_cc": serializers.IntegerField(allow_null=True),
                "documento.especie": serializers.ChoiceField(
                    choices=Especie.choices, allow_null=True
                ),
                "documento.tipo": serializers.CharField(allow_null=True),
                "documento.carroceria": serializers.CharField(allow_null=True),
                "documento.lotacao": serializers.IntegerField(allow_null=True),
                "documento.peso_bruto_kg": serializers.IntegerField(allow_null=True),
                "documento.numero_motor": serializers.CharField(allow_null=True),
                "documento.observacoes": serializers.CharField(allow_null=True),
            }
        )
        return campos

    def to_representation(self, instance: Any) -> Any:
        # A chave pontuada é o nome do campo, não um caminho no dicionário.
        return {
            nome: None if instance.get(nome) is None else campo.to_representation(instance[nome])
            for nome, campo in self.fields.items()
        }


class CamposDoCrlvSerializer(CamposDoCrlvNoEditarSerializer):
    """Os campos lidos no cadastro: os 9 da VEI-08 e, com a chave pontuada
    (`documento.potencia_cv`), os 9 do documento da VEI-09 (T-421)."""

    placa = serializers.CharField(allow_null=True)
    chassi = serializers.CharField(allow_null=True)


class ModeloSerializer(serializers.Serializer[Any]):
    marca = serializers.CharField()
    modelo = serializers.CharField()
    tipo = serializers.ChoiceField(choices=["moto", "carro"])
    # Os ids da Parallelum (T-422, ADR 0038, item 4); `null` na lista própria da equipe.
    marca_id = serializers.IntegerField(allow_null=True)
    modelo_id = serializers.IntegerField(allow_null=True)

    class Meta:
        # Nome próprio no OpenAPI: `contratos` já tem um `Modelo` (T-265).
        ref_name = "ModeloDoCatalogo"


class DicasDaLeituraSerializer(serializers.Serializer[Any]):
    marca_modelo = serializers.CharField(allow_null=True)
    # T-415: as versões do catálogo que batem com o texto, para a pessoa escolher uma.
    candidatos = ModeloSerializer(many=True)
    # T-521: a versão que a leitura preencheu, a mais parecida com o texto; `null` sem versões.
    escolhido = ModeloSerializer(allow_null=True)


class LeituraCrlvSerializer(serializers.Serializer[Any]):
    documento = serializers.ChoiceField(choices=["crlv"])
    campos = CamposDoCrlvSerializer()
    lidos = serializers.ListField(child=serializers.CharField())
    quantidade = serializers.IntegerField()
    rotulo = serializers.CharField()
    exercicio = serializers.IntegerField(allow_null=True)
    dicas = DicasDaLeituraSerializer()
    leitura = serializers.CharField()


class LeituraCrlvNoEditarSerializer(LeituraCrlvSerializer):
    """POST /api/veiculos/{id}/leitura-crlv/ (T-421): placa e chassi fora de `campos`."""

    campos = CamposDoCrlvNoEditarSerializer()  # type: ignore[assignment]


class VeiculoEdicaoSerializer(ComBlocosDaVei09, serializers.Serializer[Any]):
    renavam = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    marca = serializers.CharField(max_length=40, required=False)
    modelo = serializers.CharField(max_length=60, required=False)
    ano_fabricacao = serializers.IntegerField(required=False)
    ano_modelo = serializers.IntegerField(required=False)
    cor = serializers.CharField(max_length=30, required=False)
    combustivel = serializers.ChoiceField(
        choices=Combustivel.choices, required=False, allow_null=True
    )
    tipo_veiculo = serializers.ChoiceField(
        choices=TipoVeiculo.choices,
        required=False,
        error_messages={"invalid_choice": "Escolha moto ou carro."},
    )
    capacidade_tanque_litros = serializers.DecimalField(
        max_digits=5, decimal_places=1, required=False, allow_null=True, min_value=0
    )
    valor_compra_centavos = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    data_compra = serializers.DateField(required=False, allow_null=True)
    # VEI-09 (T-421): cada chave enviada substitui o valor; `null` ou "" apaga.
    documento = DocumentoDoVeiculoEntradaSerializer(required=False)
    rastreador = RastreadorEntradaSerializer(required=False)
    anotacoes = _texto("anotacoes", 500)
    # T-422: sem a chave, nada muda; `null` limpa a versão FIPE.
    fipe = FipeEntradaSerializer(required=False, allow_null=True)
    # O comprovante da leitura no editar (POST /api/veiculos/{id}/leitura-crlv/).
    leitura = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=4000
    )


class CorrigirIdentificacaoSerializer(serializers.Serializer[Any]):
    placa = serializers.CharField(max_length=10, required=False)
    chassi = serializers.CharField(max_length=20, required=False)
    motivo = serializers.CharField()


class BloquearVeiculoSerializer(serializers.Serializer[Any]):
    motivo = serializers.CharField()


class DesbloquearVeiculoSerializer(serializers.Serializer[Any]):
    motivo = serializers.CharField(required=False, allow_blank=True)


class BaixarSerializer(serializers.Serializer[Any]):
    """VEI-23: o motivo é obrigatório; a descrição, até 200 caracteres, só é obrigatória no
    `outro` (vazia ou só espaços: "Descreva o motivo da baixa.")."""

    motivo = serializers.ChoiceField(
        choices=list(MOTIVOS_DE_BAIXA),
        error_messages={
            "required": "Escolha o motivo da baixa.",
            "null": "Escolha o motivo da baixa.",
            "invalid_choice": "Escolha o motivo da baixa.",
        },
    )
    descricao = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=200,
        error_messages={"max_length": "Use até 200 caracteres."},
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["motivo"] == "outro" and not attrs.get("descricao", "").strip():
            raise serializers.ValidationError({"descricao": ["Descreva o motivo da baixa."]})
        return attrs


class KmSerializer(serializers.Serializer[Any]):
    km = serializers.IntegerField(min_value=0)


class CorrigirKmSerializer(serializers.Serializer[Any]):
    km = serializers.IntegerField(min_value=0)
    motivo = serializers.CharField()


class ExtraEntradaSerializer(serializers.Serializer[Any]):
    nome = serializers.CharField(max_length=60)
    valor_centavos = serializers.IntegerField(min_value=0)
    cobranca = serializers.ChoiceField(choices=Extra.Cobranca.choices)


# --- Respostas (OpenAPI) ---


class IdNomeSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()


class SituacaoDoVeiculoSerializer(serializers.Serializer[Any]):
    codigo = serializers.CharField()
    rotulo = serializers.CharField()
    tom = serializers.CharField()
    # LOC-10 (T-449): a data do "desde" do card "Agora"; `null` sem locação aberta.
    desde = serializers.DateField(allow_null=True)


class AcoesDoVeiculoSerializer(serializers.Serializer[Any]):
    editar = serializers.BooleanField()
    bloquear = serializers.BooleanField()
    desbloquear = serializers.BooleanField()
    transferir = serializers.BooleanField()
    baixar = serializers.BooleanField()
    registrar_km = serializers.BooleanField()
    corrigir_km = serializers.BooleanField()
    movimentar = serializers.BooleanField()  # MOV-02, MOV-03
    motivo_movimentar = serializers.CharField(allow_null=True)
    aviso_baixar = serializers.CharField(allow_null=True)  # MOV-03 (T-311)
    lancar_despesa = serializers.BooleanField()  # FIN-17 (T-417)
    motivo_trocar_tipo = serializers.CharField(allow_null=True)  # VEI-11 (T-438)
    # T-422: "Escolher versão" e "Trocar versão" da referência FIPE.
    escolher_versao_fipe = serializers.BooleanField()


class VersaoFipeSerializer(serializers.Serializer[Any]):
    marca_id = serializers.IntegerField()
    modelo_id = serializers.IntegerField()
    versao = serializers.CharField()


class ReferenciaFipeSerializer(serializers.Serializer[Any]):
    """O bloco `referencia_fipe` (T-422, `VEN-01`); os textos vêm prontos da API. O vistoriador
    o recebe sem `valor_centavos` (USR-09)."""

    valor_centavos = serializers.IntegerField(allow_null=True, required=False)
    mes = serializers.CharField(allow_null=True)  # "AAAA-MM"
    rotulo = serializers.CharField(allow_null=True)
    origem = serializers.ChoiceField(choices=OrigemFipe.choices, allow_null=True)
    situacao = serializers.ChoiceField(choices=SituacaoFipe.choices)
    aviso = serializers.CharField(allow_null=True)
    versao = serializers.CharField(allow_null=True)
    codigo_fipe = serializers.CharField(allow_null=True)
    ano = serializers.CharField(allow_null=True)
    versoes = VersaoFipeSerializer(many=True)


class MovimentacaoAbertaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    codigo = serializers.CharField()
    status = serializers.ChoiceField(choices=["agendada", "em_transito", "no_local"])
    rotulo = serializers.CharField()
    tom = serializers.CharField()


class ReservaDoVeiculoSerializer(serializers.Serializer[Any]):
    """Quem reservou o veículo `reservado` (T-410): a locação, a troca pendente ou, desde a
    T-543, a venda com a assinatura preparada (`VEN-10`; `venda_id`, e `locacao_id` nulo)."""

    locacao_id = serializers.IntegerField(allow_null=True)
    venda_id = serializers.IntegerField(allow_null=True, required=False)
    codigo = serializers.CharField()
    motivo = serializers.ChoiceField(choices=["locacao", "troca", "venda"])


class VendaEmAndamentoSerializer(serializers.Serializer[Any]):
    """VEN-10 (T-543): a venda aberta do veículo; a Nova locação mostra o `aviso` e aceita o
    veículo."""

    venda_id = serializers.IntegerField()
    codigo = serializers.CharField()
    aviso = serializers.CharField()


class VeiculoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    placa = serializers.CharField()
    chassi = serializers.CharField()
    renavam = serializers.CharField(allow_null=True)
    marca = serializers.CharField()
    modelo = serializers.CharField()
    ano_fabricacao = serializers.IntegerField()
    ano_modelo = serializers.IntegerField()
    cor = serializers.CharField()
    combustivel = serializers.ChoiceField(choices=Combustivel.choices, allow_null=True)
    tipo_veiculo = serializers.ChoiceField(choices=TipoVeiculo.choices)
    filial = IdNomeSerializer()
    status = serializers.ChoiceField(choices=StatusVeiculo.choices)
    motivo_status = serializers.CharField(allow_null=True)
    km_atual = serializers.IntegerField()
    km_atualizado_em = serializers.DateTimeField(allow_null=True)
    capacidade_tanque_litros = serializers.DecimalField(
        max_digits=5, decimal_places=1, allow_null=True
    )
    # Ausentes para o vistoriador, que não vê valores (D-25, USR-09).
    valor_venda_centavos = serializers.IntegerField(allow_null=True, required=False)
    referencia_fipe_centavos = serializers.IntegerField(allow_null=True, required=False)
    referencia_fipe = ReferenciaFipeSerializer()  # T-422 (VEN-01, ADR 0038)
    valor_compra_centavos = serializers.IntegerField(allow_null=True, required=False)
    data_compra = serializers.DateField(allow_null=True, required=False)
    entrou_na_frota_em = serializers.DateField()
    situacao = SituacaoDoVeiculoSerializer()
    locacao_atual = serializers.JSONField(allow_null=True)
    reserva = ReservaDoVeiculoSerializer(allow_null=True)  # T-410
    venda_em_andamento = VendaEmAndamentoSerializer(allow_null=True, required=False)  # VEN-10
    manutencao = serializers.JSONField(allow_null=True)
    documentos_resumo = serializers.JSONField(allow_null=True)
    movimentacao_aberta = MovimentacaoAbertaSerializer(allow_null=True)  # MOV-03
    acoes = AcoesDoVeiculoSerializer()
    # VEI-15 (ADR 0041): a tabela de preços não preenchida, em qualquer status; `null` sem aviso.
    aviso_preco = serializers.CharField(allow_null=True)
    # VEI-21 (T-507): "Oferecer aluguel"; desligado, a Frota e a ficha mostram "Aluguel desativado".
    aluguel_ligado = serializers.BooleanField()


class OcupacaoSerializer(serializers.Serializer[Any]):
    pct = serializers.CharField()
    periodo_dias = serializers.IntegerField()


class HistoricoStatusSerializer(serializers.Serializer[Any]):
    de = serializers.CharField(allow_null=True)
    para = serializers.CharField()
    em = serializers.DateTimeField()
    origem_tipo = serializers.CharField()
    origem_codigo = serializers.CharField(allow_null=True)
    motivo = serializers.CharField(allow_null=True)


class LinksDaFotoSerializer(serializers.Serializer[Any]):
    """VEI-10, ADR 0036, item 4: `url` abre e `url_download` baixa com `nome_arquivo`; os dois
    valem 15 minutos e são novos a cada leitura (AUD-05). Para o suporte Giro em "só ver", os três
    campos de link vêm nulos (ADR 0013, item 2)."""

    id = serializers.IntegerField()
    numero = serializers.IntegerField()
    url = serializers.CharField(allow_null=True)
    url_download = serializers.CharField(allow_null=True)
    url_expira_em = serializers.DateTimeField(allow_null=True)
    nome_arquivo = serializers.CharField()


class FotoDaVistoriaRecenteSerializer(LinksDaFotoSerializer):
    """Todas as fotos ativas da vistoria: as fixas e as de avaria (VEI-10, T-414)."""

    posicao = serializers.ChoiceField(
        choices=["frente", "traseira", "lado_esquerdo", "lado_direito", "painel", "avaria"]
    )
    rotulo = serializers.CharField()
    tirada_em = serializers.DateTimeField()
    avaria_id = serializers.IntegerField(allow_null=True)


class FotoDaGaleriaSerializer(LinksDaFotoSerializer):
    """A galeria não tem legenda: `rotulo` é sempre `null` (VEI-10)."""

    rotulo = serializers.CharField(allow_null=True)
    capa = serializers.BooleanField()
    enviada_em = serializers.DateTimeField()
    enviada_por = IdNomeSerializer(allow_null=True)


class GaleriaSerializer(serializers.Serializer[Any]):
    """Bloco `galeria` da ficha: as ativas, capa primeiro, para todos os perfis (VEI-10)."""

    total = serializers.IntegerField()
    limite = serializers.IntegerField()
    fotos = FotoDaGaleriaSerializer(many=True)


class GaleriaDoEditarSerializer(GaleriaSerializer):
    """`GET .../fotos/`. `motivo`: com o perfil que edita e o veículo vendido ou baixado, a
    mensagem do 409; `null` nos outros casos."""

    editar = serializers.BooleanField()
    motivo = serializers.CharField(allow_null=True)


class GaleriaAlteradaSerializer(GaleriaDoEditarSerializer):
    """Resposta do envio e da troca: a galeria inteira e o id da foto nova."""

    foto_id = serializers.IntegerField()


class FotoDaGaleriaEntradaSerializer(serializers.Serializer[Any]):
    """Uma foto por requisição (ADR 0036, item 3). A recusa (formato, tamanho, falta) vem do
    serviço, com a mensagem da VEI-10."""

    arquivo = serializers.FileField(required=False, allow_null=True, allow_empty_file=True)


class AvariaDaVistoriaRecenteSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    descricao = serializers.CharField()
    registrada_em = serializers.DateTimeField()
    preexistente = serializers.BooleanField()
    locacao_codigo = serializers.CharField(allow_null=True)
    foto_id = serializers.IntegerField(allow_null=True)


class VistoriaRecenteSerializer(serializers.Serializer[Any]):
    """VIS-01, T-275: a última vistoria concluída, com todas as fotos (VEI-10) e as avarias
    abertas."""

    id = serializers.IntegerField()
    tipo = serializers.ChoiceField(choices=["saida", "devolucao"])
    rotulo_tipo = serializers.CharField()  # "Vistoria de saída", "Vistoria de chegada"
    concluida_em = serializers.DateTimeField()
    vistoriador = IdNomeSerializer(allow_null=True)
    locacao_codigo = serializers.CharField(allow_null=True)
    total_fotos = serializers.IntegerField()
    fotos = FotoDaVistoriaRecenteSerializer(many=True)
    avarias = AvariaDaVistoriaRecenteSerializer(many=True)


class DocumentoDoVeiculoSerializer(serializers.Serializer[Any]):
    """VEI-09 (T-421). `numero_motor` e `observacoes` só para administrador e gerente: para os
    outros perfis as chaves vêm ausentes, não `null` (CA-421-12, USR-09)."""

    potencia_cv = serializers.IntegerField(allow_null=True)
    cilindrada_cc = serializers.IntegerField(allow_null=True)
    especie = serializers.ChoiceField(choices=Especie.choices, allow_null=True)
    tipo = serializers.CharField(allow_null=True)
    carroceria = serializers.CharField(allow_null=True)
    lotacao = serializers.IntegerField(allow_null=True)
    peso_bruto_kg = serializers.IntegerField(allow_null=True)
    numero_motor = serializers.CharField(allow_null=True, required=False)
    observacoes = serializers.CharField(allow_null=True, required=False)

    def to_representation(self, instance: Any) -> Any:
        dados = super().to_representation(instance)
        for chave in ("numero_motor", "observacoes"):
            if chave not in instance:
                dados.pop(chave, None)
        return dados


class RastreadorSerializer(serializers.Serializer[Any]):
    numero = serializers.CharField(allow_null=True)
    empresa = serializers.CharField(allow_null=True)


class VeiculoComDadosDoDocumentoSerializer(VeiculoSerializer):
    """A ficha e as respostas do `POST` e do `PATCH` (VEI-09); a lista da Frota não os traz."""

    documento = DocumentoDoVeiculoSerializer()
    rastreador = RastreadorSerializer()
    anotacoes = serializers.CharField(allow_null=True)


class ExcluirVeiculoSerializer(serializers.Serializer[Any]):
    """VEI-22 (T-515): a confirmação (`permitido`) ou o aviso com o histórico, prontos."""

    permitido = serializers.BooleanField()
    titulo = serializers.CharField()
    texto = serializers.CharField(allow_null=True)  # a confirmação; `null` no aviso
    motivo = serializers.CharField(allow_null=True)  # o histórico achado; `null` na confirmação
    caminho = serializers.CharField(allow_null=True)  # desativar o aluguel ou a baixa (T-543)
    historico = serializers.ListField(
        child=serializers.ChoiceField(choices=[tipo for tipo, _ in exclusao.HISTORICO])
    )


class VeiculoExcluidoSerializer(serializers.Serializer[Any]):
    """Resposta do `POST .../excluir/` (VEI-22): o aviso da Frota, "Veículo QXA-4B21 excluído."."""

    id = serializers.IntegerField()
    mensagem = serializers.CharField()


class AcoesDaFichaSerializer(AcoesDoVeiculoSerializer):
    # Administrador e gerente, fora de vendido e baixado; nunca o suporte (VEI-10, PLT-07).
    editar_fotos = serializers.BooleanField()
    # Administrador e gerente; `null` para os outros perfis e o suporte (VEI-22).
    excluir = ExcluirVeiculoSerializer(allow_null=True)


class VeiculoDetalheSerializer(VeiculoComDadosDoDocumentoSerializer):
    acoes = AcoesDaFichaSerializer()
    galeria = GaleriaSerializer()  # VEI-10, para todos os perfis
    # Só para administrador, gerente e financeiro; ausente para os demais (USR-09, T-156).
    indicadores_financeiros = serializers.JSONField(allow_null=True, required=False)
    # Ausente para vistoriador e financeiro (T-275).
    movimentacoes = serializers.JSONField(allow_null=True, required=False)
    # Ausente para o financeiro; `null` se o veículo nunca teve vistoria (T-275).
    vistoria_recente = VistoriaRecenteSerializer(allow_null=True, required=False)
    ocupacao = OcupacaoSerializer()
    historico_status = HistoricoStatusSerializer(many=True)
    # `{ "itens": [...] }`, de `vendas` (VEN-11, T-420); `null` sem venda.
    vendas = serializers.JSONField(allow_null=True, required=False)

    def to_representation(self, instance: Any) -> Any:
        dados = super().to_representation(instance)
        # O campo com allow_null viraria `null` quando a chave falta; aqui ela some.
        for chave in ("indicadores_financeiros", "movimentacoes", "vistoria_recente"):
            if chave not in instance:
                dados.pop(chave, None)
        return dados


class ContagensDaFrotaSerializer(serializers.Serializer[Any]):
    todos = serializers.IntegerField()
    disponivel = serializers.IntegerField()
    alugado = serializers.IntegerField()
    reservado = serializers.IntegerField()
    em_manutencao = serializers.IntegerField()
    indisponivel = serializers.IntegerField()
    em_movimentacao = serializers.IntegerField()
    motos = serializers.IntegerField()
    carros = serializers.IntegerField()


class ListaDeVeiculosSerializer(serializers.Serializer[Any]):
    contagens = ContagensDaFrotaSerializer()
    resultados = VeiculoSerializer(many=True)
    proximo = serializers.CharField(allow_null=True)
    anterior = serializers.CharField(allow_null=True)


class ExtraSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    valor_centavos = serializers.IntegerField()
    cobranca = serializers.ChoiceField(choices=Extra.Cobranca.choices)
    ativo = serializers.BooleanField()


class ListaDeExtrasSerializer(serializers.Serializer[Any]):
    resultados = ExtraSerializer(many=True)


class ListaDeModelosSerializer(serializers.Serializer[Any]):
    resultados = ModeloSerializer(many=True)

    class Meta:
        # Nome próprio no OpenAPI: `contratos` já tem um `ListaDeModelos` (T-265).
        ref_name = "ListaDeModelosDoCatalogo"


class FiltroDeModelosSerializer(serializers.Serializer[Any]):
    tipo = serializers.ChoiceField(choices=["moto", "carro"], required=False)
    marca = serializers.CharField(required=False, allow_blank=True, max_length=100)
    busca = serializers.CharField(required=False, allow_blank=True, max_length=100)


class PedidoRefSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    tipo = serializers.CharField()
    status = serializers.CharField()


class PedidoAprovacaoCriadoSerializer(serializers.Serializer[Any]):
    pedido_aprovacao = PedidoRefSerializer()


# --- Documentos (VEI-03, AUD-05) ---


class DocumentoEntradaSerializer(serializers.Serializer[Any]):
    """`multipart/form-data`. O arquivo é conferido pelo conteúdo no serviço (PDF, JPG ou PNG,
    até 10 MB)."""

    tipo = serializers.ChoiceField(choices=TipoDocumento.choices)
    validade = serializers.DateField()
    exercicio = serializers.IntegerField(
        required=False, allow_null=True, min_value=1900, max_value=2100
    )  # só no crlv: o ano do licenciamento (T-247)
    arquivo = serializers.FileField(required=False, allow_null=True)


class ArquivoAssinadoSerializer(serializers.Serializer[Any]):
    nome = serializers.CharField()
    url = serializers.CharField()
    url_expira_em = serializers.DateTimeField()


class DocumentoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    tipo = serializers.ChoiceField(choices=TipoDocumento.choices)
    validade = serializers.DateField()
    situacao = serializers.ChoiceField(choices=["em_dia", "vence_em_breve", "vencido"])
    dias_para_vencer = serializers.IntegerField(allow_null=True)
    ativo = serializers.BooleanField()
    arquivo = ArquivoAssinadoSerializer(allow_null=True)


class ListaDeDocumentosSerializer(serializers.Serializer[Any]):
    resultados = DocumentoSerializer(many=True)


# --- Preços por veículo (VEI-12 a VEI-17, ADR 0041) ---


def _centavos(**opcoes: Any) -> serializers.IntegerField:
    return serializers.IntegerField(min_value=0, **opcoes)


def _pct(**opcoes: Any) -> serializers.DecimalField:
    return serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal("0"), max_value=Decimal("100"), **opcoes
    )


class AgendadoEntradaSerializer(serializers.Serializer[Any]):
    valor_centavos = _centavos()
    caucao_centavos = _centavos(required=False, allow_null=True, default=None)
    a_partir_de = serializers.DateField()


class PlanoEntradaSerializer(serializers.Serializer[Any]):
    """Um plano de `planos[]`: `id` nulo cria (`outro` novo, ou o tipo fixo que ainda não existe);
    `ativo: false` retira o `outro`. Campo ausente fica como está."""

    id = serializers.IntegerField(required=False, allow_null=True)
    tipo = serializers.ChoiceField(choices=TipoPlano.choices, required=False)
    nome = serializers.CharField(max_length=40, required=False, allow_blank=True)
    periodo = serializers.ChoiceField(choices=PeriodoPlano.choices, required=False)
    ligado = serializers.BooleanField(required=False)
    valor_centavos = _centavos(required=False)
    como_paga = serializers.ChoiceField(choices=ComoPaga.choices, required=False)
    formas_aceitas = serializers.ListField(
        child=serializers.ChoiceField(choices=FormaAceita.choices), required=False
    )
    caucao_centavos = _centavos(required=False, allow_null=True)
    caucao_parcelas = serializers.IntegerField(min_value=1, max_value=12, required=False)
    franquia_km = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    prazo_minimo_periodos = serializers.IntegerField(
        min_value=1, max_value=32767, required=False, allow_null=True
    )
    agendado = AgendadoEntradaSerializer(required=False, allow_null=True)
    ativo = serializers.BooleanField(required=False)

    def validate_formas_aceitas(self, valor: list[str]) -> list[str]:
        return list(dict.fromkeys(valor))  # sem repetir, na ordem enviada


class RegrasEntradaSerializer(serializers.Serializer[Any]):
    km_excedente_centavos = _centavos(required=False)
    dia_atraso_centavos = _centavos(required=False)
    multa_minima_centavos = _centavos(required=False)
    desconto_sem_aprovacao_pct = _pct(required=False)
    prazo_devolucao_caucao_dias = serializers.IntegerField(
        min_value=0, max_value=365, required=False, allow_null=True
    )


class CustosEntradaSerializer(serializers.Serializer[Any]):
    manutencao_mes_centavos = _centavos(required=False)
    seguro_mes_centavos = _centavos(required=False)
    rastreador_mes_centavos = _centavos(required=False)
    ipva_ano_centavos = _centavos(required=False)
    revenda_estimada_centavos = _centavos(required=False, allow_null=True)
    ocupacao_esperada_pct = _pct(required=False, allow_null=True)


class PlanoCompraDoVeiculoEntradaSerializer(serializers.Serializer[Any]):
    ligado = serializers.BooleanField(default=False)
    periodicidade = serializers.ChoiceField(choices=Periodicidade.choices)
    parcelas = serializers.IntegerField(min_value=2, max_value=1000)
    entrada_centavos = _centavos(default=0)
    juros_mes_pct = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal("0"), default=Decimal("0.00")
    )
    modo = serializers.ChoiceField(choices=ModoParcela.choices, default=ModoParcela.CALCULAR)
    # No `digitar`, a parcela digitada; no `calcular`, a API calcula e ignora o valor enviado.
    parcela_moto_centavos = _centavos(default=0)
    adicional_centavos = _centavos(default=0)
    caucao_centavos = _centavos(default=0)


class PrecosEntradaSerializer(serializers.Serializer[Any]):
    """O documento inteiro da tela de preços (`PUT` e `simular`). Bloco ausente fica como está."""

    valor_venda_centavos = _centavos(required=False, allow_null=True)
    aluguel_ligado = serializers.BooleanField(required=False)  # VEI-21
    custos = CustosEntradaSerializer(required=False)
    planos = PlanoEntradaSerializer(many=True, required=False)
    regras = RegrasEntradaSerializer(required=False)
    plano_compra = PlanoCompraDoVeiculoEntradaSerializer(required=False, allow_null=True)
    confirmar_juros = serializers.BooleanField(default=False)


class LigarPlanoSerializer(serializers.Serializer[Any]):
    ligado = serializers.BooleanField()


class AgendadoSerializer(serializers.Serializer[Any]):
    valor_centavos = serializers.IntegerField()
    caucao_centavos = serializers.IntegerField(allow_null=True)
    a_partir_de = serializers.DateField()


class ParcelaDoMesSerializer(serializers.Serializer[Any]):
    parcelas = serializers.IntegerField()
    parcela_centavos = serializers.IntegerField()
    ultima_parcela_centavos = serializers.IntegerField()


class MargemDoPlanoSerializer(serializers.Serializer[Any]):
    receita_mes_centavos = serializers.IntegerField()
    lucro_mes_centavos = serializers.IntegerField()
    margem_pct = serializers.DecimalField(max_digits=9, decimal_places=2, allow_null=True)
    abaixo_da_minima = serializers.BooleanField()
    # VEI-13: sem valor de compra, a margem não conta a compra (marca "sem custo de compra").
    sem_custo_compra = serializers.BooleanField()


class SemAsChavesAusentes(serializers.Serializer[Any]):
    """As chaves de custo (`AUSENTES_SEM_CUSTO`) que o selector não mandou ficam ausentes, não
    nulas (VEI-13, USR-09): o DRF preencheria `null` num campo que aceita nulo."""

    AUSENTES_SEM_CUSTO: tuple[str, ...] = ()

    def to_representation(self, instance: Any) -> Any:
        dados = super().to_representation(instance)
        for chave in self.AUSENTES_SEM_CUSTO:
            if chave not in instance:
                dados.pop(chave, None)
        return dados


class PlanoDoVeiculoSerializer(SemAsChavesAusentes):
    AUSENTES_SEM_CUSTO = ("margem",)

    id = serializers.IntegerField(allow_null=True)
    tipo = serializers.ChoiceField(choices=TipoPlano.choices)
    nome = serializers.CharField(allow_null=True)
    rotulo = serializers.CharField()
    periodo = serializers.ChoiceField(choices=PeriodoPlano.choices, allow_null=True)
    ligado = serializers.BooleanField()
    valor_centavos = serializers.IntegerField()
    como_paga = serializers.ChoiceField(choices=ComoPaga.choices, allow_null=True)
    formas_aceitas = serializers.ListField(child=serializers.ChoiceField(FormaAceita.choices))
    caucao_centavos = serializers.IntegerField(allow_null=True)
    caucao_parcelas = serializers.IntegerField()
    # "2 × R$ 250,00"; nula à vista ou sem caução preenchida.
    caucao_parcelada = ParcelaDoMesSerializer(allow_null=True)
    franquia_km = serializers.IntegerField(allow_null=True)
    prazo_minimo_periodos = serializers.IntegerField(allow_null=True)
    agendado = AgendadoSerializer(allow_null=True)
    parcela_do_mes = ParcelaDoMesSerializer(allow_null=True)
    # Só para administrador, gerente e financeiro (VEI-13); nula sem a ocupação esperada.
    margem = MargemDoPlanoSerializer(allow_null=True, required=False)


class ParcelaNaPeriodicidadeSerializer(serializers.Serializer[Any]):
    periodicidade = serializers.ChoiceField(choices=Periodicidade.choices)
    parcelas = serializers.IntegerField()
    parcela_cliente_centavos = serializers.IntegerField()


class ResultadoCompraSerializer(SemAsChavesAusentes):
    AUSENTES_SEM_CUSTO = (
        "lucro_centavos",
        "margem_sobre_pago_pct",
        "pago_sobre_recebe_pct",
        "lucro_sobre_recebe_pct",
        "sem_custo_compra",
    )

    financiado_centavos = serializers.IntegerField()
    meses_do_prazo = serializers.DecimalField(max_digits=9, decimal_places=2)
    taxa_periodo_pct = serializers.DecimalField(max_digits=9, decimal_places=2)
    juros_mes_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    parcela_moto_centavos = serializers.IntegerField()
    adicional_centavos = serializers.IntegerField()
    parcela_cliente_centavos = serializers.IntegerField()
    recebe_pela_moto_centavos = serializers.IntegerField()
    juros_no_prazo_centavos = serializers.IntegerField()
    venda_abaixo_do_pago = serializers.BooleanField()
    nas_periodicidades = ParcelaNaPeriodicidadeSerializer(many=True)
    # Só para administrador, gerente e financeiro (VEI-13); nulos sem o valor de compra.
    lucro_centavos = serializers.IntegerField(allow_null=True, required=False)
    margem_sobre_pago_pct = serializers.DecimalField(
        max_digits=9, decimal_places=2, allow_null=True, required=False
    )
    # A barra do "recebe pela moto": pago e lucro sobre o recebe, somando 100,00.
    pago_sobre_recebe_pct = serializers.DecimalField(
        max_digits=9, decimal_places=2, allow_null=True, required=False
    )
    lucro_sobre_recebe_pct = serializers.DecimalField(
        max_digits=9, decimal_places=2, allow_null=True, required=False
    )
    # VEI-16: sem valor de compra, lucro e margem sobre o pago vêm nulos (T-505).
    sem_custo_compra = serializers.BooleanField(required=False)


class PlanoCompraDoVeiculoSerializer(serializers.Serializer[Any]):
    ligado = serializers.BooleanField()
    periodicidade = serializers.ChoiceField(choices=Periodicidade.choices)
    parcelas = serializers.IntegerField()
    entrada_centavos = serializers.IntegerField()
    juros_mes_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    modo = serializers.ChoiceField(choices=ModoParcela.choices)
    parcela_moto_centavos = serializers.IntegerField()
    adicional_centavos = serializers.IntegerField()
    caucao_centavos = serializers.IntegerField()
    resultado = ResultadoCompraSerializer(allow_null=True)


class RegrasDoVeiculoSerializer(serializers.Serializer[Any]):
    km_excedente_centavos = serializers.IntegerField()
    dia_atraso_centavos = serializers.IntegerField()
    multa_minima_centavos = serializers.IntegerField()
    desconto_sem_aprovacao_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    prazo_devolucao_caucao_dias = serializers.IntegerField(allow_null=True)


class CustosDoVeiculoSerializer(serializers.Serializer[Any]):
    manutencao_mes_centavos = serializers.IntegerField()
    seguro_mes_centavos = serializers.IntegerField()
    rastreador_mes_centavos = serializers.IntegerField()
    ipva_ano_centavos = serializers.IntegerField()
    ipva_mes_centavos = serializers.IntegerField()  # ÷ 12, como entra no custo
    revenda_estimada_centavos = serializers.IntegerField(allow_null=True)
    ocupacao_esperada_pct = serializers.DecimalField(
        max_digits=5, decimal_places=2, allow_null=True
    )
    custo_mes_centavos = serializers.IntegerField()
    # VEI-13 (T-505): sem valor de compra, sem desvalorização; revenda acima do pago, R$ 0,00.
    sem_custo_compra = serializers.BooleanField()
    revenda_acima_do_pago = serializers.BooleanField()


class PagoNaMotoSerializer(serializers.Serializer[Any]):
    total_centavos = serializers.IntegerField(allow_null=True)
    compra_centavos = serializers.IntegerField(allow_null=True)
    despesas_centavos = serializers.IntegerField()


class AlertaDePrecoSerializer(serializers.Serializer[Any]):
    codigo = serializers.CharField()
    mensagem = serializers.CharField()


class VeiculoDosPrecosSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    placa = serializers.CharField()
    marca = serializers.CharField()
    modelo = serializers.CharField()
    status = serializers.ChoiceField(choices=StatusVeiculo.choices)
    # VEI-11: "desta moto" ou "deste carro" nos textos fixos da tela de preços.
    tipo_veiculo = serializers.ChoiceField(choices=TipoVeiculo.choices)


class PrecosDoVeiculoSerializer(serializers.Serializer[Any]):
    veiculo = VeiculoDosPrecosSerializer()
    valor_venda_centavos = serializers.IntegerField(allow_null=True)
    aluguel_ligado = serializers.BooleanField()  # VEI-21
    aviso_aluguel = serializers.CharField(
        allow_null=True
    )  # "O aluguel desta moto está desativado..."
    fipe_centavos = serializers.IntegerField(allow_null=True)
    ocupacao_real_90d_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    margem_minima_pct = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)
    planos = PlanoDoVeiculoSerializer(many=True)
    regras = RegrasDoVeiculoSerializer()
    plano_compra = PlanoCompraDoVeiculoSerializer(allow_null=True)
    alertas = AlertaDePrecoSerializer(many=True)
    aviso_preco = serializers.CharField(allow_null=True)
    pede_confirmacao_juros = serializers.BooleanField()
    pode_editar = serializers.BooleanField()
    # Só para administrador, gerente e financeiro (VEI-13, USR-09): para os outros, ausentes.
    pago_na_moto = PagoNaMotoSerializer(required=False)
    custos = CustosDoVeiculoSerializer(required=False)


# --- Consulta por placa (T-422, ADR 0038, item 8) ---


class ConsultaPlacaEntradaSerializer(serializers.Serializer[Any]):
    placa = serializers.CharField(max_length=10)


class ConsultaPlacaSituacaoSerializer(serializers.Serializer[Any]):
    ativa = serializers.BooleanField()
    restantes_hoje = serializers.IntegerField(required=False)


class VersaoDaPlacaSerializer(serializers.Serializer[Any]):
    codigo_fipe = serializers.CharField()
    versao = serializers.CharField()
    ano = serializers.CharField()
    valor_centavos = serializers.IntegerField(allow_null=True)
    mes = serializers.CharField(allow_null=True)


class ConsultaPlacaSerializer(serializers.Serializer[Any]):
    """`disponivel: false` com a `mensagem` em todos os casos sem resultado, sem o motivo."""

    disponivel = serializers.BooleanField()
    mensagem = serializers.CharField(required=False)
    marca = serializers.CharField(required=False)
    modelo = serializers.CharField(required=False)
    ano_modelo = serializers.IntegerField(required=False, allow_null=True)
    combustivel = serializers.CharField(required=False, allow_null=True)
    versoes = VersaoDaPlacaSerializer(many=True, required=False)
