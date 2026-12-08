"""API pública da vitrine, sem login (T-483; `VEN-24` a `VEN-28`; ADR 0045; contrato em
`docs/api/vitrine.md`).

No host da empresa, sob `/api/publico/vitrine/`. Sem autenticação (nenhum cookie nem token é
lido), `Cache-Control: no-store` em toda resposta. O plano (recurso `vitrine`), o status da empresa
e a chave do site são conferidos pelo resolvedor (`vendas.vitrine_publica`), e não por
`ModuloDoPlanoOu404`, para que todo caso que não abre faça as mesmas consultas e responda o mesmo
404 (ADR 0045, item 4). O `POST` de contato confere a vitrine aberta antes dos limites.

Serializers de lista fechada, próprios, sem herdar de nenhum outro: o teste confere o conjunto
exato de chaves (`VEN-25`, "Nunca saem").
"""

import time
from typing import Any, NoReturn

from django.conf import settings
from django.http import Http404, HttpResponseRedirect
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView

from apps.plataforma.models import Recurso
from comum.erros import MuitasTentativas
from comum.limites import (
    LIMITES_DO_CONTATO_DA_VITRINE,
    VitrineCabecalhoPorIP,
    VitrineFotoPorIP,
    VitrinePaginaPorIP,
    permite_contato_da_empresa,
)

from .. import selectors, vitrine_publica
from ..vitrine_publica import NaoEncontradaNaVitrine

NAO_ENCONTRADA = inline_serializer(
    "VitrineNaoEncontrada",
    fields={"codigo": serializers.CharField(), "aberta": serializers.BooleanField()},
)


# --- Serializers (lista fechada) ---


class EmpresaDaVitrineSerializer(serializers.Serializer[Any]):
    nome_exibicao = serializers.CharField()
    logo_url = serializers.CharField(allow_null=True)
    cor_marca = serializers.CharField(allow_null=True)
    rodape = serializers.CharField(help_text="razão social e CNPJ")


class WhatsappDaVitrineSerializer(serializers.Serializer[Any]):
    rotulo = serializers.CharField()
    link = serializers.CharField(help_text="wa.me com a mensagem já codificada (VEN-26)")


class ContatoDaVitrineSerializer(serializers.Serializer[Any]):
    titulo = serializers.CharField()
    filial = serializers.CharField()
    endereco = serializers.CharField()
    horario = serializers.CharField()
    telefone = serializers.CharField()


class FotoDaVitrineSerializer(serializers.Serializer[Any]):
    cartao = serializers.CharField()
    grande = serializers.CharField()


class VeiculoDaVitrineSerializer(serializers.Serializer[Any]):
    codigo = serializers.CharField()
    caminho = serializers.CharField()
    titulo = serializers.CharField()
    tipo = serializers.CharField()
    ano_modelo = serializers.IntegerField()
    anos = serializers.CharField()
    km = serializers.CharField(allow_null=True)
    cor = serializers.CharField()
    combustivel = serializers.CharField(allow_null=True)
    linha_de_dados = serializers.CharField()
    placa_final = serializers.CharField()
    revisoes = serializers.CharField(allow_null=True)
    preco = serializers.CharField()
    destaque = serializers.BooleanField()
    rotulo_quero = serializers.CharField()
    capa = FotoDaVitrineSerializer(allow_null=True)
    whatsapp = WhatsappDaVitrineSerializer()


class VeiculoComFotosSerializer(VeiculoDaVitrineSerializer):
    fotos = FotoDaVitrineSerializer(many=True)


class OpcaoDoFormularioSerializer(serializers.Serializer[Any]):
    codigo = serializers.CharField()
    rotulo = serializers.CharField()


class FormularioDaVitrineSerializer(serializers.Serializer[Any]):
    marca = serializers.CharField(help_text="marca anti-robô; volta no POST")
    veiculos = OpcaoDoFormularioSerializer(many=True)
    escolhido = serializers.CharField(allow_null=True)
    autorizacao = serializers.CharField()
    aviso = serializers.CharField()
    botao = serializers.CharField()


class MetadadosDaVitrineSerializer(serializers.Serializer[Any]):
    titulo = serializers.CharField()
    descricao = serializers.CharField()
    og_titulo = serializers.CharField()
    og_descricao = serializers.CharField()
    og_imagem = serializers.CharField(allow_null=True)
    canonico = serializers.CharField(allow_null=True)
    indexar = serializers.BooleanField()


class DestaqueDaVitrineSerializer(serializers.Serializer[Any]):
    etiqueta = serializers.CharField(allow_null=True)
    titulo = serializers.CharField()
    texto_apoio = serializers.CharField(allow_null=True)
    contagem = serializers.CharField()
    veiculo = VeiculoDaVitrineSerializer(allow_null=True)


class FiltroDaVitrineSerializer(serializers.Serializer[Any]):
    valor = serializers.CharField()
    rotulo = serializers.CharField()
    contagem = serializers.CharField()


class ListaVaziaSerializer(serializers.Serializer[Any]):
    texto = serializers.CharField()
    whatsapp = WhatsappDaVitrineSerializer()


class ListaDaVitrineSerializer(serializers.Serializer[Any]):
    titulo = serializers.CharField()
    filtros = FiltroDaVitrineSerializer(many=True, allow_null=True)
    veiculos = VeiculoDaVitrineSerializer(many=True)
    contagem = serializers.CharField()
    vazia = ListaVaziaSerializer(allow_null=True)


class EmpresaDoCabecalhoSerializer(EmpresaDaVitrineSerializer):
    rodape = serializers.CharField(
        allow_null=True, help_text="razão social e CNPJ; null com a vitrine fechada"
    )


class CabecalhoDaVitrineSerializer(serializers.Serializer[Any]):
    aberta = serializers.BooleanField()
    empresa = EmpresaDoCabecalhoSerializer()


class PaginaDaVitrineSerializer(serializers.Serializer[Any]):
    empresa = EmpresaDaVitrineSerializer()
    whatsapp = WhatsappDaVitrineSerializer()
    destaque = DestaqueDaVitrineSerializer()
    lista = ListaDaVitrineSerializer()
    contato = ContatoDaVitrineSerializer(allow_null=True)
    formulario = FormularioDaVitrineSerializer()
    metadados = MetadadosDaVitrineSerializer()


class PaginaDoVeiculoSerializer(serializers.Serializer[Any]):
    empresa = EmpresaDaVitrineSerializer()
    veiculo = VeiculoComFotosSerializer()
    contato = ContatoDaVitrineSerializer(allow_null=True)
    formulario = FormularioDaVitrineSerializer()
    whatsapp = WhatsappDaVitrineSerializer()
    metadados = MetadadosDaVitrineSerializer()


class SelecaoVaziaSerializer(serializers.Serializer[Any]):
    texto = serializers.CharField()
    botao = serializers.CharField()
    caminho = serializers.CharField()


class PaginaDaSelecaoSerializer(serializers.Serializer[Any]):
    empresa = EmpresaDaVitrineSerializer()
    titulo = serializers.CharField()
    contagem = serializers.CharField(
        allow_null=True, help_text='"Moto Rápida · 2 motos"; null sem nenhum veículo (VEN-25)'
    )
    whatsapp = WhatsappDaVitrineSerializer()
    veiculos = VeiculoDaVitrineSerializer(many=True)
    vazia = SelecaoVaziaSerializer(allow_null=True)
    contato = ContatoDaVitrineSerializer(allow_null=True)
    metadados = MetadadosDaVitrineSerializer()


class ContatoEntradaSerializer(serializers.Serializer[Any]):
    """Só para o OpenAPI: a validação, com as mensagens da `VEN-27`, é do serviço."""

    nome = serializers.CharField(required=False, allow_blank=True)
    whatsapp = serializers.CharField(required=False, allow_blank=True, help_text="só dígitos")
    veiculo = serializers.CharField(required=False, allow_blank=True, help_text="o código")
    autorizo = serializers.BooleanField(required=False)
    marca = serializers.CharField(required=False, allow_blank=True)
    site = serializers.CharField(required=False, allow_blank=True, help_text="isca: vazio")


class ContatoEnviadoSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField()


# --- Views ---


class VitrineAbertaOu404(BasePermission):
    """O `POST` de contato com a vitrine fechada para no 404 único, antes dos limites."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        if not selectors.vitrine_aberta():
            raise NaoEncontradaNaVitrine(False)
        return True


class ViewDaVitrinePublica(APIView):
    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    throttle_classes = [VitrinePaginaPorIP]
    recurso_do_plano = Recurso.VITRINE  # conferido no resolvedor, com o 404 único

    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, NaoEncontradaNaVitrine):
            return Response(
                {"codigo": "nao_encontrada", "aberta": exc.aberta},
                status=status.HTTP_404_NOT_FOUND,
            )
        if isinstance(exc, Http404):
            return Response(
                {"codigo": "nao_encontrada", "aberta": selectors.vitrine_aberta()},
                status=status.HTTP_404_NOT_FOUND,
            )
        return super().handle_exception(exc)

    def finalize_response(self, request: Request, response: Any, *args: Any, **kwargs: Any) -> Any:
        resposta = super().finalize_response(request, response, *args, **kwargs)
        resposta["Cache-Control"] = "no-store"
        return resposta


class CabecalhoView(ViewDaVitrinePublica):
    throttle_classes = [VitrineCabecalhoPorIP]

    @extend_schema(
        responses=CabecalhoDaVitrineSerializer,
        summary="Marca da empresa e se a vitrine abre (VEN-24, VEN-25)",
    )
    def get(self, request: Request) -> Response:
        return Response(CabecalhoDaVitrineSerializer(vitrine_publica.cabecalho()).data)


class VitrineView(ViewDaVitrinePublica):
    @extend_schema(
        responses={200: PaginaDaVitrineSerializer, 404: NAO_ENCONTRADA},
        summary="A vitrine: destaque, lista, contato e formulário (VEN-24 a VEN-27)",
    )
    def get(self, request: Request) -> Response:
        return Response(PaginaDaVitrineSerializer(vitrine_publica.pagina_da_vitrine()).data)


class VeiculoDaVitrineView(ViewDaVitrinePublica):
    @extend_schema(
        responses={200: PaginaDoVeiculoSerializer, 404: NAO_ENCONTRADA},
        summary="A página de um veículo da vitrine, pelo código (VEN-24, VEN-25)",
    )
    def get(self, request: Request, codigo: str) -> Response:
        return Response(PaginaDoVeiculoSerializer(vitrine_publica.pagina_do_veiculo(codigo)).data)


class SelecaoDaVitrineView(ViewDaVitrinePublica):
    @extend_schema(
        responses={200: PaginaDaSelecaoSerializer, 404: NAO_ENCONTRADA},
        summary="A seleção: veículos, contagem e contato, sem formulário (VEN-21, VEN-24, VEN-25)",
    )
    def get(self, request: Request, codigo: str) -> Response:
        return Response(PaginaDaSelecaoSerializer(vitrine_publica.pagina_da_selecao(codigo)).data)


class FotoDaVitrineView(ViewDaVitrinePublica):
    throttle_classes = [VitrineFotoPorIP]

    @extend_schema(
        responses={
            302: OpenApiResponse(description="URL assinada de 120 s da variante"),
            404: NAO_ENCONTRADA,
        },
        summary="Foto pública de um veículo da vitrine (VEN-25, ADR 0045, item 8)",
    )
    def get(self, request: Request, codigo: str, posicao: int, tamanho: str) -> Any:
        return HttpResponseRedirect(vitrine_publica.url_da_foto(codigo, posicao, tamanho))


def _relogio() -> float:
    """O relógio do piso (monotônico); o teste troca esta função e a `_dormir`."""
    return time.monotonic()


def _dormir(segundos: float) -> None:
    time.sleep(segundos)


def _esperar_o_piso(inicio: float) -> None:
    """Todo 201 do contato (verdadeiro, repetido e robô) sai depois do mesmo piso de tempo desde
    o início do pedido, para o tempo não contar quem já é interessado nem que o robô foi pego
    (ADR 0045, item 9; `VEN-27`; segurança, S4 de 01 dez 2026). O piso fica acima do envio
    verdadeiro, que é o mais lento (60 a 70 ms na medida da segurança)."""
    falta = settings.GIRO_VITRINE_PISO_DO_CONTATO_MS / 1000 - (_relogio() - inicio)
    if falta > 0:
        _dormir(falta)


class ContatoDaVitrineView(ViewDaVitrinePublica):
    permission_classes = [AllowAny, VitrineAbertaOu404]
    throttle_classes = list[type[BaseThrottle]](LIMITES_DO_CONTATO_DA_VITRINE)

    def throttled(self, request: Request, wait: float | None) -> NoReturn:
        raise MuitasTentativas("muitas_requisicoes", vitrine_publica.MUITOS_CONTATOS)

    @extend_schema(
        request=ContatoEntradaSerializer,
        responses={201: ContatoEnviadoSerializer, 404: NAO_ENCONTRADA},
        summary="Formulário de contato da vitrine: cria o interessado (VEN-27, VEN-28)",
    )
    def post(self, request: Request) -> Response:
        inicio = _relogio()
        dados = request.data if isinstance(request.data, dict) else {}
        mensagem = vitrine_publica.receber_contato(dict(dados), permite_contato_da_empresa)
        _esperar_o_piso(inicio)
        return Response({"mensagem": mensagem}, status=status.HTTP_201_CREATED)


VIEWS_DA_VITRINE_PUBLICA = (
    CabecalhoView,
    VitrineView,
    VeiculoDaVitrineView,
    SelecaoDaVitrineView,
    FotoDaVitrineView,
    ContatoDaVitrineView,
)
