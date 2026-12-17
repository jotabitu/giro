"""Demandas do Giro no painel da plataforma (PLT-24 a PLT-28, T-543).

Todas as funções da equipe veem e escrevem (`demandas`), versões do app incluídas. A ligação com o
GitHub (repositório e token) só o dono muda (`configurar_github`). A tela só mostra: rótulos,
totais, o que cada versão aceita, a linha do tempo do Git e a branch sugerida vêm daqui.
"""

from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import demandas, demandas_git
from ..models import (
    AreaDemanda,
    EstadoPr,
    PrioridadeDemanda,
    StatusDemanda,
    StatusVersao,
    TipoDemanda,
)
from ..permissoes import exige_permissao, pode

# --- Saída ---


class PessoaDaDemandaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    iniciais = serializers.CharField()


class RefDaDemandaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()


class ContagemDeCriteriosSerializer(serializers.Serializer[Any]):
    total = serializers.IntegerField()
    feitos = serializers.IntegerField()


class GitDoResumoSerializer(serializers.Serializer[Any]):
    branch = serializers.CharField()
    pr_numero = serializers.IntegerField(allow_null=True)
    pr_estado = serializers.CharField(help_text="rascunho, aberto, mesclado, fechado ou vazio")


class ResumoDaDemandaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    codigo = serializers.CharField(help_text="DEM-142")
    titulo = serializers.CharField()
    tipo = serializers.ChoiceField(choices=TipoDemanda.choices)
    prioridade = serializers.ChoiceField(choices=PrioridadeDemanda.choices)
    status = serializers.ChoiceField(choices=StatusDemanda.choices)
    area = serializers.CharField(help_text="Uma das `opcoes.areas` ou vazio")
    prazo = serializers.DateField(allow_null=True)
    pontos = serializers.IntegerField(allow_null=True)
    versao_id = serializers.IntegerField(allow_null=True, help_text="Nulo: backlog")
    responsavel = PessoaDaDemandaSerializer(allow_null=True)
    empresa = RefDaDemandaSerializer(allow_null=True, help_text="Nula: origem interna")
    criterios = ContagemDeCriteriosSerializer()
    git = GitDoResumoSerializer()
    commits = serializers.IntegerField()
    imagens = serializers.IntegerField(help_text="Imagens de referência ativas")
    atualizado_em = serializers.DateTimeField()


class TotaisSerializer(serializers.Serializer[Any]):
    demandas = serializers.IntegerField()
    entregues = serializers.IntegerField()
    pontos = serializers.IntegerField()
    pontos_entregues = serializers.IntegerField()


class AcoesDaVersaoSerializer(serializers.Serializer[Any]):
    iniciar = serializers.BooleanField(help_text="Começar o desenvolvimento")
    lancar = serializers.BooleanField()
    cancelar = serializers.BooleanField()
    editar = serializers.BooleanField()


class VersaoDoAppSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    numero = serializers.CharField(help_text="0.5.1")
    objetivo = serializers.CharField()
    previsao = serializers.DateField(allow_null=True)
    lancada_em = serializers.DateField(allow_null=True)
    status = serializers.ChoiceField(choices=StatusVersao.choices)
    totais = TotaisSerializer()
    acoes = AcoesDaVersaoSerializer()


class RefDaVersaoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    numero = serializers.CharField()


class OpcaoSerializer(serializers.Serializer[Any]):
    valor = serializers.CharField()
    rotulo = serializers.CharField()


class OpcoesDasDemandasSerializer(serializers.Serializer[Any]):
    tipos = OpcaoSerializer(many=True)
    prioridades = OpcaoSerializer(many=True)
    status = OpcaoSerializer(many=True)
    areas = OpcaoSerializer(many=True)
    colunas = serializers.ListField(child=serializers.CharField())
    status_versao = OpcaoSerializer(many=True)
    pessoas = PessoaDaDemandaSerializer(many=True)
    empresas = RefDaDemandaSerializer(many=True)
    versoes = RefDaVersaoSerializer(many=True, help_text="As que recebem demanda")
    proximo_codigo = serializers.CharField()
    prefixos_da_branch = serializers.DictField(child=serializers.CharField())


class EstadoDoGitSerializer(serializers.Serializer[Any]):
    ligada = serializers.BooleanField()
    repositorio = serializers.CharField()
    url = serializers.CharField()
    branch_base = serializers.CharField()
    branch_de_entrega = serializers.CharField()
    com_token = serializers.BooleanField()
    sincronizado_em = serializers.DateTimeField(allow_null=True)
    erro = serializers.CharField()


class QuadroDeDemandasSerializer(serializers.Serializer[Any]):
    versoes = VersaoDoAppSerializer(many=True)
    backlog = TotaisSerializer()
    demandas = ResumoDaDemandaSerializer(many=True)
    opcoes = OpcoesDasDemandasSerializer()
    git = EstadoDoGitSerializer()


class CriterioSerializer(serializers.Serializer[Any]):
    texto = serializers.CharField(max_length=200, allow_blank=True, help_text="Vazio é descartado")
    feito = serializers.BooleanField(default=False)


class ComentarioSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    autor = PessoaDaDemandaSerializer()
    texto = serializers.CharField()
    criado_em = serializers.DateTimeField()


class ImagemDaDemandaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField(help_text="Como veio do aparelho, só para mostrar")
    tamanho = serializers.IntegerField(help_text="Bytes, depois de regravada")
    url = serializers.CharField(allow_null=True, help_text="Assinada, vale 15 minutos (AUD-05)")
    url_expira_em = serializers.DateTimeField(allow_null=True)
    enviada_por = PessoaDaDemandaSerializer()
    criado_em = serializers.DateTimeField()


class PrDaDemandaSerializer(serializers.Serializer[Any]):
    numero = serializers.IntegerField()
    titulo = serializers.CharField()
    estado = serializers.ChoiceField(choices=EstadoPr.choices)
    base = serializers.CharField()
    url = serializers.CharField()


class LinhaDoTempoSerializer(serializers.Serializer[Any]):
    tipo = serializers.CharField(help_text="commit ou evento")
    quando = serializers.DateTimeField()
    texto = serializers.CharField()
    sha = serializers.CharField(required=False, help_text="Só no commit: 7 caracteres")
    autor = serializers.CharField(required=False, help_text="Só no commit")
    url = serializers.CharField(required=False, help_text="Só no commit")
    automatico = serializers.BooleanField(required=False, help_text="Só no evento")


class GitDaDemandaSerializer(serializers.Serializer[Any]):
    ligada = serializers.BooleanField()
    branch = serializers.CharField()
    branch_url = serializers.CharField()
    pr = PrDaDemandaSerializer(allow_null=True)
    linha_do_tempo = LinhaDoTempoSerializer(many=True)
    regra = serializers.CharField()


class DemandaSerializer(ResumoDaDemandaSerializer):
    detalhes = serializers.CharField()
    criterios = CriterioSerializer(many=True)  # type: ignore[assignment]
    criterios_feitos = ContagemDeCriteriosSerializer()
    criado_por = PessoaDaDemandaSerializer()
    criado_em = serializers.DateTimeField()
    entregue_em = serializers.DateTimeField(allow_null=True)
    versao = RefDaVersaoSerializer(allow_null=True)
    comentarios = ComentarioSerializer(many=True)
    imagens_de_referencia = ImagemDaDemandaSerializer(many=True, help_text="Da mais antiga")
    git_detalhe = GitDaDemandaSerializer()
    branch_sugerida = serializers.CharField()


class DemandaSalvaSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField()
    codigo = serializers.CharField()


class MensagemDaDemandaSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField()


class SincronizacaoSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField()
    estado = EstadoDoGitSerializer()


class LigacaoDoGitSerializer(serializers.Serializer[Any]):
    repositorio = serializers.CharField(help_text="dono/nome; vazio: desligado")
    branch_base = serializers.CharField(help_text="Onde a equipe trabalha (develop)")
    branch_entrega = serializers.CharField(help_text="O merge aqui entrega a demanda (main)")
    origem = serializers.CharField(help_text="tela ou ambiente")
    token_de = serializers.CharField(help_text="tela, ambiente ou vazio. O token nunca volta")


class ConfiguracaoDasDemandasSerializer(serializers.Serializer[Any]):
    git = LigacaoDoGitSerializer()
    estado = EstadoDoGitSerializer()
    versoes = VersaoDoAppSerializer(many=True, help_text="Todas, da maior para a menor")
    proxima_versao = serializers.CharField(help_text="Sugestão para a nova: 0.5.2")
    status_versao = OpcaoSerializer(many=True)
    pode_configurar_github = serializers.BooleanField()


class RepositorioDoGitHubSerializer(serializers.Serializer[Any]):
    nome = serializers.CharField()
    descricao = serializers.CharField()
    privado = serializers.BooleanField()
    branch_padrao = serializers.CharField()
    url = serializers.CharField()
    consultas_restantes = serializers.IntegerField(allow_null=True)


class TesteDoGitSerializer(serializers.Serializer[Any]):
    ok = serializers.BooleanField()
    mensagem = serializers.CharField()
    repositorio = RepositorioDoGitHubSerializer(required=False)


# --- Entrada ---


class CamposDaDemandaSerializer(serializers.Serializer[Any]):
    detalhes = serializers.CharField(required=False, allow_blank=True)
    tipo = serializers.ChoiceField(choices=TipoDemanda.choices, required=False)
    prioridade = serializers.ChoiceField(choices=PrioridadeDemanda.choices, required=False)
    status = serializers.ChoiceField(choices=StatusDemanda.choices, required=False)
    area = serializers.ChoiceField(choices=AreaDemanda.choices, required=False, allow_blank=True)
    empresa_id = serializers.IntegerField(required=False, allow_null=True)
    prazo = serializers.DateField(required=False, allow_null=True)
    pontos = serializers.IntegerField(min_value=0, max_value=100, required=False, allow_null=True)
    criterios = CriterioSerializer(many=True, required=False)
    versao_id = serializers.IntegerField(required=False, allow_null=True)
    responsavel_id = serializers.IntegerField(required=False, allow_null=True)


class CriarDemandaSerializer(CamposDaDemandaSerializer):
    titulo = serializers.CharField(max_length=150)


class EditarDemandaSerializer(CamposDaDemandaSerializer):
    titulo = serializers.CharField(max_length=150, required=False)


class EnviarImagemSerializer(serializers.Serializer[Any]):
    arquivo = serializers.FileField(help_text="PNG, JPG ou WebP, até 10 MB; uma por envio")


class ImagemEnviadaSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField()
    imagem = ImagemDaDemandaSerializer()


class ComentarSerializer(serializers.Serializer[Any]):
    texto = serializers.CharField(max_length=5000)


class NovaVersaoSerializer(serializers.Serializer[Any]):
    numero = serializers.CharField(max_length=20, help_text="0.5.1 (o v da frente é tirado)")
    objetivo = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    previsao = serializers.DateField(required=False, allow_null=True, default=None)


class EditarVersaoSerializer(serializers.Serializer[Any]):
    numero = serializers.CharField(max_length=20, required=False)
    objetivo = serializers.CharField(max_length=200, required=False, allow_blank=True)
    previsao = serializers.DateField(required=False, allow_null=True)


class EditarLigacaoSerializer(serializers.Serializer[Any]):
    repositorio = serializers.CharField(max_length=200, required=False, allow_blank=True)
    branch_base = serializers.CharField(max_length=100, required=False)
    branch_entrega = serializers.CharField(max_length=100, required=False)
    token = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        write_only=True,
        help_text="Ausente: mantém o salvo. Vazio: tira o token da tela",
    )


# --- Views ---


class DasDemandas(APIView):
    permission_classes = [IsAuthenticated, exige_permissao("demandas")]


def _validado(serializer: type[serializers.Serializer[Any]], request: Request) -> dict[str, Any]:
    dados = serializer(data=request.data, partial=request.method == "PATCH")
    dados.is_valid(raise_exception=True)
    return dict(dados.validated_data)


class QuadroDeDemandasView(DasDemandas):
    @extend_schema(
        parameters=[OpenApiParameter("canceladas", bool, description="Traz as canceladas")],
        responses=QuadroDeDemandasSerializer,
        summary="Quadro das demandas (PLT-24)",
    )
    def get(self, request: Request) -> Response:
        canceladas = request.query_params.get("canceladas", "").lower() in {"true", "1"}
        return Response(demandas.ler_quadro(com_canceladas=canceladas))

    @extend_schema(
        request=CriarDemandaSerializer,
        responses={201: DemandaSalvaSerializer},
        summary="Criar demanda (PLT-24)",
    )
    def post(self, request: Request) -> Response:
        nova = demandas.criar_demanda(request.user, _validado(CriarDemandaSerializer, request))
        return Response(
            {"mensagem": f"Demanda {nova.codigo} criada.", "codigo": nova.codigo}, status=201
        )


class OpcoesDasDemandasView(DasDemandas):
    @extend_schema(responses=OpcoesDasDemandasSerializer, summary="Opções do formulário")
    def get(self, request: Request) -> Response:
        return Response(demandas.opcoes())


class DemandaView(DasDemandas):
    @extend_schema(
        responses=DemandaSerializer,
        summary="Página da demanda (PLT-24, PLT-28)",
        operation_id="plataforma_demanda_ler",
    )
    def get(self, request: Request, codigo: str) -> Response:
        return Response(demandas.ler_demanda(demandas.demanda(codigo), request.user))

    @extend_schema(
        request=EditarDemandaSerializer,
        responses=DemandaSalvaSerializer,
        summary="Editar ou mover demanda (PLT-24, PLT-25)",
    )
    def patch(self, request: Request, codigo: str) -> Response:
        validados = _validado(EditarDemandaSerializer, request)
        item = demandas.demanda(codigo)
        if item.status == StatusDemanda.CANCELADA and set(validados) == {"status"}:
            demandas.mover_demanda(item, validados["status"])  # reabrir
        else:
            demandas.editar_demanda(item, validados)
        return Response({"mensagem": f"Demanda {item.codigo} salva.", "codigo": item.codigo})


class ComentariosView(DasDemandas):
    @extend_schema(
        request=ComentarSerializer, responses={201: MensagemDaDemandaSerializer}, summary="Comentar"
    )
    def post(self, request: Request, codigo: str) -> Response:
        texto = _validado(ComentarSerializer, request)["texto"]
        demandas.comentar(demandas.demanda(codigo), request.user, texto)
        return Response({"mensagem": "Comentário publicado."}, status=201)


class ImagensDaDemandaView(DasDemandas):
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        request={"multipart/form-data": EnviarImagemSerializer},
        responses={201: ImagemEnviadaSerializer},
        summary="Anexar imagem de referência (PLT-24)",
    )
    def post(self, request: Request, codigo: str) -> Response:
        item = demandas.demanda(codigo)
        nova = demandas.anexar_imagem(item, request.user, request.FILES.get("arquivo"))
        return Response(
            {"mensagem": "Imagem anexada.", "imagem": demandas.ler_imagem(nova)}, status=201
        )


class TirarImagemView(DasDemandas):
    @extend_schema(
        request=None,
        responses=MensagemDaDemandaSerializer,
        summary="Tirar imagem da demanda; o arquivo fica guardado (PLT-24)",
    )
    def post(self, request: Request, codigo: str, imagem_id: int) -> Response:
        demandas.tirar_imagem(demandas.demanda(codigo), imagem_id)
        return Response({"mensagem": "Imagem tirada da demanda."})


class SincronizarGitView(DasDemandas):
    @extend_schema(
        request=None, responses=SincronizacaoSerializer, summary="Sincronizar com o GitHub"
    )
    def post(self, request: Request) -> Response:
        resultado = demandas_git.sincronizar(forcar=True)
        estado = resultado["estado"]
        if not estado["ligada"]:
            mensagem = "A integração com o GitHub está desligada."
        elif estado["erro"]:
            mensagem = estado["erro"]
        else:
            movidas = resultado["movidas"]
            mensagem = "Sincronizado com o GitHub." + (
                f" {movidas} demanda{'s' if movidas > 1 else ''} mudou de coluna."
                if movidas
                else ""
            )
        return Response({"mensagem": mensagem, "estado": estado})


class VersoesView(DasDemandas):
    @extend_schema(
        request=NovaVersaoSerializer,
        responses={201: MensagemDaDemandaSerializer},
        summary="Criar versão do app (PLT-26)",
    )
    def post(self, request: Request) -> Response:
        nova = demandas.criar_versao(request.user, _validado(NovaVersaoSerializer, request))
        return Response({"mensagem": f"Versão {nova.numero} criada."}, status=201)


class VersaoView(DasDemandas):
    @extend_schema(
        request=EditarVersaoSerializer,
        responses=MensagemDaDemandaSerializer,
        summary="Editar versão do app (PLT-26)",
    )
    def patch(self, request: Request, pk: int) -> Response:
        item = demandas.editar_versao(
            demandas.versao(pk), _validado(EditarVersaoSerializer, request)
        )
        return Response({"mensagem": f"Versão {item.numero} salva."})


def _voltaram(n: int) -> str:
    if n == 0:
        return ""
    return " 1 demanda voltou ao backlog." if n == 1 else f" {n} demandas voltaram ao backlog."


class IniciarVersaoView(DasDemandas):
    @extend_schema(
        request=None, responses=MensagemDaDemandaSerializer, summary="Começar o desenvolvimento"
    )
    def post(self, request: Request, pk: int) -> Response:
        item = demandas.iniciar_versao(demandas.versao(pk))
        return Response({"mensagem": f"Versão {item.numero} em desenvolvimento."})


class LancarVersaoView(DasDemandas):
    @extend_schema(request=None, responses=MensagemDaDemandaSerializer, summary="Lançar versão")
    def post(self, request: Request, pk: int) -> Response:
        item = demandas.versao(pk)
        voltaram = demandas.lancar_versao(item)
        return Response({"mensagem": f"Versão {item.numero} lançada.{_voltaram(voltaram)}"})


class CancelarVersaoView(DasDemandas):
    @extend_schema(request=None, responses=MensagemDaDemandaSerializer, summary="Cancelar versão")
    def post(self, request: Request, pk: int) -> Response:
        item = demandas.versao(pk)
        voltaram = demandas.cancelar_versao(item)
        return Response({"mensagem": f"Versão {item.numero} cancelada.{_voltaram(voltaram)}"})


# --- Configuração (PLT-26, PLT-28) ---


def _ler_configuracao(request: Request) -> dict[str, Any]:
    lig = demandas_git.ligacao()
    return {
        "git": {
            "repositorio": lig.repositorio,
            "branch_base": lig.branch_base,
            "branch_entrega": lig.branch_entrega,
            "origem": lig.origem,
            "token_de": lig.token_de,
        },
        "estado": demandas_git.estado_do_git(),
        "versoes": demandas.ler_todas_as_versoes(),
        "proxima_versao": demandas.proxima_versao(),
        "status_versao": demandas.opcoes()["status_versao"],
        "pode_configurar_github": pode(getattr(request.user, "funcao_plataforma", ""))[
            "configurar_github"
        ],
    }


class ConfiguracaoDasDemandasView(DasDemandas):
    @extend_schema(
        responses=ConfiguracaoDasDemandasSerializer,
        summary="Configuração: versões do app e GitHub (PLT-26, PLT-28)",
    )
    def get(self, request: Request) -> Response:
        return Response(_ler_configuracao(request))


class LigacaoDoGitView(APIView):
    permission_classes = [IsAuthenticated, exige_permissao("configurar_github")]

    @extend_schema(
        request=EditarLigacaoSerializer,
        responses=SincronizacaoSerializer,
        summary="Mudar a ligação com o GitHub (PLT-28)",
    )
    def patch(self, request: Request) -> Response:
        demandas_git.salvar_configuracao(_validado(EditarLigacaoSerializer, request))
        estado = demandas_git.estado_do_git()
        mensagem = "Configuração salva." + ("" if estado["ligada"] else " O GitHub está desligado.")
        return Response({"mensagem": mensagem, "estado": estado})


class TestarGitView(DasDemandas):
    @extend_schema(
        request=None, responses=TesteDoGitSerializer, summary="Testar a ligação com o GitHub"
    )
    def post(self, request: Request) -> Response:
        return Response(demandas_git.testar_ligacao())
