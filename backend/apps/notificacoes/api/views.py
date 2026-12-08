"""Rotas da própria pessoa em `notificacoes`: "Avisos para mim" (USR-17, `docs/api/perfil.md`)."""

from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from comum.erros import ErroDeValidacao
from comum.limites import AcessoPorIP

from .. import selectors, services
from .serializers import AvisosParaMimSerializer, PreferenciaAvisoSerializer, SinoSerializer

GRUPO_FORA_DO_PERFIL = "Este aviso não está disponível para o seu perfil."


class MeusAvisosView(APIView):
    """Uma chave por clique, na hora, sem evento de auditoria (preferência pessoal). O suporte
    recebe 403 `PLT-07` em todos os métodos, também no GET; o limite é o das rotas de `auth/`."""

    suporte_proibido = True
    throttle_classes: list[Any] = [AcessoPorIP]

    @extend_schema(responses=AvisosParaMimSerializer, summary="Avisos para mim (USR-17)")
    def get(self, request: Request) -> Response:
        return Response({"resultados": selectors.avisos_da_pessoa(request.user)})

    @extend_schema(
        request=PreferenciaAvisoSerializer,
        responses=AvisosParaMimSerializer,
        summary="Ligar ou desligar um aviso",
    )
    def patch(self, request: Request) -> Response:
        dados = PreferenciaAvisoSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        grupo: str = dados.validated_data["grupo"]
        usuario: Any = request.user
        if not selectors.recebe(usuario, grupo):
            raise ErroDeValidacao({"grupo": [GRUPO_FORA_DO_PERFIL]})
        services.ligar_aviso(usuario, grupo, dados.validated_data["ligado"])
        return Response({"resultados": selectors.avisos_da_pessoa(usuario)})


# --- Sino (AUT-22) ---


class DoSino(APIView):
    """O sino é da pessoa logada: o suporte Giro não tem sino (403 `PLT-07`, também no GET)."""

    suporte_proibido = True


def _pagina(request: Request) -> int:
    try:
        pagina = int(request.query_params.get("pagina", "1"))
    except ValueError:
        pagina = 1
    return min(max(pagina, 1), selectors.PAGINA_MAXIMA)


class SinoView(DoSino):
    @extend_schema(
        parameters=[
            OpenApiParameter("nao_lidas", bool, description="Só as não lidas (aba Não lidas)"),
            OpenApiParameter("pagina", int, description="Página de 20, de 1 a 1000"),
        ],
        responses=SinoSerializer,
        summary="Avisos do sino (AUT-22)",
    )
    def get(self, request: Request) -> Response:
        nao_lidas = request.query_params.get("nao_lidas", "").lower() in {"true", "1"}
        return Response(
            selectors.pagina_do_sino(request.user, nao_lidas=nao_lidas, pagina=_pagina(request))
        )


class LerView(DoSino):
    @extend_schema(request=None, responses={204: None}, summary="Marcar um aviso como lido")
    def post(self, request: Request, pk: int) -> Response:
        services.ler(request.user, pk)
        return Response(status=204)


class LerTodasView(DoSino):
    @extend_schema(request=None, responses={204: None}, summary="Marcar todos como lidos")
    def post(self, request: Request) -> Response:
        services.ler_todas(request.user)
        return Response(status=204)
