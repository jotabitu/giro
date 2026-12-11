"""Faturas e cobrança no painel (T-525 leva 2; `docs/api/plataforma.md`, "Faturas e cobrança ·
leva 2"; PLT-02, PLT-09, PLT-14, PLT-19). Só `cobranca_e_faturas` (Dono e Financeiro).

Ordem das conferências, como nas ações sobre a empresa: 403 `PLT-09` (a função), 403
`2fa_recente` (só no `POST` do lote), 404, 400 `validacao` e, por último, o estado (409).
"""

from datetime import date
from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from comum import relogio
from comum.auditoria import ator_atual
from comum.erros import ErroDeValidacao
from comum.paginacao import PaginacaoPorCursor

from .. import cobranca
from ..permissoes import exige_permissao
from .acoes import exigir_2_etapas_recentes

# As mesmas escolhas de `FaturaRecenteSerializer`, para o OpenAPI não abrir outro enum.
STATUS_DA_FATURA = ["aberta", "paga", "atrasada", "cancelada"]
COBRANCA: list[type[BasePermission]] = [IsAuthenticated, exige_permissao("cobranca_e_faturas")]


# --- Formato (OpenAPI) ---


class EmpresaDaFaturaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome_exibicao = serializers.CharField()
    cnpj = serializers.CharField()
    apagada = serializers.BooleanField()


class EmpresaCurtaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome_exibicao = serializers.CharField()


class PlanoDaFaturaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()


class SituacaoDaFaturaSerializer(serializers.Serializer[Any]):
    rotulo = serializers.CharField()
    detalhe = serializers.CharField(allow_null=True)
    tom = serializers.CharField()  # perigo, info, sucesso ou neutro


class AcoesDaFaturaDoPainelSerializer(serializers.Serializer[Any]):
    cobrar = serializers.BooleanField()
    recibo = serializers.BooleanField()


class FaturaNaCobrancaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    codigo = serializers.CharField()
    empresa = EmpresaDaFaturaSerializer()
    plano = PlanoDaFaturaSerializer()
    tipo = serializers.ChoiceField(choices=["mensalidade", "diferenca_plano"])
    descricao = serializers.CharField()
    vencimento = serializers.DateField()
    valor_centavos = serializers.IntegerField()
    status = serializers.ChoiceField(choices=STATUS_DA_FATURA)
    forma = serializers.CharField(allow_null=True)  # cartao, pix_automatico ou boleto
    forma_rotulo = serializers.CharField(allow_null=True)
    cartao_recusado = serializers.BooleanField()
    situacao = SituacaoDaFaturaSerializer()
    pago_em = serializers.DateTimeField(allow_null=True)
    acoes = AcoesDaFaturaDoPainelSerializer()


class ResumoDaCobrancaSerializer(serializers.Serializer[Any]):
    recebido_centavos = serializers.IntegerField()
    faturas_pagas = serializers.IntegerField()
    faturas_do_mes = serializers.IntegerField()
    em_aberto = serializers.IntegerField()
    atrasadas = serializers.IntegerField()
    suspendem_em_3_dias = serializers.IntegerField()
    cartao_recusado = serializers.IntegerField()
    nova_tentativa_amanha = serializers.IntegerField()


class ContagensDaCobrancaSerializer(serializers.Serializer[Any]):
    todas = serializers.IntegerField()
    atrasadas = serializers.IntegerField()
    abertas = serializers.IntegerField()
    pagas = serializers.IntegerField()


class ListaDeFaturasDoPainelSerializer(serializers.Serializer[Any]):
    mes = serializers.DateField()
    resumo = ResumoDaCobrancaSerializer()
    contagens = ContagensDaCobrancaSerializer()
    resultados = FaturaNaCobrancaSerializer(many=True)
    proximo = serializers.CharField(allow_null=True)
    anterior = serializers.CharField(allow_null=True)


class PagamentoDaFaturaSerializer(serializers.Serializer[Any]):
    forma = serializers.CharField(allow_null=True)
    forma_rotulo = serializers.CharField(allow_null=True)
    pago_em = serializers.DateTimeField(allow_null=True)
    recibo_url = serializers.CharField(allow_null=True)


class NotaDaFaturaSerializer(serializers.Serializer[Any]):
    situacao = serializers.ChoiceField(choices=["processando", "emitida", "erro"])
    rotulo = serializers.CharField()
    numero = serializers.CharField()
    url = serializers.CharField()


class LinhaDoHistoricoSerializer(serializers.Serializer[Any]):
    em = serializers.DateTimeField()
    rotulo = serializers.CharField()


class FaturaDoPainelSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    codigo = serializers.CharField()
    empresa = EmpresaDaFaturaSerializer()
    plano = PlanoDaFaturaSerializer()
    descricao = serializers.CharField()
    vencimento = serializers.DateField()
    valor_centavos = serializers.IntegerField()
    status = serializers.ChoiceField(choices=STATUS_DA_FATURA)
    situacao = SituacaoDaFaturaSerializer()
    pagamento = PagamentoDaFaturaSerializer(allow_null=True)
    nota = NotaDaFaturaSerializer(allow_null=True)
    historico = LinhaDoHistoricoSerializer(many=True)
    acoes = AcoesDaFaturaDoPainelSerializer()


class CanalDoCobrarSerializer(serializers.Serializer[Any]):
    canal = serializers.ChoiceField(choices=["email", "whatsapp"])
    destinatarios = serializers.ListField(child=serializers.CharField(), required=False)
    destino = serializers.CharField(allow_null=True, required=False)
    vai = serializers.BooleanField(required=False)
    motivo = serializers.CharField(allow_null=True, required=False)

    def to_representation(self, instance: Any) -> Any:
        """Cada canal só com as chaves dele: o e-mail tem `destinatarios`; o WhatsApp, `destino`,
        `vai` e `motivo`."""
        dados = super().to_representation(instance)
        return {chave: valor for chave, valor in dados.items() if chave in instance}


class PlanoNomeSerializer(serializers.Serializer[Any]):
    nome = serializers.CharField()


class TelaDoCobrarSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    codigo = serializers.CharField()
    empresa = EmpresaCurtaSerializer()
    plano = PlanoNomeSerializer()
    valor_centavos = serializers.IntegerField()
    vencimento = serializers.DateField()
    dias_atraso = serializers.IntegerField()
    suspensao_automatica_em = serializers.DateField(allow_null=True)
    canais = CanalDoCobrarSerializer(many=True)
    mensagem = serializers.CharField()
    ja_enviado = LinhaDoHistoricoSerializer(many=True)


class CobrancaEnviadaSerializer(serializers.Serializer[Any]):
    enviado_em = serializers.DateTimeField()
    canais = serializers.ListField(child=serializers.ChoiceField(choices=["email", "whatsapp"]))
    ja_enviado = LinhaDoHistoricoSerializer(many=True)


class FaturaDoLoteSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    codigo = serializers.CharField()
    empresa = EmpresaCurtaSerializer()
    dias_atraso = serializers.IntegerField()
    valor_centavos = serializers.IntegerField()


class TelaDoLoteSerializer(serializers.Serializer[Any]):
    faturas = FaturaDoLoteSerializer(many=True)
    total_centavos = serializers.IntegerField()


class LoteEntradaSerializer(serializers.Serializer[Any]):
    faturas = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        max_length=cobranca.MAXIMO_DO_LOTE,
    )


class IgnoradaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    codigo = serializers.CharField(allow_null=True)
    motivo = serializers.ChoiceField(
        choices=["paga", "cancelada", "enviada_agora", "nao_encontrada", "apagada_sem_link"]
    )


class LoteEnviadoSerializer(serializers.Serializer[Any]):
    enviadas = serializers.IntegerField()
    ignoradas = IgnoradaSerializer(many=True)


# --- Rotas ---


def _mes(valor: str | None) -> date:
    if not valor:
        return relogio.hoje().replace(day=1)
    try:
        ano, mes = valor.split("-")
        return date(int(ano), int(mes), 1)
    except ValueError as erro:
        raise ErroDeValidacao({"mes": ["Use o formato AAAA-MM."]}) from erro


def _inteiro(nome: str, valor: str | None) -> int | None:
    if not valor:
        return None
    if not valor.isdigit():
        raise ErroDeValidacao({nome: ["Informe um número inteiro."]})
    return int(valor)


class FaturasView(APIView):
    permission_classes = COBRANCA

    @extend_schema(
        responses=ListaDeFaturasDoPainelSerializer,
        operation_id="plataforma_faturas_list",
        summary="Cobrança das assinaturas (PLT-14)",
        parameters=[
            OpenApiParameter("aba", enum=list(cobranca.ABAS)),
            OpenApiParameter("mes", str, description="AAAA-MM"),
            OpenApiParameter("empresa", int),
            OpenApiParameter("busca", str),
            OpenApiParameter("forma", enum=list(cobranca.FORMAS)),
            OpenApiParameter("nota", enum=["pendente"]),
            OpenApiParameter("status", enum=["cancelada"]),
        ],
    )
    def get(self, request: Request) -> Response:
        params = request.query_params
        aba = params.get("aba") or "todas"
        if aba not in cobranca.ABAS:
            raise ErroDeValidacao({"aba": ["Use todas, atrasadas, abertas ou pagas."]})
        forma = params.get("forma") or None
        if forma is not None and forma not in cobranca.FORMAS:
            raise ErroDeValidacao({"forma": ["Use cartao, pix_automatico ou boleto."]})
        mes = _mes(params.get("mes"))
        qs = cobranca.filtrar_faturas(
            aba=aba,
            mes=mes,
            empresa=_inteiro("empresa", params.get("empresa")),
            busca=params.get("busca"),
            forma=forma,
            nota=params.get("nota"),
            status=params.get("status"),
        )
        paginacao = PaginacaoPorCursor()
        paginacao.ordering = ("vencimento", "id")  # type: ignore[assignment]
        pagina = list(paginacao.paginate_queryset(qs, request, view=self) or [])
        contexto = cobranca.contexto(pagina)
        dados = FaturaNaCobrancaSerializer(
            [cobranca.item_da_lista(f, contexto) for f in pagina], many=True
        )
        return paginacao.get_paginated_response(
            dados.data,
            extras={
                "mes": mes,
                "resumo": cobranca.resumo(mes),
                "contagens": cobranca.contagens(mes),
            },
        )


class FaturaView(APIView):
    permission_classes = COBRANCA

    @extend_schema(
        responses=FaturaDoPainelSerializer,
        operation_id="plataforma_fatura_detalhe",
        summary="Fatura da assinatura (PLT-14)",
    )
    def get(self, request: Request, pk: int) -> Response:
        fatura = cobranca.fatura_do_painel(pk)
        return Response(FaturaDoPainelSerializer(cobranca.detalhe(fatura)).data)


class CobrarView(APIView):
    permission_classes = COBRANCA

    @extend_schema(
        responses=TelaDoCobrarSerializer,
        operation_id="plataforma_fatura_cobrar_tela",
        summary="Cobrar uma fatura: canais e mensagem (PLT-19)",
    )
    def get(self, request: Request, pk: int) -> Response:
        fatura = cobranca.fatura_do_painel(pk)
        return Response(TelaDoCobrarSerializer(cobranca.tela_do_cobrar(fatura)).data)

    @extend_schema(
        request=None,
        responses=CobrancaEnviadaSerializer,
        operation_id="plataforma_fatura_cobrar",
        summary="Enviar a cobrança da fatura (PLT-19)",
    )
    def post(self, request: Request, pk: int) -> Response:
        cobranca.fatura_do_painel(pk)  # 404 antes do estado
        enviada = cobranca.cobrar_fatura(pk)
        fatura = cobranca.fatura_do_painel(pk)
        return Response(
            CobrancaEnviadaSerializer(
                {
                    "enviado_em": enviada.enviado_em,
                    "canais": enviada.canais,
                    "ja_enviado": cobranca._ja_enviado(fatura),
                }
            ).data
        )


class CobrarAtrasadasView(APIView):
    permission_classes = COBRANCA

    @extend_schema(
        responses=TelaDoLoteSerializer,
        operation_id="plataforma_faturas_cobrar_atrasadas_tela",
        summary="Cobrar todas atrasadas: a lista (PLT-19)",
    )
    def get(self, request: Request) -> Response:
        return Response(TelaDoLoteSerializer(cobranca.tela_do_lote()).data)

    @extend_schema(
        request=LoteEntradaSerializer,
        responses={202: LoteEnviadoSerializer},
        operation_id="plataforma_faturas_cobrar_atrasadas",
        summary="Cobrar todas atrasadas: uma cobrança por fatura (PLT-19)",
    )
    def post(self, request: Request) -> Response:
        exigir_2_etapas_recentes(request)
        dados = LoteEntradaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        ator = ator_atual()
        resultado = cobranca.cobrar_lote(
            dados.validated_data["faturas"],
            {
                "tipo": ator.tipo,
                "nome": ator.nome,
                "id": ator.id,
                "ip": ator.ip,
                "equipe": ator.equipe,
            },
        )
        return Response(LoteEnviadoSerializer(resultado).data, status=status.HTTP_202_ACCEPTED)
