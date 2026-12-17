"""Login da equipe da plataforma com 2 etapas e convite (PLT-08, PLT-09; ADR 0013) e o Meu
perfil do painel (PLT-22, T-539).

Rotas em `admin.<dominio>/api/plataforma/` (schema public). As do lado da empresa (login,
sessões, convite da locadora) são da T-011, e usam os mesmos blocos.
"""

from typing import Any

from drf_spectacular.utils import PolymorphicProxySerializer, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.plataforma.navegacao import navegacao
from apps.plataforma.permissoes import exige_permissao, pode
from comum.autenticacao import (
    AMR_SENHA_E_CODIGO,
    JWTPre2FA,
    JWTPre2FAOuAcesso,
    apagar_cookie_refresh,
    emitir_access_reconfirmado,
    emitir_pre_2fa,
    emitir_tokens,
    gravar_cookie_refresh,
    recusar_token_de_suporte,
    veio_do_frontend,
)
from comum.erros import Conflito, ErroDeValidacao, NaoAutenticado, SemPermissao
from comum.limites import LIMITES_DE_ENTRAR, AcessoPorIP

from .. import dois_fatores, selectors, sessoes
from ..foto import MENSAGEM as MENSAGEM_DA_FOTO
from ..models import (
    FormaDeTratamento,
    FuncaoPlataforma,
    StatusUsuario,
    Tema,
    TipoSessao,
    Usuario,
)
from ..services import (
    CONVITE_VENCIDO,
    aceitar_convite,
    ativar_depois_do_2fa,
    convite_aceito,
    convite_pelo_token,
    editar_meus_dados,
    pode_configurar_2fa,
    trocar_foto,
)
from . import acesso

EMISSOR_DA_PLATAFORMA = "Giro"  # a equipe da plataforma usa a marca Giro

CREDENCIAIS_INVALIDAS = ("credenciais_invalidas", "E-mail, senha ou código incorretos")


def dados_do_usuario(usuario: Usuario) -> dict[str, Any]:
    return {
        "id": usuario.pk,
        "nome": usuario.nome,
        "email": usuario.email,
        "funcao": usuario.funcao_plataforma,
        "pode": pode(usuario.funcao_plataforma),
    }


def _credenciais_invalidas(
    request: Request, usuario: Usuario | None, motivo: str
) -> NaoAutenticado:
    dois_fatores.auditar_entrada(request, "usuario.entrar_falhou", usuario, motivo)
    return NaoAutenticado(*CREDENCIAIS_INVALIDAS)


def _entrou(request: Request, usuario: Usuario, extras: dict[str, Any] | None = None) -> Response:
    dois_fatores.auditar_entrada(request, "usuario.entrar", usuario)
    # Sessão do painel: 1 h sem uso e teto de 12 h; o `aparelho`, se vier, não conta (ADR 0046).
    refresh = emitir_tokens(usuario, amr=AMR_SENHA_E_CODIGO, tipo=TipoSessao.PAINEL)
    resposta = Response(
        {
            "access": str(refresh.access_token),
            "usuario": dados_do_usuario(usuario),
            **(extras or {}),
        }
    )
    gravar_cookie_refresh(resposta, refresh)
    return resposta


def _configurar_2fa(usuario: Usuario) -> Response:
    return Response({"etapa": "configurar_2fa", "token_pre_2fa": str(emitir_pre_2fa(usuario))})


def _falhou(request: Request, tentativa: dois_fatores.Tentativa) -> Exception:
    """401, ou 429 quando esta tentativa atingiu o limite (PLT-08). Os dois ficam auditados."""
    motivo = "código" if tentativa.falha == dois_fatores.Falha.CODIGO else "senha"
    erro = _credenciais_invalidas(request, tentativa.usuario, motivo)
    return tentativa.bloqueio or erro


class EntrarSerializer(serializers.Serializer[dict[str, str]]):
    email = serializers.EmailField()
    senha = serializers.CharField(trim_whitespace=False)
    codigo = serializers.CharField(required=False, allow_blank=True, max_length=6)
    codigo_recuperacao = serializers.CharField(required=False, allow_blank=True, max_length=20)


class CodigoSerializer(serializers.Serializer[dict[str, str]]):
    codigo = serializers.RegexField(r"^\d{6}$")


class PodeSerializer(serializers.Serializer[Any]):
    ver_empresas = serializers.BooleanField()
    entrar_como_suporte = serializers.BooleanField()
    estender_teste_e_mudar_plano = serializers.BooleanField()
    cobranca_e_faturas = serializers.BooleanField()
    suspender_empresa = serializers.BooleanField()
    planos_e_precos = serializers.BooleanField()
    equipe_interna = serializers.BooleanField()
    criar_empresa = serializers.BooleanField()  # leva 2 (T-525)
    demandas = serializers.BooleanField()  # PLT-24 (T-543)
    configurar_github = serializers.BooleanField()  # PLT-28 (T-543)


class UsuarioDaPlataformaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    email = serializers.EmailField()
    funcao = serializers.CharField()
    pode = PodeSerializer()


class ItemDoMenuSerializer(serializers.Serializer[Any]):
    chave = serializers.CharField()
    rotulo = serializers.CharField()
    contador = serializers.CharField(allow_null=True)


class GrupoDoMenuSerializer(serializers.Serializer[Any]):
    grupo = serializers.CharField(allow_null=True)
    itens = ItemDoMenuSerializer(many=True)


class InicioDoMenuSerializer(serializers.Serializer[Any]):
    rota = serializers.CharField()


class NavegacaoDaPlataformaSerializer(serializers.Serializer[Any]):
    inicio = InicioDoMenuSerializer()
    menu = GrupoDoMenuSerializer(many=True)


class EuDeAntesSerializer(UsuarioDaPlataformaSerializer):
    dois_fatores_ativo = serializers.BooleanField()
    codigos_recuperacao_restantes = serializers.IntegerField()
    navegacao = NavegacaoDaPlataformaSerializer()


class ReconfirmarSerializer(serializers.Serializer[dict[str, str]]):
    codigo = serializers.CharField(required=False, allow_blank=True, max_length=6)
    codigo_recuperacao = serializers.CharField(required=False, allow_blank=True, max_length=20)


class EntrouSerializer(serializers.Serializer[Any]):
    access = serializers.CharField()
    usuario = UsuarioDaPlataformaSerializer()
    codigos_recuperacao = serializers.ListField(child=serializers.CharField(), required=False)


class EtapaSerializer(serializers.Serializer[Any]):
    etapa = serializers.ChoiceField(choices=["configurar_2fa"])
    token_pre_2fa = serializers.CharField()


class AccessSerializer(serializers.Serializer[Any]):
    access = serializers.CharField()


class ConviteSerializer(serializers.Serializer[Any]):
    email = serializers.EmailField()
    nome = serializers.CharField()
    funcao = serializers.CharField()
    expira_em = serializers.DateTimeField()


ENTRAR_OU_CONFIGURAR = PolymorphicProxySerializer(
    component_name="EntrarResposta",
    serializers=[EntrouSerializer, EtapaSerializer],
    resource_type_field_name=None,
)


class Publica(APIView):
    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    throttle_classes: list[Any] = [AcessoPorIP]

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        recusar_token_de_suporte(request)  # nenhuma rota da plataforma aceita (PLT-07)
        super().initial(request, *args, **kwargs)


class EntrarView(Publica):
    throttle_classes = LIMITES_DE_ENTRAR

    @extend_schema(
        request=EntrarSerializer,
        responses=ENTRAR_OU_CONFIGURAR,
        summary="Entrar na plataforma (PLT-08)",
    )
    def post(self, request: Request) -> Response:
        dados = EntrarSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        email = dados.validated_data["email"].strip().lower()
        senha = dados.validated_data["senha"]
        usuario = Usuario.objects.filter(email=email).first()
        if usuario is None:
            Usuario().set_password(senha)  # mesmo tempo de resposta de quem existe
            raise _credenciais_invalidas(request, None, "e-mail")
        tentativa = dois_fatores.tentar_entrar(
            usuario,
            senha=senha,
            codigo=dados.validated_data.get("codigo", ""),
            codigo_recuperacao=dados.validated_data.get("codigo_recuperacao", ""),
        )
        if tentativa.falha is not None:
            raise _falhou(request, tentativa)
        usuario = tentativa.usuario
        if usuario.status == StatusUsuario.DESATIVADO or (
            usuario.status == StatusUsuario.CONVITE_PENDENTE and not convite_aceito(usuario)
        ):
            raise SemPermissao(
                "usuario_inativo", "Seu acesso foi desativado. Fale com o administrador."
            )
        if tentativa.dispositivo is None:
            if not pode_configurar_2fa(usuario):  # P-05 da T-057
                raise SemPermissao("convite_expirado", CONVITE_VENCIDO)
            return _configurar_2fa(usuario)
        return _entrou(request, usuario)


class Configurar2FAView(APIView):
    """Com o `token_pre_2fa` (1º acesso) ou, para trocar de aparelho (PLT-22, USR-13, A-1 da
    Segurança no #859), com o access e 2 etapas recentes. O antigo vale até o novo ser
    confirmado no `ativar`."""

    authentication_classes = [JWTPre2FAOuAcesso]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AcessoPorIP]

    @extend_schema(
        request=None,
        responses=inline_serializer(
            "Configurar2FA",
            {"otpauth_uri": serializers.CharField(), "chave": serializers.CharField()},
        ),
        summary="Novo autenticador (PLT-08)",
    )
    def post(self, request: Request) -> Response:
        usuario: Usuario = request.user  # type: ignore[assignment]
        if dois_fatores.tem_2fa(usuario):
            if acesso._com_token_pre_2fa(request):
                raise Conflito("2fa_ja_configurado", "O autenticador já está configurado.")
            acesso._exigir_2fa_recente(request, acesso.PEDE_2FA_PARA_TROCAR_APARELHO)
        if not pode_configurar_2fa(usuario):  # P-05 da T-057
            raise SemPermissao("convite_expirado", CONVITE_VENCIDO)
        dispositivo = dois_fatores.novo_autenticador(usuario)
        return Response(
            {
                "otpauth_uri": dispositivo.config_url_para(EMISSOR_DA_PLATAFORMA),
                "chave": dispositivo.chave_legivel(),
            }
        )


class Verificar2FAView(APIView):
    authentication_classes = [JWTPre2FA]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AcessoPorIP]

    @extend_schema(
        request=CodigoSerializer, responses=EntrouSerializer, summary="Confirmar o código (PLT-08)"
    )
    def post(self, request: Request) -> Response:
        usuario: Usuario = request.user  # type: ignore[assignment]
        dados = CodigoSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        confirmando = not dois_fatores.tem_2fa(usuario)
        if confirmando and not pode_configurar_2fa(usuario):  # P-05 da T-057
            raise SemPermissao("convite_expirado", CONVITE_VENCIDO)
        tentativa = dois_fatores.verificar_codigo(
            usuario, codigo=dados.validated_data["codigo"], confirmando=confirmando
        )
        usuario, dispositivo = tentativa.usuario, tentativa.dispositivo
        if dispositivo is None:
            raise _falhou(request, tentativa)
        extras: dict[str, Any] = {}
        if confirmando:
            extras["codigos_recuperacao"] = dois_fatores.confirmar_autenticador(dispositivo)
            ativar_depois_do_2fa(usuario)
        return _entrou(request, usuario, extras)


class RenovarView(Publica):
    @extend_schema(request=None, responses=AccessSerializer, summary="Renovar o acesso pelo cookie")
    def post(self, request: Request) -> Response:
        if not veio_do_frontend(request):
            raise SemPermissao("permissao", "Requisição recusada.")
        _, novo = sessoes.renovar(request)  # rotação com a sessão travada (P-07)
        resposta = Response({"access": str(novo.access_token)})
        gravar_cookie_refresh(resposta, novo)
        return resposta


class SairView(Publica):
    @extend_schema(request=None, responses={204: None}, summary="Sair")
    def post(self, request: Request) -> Response:
        if not veio_do_frontend(request):
            raise SemPermissao("permissao", "Requisição recusada.")
        # Sair sempre apaga o cookie, mesmo com token vencido ou de outra empresa.
        sessoes.sair(request)
        resposta = Response(status=status.HTTP_204_NO_CONTENT)
        apagar_cookie_refresh(resposta)
        return resposta


class Reconfirmar2FAView(APIView):
    """Reconfirmar as 2 etapas no painel (ADR 0032, ADR 0046, item 5): um access novo na mesma
    sessão, com `auth_time` = agora, sem refresh nem cookie. O erro conta na mesma contagem do
    login (`PLT-08`)."""

    permission_classes = [IsAuthenticated, exige_permissao("ver_empresas")]
    throttle_classes = [AcessoPorIP]

    @extend_schema(
        request=ReconfirmarSerializer,
        responses=AccessSerializer,
        summary="Reconfirmar as 2 etapas no painel (PLT-08)",
    )
    def post(self, request: Request) -> Response:
        usuario: Usuario = request.user  # type: ignore[assignment]
        dados = ReconfirmarSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        codigo = dados.validated_data.get("codigo", "")
        recuperacao = dados.validated_data.get("codigo_recuperacao", "")
        tentativa = dois_fatores.verificar_codigo(
            usuario, codigo=codigo, codigo_recuperacao=recuperacao
        )
        if tentativa.dispositivo is None:
            motivo = "código de recuperação" if recuperacao else "código"
            dois_fatores.auditar_2fa("usuario.reconfirmar_2fa_falhou", tentativa.usuario, motivo)
            raise tentativa.bloqueio or NaoAutenticado(*CREDENCIAIS_INVALIDAS)
        if recuperacao:
            dois_fatores.auditar_2fa("usuario.usar_codigo_recuperacao", tentativa.usuario)
        dois_fatores.auditar_2fa("usuario.reconfirmar_2fa", tentativa.usuario)
        access = emitir_access_reconfirmado(request.auth)  # type: ignore[arg-type]
        return Response({"access": str(access)}, headers={"Cache-Control": "no-store"})


class TokenDoConviteDaEquipeSerializer(serializers.Serializer[dict[str, str]]):
    token = serializers.CharField(max_length=100)


class AceitarConviteDaEquipeSerializer(TokenDoConviteDaEquipeSerializer):
    senha = serializers.CharField(trim_whitespace=False)


class ConsultarConviteView(Publica):
    """O token vem no corpo, nunca no caminho (P-09, T-072)."""

    @extend_schema(
        request=TokenDoConviteDaEquipeSerializer,
        responses=ConviteSerializer,
        summary="Ver convite da equipe",
    )
    def post(self, request: Request) -> Response:
        dados = TokenDoConviteDaEquipeSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        convite = convite_pelo_token(dados.validated_data["token"])
        usuario = convite.usuario
        return Response(
            {
                "email": usuario.email,
                "nome": usuario.nome,
                "funcao": usuario.funcao_plataforma,
                "expira_em": convite.expira_em,
            }
        )


class AceitarConviteView(Publica):
    @extend_schema(
        request=AceitarConviteDaEquipeSerializer,
        responses=EtapaSerializer,
        summary="Aceitar convite da equipe",
    )
    def post(self, request: Request) -> Response:
        dados = AceitarConviteDaEquipeSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        usuario = aceitar_convite(dados.validated_data["token"], dados.validated_data["senha"])
        return _configurar_2fa(usuario)


# --- Meu perfil no painel (PLT-22, T-539; `docs/api/plataforma.md`, "Meu perfil e sino") ---
#
# As rotas da locadora (T-538, `acesso.py`) com a permissão da equipe Giro. O que muda: o `eu`
# do painel, a função no lugar do perfil, sem apelido nem filiais, só as sessões do painel e
# "Ver tudo na auditoria" só para o Dono.

DA_EQUIPE: list[Any] = [IsAuthenticated, exige_permissao("ver_empresas")]

# PLT-22 (ponto T-539 · 1, A): no feminino, só o Dono muda ("Dona").
FUNCAO_NO_FEMININO = {FuncaoPlataforma.DONO.value: "Dona"}


def rotulo_da_funcao(funcao: str, forma: str = "") -> str:
    cadastro = str(FuncaoPlataforma(funcao).label) if funcao in FuncaoPlataforma.values else ""
    if forma == FormaDeTratamento.FEMININO:
        return FUNCAO_NO_FEMININO.get(funcao, cadastro)
    return cadastro


def perfil_da_equipe(usuario: Usuario) -> dict[str, Any]:
    """`GET /api/plataforma/auth/eu/`: o de hoje mais o Meu perfil do painel."""
    foto = selectors.foto_url(usuario)
    iniciais = selectors.iniciais(usuario.nome)
    rotulo = rotulo_da_funcao(usuario.funcao_plataforma, usuario.forma_de_tratamento)
    tem_2fa = dois_fatores.tem_2fa(usuario)
    restantes = dois_fatores.codigos_restantes(usuario)
    return {
        **dados_do_usuario(usuario),
        "dois_fatores_ativo": tem_2fa,
        "codigos_recuperacao_restantes": restantes,
        "navegacao": navegacao(usuario.funcao_plataforma),
        "celular": usuario.celular or None,
        "iniciais": iniciais,
        "foto_url": foto,
        "tema": usuario.tema,
        "forma_de_tratamento": usuario.forma_de_tratamento,
        "rotulo_funcao": rotulo,
        "rotulos_da_funcao": {
            "feminino": rotulo_da_funcao(usuario.funcao_plataforma, FormaDeTratamento.FEMININO),
            "masculino": rotulo_da_funcao(usuario.funcao_plataforma),
        },
        "senha_trocada_em": usuario.senha_trocada_em,
        "troca_email_pendente": selectors.troca_email_pendente(usuario),
        "dois_fatores": {
            "ativo": tem_2fa,
            "obrigatorio": True,  # PLT-08: sempre, para a equipe Giro
            "obrigatorio_por": "plataforma",
            "codigos_recuperacao_restantes": restantes,
        },
        "cartao": {"nome": usuario.nome, "iniciais": iniciais, "foto_url": foto, "linha": rotulo},
    }


class DoisFatoresDaEquipeSerializer(serializers.Serializer[Any]):
    ativo = serializers.BooleanField()
    obrigatorio = serializers.BooleanField()
    obrigatorio_por = serializers.ChoiceField(choices=["plataforma"])
    codigos_recuperacao_restantes = serializers.IntegerField()


class RotulosDaFuncaoSerializer(serializers.Serializer[Any]):
    feminino = serializers.CharField()
    masculino = serializers.CharField()


class CartaoDaEquipeSerializer(serializers.Serializer[Any]):
    nome = serializers.CharField()
    iniciais = serializers.CharField()
    foto_url = serializers.CharField(allow_null=True)
    linha = serializers.CharField(help_text="A função na forma escolhida (PLT-22).")


class EuSerializer(EuDeAntesSerializer):
    """O `eu` do painel com o Meu perfil (PLT-22); o componente continua `Eu`."""

    celular = serializers.CharField(allow_null=True)
    iniciais = serializers.CharField()
    foto_url = serializers.CharField(allow_null=True)
    tema = serializers.ChoiceField(choices=Tema.choices)
    forma_de_tratamento = serializers.ChoiceField(
        choices=[("", "Sem escolha"), *FormaDeTratamento.choices]
    )
    rotulo_funcao = serializers.CharField(help_text="A função na forma escolhida (PLT-22).")
    rotulos_da_funcao = RotulosDaFuncaoSerializer()
    senha_trocada_em = serializers.DateTimeField(allow_null=True)
    troca_email_pendente = acesso.TrocaEmailPendenteSerializer(allow_null=True)
    dois_fatores = DoisFatoresDaEquipeSerializer()
    cartao = CartaoDaEquipeSerializer()


class EditarPerfilDaEquipeSerializer(serializers.Serializer[dict[str, str]]):
    """PLT-22: nome, celular e forma de tratamento. Sem apelido, e-mail, função nem filiais."""

    FORA = ("email", "funcao", "funcao_plataforma", "apelido", "perfil", "filiais")

    nome = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)
    celular = serializers.CharField(required=False, allow_blank=True, max_length=20)
    forma_de_tratamento = serializers.ChoiceField(
        choices=[("", "Sem escolha"), *FormaDeTratamento.choices], required=False
    )

    def validate(self, attrs: dict[str, str]) -> dict[str, str]:
        fora = {
            c: ["Este campo não muda em Meu perfil."] for c in self.FORA if c in self.initial_data
        }
        if fora:
            raise serializers.ValidationError(fora)
        return attrs


def _da_equipe(request: Request) -> Usuario:
    usuario: Usuario = request.user  # type: ignore[assignment]
    return usuario


class EuView(APIView):
    """`GET` e `PATCH /api/plataforma/auth/eu/` (PLT-09, PLT-22)."""

    permission_classes = DA_EQUIPE

    @extend_schema(responses=EuSerializer, summary="Quem está na plataforma (PLT-09)")
    def get(self, request: Request) -> Response:
        return Response(perfil_da_equipe(_da_equipe(request)))

    @extend_schema(
        request=EditarPerfilDaEquipeSerializer,
        responses=EuSerializer,
        summary="Meus dados no painel (PLT-22)",
    )
    def patch(self, request: Request) -> Response:
        dados = EditarPerfilDaEquipeSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        usuario = editar_meus_dados(
            _da_equipe(request),
            nome=dados.validated_data.get("nome"),
            celular=dados.validated_data.get("celular"),
            forma_de_tratamento=dados.validated_data.get("forma_de_tratamento"),
        )
        return Response(perfil_da_equipe(usuario))


class TemaDaEquipeView(acesso.TemaView):
    permission_classes = DA_EQUIPE


class FotoDaEquipeView(acesso.FotoView):
    permission_classes = DA_EQUIPE

    @extend_schema(
        request={"multipart/form-data": acesso.FotoDePerfilSerializer},
        responses=EuSerializer,
        summary="Trocar a foto no painel (PLT-22, USR-15)",
    )
    def put(self, request: Request) -> Response:
        arquivo = request.FILES.get("arquivo")
        if arquivo is None:
            raise ErroDeValidacao({"arquivo": [MENSAGEM_DA_FOTO]})
        usuario = trocar_foto(_da_equipe(request), arquivo)
        return Response(perfil_da_equipe(usuario))


class TrocaEmailDaEquipeView(acesso.TrocaEmailView):
    permission_classes = DA_EQUIPE


class AtividadeDaEquipeView(APIView):
    """PLT-22: os 3 eventos da pessoa na auditoria da plataforma; "Ver tudo" só para o Dono."""

    permission_classes = DA_EQUIPE
    throttle_classes: list[Any] = [AcessoPorIP]

    @extend_schema(responses=acesso.AtividadeSerializer, summary="Atividade recente (PLT-22)")
    def get(self, request: Request) -> Response:
        from apps.auditoria.selectors import atividade_de

        usuario = _da_equipe(request)
        return Response(
            {
                "resultados": atividade_de(usuario.pk, da_equipe=usuario.nome),
                "ver_tudo": usuario.funcao_plataforma == FuncaoPlataforma.DONO,
            }
        )


class SessoesDaEquipeView(acesso.SessoesView):
    """Só as sessões do painel: a entrada no Django Admin não é sessão da API (PLT-22)."""

    permission_classes = DA_EQUIPE

    @extend_schema(responses=acesso.SessoesSerializer, summary="Minhas sessões no painel")
    def get(self, request: Request) -> Response:
        atual = sessoes.sid_da_requisicao(request)
        lista = sessoes.ativas(_da_equipe(request)).filter(tipo=TipoSessao.PAINEL)
        return Response(acesso.resposta_de_sessoes(lista, atual))


class EncerrarSessaoDaEquipeView(acesso.EncerrarSessaoView):
    """Só as sessões que a lista mostra (`tipo = painel`; B-2 da Segurança no #886). O
    "Sair de todos os outros aparelhos" encerra todas, de propósito."""

    permission_classes = DA_EQUIPE

    @extend_schema(request=None, responses={204: None}, summary="Encerrar uma sessão minha")
    def post(self, request: Request, id: int) -> Response:
        from django.http import Http404

        from ..models import MotivoRevogacao

        usuario = _da_equipe(request)
        sessao = sessoes.ativas(usuario).filter(pk=id, tipo=TipoSessao.PAINEL).first()
        if sessao is None:
            raise Http404
        sessoes.revogar(sessao, MotivoRevogacao.REVOGADA_PELO_USUARIO, por=usuario)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EncerrarOutrasSessoesDaEquipeView(acesso.EncerrarOutrasSessoesView):
    permission_classes = DA_EQUIPE


class TrocarSenhaDaEquipeView(acesso.TrocarSenhaView):
    permission_classes = DA_EQUIPE


class Ativar2FADaEquipeView(acesso.Ativar2FAView):
    """Só a troca de aparelho: no painel, quem tem access já tem as 2 etapas (PLT-08)."""

    permission_classes = DA_EQUIPE


class CodigosRecuperacaoDaEquipeView(acesso.CodigosRecuperacaoView):
    permission_classes = DA_EQUIPE
