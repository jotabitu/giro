"""Rotas de "Veículos à venda": o mostruário e os controles da vitrine (`VEN-20` a `VEN-23`;
ADR 0044, item 6; `docs/api/vendas.md`, seção "Veículos à venda"; T-418).

- Mostruário e PDF: recurso `vendas_comissoes`, administrador, gerente e vendedor.
- Link de vários, "No site", "Destacar", a chave do site e a configuração: recurso `vitrine`.
- O suporte (PLT-07) não gera link para o cliente; com "só ver", só lê.
"""

from typing import Any
from urllib.parse import quote

from django.http import Http404, HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response

from apps.filiais.models import Filial
from apps.plataforma.models import Recurso
from apps.veiculos.models import VENDAVEIS, Veiculo
from comum.erros import SemPermissao
from comum.limites import PdfDoMostruarioPorUsuario, SelecaoDaVitrinePorUsuario
from comum.permissoes import com_padrao, exige_perfil, filiais_permitidas

from .. import folheto, mostruario, selectors, vitrine
from ..textos import whatsapp_texto
from .fase_1c import SUPORTE_NAO_GERA_LINK, _filiais
from .views import ViewDeVendas

VENDEM: list[type[BasePermission]] = com_padrao(
    exige_perfil("administrador", "gerente", "vendedor")
)
CONTROLAM: list[type[BasePermission]] = com_padrao(exige_perfil("administrador", "gerente"))
DE_OUTRA_FILIAL = ("VEN-22", mostruario.OUTRA_FILIAL)
ESCOLHA_UM = "Escolha ao menos um veículo."


# --- Serializers (lista fechada de campos: nunca compra, custo, margem nem FIPE, VEN-20) ---


class CapaSerializer(serializers.Serializer[Any]):
    url = serializers.CharField(allow_null=True, help_text="URL assinada de 15 minutos (AUD-05)")
    largura = serializers.IntegerField(allow_null=True)
    altura = serializers.IntegerField(allow_null=True)


class VitrineDoCartaoSerializer(serializers.Serializer[Any]):
    no_site = serializers.BooleanField()
    destaque = serializers.BooleanField(required=False, help_text="só administrador e gerente")


class AcaoSerializer(serializers.Serializer[Any]):
    permitido = serializers.BooleanField()
    motivo = serializers.CharField(allow_null=True)


class EnviarLinkSerializer(AcaoSerializer):
    link = serializers.CharField(allow_null=True, help_text="só com `permitido`")


class AcoesDoCartaoSerializer(serializers.Serializer[Any]):
    mostrar_ao_cliente = serializers.BooleanField()
    pdf = serializers.BooleanField()
    enviar_link = EnviarLinkSerializer(required=False, help_text="só com o recurso `vitrine`")
    no_site = AcaoSerializer(required=False, help_text="só administrador e gerente, no Completo")
    destacar = AcaoSerializer(required=False, help_text="só administrador e gerente, no Completo")


class CartaoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    marca_modelo = serializers.CharField()
    placa = serializers.CharField()
    ano_modelo = serializers.IntegerField()
    km_atual = serializers.IntegerField()
    km_texto = serializers.CharField()
    valor_venda_centavos = serializers.IntegerField(allow_null=True)
    capa = CapaSerializer(allow_null=True, help_text="nula sem foto: a tela mostra 'Sem foto'")
    vitrine = VitrineDoCartaoSerializer(required=False, help_text="só com o recurso `vitrine`")
    acoes = AcoesDoCartaoSerializer()


class AcoesDaFaixaSerializer(serializers.Serializer[Any]):
    publicar = serializers.BooleanField()
    configurar = serializers.BooleanField()


class FaixaSerializer(serializers.Serializer[Any]):
    publicada = serializers.BooleanField()
    titulo_faixa = serializers.CharField()
    endereco = serializers.CharField()
    url = serializers.CharField()
    aparecem = serializers.IntegerField()
    total = serializers.IntegerField()
    contatos_7_dias = serializers.IntegerField()
    texto = serializers.CharField()
    acoes = AcoesDaFaixaSerializer()


class PdfDeVariosSerializer(serializers.Serializer[Any]):
    maximo = serializers.IntegerField(help_text="teto de veículos no PDF (24)")
    motivo_acima = serializers.CharField(
        help_text='a tela trava "Baixar PDF" com mais de `maximo` escolhidos e mostra este texto'
    )


class MostruarioSerializer(serializers.Serializer[Any]):
    texto_topo = serializers.CharField()
    vazio = serializers.CharField(allow_null=True)
    veiculos = CartaoSerializer(many=True)
    pdf_de_varios = PdfDeVariosSerializer(help_text="teto do PDF de vários (VEN-21)")
    vitrine = FaixaSerializer(required=False, help_text="só administrador e gerente, no Completo")


class VeiculosEscolhidosSerializer(serializers.Serializer[Any]):
    veiculos = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        max_length=100,
        error_messages={"empty": ESCOLHA_UM, "required": ESCOLHA_UM},
        help_text="na ordem do mostruário",
    )


class VeiculosDoPdfSerializer(VeiculosEscolhidosSerializer):
    """Os mesmos campos; com mais de 24 veículos, 400 `VEN-21` (`mostruario.PDF_MAXIMO`)."""

    def validate_veiculos(self, ids: list[int]) -> list[int]:
        mostruario.conferir_teto_do_pdf(ids)
        return ids


class SelecaoCriadaSerializer(serializers.Serializer[Any]):
    link = serializers.CharField()
    levados = serializers.IntegerField()
    fora = serializers.IntegerField()
    mensagem = serializers.CharField()


class NoSiteSerializer(serializers.Serializer[Any]):
    no_site = serializers.BooleanField()


class PublicacaoSerializer(serializers.Serializer[Any]):
    publicada = serializers.BooleanField()


class FilialDaVitrineSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()


class ConfiguracaoVitrineSerializer(serializers.Serializer[Any]):
    etiqueta = serializers.CharField(allow_blank=True)
    titulo = serializers.CharField(allow_blank=True)
    texto_apoio = serializers.CharField(allow_blank=True)
    mostrar_km_revisoes = serializers.BooleanField()
    whatsapp = serializers.CharField(allow_blank=True, help_text="só dígitos")
    whatsapp_texto = serializers.CharField(allow_blank=True)
    filial_exibida = FilialDaVitrineSerializer(
        allow_null=True, help_text="a gravada, se ativa; senão a matriz"
    )
    filiais = FilialDaVitrineSerializer(many=True, help_text="só as ativas")
    publicada = serializers.BooleanField()


class ConfigurarVitrineSerializer(serializers.Serializer[Any]):
    """Os tamanhos e o WhatsApp se conferem no serviço, com as mensagens da regra (VEN-22)."""

    etiqueta = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)
    titulo = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)
    texto_apoio = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)
    mostrar_km_revisoes = serializers.BooleanField(required=False)
    whatsapp = serializers.CharField(
        required=False, allow_blank=True, help_text="com ou sem máscara; a API guarda os dígitos"
    )
    filial_exibida = serializers.IntegerField(
        required=False, error_messages={"invalid": "Escolha uma filial ativa."}
    )


# --- Apoio ---


def _escolhidos(
    request: Request, entrada_de: type[VeiculosEscolhidosSerializer] = VeiculosEscolhidosSerializer
) -> list[Veiculo]:
    entrada = entrada_de(data=request.data)
    entrada.is_valid(raise_exception=True)
    filiais = [f.pk for f in _filiais(request)]
    return mostruario.escolhidos(filiais, entrada.validated_data["veiculos"])


def _veiculo_controlado(request: Request, pk: int) -> Veiculo:
    """O veículo vendável (senão 404, `VEN-01`) das filiais da pessoa (senão 403, `VEN-22`)."""
    veiculo: Veiculo | None = Veiculo.objects.filter(pk=pk, status__in=VENDAVEIS).first()
    if veiculo is None:
        raise Http404
    if veiculo.filial_id not in filiais_permitidas(request.user):
        raise SemPermissao(*DE_OUTRA_FILIAL)
    return veiculo


def _configuracao_da_tela() -> dict[str, Any]:
    configuracao = selectors.configuracao_vitrine()
    exibida = selectors.filial_exibida(configuracao)
    ativas = Filial.objects.filter(ativo=True).order_by("-matriz", "nome", "id")
    return {
        "etiqueta": configuracao.etiqueta,
        "titulo": configuracao.titulo,
        "texto_apoio": configuracao.texto_apoio,
        "mostrar_km_revisoes": configuracao.mostrar_km_revisoes,
        "whatsapp": configuracao.whatsapp,
        "whatsapp_texto": whatsapp_texto(configuracao.whatsapp),
        "filial_exibida": {"id": exibida.pk, "nome": exibida.nome} if exibida else None,
        "filiais": [{"id": f.pk, "nome": f.nome} for f in ativas],
        "publicada": configuracao.publicada,
    }


# --- Views ---


class MostruarioView(ViewDeVendas):
    permission_classes = VENDEM
    suporte_somente_leitura = True

    @extend_schema(
        responses=MostruarioSerializer,
        parameters=[OpenApiParameter("filial", int)],
        summary="Mostruário dos veículos à venda (VEN-20 a VEN-23)",
    )
    def get(self, request: Request) -> Response:
        filiais = [f.pk for f in _filiais(request)]
        return Response(MostruarioSerializer(mostruario.montar(request.user, filiais)).data)


class PdfDoMostruarioView(ViewDeVendas):
    permission_classes = VENDEM
    throttle_classes = [PdfDoMostruarioPorUsuario]
    # O PDF não grava nada: o suporte em "só ver" também baixa (VEN-21, PLT-07).
    suporte_somente_leitura = True
    suporte_metodos_de_leitura = frozenset({"POST"})

    @extend_schema(
        request=VeiculosDoPdfSerializer,
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
        summary="PDF de um ou de até 24 veículos à venda (VEN-21); mensagem em Giro-Mensagem",
    )
    def post(self, request: Request) -> HttpResponse:
        gerado = folheto.gerar(_escolhidos(request, VeiculosDoPdfSerializer))
        resposta = HttpResponse(gerado.conteudo, content_type="application/pdf")
        resposta["Content-Disposition"] = f'attachment; filename="{gerado.nome_arquivo}"'
        resposta["Cache-Control"] = "no-store"
        resposta["X-Content-Type-Options"] = "nosniff"
        resposta["Giro-Mensagem"] = quote(gerado.mensagem)
        return resposta


class SelecaoView(ViewDeVendas):
    permission_classes = VENDEM
    recurso_do_plano = Recurso.VITRINE
    throttle_classes = [SelecaoDaVitrinePorUsuario]
    suporte_proibido = True
    mensagem_suporte_proibido = SUPORTE_NAO_GERA_LINK

    @extend_schema(
        request=VeiculosEscolhidosSerializer,
        responses={201: SelecaoCriadaSerializer},
        summary="Link de vários veículos da vitrine (VEN-21)",
    )
    def post(self, request: Request) -> Response:
        criada = vitrine.criar_selecao(_escolhidos(request), request.user)
        corpo = {
            "link": vitrine.link_da_selecao(criada.selecao),
            "levados": criada.levados,
            "fora": criada.fora,
            "mensagem": vitrine.mensagem_da_selecao(criada.levados, criada.fora),
        }
        return Response(
            SelecaoCriadaSerializer(corpo).data,
            status=status.HTTP_201_CREATED,
            headers={"Cache-Control": "no-store"},
        )


class ViewDaVitrine(ViewDeVendas):
    permission_classes = CONTROLAM
    recurso_do_plano = Recurso.VITRINE


class NoSiteView(ViewDaVitrine):
    @extend_schema(
        request=NoSiteSerializer,
        responses=CartaoSerializer,
        summary='"No site" de um veículo (VEN-22)',
    )
    def post(self, request: Request, pk: int) -> Response:
        entrada = NoSiteSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        veiculo = _veiculo_controlado(request, pk)
        vitrine.ligar_no_site(veiculo, entrada.validated_data["no_site"])
        veiculo.refresh_from_db()
        return Response(CartaoSerializer(mostruario.um_cartao(veiculo, request.user)).data)


class DestacarView(ViewDaVitrine):
    @extend_schema(
        request=None,
        responses=MostruarioSerializer,
        summary="Destacar um veículo na vitrine (VEN-22); devolve o mostruário",
    )
    def post(self, request: Request, pk: int) -> Response:
        vitrine.destacar(_veiculo_controlado(request, pk))
        filiais = [f.pk for f in _filiais(request)]
        return Response(MostruarioSerializer(mostruario.montar(request.user, filiais)).data)


class ConfiguracaoVitrineView(ViewDaVitrine):
    suporte_somente_leitura = True

    @extend_schema(
        responses=ConfiguracaoVitrineSerializer, summary="Configuração da vitrine (VEN-22)"
    )
    def get(self, request: Request) -> Response:
        return Response(ConfiguracaoVitrineSerializer(_configuracao_da_tela()).data)

    @extend_schema(
        request=ConfigurarVitrineSerializer,
        responses=ConfiguracaoVitrineSerializer,
        summary="Mudar a configuração da vitrine (VEN-22)",
    )
    def patch(self, request: Request) -> Response:
        entrada = ConfigurarVitrineSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        vitrine.configurar(dict(entrada.validated_data))
        return Response(ConfiguracaoVitrineSerializer(_configuracao_da_tela()).data)


class PublicacaoView(ViewDaVitrine):
    @extend_schema(
        request=PublicacaoSerializer,
        responses=FaixaSerializer,
        summary='Chave "Site publicado" (VEN-22); devolve a faixa',
    )
    def post(self, request: Request) -> Response:
        entrada = PublicacaoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        vitrine.publicar(entrada.validated_data["publicada"])
        filiais = [f.pk for f in _filiais(request)]
        return Response(FaixaSerializer(mostruario.faixa_das_filiais(request.user, filiais)).data)
