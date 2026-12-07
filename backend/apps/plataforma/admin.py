"""Django Admin da plataforma (ADR 0013, item 4): leitura, "Criar empresa" e "Reativar" pelo
serviço.

No MVP a empresa piloto nasce aqui, e a equipe vê as faturas de todas as empresas até a
`Plat-Cobranca` (`plataforma.md`, "Faturas de todas as empresas"; PLT-14), só leitura. O
formulário valida e grava um pedido `origem=admin` (`compra.solicitar_criacao_pelo_admin`): a
criação nunca roda no processo web (ADR 0040, itens 1 e 6), e a página do pedido mostra o
andamento e, se falhar, só a mensagem de falha. A ação "Reativar" chama
`services.reativar_empresa` (PLT-06, T-365), com o motivo. "Entrar como suporte" (PLT-07, T-358)
chama `services.abrir_acesso_suporte`, e "Mudar plano ou ciclo" (PLT-04),
`services.mudar_plano_pela_equipe` (T-525), que também desfaz o ciclo agendado. Nada é gravado
direto pelo Admin.
"""

import secrets
from typing import Any

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ActionForm
from django.db.models import Q
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse

from comum.erros import ErroDeNegocio, ErroDeValidacao

from .calendario import dia_e_mes
from .models import (
    DURACOES_DO_SUPORTE,
    Empresa,
    FaturaAssinatura,
    PedidoCompra,
    PermissaoSuporte,
    Plano,
    StatusFatura,
    StatusPedidoCompra,
    UsoEmpresa,
)
from .services import (
    MOTIVO_DA_EQUIPE,
    POR_EQUIPE,
    Administrador,
    abrir_acesso_suporte,
    ciclo_agendado,
    mudar_plano_pela_equipe,
    plano_para_mudar,
    reativar_empresa,
    url_de_entrada_do_suporte,
    validar_criacao,
)


class CriarEmpresaForm(forms.ModelForm):  # type: ignore[type-arg]
    administrador_nome = forms.CharField(label="Nome do administrador")
    administrador_email = forms.EmailField(label="E-mail do administrador")
    administrador_celular = forms.CharField(label="Celular do administrador", required=False)

    class Meta:
        model = Empresa
        fields = ["razao_social", "nome_exibicao", "cnpj", "subdominio", "cidade", "uf", "plano"]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for campo in ("razao_social", "cnpj", "subdominio", "plano"):
            self.fields[campo].required = True

    def _post_clean(self) -> None:
        # Sem a validação do model (exigiria o schema): quem valida é o serviço.
        pass

    def clean(self) -> dict[str, Any]:
        dados = super().clean() or {}
        if self.errors:
            return dados
        try:
            validar_criacao(
                dados.get("subdominio") or "",
                dados.get("cnpj") or "",
                Administrador(
                    dados.get("administrador_nome", ""), dados.get("administrador_email", "")
                ),
            )
        except ErroDeValidacao as erro:
            for campo, mensagens in erro.campos.items():
                self.add_error(campo.replace("administrador.", "administrador_"), mensagens)
        except ErroDeNegocio as erro:
            self.add_error("subdominio" if "subdominio" in erro.codigo else "cnpj", erro.mensagem)
        return dados


class SoLeitura(admin.ModelAdmin):  # type: ignore[type-arg]
    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(Plano)
class PlanoAdmin(SoLeitura):
    list_display = ["nome", "preco_mensal_centavos", "limite_veiculos", "ativo", "a_venda"]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False


class AcaoComMotivo(ActionForm):
    motivo = forms.CharField(label="Motivo", required=False, max_length=300)


def _so_o_dono(request: HttpRequest) -> bool:
    return bool(getattr(request.user, "funcao_plataforma", "") == "dono")


class EntrarComoSuporteForm(forms.Form):
    """PLT-07 (T-358): os campos da rota `acessos-suporte`; quem confere é o serviço."""

    motivo = forms.CharField(
        label="Motivo",
        max_length=300,
        help_text="De preferência o número do chamado.",
        error_messages={"required": "Informe o motivo, de preferência o chamado."},
    )
    duracao_minutos = forms.TypedChoiceField(
        label="Duração",
        choices=[(m, f"{m} minutos") for m in DURACOES_DO_SUPORTE],
        coerce=int,
        initial=30,
    )
    permissao = forms.ChoiceField(
        label="Permissão", choices=PermissaoSuporte.choices, initial=PermissaoSuporte.VER
    )


class MudarPlanoForm(forms.Form):
    """PLT-04: plano, ciclo e o motivo, obrigatório pela equipe (`plataforma.md`). Com um ciclo
    agendado, o formulário diz qual e desde quando, e abre nele; escolher o ciclo de hoje o
    desfaz ("Desfazer o ciclo agendado")."""

    plano = forms.ModelChoiceField(label="Plano", queryset=Plano.objects.none())
    ciclo = forms.ChoiceField(label="Ciclo", choices=Empresa.Ciclo.choices)
    motivo = forms.CharField(
        label="Motivo",
        max_length=300,
        error_messages={"required": MOTIVO_DA_EQUIPE},
    )

    def __init__(self, *args: Any, empresa: Empresa, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        campo: Any = self.fields["plano"]
        # Os ativos, mais o atual mesmo desativado (PLT-05); a venda confere o serviço (PLT-11).
        campo.queryset = Plano.objects.filter(Q(ativo=True) | Q(pk=empresa.plano_id)).order_by(
            "preco_mensal_centavos"
        )
        agendado = ciclo_agendado(empresa)
        self.agendado = ""
        if agendado is not None:
            self.agendado = (
                f"Ciclo {agendado.ciclo} agendado a partir de {dia_e_mes(agendado.vale_em)}."
            )
            if agendado.plano.pk in set(campo.queryset.values_list("pk", flat=True)):
                self.initial.setdefault("plano", agendado.plano.pk)
            self.initial.setdefault("ciclo", agendado.ciclo)
        self.initial.setdefault("plano", empresa.plano_id)
        self.initial.setdefault("ciclo", empresa.ciclo)


FORMULARIO_JA_USADO = "Este formulário já foi usado. Confira os dados e envie de novo."


def _chave_uso_unico(acao: str, empresa: Empresa) -> str:
    return f"admin_uso_unico:{acao}:{empresa.pk}"


def _consumir_uso_unico(request: HttpRequest, acao: str, empresa: Empresa) -> bool:
    """Nonce de uso único do formulário (achado B-01 da Segurança, T-525): gravado na sessão
    quando o formulário abre e consumido no primeiro envio, válido ou não. F5 na página de
    resposta, ou voltar e reenviar, chega sem nonce válido e não chama o serviço."""
    guardado = request.session.pop(_chave_uso_unico(acao, empresa), None)
    enviado = str(request.POST.get("uso_unico", ""))
    return bool(guardado) and bool(enviado) and secrets.compare_digest(guardado, enviado)


def _iniciais(request: HttpRequest, classe: type[forms.Form]) -> dict[str, str]:
    """O que veio no envio recusado volta como valor inicial, para conferir e reenviar."""
    campos = classe.base_fields
    return {nome: str(request.POST[nome]) for nome in campos if nome in request.POST}


def _erros_no_formulario(form: forms.Form, erro: ErroDeNegocio) -> None:
    """A recusa do serviço aparece como erro no formulário (e nada é gravado)."""
    if isinstance(erro, ErroDeValidacao):
        for campo, mensagens in erro.campos.items():
            form.add_error(campo if campo in form.fields else None, mensagens)
        return
    form.add_error(None, erro.mensagem)


@admin.register(Empresa)
class EmpresaAdmin(SoLeitura):
    list_display = [
        "nome_exibicao",
        "subdominio",
        "plano",
        "status",
        "origem",
        "schema_pronto",
        "empresa_anterior",
        "teste_fim",
        "apagar_em",
    ]
    list_filter = ["status", "plano", "origem"]
    search_fields = ["nome_exibicao", "subdominio", "cnpj"]
    add_form = CriarEmpresaForm
    action_form = AcaoComMotivo
    actions = ["reativar", "entrar_como_suporte", "mudar_plano_ou_ciclo"]

    def get_form(
        self, request: HttpRequest, obj: Any = None, change: bool = False, **kwargs: Any
    ) -> Any:
        if obj is None:
            kwargs["form"] = self.add_form
        return super().get_form(request, obj, change, **kwargs)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return _so_o_dono(request)

    def has_reativar_permission(self, request: HttpRequest) -> bool:
        return _so_o_dono(request)

    @admin.action(description="Reativar a empresa cancelada", permissions=["reativar"])
    def reativar(self, request: HttpRequest, queryset: Any) -> None:
        """PLT-06: cada empresa pelo serviço, que trava, confere e audita com o usuário da
        equipe. A recusa (fatura em atraso, apagamento começado) aparece na mensagem."""
        motivo = str(request.POST.get("motivo", "")).strip()
        if not motivo:
            self.message_user(request, "Informe o motivo para reativar.", messages.ERROR)
            return
        for empresa in queryset.order_by("pk"):
            try:
                reativar_empresa(empresa, POR_EQUIPE, motivo)
            except ErroDeNegocio as erro:
                self.message_user(request, f"{empresa}: {erro.mensagem}", messages.ERROR)
            else:
                self.message_user(request, f"{empresa} reativada.", messages.SUCCESS)

    def has_entrar_como_suporte_permission(self, request: HttpRequest) -> bool:
        return _so_o_dono(request)

    def has_mudar_plano_ou_ciclo_permission(self, request: HttpRequest) -> bool:
        return _so_o_dono(request)

    def _uma_empresa(self, request: HttpRequest, queryset: Any) -> Empresa | None:
        if queryset.count() != 1:
            self.message_user(request, "Escolha uma empresa só.", messages.ERROR)
            return None
        return queryset.get()  # type: ignore[no-any-return]

    def _formulario(
        self,
        request: HttpRequest,
        empresa: Empresa,
        acao: str,
        form: forms.Form,
        botao: str,
        aviso: str = "",
    ) -> TemplateResponse:
        titulo = dict(self.get_action_choices(request)).get(acao, acao)
        # Cada formulário mostrado leva um nonce novo; o envio anterior já consumiu o seu.
        uso_unico = secrets.token_urlsafe(32)
        request.session[_chave_uso_unico(acao, empresa)] = uso_unico
        contexto = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": titulo,
            "empresa": empresa,
            "acao": acao,
            "form": form,
            "botao": botao,
            "aviso": aviso,
            "uso_unico": uso_unico,
        }
        return TemplateResponse(
            request, "admin/plataforma/empresa/acao_com_formulario.html", contexto
        )

    @admin.action(description="Entrar como suporte", permissions=["entrar_como_suporte"])
    def entrar_como_suporte(self, request: HttpRequest, queryset: Any) -> HttpResponse | None:
        """PLT-07 (T-358, `plataforma.md`, "Abrir o acesso de suporte pelo Django Admin"): pelo
        `abrir_acesso_suporte`, com o usuário do Admin como operador. O link de entrada aparece
        uma vez, na página de resposta (`no-store`), e nunca nas mensagens, na sessão, no log
        nem no `LogEntry`. A recusa do serviço (suporte bloqueado) fica no formulário."""
        empresa = self._uma_empresa(request, queryset)
        if empresa is None:
            return None
        acao = "entrar_como_suporte"
        if "aplicar" not in request.POST:
            # Vindo da lista, o motivo digitado na barra de ações já entra no formulário.
            inicial = {"motivo": str(request.POST.get("motivo", "")).strip()}
            form = EntrarComoSuporteForm(initial=inicial)
            return self._formulario(request, empresa, acao, form, "Entrar como suporte")
        if not _consumir_uso_unico(request, acao, empresa):
            form = EntrarComoSuporteForm(initial=_iniciais(request, EntrarComoSuporteForm))
            return self._formulario(
                request, empresa, acao, form, "Entrar como suporte", FORMULARIO_JA_USADO
            )
        form = EntrarComoSuporteForm(request.POST)
        if form.is_valid():
            dados = form.cleaned_data
            try:
                acesso, codigo = abrir_acesso_suporte(
                    empresa,
                    request.user,
                    motivo=dados["motivo"],
                    duracao_minutos=dados["duracao_minutos"],
                    permissao=dados["permissao"],
                )
            except ErroDeNegocio as erro:
                _erros_no_formulario(form, erro)
            else:
                self.log_change(request, empresa, f"Abriu acesso de suporte {acesso.pk}")
                resposta = TemplateResponse(
                    request,
                    "admin/plataforma/empresa/suporte_aberto.html",
                    {
                        **self.admin_site.each_context(request),
                        "opts": self.model._meta,
                        "title": "Acesso de suporte aberto",
                        "empresa": empresa,
                        "permissao": acesso.get_permissao_display(),
                        "fim": acesso.fim,
                        "url_entrada": url_de_entrada_do_suporte(acesso, codigo),
                    },
                )
                resposta["Cache-Control"] = "no-store"
                return resposta
        return self._formulario(request, empresa, acao, form, "Entrar como suporte")

    @admin.action(description="Mudar plano ou ciclo", permissions=["mudar_plano_ou_ciclo"])
    def mudar_plano_ou_ciclo(self, request: HttpRequest, queryset: Any) -> HttpResponse | None:
        """PLT-04 (`plataforma.md`, "Faturas de todas as empresas"; `assinatura.md`, "Mudança de
        ciclo e reativação pela equipe"): pelo `mudar_plano_pela_equipe`, o único que muda o
        ciclo e que desfaz o ciclo agendado, com o motivo obrigatório. As recusas do serviço ficam
        no formulário; a auditoria (`empresa.mudar_plano`, `empresa.mudar_ciclo` ou
        `empresa.desfazer_ciclo`) grava o usuário do Admin."""
        empresa = self._uma_empresa(request, queryset)
        if empresa is None:
            return None
        acao = "mudar_plano_ou_ciclo"
        if "aplicar" not in request.POST:
            inicial = {"motivo": str(request.POST.get("motivo", "")).strip()}
            form = MudarPlanoForm(initial=inicial, empresa=empresa)
            return self._formulario(request, empresa, acao, form, "Mudar")
        if not _consumir_uso_unico(request, acao, empresa):
            iniciais = _iniciais(request, MudarPlanoForm)
            form = MudarPlanoForm(initial=iniciais, empresa=empresa)
            return self._formulario(request, empresa, acao, form, "Mudar", FORMULARIO_JA_USADO)
        form = MudarPlanoForm(request.POST, empresa=empresa)
        if form.is_valid():
            dados = form.cleaned_data
            try:
                plano = plano_para_mudar(dados["plano"].pk, empresa)
                mensagem = mudar_plano_pela_equipe(empresa, plano, dados["ciclo"], dados["motivo"])
            except ErroDeNegocio as erro:
                _erros_no_formulario(form, erro)
            else:
                self.message_user(request, f"{empresa}: {mensagem}", messages.SUCCESS)
                return None
        return self._formulario(request, empresa, acao, form, "Mudar")

    @admin.display(description="schema")
    def schema_pronto(self, obj: Empresa) -> str:
        # A reserva (ADR 0040) aparece só aqui, marcada; no resto do sistema ela não existe.
        if obj.schema_pronto_em is None and obj.schema_name != "public":
            return "criando"
        return "pronto"

    def save_model(self, request: HttpRequest, obj: Empresa, form: Any, change: bool) -> None:
        from .compra import solicitar_criacao_pelo_admin

        dados = form.cleaned_data
        pedido = solicitar_criacao_pelo_admin(
            usuario=request.user,
            razao_social=dados["razao_social"],
            nome_exibicao=dados["nome_exibicao"],
            cnpj=dados["cnpj"],
            subdominio=dados["subdominio"],
            plano=dados["plano"],
            cidade=dados.get("cidade", ""),
            uf=dados.get("uf", ""),
            administrador_nome=dados["administrador_nome"],
            administrador_email=dados["administrador_email"],
            administrador_celular=dados.get("administrador_celular", ""),
        )
        request._pedido_de_criacao = pedido  # type: ignore[attr-defined]

    def log_addition(self, request: HttpRequest, obj: Any, message: Any) -> Any:
        return None  # a empresa ainda não existe; a auditoria grava `empresa.solicitar_criacao`

    def response_add(
        self, request: HttpRequest, obj: Empresa, post_url_continue: str | None = None
    ) -> HttpResponse:
        pedido = request._pedido_de_criacao  # type: ignore[attr-defined]
        self.message_user(
            request,
            "Criação agendada. Acompanhe o andamento nesta página.",
            messages.SUCCESS,
        )
        return HttpResponseRedirect(
            reverse("admin:plataforma_pedidocompra_change", args=[pedido.pk])
        )

    def save_related(self, request: HttpRequest, form: Any, formsets: Any, change: bool) -> None:
        return None


@admin.register(UsoEmpresa)
class UsoEmpresaAdmin(SoLeitura):
    list_display = ["empresa", "veiculos", "filiais", "usuarios", "ultimo_acesso_em"]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False


class NotaPendente(admin.SimpleListFilter):
    """Faturas pagas sem nota pedida ou com a nota em erro (PLT-15)."""

    title = "nota pendente"
    parameter_name = "nota_pendente"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [("sim", "Sim")]

    def queryset(self, request: HttpRequest, queryset: Any) -> Any:
        if self.value() != "sim":
            return queryset
        return queryset.filter(status=StatusFatura.PAGA).filter(
            Q(nota_situacao="") | Q(nota_situacao="erro")
        )


@admin.register(FaturaAssinatura)
class FaturaAssinaturaAdmin(SoLeitura):
    """Sem incluir, editar nem apagar: a baixa vem só do webhook, e fatura paga não se edita."""

    list_display = [
        "codigo",
        "empresa",
        "razao_social",
        "cnpj",
        "tipo",
        "periodo_inicio",
        "periodo_fim",
        "valor_centavos",
        "vencimento",
        "status",
        "forma",
        "pago_em",
        "tentativas_cartao",
        "nota_situacao",
        "tomador_razao_social",
        "tomador_cnpj",
    ]
    list_filter = ["status", "tipo", "vencimento", "forma", NotaPendente]
    search_fields = ["codigo", "empresa__razao_social", "empresa__cnpj"]
    list_select_related = ["empresa", "plano"]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    @admin.display(description="razão social")
    def razao_social(self, obj: FaturaAssinatura) -> str:
        return str(obj.empresa.razao_social)

    @admin.display(description="CNPJ")
    def cnpj(self, obj: FaturaAssinatura) -> str:
        return str(obj.empresa.cnpj or "")


@admin.register(PedidoCompra)
class PedidoCompraAdmin(SoLeitura):
    """Compra pública (`compra.md`): a equipe vê o funil e libera o pedido confirmado acima do
    teto do dia (D-430-08). Sem o código nem o IP (só os hashes, que nem aparecem)."""

    list_display = [
        "chave",
        "origem",
        "status",
        "plano",
        "ciclo",
        "situacao_cnpj",
        "criado_em",
        "empresa",
    ]
    list_filter = ["status", "origem", "plano", "ciclo"]
    search_fields = ["chave", "subdominio"]
    # A página do pedido é o andamento da criação (ADR 0040, item 6): `andamento` e só a
    # `mensagem_falha`; o SQLSTATE e o detalhe ficam no Sentry e no log (item 11).
    exclude = ["codigo_hash", "ip_hash"]
    actions = ["liberar"]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_liberar_permission(self, request: HttpRequest) -> bool:
        return _so_o_dono(request)

    @admin.action(description="Liberar o pedido acima do teto do dia", permissions=["liberar"])
    def liberar(self, request: HttpRequest, queryset: Any) -> None:
        from .compra import liberar_pedido_compra

        for pedido in queryset.filter(status=StatusPedidoCompra.CONFIRMADO).order_by("pk"):
            try:
                liberar_pedido_compra(pedido)
            except ErroDeNegocio as erro:
                self.message_user(request, f"{pedido}: {erro.mensagem}", messages.ERROR)
            else:
                self.message_user(request, f"{pedido}: criação agendada.", messages.SUCCESS)
