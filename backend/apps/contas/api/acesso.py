"""Acesso à empresa: login, 2 etapas, sessões, `eu` e senha (contrato de contas; USR-02, USR-03,
USR-06; ADRs 0013 e 0014).

Rotas em `<subdominio>.<dominio>/api/auth/`. Estas rotas não passam por `EmpresaOperando`: com a
empresa suspensa as pessoas ainda entram para ler e exportar, e trocar a senha, encerrar uma
sessão ou ativar as 2 etapas é segurança da conta, não operação (exceção registrada em
`tests/test_permissoes_das_rotas.py`).
"""

from typing import Any

from django.http import Http404
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from drf_spectacular.utils import PolymorphicProxySerializer, extend_schema
from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from comum.autenticacao import (
    AMR_SENHA,
    AMR_SENHA_E_CODIGO,
    CLAIM_APARELHO,
    AtorSuporte,
    JWTPre2FA,
    JWTPre2FAOuAcesso,
    apagar_cookie_refresh,
    dois_fatores_recente,
    emitir_access_reconfirmado,
    emitir_pre_2fa,
    emitir_tokens,
    gravar_cookie_refresh,
    recusar_token_de_suporte,
    token_da_requisicao,
    veio_do_frontend,
)
from comum.conexao import conexao
from comum.empresa import nome_da_empresa
from comum.erros import (
    Conflito,
    ErroDeRegra,
    ErroDeValidacao,
    NaoAutenticado,
    SemPermissao,
)
from comum.geoip import atribuicao_se_houver_cidade
from comum.limites import (
    LIMITES_DE_ENTRAR,
    AcessoPorIP,
    EntrarPorIPHora,
    EntrarPorIPMinuto,
    FotoDePerfilPorUsuario,
)
from comum.permissoes import EscopoDeFilial

from .. import dois_fatores, selectors, services, sessoes
from ..foto import MENSAGEM as MENSAGEM_DA_FOTO
from ..models import (
    APARELHOS_DA_EMPRESA,
    FormaDeTratamento,
    MotivoRevogacao,
    Perfil,
    StatusUsuario,
    Tema,
    TipoSessao,
    Usuario,
)

CREDENCIAIS_INVALIDAS = ("credenciais_invalidas", "E-mail ou senha incorretos")
CODIGO_INVALIDO = (
    "codigo_invalido",
    "Código incorreto. Confira o horário do celular e tente de novo.",
)
SENHA_INCORRETA = "Senha incorreta."


def _usuario(request: Request) -> Usuario:
    usuario: Usuario = request.user  # type: ignore[assignment]
    return usuario


def _eu(request: Request, usuario: Usuario) -> dict[str, Any]:
    return selectors.dados_do_eu(usuario, getattr(request, "tenant", None))


def _recusar_frontend_ausente(request: Request) -> None:
    if not veio_do_frontend(request):
        raise SemPermissao("permissao", "Requisição recusada.")


def _falhou_entrada(request: Request, usuario: Usuario | None, motivo: str) -> None:
    dois_fatores.auditar_entrada(request, "usuario.entrar_falhou", usuario, motivo)


def _erro_da_tentativa(
    request: Request, tentativa: dois_fatores.Tentativa, erro: tuple[str, str]
) -> Exception:
    """401, ou 429 quando esta tentativa atingiu o limite (USR-06). Os dois ficam auditados."""
    motivo = "código" if tentativa.falha == dois_fatores.Falha.CODIGO else "senha"
    _falhou_entrada(request, tentativa.usuario, motivo)
    return tentativa.bloqueio or NaoAutenticado(*erro)


def _pronto(
    request: Request,
    usuario: Usuario,
    *,
    tipo: str,
    amr: tuple[str, ...],
    extras: dict[str, Any] | None = None,
) -> Response:
    """Login completo: abre a sessão, devolve o access e grava o refresh no cookie."""
    dois_fatores.auditar_entrada(request, "usuario.entrar", usuario)
    refresh = emitir_tokens(usuario, amr, tipo=tipo)
    resposta = Response(
        {
            "etapa": "pronto",
            "access": str(refresh.access_token),
            "usuario": _eu(request, usuario),
            **(extras or {}),
        }
    )
    gravar_cookie_refresh(resposta, refresh)
    return resposta


def _etapa(etapa: str, usuario: Usuario, aparelho: str) -> Response:
    return Response({"etapa": etapa, "token_pre_2fa": str(emitir_pre_2fa(usuario, aparelho))})


# ADR 0032: sem 2 etapas dos últimos 15 minutos, 403 `2fa_recente`; a tela reconfirma e repete.
PEDE_2FA_PARA_TROCAR_APARELHO = "Confirme o código do autenticador para trocar o aparelho."
PEDE_2FA_PARA_DESLIGAR = (
    "Confirme o código do autenticador para desligar a verificação em 2 etapas."
)
PEDE_2FA_PARA_CODIGOS = "Confirme o código do autenticador para gerar códigos novos."


def _exigir_2fa_recente(request: Request, mensagem: str) -> None:
    if not dois_fatores_recente(token_da_requisicao(request)):
        raise SemPermissao("2fa_recente", mensagem)


def _com_token_pre_2fa(request: Request) -> bool:
    return bool(token_da_requisicao(request).get("token_type") == "pre_2fa")


def _conferir_senha_de_quem_esta_logado(usuario: Usuario, senha: str, campo: str) -> None:
    """Senha errada: 400 no campo, ou 429 se bateu o limite (USR-06)."""
    tentativa = dois_fatores.conferir_senha(usuario, senha)
    if tentativa.bloqueio is not None:
        raise tentativa.bloqueio
    if tentativa.falha is not None:
        raise ErroDeValidacao({campo: [SENHA_INCORRETA]})


class EsquemaPre2FAOuAcesso(OpenApiAuthenticationExtension):  # type: ignore[no-untyped-call]
    """`2fa/configurar`: Bearer JWT com o `token_pre_2fa` ou com o access."""

    target_class = "comum.autenticacao.JWTPre2FAOuAcesso"
    name = "jwtPre2faOuAccess"

    def get_security_definition(self, auto_schema: Any) -> dict[str, str]:
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}


# --- Serializers ---


class EntrarEmpresaSerializer(serializers.Serializer[dict[str, str]]):
    email = serializers.EmailField()
    senha = serializers.CharField(trim_whitespace=False)
    aparelho = serializers.ChoiceField(choices=APARELHOS_DA_EMPRESA, default=TipoSessao.DESKTOP)


class Verificar2FASerializer(serializers.Serializer[dict[str, str]]):
    codigo = serializers.RegexField(r"^\d{6}$", required=False)
    codigo_recuperacao = serializers.CharField(required=False, max_length=20)

    def validate(self, attrs: dict[str, str]) -> dict[str, str]:
        if bool(attrs.get("codigo")) == bool(attrs.get("codigo_recuperacao")):
            raise serializers.ValidationError("Informe o código ou um código de recuperação.")
        return attrs


class CodigoDoAutenticadorSerializer(serializers.Serializer[dict[str, str]]):
    codigo = serializers.RegexField(r"^\d{6}$")


class ConfirmarSenhaSerializer(serializers.Serializer[dict[str, str]]):
    senha = serializers.CharField(trim_whitespace=False)


class TrocarSenhaSerializer(serializers.Serializer[dict[str, str]]):
    senha_atual = serializers.CharField(trim_whitespace=False)
    senha_nova = serializers.CharField(trim_whitespace=False)


class EmailSerializer(serializers.Serializer[dict[str, str]]):
    email = serializers.EmailField()


class RedefinirSenhaSerializer(serializers.Serializer[dict[str, str]]):
    token = serializers.CharField(max_length=100)
    senha_nova = serializers.CharField(trim_whitespace=False)


class EditarEuSerializer(serializers.Serializer[dict[str, str]]):
    """USR-11: e-mail, perfil e filiais não mudam por aqui (400 no campo)."""

    FORA = ("email", "perfil", "filiais", "permissoes_extras")

    nome = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)
    apelido = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)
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


class TemaSerializer(serializers.Serializer[dict[str, str]]):
    tema = serializers.ChoiceField(choices=Tema.choices)


class FotoDePerfilSerializer(serializers.Serializer[Any]):
    arquivo = serializers.FileField(help_text="JPG, PNG ou WebP de até 5 MB (USR-15).")


class CartaoDoPerfilSerializer(serializers.Serializer[Any]):
    nome = serializers.CharField()
    iniciais = serializers.CharField()
    foto_url = serializers.CharField(allow_null=True)
    linha = serializers.CharField(help_text="Perfil e filiais, pronto (USR-10).")


class TrocaEmailPendenteSerializer(serializers.Serializer[Any]):
    email_novo = serializers.EmailField()
    expira_em = serializers.DateTimeField()


class AtividadeItemSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    ocorrido_em = serializers.DateTimeField()
    frase = serializers.CharField(help_text="Frase curta, sem valores (USR-17).")


class AtividadeSerializer(serializers.Serializer[Any]):
    resultados = AtividadeItemSerializer(many=True)
    ver_tudo = serializers.BooleanField()


class FilialResumoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    nome_curto = serializers.CharField(help_text="O nome a mostrar (FIL-01).")


class DoisFatoresSerializer(serializers.Serializer[Any]):
    ativo = serializers.BooleanField()
    obrigatorio = serializers.BooleanField()
    obrigatorio_por = serializers.ChoiceField(
        choices=["perfil", "empresa"], allow_null=True, required=False, help_text="USR-13"
    )
    codigos_recuperacao_restantes = serializers.IntegerField()


# Escala de quem cancela ou dá desconto acima do limite (contrato de contas, "pode").
NIVEL_DE_APROVACAO = ["sim", "aprova", "pede", "nao"]


class PodeDaEmpresaSerializer(serializers.Serializer[Any]):
    painel = serializers.ChoiceField(choices=["todas_filiais", "filial", "proprios", "nao"])
    veiculos = serializers.ChoiceField(choices=["editar", "km_e_avarias", "ver", "nao"])
    clientes_cadastrar = serializers.BooleanField()
    locacoes_criar = serializers.BooleanField()
    locacoes_ver = serializers.BooleanField()  # T-458
    vistorias_fazer = serializers.BooleanField()
    locacoes_cancelar = serializers.ChoiceField(choices=NIVEL_DE_APROVACAO)
    desconto_acima_limite = serializers.ChoiceField(choices=NIVEL_DE_APROVACAO)
    vendas_criar = serializers.BooleanField()
    caixa_receber = serializers.BooleanField()
    caixa_abrir_fechar = serializers.BooleanField()
    despesas_lancar = serializers.ChoiceField(choices=["todas", "manutencao", "nao"])
    despesas_aprovar = serializers.BooleanField()
    despesas_exportar = serializers.BooleanField()
    financeiro_pagar = serializers.BooleanField()
    lancamento_avulso = serializers.BooleanField()
    os_abrir = serializers.BooleanField()
    movimentacoes = serializers.ChoiceField(choices=["gerir", "levar", "nao"])  # MOV-02
    administracao = serializers.BooleanField()


class EmpresaDoEuSerializer(serializers.Serializer[Any]):
    nome_exibicao = serializers.CharField()
    status = serializers.CharField()
    somente_leitura = serializers.BooleanField()


class SuporteDoEuSerializer(serializers.Serializer[Any]):
    acesso_suporte_id = serializers.IntegerField()
    nome = serializers.CharField()
    permissao = serializers.ChoiceField(choices=["ver", "ver_editar"])
    fim = serializers.DateTimeField()
    motivo = serializers.CharField()
    permissao_rotulo = serializers.CharField()
    fim_rotulo = serializers.CharField()


class ItemNavegacaoSerializer(serializers.Serializer[Any]):
    chave = serializers.CharField()
    rotulo = serializers.CharField()
    contador = serializers.CharField(allow_null=True)


class GrupoNavegacaoSerializer(serializers.Serializer[Any]):
    grupo = serializers.CharField(allow_null=True)
    itens = ItemNavegacaoSerializer(many=True)


class InicioNavegacaoSerializer(serializers.Serializer[Any]):
    rota = serializers.CharField()
    variante = serializers.ChoiceField(
        choices=["implantacao", "geral", "gerente", "vendedor", "vistoriador", "financeiro"]
    )


class NavegacaoSerializer(serializers.Serializer[Any]):
    """USR-05 e USR-08: o menu pronto; o frontend liga cada `chave` à rota e ao ícone."""

    inicio = InicioNavegacaoSerializer()
    menu_inicio = GrupoNavegacaoSerializer(many=True)
    menu_completo = GrupoNavegacaoSerializer(many=True)
    barra_celular = serializers.ListField(child=serializers.CharField())


class EuDaEmpresaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField(allow_null=True)  # `null` no modo suporte
    nome = serializers.CharField()
    email = serializers.EmailField(allow_null=True)
    celular = serializers.CharField(allow_null=True)
    perfil = serializers.CharField()
    permissoes_extras = serializers.ListField(child=serializers.CharField())
    filiais = FilialResumoSerializer(many=True)
    dois_fatores = DoisFatoresSerializer()
    pode = PodeDaEmpresaSerializer()
    navegacao = NavegacaoSerializer()
    suporte = SuporteDoEuSerializer(allow_null=True)
    empresa = EmpresaDoEuSerializer()
    # Meu perfil (T-538): não vêm no token de suporte.
    apelido = serializers.CharField(required=False)
    como_chamar = serializers.CharField(required=False)
    iniciais = serializers.CharField(required=False)
    foto_url = serializers.CharField(allow_null=True, required=False)
    tema = serializers.ChoiceField(choices=Tema.choices, required=False)
    forma_de_tratamento = serializers.ChoiceField(
        choices=[("", "Sem escolha"), *FormaDeTratamento.choices], required=False
    )
    senha_trocada_em = serializers.DateTimeField(allow_null=True, required=False)
    troca_email_pendente = TrocaEmailPendenteSerializer(allow_null=True, required=False)
    rotulo_perfil = serializers.CharField(required=False)
    rotulo_filiais = serializers.CharField(required=False)
    cartao = CartaoDoPerfilSerializer(required=False)


class ProntoSerializer(serializers.Serializer[Any]):
    etapa = serializers.ChoiceField(choices=["pronto"])
    access = serializers.CharField()
    usuario = EuDaEmpresaSerializer()
    codigos_recuperacao = serializers.ListField(child=serializers.CharField(), required=False)


class EtapaDoLoginSerializer(serializers.Serializer[Any]):
    etapa = serializers.ChoiceField(choices=["verificar_2fa", "configurar_2fa"])
    token_pre_2fa = serializers.CharField()


class ConfigurarSerializer(serializers.Serializer[Any]):
    otpauth_uri = serializers.CharField()
    chave = serializers.CharField()


class CodigosSerializer(serializers.Serializer[Any]):
    codigos_recuperacao = serializers.ListField(child=serializers.CharField())


class AtivadoSerializer(CodigosSerializer):
    access = serializers.CharField()


class AccessDaEmpresaSerializer(serializers.Serializer[Any]):
    access = serializers.CharField()


class SessaoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    tipo = serializers.ChoiceField(choices=APARELHOS_DA_EMPRESA)
    aparelho = serializers.CharField()
    ip = serializers.CharField(allow_null=True)
    cidade = serializers.CharField(allow_blank=True)
    criada_em = serializers.DateTimeField()
    ultimo_uso = serializers.DateTimeField()
    atual = serializers.BooleanField()
    sistema = serializers.ChoiceField(
        choices=["ios", "android", "windows", "macos", "linux", "outro"],
        help_text="Para 'Este iPhone', 'Este Android' ou 'Este computador' (USR-14).",
    )


class AtribuicaoDaCidadeSerializer(serializers.Serializer[Any]):
    texto = serializers.CharField()
    url = serializers.URLField()


class SessoesSerializer(serializers.Serializer[Any]):
    resultados = SessaoSerializer(many=True)
    atribuicao_cidade = AtribuicaoDaCidadeSerializer(
        allow_null=True, help_text="Crédito da base de IP; null quando nenhuma sessão tem cidade."
    )


class MensagemSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField()


ENTRAR_RESPOSTA = PolymorphicProxySerializer(
    component_name="EntrarEmpresaResposta",
    serializers=[ProntoSerializer, EtapaDoLoginSerializer],
    resource_type_field_name=None,
)


# --- Bases ---


class Publica(APIView):
    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    throttle_classes: list[Any] = [AcessoPorIP]

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        # Entrar, renovar, sair, senha e convite não aceitam o token de suporte (PLT-07).
        recusar_token_de_suporte(request)
        super().initial(request, *args, **kwargs)


class Logada(APIView):
    """Rotas da própria conta (sessões, senha, 2 etapas): o suporte não usa (PLT-07)."""

    permission_classes = [IsAuthenticated, EscopoDeFilial]
    throttle_classes: list[Any] = [AcessoPorIP]
    suporte_proibido: bool | frozenset[str] = True


class EtapaDe2FA(APIView):
    authentication_classes = [JWTPre2FA]
    permission_classes = [IsAuthenticated]
    throttle_classes: list[Any] = [AcessoPorIP]


# --- Login ---


class EntrarView(Publica):
    throttle_classes = LIMITES_DE_ENTRAR

    @extend_schema(
        request=EntrarEmpresaSerializer,
        responses=ENTRAR_RESPOSTA,
        summary="Entrar (USR-02, USR-06)",
    )
    def post(self, request: Request) -> Response:
        dados = EntrarEmpresaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        email = dados.validated_data["email"].strip().lower()
        senha = dados.validated_data["senha"]
        aparelho = dados.validated_data["aparelho"]
        usuario = Usuario.objects.filter(email=email).first()
        if usuario is None or not usuario.has_usable_password():
            # Quem não existe e quem ainda não criou a senha (convite pendente) recebem a mesma
            # resposta no mesmo tempo: o login não revela quem foi convidado (USR-06, T-159).
            Usuario().set_password(senha)
            _falhou_entrada(request, usuario, "e-mail" if usuario is None else "sem senha")
            raise NaoAutenticado(*CREDENCIAIS_INVALIDAS)
        tentativa = dois_fatores.tentar_senha(usuario, senha)
        if tentativa.falha is not None:
            raise _erro_da_tentativa(request, tentativa, CREDENCIAIS_INVALIDAS)
        if tentativa.usuario.status == StatusUsuario.CONVITE_PENDENTE and not (
            services.convite_aceito(tentativa.usuario)
        ):
            # Só depois da senha certa (T-159).
            _falhou_entrada(request, tentativa.usuario, "convite pendente")
            raise SemPermissao("convite_pendente", "Use o link do convite para criar seu acesso")
        usuario = tentativa.usuario
        if usuario.status == StatusUsuario.DESATIVADO:
            _falhou_entrada(request, usuario, "desativado")
            raise SemPermissao(
                "usuario_inativo", "Seu acesso foi desativado. Fale com o administrador."
            )
        if dois_fatores.tem_2fa(usuario):
            return _etapa("verificar_2fa", usuario, aparelho)
        if usuario.status == StatusUsuario.CONVITE_PENDENTE or usuario.exige_2fa:
            if not services.pode_configurar_2fa(usuario):
                _falhou_entrada(request, usuario, "convite vencido")
                raise SemPermissao("convite_expirado", services.CONVITE_VENCIDO)
            return _etapa("configurar_2fa", usuario, aparelho)
        return _pronto(request, usuario, tipo=aparelho, amr=AMR_SENHA)


class Verificar2FAView(EtapaDe2FA):
    @extend_schema(
        request=Verificar2FASerializer,
        responses=ProntoSerializer,
        summary="Confirmar o código (USR-02)",
    )
    def post(self, request: Request) -> Response:
        usuario = _usuario(request)
        dados = Verificar2FASerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        confirmando = not dois_fatores.tem_2fa(usuario)
        if confirmando and not services.pode_configurar_2fa(usuario):
            raise SemPermissao("convite_expirado", services.CONVITE_VENCIDO)
        tentativa = dois_fatores.verificar_codigo(
            usuario,
            codigo=dados.validated_data.get("codigo", ""),
            codigo_recuperacao=dados.validated_data.get("codigo_recuperacao", ""),
            confirmando=confirmando,
        )
        usuario, dispositivo = tentativa.usuario, tentativa.dispositivo
        if dispositivo is None:
            raise _erro_da_tentativa(request, tentativa, CODIGO_INVALIDO)
        extras: dict[str, Any] = {}
        if confirmando:
            extras["codigos_recuperacao"] = dois_fatores.confirmar_autenticador(dispositivo)
            dois_fatores.auditar_2fa("usuario.ativar_2fa", usuario)
            services.ativar_depois_do_2fa(usuario)
        if dados.validated_data.get("codigo_recuperacao"):
            dois_fatores.auditar_2fa("usuario.usar_codigo_recuperacao", usuario)
        tipo = str(request.auth.get(CLAIM_APARELHO, TipoSessao.DESKTOP))  # type: ignore[union-attr]
        return _pronto(request, usuario, tipo=tipo, amr=AMR_SENHA_E_CODIGO, extras=extras)


class Configurar2FAView(APIView):
    """Com o `token_pre_2fa` (1º acesso ou 2 etapas que passaram a ser exigidas) ou com o access
    de quem quer ativar por conta própria."""

    authentication_classes = [JWTPre2FAOuAcesso]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AcessoPorIP]
    suporte_proibido = True

    @extend_schema(
        request=None,
        responses=ConfigurarSerializer,
        summary="Novo autenticador",
    )
    def post(self, request: Request) -> Response:
        usuario = _usuario(request)
        if dois_fatores.tem_2fa(usuario):
            # Trocar de aparelho (USR-13, A-1): só o access com 2 etapas recentes. O antigo vale
            # até o novo ser confirmado no `ativar`.
            if _com_token_pre_2fa(request):
                raise Conflito("2fa_ja_configurado", "O autenticador já está configurado.")
            _exigir_2fa_recente(request, PEDE_2FA_PARA_TROCAR_APARELHO)
        if not services.pode_configurar_2fa(usuario):
            raise SemPermissao("convite_expirado", services.CONVITE_VENCIDO)
        dispositivo = dois_fatores.novo_autenticador(usuario)
        marca = nome_da_empresa()  # o nome no autenticador (USR-02) é o da marca
        return Response(
            {
                "otpauth_uri": dispositivo.config_url_para(marca),
                "chave": dispositivo.chave_legivel(),
            }
        )


class Ativar2FAView(Logada):
    # Aceita o `token_pre_2fa` só para responder como o `configurar`: de quem já tem autenticador,
    # 409 `2fa_ja_configurado` (nit da Segurança no #866); de quem não tem, 401 como antes.
    authentication_classes = [JWTPre2FAOuAcesso]

    def check_permissions(self, request: Request) -> None:
        if _com_token_pre_2fa(request):
            if dois_fatores.tem_2fa(_usuario(request)):
                raise Conflito("2fa_ja_configurado", "O autenticador já está configurado.")
            raise NaoAutenticado("nao_autenticado", "Entre de novo para ativar.")
        super().check_permissions(request)

    @extend_schema(
        request=CodigoDoAutenticadorSerializer,
        responses=AtivadoSerializer,
        summary="Ativar as 2 etapas por conta própria (USR-02)",
    )
    def post(self, request: Request) -> Response:
        usuario = _usuario(request)
        dados = CodigoDoAutenticadorSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        trocando = dois_fatores.tem_2fa(usuario)
        if trocando:
            # A janela pode vencer entre o `configurar` e o `ativar` (USR-13, A-1).
            _exigir_2fa_recente(request, PEDE_2FA_PARA_TROCAR_APARELHO)
        tentativa = dois_fatores.verificar_codigo(
            usuario, codigo=dados.validated_data["codigo"], confirmando=True
        )
        if tentativa.dispositivo is None:
            raise tentativa.bloqueio or NaoAutenticado(*CODIGO_INVALIDO)
        sid = sessoes.sid_da_requisicao(request)
        if trocando:
            codigos = services.trocar_autenticador(
                tentativa.usuario, tentativa.dispositivo, sessao_atual=sid
            )
        else:
            codigos = dois_fatores.confirmar_autenticador(tentativa.dispositivo)
            dois_fatores.auditar_2fa("usuario.ativar_2fa", tentativa.usuario)
        # A sessão continua, agora com `otp`: sem isto o próximo uso daria `2fa_obrigatorio`.
        refresh = emitir_tokens(tentativa.usuario, AMR_SENHA_E_CODIGO, sid=sid)
        resposta = Response({"codigos_recuperacao": codigos, "access": str(refresh.access_token)})
        gravar_cookie_refresh(resposta, refresh)
        return resposta


class Desativar2FAView(Logada):
    @extend_schema(
        request=ConfirmarSenhaSerializer,
        responses={204: None},
        summary="Desligar as 2 etapas (USR-02)",
    )
    def post(self, request: Request) -> Response:
        usuario = _usuario(request)
        dados = ConfirmarSenhaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        if usuario.exige_2fa_pela_regra:
            raise ErroDeRegra("USR-02", "Seu perfil exige a verificação em 2 etapas")
        _conferir_senha_de_quem_esta_logado(usuario, dados.validated_data["senha"], "senha")
        # Depois da senha: o 403 não serve de oráculo da senha (USR-13).
        if dois_fatores.tem_2fa(usuario):
            _exigir_2fa_recente(request, PEDE_2FA_PARA_DESLIGAR)
        dois_fatores.remover_2fa(usuario)
        dois_fatores.auditar_2fa("usuario.desativar_2fa", usuario)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CodigosRecuperacaoView(Logada):
    @extend_schema(
        request=ConfirmarSenhaSerializer,
        responses=CodigosSerializer,
        summary="Novos códigos de recuperação",
    )
    def post(self, request: Request) -> Response:
        usuario = _usuario(request)
        dados = ConfirmarSenhaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        if not dois_fatores.tem_2fa(usuario):
            raise Conflito("2fa_inativo", "Ative a verificação em 2 etapas primeiro.")
        _conferir_senha_de_quem_esta_logado(usuario, dados.validated_data["senha"], "senha")
        _exigir_2fa_recente(request, PEDE_2FA_PARA_CODIGOS)
        codigos = dois_fatores.gerar_codigos_recuperacao(usuario)
        dois_fatores.auditar_2fa("usuario.novos_codigos_recuperacao", usuario)
        return Response({"codigos_recuperacao": codigos})


class Reconfirmar2FAView(Logada):
    """Reconfirmar as 2 etapas sem sair do sistema (USR-02, ADR 0032): para as ações que pedem 2
    etapas recentes (403 `2fa_recente`). Bloqueio e contagem são os do login (USR-06)."""

    @extend_schema(
        request=Verificar2FASerializer,
        responses=AccessDaEmpresaSerializer,
        summary="Reconfirmar as 2 etapas (USR-02, USR-06)",
    )
    def post(self, request: Request) -> Response:
        usuario = _usuario(request)
        dados = Verificar2FASerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        if not dois_fatores.tem_2fa(usuario):
            raise Conflito("2fa_inativo", "Ative a verificação em 2 etapas primeiro.")
        recuperacao = dados.validated_data.get("codigo_recuperacao", "")
        tentativa = dois_fatores.verificar_codigo(
            usuario, codigo=dados.validated_data.get("codigo", ""), codigo_recuperacao=recuperacao
        )
        if tentativa.dispositivo is None:
            motivo = "código de recuperação" if recuperacao else "código"
            dois_fatores.auditar_2fa("usuario.reconfirmar_2fa_falhou", tentativa.usuario, motivo)
            # 400 no campo, não 401: o cliente HTTP não tenta renovar a sessão.
            campo = "codigo_recuperacao" if recuperacao else "codigo"
            raise tentativa.bloqueio or ErroDeValidacao({campo: [CODIGO_INVALIDO[1]]})
        if recuperacao:
            dois_fatores.auditar_2fa("usuario.usar_codigo_recuperacao", tentativa.usuario)
        dois_fatores.auditar_2fa("usuario.reconfirmar_2fa", tentativa.usuario)
        access = emitir_access_reconfirmado(request.auth)  # type: ignore[arg-type]
        return Response({"access": str(access)}, headers={"Cache-Control": "no-store"})


# --- Renovar e sair (cookie + X-Requested-With) ---


class RenovarView(Publica):
    @extend_schema(
        request=None, responses=AccessDaEmpresaSerializer, summary="Renovar o acesso (USR-06)"
    )
    def post(self, request: Request) -> Response:
        _recusar_frontend_ausente(request)
        _, novo = sessoes.renovar(request)
        resposta = Response({"access": str(novo.access_token)})
        gravar_cookie_refresh(resposta, novo)
        return resposta


class SairView(Publica):
    @extend_schema(request=None, responses={204: None}, summary="Sair")
    def post(self, request: Request) -> Response:
        _recusar_frontend_ausente(request)
        sessoes.sair(request)
        resposta = Response(status=status.HTTP_204_NO_CONTENT)
        apagar_cookie_refresh(resposta)
        return resposta


# --- Eu ---


class EuView(Logada):
    # O suporte lê o `eu` (faixa "Modo suporte") e não edita dados de ninguém (PLT-07).
    suporte_proibido = frozenset({"PATCH"})
    suporte_somente_leitura = True

    @extend_schema(responses=EuDaEmpresaSerializer, summary="Quem está logado (USR-03, USR-05)")
    def get(self, request: Request) -> Response:
        if isinstance(request.user, AtorSuporte):
            return Response(selectors.dados_do_eu_suporte(request.user, request.tenant))  # type: ignore[attr-defined]
        return Response(_eu(request, _usuario(request)))

    @extend_schema(
        request=EditarEuSerializer, responses=EuDaEmpresaSerializer, summary="Meus dados"
    )
    def patch(self, request: Request) -> Response:
        dados = EditarEuSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        usuario = services.editar_meus_dados(
            _usuario(request),
            nome=dados.validated_data.get("nome"),
            celular=dados.validated_data.get("celular"),
            apelido=dados.validated_data.get("apelido"),
            forma_de_tratamento=dados.validated_data.get("forma_de_tratamento"),
        )
        return Response(_eu(request, usuario))


class TemaView(Logada):
    """USR-16: muda na hora, sem "Salvar" e sem evento de auditoria."""

    @extend_schema(request=TemaSerializer, responses=TemaSerializer, summary="Tema (USR-16)")
    def patch(self, request: Request) -> Response:
        dados = TemaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        usuario = services.mudar_tema(_usuario(request), dados.validated_data["tema"])
        return Response({"tema": usuario.tema})


class FotoView(Logada):
    """USR-15: JPG, PNG ou WebP até 5 MB, regravada em 256 px sem metadados. 10 envios por hora
    por pessoa."""

    parser_classes = [MultiPartParser]
    throttle_classes = [AcessoPorIP, FotoDePerfilPorUsuario]

    @extend_schema(
        request={"multipart/form-data": FotoDePerfilSerializer},
        responses=EuDaEmpresaSerializer,
        summary="Trocar a foto (USR-15)",
    )
    def put(self, request: Request) -> Response:
        arquivo = request.FILES.get("arquivo")
        if arquivo is None:
            raise ErroDeValidacao({"arquivo": [MENSAGEM_DA_FOTO]})
        usuario = services.trocar_foto(_usuario(request), arquivo)
        return Response(_eu(request, usuario))

    @extend_schema(request=None, responses={204: None}, summary="Remover a foto (USR-15)")
    def delete(self, request: Request) -> Response:
        services.remover_foto(_usuario(request))
        return Response(status=status.HTTP_204_NO_CONTENT)

    def get_throttles(self) -> list[Any]:
        # Só o envio conta no limite de 10 por hora; remover segue o limite das rotas de `auth/`.
        if self.request.method == "PUT":
            return super().get_throttles()
        return [AcessoPorIP()]


class PedirTrocaEmailSerializer(serializers.Serializer[dict[str, str]]):
    email_novo = serializers.EmailField()
    senha = serializers.CharField(trim_whitespace=False)


class TokenDaTrocaSerializer(serializers.Serializer[dict[str, str]]):
    token = serializers.CharField(max_length=100)


class PedidoDeTrocaSerializer(serializers.Serializer[Any]):
    mensagem = serializers.CharField()
    troca_email_pendente = TrocaEmailPendenteSerializer()


PEDE_2FA_PARA_TROCAR_EMAIL = "Confirme o código do autenticador para trocar o e-mail de acesso."


class TrocaEmailView(Logada):
    """USR-12: pedir (senha e 2 etapas recentes) e cancelar a troca do e-mail de acesso."""

    @extend_schema(
        request=PedirTrocaEmailSerializer,
        responses={202: PedidoDeTrocaSerializer},
        summary="Pedir a troca do e-mail de acesso (USR-12)",
    )
    def post(self, request: Request) -> Response:
        from .. import troca_email

        usuario = _usuario(request)
        dados = PedirTrocaEmailSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        # A senha antes: o 403 das 2 etapas não serve de oráculo da senha.
        _conferir_senha_de_quem_esta_logado(usuario, dados.validated_data["senha"], "senha")
        if dois_fatores.tem_2fa(usuario):
            _exigir_2fa_recente(request, PEDE_2FA_PARA_TROCAR_EMAIL)
        pedido = troca_email.pedir(
            usuario,
            dados.validated_data["email_novo"],
            sessao_id=sessoes.sid_da_requisicao(request),
        )
        return Response(
            {
                "mensagem": (
                    f"Enviamos um link para {pedido.email_novo}. "
                    "O e-mail só muda quando você confirmar."
                ),
                "troca_email_pendente": {
                    "email_novo": pedido.email_novo,
                    "expira_em": pedido.expira_em,
                },
            },
            status=status.HTTP_202_ACCEPTED,
        )

    @extend_schema(request=None, responses={204: None}, summary="Cancelar a troca (USR-12)")
    def delete(self, request: Request) -> Response:
        from .. import troca_email

        troca_email.cancelar(_usuario(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ConfirmarTrocaEmailView(APIView):
    """Pública: o link pode ser aberto em outro aparelho, sem sessão. O token vem no corpo,
    nunca na URL, e o `Authorization` é ignorado (M-1 da Segurança no #859)."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    throttle_classes: list[Any] = [AcessoPorIP]

    @extend_schema(
        request=TokenDaTrocaSerializer,
        responses=MensagemSerializer,
        summary="Confirmar o e-mail novo (USR-12)",
    )
    def post(self, request: Request) -> Response:
        from .. import troca_email

        dados = TokenDaTrocaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        troca_email.confirmar(dados.validated_data["token"])
        return Response({"mensagem": "Pronto. Seu e-mail de acesso mudou."})

    def finalize_response(
        self, request: Request, response: Response, *args: Any, **kwargs: Any
    ) -> Response:
        resposta = super().finalize_response(request, response, *args, **kwargs)
        resposta["Cache-Control"] = "no-store"
        resposta["Referrer-Policy"] = "no-referrer"
        return resposta


class AtividadeView(Logada):
    """USR-17: os 3 eventos mais recentes da própria pessoa, com a frase curta."""

    @extend_schema(responses=AtividadeSerializer, summary="Atividade recente (USR-17)")
    def get(self, request: Request) -> Response:
        from apps.auditoria.selectors import atividade_de

        usuario = _usuario(request)
        return Response(
            {
                "resultados": atividade_de(usuario.pk),
                # Só quem consulta a auditoria (o administrador) vê "Ver tudo na auditoria".
                "ver_tudo": usuario.perfil == Perfil.ADMINISTRADOR,
            }
        )


# --- Sessões (ADR 0014) ---


def _sessao_para_lista(sessao: Any, atual: int | None) -> dict[str, Any]:
    return {
        "id": sessao.pk,
        "tipo": sessao.tipo,
        "aparelho": sessao.aparelho,
        "ip": sessoes.mascarar_ip(sessao.ip),
        "cidade": sessao.cidade,
        "criada_em": sessao.criado_em,
        "ultimo_uso": sessao.ultimo_uso,
        "atual": sessao.pk == atual,
        "sistema": sessoes.sistema_do_aparelho(sessao.aparelho),
    }


def lista_de_sessoes(lista: Any, atual: int | None) -> list[dict[str, Any]]:
    """USR-14: a sessão atual primeiro, depois as outras pelo último uso mais recente."""
    itens = [_sessao_para_lista(s, atual) for s in lista]
    return sorted(itens, key=lambda item: not item["atual"])


def resposta_de_sessoes(lista: Any, atual: int | None) -> dict[str, Any]:
    """`resultados` e `atribuicao_cidade` (ADR 0048, item 6), nas duas listas de sessões."""
    itens = lista_de_sessoes(lista, atual)
    return {
        "resultados": itens,
        "atribuicao_cidade": atribuicao_se_houver_cidade([i["cidade"] for i in itens]),
    }


class SessoesView(Logada):
    @extend_schema(responses=SessoesSerializer, summary="Minhas sessões ativas")
    def get(self, request: Request) -> Response:
        atual = sessoes.sid_da_requisicao(request)
        return Response(resposta_de_sessoes(sessoes.ativas(_usuario(request)), atual))


class EncerrarSessaoView(Logada):
    @extend_schema(request=None, responses={204: None}, summary="Encerrar uma sessão minha")
    def post(self, request: Request, id: int) -> Response:
        sessao = sessoes.ativas(_usuario(request)).filter(pk=id).first()
        if sessao is None:
            raise Http404
        sessoes.revogar(sessao, MotivoRevogacao.REVOGADA_PELO_USUARIO, por=_usuario(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class EncerrarOutrasSessoesView(Logada):
    @extend_schema(request=None, responses={204: None}, summary="Encerrar as outras sessões")
    def post(self, request: Request) -> Response:
        usuario = _usuario(request)
        sessoes.revogar_todas(
            usuario,
            MotivoRevogacao.REVOGADA_PELO_USUARIO,
            por=usuario,
            exceto=sessoes.sid_da_requisicao(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Senha ---


class TrocarSenhaView(Logada):
    @extend_schema(request=TrocarSenhaSerializer, responses={204: None}, summary="Trocar a senha")
    def post(self, request: Request) -> Response:
        usuario = _usuario(request)
        dados = TrocarSenhaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        _conferir_senha_de_quem_esta_logado(
            usuario, dados.validated_data["senha_atual"], "senha_atual"
        )
        services.trocar_senha(
            usuario,
            dados.validated_data["senha_nova"],
            sessao_atual=sessoes.sid_da_requisicao(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class EsqueciSenhaView(Publica):
    throttle_classes = [AcessoPorIP]

    @extend_schema(
        request=EmailSerializer,
        responses={202: MensagemSerializer},
        summary="Esqueci a senha (não revela quem tem conta)",
    )
    def post(self, request: Request) -> Response:
        dados = EmailSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        services.pedir_redefinicao(dados.validated_data["email"])
        return Response(
            {
                "mensagem": (
                    "Se houver uma conta com este e-mail, enviamos um link para criar uma "
                    "senha nova. Ele vale por 1 hora."
                )
            },
            status=status.HTTP_202_ACCEPTED,
        )


class RedefinirSenhaView(Publica):
    @extend_schema(
        request=RedefinirSenhaSerializer, responses={204: None}, summary="Criar a senha nova"
    )
    def post(self, request: Request) -> Response:
        dados = RedefinirSenhaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        services.redefinir_senha(dados.validated_data["token"], dados.validated_data["senha_nova"])
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Modo suporte (PLT-07) ---


class SuporteEntrarSerializer(serializers.Serializer[Any]):
    codigo = serializers.CharField(help_text="O código de uso único do fragmento do link")


class SuporteEntrarRespostaSerializer(serializers.Serializer[Any]):
    access = serializers.CharField(help_text="Token de suporte: sem refresh, vence no fim")


class SuporteEntrarView(Publica):
    """Troca o código de uso único do link pelo token de suporte (PLT-07, "Link de entrada de uso
    único"; ADR 0013, adendo de 06 dez 2026). Com o limite por IP do login. O corpo não vai para
    log nem Sentry, e toda resposta sai com `Cache-Control: no-store`."""

    throttle_classes = [EntrarPorIPMinuto, EntrarPorIPHora]

    @extend_schema(
        request=SuporteEntrarSerializer,
        responses={200: SuporteEntrarRespostaSerializer},
        summary="Entrar pelo link do suporte (PLT-07)",
    )
    def post(self, request: Request) -> Response:
        from apps.plataforma.services import trocar_codigo_do_suporte

        codigo = request.data.get("codigo") if hasattr(request.data, "get") else None
        empresa_id = int(conexao().tenant.pk)
        access = trocar_codigo_do_suporte(codigo if isinstance(codigo, str) else "", empresa_id)
        return Response({"access": access})

    def finalize_response(
        self, request: Request, response: Response, *args: Any, **kwargs: Any
    ) -> Response:
        resposta = super().finalize_response(request, response, *args, **kwargs)
        resposta["Cache-Control"] = "no-store"
        return resposta


class SuporteSairView(APIView):
    """O suporte encerra o próprio acesso (`encerrado`), com evento nas duas auditorias."""

    permission_classes = [IsAuthenticated]
    throttle_classes: list[Any] = [AcessoPorIP]
    so_suporte = True

    @extend_schema(request=None, responses={204: None}, summary="Sair do modo suporte (PLT-07)")
    def post(self, request: Request) -> Response:
        from apps.plataforma.services import sair_do_suporte

        if not isinstance(request.user, AtorSuporte):
            raise SemPermissao("PLT-07", "Só o suporte usa esta ação")
        sair_do_suporte(request.user.acesso_suporte_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


# Sem `EmpresaOperando` de propósito (ver o docstring do módulo).
VIEWS_DE_ACESSO: tuple[type[APIView], ...] = (
    SuporteEntrarView,
    SuporteSairView,
    EntrarView,
    Verificar2FAView,
    Configurar2FAView,
    Ativar2FAView,
    Desativar2FAView,
    CodigosRecuperacaoView,
    Reconfirmar2FAView,
    RenovarView,
    SairView,
    EuView,
    TemaView,
    FotoView,
    AtividadeView,
    TrocaEmailView,
    ConfirmarTrocaEmailView,
    SessoesView,
    EncerrarSessaoView,
    EncerrarOutrasSessoesView,
    TrocarSenhaView,
    EsqueciSenhaView,
    RedefinirSenhaView,
)
