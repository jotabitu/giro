"""Views finas da importação por planilha (docs/api/importacao.md).

Só o administrador (IMP-09, ponto T-542 · 4: é parte da Administração e do assistente de
implantação). O suporte Giro entra com o alcance de um administrador: lê nos dois modos e
importa, corrige e desfaz com "ver e editar" (PLT-07); as linhas de clientes saem resumidas
para ele (AUD-09).
"""

from typing import Any

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import Serializer
from rest_framework.views import APIView

from comum.erros import ErroDeValidacao
from comum.paginacao import PaginacaoPorCursor, envelope_sem_paginas
from comum.permissoes import com_padrao, exige_perfil

from .. import colunas, selectors, services
from ..models import Importacao, StatusLinha, TipoImportacao
from .serializers import (
    AjusteDeColunasSerializer,
    CorrecaoSerializer,
    EdicaoDaImportacaoSerializer,
    EnvioSerializer,
    EscolhaDeTiposSerializer,
    ImportacaoSerializer,
    LinhaSerializer,
    ListaDeImportacoesSerializer,
    ListaDeLinhasSerializer,
    PreparoSerializer,
)

ADMINISTRADOR: list[type[BasePermission]] = com_padrao(exige_perfil("administrador"))
CSV = "text/csv; charset=utf-8"


def _entrada(classe: type[Serializer[Any]], request: Request) -> dict[str, Any]:
    entrada = classe(data=request.data)
    entrada.is_valid(raise_exception=True)
    return dict(entrada.validated_data)


def _importacao(pk: int) -> Importacao:
    importacao: Importacao = get_object_or_404(
        Importacao.objects.select_related("filial_padrao"), pk=pk
    )
    return importacao


def _representacao(
    request: Request, importacao: Importacao, codigo: int = status.HTTP_200_OK
) -> Response:
    importacao = _importacao(importacao.pk)
    dados = selectors.representacao(importacao, request.user)
    return Response(ImportacaoSerializer(dados).data, status=codigo)


def _linha(request: Request, importacao: Importacao, linha: Any) -> Response:
    dados = selectors.linha(linha, importacao.tipo, request.user)
    return Response(LinhaSerializer(dados).data)


class Administrador(APIView):
    permission_classes = ADMINISTRADOR


class Leitura(Administrador):
    suporte_somente_leitura = True  # o suporte lê nos dois modos


class ImportacoesView(Leitura):
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        responses=ListaDeImportacoesSerializer,
        parameters=[OpenApiParameter("tipo", enum=list(TipoImportacao.values))],
        operation_id="importacoes_list",
        summary="Importações anteriores (IMP-15): as 20 mais recentes do tipo",
    )
    def get(self, request: Request) -> Response:
        tipo = request.query_params.get("tipo") or None
        dados = [selectors.representacao(i, request.user) for i in selectors.anteriores(tipo)]
        return envelope_sem_paginas(ImportacaoSerializer(dados, many=True).data)

    @extend_schema(
        request={"multipart/form-data": EnvioSerializer},
        responses={202: ImportacaoSerializer},
        summary="Enviar planilha (IMP-02, IMP-10): liga as colunas e confere em segundo plano",
    )
    def post(self, request: Request) -> Response:
        dados = _entrada(EnvioSerializer, request)
        importacao = services.enviar(
            dados["tipo"], dados["arquivo"], dados.get("filial_id"), origem=dados["origem"]
        )
        return _representacao(request, importacao, status.HTTP_202_ACCEPTED)


class ModeloView(Leitura):
    @extend_schema(
        parameters=[OpenApiParameter("tipo", enum=list(TipoImportacao.values), required=True)],
        responses={(200, "text/csv"): OpenApiTypes.BINARY},
        summary="Modelo .csv separado por ponto e vírgula, com uma linha de exemplo (IMP-09)",
    )
    def get(self, request: Request) -> HttpResponse:
        tipo = request.query_params.get("tipo", "")
        if tipo not in TipoImportacao.values:
            raise ErroDeValidacao({"tipo": ["Use veiculos ou clientes."]})
        resposta = HttpResponse(colunas.modelo_csv(tipo), content_type=CSV)
        resposta["Content-Disposition"] = f'attachment; filename="modelo-{tipo}.csv"'
        resposta["X-Content-Type-Options"] = "nosniff"
        return resposta


class ImportacaoView(Leitura):
    @extend_schema(responses=ImportacaoSerializer, summary="Importação")
    def get(self, request: Request, pk: int) -> Response:
        return _representacao(request, _importacao(pk))

    @extend_schema(
        request=EdicaoDaImportacaoSerializer,
        responses=ImportacaoSerializer,
        summary='Quem já é cliente: "Completar o cadastro" ou "Pular" (IMP-12)',
    )
    def patch(self, request: Request, pk: int) -> Response:
        # Escrita: o suporte "só ver" recebe 403 PLT-07 na autenticação (só lê aqui).
        dados = _entrada(EdicaoDaImportacaoSerializer, request)
        importacao = services.escolher_ja_cadastrados(_importacao(pk), dados["ja_cadastrados"])
        return _representacao(request, importacao)


class LinhasView(Leitura):
    @extend_schema(
        responses=ListaDeLinhasSerializer,
        parameters=[OpenApiParameter("status", enum=list(StatusLinha.values))],
        summary="Linhas da planilha, na ordem da planilha (IMP-11)",
    )
    def get(self, request: Request, pk: int) -> Response:
        importacao = _importacao(pk)
        linhas = importacao.itens.all()
        filtro = request.query_params.get("status")
        if filtro in StatusLinha.values:
            linhas = linhas.filter(status=filtro)
        paginacao = PaginacaoPorCursor()
        paginacao.ordering = ("numero",)  # type: ignore[assignment]
        pagina = paginacao.paginate_queryset(linhas, request, view=self) or []
        dados = [selectors.linha(item, importacao.tipo, request.user) for item in pagina]
        return paginacao.get_paginated_response(LinhaSerializer(dados, many=True).data)


class LinhaView(Administrador):
    @extend_schema(
        request=CorrecaoSerializer,
        responses=LinhaSerializer,
        summary="Corrigir na célula: confere a linha na hora (IMP-11)",
    )
    def patch(self, request: Request, pk: int, numero: int) -> Response:
        dados = _entrada(CorrecaoSerializer, request)
        importacao = _importacao(pk)
        linha = services.corrigir(
            importacao,
            numero,
            dados.get("dados") or {},
            dados.get("tipo_veiculo"),
            mudar_tipo="tipo_veiculo" in dados,
        )
        return _linha(request, importacao, linha)


class ColunasView(Administrador):
    @extend_schema(
        request=AjusteDeColunasSerializer,
        responses={202: ImportacaoSerializer},
        summary='"Ajustar": muda as ligações das colunas e refaz a conferência (IMP-10)',
    )
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(AjusteDeColunasSerializer, request)
        importacao = services.ajustar_colunas(_importacao(pk), dados["ligacoes"])
        return _representacao(request, importacao, status.HTTP_202_ACCEPTED)


class TiposView(Administrador):
    @extend_schema(
        request=EscolhaDeTiposSerializer,
        responses=ImportacaoSerializer,
        summary="Veículo de cada modelo (IMP-08)",
    )
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(EscolhaDeTiposSerializer, request)
        importacao = services.escolher_tipos(_importacao(pk), dados["modelos"])
        return _representacao(request, importacao)


class PreparoView(Leitura):
    @extend_schema(
        parameters=[OpenApiParameter("filial_id", int)],
        responses=PreparoSerializer,
        summary="Antes de enviar veículos: a filial e se dá para importar (IMP-08)",
    )
    def get(self, request: Request) -> Response:
        texto = request.query_params.get("filial_id", "")
        filial_id = int(texto) if texto.isdigit() else None
        return Response(PreparoSerializer(selectors.preparo(filial_id)).data)


class IgnorarLinhaView(Administrador):
    @extend_schema(request=None, responses=LinhaSerializer, summary="Tirar a linha da importação")
    def post(self, request: Request, pk: int, numero: int) -> Response:
        importacao = _importacao(pk)
        return _linha(request, importacao, services.ignorar(importacao, numero))


class ImportarView(Administrador):
    @extend_schema(
        request=None,
        responses={202: ImportacaoSerializer},
        summary="Importar as prontas (até o limite do plano, IMP-03) e completar (IMP-12)",
    )
    def post(self, request: Request, pk: int) -> Response:
        importacao = services.importar(_importacao(pk))
        return _representacao(request, importacao, status.HTTP_202_ACCEPTED)


class DesfazerView(Administrador):
    @extend_schema(
        request=None,
        responses={202: ImportacaoSerializer},
        summary="Desfazer a importação, até 24 horas do primeiro Importar (IMP-15)",
    )
    def post(self, request: Request, pk: int) -> Response:
        importacao = services.desfazer(_importacao(pk))
        return _representacao(request, importacao, status.HTTP_202_ACCEPTED)


class CancelarView(Administrador):
    @extend_schema(request=None, responses=ImportacaoSerializer, summary="Cancelar")
    def post(self, request: Request, pk: int) -> Response:
        return _representacao(request, services.cancelar(_importacao(pk)))
