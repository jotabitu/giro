"""Planos, empresas (tenants), faturas da assinatura e o resumo de uso no public (PLT-01,
PLT-03, PLT-13, PLT-14, IMP-05).

Modelo em `docs/decisoes/modelo-de-dados.md` (itens 1 a 3 e apoio). Empresa nasce só por
`plataforma.services.criar_empresa`; status muda só por `comum.estados.transicionar`.
"""

import re
import unicodedata
import uuid
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any, ClassVar

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django_tenants.models import DomainMixin, TenantMixin

from comum import arquivos, cripto, relogio
from comum.auditoria import Categoria
from comum.campos import CampoCifrado, CentavosField
from comum.estados import EstadosQuerySet, MaquinaDeEstados
from comum.models import ModeloAtivavel, ModeloBase, ModeloComCifra, ModeloComCodigo

DIAS_DE_TESTE = 14  # PLT-01
CAMPOS_DO_ENDERECO = ("cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf")
CAMPOS_ENDERECO_DA_NOTA = tuple(f"endereco_{campo}" for campo in CAMPOS_DO_ENDERECO)
# Dados da empresa que o apagamento limpa (AUD-08): só `{"alterado": true}` na auditoria do public.
DADOS_APAGADOS_DA_EMPRESA = (
    "razao_social",
    "nome_exibicao",
    *CAMPOS_ENDERECO_DA_NOTA,
    "email_cobranca",
    "responsavel_nome",
    "responsavel_email",
    "responsavel_telefone",
)


class Recurso(models.TextChoices):
    """Os módulos que o plano liga (PLT-12, ADR 0024, item 1). O núcleo não tem recurso."""

    LOCACOES_VISTORIA = "locacoes_vistoria", "Locação e vistoria"
    CONTAS_RECEBER = "contas_receber", "Contas a receber"
    CONTRATO_DIGITAL = "contrato_digital", "Contrato digital"
    VENDAS_COMISSOES = "vendas_comissoes", "Vendas e comissões"
    MANUTENCAO_DESPESAS = "manutencao_despesas", "Manutenção e despesas"
    CONCILIACAO = "conciliacao", "Conciliação"
    RELATORIOS = "relatorios", "Relatórios"
    RECEBIMENTO_PARCEIRO = "recebimento_parceiro", "Pix e boleto automáticos"
    COBRANCA_WHATSAPP = "cobranca_whatsapp", "Cobrança pelo WhatsApp"
    SUPORTE_PRIORITARIO = "suporte_prioritario", "Suporte prioritário"
    VITRINE = "vitrine", "Vitrine de vendas"  # só o Completo (VEN-23, ADR 0044, item 2)


RECURSO_FORA_DA_LISTA = "Use só os recursos da lista."


def validar_recursos(valor: Any) -> None:
    """`Plano.recursos` só com valores do enum (ADR 0024, item 1)."""
    if not isinstance(valor, list) or any(item not in Recurso.values for item in valor):
        raise ValidationError(RECURSO_FORA_DA_LISTA, code="recurso_fora_da_lista")


class Item(models.TextChoices):
    """Itens com limite no plano (PLT-03)."""

    VEICULOS = "veiculos", "veículos"
    FILIAIS = "filiais", "filiais"
    USUARIOS = "usuarios", "usuários"


class Plano(ModeloBase, ModeloAtivavel):
    nome = models.CharField(max_length=40, unique=True)
    preco_mensal_centavos = CentavosField()
    meses_cobrados_no_anual = models.PositiveSmallIntegerField(default=10)
    # Nulo = sem limite (Completo).
    limite_veiculos = models.PositiveIntegerField(null=True, blank=True)
    limite_filiais = models.PositiveIntegerField(null=True, blank=True)
    limite_usuarios = models.PositiveIntegerField(null=True, blank=True)
    recursos = models.JSONField(default=list, blank=True, validators=[validar_recursos])
    ordem = models.PositiveSmallIntegerField(default=0)
    # PLT-11, catálogo da fase 1 (T-378): fora da venda, o plano não aparece na compra, em Mudar
    # de plano nem em Comparar planos, e a API recusa a mudança para ele. Quem já está nele fica.
    a_venda = models.BooleanField(default=True)
    # Os textos da PLT-11, editados pelo Dono no painel (ADR 0047, item 4): a frase curta da
    # `Compra-Planos`, o "O que inclui" e o que o plano tem a mais que o de baixo (o cartão
    # "Precisa de mais veículos ou filiais?"). Texto público: `validar_texto_publico`.
    descricao = models.CharField(max_length=120, blank=True, default="")
    inclui = models.JSONField(default=list, blank=True)
    a_mais = models.JSONField(default=list, blank=True)
    # O selo "Mais escolhido": no máximo um plano (restrição abaixo).
    destaque = models.BooleanField(default=False)

    # Nome de coisa, não de pessoa (R-02 da T-050): vai inteiro para a auditoria.
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"inteiro": ["nome"]}

    class Meta:
        verbose_name = "plano"
        ordering = ["ordem", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["destaque"],
                condition=models.Q(destaque=True),
                name="plano_um_so_destaque",
            ),
        ]

    def __str__(self) -> str:
        return self.nome

    @property
    def preco_anual_centavos(self) -> int:
        """Anual = `meses_cobrados_no_anual` mensalidades (Decisões de 07 out 2026)."""
        return int(self.preco_mensal_centavos) * int(self.meses_cobrados_no_anual)

    def limite(self, item: str) -> int | None:
        valor: int | None = getattr(self, f"limite_{item}")
        return valor


NOME_SEM_QUEBRA = "Use um nome sem quebra de linha."
# Controles C0 e C1 (inclusive o NEL), os separadores de linha e de parágrafo do Unicode e os
# controles bidi (as marcas LRM, RLM e ALM também), que conseguem inverter na tela um texto
# como "R$ 99" (B-1 da Segurança, #836 e #847).
_CONTROLE = re.compile(
    "[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u2028\u2029\u202a-\u202e\u2066-\u2069]"
)


def limpar_texto_publico(valor: str) -> str:
    """Sem espaços nas pontas e em NFC: é o que se conta e o que se grava (B-1, #836)."""
    return unicodedata.normalize("NFC", valor.strip())


def validar_texto_publico(valor: str, mensagem: str = NOME_SEM_QUEBRA) -> None:
    """Texto que vai à página de compra, à `Admin-Assinatura`, aos e-mails e ao PDF (nomes e os
    textos do plano; `plataforma.md`, "Texto público"): recusa os controles de `_CONTROLE`."""
    if _CONTROLE.search(valor):
        raise ValidationError(mensagem, code="nome_com_quebra")


def validar_nome_sem_quebra(valor: str) -> None:
    """M-02 da T-304: o nome vai no assunto dos e-mails, e o Django recusa assunto com quebra de
    linha. Nem quebra de linha nem caractere de controle, no cadastro, na compra e na edição."""
    validar_texto_publico(valor, NOME_SEM_QUEBRA)


class MotivoCancelamento(models.TextChoices):
    """Por que o administrador cancelou (PLT-06): não muda nada no cancelamento."""

    PRECO_ALTO = "preco_alto", "Preço alto para o meu tamanho"
    FALTOU_FUNCAO = "faltou_funcao", "Faltou alguma função"
    OUTRO_SISTEMA = "outro_sistema", "Vou usar outro sistema"
    FECHAR_OU_PAUSAR = "fechar_ou_pausar", "Vou fechar ou pausar a locadora"
    OUTRO = "outro", "Outro motivo"


class MotivoSuspensao(models.TextChoices):
    """Por que a empresa está `suspensa` (PLT-17, T-525 leva 2). Os dois primeiros são da
    suspensão automática; os dois últimos, da equipe. Com `uso_indevido`, pagar não reativa."""

    ATRASO = "atraso", "Atraso de 15 dias"
    TESTE_VENCIDO = "teste_vencido", "Teste vencido"
    INADIMPLENCIA = "inadimplencia", "Inadimplência"
    USO_INDEVIDO = "uso_indevido", "Uso indevido"


class Origem(models.TextChoices):
    ADMIN = "admin", "Django Admin"
    COMPRA = "compra", "Compra pública"
    PAINEL = "painel", "Painel da plataforma"  # T-525 leva 2, `POST empresas/`


class EmpresaQuerySet(EstadosQuerySet):
    def prontas(self) -> "EmpresaQuerySet":
        """Empresas com o schema pronto, mais a linha do `public` (ADR 0040, item 7).

        A reserva (`schema_pronto_em` nulo) é inalcançável: todo código que itera ou resolve
        empresa parte daqui. `Empresa.objects.all()` fica só para `plataforma.banco`, a criação, a
        migração de dados e o Django Admin (`test_empresa_iteracao_usa_prontas`).
        """
        pronta = models.Q(schema_pronto_em__isnull=False) | models.Q(schema_name="public")
        return self.filter(pronta)


class Empresa(TenantMixin, MaquinaDeEstados, ModeloBase):  # type: ignore[django-manager-missing]
    class Status(models.TextChoices):
        EM_TESTE = "em_teste", "Em teste"
        ATIVA = "ativa", "Ativa"
        INADIMPLENTE = "inadimplente", "Inadimplente"
        SUSPENSA = "suspensa", "Suspensa"
        PAUSADA = "pausada", "Pausada"
        CANCELADA = "cancelada", "Cancelada"

    class Ciclo(models.TextChoices):
        MENSAL = "mensal", "Mensal"
        ANUAL = "anual", "Anual"

    class EtapaImplantacao(models.TextChoices):
        """Funil da IMP-05 (sem Preços desde a T-522, migração 0017)."""

        CONTA = "conta", "Conta"
        MARCA = "marca", "Marca"
        FILIAL = "filial", "Filial"
        DADOS = "dados", "Dados"
        PRIMEIRA_LOCACAO = "primeira_locacao", "1ª locação"
        CONCLUIDA = "concluida", "Concluída"

    # Coluna "Saída" da tabela de estados ("Plataforma e assinatura") e as transições do
    # contrato (`assinatura.md`; a em teste com forma e sem pagar vira inadimplente em D+1). Pausar
    # e cancelar (`cancelamento.md`, T-195): a pausa começa na `ativa` (ou na `inadimplente` pela
    # diferença do upgrade) e volta `inadimplente` se a diferença ainda estiver atrasada. A
    # `cancelada` volta a `ativa` só pela equipe, nos 90 dias (`reativar_empresa`, T-365).
    # Suspender pela equipe (PLT-17, T-525 leva 2): a `ativa` também vai a `suspensa` (uso
    # indevido), e a `suspensa` reativada com o teste ainda correndo volta a `em_teste`.
    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        "em_teste": {"ativa", "inadimplente", "suspensa", "cancelada"},
        "ativa": {"inadimplente", "suspensa", "pausada", "cancelada"},
        "inadimplente": {"ativa", "suspensa", "pausada", "cancelada"},
        "suspensa": {"em_teste", "ativa", "cancelada"},
        "pausada": {"ativa", "inadimplente", "cancelada"},
        "cancelada": {"ativa"},
    }
    REGRA_TRANSICAO = "transicao_empresa"
    CATEGORIA_AUDITORIA = Categoria.CONFIGURACOES

    razao_social = models.CharField(max_length=150, blank=True, default="")
    nome_exibicao = models.CharField(max_length=80, validators=[validar_nome_sem_quebra])
    cidade = models.CharField(max_length=80, blank=True, default="")
    uf = models.CharField(max_length=2, blank=True, default="")
    responsavel_nome = models.CharField(max_length=150, blank=True, default="")
    responsavel_email = models.EmailField(blank=True, default="")
    responsavel_telefone = models.CharField(max_length=13, blank=True, default="")
    # Faturas, boleto, régua e NFS-e da assinatura (PLT-02, PLT-15). Nasce = responsavel_email.
    email_cobranca = models.EmailField(blank=True, default="")
    # Endereço da nota da assinatura (PLT-15): copiado uma vez da matriz
    # (`copiar_endereco_da_matriz`), depois independente da filial. Vazios até lá; não voltam.
    endereco_cep = models.CharField(max_length=8, blank=True, default="")
    endereco_logradouro = models.CharField(max_length=150, blank=True, default="")
    endereco_numero = models.CharField(max_length=20, blank=True, default="")
    endereco_complemento = models.CharField(max_length=80, blank=True, default="")
    endereco_bairro = models.CharField(max_length=80, blank=True, default="")
    endereco_cidade = models.CharField(max_length=80, blank=True, default="")
    endereco_uf = models.CharField(max_length=2, blank=True, default="")
    # Só dígitos. Nulo só na linha do public e nas empresas de teste da fundação. Único só entre
    # as empresas não apagadas (B-02 da T-230, `PLT-16`): quem foi apagado pode comprar de novo.
    cnpj = models.CharField(max_length=14, null=True, blank=True)  # noqa: DJ001 (nulo = sem CNPJ)
    subdominio = models.CharField(max_length=63, unique=True, null=True, blank=True)
    plano = models.ForeignKey(
        Plano, on_delete=models.PROTECT, null=True, blank=True, related_name="empresas"
    )
    ciclo = models.CharField(max_length=10, choices=Ciclo.choices, default=Ciclo.MENSAL)
    preco_contratado_centavos = CentavosField(default=0)  # PLT-05
    plano_proximo = models.ForeignKey(
        Plano, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # Mudança de ciclo pela equipe, na próxima fatura (PLT-04).
    ciclo_proximo = models.CharField(max_length=10, choices=Ciclo.choices, blank=True, default="")
    # O preço do plano agendado (downgrade ou ciclo), fotografado na confirmação (PLT-05, ADR
    # 0047): a fatura da virada sai por ele, e a virada o copia para `preco_contratado_centavos`.
    # Nulo junto com `plano_proximo` (CheckConstraint abaixo).
    preco_proximo_centavos = CentavosField(null=True, blank=True)
    # PLT-01: dia de `teste_fim + 1`. Em mês sem esse dia, vence no último (`calendario`).
    dia_vencimento = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(31)]
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.EM_TESTE)
    teste_inicio = models.DateField(null=True, blank=True)
    teste_fim = models.DateField(null=True, blank=True)
    # Pausa marcada (PLT-06): agendada enquanto `ativa`, em andamento quando `pausada`.
    pausa_inicio = models.DateField(null=True, blank=True)
    pausada_ate = models.DateField(null=True, blank=True)
    # Cancelamento (PLT-06, AUD-08; `cancelamento.md`). Marcado = `acesso_ate` preenchido e
    # `status` diferente de `cancelada`.
    cancelamento_pedido_em = models.DateTimeField(null=True, blank=True)
    motivo_cancelamento = models.CharField(
        max_length=20, choices=MotivoCancelamento.choices, blank=True, default=""
    )
    acesso_ate = models.DateField(null=True, blank=True)
    cancelada_em = models.DateTimeField(null=True, blank=True)
    apagar_em = models.DateField(null=True, blank=True)
    aviso_apagamento_enviado_em = models.DateTimeField(null=True, blank=True)
    apagada_em = models.DateTimeField(null=True, blank=True)  # fim do apagamento (ADR 0025)
    suporte_bloqueado = models.BooleanField(default=False)  # PLT-07
    # O aceite do responsável para o WhatsApp da régua e do Cobrar (PLT-02, PLT-19, T-387; T-525
    # leva 2). Vem do `PedidoCompra`; o apagamento (AUD-08) volta a `False`.
    aceita_whatsapp = models.BooleanField(default=False)
    # Por que e desde quando está `suspensa` (PLT-17, T-525 leva 2). Vazios fora da `suspensa`:
    # toda entrada grava os dois e toda saída os limpa (`services.transicionar_empresa`).
    suspensao_motivo = models.CharField(
        max_length=20, choices=MotivoSuspensao.choices, blank=True, default=""
    )
    suspensa_em = models.DateTimeField(null=True, blank=True)
    etapa_implantacao = models.CharField(
        max_length=20, choices=EtapaImplantacao.choices, default=EtapaImplantacao.CONTA
    )
    etapa_implantacao_desde = models.DateTimeField(null=True, blank=True)
    # Por onde a empresa nasceu (`compra.md`): o Django Admin grava `admin`, a compra `compra`.
    origem = models.CharField(max_length=10, choices=Origem.choices, default=Origem.ADMIN)
    # A empresa apagada com o mesmo CNPJ, na compra de quem já foi cliente (`PLT-16`).
    empresa_anterior = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # Versão dos Termos de uso e do Acordo de tratamento de dados aceita na compra (`compra.md`).
    aceite_termos_versao = models.CharField(max_length=20, blank=True, default="")
    aceite_termos_em = models.DateTimeField(null=True, blank=True)

    # ADR 0040, item 3: campo técnico, não status de negócio. Nulo = reserva sem schema pronto,
    # invisível em todo lugar (`EmpresaQuerySet.prontas`). Gravado só por `services.criar_empresa`
    # no passo 3, depois das concessões finais.
    schema_pronto_em = models.DateTimeField(null=True, blank=True, editable=False)

    objects = EmpresaQuerySet.as_manager()  # type: ignore[misc,assignment]

    auto_create_schema = True
    auto_drop_schema = False

    def save(self, *args: Any, **kwargs: Any) -> None:
        # O `TenantMixin` recria o schema que falta de uma empresa já existente. O da `cancelada`
        # é apagado no 90º dia (AUD-08, ADR 0025) e não pode voltar no `save` seguinte.
        if self.status == self.Status.CANCELADA:
            self.auto_create_schema = False
        # Fora da criação (fixtures de teste, que criam o schema pelo `TenantMixin`): o schema
        # nasce aqui mesmo, então já está pronto. `criar_empresa` desliga o `auto_create_schema`.
        if self._state.adding and self.auto_create_schema and self.schema_pronto_em is None:
            self.schema_pronto_em = relogio.agora()
        super().save(*args, **kwargs)

    # O responsável é funcionário da locadora (o administrador): vai inteiro, como o
    # nome e o e-mail do `Usuario` (ADR 0014, item 3), no schema da empresa. No public, que fica
    # 5 anos e o apagamento não alcança, os dados que o apagamento limpa vão como
    # `{"alterado": true}` (AUD-08, T-236; `auditoria.md`, "Dados da empresa no `public`").
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {
        "inteiro": [
            "nome_exibicao",
            "responsavel_nome",
            "responsavel_email",
            "responsavel_telefone",
            "email_cobranca",
            *CAMPOS_ENDERECO_DA_NOTA,
        ],
        "omitir_no_public": list(DADOS_APAGADOS_DA_EMPRESA),
    }

    class Meta:
        verbose_name = "empresa"
        indexes = [
            models.Index(fields=["status"], name="empresa_status_idx"),
            models.Index(
                fields=["etapa_implantacao", "etapa_implantacao_desde"], name="empresa_etapa_idx"
            ),
            # Para achar as apagadas com o mesmo CNPJ (`PLT-16`).
            models.Index(fields=["cnpj"], name="empresa_cnpj_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["cnpj"],
                condition=models.Q(apagada_em__isnull=True),
                name="empresa_cnpj_unico_nao_apagada",
            ),
            # ADR 0047, M-2 da Segurança (#836): o agendamento e o preço dele andam juntos.
            models.CheckConstraint(
                condition=(
                    models.Q(plano_proximo__isnull=True, preco_proximo_centavos__isnull=True)
                    | models.Q(plano_proximo__isnull=False, preco_proximo_centavos__isnull=False)
                ),
                name="empresa_preco_proximo_com_plano_proximo",
            ),
        ]

    def __str__(self) -> str:
        return self.nome_exibicao

    @property
    def primeira_cobranca(self) -> date | None:
        """PLT-01: a 1ª fatura vence no dia seguinte ao fim do teste."""
        return self.teste_fim + timedelta(days=1) if self.teste_fim else None

    @property
    def endereco(self) -> dict[str, str | None] | None:
        """O endereço da nota no formato do endereço da filial (complemento vazio = `None`);
        `None` antes do passo 6."""
        if not self.endereco_cep:
            return None
        return {campo: getattr(self, f"endereco_{campo}") or None for campo in CAMPOS_DO_ENDERECO}


class Dominio(DomainMixin):
    class Meta:
        verbose_name = "domínio"

    def __str__(self) -> str:
        return str(self.domain)


class UsoEmpresa(ModeloBase):
    """Resumo no public do uso de cada empresa (PLT-03, IMP-05).

    Mantido por `plataforma.services.atualizar_uso` e corrigido pela tarefa noturna
    `plataforma_recalcular_uso`. A lista da plataforma lê daqui, sem entrar em cada schema.
    """

    empresa = models.OneToOneField(Empresa, on_delete=models.PROTECT, related_name="uso")
    veiculos = models.PositiveIntegerField(default=0)
    filiais = models.PositiveIntegerField(default=0)
    usuarios = models.PositiveIntegerField(default=0)
    locacoes_total = models.PositiveIntegerField(default=0)
    ultimo_acesso_em = models.DateTimeField(null=True, blank=True)
    # {passo: "AAAA-MM-DD"}
    passos_implantacao = models.JSONField(default=dict, blank=True)
    # {item: "AAAA-MM"}: mês em que o aviso de 90% já saiu (uma vez por item e por mês).
    aviso_90_enviado = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "uso da empresa"
        verbose_name_plural = "uso das empresas"

    def __str__(self) -> str:
        return f"Uso da empresa {self.empresa_id}"


# --- Acesso de suporte (PLT-07; ADR 0013, item 2) ---


class PermissaoSuporte(models.TextChoices):
    VER = "ver", "Só ver"
    VER_EDITAR = "ver_editar", "Ver e editar"


class StatusAcessoSuporte(models.TextChoices):
    ATIVO = "ativo", "Ativo"
    ENCERRADO = "encerrado", "Encerrado"  # o prazo acabou ou o suporte saiu
    REVOGADO = "revogado", "Revogado"  # o administrador da empresa bloqueou ou revogou


DURACOES_DO_SUPORTE = (15, 30, 60)  # minutos (PLT-07)


class AcessoSuporte(MaquinaDeEstados, ModeloBase):
    """Entrada da equipe da plataforma numa empresa, com motivo, prazo e permissão (PLT-07).

    O token de suporte leva o `id`; a autenticação confere esta linha a cada requisição.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="acessos_suporte"
    )
    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, related_name="acessos_suporte")
    motivo = models.TextField()
    permissao = models.CharField(max_length=10, choices=PermissaoSuporte.choices)
    inicio = models.DateTimeField()
    fim = models.DateTimeField()
    encerrado_em = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=StatusAcessoSuporte.choices, default=StatusAcessoSuporte.ATIVO
    )
    # Link de entrada de uso único (PLT-07; ADR 0013, adendo de 06 dez 2026): só o hash do
    # código; a troca grava quando entrou e o `jti` do token que saiu dela. Nulos nos acessos de
    # antes do adendo.
    codigo_entrada_hash = models.CharField(max_length=64, null=True, blank=True)  # noqa: DJ001
    entrada_usada_em = models.DateTimeField(null=True, blank=True)
    token_jti = models.CharField(max_length=64, null=True, blank=True)  # noqa: DJ001

    # O hash do código e o `jti` nunca vão para a auditoria (ADR 0013, adendo, item 4).
    FORA_DO_RETRATO: ClassVar[tuple[str, ...]] = ("codigo_entrada_hash", "token_jti")
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {
        "omitir": ["codigo_entrada_hash", "token_jti"]
    }

    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        "ativo": {"encerrado", "revogado"},
        "encerrado": set(),
        "revogado": set(),
    }
    REGRA_TRANSICAO = "transicao_acesso_suporte"
    CATEGORIA_AUDITORIA = Categoria.SUPORTE

    class Meta:
        verbose_name = "acesso de suporte"
        verbose_name_plural = "acessos de suporte"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(fim__gt=models.F("inicio")), name="acesso_suporte_fim_depois"
            ),
            models.UniqueConstraint(
                fields=["codigo_entrada_hash"],
                condition=models.Q(codigo_entrada_hash__isnull=False),
                name="acesso_suporte_codigo_unico",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "fim"], name="acesso_suporte_status_fim"),
            models.Index(fields=["empresa", "-inicio"], name="acesso_suporte_empresa"),
        ]

    def __str__(self) -> str:
        return f"Acesso de suporte {self.pk}"


class StatusContaPagamento(models.TextChoices):
    PENDENTE = "pendente", "Pendente"
    APROVADA = "aprovada", "Aprovada"
    RECUSADA = "recusada", "Recusada"


class ContaPagamento(MaquinaDeEstados, ModeloComCifra, ModeloBase):
    """A subconta da empresa no parceiro de pagamentos (ADR 0007, `FIL-04`). O webhook chega no
    `public`, acha a empresa pelo hash do token e só então entra no schema dela (S-14).

    A chave da API da subconta (T-029) fica cifrada com a chave dos segredos (ADR 0014, S-05) e só
    é decifrada dentro de `integracoes/pagamentos`, por `integracoes.pagamentos.referencia`."""

    empresa = models.OneToOneField(
        Empresa, on_delete=models.PROTECT, related_name="conta_pagamento"
    )
    provedor = models.CharField(max_length=10, default="asaas")
    conta_externa_id = models.CharField(max_length=60, unique=True)
    carteira_id = models.CharField(max_length=60, blank=True, default="")
    chave_api_cifrada = CampoCifrado(tipo=cripto.SEGREDOS)
    webhook_token_hash = models.CharField(max_length=64, unique=True)
    status = models.CharField(
        max_length=10, choices=StatusContaPagamento.choices, default=StatusContaPagamento.PENDENTE
    )

    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        StatusContaPagamento.PENDENTE: {
            StatusContaPagamento.APROVADA,
            StatusContaPagamento.RECUSADA,
        },
        StatusContaPagamento.APROVADA: set(),
        StatusContaPagamento.RECUSADA: set(),
    }
    REGRA_TRANSICAO = "FIN-04"
    CATEGORIA_AUDITORIA = Categoria.CONFIGURACOES
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {
        "omitir": ["webhook_token_hash", "chave_api_cifrada"]
    }

    if TYPE_CHECKING:  # criados por CampoCifrado.contribute_to_class

        def chave_api_cifrada_claro(self) -> str: ...

        def definir_chave_api_cifrada(self, valor: str | None) -> None: ...

    class Meta:
        verbose_name = "conta de pagamento"
        verbose_name_plural = "contas de pagamento"

    def empresa_id_da_cifra(self) -> int:
        # No public: a cifra amarra a chave à empresa da subconta, não à da conexão.
        return int(self.empresa_id)

    def __str__(self) -> str:
        return f"{self.provedor} {self.conta_externa_id}"


# --- Faturas da assinatura (PLT-01, PLT-02, PLT-13, PLT-14, PLT-15; T-184) ---


class TipoFatura(models.TextChoices):
    MENSALIDADE = "mensalidade", "Mensalidade"
    DIFERENCA_PLANO = "diferenca_plano", "Diferença de plano"  # upgrade no meio do período


class StatusFatura(models.TextChoices):
    ABERTA = "aberta", "Aberta"
    PAGA = "paga", "Paga"
    ATRASADA = "atrasada", "Atrasada"
    CANCELADA = "cancelada", "Cancelada"


class FormaPagaFatura(models.TextChoices):
    """Como a fatura foi paga."""

    PIX = "pix", "Pix"
    BOLETO = "boleto", "Boleto"
    CARTAO = "cartao", "Cartão"


class SituacaoNota(models.TextChoices):
    PROCESSANDO = "processando", "Processando"
    EMITIDA = "emitida", "Emitida"
    ERRO = "erro", "Erro"


class MotivoCancelamentoFatura(models.TextChoices):
    CANCELAMENTO_ASSINATURA = "cancelamento_assinatura", "Cancelamento da assinatura"
    PAUSA = "pausa", "Pausa"


PREFIXO_FATURA = "FAT"
CAMPOS_DA_COBRANCA = (
    "cobranca_pix_copia_e_cola",
    "cobranca_linha_digitavel",
    "cobranca_boleto_url",
    "cobranca_url_pagina",
    "recibo_url",
)
TENTATIVAS_DO_CARTAO = 2  # PLT-02: a cobrança no vencimento e uma tentativa a mais


class FaturaAssinatura(MaquinaDeEstados, ModeloBase):
    """Cobrança do Giro à empresa, no public. Nasce só por `plataforma.services`; a baixa vem só
    do webhook da conta principal, que consulta o parceiro antes (PLT-14). Paga não se edita.

    `codigo` (`FAT-0001`) é sequencial por empresa (sequência `FAT-<empresa_id>` no public)."""

    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, related_name="faturas")
    numero = models.PositiveIntegerField(editable=False)
    codigo = models.CharField(max_length=20, editable=False)
    tipo = models.CharField(max_length=20, choices=TipoFatura.choices)
    competencia = models.DateField()  # dia 1 do mês do início do período
    periodo_inicio = models.DateField()
    periodo_fim = models.DateField()
    plano = models.ForeignKey(Plano, on_delete=models.PROTECT, related_name="+")
    # O ciclo cobrado: a descrição do anual é outra (PLT-14).
    ciclo = models.CharField(max_length=10, choices=Empresa.Ciclo.choices)
    valor_centavos = CentavosField()
    vencimento = models.DateField()
    status = models.CharField(
        max_length=10, choices=StatusFatura.choices, default=StatusFatura.ABERTA
    )
    forma = models.CharField(max_length=10, choices=FormaPagaFatura.choices, blank=True, default="")
    cobranca_emitida_em = models.DateTimeField(null=True, blank=True)
    pago_em = models.DateTimeField(null=True, blank=True)
    cobranca_externa_id = models.CharField(max_length=60, unique=True, null=True, blank=True)
    # PLT-18: a cobrança que a extensão do teste mandou cancelar no parceiro. Até o cancelamento
    # ser confirmado (`plataforma_reemitir_fatura`), um pagamento dela ainda dá baixa na fatura.
    cobranca_anterior_id = models.CharField(max_length=60, null=True, blank=True)  # noqa: DJ001
    # A cobrança viva no parceiro, para o "Pagar" e o detalhe (T-185): uma por fatura.
    cobranca_tipo = models.CharField(
        max_length=12, blank=True, default=""
    )  # pix, boleto, cartao_link
    cobranca_pix_copia_e_cola = models.TextField(blank=True, default="")
    cobranca_linha_digitavel = models.CharField(max_length=60, blank=True, default="")
    cobranca_boleto_url = models.CharField(max_length=500, blank=True, default="")
    cobranca_url_pagina = models.CharField(max_length=500, blank=True, default="")
    # Comprovante do parceiro, gravado na baixa (PLT-14). O Giro não gera PDF de recibo no MVP.
    recibo_url = models.CharField(max_length=500, blank=True, default="")
    tentativas_cartao = models.PositiveSmallIntegerField(
        default=0, validators=[MaxValueValidator(TENTATIVAS_DO_CARTAO)]
    )
    cartao_recusado_em = models.DateTimeField(null=True, blank=True)
    # NFS-e da assinatura (PLT-15; a emissão é da T-197).
    nota_situacao = models.CharField(
        max_length=12, choices=SituacaoNota.choices, blank=True, default=""
    )
    nota_numero = models.CharField(max_length=30, blank=True, default="")
    nota_externa_id = models.CharField(max_length=60, blank=True, default="")
    nota_url = models.URLField(max_length=500, blank=True, default="")
    nota_pedida_em = models.DateTimeField(null=True, blank=True)
    # Tomador como foi na nota, ou na baixa sem nota (PLT-14, T-236): gravado uma vez por
    # `services.gravar_tomador` e imutável depois.
    tomador_razao_social = models.CharField(max_length=150, blank=True, default="")
    tomador_cnpj = models.CharField(max_length=14, blank=True, default="")
    tomador_endereco = models.JSONField(null=True, blank=True)
    tomador_gravado_em = models.DateTimeField(null=True, blank=True)
    # Só na fatura `atrasada` de empresa apagada, até a baixa (AUD-08, T-195).
    email_cobranca = models.EmailField(blank=True, default="")
    # Cancelar e pausar (PLT-06, T-195).
    motivo_cancelamento = models.CharField(
        max_length=30, choices=MotivoCancelamentoFatura.choices, blank=True, default=""
    )
    cancelada_em = models.DateTimeField(null=True, blank=True)
    substituida_por = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        StatusFatura.ABERTA: {StatusFatura.PAGA, StatusFatura.ATRASADA, StatusFatura.CANCELADA},
        StatusFatura.ATRASADA: {StatusFatura.PAGA, StatusFatura.CANCELADA},
        StatusFatura.PAGA: set(),
        StatusFatura.CANCELADA: set(),
    }
    REGRA_TRANSICAO = "PLT-14"
    CATEGORIA_AUDITORIA = Categoria.FINANCEIRO
    # O tomador e o e-mail podem identificar uma pessoa (MEI, T-230): os eventos da fatura, no
    # public, não levam os valores (assinatura.md, "Tomador da fatura").
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {
        "inteiro": ["codigo"],
        # Os dados para pagar e o recibo só saem na resposta ao administrador (T-189, item 8).
        "omitir": [
            "tomador_razao_social",
            "tomador_cnpj",
            "tomador_endereco",
            "email_cobranca",
            *CAMPOS_DA_COBRANCA,
        ],
    }

    class Meta:
        verbose_name = "fatura da assinatura"
        verbose_name_plural = "faturas da assinatura"
        ordering = ["-vencimento", "-numero"]
        constraints = [
            models.UniqueConstraint(fields=["empresa", "numero"], name="fatura_numero_unico"),
            models.UniqueConstraint(fields=["empresa", "codigo"], name="fatura_codigo_unico"),
            # Uma mensalidade viva por período (PLT-01); a cancelada abre espaço para outra.
            models.UniqueConstraint(
                fields=["empresa", "competencia"],
                condition=models.Q(tipo="mensalidade") & ~models.Q(status="cancelada"),
                name="fatura_mensalidade_unica",
            ),
            models.CheckConstraint(
                condition=models.Q(tentativas_cartao__lte=TENTATIVAS_DO_CARTAO),
                name="fatura_tentativas_cartao",
            ),
            models.CheckConstraint(
                condition=models.Q(periodo_fim__gte=models.F("periodo_inicio")),
                name="fatura_periodo",
            ),
        ]
        indexes = [models.Index(fields=["status", "vencimento"], name="fatura_status_vencimento")]

    def __str__(self) -> str:
        return f"{self.codigo} · empresa {self.empresa_id}"

    @property
    def descricao(self) -> str:
        """ "Plano Profissional · 22 out a 21 nov" (PLT-14)."""
        from .calendario import descricao_da_fatura

        return descricao_da_fatura(
            self.tipo, self.plano.nome, self.ciclo, self.periodo_inicio, self.periodo_fim
        )

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self._state.adding and not self.codigo:
            from comum.codigos import formatar_codigo, proximo_numero

            # O número sai na mesma transação da fatura, no public: rollback devolve o número.
            with transaction.atomic():
                self.numero = proximo_numero(f"{PREFIXO_FATURA}-{self.empresa_id}")
                self.codigo = formatar_codigo(PREFIXO_FATURA, self.numero)
                super().save(*args, **kwargs)
            return
        super().save(*args, **kwargs)


class FormaAssinatura(models.TextChoices):
    CARTAO = "cartao", "Cartão de crédito"
    PIX_AUTOMATICO = "pix_automatico", "Pix automático"
    BOLETO = "boleto", "Boleto"


class StatusFormaPagamento(models.TextChoices):
    PENDENTE = "pendente", "Pendente"  # Pix aguardando autorização, cartão ainda não guardado
    ATIVA = "ativa", "Ativa"
    RECUSADA = "recusada", "Recusada"


class FormaPagamentoAssinatura(MaquinaDeEstados, ModeloComCifra, ModeloBase):
    """Forma de pagamento da assinatura e o pagador da empresa na conta principal (PLT-13).

    O número do cartão nunca passa pelo Giro (ADR 0023): fica só o token do parceiro, cifrado com
    a chave dos segredos e decifrado só em `integracoes/pagamentos`, mais a bandeira e o final. O
    token nunca sai na API, na auditoria nem no log."""

    empresa = models.OneToOneField(
        Empresa, on_delete=models.PROTECT, related_name="forma_pagamento"
    )
    forma = models.CharField(max_length=20, choices=FormaAssinatura.choices, blank=True, default="")
    status = models.CharField(
        max_length=10, choices=StatusFormaPagamento.choices, default=StatusFormaPagamento.PENDENTE
    )
    cliente_externo_id = models.CharField(max_length=60, blank=True, default="")
    autorizacao_externa_id = models.CharField(max_length=60, blank=True, default="")
    cartao_token_cifrado = CampoCifrado(tipo=cripto.SEGREDOS)
    cartao_bandeira = models.CharField(max_length=20, blank=True, default="")
    cartao_final = models.CharField(max_length=4, blank=True, default="")

    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        StatusFormaPagamento.PENDENTE: {StatusFormaPagamento.ATIVA, StatusFormaPagamento.RECUSADA},
        StatusFormaPagamento.ATIVA: {StatusFormaPagamento.PENDENTE, StatusFormaPagamento.RECUSADA},
        StatusFormaPagamento.RECUSADA: {StatusFormaPagamento.PENDENTE, StatusFormaPagamento.ATIVA},
    }
    REGRA_TRANSICAO = "PLT-13"
    CATEGORIA_AUDITORIA = Categoria.FINANCEIRO
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {
        "omitir": ["cartao_token_cifrado", "cliente_externo_id", "autorizacao_externa_id"]
    }

    if TYPE_CHECKING:  # criados por CampoCifrado.contribute_to_class

        def cartao_token_cifrado_claro(self) -> str: ...

        def definir_cartao_token_cifrado(self, valor: str | None) -> None: ...

    class Meta:
        verbose_name = "forma de pagamento da assinatura"
        verbose_name_plural = "formas de pagamento da assinatura"

    def empresa_id_da_cifra(self) -> int:
        # No public: a cifra amarra o token à empresa dona dele, não à da conexão.
        return int(self.empresa_id)

    def __str__(self) -> str:
        return f"Forma de pagamento da empresa {self.empresa_id}"


# --- Compra pública (`docs/api/compra.md`, T-435) ---


class StatusPedidoCompra(models.TextChoices):
    AGUARDANDO_CONFIRMACAO = "aguardando_confirmacao", "Aguardando confirmação"
    CONFIRMADO = "confirmado", "Confirmado"
    CRIANDO = "criando", "Criando"
    PRONTO = "pronto", "Pronto"
    FALHOU = "falhou", "Falhou"
    EXPIRADO = "expirado", "Expirado"


class SituacaoCnpj(models.TextChoices):
    """`situacao_do_cnpj` (PLT-16): as quatro respostas da checagem."""

    NOVA = "nova", "Nova"
    JA_FOI_CLIENTE = "ja_foi_cliente", "Já foi cliente"
    EM_USO = "em_uso", "Em uso"
    FATURA_EM_ATRASO = "fatura_em_atraso", "Fatura em atraso"


# Dados pessoais do pedido não confirmado: apagados 7 dias depois de `expirado` (`compra.md`).
DADOS_PESSOAIS_DO_PEDIDO = (
    "administrador_nome",
    "administrador_email",
    "administrador_celular",
    "cnpj",
    "razao_social",
    "nome_exibicao",
    "cidade",
    "uf",
    "subdominio",
)


class PedidoCompra(MaquinaDeEstados, ModeloBase):
    """O pedido da compra pública, no public (`compra.md`). A empresa só nasce depois do código
    de 6 dígitos (D-430-01), por `plataforma.compra.executar_pedido_compra`. O código nunca é
    gravado (só o hash Argon2), nem o IP em claro (HMAC)."""

    chave = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    status = models.CharField(
        max_length=25,
        choices=StatusPedidoCompra.choices,
        default=StatusPedidoCompra.AGUARDANDO_CONFIRMACAO,
    )
    plano = models.ForeignKey(Plano, on_delete=models.PROTECT, related_name="+")
    ciclo = models.CharField(max_length=10, choices=Empresa.Ciclo.choices)
    # O preço do plano no ciclo, lido uma vez na criação do pedido (PLT-05, ADR 0047): a empresa
    # nasce com ele. Nulo nos pedidos de antes da T-525 (planos), que usam o preço de tabela.
    preco_centavos = CentavosField(null=True, blank=True)
    forma_pagamento = models.CharField(
        max_length=20, choices=FormaAssinatura.choices, blank=True, default=""
    )
    administrador_nome = models.CharField(max_length=150, blank=True, default="")
    administrador_email = models.EmailField(blank=True, default="")
    administrador_celular = models.CharField(max_length=13, blank=True, default="")
    aceita_whatsapp = models.BooleanField(default=False)
    cnpj = models.CharField(max_length=14, blank=True, default="")
    razao_social = models.CharField(max_length=150, blank=True, default="")
    nome_exibicao = models.CharField(max_length=80, blank=True, default="")
    cidade = models.CharField(max_length=80, blank=True, default="")
    uf = models.CharField(max_length=2, blank=True, default="")
    subdominio = models.CharField(max_length=63, blank=True, default="")
    situacao_cnpj = models.CharField(
        max_length=20, choices=SituacaoCnpj.choices, blank=True, default=""
    )
    codigo_hash = models.CharField(max_length=200, blank=True, default="")
    codigo_expira_em = models.DateTimeField(null=True, blank=True)
    codigo_enviado_em = models.DateTimeField(null=True, blank=True)
    tentativas_codigo = models.PositiveSmallIntegerField(default=0)
    reenvios = models.PositiveSmallIntegerField(default=0)
    aceite_termos_versao = models.CharField(max_length=20, blank=True, default="")
    aceite_termos_em = models.DateTimeField(null=True, blank=True)
    ip_hash = models.CharField(max_length=64, blank=True, default="")
    empresa = models.ForeignKey(
        Empresa, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    andamento = models.JSONField(default=dict, blank=True)
    mensagem_falha = models.CharField(max_length=200, blank=True, default="")
    pronto_em = models.DateTimeField(null=True, blank=True)
    # D-430-06: o link do convite sai uma vez só, na primeira leitura depois do `pronto`.
    acesso_entregue_em = models.DateTimeField(null=True, blank=True)
    expira_em = models.DateTimeField()
    dados_apagados_em = models.DateTimeField(null=True, blank=True)
    # ADR 0040, item 6: o Django Admin também cria pelo pedido (`origem=admin`), com o usuário
    # da equipe (staff, 2 etapas) que pediu; a tarefa confere de novo no banco (item 10).
    origem = models.CharField(max_length=10, choices=Origem.choices, default=Origem.COMPRA)
    solicitado_por_id = models.BigIntegerField(null=True, blank=True)
    # A sessão do Admin passou pelas 2 etapas quando pediu (gravado na hora, conferido na tarefa).
    solicitado_verificado_em = models.DateTimeField(null=True, blank=True)
    # O momento do pedido pelo `comum.relogio`, o mesmo do `auth_time` (T-525 leva 2): o
    # `criado_em` (`auto_now_add`) é o relógio real e, com `GIRO_DATA_REFERENCIA`, não se compara.
    solicitado_em = models.DateTimeField(null=True, blank=True)

    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        StatusPedidoCompra.AGUARDANDO_CONFIRMACAO: {
            StatusPedidoCompra.CONFIRMADO,
            StatusPedidoCompra.EXPIRADO,
        },
        # `confirmado` parado = acima do teto diário, à espera da equipe (D-430-08).
        StatusPedidoCompra.CONFIRMADO: {StatusPedidoCompra.CRIANDO, StatusPedidoCompra.FALHOU},
        StatusPedidoCompra.CRIANDO: {StatusPedidoCompra.PRONTO, StatusPedidoCompra.FALHOU},
        StatusPedidoCompra.PRONTO: set(),
        StatusPedidoCompra.FALHOU: set(),
        StatusPedidoCompra.EXPIRADO: set(),
    }
    REGRA_TRANSICAO = "PLT-16"
    CATEGORIA_AUDITORIA = Categoria.CONFIGURACOES
    # Sem dados pessoais nem segredos na auditoria (`compra.md`): só chave, plano, ciclo,
    # situação e a empresa.
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {
        # A chave identifica o pedido no evento (`compra.md`); não abre nada sem o código.
        "inteiro": ["chave"],
        "omitir": [
            *DADOS_PESSOAIS_DO_PEDIDO,
            "codigo_hash",
            "ip_hash",
            "aceita_whatsapp",
            "andamento",
            "mensagem_falha",
        ],
    }

    class Meta:
        verbose_name = "pedido de compra"
        verbose_name_plural = "pedidos de compra"
        indexes = [
            models.Index(fields=["status", "expira_em"], name="pedido_compra_status_idx"),
            models.Index(fields=["administrador_email", "cnpj"], name="pedido_compra_email_idx"),
        ]

    def __str__(self) -> str:
        return f"Pedido de compra {self.chave}"


class FotoMensalPlataforma(ModeloBase):
    """ "Início do mês" da `PLT-10` (ADR 0046, item 4): pagantes e receita do dia em que a foto foi
    tirada, pela mesma função da Visão geral. Uma por mês, nunca reescrita; `tirada_em` mostra o
    atraso quando a tarefa não rodou no dia 1."""

    mes = models.DateField(unique=True)  # dia 1
    empresas_pagantes = models.PositiveIntegerField()
    receita_recorrente_centavos = CentavosField()
    tirada_em = models.DateTimeField()

    class Meta:
        verbose_name = "foto mensal da plataforma"
        ordering = ["-mes"]

    def __str__(self) -> str:
        return f"Foto de {self.mes:%m/%Y}"


class GrupoAvisoEquipe(models.TextChoices):
    """Os 10 avisos do sino do painel (PLT-23), na ordem da tabela. Os de chave aparecem em
    "Avisos para mim" (PLT-22); os urgentes chegam sempre."""

    EMPRESA_NOVA = "empresa_nova", "Empresa nova"
    COMPRA_ESPERA = "compra_espera", "Compra que espera a equipe"
    TESTE_ACABANDO = "teste_acabando", "Teste acabando sem forma de pagamento"
    FATURA_ATRASADA = "fatura_atrasada", "Fatura atrasada"
    CARTAO_RECUSADO = "cartao_recusado", "Cartão recusado"
    LIGAR_PARA_EMPRESA = "ligar_para_empresa", "Ligar para a empresa"
    EMPRESA_SUSPENSA = "empresa_suspensa", "Empresa suspensa"
    CANCELAMENTO_MARCADO = "cancelamento_marcado", "Cancelamento marcado"
    ACESSO_BLOQUEADO = "acesso_bloqueado", "Acesso da equipe bloqueado"
    SUPORTE_BLOQUEADO = "suporte_bloqueado", "Suporte bloqueado pela empresa"


class AvisoEquipe(ModeloBase):
    """Um aviso do sino do painel (PLT-23), no `public`. Nunca entra no sistema de uma locadora,
    e os avisos da locadora (`notificacoes.Notificacao`, no schema dela) nunca entram aqui."""

    destinatario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="avisos_da_equipe"
    )
    tipo = models.CharField(max_length=30, choices=GrupoAvisoEquipe.choices)
    titulo = models.CharField(max_length=200)  # a linha de baixo; o nome do tipo é da tela
    link = models.CharField(max_length=200, blank=True, default="")
    urgente = models.BooleanField(default=False)
    # Idempotência: o mesmo aviso, com a mesma chave, chega uma vez só a cada pessoa.
    chave = models.CharField(max_length=80, blank=True, default="")
    lida_em = models.DateTimeField(null=True, blank=True)

    # "chave" aqui é a de idempotência (ex.: fatura_atrasada:12), não segredo.
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"inteiro": ["chave"]}

    class Meta:
        verbose_name = "aviso da equipe"
        verbose_name_plural = "avisos da equipe"
        ordering = ["-criado_em", "-id"]
        indexes = [
            models.Index(fields=["destinatario", "lida_em"], name="aviso_equipe_nao_lidos"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["destinatario", "chave"],
                condition=~models.Q(chave=""),
                name="aviso_equipe_um_por_chave",
            )
        ]

    def __str__(self) -> str:
        return f"{self.tipo} · {self.destinatario_id}"


class PreferenciaAvisoEquipe(models.Model):
    """A chave de um aviso de uma pessoa da equipe (PLT-22, "Avisos para mim"). Só existe a
    linha do aviso que a pessoa mudou; sem linha, o aviso está ligado. Preferência pessoal, sem
    auditoria (como o tema)."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="preferencias_de_aviso_da_equipe",
    )
    grupo = models.CharField(max_length=30, choices=GrupoAvisoEquipe.choices)
    ligado = models.BooleanField()

    class Meta:
        verbose_name = "preferência de aviso da equipe"
        verbose_name_plural = "preferências de aviso da equipe"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "grupo"], name="preferencia_aviso_equipe_unica"
            )
        ]

    def __str__(self) -> str:
        return f"{self.usuario_id} · {self.grupo} · {self.ligado}"


# --- Demandas do Giro (PLT-24 a PLT-28, T-543) ---


class StatusVersao(models.TextChoices):
    PLANEJADA = "planejada", "Planejada"
    EM_DESENVOLVIMENTO = "em_desenvolvimento", "Em desenvolvimento"
    LANCADA = "lancada", "Lançada"
    CANCELADA = "cancelada", "Cancelada"


class VersaoDoApp(MaquinaDeEstados, ModeloBase):
    """Versão do app que a equipe está construindo, como `0.5.1` (PLT-26). Uma em desenvolvimento
    por vez; a que não vai sair fica `cancelada` e libera o número."""

    numero = models.CharField(max_length=20)
    objetivo = models.CharField(max_length=200, blank=True, default="")
    previsao = models.DateField(null=True, blank=True)
    lancada_em = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=StatusVersao.choices, default=StatusVersao.PLANEJADA
    )
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )

    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"inteiro": ["numero"]}
    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        "planejada": {"em_desenvolvimento", "cancelada"},
        "em_desenvolvimento": {"lancada"},
        "lancada": set(),
        "cancelada": set(),
    }
    REGRA_TRANSICAO = "PLT-26"
    CATEGORIA_AUDITORIA = Categoria.OPERACAO

    class Meta:
        verbose_name = "versão do app"
        verbose_name_plural = "versões do app"
        constraints = [
            models.UniqueConstraint(
                fields=["numero"],
                condition=~models.Q(status="cancelada"),
                name="versao_app_numero_unico",
            ),
            models.UniqueConstraint(
                fields=["status"],
                condition=models.Q(status="em_desenvolvimento"),
                name="versao_app_uma_em_desenvolvimento",
            ),
        ]

    def __str__(self) -> str:
        return self.numero

    @property
    def codigo(self) -> str:
        """`v0.5.1`: o que a auditoria mostra como código do objeto."""
        return f"v{self.numero}"

    @property
    def ordem(self) -> tuple[int, ...]:
        """`0.10.0` vem depois de `0.9.3`."""
        return tuple(int(p) for p in self.numero.split("."))


class ConfiguracaoDasDemandas(ModeloComCifra, ModeloBase):
    """A ligação das demandas com o GitHub (PLT-28), editada na tela de configuração. Uma linha só.
    Sem ela, valem as variáveis `GIRO_GITHUB_*` do ambiente. O token fica cifrado com a chave dos
    segredos (ADR 0014) e nunca volta para a tela."""

    repositorio = models.CharField(max_length=140, blank=True, default="")
    branch_base = models.CharField(max_length=100, default="develop")
    branch_entrega = models.CharField(max_length=100, default="main")
    token_cifrado = CampoCifrado(tipo=cripto.SEGREDOS)

    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"omitir": ["token_cifrado"]}

    if TYPE_CHECKING:  # criados por CampoCifrado.contribute_to_class

        def token_cifrado_claro(self) -> str: ...

        def definir_token_cifrado(self, valor: str | None) -> None: ...

    class Meta:
        verbose_name = "configuração das demandas"
        verbose_name_plural = "configuração das demandas"

    def empresa_id_da_cifra(self) -> int:
        # No public e da equipe da plataforma: não é de empresa nenhuma.
        return 0

    def __str__(self) -> str:
        return self.repositorio or "GitHub desligado"


class TipoDemanda(models.TextChoices):
    MELHORIA = "melhoria", "Melhoria"
    AJUSTE = "ajuste", "Ajuste"
    CORRECAO = "correcao", "Correção"
    NOVA_FUNCAO = "nova_funcao", "Nova função"


class PrioridadeDemanda(models.TextChoices):
    BAIXA = "baixa", "Baixa"
    MEDIA = "media", "Média"
    ALTA = "alta", "Alta"
    URGENTE = "urgente", "Urgente"


class StatusDemanda(models.TextChoices):
    IDEIAS = "ideias", "Ideias"
    PRIORIZADO = "priorizado", "Priorizado"
    EM_ANDAMENTO = "em_andamento", "Em andamento"
    EM_REVISAO = "em_revisao", "Em revisão"
    ENTREGUE = "entregue", "Entregue"
    CANCELADA = "cancelada", "Cancelada"


class AreaDemanda(models.TextChoices):
    VEICULOS_IMPORTACAO = "veiculos_importacao", "Veículos · importação"
    LOCACOES = "locacoes", "Locações"
    FINANCEIRO = "financeiro", "Financeiro"
    PAINEL_PLATAFORMA = "painel_plataforma", "Painel da plataforma"
    SITE_ONBOARDING = "site_onboarding", "Site e onboarding"


class EstadoPr(models.TextChoices):
    RASCUNHO = "rascunho", "Rascunho"
    ABERTO = "aberto", "Aberto"
    MESCLADO = "mesclado", "Mesclado"
    FECHADO = "fechado", "Fechado"


COLUNAS_DAS_DEMANDAS = ("ideias", "priorizado", "em_andamento", "em_revisao", "entregue")


class Demanda(MaquinaDeEstados, ModeloComCodigo, ModeloBase):
    """Uma demanda do produto (PLT-24, PLT-25). Sem versão, fica no backlog. Os campos `git_*` e
    `pr_*` são escritos só pela sincronização com o GitHub (PLT-28)."""

    PREFIXO_CODIGO = "DEM"

    titulo = models.CharField(max_length=150)
    detalhes = models.TextField(blank=True, default="")
    tipo = models.CharField(max_length=12, choices=TipoDemanda.choices, default="melhoria")
    prioridade = models.CharField(max_length=10, choices=PrioridadeDemanda.choices, default="media")
    status = models.CharField(
        max_length=15, choices=StatusDemanda.choices, default=StatusDemanda.IDEIAS
    )
    area = models.CharField(max_length=25, choices=AreaDemanda.choices, blank=True, default="")
    # Origem: interna (sem empresa) ou pedida por uma empresa cliente.
    empresa = models.ForeignKey(
        Empresa, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    prazo = models.DateField(null=True, blank=True)
    pontos = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    # Critérios de aceite: [{"texto": "...", "feito": false}], na ordem da tela.
    criterios = models.JSONField(default=list, blank=True)
    versao = models.ForeignKey(
        VersaoDoApp,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="demandas",
    )
    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    entregue_em = models.DateTimeField(null=True, blank=True)
    # PLT-28: o que a sincronização achou no GitHub.
    git_branch = models.CharField(max_length=250, blank=True, default="")
    git_branch_sha = models.CharField(max_length=40, blank=True, default="")
    pr_numero = models.PositiveIntegerField(null=True, blank=True)
    pr_titulo = models.CharField(max_length=250, blank=True, default="")
    pr_estado = models.CharField(max_length=10, choices=EstadoPr.choices, blank=True, default="")
    pr_base = models.CharField(max_length=250, blank=True, default="")
    pr_atualizado_em = models.DateTimeField(null=True, blank=True)
    pr_merge_sha = models.CharField(max_length=40, blank=True, default="")

    # PLT-25: entre as cinco colunas o quadro é livre; cancelada sai de qualquer uma e volta
    # para Ideias.
    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        **{c: (set(COLUNAS_DAS_DEMANDAS) - {c}) | {"cancelada"} for c in COLUNAS_DAS_DEMANDAS},
        "cancelada": {"ideias"},
    }
    REGRA_TRANSICAO = "PLT-25"
    CATEGORIA_AUDITORIA = Categoria.OPERACAO

    class Meta:
        verbose_name = "demanda"
        verbose_name_plural = "demandas"
        indexes = [models.Index(fields=["versao", "status"], name="demanda_versao_status")]

    def __str__(self) -> str:
        return f"{self.codigo} {self.titulo}"


class ComentarioDaDemanda(ModeloBase):
    """Comentário da equipe numa demanda (PLT-24). Não se edita nem se apaga."""

    demanda = models.ForeignKey(Demanda, on_delete=models.PROTECT, related_name="comentarios")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    texto = models.TextField()

    class Meta:
        verbose_name = "comentário da demanda"
        verbose_name_plural = "comentários da demanda"

    def __str__(self) -> str:
        return f"{self.demanda_id} · {self.autor_id}"


class ImagemDaDemanda(ModeloAtivavel, ModeloBase):
    """Imagem de referência da demanda (PLT-24): print de tela, foto do problema. Vai reprocessada,
    sem EXIF nem GPS, para o armazenamento privado (ADR 0009, AUD-05) e só se vê por link
    assinado. Tirar da demanda desativa; o arquivo fica guardado."""

    demanda = models.ForeignKey(Demanda, on_delete=models.PROTECT, related_name="imagens")
    arquivo = models.FileField(
        storage=arquivos.armazenamento_privado,
        upload_to=arquivos.caminho_privado,
        max_length=300,
        null=True,
        blank=True,
    )
    # O nome como veio do aparelho (`erro-importacao.png`), só para mostrar.
    nome = models.CharField(max_length=120)
    tamanho = models.PositiveIntegerField(default=0)
    enviada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )

    # `nome` é o do arquivo (`erro-importacao.png`), não de pessoa.
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"inteiro": ["nome"]}

    class Meta:
        verbose_name = "imagem da demanda"
        verbose_name_plural = "imagens da demanda"
        indexes = [models.Index(fields=["demanda", "ativo"], name="imagem_demanda_ativa")]

    def __str__(self) -> str:
        return f"{self.demanda_id} · {self.nome}"


class CommitDaDemanda(models.Model):
    """Commit do GitHub ligado a uma demanda pela branch ou pelo PR (PLT-28). Cópia do que o
    GitHub mostra: autor e mensagem como estão lá."""

    demanda = models.ForeignKey(Demanda, on_delete=models.PROTECT, related_name="commits")
    sha = models.CharField(max_length=40)
    mensagem = models.CharField(max_length=300)
    autor_nome = models.CharField(max_length=150, blank=True, default="")
    autor_login = models.CharField(max_length=100, blank=True, default="")
    data = models.DateTimeField()
    url = models.URLField(max_length=300)
    branch = models.CharField(max_length=250, blank=True, default="")

    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"inteiro": ["autor_nome"]}

    class Meta:
        verbose_name = "commit da demanda"
        verbose_name_plural = "commits da demanda"
        constraints = [
            models.UniqueConstraint(fields=["demanda", "sha"], name="commit_demanda_unico")
        ]
        indexes = [models.Index(fields=["demanda", "-data"], name="commit_demanda_data")]

    def __str__(self) -> str:
        return f"{self.sha[:7]} {self.mensagem}"
