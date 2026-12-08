"""Cancelamentos no painel (T-525 leva 2; `docs/api/plataforma.md`, "Cancelamentos · leva 2";
PLT-06, PLT-09, PLT-10). Só leitura; só `cobranca_e_faturas` (Dono e Financeiro)."""

from datetime import date
from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from comum.erros import ErroDeValidacao

from .. import cancelamentos
from ..permissoes import exige_permissao


class TaxaDoMesSerializer(serializers.Serializer[Any]):
    taxa_percentual = serializers.CharField(allow_null=True)
    cancelamentos = serializers.IntegerField()
    empresas_pagantes = serializers.IntegerField(allow_null=True)


class ReceitaQueSaiSerializer(serializers.Serializer[Any]):
    valor_centavos = serializers.IntegerField()
    empresas = serializers.IntegerField()


class EmpresaQueSaiSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome_exibicao = serializers.CharField()


class PlanoQueSaiSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()


class MotivoDoCancelamentoSerializer(serializers.Serializer[Any]):
    codigo = serializers.CharField()
    rotulo = serializers.CharField()


class SaindoSerializer(serializers.Serializer[Any]):
    empresa = EmpresaQueSaiSerializer()
    plano = PlanoQueSaiSerializer(allow_null=True)
    meses_de_casa = serializers.IntegerField()
    cancela_em = serializers.DateField()
    rotulo = serializers.CharField()
    valor_mensal_centavos = serializers.IntegerField(allow_null=True)  # null: "Em teste"
    motivo = MotivoDoCancelamentoSerializer(allow_null=True)


class ContagemDoMotivoSerializer(serializers.Serializer[Any]):
    codigo = serializers.CharField()
    rotulo = serializers.CharField()
    empresas = serializers.IntegerField()
    percentual = serializers.CharField(allow_null=True)


class PorQueCancelamSerializer(serializers.Serializer[Any]):
    cancelamentos = serializers.IntegerField()
    motivos = ContagemDoMotivoSerializer(many=True)


class ContagemDaFaixaSerializer(serializers.Serializer[Any]):
    faixa = serializers.CharField()
    rotulo = serializers.CharField()
    empresas = serializers.IntegerField()
    percentual = serializers.CharField(allow_null=True)


class QuandoSaemSerializer(serializers.Serializer[Any]):
    cancelamentos = serializers.IntegerField()
    faixas = ContagemDaFaixaSerializer(many=True)


class TelaDosCancelamentosSerializer(serializers.Serializer[Any]):
    mes = serializers.DateField()
    taxa = TaxaDoMesSerializer()
    receita_que_sai = ReceitaQueSaiSerializer()
    saindo = SaindoSerializer(many=True)
    por_que_cancelam = PorQueCancelamSerializer()
    quando_saem = QuandoSaemSerializer()


def _mes(valor: str | None) -> date:
    permitidos = cancelamentos.meses_do_seletor()
    if not valor:
        return permitidos[0]
    try:
        ano, mes = valor.split("-")
        pedido = date(int(ano), int(mes), 1)
    except ValueError as erro:
        raise ErroDeValidacao({"mes": ["Use o formato AAAA-MM."]}) from erro
    if pedido not in permitidos:
        raise ErroDeValidacao({"mes": ["Escolha o mês de hoje ou um dos 11 anteriores."]})
    return pedido


class CancelamentosView(APIView):
    permission_classes = [IsAuthenticated, exige_permissao("cobranca_e_faturas")]

    @extend_schema(
        responses=TelaDosCancelamentosSerializer,
        operation_id="plataforma_cancelamentos",
        summary="Cancelamentos (PLT-10, PLT-06)",
        parameters=[OpenApiParameter("mes", str, description="AAAA-MM")],
    )
    def get(self, request: Request) -> Response:
        dados = cancelamentos.tela(_mes(request.query_params.get("mes")))
        return Response(TelaDosCancelamentosSerializer(dados).data)
