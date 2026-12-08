from rest_framework import serializers

from ..models import GrupoAviso


class PreferenciaAvisoSerializer(serializers.Serializer[object]):
    grupo = serializers.ChoiceField(choices=GrupoAviso.choices)
    ligado = serializers.BooleanField()


class AvisosParaMimSerializer(serializers.Serializer[object]):
    resultados = PreferenciaAvisoSerializer(many=True)
