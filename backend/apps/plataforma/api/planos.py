"""Planos pelo painel (T-525, rodada de planos; `plataforma.md`, "Planos"; PLT-21, PLT-09).

`GET planos/` é de quem tem `ver_empresas`, como na fase 1. `GET planos/{id}/`, `POST` e `PATCH`
são só de quem tem `planos_e_precos` (o Dono); as escritas pedem 2 etapas recentes.
"""

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from comum.paginacao import envelope_sem_paginas

from .. import planos
from ..models import Plano, Recurso
from ..permissoes import exige_permissao
from .acoes import exigir_2_etapas_recentes
from .serializers import ListaDePlanosSerializer, PlanoSerializer

VER: list[Any] = [IsAuthenticated, exige_permissao("ver_empresas")]
EDITAR: list[Any] = [IsAuthenticated, exige_permissao("planos_e_precos")]


class TravasDoPlanoSerializer(serializers.Serializer[Any]):
    empresas = serializers.IntegerField()
    mensagem = serializers.CharField(allow_null=True)
    nome = serializers.BooleanField()


class PlanoDetalheSerializer(PlanoSerializer):
    travas = TravasDoPlanoSerializer()
    mensagem_do_preco = serializers.CharField(allow_null=True)

    class Meta(PlanoSerializer.Meta):
        fields = [*PlanoSerializer.Meta.fields, "travas", "mensagem_do_preco"]


class PlanoGravadoSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField()
    plano = PlanoDetalheSerializer()


class PlanoEntradaSerializer(serializers.Serializer[Any]):
    """Só descreve o corpo: a validação é a de `planos._validar`, que junta os erros de campo
    num 400. `ativo`, `id`, `preco_anual_centavos`, `empresas_no_plano` e `travas` são
    ignorados."""

    nome = serializers.CharField(max_length=40)
    preco_mensal_centavos = serializers.IntegerField(min_value=100, max_value=10_000_000)
    meses_cobrados_no_anual = serializers.IntegerField(min_value=1, max_value=12)
    limite_veiculos = serializers.IntegerField(min_value=1, max_value=100_000, allow_null=True)
    limite_filiais = serializers.IntegerField(min_value=1, max_value=100_000, allow_null=True)
    limite_usuarios = serializers.IntegerField(min_value=1, max_value=100_000, allow_null=True)
    recursos = serializers.ListField(child=serializers.ChoiceField(choices=Recurso.choices))
    descricao = serializers.CharField(max_length=120, required=False, allow_blank=True)
    inclui = serializers.ListField(
        child=serializers.CharField(max_length=120), max_length=8, required=False
    )
    a_mais = serializers.ListField(
        child=serializers.CharField(max_length=120), max_length=8, required=False
    )
    a_venda = serializers.BooleanField(required=False)
    destaque = serializers.BooleanField(required=False)


class CriarPlanoSerializer(PlanoEntradaSerializer):
    duplicado_de = serializers.IntegerField(
        required=False, allow_null=True, help_text="O plano de 'Começar de'. Só para a auditoria."
    )


class EditarPlanoSerializer(PlanoEntradaSerializer):
    """Só os campos que mudam, mais o `atualizado_em` do `GET`."""

    ordem = serializers.IntegerField(min_value=1, max_value=100, required=False)
    atualizado_em = serializers.DateTimeField()

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for nome, campo in self.fields.items():
            if nome != "atualizado_em":
                campo.required = False


def rotulos_recursos() -> dict[str, str]:
    return {str(valor): str(rotulo) for valor, rotulo in Recurso.choices}


def _detalhe(plano: Plano, empresas: int | None = None) -> dict[str, Any]:
    dados = planos.plano_detalhado(plano, empresas)
    return {**PlanoSerializer(dados.pop("plano")).data, **dados}


class PlanosView(APIView):
    def get_permissions(self) -> list[Any]:
        if self.request.method == "POST":
            return [p() for p in EDITAR]
        return [p() for p in VER]

    @extend_schema(
        responses=ListaDePlanosSerializer,
        operation_id="plataforma_planos_list",
        summary="Planos (PLT-03, PLT-11, PLT-21)",
    )
    def get(self, request: Request) -> Response:
        contagem = planos.empresas_nos_planos()
        lista = list(Plano.objects.order_by("ordem", "id"))
        for plano in lista:
            plano.empresas_no_plano = contagem.get(plano.pk, 0)  # type: ignore[attr-defined]
        return envelope_sem_paginas(
            PlanoSerializer(lista, many=True).data,
            {"rotulos_recursos": rotulos_recursos()},
        )

    @extend_schema(
        request=CriarPlanoSerializer,
        responses={201: PlanoGravadoSerializer},
        operation_id="plataforma_planos_create",
        summary="Criar plano (PLT-21; só o Dono, 2 etapas recentes)",
    )
    def post(self, request: Request) -> Response:
        exigir_2_etapas_recentes(request)
        gravado = planos.criar_plano(request.data)
        return Response(
            {"mensagem": gravado.mensagem, "plano": _detalhe(gravado.plano, gravado.empresas)},
            status=status.HTTP_201_CREATED,
        )


class PlanoView(APIView):
    permission_classes = EDITAR

    @extend_schema(
        responses=PlanoDetalheSerializer,
        operation_id="plataforma_planos_retrieve",
        summary="Um plano, com as travas (PLT-21, PLT-12)",
    )
    def get(self, request: Request, pk: int) -> Response:
        return Response(_detalhe(planos.plano_do_painel(pk)))

    @extend_schema(
        request=EditarPlanoSerializer,
        responses=PlanoGravadoSerializer,
        operation_id="plataforma_planos_partial_update",
        summary="Editar plano (PLT-21, PLT-05; só o Dono, 2 etapas recentes)",
    )
    def patch(self, request: Request, pk: int) -> Response:
        exigir_2_etapas_recentes(request)
        gravado = planos.editar_plano(pk, request.data)
        return Response(
            {"mensagem": gravado.mensagem, "plano": _detalhe(gravado.plano, gravado.empresas)}
        )
