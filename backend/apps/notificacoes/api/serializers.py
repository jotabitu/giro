from rest_framework import serializers

from ..models import GrupoAviso


class PreferenciaAvisoSerializer(serializers.Serializer[object]):
    grupo = serializers.ChoiceField(choices=GrupoAviso.choices)
    ligado = serializers.BooleanField()


class AvisosParaMimSerializer(serializers.Serializer[object]):
    resultados = PreferenciaAvisoSerializer(many=True)


class AvisoDoSinoSerializer(serializers.Serializer[object]):
    id = serializers.IntegerField()
    tipo = serializers.CharField()
    titulo = serializers.CharField()
    link = serializers.CharField(help_text="Caminho interno da locadora (começa com /) ou vazio")
    urgente = serializers.BooleanField()
    criado_em = serializers.DateTimeField()
    lida_em = serializers.DateTimeField(allow_null=True)


class SinoSerializer(serializers.Serializer[object]):
    resultados = AvisoDoSinoSerializer(many=True)
    nao_lidas = serializers.IntegerField()
    proxima = serializers.IntegerField(allow_null=True)
