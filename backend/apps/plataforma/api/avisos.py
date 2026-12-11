"""Sino e "Avisos para mim" do painel da plataforma (PLT-22, PLT-23; `docs/api/plataforma.md`,
"Meu perfil e sino do painel"). A pessoa logada da equipe, as quatro funções; só os avisos dela.
"""

from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from comum.erros import ErroDeValidacao
from comum.limites import AvisosDaEquipePorUsuario

from .. import avisos
from ..models import GrupoAvisoEquipe
from ..permissoes import exige_permissao


class PreferenciaAvisoEquipeSerializer(serializers.Serializer[Any]):
    grupo = serializers.ChoiceField(choices=GrupoAvisoEquipe.choices)
    ligado = serializers.BooleanField()


class LigarAvisoEquipeSerializer(serializers.Serializer[Any]):
    """O `PATCH`: o grupo é conferido na view, contra os da função, para que qualquer grupo de
    fora (urgente, de outra função ou que não existe no painel, como o `resumo_do_dia`) receba
    a mesma frase do contrato (achado 2 do QA, T-539)."""

    grupo = serializers.CharField(max_length=30)
    ligado = serializers.BooleanField()


class AvisosDaEquipeSerializer(serializers.Serializer[Any]):
    resultados = PreferenciaAvisoEquipeSerializer(many=True)


class AvisoDoSinoDaEquipeSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    tipo = serializers.ChoiceField(choices=GrupoAvisoEquipe.choices)
    titulo = serializers.CharField(help_text="A linha de baixo; o nome do tipo é da tela.")
    link = serializers.CharField(help_text="Caminho interno do painel (começa com /) ou vazio")
    urgente = serializers.BooleanField()
    criado_em = serializers.DateTimeField()
    lida_em = serializers.DateTimeField(allow_null=True)


class SinoDaEquipeSerializer(serializers.Serializer[Any]):
    resultados = AvisoDoSinoDaEquipeSerializer(many=True)
    nao_lidas = serializers.IntegerField()
    proxima = serializers.IntegerField(allow_null=True)


class DaEquipe(APIView):
    """O limite é por pessoa, não por IP: a equipe no mesmo escritório (o mesmo IP do proxy) não
    divide o limite (achado 5 do QA, T-539)."""

    permission_classes = [IsAuthenticated, exige_permissao("ver_empresas")]
    throttle_classes: list[Any] = [AvisosDaEquipePorUsuario]


class AvisosDaEquipeView(DaEquipe):
    """Uma chave por clique, na hora, sem evento de auditoria (preferência pessoal)."""

    @extend_schema(responses=AvisosDaEquipeSerializer, summary="Avisos para mim no painel (PLT-22)")
    def get(self, request: Request) -> Response:
        return Response({"resultados": avisos.avisos_da_pessoa(request.user)})

    @extend_schema(
        request=PreferenciaAvisoEquipeSerializer,
        responses=AvisosDaEquipeSerializer,
        summary="Ligar ou desligar um aviso do painel",
    )
    def patch(self, request: Request) -> Response:
        dados = LigarAvisoEquipeSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        grupo: str = dados.validated_data["grupo"]
        usuario: Any = request.user
        if grupo not in avisos.grupos_com_chave(usuario.funcao_plataforma):
            raise ErroDeValidacao({"grupo": [avisos.FORA_DA_FUNCAO]})
        avisos.ligar_aviso(usuario, grupo, dados.validated_data["ligado"])
        return Response({"resultados": avisos.avisos_da_pessoa(usuario)})


def _pagina(request: Request) -> int:
    try:
        pagina = int(request.query_params.get("pagina", "1"))
    except ValueError:
        pagina = 1
    return min(max(pagina, 1), avisos.PAGINA_MAXIMA)


class SinoDaEquipeView(DaEquipe):
    @extend_schema(
        parameters=[
            OpenApiParameter("nao_lidas", bool, description="Só as não lidas (aba Não lidas)"),
            OpenApiParameter("pagina", int, description="Página de 20, de 1 a 1000"),
        ],
        responses=SinoDaEquipeSerializer,
        summary="Avisos do sino do painel (PLT-23)",
    )
    def get(self, request: Request) -> Response:
        nao_lidas = request.query_params.get("nao_lidas", "").lower() in {"true", "1"}
        return Response(
            avisos.pagina_do_sino(request.user, nao_lidas=nao_lidas, pagina=_pagina(request))
        )


class LerAvisoDaEquipeView(DaEquipe):
    @extend_schema(request=None, responses={204: None}, summary="Marcar um aviso como lido")
    def post(self, request: Request, pk: int) -> Response:
        avisos.ler(request.user, pk)
        return Response(status=204)


class LerTodosDaEquipeView(DaEquipe):
    @extend_schema(request=None, responses={204: None}, summary="Marcar todos como lidos")
    def post(self, request: Request) -> Response:
        avisos.ler_todas(request.user)
        return Response(status=204)
