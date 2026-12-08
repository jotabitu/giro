"""Rotas da própria pessoa em `notificacoes`: "Avisos para mim" (USR-17, `docs/api/perfil.md`)."""

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from comum.erros import ErroDeValidacao
from comum.limites import AcessoPorIP

from .. import selectors, services
from .serializers import AvisosParaMimSerializer, PreferenciaAvisoSerializer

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
