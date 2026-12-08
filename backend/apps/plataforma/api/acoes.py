"""Ações sobre a empresa e criar empresa pelo painel (T-525 leva 2; `docs/api/plataforma.md`,
"Ações sobre a empresa" e "POST empresas/"; PLT-01, PLT-04, PLT-09, PLT-16, PLT-17, PLT-18).

Ordem das conferências, igual em todas: 403 `PLT-09` (a função, pela `permission_classes`),
403 `2fa_recente` (só nos `POST` que gravam), 404, 400 `validacao` e, por último, o estado
(409 ou 422), que é do serviço. As `acoes` do detalhe usam a mesma conferência do estado.
"""

from datetime import UTC, datetime
from typing import Any

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from comum.autenticacao import CLAIM_AUTH_TIME, dois_fatores_recente, token_da_requisicao
from comum.erros import ErroDeValidacao, SemPermissao
from comum.limites import ChecarEmpresaPorUsuario

from .. import compra, selectors, services
from ..models import Empresa, Origem
from ..permissoes import exige_permissao
from .assinatura import SimulacaoSerializer, _simulacao
from .campos import CentavosEstritoField
from .compra import (
    AndamentoDoPedidoSerializer,
    CnpjEntradaSerializer,
    EmpresaDoPedidoSerializer,
    SituacaoDoCnpjSerializer,
    SubdominioEntradaSerializer,
    SubdominioSerializer,
)
from .serializers import EmpresaDetalheSerializer, PlanoResumoSerializer
from .suporte import SUPORTE_PEDE_2_ETAPAS

Permissoes = list[type[BasePermission]]
ESTENDER_E_MUDAR: Permissoes = [
    IsAuthenticated,
    exige_permissao("estender_teste_e_mudar_plano"),
]
SUSPENDER_E_REATIVAR: Permissoes = [IsAuthenticated, exige_permissao("suspender_empresa")]
CRIAR: Permissoes = [IsAuthenticated, exige_permissao("criar_empresa")]


def exigir_2_etapas_recentes(request: Request) -> None:
    """ADR 0046, item 5: sem `otp` no `amr` ou com `auth_time` de mais de 15 minutos, 403
    `2fa_recente`; a tela reconfirma e repete o pedido."""
    if not dois_fatores_recente(token_da_requisicao(request)):
        raise SemPermissao(*SUPORTE_PEDE_2_ETAPAS)


def _empresa(pk: int) -> Empresa:
    """A empresa pronta e não apagada; a apagada e a que não existe dão o mesmo 404."""
    empresa: Empresa = get_object_or_404(
        Empresa.objects.prontas().exclude(schema_name="public").filter(apagada_em__isnull=True),
        pk=pk,
    )
    return empresa


def _detalhe(request: Request, pk: int) -> dict[str, Any]:
    empresa = get_object_or_404(selectors.com_situacao(), pk=pk)
    return dict(EmpresaDetalheSerializer(selectors.detalhe_empresa(empresa, request.user)).data)


# --- Formato (OpenAPI) ---


class TextoCurto(serializers.CharField):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(max_length=500, trim_whitespace=True, **kwargs)


class PrimeiraFaturaSerializer(serializers.Serializer[Any]):
    vencimento = serializers.DateField()
    valor_centavos = serializers.IntegerField()


class OpcaoDeEstenderSerializer(serializers.Serializer[Any]):
    dias = serializers.IntegerField()
    novo_fim = serializers.DateField()
    primeira_fatura = PrimeiraFaturaSerializer()


class MotivoDaAcaoSerializer(serializers.Serializer[Any]):
    codigo = serializers.CharField()
    rotulo = serializers.CharField()


class OpcoesDeEstenderSerializer(serializers.Serializer[Any]):
    teste_fim = serializers.DateField()
    opcoes = OpcaoDeEstenderSerializer(many=True)
    motivos = MotivoDaAcaoSerializer(many=True)


class EstenderEntradaSerializer(serializers.Serializer[Any]):
    dias = serializers.ChoiceField(choices=list(services.DIAS_DA_EXTENSAO))
    motivo = serializers.ChoiceField(choices=list(services.MOTIVOS_DA_EXTENSAO))
    detalhe = TextoCurto(error_messages={"blank": "Escreva o detalhe."})


class ConfirmacaoPeloNomeSerializer(serializers.Serializer[Any]):
    nome = serializers.CharField()


class OpcoesDeSuspenderSerializer(serializers.Serializer[Any]):
    motivos = MotivoDaAcaoSerializer(many=True)
    confirmacao = ConfirmacaoPeloNomeSerializer()


class SuspenderEntradaSerializer(serializers.Serializer[Any]):
    motivo = serializers.ChoiceField(choices=list(services.MOTIVOS_DA_EQUIPE_PARA_SUSPENDER))
    detalhe = TextoCurto(error_messages={"blank": "Escreva o detalhe."})
    nome_confirmacao = serializers.CharField(max_length=150)


class ReativarEntradaSerializer(serializers.Serializer[Any]):
    motivo = TextoCurto(error_messages={"blank": "Escreva o motivo."})


class EmpresaDaMudancaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome_exibicao = serializers.CharField()
    status = serializers.CharField()


class AtualDaMudancaSerializer(serializers.Serializer[Any]):
    plano = PlanoResumoSerializer()
    ciclo = serializers.CharField()
    preco_contratado_centavos = serializers.IntegerField()


class CicloAgendadoSerializer(serializers.Serializer[Any]):
    plano = PlanoResumoSerializer()
    ciclo = serializers.CharField()
    vale_em = serializers.DateField()
    texto = serializers.CharField()


class PrecoNosCiclosSerializer(serializers.Serializer[Any]):
    mensal = serializers.IntegerField()
    anual = serializers.IntegerField()


class LimitesSerializer(serializers.Serializer[Any]):
    veiculos = serializers.IntegerField(allow_null=True)
    filiais = serializers.IntegerField(allow_null=True)
    usuarios = serializers.IntegerField(allow_null=True)


class PlanoDaMudancaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    atual = serializers.BooleanField()
    preco_centavos = PrecoNosCiclosSerializer()
    meses_cobrados_no_anual = serializers.IntegerField()
    limites = LimitesSerializer()
    cabe = serializers.BooleanField()
    nao_cabe = serializers.CharField(allow_null=True)


class OpcoesDeMudarPlanoSerializer(serializers.Serializer[Any]):
    empresa = EmpresaDaMudancaSerializer()
    atual = AtualDaMudancaSerializer()
    resumo = serializers.CharField()
    ciclo_agendado = CicloAgendadoSerializer(allow_null=True)
    planos = PlanoDaMudancaSerializer(many=True)
    aviso = serializers.CharField()


class MudancaEntradaSerializer(serializers.Serializer[Any]):
    plano_id = serializers.IntegerField()
    ciclo = serializers.ChoiceField(choices=Empresa.Ciclo.choices)


class ConfirmarMudancaEntradaSerializer(MudancaEntradaSerializer):
    motivo = TextoCurto(error_messages={"blank": "Escreva o motivo."})
    confirmar_valor_centavos = serializers.IntegerField(min_value=0)
    confirmar_preco_centavos = CentavosEstritoField(
        required=False,
        help_text="`preco_novo_centavos` do simular (ADR 0047). Diferente: 409 valor_mudou.",
    )


class MudancaFeitaSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField()
    empresa = EmpresaDetalheSerializer()


class AdministradorEntradaSerializer(serializers.Serializer[Any]):
    nome = serializers.CharField()
    email = serializers.CharField()
    celular = serializers.CharField()
    aceita_whatsapp = serializers.BooleanField(required=False)


class CriarEmpresaEntradaSerializer(serializers.Serializer[Any]):
    """Só descreve o corpo: a validação é a de `compra._ler_pedido_do_painel`, que junta os
    erros num 400. `origem` e afins no corpo são ignorados."""

    razao_social = serializers.CharField()
    nome_exibicao = serializers.CharField()
    cnpj = serializers.CharField()
    subdominio = serializers.CharField()
    cidade = serializers.CharField(required=False)
    uf = serializers.CharField(required=False)
    plano_id = serializers.IntegerField()
    ciclo = serializers.ChoiceField(choices=Empresa.Ciclo.choices, required=False)
    administrador = AdministradorEntradaSerializer()
    preco_centavos = CentavosEstritoField(
        required=False,
        help_text=(
            "O preço do plano no ciclo que a tela mostrou (ADR 0047). Diferente do de agora: "
            "409 preco_mudou."
        ),
    )


class PedidoDoPainelSerializer(serializers.Serializer[Any]):
    chave = serializers.UUIDField()
    status = serializers.CharField()


class PedidoCriadoNoPainelSerializer(serializers.Serializer[Any]):
    pedido = PedidoDoPainelSerializer()


class EmpresaDoPedidoDoPainelSerializer(EmpresaDoPedidoSerializer):
    id = serializers.IntegerField()


class AndamentoDoPainelSerializer(AndamentoDoPedidoSerializer):
    """S1: no painel, o `pronto` traz o `id` da empresa e nunca `acessar`."""

    empresa = EmpresaDoPedidoDoPainelSerializer(required=False)
    acessar = None  # type: ignore[assignment]


# --- Estender o teste (PLT-18) ---


class EstenderTesteView(APIView):
    permission_classes = ESTENDER_E_MUDAR

    @extend_schema(responses=OpcoesDeEstenderSerializer, summary="Opções de estender (PLT-18)")
    def get(self, request: Request, pk: int) -> Response:
        return Response(OpcoesDeEstenderSerializer(services.opcoes_de_estender(_empresa(pk))).data)

    @extend_schema(
        request=EstenderEntradaSerializer,
        responses=EmpresaDetalheSerializer,
        summary="Estender o teste (PLT-18)",
    )
    def post(self, request: Request, pk: int) -> Response:
        exigir_2_etapas_recentes(request)
        empresa = _empresa(pk)
        dados = EstenderEntradaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        services.estender_teste(empresa, **dados.validated_data)
        return Response(_detalhe(request, pk))


# --- Suspender e reativar (PLT-17, PLT-06) ---


class SuspenderView(APIView):
    permission_classes = SUSPENDER_E_REATIVAR

    @extend_schema(responses=OpcoesDeSuspenderSerializer, summary="Opções de suspender (PLT-17)")
    def get(self, request: Request, pk: int) -> Response:
        return Response(
            OpcoesDeSuspenderSerializer(services.opcoes_de_suspender(_empresa(pk))).data
        )

    @extend_schema(
        request=SuspenderEntradaSerializer,
        responses=EmpresaDetalheSerializer,
        summary="Suspender a empresa (PLT-17)",
    )
    def post(self, request: Request, pk: int) -> Response:
        exigir_2_etapas_recentes(request)
        empresa = _empresa(pk)
        dados = SuspenderEntradaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        services.suspender_empresa(empresa, **dados.validated_data)
        return Response(_detalhe(request, pk))


class ReativarView(APIView):
    permission_classes = SUSPENDER_E_REATIVAR

    @extend_schema(
        request=ReativarEntradaSerializer,
        responses=EmpresaDetalheSerializer,
        summary="Reativar a suspensa ou a cancelada (PLT-17, PLT-06)",
    )
    def post(self, request: Request, pk: int) -> Response:
        exigir_2_etapas_recentes(request)
        empresa = _empresa(pk)
        dados = ReativarEntradaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        services.reativar_empresa(empresa, motivo=dados.validated_data["motivo"])
        return Response(_detalhe(request, pk))


# --- Mudar plano ou ciclo (PLT-04, PLT-11) ---


def _plano(empresa: Empresa, plano_id: int) -> Any:
    try:
        return services.plano_para_mudar(plano_id, empresa)
    except services.PlanoForaDaVenda as erro:
        raise ErroDeValidacao({"plano_id": [erro.mensagem]}) from erro


class MudarPlanoView(APIView):
    permission_classes = ESTENDER_E_MUDAR

    @extend_schema(responses=OpcoesDeMudarPlanoSerializer, summary="Opções de mudar plano")
    def get(self, request: Request, pk: int) -> Response:
        return Response(
            OpcoesDeMudarPlanoSerializer(services.opcoes_de_mudar_plano(_empresa(pk))).data
        )

    @extend_schema(
        request=ConfirmarMudancaEntradaSerializer,
        responses=MudancaFeitaSerializer,
        summary="Mudar plano ou ciclo pela equipe (PLT-04)",
    )
    def post(self, request: Request, pk: int) -> Response:
        exigir_2_etapas_recentes(request)
        empresa = _empresa(pk)
        dados = ConfirmarMudancaEntradaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        pedido = dados.validated_data
        plano = _plano(empresa, pedido["plano_id"])
        mensagem = services.mudar_plano_pela_equipe(
            empresa,
            plano,
            pedido["ciclo"],
            pedido["motivo"],
            confirmar_valor_centavos=pedido["confirmar_valor_centavos"],
            confirmar_preco_centavos=pedido.get("confirmar_preco_centavos"),
        )
        return Response({"mensagem": mensagem, "empresa": _detalhe(request, pk)})


class SimularMudarPlanoView(APIView):
    permission_classes = ESTENDER_E_MUDAR

    @extend_schema(
        request=MudancaEntradaSerializer,
        responses=SimulacaoSerializer,
        summary="Simular a mudança pela equipe, sem gravar (PLT-04, ADR 0005)",
    )
    def post(self, request: Request, pk: int) -> Response:
        empresa = _empresa(pk)
        dados = MudancaEntradaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        plano = _plano(empresa, dados.validated_data["plano_id"])
        simulacao = services.simular_pela_equipe(empresa, plano, dados.validated_data["ciclo"])
        return Response(SimulacaoSerializer(_simulacao(simulacao)).data)


# --- Criar empresa (PLT-01, PLT-16; ADR 0040) ---


def criar_empresa(request: Request) -> Response:
    """`POST empresas/`, chamado pela `EmpresasView` depois da `criar_empresa` conferida."""
    exigir_2_etapas_recentes(request)
    momento = token_da_requisicao(request).get(CLAIM_AUTH_TIME)
    verificado_em = datetime.fromtimestamp(float(momento), tz=UTC)  # type: ignore[arg-type]
    resposta = compra.solicitar_criacao_pelo_painel(
        usuario=request.user, verificado_em=verificado_em, corpo=request.data
    )
    return Response(PedidoCriadoNoPainelSerializer(resposta).data, status=status.HTTP_202_ACCEPTED)


class PedidoDoPainelView(APIView):
    permission_classes = CRIAR

    @extend_schema(
        responses=AndamentoDoPainelSerializer,
        summary="Andamento da criação pelo painel, sem convite a mais (S1)",
    )
    def get(self, request: Request, chave: str) -> Response:
        return Response(compra.andamento_do_pedido(chave, com_acesso=False, origem=Origem.PAINEL))


class ChecarCnpjView(APIView):
    permission_classes = CRIAR
    throttle_classes = [ChecarEmpresaPorUsuario]

    @extend_schema(
        request=CnpjEntradaSerializer,
        responses=SituacaoDoCnpjSerializer,
        operation_id="plataforma_empresas_checar_cnpj",
        summary="Checagem do CNPJ para criar pelo painel (PLT-16)",
    )
    def post(self, request: Request) -> Response:
        corpo = request.data if isinstance(request.data, dict) else {}
        return Response(compra.checar_cnpj(corpo.get("cnpj")))


class ChecarSubdominioView(APIView):
    permission_classes = CRIAR
    throttle_classes = [ChecarEmpresaPorUsuario]

    @extend_schema(
        request=SubdominioEntradaSerializer,
        responses=SubdominioSerializer,
        operation_id="plataforma_empresas_checar_subdominio",
        summary="Endereço de acesso para criar pelo painel",
    )
    def post(self, request: Request) -> Response:
        corpo = request.data if isinstance(request.data, dict) else {}
        return Response(compra.checar_subdominio(corpo))
