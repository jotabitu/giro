"""Views finas de veículos, categorias, preços e extras (docs/api/veiculos.md).

Ver a frota é de todos os perfis, no escopo das suas filiais (USR-07); fora dele, 404. O
vistoriador vê sem valores, e não abre preços nem extras (D-25, USR-09). Escrever segue a tabela
"Quem pode" do contrato.
"""

from typing import Any

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import Serializer
from rest_framework.views import APIView

from apps.filiais.selectors import filtrar_por_filial
from comum import relogio
from comum.documentos import placa_com_hifen
from comum.limites import LIMITES_DA_LEITURA_DE_DOCUMENTO
from comum.paginacao import PaginacaoPorCursor
from comum.permissoes import com_padrao, exige_perfil
from integracoes.leitura_documentos import LeituraOcupada

from .. import catalogo, leitura, placa_fipe, selectors, services
from ..models import Extra, SituacaoFipe, Veiculo
from .serializers import (
    BaixarSerializer,
    BloquearVeiculoSerializer,
    ConsultaPlacaEntradaSerializer,
    ConsultaPlacaSerializer,
    ConsultaPlacaSituacaoSerializer,
    CorrigirIdentificacaoSerializer,
    CorrigirKmSerializer,
    DesbloquearVeiculoSerializer,
    DocumentoEntradaSerializer,
    DocumentoSerializer,
    ExtraEntradaSerializer,
    ExtraSerializer,
    FiltroDeModelosSerializer,
    FipeEntradaSerializer,
    FotoDaGaleriaEntradaSerializer,
    GaleriaAlteradaSerializer,
    GaleriaDoEditarSerializer,
    KmSerializer,
    LeituraCrlvEntradaSerializer,
    LeituraCrlvNoEditarSerializer,
    LeituraCrlvSerializer,
    LigarPlanoSerializer,
    ListaDeDocumentosSerializer,
    ListaDeExtrasSerializer,
    ListaDeModelosSerializer,
    ListaDeVeiculosSerializer,
    ModeloSerializer,
    PedidoAprovacaoCriadoSerializer,
    PrecosDoVeiculoSerializer,
    PrecosEntradaSerializer,
    VeiculoComCrlvEntradaSerializer,
    VeiculoComDadosDoDocumentoSerializer,
    VeiculoDetalheSerializer,
    VeiculoEdicaoSerializer,
    VeiculoEntradaSerializer,
    VeiculoExcluidoSerializer,
    VeiculoSerializer,
    _pontuar,
)

SO_ADMINISTRADOR: list[type[BasePermission]] = com_padrao(exige_perfil("administrador"))
GESTAO: list[type[BasePermission]] = com_padrao(exige_perfil("administrador", "gerente"))
LEITURA_DE_KM: list[type[BasePermission]] = com_padrao(
    exige_perfil("administrador", "gerente", "vistoriador")
)
# Preços e extras são só dinheiro: todos menos o vistoriador (D-25, USR-09).
VEEM_VALORES: list[type[BasePermission]] = com_padrao(
    exige_perfil("administrador", "gerente", "vendedor", "financeiro")
)


def _entrada(classe: type[Serializer[Any]], request: Request) -> dict[str, Any]:
    entrada = classe(data=request.data)
    entrada.is_valid(raise_exception=True)
    return dict(entrada.validated_data)


def _entrada_da_query(classe: type[Serializer[Any]], request: Request) -> dict[str, Any]:
    entrada = classe(data=request.query_params)
    entrada.is_valid(raise_exception=True)
    return dict(entrada.validated_data)


def _veiculo(request: Request, pk: int) -> Veiculo:
    """Só no escopo de filiais da pessoa; fora dele, 404 (USR-07)."""
    return get_object_or_404(selectors.no_escopo(request.user).select_related("filial"), pk=pk)


def _representacao(
    veiculo: Veiculo, request: Request, codigo: int = status.HTTP_200_OK, detalhe: bool = False
) -> Response:
    """A ficha (`detalhe`) ou a resposta do `POST` e do `PATCH`, as duas com os blocos da
    VEI-09 (T-421)."""
    veiculo = Veiculo.objects.select_related("filial").get(pk=veiculo.pk)
    dados = selectors.representacao(
        veiculo, request.user, detalhe=detalhe, com_dados_do_documento=True
    )
    classe = VeiculoDetalheSerializer if detalhe else VeiculoComDadosDoDocumentoSerializer
    return Response(_para(request, classe(dados).data), status=codigo)


def _para(request: Request, dados: Any) -> Any:
    """O vistoriador não recebe valores (D-25, USR-09)."""
    return dados if selectors.ve_valores(request.user) else selectors.sem_valores(dados)


# --- Frota ---


class VeiculosView(APIView):
    suporte_somente_leitura = True  # o suporte em "só ver" lê (PLT-07)
    # JSON; ou multipart com o CRLV lido (VEI-08, docs/api/veiculos.md).
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self) -> Any:
        if self.request.method == "POST":
            return [permissao() for permissao in GESTAO]
        return super().get_permissions()

    @extend_schema(
        responses=ListaDeVeiculosSerializer,
        operation_id="veiculos_list",
        parameters=[
            OpenApiParameter("status", str),
            OpenApiParameter("tipo_veiculo", enum=["moto", "carro"]),
            OpenApiParameter("busca", str),
            OpenApiParameter("ordem", enum=list(selectors.ORDENS)),
            OpenApiParameter("fipe_situacao", enum=list(SituacaoFipe.values)),  # T-422
            OpenApiParameter("em_movimentacao", bool),
            OpenApiParameter("movimentavel", bool),
            OpenApiParameter(
                "vendavel",
                bool,
                description=(
                    "Nova venda (VEN-01, T-543): os que podem ser vendidos, todo veículo menos o "
                    "alugado, o reservado, o vendido e o baixado."
                ),
            ),
            OpenApiParameter(
                "para_locacao",
                enum=list(selectors.PARA_LOCACAO),
                description=(
                    "Nova locação (T-523): os veículos que ela oferece para o tipo. "
                    "`intencao_compra`: com o plano de compra ligado, nenhum com a LOC-18 "
                    "desligada. `comum`: com um plano de aluguel ligado (VEI-15) e o aluguel "
                    "do veículo ligado (VEI-21)."
                ),
            ),
        ],
        summary="Frota (VEI-06)",
    )
    def get(self, request: Request) -> Response:
        parametros = request.query_params
        da_filial = filtrar_por_filial(Veiculo.objects.all(), request)
        da_filial = selectors.do_tipo(da_filial, parametros.get("tipo_veiculo"))
        contagens = selectors.contagens(da_filial)
        qs = selectors.filtrar(
            selectors.anotar_tem_plano_ligado(da_filial.select_related("filial")),
            status=parametros.get("status"),
            busca=parametros.get("busca"),
            vendavel=parametros.get("vendavel") == "true",
            fipe_situacao=parametros.get("fipe_situacao"),
        )
        qs = selectors.com_movimentacao(
            qs,
            request.user,
            em_movimentacao=parametros.get("em_movimentacao") == "true",
            movimentavel=parametros.get("movimentavel") == "true",
        )
        qs = selectors.para_locacao(qs, parametros.get("para_locacao"))
        paginacao = PaginacaoPorCursor()
        ordem = selectors.ORDENS.get(parametros.get("ordem", ""), selectors.ORDENS["placa"])
        paginacao.ordering = (ordem, "id")  # type: ignore[assignment]
        pagina = paginacao.paginate_queryset(qs, request, view=self) or []
        hoje = relogio.hoje()
        documentos = selectors.resumos_de_documentos({v.pk for v in pagina}, hoje)
        dados = [selectors.representacao(v, request.user, documentos=documentos) for v in pagina]
        return paginacao.get_paginated_response(
            _para(request, VeiculoSerializer(dados, many=True).data),
            extras={"contagens": contagens},
        )

    @extend_schema(
        request={
            "application/json": VeiculoEntradaSerializer,
            "multipart/form-data": VeiculoComCrlvEntradaSerializer,
        },
        responses={201: VeiculoComDadosDoDocumentoSerializer},
        summary="Cadastrar veículo (VEI-01, PLT-03), com o CRLV lido em multipart (VEI-08)",
    )
    def post(self, request: Request) -> Response:
        if request.content_type.startswith("multipart/"):
            dados = _entrada(VeiculoComCrlvEntradaSerializer, request)
            arquivo = dados.pop("crlv_arquivo", None)
            validade = dados.pop("crlv_validade", None)
            exercicio = dados.pop("crlv_exercicio", None)
            comprovante = dados.pop("leitura", None)
            if arquivo is not None:
                veiculo = services.cadastrar_com_crlv(
                    dados, arquivo, validade, exercicio, comprovante, request.user
                )
                return _representacao(veiculo, request, status.HTTP_201_CREATED)
        else:
            dados = _entrada(VeiculoEntradaSerializer, request)
        veiculo = services.cadastrar(dados)
        return _representacao(veiculo, request, status.HTTP_201_CREATED)


class LeituraCrlvView(APIView):
    """Preencher pelo CRLV-e (VEI-08, ADR 0026). Não grava nada. Administrador e gerente; o
    suporte só em "ver e editar" (em "só ver", 403 `PLT-07`)."""

    permission_classes = GESTAO
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = LIMITES_DA_LEITURA_DE_DOCUMENTO

    @extend_schema(
        request={"multipart/form-data": LeituraCrlvEntradaSerializer},
        responses={200: LeituraCrlvSerializer},
        operation_id="veiculos_leitura_crlv_create",
        summary="Ler o CRLV-e em PDF, sem gravar (VEI-08)",
    )
    def post(self, request: Request) -> Response:
        return _ler_crlv(request, LeituraCrlvSerializer)


def _ler_crlv(
    request: Request, classe: type[Serializer[Any]], veiculo: Veiculo | None = None
) -> Response:
    try:
        corpo = leitura.ler_crlv(request.FILES.get("arquivo"), request.user, veiculo)
    except LeituraOcupada:
        return Response(
            {
                "codigo": "leitura_ocupada",
                "mensagem": "Muitas leituras ao mesmo tempo. Tente de novo em instantes.",
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            headers={"Retry-After": "5", "Cache-Control": "no-store"},
        )
    return Response(classe(corpo).data, headers={"Cache-Control": "no-store"})


class LeituraCrlvDoVeiculoView(APIView):
    """Ler o CRLV-e no editar (T-421, padrão A do ponto em aberto): a mesma leitura, perfis e
    limites do cadastro, no veículo das filiais da pessoa (404 fora delas). Confere a placa e o
    chassi (422 `crlv_outro_veiculo`) e não grava nada, nem substitui o documento CRLV."""

    permission_classes = GESTAO
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = LIMITES_DA_LEITURA_DE_DOCUMENTO

    @extend_schema(
        request={"multipart/form-data": LeituraCrlvEntradaSerializer},
        responses={200: LeituraCrlvNoEditarSerializer},
        operation_id="veiculos_leitura_crlv_do_veiculo_create",
        summary="Ler o CRLV-e em PDF no editar do veículo, sem gravar (VEI-08, VEI-09)",
    )
    def post(self, request: Request, pk: int) -> Response:
        return _ler_crlv(request, LeituraCrlvNoEditarSerializer, _veiculo(request, pk))


class ModelosView(APIView):
    """O catálogo de marcas e modelos, local e igual para todas as empresas (VEI-08, ADR 0026,
    item 7). Para quem vê veículos: todos os perfis (`pode.veiculos` nunca é `nao`)."""

    suporte_somente_leitura = True  # o suporte em "só ver" lê (PLT-07)

    @extend_schema(
        responses=ListaDeModelosSerializer,
        operation_id="veiculos_modelos_list",
        parameters=[
            OpenApiParameter("tipo", enum=list(catalogo.TIPOS)),
            OpenApiParameter("marca", str),
            OpenApiParameter("busca", str),
        ],
        summary="Catálogo de marcas e modelos (VEI-08)",
    )
    def get(self, request: Request) -> Response:
        filtro = _entrada_da_query(FiltroDeModelosSerializer, request)
        modelos = catalogo.listar(**filtro)
        dados = [
            {
                "marca": m.marca,
                "modelo": m.modelo,
                "tipo": m.tipo,
                "marca_id": m.marca_id,  # T-422 (ADR 0038, item 4)
                "modelo_id": m.modelo_id,
            }
            for m in modelos
        ]
        return Response({"resultados": ModeloSerializer(dados, many=True).data})


class VeiculoView(APIView):
    suporte_somente_leitura = True  # o suporte em "só ver" lê (PLT-07)

    def get_permissions(self) -> Any:
        if self.request.method == "PATCH":
            return [permissao() for permissao in GESTAO]
        return super().get_permissions()

    @extend_schema(responses=VeiculoDetalheSerializer, summary="Ficha do veículo (VEI-06)")
    def get(self, request: Request, pk: int) -> Response:
        return _representacao(_veiculo(request, pk), request, detalhe=True)

    @extend_schema(
        request=VeiculoEdicaoSerializer,
        responses=VeiculoComDadosDoDocumentoSerializer,
        summary="Editar veículo (VEI-09), com o comprovante da leitura no editar (VEI-08)",
    )
    def patch(self, request: Request, pk: int) -> Response:
        entrada = VeiculoEdicaoSerializer(data=request.data, partial=True)
        entrada.is_valid(raise_exception=True)
        dados = dict(entrada.validated_data)
        comprovante = dados.pop("leitura", None)
        veiculo = services.editar(
            _veiculo(request, pk), dados, leitura=comprovante, usuario=request.user
        )
        return _representacao(veiculo, request)


class CorrigirIdentificacaoView(APIView):
    permission_classes = SO_ADMINISTRADOR

    @extend_schema(
        request=CorrigirIdentificacaoSerializer,
        responses=VeiculoSerializer,
        summary="Corrigir placa ou chassi (VEI-01)",
    )
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(CorrigirIdentificacaoSerializer, request)
        veiculo = services.corrigir_identificacao(
            _veiculo(request, pk), dados["motivo"], dados.get("placa"), dados.get("chassi")
        )
        return _representacao(veiculo, request)


# --- Ações de status ---


class BloquearView(APIView):
    permission_classes = GESTAO

    @extend_schema(
        request=BloquearVeiculoSerializer, responses=VeiculoSerializer, summary="Bloquear"
    )
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(BloquearVeiculoSerializer, request)
        return _representacao(services.bloquear(_veiculo(request, pk), dados["motivo"]), request)


class DesbloquearView(APIView):
    permission_classes = GESTAO

    @extend_schema(
        request=DesbloquearVeiculoSerializer, responses=VeiculoSerializer, summary="Desbloquear"
    )
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(DesbloquearVeiculoSerializer, request)
        veiculo = services.desbloquear(_veiculo(request, pk), dados.get("motivo"))
        return _representacao(veiculo, request)


class PrecosDoVeiculoView(APIView):
    """Planos e preços do veículo (VEI-12 a VEI-17, ADR 0041). Ler: quem vê valores, nas suas
    filiais (o vistoriador não vê dinheiro, USR-09); salvar: o administrador (o gerente recebe
    403, padrão A de "quem edita"). O suporte Giro só vê (VEI-12): lê nos dois modos, e o `PUT`
    responde 403 `PLT-07` mesmo com "ver e editar"."""

    suporte_somente_leitura = True  # o suporte em "só ver" lê (PLT-07)
    suporte_proibido = frozenset({"PUT"})  # VEI-12: o suporte Giro só vê

    def get_permissions(self) -> Any:
        permissoes = SO_ADMINISTRADOR if self.request.method == "PUT" else VEEM_VALORES
        return [permissao() for permissao in permissoes]

    @extend_schema(
        responses=PrecosDoVeiculoSerializer,
        operation_id="veiculos_precos_retrieve",
        summary="Planos e preços do veículo (VEI-12 a VEI-17)",
    )
    def get(self, request: Request, pk: int) -> Response:
        veiculo = _veiculo(request, pk)
        return Response(
            PrecosDoVeiculoSerializer(selectors.precos_do_veiculo(veiculo, request.user)).data
        )

    @extend_schema(
        request=PrecosEntradaSerializer,
        responses=PrecosDoVeiculoSerializer,
        operation_id="veiculos_precos_update",
        summary="Salvar os preços do veículo (VEI-12 a VEI-17)",
    )
    def put(self, request: Request, pk: int) -> Response:
        dados = _entrada(PrecosEntradaSerializer, request)
        confirmar = dados.pop("confirmar_juros", False)
        services.salvar_precos(
            _veiculo(request, pk), dados, por=request.user, confirmar_juros=confirmar
        )
        veiculo = _veiculo(request, pk)
        return Response(
            PrecosDoVeiculoSerializer(selectors.precos_do_veiculo(veiculo, request.user)).data
        )


class SimularPrecosView(APIView):
    """O mesmo corpo do `PUT`, sem gravar (ADR 0005); o frontend chama a cada mudança. É parte de
    editar: o suporte Giro, que só vê (VEI-12), recebe 403 `PLT-07`."""

    permission_classes = SO_ADMINISTRADOR
    suporte_proibido = True

    @extend_schema(
        request=PrecosEntradaSerializer,
        responses=PrecosDoVeiculoSerializer,
        operation_id="veiculos_precos_simular_create",
        summary="Simular os preços do veículo, sem gravar (VEI-13, VEI-16)",
    )
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(PrecosEntradaSerializer, request)
        dados.pop("confirmar_juros", None)
        veiculo = _veiculo(request, pk)
        documento = services.simular_precos(veiculo, dados)
        pede = services.pede_confirmacao_juros(veiculo, documento.compra)
        corpo = selectors.precos_do_veiculo(veiculo, request.user, documento, pede_confirmacao=pede)
        return Response(PrecosDoVeiculoSerializer(corpo).data)


class LigarPlanoView(APIView):
    """O liga e desliga do cartão "Preços desta moto" da ficha (VEI-12), com confirmação na
    tela. O suporte Giro só vê (VEI-12): 403 `PLT-07`."""

    permission_classes = SO_ADMINISTRADOR
    suporte_proibido = True

    @extend_schema(
        request=LigarPlanoSerializer,
        responses=PrecosDoVeiculoSerializer,
        operation_id="veiculos_precos_planos_ligado_create",
        summary="Ligar ou desligar um plano do veículo (VEI-12, VEI-15)",
    )
    def post(self, request: Request, pk: int, plano_id: int) -> Response:
        dados = _entrada(LigarPlanoSerializer, request)
        services.ligar_plano(_veiculo(request, pk), plano_id, dados["ligado"], por=request.user)
        veiculo = _veiculo(request, pk)
        return Response(
            PrecosDoVeiculoSerializer(selectors.precos_do_veiculo(veiculo, request.user)).data
        )


class BaixarView(APIView):
    permission_classes = SO_ADMINISTRADOR

    @extend_schema(request=BaixarSerializer, responses=VeiculoSerializer, summary="Baixar")
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(BaixarSerializer, request)
        veiculo = services.baixar(_veiculo(request, pk), dados["motivo"], dados["descricao"])
        return _representacao(veiculo, request)


class ExcluirView(APIView):
    """VEI-22 (T-515): administrador e gerente, no escopo de filiais (fora dele, 404, USR-07). O
    suporte Giro não exclui, nem em "ver e editar" (403 `PLT-07`)."""

    permission_classes = GESTAO
    suporte_proibido = True

    @extend_schema(
        request=None,
        responses=VeiculoExcluidoSerializer,
        summary="Excluir o veículo sem histórico (VEI-22)",
    )
    def post(self, request: Request, pk: int) -> Response:
        veiculo = services.excluir(_veiculo(request, pk))
        # O aviso da Frota depois de excluir, pronto para a tela.
        mensagem = f"Veículo {placa_com_hifen(veiculo.placa)} excluído."
        return Response(VeiculoExcluidoSerializer({"id": veiculo.pk, "mensagem": mensagem}).data)


# --- Km ---


class KmView(APIView):
    permission_classes = LEITURA_DE_KM

    @extend_schema(request=KmSerializer, responses=VeiculoSerializer, summary="Registrar km")
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(KmSerializer, request)
        return _representacao(services.atualizar_km(_veiculo(request, pk), dados["km"]), request)


class CorrigirKmView(APIView):
    """Gerente e administrador corrigem na hora (200). O vistoriador abre o pedido APR-06 e
    recebe 202 com o pedido; o km só muda quando o gerente aprovar."""

    permission_classes = LEITURA_DE_KM

    @extend_schema(
        request=CorrigirKmSerializer,
        responses={200: VeiculoSerializer, 202: PedidoAprovacaoCriadoSerializer},
        summary="Corrigir km (VEI-01, APR-06)",
    )
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(CorrigirKmSerializer, request)
        veiculo = _veiculo(request, pk)
        if getattr(request.user, "perfil", "") == "vistoriador":
            pedido = services.pedir_correcao_km(veiculo, dados["km"], dados["motivo"], request.user)
            return Response(
                {"pedido_aprovacao": pedido.como_dict()}, status=status.HTTP_202_ACCEPTED
            )
        veiculo = services.corrigir_km(veiculo, dados["km"], dados["motivo"])
        return _representacao(veiculo, request)


# --- Documentos (VEI-03, AUD-05) ---


def _documentos(veiculo: Veiculo, historico: bool = False) -> Response:
    hoje = relogio.hoje()
    dados = [
        selectors.representacao_documento(d, hoje)
        for d in selectors.documentos(veiculo, historico=historico)
    ]
    return Response(ListaDeDocumentosSerializer({"resultados": dados}).data)


class DocumentosView(APIView):
    """Ver é de todos no escopo de filiais; enviar, de administrador e gerente."""

    parser_classes = [MultiPartParser, FormParser]
    suporte_somente_leitura = True  # o suporte em "só ver" lê (PLT-07)

    def get_permissions(self) -> Any:
        if self.request.method == "POST":
            return [permissao() for permissao in GESTAO]
        return super().get_permissions()

    @extend_schema(
        responses=ListaDeDocumentosSerializer,
        operation_id="veiculos_documentos_list",
        summary="Documentos ativos, com URL assinada de 15 minutos (VEI-03, AUD-05)",
    )
    def get(self, request: Request, pk: int) -> Response:
        return _documentos(_veiculo(request, pk))

    @extend_schema(
        request={"multipart/form-data": DocumentoEntradaSerializer},
        responses={201: DocumentoSerializer},
        summary="Enviar ou renovar documento (VEI-03)",
    )
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(DocumentoEntradaSerializer, request)
        documento = services.enviar_documento(
            _veiculo(request, pk),
            dados["tipo"],
            dados["validade"],
            dados.get("arquivo"),
            dados.get("exercicio"),
        )
        corpo = selectors.representacao_documento(documento, relogio.hoje())
        return Response(DocumentoSerializer(corpo).data, status=status.HTTP_201_CREATED)


# --- Galeria do veículo (VEI-10, ADR 0036) ---


def _galeria(
    veiculo: Veiculo, request: Request, foto_id: int | None = None, codigo: int = 200
) -> Response:
    """A galeria inteira, no formato do `GET .../fotos/`; no envio e na troca, com `foto_id`."""
    veiculo = Veiculo.objects.get(pk=veiculo.pk)
    dados = selectors.galeria_do_editar(veiculo, request.user)
    if foto_id is None:
        return Response(GaleriaDoEditarSerializer(dados).data, status=codigo)
    corpo = GaleriaAlteradaSerializer({**dados, "foto_id": foto_id}).data
    return Response(corpo, status=codigo)


class FotosView(APIView):
    """Ver a galeria é de todos no escopo de filiais; enviar, de administrador e gerente. O
    suporte em "ver e editar" só vê; em "só ver", 403 `PLT-07` até no GET, porque a resposta
    traz links assinados das fotos (ADR 0013, item 2)."""

    parser_classes = [MultiPartParser, FormParser]
    # Sem `suporte_somente_leitura`: o "só ver" não lê esta rota (M-01 da revisão de 10 nov).
    suporte_proibido = frozenset({"POST"})

    def get_permissions(self) -> Any:
        if self.request.method == "POST":
            return [permissao() for permissao in GESTAO]
        return super().get_permissions()

    @extend_schema(
        responses=GaleriaDoEditarSerializer,
        operation_id="veiculos_fotos_list",
        summary="Galeria do veículo, com links de 15 minutos (VEI-10, AUD-05)",
    )
    def get(self, request: Request, pk: int) -> Response:
        return _galeria(_veiculo(request, pk), request)

    @extend_schema(
        request={"multipart/form-data": FotoDaGaleriaEntradaSerializer},
        responses={201: GaleriaAlteradaSerializer},
        summary="Enviar uma foto para a galeria (VEI-10)",
    )
    def post(self, request: Request, pk: int) -> Response:
        dados = _entrada(FotoDaGaleriaEntradaSerializer, request)
        veiculo = _veiculo(request, pk)
        foto = services.enviar_foto(veiculo, dados.get("arquivo"))
        return _galeria(veiculo, request, foto.pk, status.HTTP_201_CREATED)


class _AcaoNaFotoView(APIView):
    """Trocar, usar como capa e apagar: administrador e gerente; o suporte nunca (PLT-07)."""

    permission_classes = GESTAO
    suporte_proibido = True


class TrocarFotoView(_AcaoNaFotoView):
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        request={"multipart/form-data": FotoDaGaleriaEntradaSerializer},
        responses=GaleriaAlteradaSerializer,
        summary="Trocar uma foto da galeria, na mesma posição (VEI-10)",
    )
    def post(self, request: Request, pk: int, foto_id: int) -> Response:
        dados = _entrada(FotoDaGaleriaEntradaSerializer, request)
        veiculo = _veiculo(request, pk)
        nova = services.trocar_foto(veiculo, foto_id, dados.get("arquivo"))
        return _galeria(veiculo, request, nova.pk)


class CapaDaFotoView(_AcaoNaFotoView):
    @extend_schema(
        request=None,
        responses=GaleriaDoEditarSerializer,
        summary="Usar a foto como capa da galeria (VEI-10)",
    )
    def post(self, request: Request, pk: int, foto_id: int) -> Response:
        veiculo = _veiculo(request, pk)
        services.usar_como_capa(veiculo, foto_id)
        return _galeria(veiculo, request)


class ApagarFotoView(_AcaoNaFotoView):
    @extend_schema(
        request=None,
        responses=GaleriaDoEditarSerializer,
        summary="Apagar a foto da galeria; o arquivo fica guardado (VEI-10)",
    )
    def post(self, request: Request, pk: int, foto_id: int) -> Response:
        veiculo = _veiculo(request, pk)
        services.apagar_foto(veiculo, foto_id)
        return _galeria(veiculo, request)


class HistoricoDeDocumentosView(APIView):
    suporte_somente_leitura = True  # o suporte em "só ver" lê (PLT-07)

    @extend_schema(
        responses=ListaDeDocumentosSerializer,
        operation_id="veiculos_documentos_historico",
        summary="Todos os documentos, inclusive os renovados (VEI-03)",
    )
    def get(self, request: Request, pk: int) -> Response:
        return _documentos(_veiculo(request, pk), historico=True)


# --- Extras (LOC-02) ---


def _extra(extra: Extra, codigo: int = status.HTTP_200_OK) -> Response:
    return Response(ExtraSerializer(selectors.representacao_extra(extra)).data, status=codigo)


class ExtrasView(APIView):
    suporte_somente_leitura = True  # o suporte em "só ver" lê (PLT-07)

    def get_permissions(self) -> Any:
        permissoes = SO_ADMINISTRADOR if self.request.method == "POST" else VEEM_VALORES
        return [permissao() for permissao in permissoes]

    @extend_schema(
        responses=ListaDeExtrasSerializer,
        operation_id="extras_list",
        parameters=[OpenApiParameter("ativo", enum=["true", "false"])],
        summary="Extras da locação (LOC-02)",
    )
    def get(self, request: Request) -> Response:
        dados = [
            selectors.representacao_extra(e)
            for e in selectors.extras(request.query_params.get("ativo"))
        ]
        return Response({"resultados": ExtraSerializer(dados, many=True).data})

    @extend_schema(
        request=ExtraEntradaSerializer, responses={201: ExtraSerializer}, summary="Novo extra"
    )
    def post(self, request: Request) -> Response:
        extra = services.criar_extra(_entrada(ExtraEntradaSerializer, request))
        return _extra(extra, status.HTTP_201_CREATED)


class ExtraView(APIView):
    permission_classes = SO_ADMINISTRADOR

    @extend_schema(request=ExtraEntradaSerializer, responses=ExtraSerializer, summary="Editar")
    def patch(self, request: Request, pk: int) -> Response:
        entrada = ExtraEntradaSerializer(data=request.data, partial=True)
        entrada.is_valid(raise_exception=True)
        extra = get_object_or_404(Extra, pk=pk)
        return _extra(services.editar_extra(extra, dict(entrada.validated_data)))


class DesativarExtraView(APIView):
    permission_classes = SO_ADMINISTRADOR

    @extend_schema(request=None, responses=ExtraSerializer, summary="Desativar extra")
    def post(self, request: Request, pk: int) -> Response:
        return _extra(services.desativar_extra(get_object_or_404(Extra, pk=pk)))


# --- Referência FIPE (T-422, ADR 0038) ---


class FipeDoVeiculoView(APIView):
    """Atalho na ficha: escolher a versão FIPE, digitar o código ou limpar, sem abrir o editar.
    Sem chamada à API: o veículo fica `aguardando` até a próxima rodada."""

    permission_classes = GESTAO

    @extend_schema(
        request=FipeEntradaSerializer,
        responses=VeiculoComDadosDoDocumentoSerializer,
        summary="Escolher a versão FIPE (VEN-01, T-422)",
    )
    def post(self, request: Request, pk: int) -> Response:
        entrada = FipeEntradaSerializer(data=request.data)
        if not entrada.is_valid():
            raise ValidationError(_pontuar({"fipe": entrada.errors}))
        veiculo = services.escolher_versao_fipe(_veiculo(request, pk), dict(entrada.validated_data))
        return _representacao(veiculo, request)


class ConsultaPlacaView(APIView):
    """Consulta por placa (ADR 0038, item 8), desligada por padrão (`GIRO_FIPE_PLACA_ATIVA`).
    Não grava nada; a placa não vai para log nem Sentry (M-03). Ordem (B-05): perfil, formato,
    limite da empresa e só então a chamada."""

    permission_classes = GESTAO
    suporte_proibido = True  # o suporte Giro não gasta a cota de todas as empresas (B-05)

    @extend_schema(responses=ConsultaPlacaSituacaoSerializer, summary="Consulta por placa ligada?")
    def get(self, request: Request) -> Response:
        return Response(placa_fipe.situacao())

    @extend_schema(
        request=ConsultaPlacaEntradaSerializer,
        responses=ConsultaPlacaSerializer,
        summary="Consultar a placa na FIPE (VEI-08, T-422)",
    )
    def post(self, request: Request) -> Response:
        dados = _entrada(ConsultaPlacaEntradaSerializer, request)
        # Sem resultado, só `disponivel` e `mensagem`: o serializer poria as outras chaves nulas.
        return Response(placa_fipe.consultar(dados["placa"]))
