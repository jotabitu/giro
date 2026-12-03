"""Forma da marca e do ramo (`docs/api/empresas.md`)."""

from typing import Any

from rest_framework import serializers

from ..models import Atividade, TrabalhaCom


class LogoDaMarcaSerializer(serializers.Serializer[Any]):
    url = serializers.CharField(help_text="Relativa ao host, com a versão na query.")
    largura = serializers.IntegerField(allow_null=True)
    altura = serializers.IntegerField(allow_null=True)


class MarcaSerializer(serializers.Serializer[Any]):
    nome_exibicao = serializers.CharField()
    iniciais = serializers.CharField()
    logo = LogoDaMarcaSerializer(allow_null=True)
    cor = serializers.CharField()
    cor_sobre = serializers.CharField()
    cor_suave = serializers.CharField()
    cor_suave_escuro = serializers.CharField()
    personalizada = serializers.BooleanField()
    versao = serializers.CharField()


class SimularMarcaSerializer(serializers.Serializer[Any]):
    """O formato é conferido no serviço, com as mensagens do contrato."""

    cor = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)
    nome_exibicao = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)


class MarcaSimuladaSerializer(serializers.Serializer[Any]):
    nome_exibicao = serializers.CharField()
    iniciais = serializers.CharField()
    cor = serializers.CharField()
    cor_sobre = serializers.CharField()
    cor_suave = serializers.CharField()
    cor_suave_escuro = serializers.CharField()


class SalvarMarcaSerializer(SimularMarcaSerializer):
    logo = serializers.FileField(
        required=False,
        help_text="SVG ou PNG até 2 MB, pelo conteúdo (ADR 0022). Só em multipart.",
    )
    remover_logo = serializers.BooleanField(required=False, default=False)


class AtividadeDoRamoSerializer(serializers.Serializer[Any]):
    valor = serializers.ChoiceField(choices=["aluga", "vende"])
    titulo = serializers.CharField()
    descricao = serializers.CharField()
    aviso = serializers.CharField(allow_null=True)


class TipoDoRamoSerializer(serializers.Serializer[Any]):
    valor = serializers.ChoiceField(choices=["motos", "carros"])
    titulo = serializers.CharField()


class RamoSerializer(serializers.Serializer[Any]):
    atividade = serializers.ChoiceField(choices=Atividade.choices)
    trabalha_com = serializers.ChoiceField(choices=TrabalhaCom.choices)
    atividades = AtividadeDoRamoSerializer(many=True)
    atividades_aceitas = serializers.ListField(child=serializers.ChoiceField(Atividade.choices))
    tipos = TipoDoRamoSerializer(many=True)
    modulos = serializers.DictField(
        child=serializers.ListField(child=serializers.CharField()),
        help_text="Por atividade aceita, os módulos que o plano liga (Recurso.label).",
    )


class MudarRamoSerializer(serializers.Serializer[Any]):
    atividade = serializers.ChoiceField(choices=Atividade.choices)
    trabalha_com = serializers.ChoiceField(choices=TrabalhaCom.choices)


class EstoqueDaEmpresaSerializer(serializers.Serializer[Any]):
    """VEI-19 (T-486): o painel "Estoque à venda" de Empresa e marca."""

    limite_dias_parado = serializers.IntegerField(
        help_text="Acima destes dias à venda, o veículo está parado. De 1 a 365."
    )
    pode_editar = serializers.BooleanField(
        help_text="Só o administrador altera; para os outros, o campo vem travado."
    )


class MudarEstoqueDaEmpresaSerializer(serializers.Serializer[Any]):
    limite_dias_parado = serializers.IntegerField(min_value=1, max_value=365)


# --- Regras de negócio (LOC-18, T-523) ---


class DialogoDeDesligarSerializer(serializers.Serializer[Any]):
    titulo = serializers.CharField()
    texto = serializers.CharField()
    confirmar = serializers.CharField()
    cancelar = serializers.CharField()


class RegraDeNegocioSerializer(serializers.Serializer[Any]):
    chave = serializers.ChoiceField(choices=[("locacao_compra", "Locação com intenção de compra")])
    titulo = serializers.CharField()
    explicacao = serializers.CharField()
    ligada = serializers.BooleanField()
    desligar = DialogoDeDesligarSerializer(
        help_text="O diálogo de confirmação ao desligar. Ligar de novo não pede confirmação."
    )


class RegrasDeNegocioSerializer(serializers.Serializer[Any]):
    subtitulo = serializers.CharField()
    pode_mudar = serializers.BooleanField(help_text="Falso no modo suporte: a chave vem travada.")
    aviso = serializers.CharField(
        allow_null=True, help_text="No modo suporte, o aviso fixo acima da chave (PLT-07)."
    )
    regras = RegraDeNegocioSerializer(many=True)
    mensagem = serializers.CharField(
        required=False, help_text="Só na resposta do PATCH que mudou: o aviso de sucesso."
    )


class MudarRegrasDeNegocioSerializer(serializers.Serializer[Any]):
    locacao_compra = serializers.BooleanField(help_text="Liga (true) ou desliga (false), LOC-18.")
