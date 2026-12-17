"""Configuração comum a todos os ambientes. Valores vêm das variáveis de `.env.example`."""

import os
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import environ
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()

# Valores de exemplo do .env.example: só valem em desenvolvimento. config.settings.prod os recusa.
CHAVE_DADOS_PESSOAIS_DE_EXEMPLO = "1:O6Era8PkgBlfbOR6Nt6IGvnBlEL9vRRNA3iXRdxDtkg="
CHAVE_SEGREDOS_DE_EXEMPLO = "1:b/jBUdVpQ6mwUQJnFhzjnMkTVZvziqLLZfoEWrBDhs0="
PEPPER_DE_EXEMPLO = "07128db7f37327bc0128ca29852fae5bf3b0f67c758ad430d12af360c0332089"


def env_literal(nome: str, padrao: str = "") -> str:
    """Valor cru da variável, sem a expansão de `$` do django-environ (T-475).

    O django-environ trata valor que começa com `$` como referência a outra variável e devolve
    vazio. Chaves do Asaas (`$aact_...`) e senhas geradas podem começar com `$`.
    """
    return os.environ.get(nome, padrao)


def env_preenchida(nome: str, padrao: str) -> str:
    """Valor da variável; ausente ou vazia (`NOME=` no .env) cai no padrão de desenvolvimento.

    `env(nome, default=...)` só usa o padrão quando a variável não existe, e o compose entrega
    `NOME=` do .env como string vazia (T-133). Produção confere a variável crua em prod.py.
    """
    return env_literal(nome).strip() or padrao


SECRET_KEY = env_literal("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise environ.ImproperlyConfigured("Set the DJANGO_SECRET_KEY environment variable")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[".localhost", "127.0.0.1", "backend"])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
# Sem CORS: frontend e API na mesma origem (ADR 0013, item 5). O proxy (Next em dev, proxy
# reverso em produção) repassa o Host original em X-Forwarded-Host; o django-tenants o usa.
# Só dev.py e prod.py ligam USE_X_FORWARDED_HOST (T-158): onde não há proxy que o sobrescreva,
# o cabeçalho vindo do cliente escolheria a empresa.
USE_X_FORWARDED_HOST = False

# Domínio: admin.<DOMINIO_BASE> é a plataforma; <subdominio>.<DOMINIO_BASE>, a empresa.
DOMINIO_BASE = env("DOMINIO_BASE", default="localhost")
SUBDOMINIO_PLATAFORMA = env("SUBDOMINIO_PLATAFORMA", default="admin")
# Esquema e porta dos links que o sistema manda ou copia (T-467, `comum.enderecos`). O padrão,
# https e sem porta, é o de homologação e produção; o desenvolvimento troca em `dev.py`.
GIRO_LINKS_ESQUEMA = env("GIRO_LINKS_ESQUEMA", default="https")
GIRO_LINKS_PORTA = env("GIRO_LINKS_PORTA", default="")

# --- Multiempresa (ADR 0002, 0008, 0011) ---
# Apps nos dois schemas aparecem nas duas listas.
APPS_DOS_DOIS_SCHEMAS = [
    "comum",
    "apps.auditoria",
    "apps.contas",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    # Só o núcleo: o autenticador e os códigos de recuperação são do app contas (P-08).
    "django_otp",
    "rest_framework_simplejwt.token_blacklist",
]

SHARED_APPS = [
    "django_tenants",
    "apps.plataforma",
    *APPS_DOS_DOIS_SCHEMAS,
    # Admin só no public, com 2 etapas (ADR 0013, item 4).
    "django.contrib.admin",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
]

# Ordem da ADR 0011 (de cima para baixo).
TENANT_APPS = [
    *APPS_DOS_DOIS_SCHEMAS,
    "apps.empresas",
    "apps.filiais",
    "apps.notificacoes",
    "apps.clientes",
    "apps.veiculos",
    "apps.contratos",
    "apps.aprovacoes",
    "apps.financeiro",
    "apps.manutencao",
    "apps.locacoes",
    "apps.vistorias",
    "apps.movimentacoes",
    "apps.vendas",
    "apps.automacoes",
    "apps.relatorios",
    "apps.importacao",
]

INSTALLED_APPS = list(SHARED_APPS) + [app for app in TENANT_APPS if app not in SHARED_APPS]

TENANT_MODEL = "plataforma.Empresa"
TENANT_DOMAIN_MODEL = "plataforma.Dominio"
PUBLIC_SCHEMA_NAME = "public"
PUBLIC_SCHEMA_URLCONF = "config.urls_publico"
ROOT_URLCONF = "config.urls"
# Host sem domínio cadastrado responde 404 (não cai no public): SHOW_PUBLIC_IF_NO_TENANT_FOUND
# fica desligado (padrão do django-tenants), e prod.py o fixa em False. Os domínios da
# plataforma são criados pela migração plataforma.0002.

DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["ENGINE"] = "django_tenants.postgresql_backend"
# ADR 0040: o alias `migracao` migra pela mesma regra do roteador do django-tenants.
DATABASE_ROUTERS = [
    "apps.plataforma.roteador.RoteadorDeSchemas",
    "django_tenants.routers.TenantSyncRouter",
]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
# ADR 0016 e 0025: o papel dono dos schemas (`giro_migracao`), para o `DROP SCHEMA` do apagamento
# (AUD-08). Vazio no desenvolvimento e nos testes, com um papel só: usa a `DATABASE_URL`.
DATABASE_URL_MIGRACAO = env.str("DATABASE_URL_MIGRACAO", default="")
# ADR 0040, item 1: o alias `migracao` (giro_migracao) para o `CREATE SCHEMA` e o
# `migrate_schemas` da empresa nova. Só existe onde a credencial chega (o worker-banco e o
# `migrar`); sem ela, `plataforma.banco` usa a conexão `default`.
if DATABASE_URL_MIGRACAO:
    DATABASES["migracao"] = env.db_url_config(DATABASE_URL_MIGRACAO)
    DATABASES["migracao"]["ENGINE"] = "django_tenants.postgresql_backend"

MIDDLEWARE = [
    # ADR 0040, item 7: o `TenantMainMiddleware` do django-tenants, só entre as empresas prontas.
    "apps.plataforma.middleware.EmpresaProntaMiddleware",
    # T-199, B-03: os cabeçalhos de segurança valem também para o 403 `empresa_cancelada`.
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "comum.middleware.EmpresaCanceladaMiddleware",  # AUD-08: a cancelada não entra
    "comum.middleware.RecursosDoPedidoMiddleware",  # PLT-12: o plano lido uma vez por pedido
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "comum.middleware.AtorDaRequisicaoMiddleware",
    "comum.ambiente.DataSimuladaMiddleware",  # só age com GIRO_DATA_REFERENCIA (ADR 0021)
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# --- Usuários (ADR 0008) ---
AUTH_USER_MODEL = "contas.Usuario"
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
# 2 etapas (ADR 0013): `contas.Autenticador` e `contas.CodigoRecuperacao`, com o bloqueio do
# Giro (PLT-08, USR-06), sem o atraso progressivo do django-otp.
# Senha (tela Acesso-Senha): textos prontos em `apps/contas/senhas.py`.
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "apps.contas.senhas.TamanhoMinimo"},
    {"NAME": "apps.contas.senhas.LetrasENumeros"},
    {"NAME": "apps.contas.senhas.DiferenteDoEmailEDaEmpresa"},
    {"NAME": "apps.contas.senhas.SenhaComum"},
]

# --- Idioma e fuso: UTC no banco, exibição em America/Sao_Paulo ---
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# B-03 da T-328 (ADR 0026, item 8): o upload até o teto da borda (3 MB, T-258) fica na memória,
# nunca num arquivo temporário do contêiner. Teto de memória: workers × threads × 3 MB.
FILE_UPLOAD_MAX_MEMORY_SIZE = 3 * 1024 * 1024

# --- API ---
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["comum.autenticacao.JWTDaEmpresa"],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
        "comum.permissoes.ModuloDoPlano",  # PLT-12: antes de perfil e filial (ADR 0024)
        "comum.permissoes.EmpresaOperando",
        "comum.permissoes.EscopoDeFilial",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "comum.erros.tratar_excecao",
    "DEFAULT_PAGINATION_CLASS": "comum.paginacao.PaginacaoPorCursor",
    # O DateTimeField devolve o datetime cru; quem formata é o renderizador (ADR 0020).
    "DATETIME_FORMAT": None,
    "DEFAULT_RENDERER_CLASSES": [
        "comum.renderizacao.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
    # Só as rotas públicas de acesso usam (comum.limites; P-03 da T-057).
    "DEFAULT_THROTTLE_RATES": {
        "entrar_ip_minuto": "10/min",
        "entrar_ip_hora": "50/hour",
        "entrar_email_minuto": "10/min",
        "entrar_email_hora": "50/hour",
        "acesso_ip": "30/min",
        "cep_usuario": "30/min",
        "checar_empresa_usuario": "30/min",
        # Marca e logo, públicas; prévia e escrita, por usuário (docs/api/empresas.md).
        "marca_ip": "120/min",
        "marca_simular_usuario": "120/min",
        "marca_salvar_usuario": "30/hour",
        # Foto de perfil (USR-15, T-538): 10 envios por hora por pessoa.
        "foto_perfil_usuario": "10/hour",
        # Sino e "Avisos para mim" do painel (PLT-23, T-539): por pessoa. A tela lê 1 vez por
        # minuto; o resto é abrir a lista, ler e mudar a chave.
        "avisos_equipe_usuario": "60/min",
        # Link de assinatura de contrato (S-15).
        "assinatura_ip": "10/min",
        "assinatura_token": "20/min",
        # Rota de ambiente, pública (ADR 0021).
        "ambiente_ip": "120/min",
        # Webhook do parceiro de pagamentos (S-14).
        "webhook_ip": "120/min",
        # Copiar link do convite (USR-01, T-249).
        "link_convite_convidado": "5/hour",
        "link_convite_administrador": "20/hour",
        # Copiar link para assinar e link do recibo; página pública do recibo (T-411).
        "link_contrato_contrato": "5/hour",
        "link_contrato_usuario": "20/hour",
        "link_recibo_devolucao": "5/hour",
        "link_recibo_usuario": "20/hour",
        "recibo_publico_ip": "10/min",
        "recibo_publico_token": "20/min",
        # Copiar link da proposta e a consulta pública dela (VEN-15, T-502 fase 1c).
        "link_proposta_venda": "5/hour",
        "link_proposta_usuario": "20/hour",
        "proposta_publica_ip": "10/min",
        "proposta_publica_token": "20/min",
        # PDF e link de vários do mostruário (VEN-21, revisão da Segurança da T-418).
        "pdf_mostruario_usuario": "10/min",
        "selecao_vitrine_usuario": "60/hour",
        # Site público da vitrine (T-483, ADR 0045, item 9).
        "vitrine_pagina_ip": "120/min",
        "vitrine_cabecalho_ip": "120/min",
        "vitrine_foto_ip": "600/min",
        "vitrine_contato_ip_hora": "5/hour",
        "vitrine_contato_ip_dia": "20/day",
        "vitrine_contato_whatsapp_dia": "3/day",
        "vitrine_contato_empresa_hora": "100/hour",
        # Leitura do CRLV-e e da CNH-e em PDF, somadas (ADR 0026, item 6).
        "leitura_documento_usuario": "30/hour",
        "leitura_documento_empresa": "200/hour",
        # Conectar os recebimentos pelo parceiro (B-02 da T-384).
        "recebimentos_empresa": "10/hour",
        # Compra pública, sem login (docs/api/compra.md, "Proteção da rota pública").
        "compra_cnpj_ip": "20/hour",
        "compra_subdominio_ip": "60/hour",
        "compra_pedido_ip_hora": "5/hour",
        "compra_pedido_ip_dia": "20/day",
        "compra_pedido_email_dia": "3/day",
        "compra_pedido_cnpj_dia": "3/day",
        "compra_confirmar_ip": "30/hour",
        "compra_reenviar_ip": "10/hour",
    },
}

# Data de referência do relógio (ADR 0021): só `dev.py` lê GIRO_DATA_REFERENCIA.
GIRO_DATA_REFERENCIA: date | None = None

# /api/schema/ e /api/docs/ (config/urls.py e urls_publico.py). Fechados em produção (S-17).
EXPOR_DOCUMENTACAO_DA_API = env.bool("GIRO_EXPOR_DOCUMENTACAO_DA_API", default=True)

SPECTACULAR_SETTINGS = {
    "TITLE": "API do Giro",
    "DESCRIPTION": "Contrato da API do Giro. Gerado pelo backend (make api-schema).",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "ENUM_NAME_OVERRIDES": {
        "EtapaEnum": ["configurar_2fa"],  # nome que o login da plataforma já publicava
        # Demandas do Giro (T-543, PLT-24 a PLT-28).
        "TipoDeDemandaEnum": "apps.plataforma.models.TipoDemanda",
        "PrioridadeDeDemandaEnum": "apps.plataforma.models.PrioridadeDemanda",
        "StatusDeDemandaEnum": "apps.plataforma.models.StatusDemanda",
        "AreaDeDemandaEnum": "apps.plataforma.models.AreaDemanda",
        "EstadoDoPrEnum": "apps.plataforma.models.EstadoPr",
        "StatusDeVersaoEnum": "apps.plataforma.models.StatusVersao",
        # VEI-08 (T-247): o combustível do veículo; o da vistoria é o nível do tanque (VIS-03).
        "CombustivelVeiculoEnum": "apps.veiculos.models.Combustivel",
        "EspecieVeiculoEnum": "apps.veiculos.models.Especie",  # VEI-09 (T-421)
        "NivelDoTanqueEnum": "apps.vistorias.models.Combustivel",
        "NivelDeAprovacaoEnum": "apps.contas.api.acesso.NIVEL_DE_APROVACAO",
        "TipoSessaoEnum": "apps.contas.models.TipoSessao",
        # T-539: os avisos do painel (PLT-23) com nome próprio; os da locadora e o
        # `obrigatorio_por` mantêm o nome que já publicavam (T-538).
        "GrupoEnum": "apps.notificacoes.models.GrupoAviso",
        "GrupoAvisoEquipeEnum": "apps.plataforma.models.GrupoAvisoEquipe",
        "ObrigatorioPorEnum": ["perfil", "empresa"],
        "ObrigatorioPorDaEquipeEnum": ["plataforma"],
        "PermissaoExtraEnum": "apps.contas.models.PermissaoExtra",
        "PermissaoSuporteEnum": "apps.plataforma.models.PermissaoSuporte",
        # A fatura no detalhe da empresa e na Cobrança (T-525 leva 2): o nome que já publicava.
        "FaturaRecenteStatusEnum": ["aberta", "paga", "atrasada", "cancelada"],
        "CanalDaCobrancaEnum": ["email", "whatsapp"],  # o Cobrar da PLT-19 (T-525 leva 2)
        # Assinatura (T-185): o ciclo da empresa e o tipo da mudança de plano, um nome só.
        "CicloEnum": [("mensal", "Mensal"), ("anual", "Anual")],
        "MudancaDePlanoEnum": ["upgrade", "downgrade"],
        # O andamento da compra e o do painel (T-525 leva 2): o nome que a compra já publicava.
        "AndamentoDoPedidoStatusEnum": [
            "aguardando_confirmacao",
            "confirmado",
            "criando",
            "pronto",
            "falhou",
        ],
        "StatusFaturaAssinaturaEnum": "apps.plataforma.models.StatusFatura",
        "FormaPagaFaturaEnum": "apps.plataforma.models.FormaPagaFatura",
        "FormaAssinaturaEnum": "apps.plataforma.models.FormaAssinatura",
        "MeioDePagarEnum": ["cartao", "pix", "boleto"],
        "TipoLinhaDaFaturaEnum": ["fatura", "teste"],
        "StatusVeiculoEnum": "apps.veiculos.models.StatusVeiculo",
        "MovimentacaoStatusEnum": "apps.movimentacoes.models.StatusMovimentacao",  # T-320
        "OrigemEnum": "apps.filiais.models.FeriadoFilial.Origem",  # o nome que já saía (T-420)
        "OrigemVendaEnum": "apps.vendas.models.OrigemVenda",  # VEN-11 (T-420)
        "OrigemImportacaoEnum": "apps.importacao.models.OrigemImportacao",  # IMP-15 (T-542)
        "StatusVendaEnum": "apps.vendas.models.StatusVenda",  # T-420
        # T-502: os nomes que já saíam, sem colidir com os campos novos da venda.
        "AcaoEnum": [("baixar", "Baixar"), ("ignorar", "Ignorar")],
        "PedidoStatusEnum": "apps.aprovacoes.models.PedidoAprovacao.Status",
        "AcaoVendaEnum": ["interessado", "enviar", "pedir_aprovacao"],
        "FormaVendaEnum": "apps.vendas.models.FormaVenda",
        "FotoPosicaoEnum": "apps.vistorias.models.PosicaoFoto",  # T-320: o nome que já saía
        "PosicaoDaChegadaEnum": "apps.movimentacoes.models.PosicaoFoto",  # T-320
        "TipoDocumentoEnum": "apps.veiculos.models.TipoDocumento",
        "TipoDocumentoClienteEnum": "apps.clientes.models.TipoDocumentoCliente",
        "StatusClienteEnum": "apps.clientes.models.StatusCliente",
        "TipoClienteEnum": "apps.clientes.models.TipoCliente",
        "StatusContratoEnum": "apps.contratos.models.StatusContrato",
        "StatusModeloContratoEnum": ["publicado", "rascunho"],
        # O do cancelamento (LOC-12), sem dinheiro, e o do acerto (DEV-02), com dinheiro pelo caixa.
        "FormaDevolucaoEnum": [("pix", "Pix"), ("estorno_cartao", "Estorno no cartão")],
        "FormaDevolucaoAcertoEnum": "apps.vistorias.models.FormaDevolucao",
        # LOC-16 (T-420): o tipo da locação e a periodicidade do plano de compra; o nome
        # `PeriodicidadeEnum` continua o da locação, que o frontend já usa.
        "PeriodicidadeEnum": "apps.locacoes.models.Periodicidade",
        "PeriodicidadeCompraEnum": "apps.locacoes.models.PlanoCompra.PeriodicidadeCompra",
        "TipoLocacaoEnum": "apps.locacoes.models.TipoLocacao",
        # Preços por veículo (T-494, ADR 0041): o tipo do plano. A periodicidade da compra do
        # veículo tem os mesmos valores da locação desde a T-495 (`quinzenal`): `PeriodicidadeEnum`.
        "TipoPlanoVeiculoEnum": "apps.veiculos.models.TipoPlano",
        "PeriodoPlanoEnum": "apps.veiculos.models.PeriodoPlano",
        "ComoPagaEnum": "apps.veiculos.models.ComoPaga",
        "FormaAceitaEnum": "apps.veiculos.models.FormaAceita",
        "ModoParcelaEnum": "apps.veiculos.models.ModoParcela",
        # Nomes que veículos já publicava, antes de clientes ter outro `motivo` e `situacao`.
        "MotivoEnum": ["perda_total", "roubo", "sucata", "outro"],
        "SituacaoEnum": ["em_dia", "vence_em_breve", "vencido"],
        # Cancelar e pausar a assinatura (T-195, cancelamento.md).
        "MotivoCancelamentoEnum": "apps.plataforma.models.MotivoCancelamento",
        "SituacaoDaPausaEnum": ["agendada", "em_andamento"],
        # Painel (T-129).
        "TipoVeiculoEnum": "apps.veiculos.models.TipoVeiculo",
        "TipoValorEnum": ["numero", "centavos", "pct"],
        "TipoParaHojeEnum": ["reembolso", "despesa"],
        "StatusConviteEnum": ["aceito", "pendente"],
        # Importação (T-027).
        "TipoImportacaoEnum": "apps.importacao.models.TipoImportacao",
        "StatusImportacaoEnum": "apps.importacao.models.StatusImportacao",
        "StatusLinhaImportacaoEnum": "apps.importacao.models.StatusLinha",
        # Financeiro (T-017).
        "StatusContaReceberEnum": [
            "aberta",
            "vence_hoje",
            "atrasada",
            "paga",
            "cancelada",
            "renegociada",
        ],
        "StatusCaixaEnum": ["aberto", "aguardando_aprovacao", "fechado", "fechado_sem_conferencia"],
        "StatusDespesaEnum": "apps.financeiro.models.StatusDespesa",
        "StatusReembolsoEnum": "apps.financeiro.models.StatusReembolso",
        "CategoriaDespesaEnum": "apps.financeiro.models.CategoriaDespesa",
        "CategoriaEnum": "apps.clientes.models.CategoriaCnh",  # nome que clientes já publicava
        "FormaDespesaEnum": "apps.financeiro.models.FormaDespesa",
        "TipoMovimentoEnum": "apps.financeiro.models.TipoMovimento",
        "TipoLancamentoEnum": ["multa", "avaria", "outro"],
        "TipoCobrancaPedidaEnum": ["pix", "boleto"],
        "FormaRecebimentoEnum": ["dinheiro", "cartao_debito", "cartao_credito"],
        "OrigemDoLancamentoEnum": ["locacao", "venda", "devolucao"],
        # Auditoria e exportação (T-018), sem renomear os enums que já existiam.
        "CategoriaAuditoriaEnum": "comum.auditoria.Categoria",
        "TipoAtorEnum": "comum.auditoria.TipoAtor",
        "ItemExportacaoEnum": "apps.auditoria.models.ItemExportacao",
        "FormatoExportacaoEnum": "apps.auditoria.models.FormatoExportacao",
        "StatusExportacaoEnum": "apps.auditoria.models.StatusExportacao",
    },
}

SIMPLE_JWT: dict[str, Any] = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=5),
    # Teto do refresh, acima da sessão mais longa: quem decide é a sessão (12 h ou 30 dias, USR-06).
    "REFRESH_TOKEN_LIFETIME": timedelta(days=31),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    # Chave própria dos tokens: vazar uma não compromete a outra. Em prod.py é obrigatória e
    # diferente de SECRET_KEY; em dev e testes cai em SECRET_KEY.
    "SIGNING_KEY": env_preenchida("JWT_SIGNING_KEY", SECRET_KEY),
}

# --- Celery (ADR 0012) ---
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://redis:6379/1")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="redis://redis:6379/2")
CELERY_TIMEZONE = "America/Sao_Paulo"
CELERY_ENABLE_UTC = True
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
# S-11: o resultado guardaria o retorno em texto no Redis; quem precisar liga na tarefa.
CELERY_TASK_IGNORE_RESULT = True
# ADR 0040 (antes ADR 0025, M-01 da T-355): as tarefas que precisam da DATABASE_URL_MIGRACAO têm
# fila própria, `banco`, lida só pelo worker-banco, o único que recebe a credencial (`-Q banco`). O
# worker comum lê só `celery`. No desenvolvimento, o único worker lê as duas (`-Q celery,banco`).
FILA_BANCO = "banco"
TAREFAS_DA_FILA_BANCO = (
    "aud_08_apagar_empresas",
    "plataforma_executar_pedido_compra",
    "plataforma.criar_empresa",
)
CELERY_TASK_ROUTES = {nome: {"queue": FILA_BANCO} for nome in TAREFAS_DA_FILA_BANCO}
CELERY_BEAT_SCHEDULE: dict[str, dict[str, object]] = {
    # Pedidos da compra pública vencidos e os dados pessoais deles, 7 dias depois (compra.md).
    "plataforma_expirar_pedidos_compra": {
        "task": "plataforma_expirar_pedidos_compra",
        "schedule": crontab(hour=4, minute=10),
    },
    # ADR 0040, item 3: empresa reservada sem schema pronto há mais de 1 hora vai ao Sentry.
    # PLT-28 (T-543): demandas do Giro com o GitHub. Sem repositório configurado, não faz nada.
    "plataforma_sincronizar_demandas_git": {
        "task": "plataforma_sincronizar_demandas_git",
        "schedule": crontab(minute="*/2"),
    },
    "plataforma_alarmar_reservas_presas": {
        "task": "plataforma_alarmar_reservas_presas",
        "schedule": crontab(hour=7, minute=40),
    },
    # Corrige o resumo de uso do plano (PLT-03) contando em cada schema.
    "plataforma_recalcular_uso_de_todas": {
        "task": "plataforma_recalcular_uso_de_todas",
        "schedule": crontab(hour=3, minute=30),
    },
    # Virada da assinatura (PLT-01, PLT-02, PLT-04): faturas atrasadas, plano agendado e estados.
    "plataforma_virar_estados": {
        "task": "plataforma_virar_estados",
        "schedule": crontab(hour=0, minute=5),
    },
    # Foto do início do mês da PLT-10 (ADR 0046, item 4): todo dia, cria a do mês se faltar.
    "plataforma_fotografar_mes": {
        "task": "plataforma_fotografar_mes",
        "schedule": crontab(hour=0, minute=10),
    },
    # Faturas da assinatura (PLT-02): geração 5 dias antes, emissão e cartão no vencimento.
    "plataforma_gerar_faturas": {
        "task": "plataforma_gerar_faturas",
        "schedule": crontab(hour=6, minute=0),
    },
    # AUT-13: régua da assinatura (PLT-02), às 09:00.
    "aut_13_regua_assinatura": {
        "task": "aut_13_regua_assinatura",
        "schedule": crontab(hour=9, minute=0),
    },
    # PLT-23 (T-539): "Teste acabando sem forma de pagamento" no sino da equipe, às 09:00.
    "plataforma_avisar_teste_acabando": {
        "task": "plataforma_avisar_teste_acabando",
        "schedule": crontab(hour=9, minute=0),
    },
    # AUD-08 (ADR 0025): aviso 7 dias antes do apagamento, às 09:00, e o apagamento no 90º dia
    # da empresa cancelada, às 03:30 (o worker precisa da DATABASE_URL_MIGRACAO).
    "aud_08_avisar_apagamento": {
        "task": "aud_08_avisar_apagamento",
        "schedule": crontab(hour=9, minute=0),
    },
    "aud_08_apagar_empresas": {
        "task": "aud_08_apagar_empresas",
        "schedule": crontab(hour=3, minute=30),
    },
    # AUT-15: encerra os acessos de suporte vencidos (PLT-07).
    # AUT-06: vencimento de documentos de veículos (VEI-03), às 07:00.
    "aut_06_vencimento_de_documentos": {
        "task": "aut_06_vencimento_de_documentos_de_todas",
        "schedule": crontab(hour=7, minute=0),
    },
    # AUT-18: veículo parado à venda (VEI-19), aviso aos gerentes da filial, às 07:00.
    "aut_18_veiculos_parados": {
        "task": "aut_18_veiculos_parados_de_todas",
        "schedule": crontab(hour=7, minute=0),
    },
    # VEI-12 (ADR 0041): o preço agendado do plano do veículo vira o vigente, às 00:05.
    "consolidar_precos_agendados": {
        "task": "consolidar_precos_agendados_de_todas",
        "schedule": crontab(hour=0, minute=5),
    },
    # AUT-01: lembrete de devolução ao cliente, às 08:00.
    "aut_01_lembrete_de_devolucao": {
        "task": "aut_01_lembrete_de_devolucao_de_todas",
        "schedule": crontab(hour=8, minute=0),
    },
    # AUT-02: marca a devolução atrasada (LOC-10, LOC-11), de hora em hora.
    "aut_02_marcar_devolucao_atrasada": {
        "task": "aut_02_marcar_devolucao_atrasada_de_todas",
        "schedule": crontab(minute=0),
    },
    # Rascunho de locação com 24 h sem uso vai para `cancelada` (seção "Locação" das regras).
    "locacoes_cancelar_rascunhos_sem_uso": {
        "task": "locacoes_cancelar_rascunhos_sem_uso_de_todas",
        "schedule": crontab(minute=15),
    },
    # AUT-17: locação não retirada até o 3º dia da data de início (LOC-12, ADR 0035).
    "aut_17_cancelar_nao_retiradas": {
        "task": "aut_17_cancelar_nao_retiradas_de_todas",
        "schedule": crontab(hour=0, minute=10),
    },
    "aut_17_avisar_nao_retiradas": {
        "task": "aut_17_avisar_nao_retiradas_de_todas",
        "schedule": crontab(hour=8, minute=0),
    },
    # LOC-17: contrato não assinado 7 dias depois da retirada à mão, tarefa para os gerentes.
    "loc_17_avisar_assinaturas_pendentes": {
        "task": "loc_17_avisar_assinaturas_pendentes_de_todas",
        "schedule": crontab(hour=8, minute=0),
    },
    # FIL-07 (B-3 da Segurança no #855): filial excluída com uso vai ao Sentry, às 03:30.
    "filiais_conferir_filiais_excluidas": {
        "task": "filiais.conferir_filiais_excluidas_de_todas",
        "schedule": crontab(hour=3, minute=30),
    },
    # LOC-08: aditivo sem assinatura em 7 dias vira tarefa para os gerentes da filial.
    "contratos_avisar_aditivos_sem_assinatura": {
        "task": "contratos_avisar_aditivos_sem_assinatura_de_todas",
        "schedule": crontab(hour=8, minute=0),
    },
    # AUT-19: proposta de venda sem resposta há 7 dias vira `perdida` (VEN-13), de madrugada.
    "aut_19_vencer_propostas": {
        "task": "aut_19_vencer_propostas_de_todas",
        "schedule": crontab(hour=2, minute=40),
    },
    # AUT-03: régua de cobrança (WhatsApp e atraso para o bloqueio, CLI-05), às 09:00.
    "aut_03_regua_de_cobranca": {
        "task": "aut_03_regua_de_cobranca_de_todas",
        "schedule": crontab(hour=9, minute=0),
    },
    # AUT-21: parcela atrasada no sino (USR-17), às 09:00, uma vez por parcela.
    "aut_21_parcelas_atrasadas": {
        "task": "aut_21_parcelas_atrasadas_de_todas",
        "schedule": crontab(hour=9, minute=0),
    },
    # AUT-20: resumo do dia por e-mail a quem ligou a chave em Meu perfil (USR-17), às 19:00.
    "aut_20_resumo_do_dia": {
        "task": "aut_20_resumo_do_dia_de_todas",
        "schedule": crontab(hour=19, minute=0),
    },
    # AUT-08: caixa não fechado fecha sozinho sem conferência (FIN-08), às 23:59.
    "aut_08_fechamento_automatico_do_caixa": {
        "task": "aut_08_fechamento_automatico_do_caixa_de_todas",
        "schedule": crontab(hour=23, minute=59),
    },
    # Planilhas e linhas da importação saem 30 dias depois do envio (docs/api/importacao.md).
    "importacao_limpar": {
        "task": "importacao_limpar_de_todas",
        "schedule": crontab(hour=4, minute=0),
    },
    # USR-12 (M-6 da Segurança no #859): trocas de e-mail encerradas há 30 dias saem.
    "contas_limpar_trocas_de_email": {
        "task": "contas_limpar_trocas_de_email_de_todas",
        "schedule": crontab(hour=4, minute=10),
    },
    "aut_15_encerrar_acessos_de_suporte_vencidos": {
        "task": "aut_15_encerrar_acessos_de_suporte_vencidos",
        "schedule": crontab(minute="*"),
    },
}

REDIS_URL = env("REDIS_URL", default="redis://redis:6379/0")

# Toda chave de cache leva o schema da empresa (S-11): nada é compartilhado entre empresas.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_FUNCTION": "django_tenants.cache.make_key",
        "REVERSE_KEY_FUNCTION": "django_tenants.cache.reverse_key",
    }
}

# --- IP do cliente atrás do proxy (ADR 0018, item 4; comum.rede) ---
# X-Forwarded-For só vale quando REMOTE_ADDR está numa destas redes (CIDR). Vazio: nunca.
GIRO_REDES_PROXY = env.list("GIRO_REDES_PROXY", default=[])
GIRO_PROXIES_CONFIAVEIS = env.int("GIRO_PROXIES_CONFIAVEIS", default=1)

# Base local de IP para cidade (ADR 0048, USR-14): caminho do .mmdb da DB-IP "IP to City Lite".
# Vazio ou arquivo ausente: o login funciona e a sessão nasce sem cidade. Nenhum IP sai do servidor.
GIRO_GEOIP_ARQUIVO = env.str("GIRO_GEOIP_ARQUIVO", default="")

# Piso de tempo de todo 201 do contato da vitrine (T-483; segurança, S4 de 01 dez 2026): o envio
# verdadeiro, o repetido e o do robô respondem no mesmo tempo. Em milissegundos; 0 desliga.
GIRO_VITRINE_PISO_DO_CONTATO_MS = env.int("GIRO_VITRINE_PISO_DO_CONTATO_MS", default=300)

# --- Cifra de dados pessoais e segredos (ADR 0014). Nenhuma delas é a SECRET_KEY. ---
# Chaves: "<id>:<base64 de 32 bytes>[,<id>:<chave>...]"; a de maior id cifra.
# Vazias (ou ausentes) caem nos valores de exemplo; em prod.py são obrigatórias e próprias.
GIRO_CHAVE_DADOS_PESSOAIS = env_preenchida(
    "GIRO_CHAVE_DADOS_PESSOAIS", CHAVE_DADOS_PESSOAIS_DE_EXEMPLO
)
GIRO_CHAVE_SEGREDOS = env_preenchida("GIRO_CHAVE_SEGREDOS", CHAVE_SEGREDOS_DE_EXEMPLO)
GIRO_PEPPER_HMAC = env_preenchida("GIRO_PEPPER_HMAC", PEPPER_DE_EXEMPLO)

# --- Integrações (backend/integracoes/) ---
# CEP: "falso" (CEPs do seed) em dev e testes; "viacep" em homologação e produção.
# Módulos (apps) já entregues: o menu do `eu` esconde os outros, para nunca levar a uma tela
# que não existe (USR-05, T-047). Cada entrega acrescenta o seu. `empresas` entrou em 05 dez 2026
# (decisão do dono, T-523): os cartões Empresa e marca (T-154), O que a empresa faz (T-259) e
# Regras de negócio (LOC-18) e o item "Empresa e marca" do menu. Fora por enquanto: `relatorios`
# (fase 2; o painel do início responde sem ele), `manutencao` e `conciliacao` (fase 2). `vendas`
# entrou com a lista da T-420 (VEN-11) e traz a Vitrine (T-418, VEN-20); propostas e comissões
# ficam em `vendas_balcao`, fora até terem tela (`contas/navegacao.py`).
GIRO_MODULOS_ATIVOS = env.list(
    "GIRO_MODULOS_ATIVOS",
    default=[
        "aprovacoes",
        "auditoria",
        "clientes",
        "configuracoes",
        "contas",
        "contratos",
        "empresas",
        "filiais",
        "financeiro",
        "locacoes",
        "movimentacoes",
        "plataforma",
        "veiculos",
        "vendas",
        "vistorias",
    ],
)
# Telas do painel da plataforma já entregues (T-525, `plataforma.md`, "Menu"): o `navegacao` do
# `eu` da plataforma só traz o item da tela que existe, como `GIRO_MODULOS_ATIVOS`. Cada leva
# acrescenta as suas; ao fim da leva 2: `visao_geral`, `empresas`, `cobranca`, `cancelamentos`,
# `auditoria`; na rodada de planos entra `planos`.
GIRO_TELAS_PLATAFORMA = env.list(
    "GIRO_TELAS_PLATAFORMA",
    default=[
        "visao_geral",
        "empresas",
        "cobranca",
        "cancelamentos",
        "planos",
        "auditoria",
        "demandas",  # T-543, PLT-24
    ],
)
# Demandas do Giro com o GitHub (PLT-28, T-543): só leitura. Repositório vazio desliga. Valem até
# alguém salvar a tela de configuração das demandas; o token daqui vale se a tela não tiver token.
GIRO_GITHUB_REPOSITORIO = env("GIRO_GITHUB_REPOSITORIO", default="")
GIRO_GITHUB_TOKEN = env("GIRO_GITHUB_TOKEN", default="")
GIRO_GITHUB_BRANCH_BASE = env("GIRO_GITHUB_BRANCH_BASE", default="develop")
GIRO_GITHUB_BRANCH_ENTREGA = env("GIRO_GITHUB_BRANCH_ENTREGA", default="main")
GIRO_PROVEDOR_GITHUB = env("GIRO_PROVEDOR_GITHUB", default="github")
GIRO_PROVEDOR_CEP = env("GIRO_PROVEDOR_CEP", default="falso")
# Consulta de CNPJ da compra pública (ADR 0039): "falso" em dev e testes, "brasilapi" fora.
GIRO_PROVEDOR_CNPJ = env("GIRO_PROVEDOR_CNPJ", default="falso")
# Teto diário de empresas criadas pela compra pública (D-430-08). Acima, a equipe libera.
GIRO_COMPRA_TETO_DIARIO = env.int("GIRO_COMPRA_TETO_DIARIO", default=50)
# Versão dos Termos de uso e do Acordo de tratamento de dados aceita na compra. Os textos ainda
# não existem (D-430-05, aberta): a compra não entra no ar sem eles.
GIRO_TERMOS_VERSAO = env("GIRO_TERMOS_VERSAO", default="rascunho")
# Para onde vão os avisos da compra pública à equipe Giro (teto do dia e falha).
GIRO_EMAIL_EQUIPE = env("GIRO_EMAIL_EQUIPE", default="equipe@giro.ceo")
# Arquivos privados (ADR 0009, AUD-05): "falso" (na memória) em dev e testes; "s3" com um bucket
# privado compatível com S3 em homologação e produção.
GIRO_ARMAZENAMENTO = env("GIRO_ARMAZENAMENTO", default="falso")
# Base das URLs assinadas do armazenamento "falso". Nos testes não resolve (.invalid); `dev.py`
# aponta para a rota de mesma origem de `comum/arquivos_dev.py`, que o navegador alcança e a CSP
# (`img-src 'self'`) permite (T-210).
GIRO_ARQUIVOS_FALSOS_BASE = "https://arquivos.invalid"
S3_BUCKET = env("S3_BUCKET", default="")
S3_ENDPOINT_URL = env("S3_ENDPOINT_URL", default="")
S3_REGIAO = env("S3_REGIAO", default="")
S3_CHAVE_DE_ACESSO = env_literal("S3_CHAVE_DE_ACESSO")
S3_CHAVE_SECRETA = env_literal("S3_CHAVE_SECRETA")
# WhatsApp: só o "falso" (mensagens na memória) até a integração real.
GIRO_PROVEDOR_WHATSAPP = env("GIRO_PROVEDOR_WHATSAPP", default="falso")
# ADR 0034 (11 nov 2026): desligada, nada vai ao cliente final nem ao convidado pelo WhatsApp;
# os avisos vão por e-mail. Só a régua da assinatura (AUT-13) usa o WhatsApp, sem olhar a chave.
GIRO_WHATSAPP_CLIENTE_FINAL = env.bool("GIRO_WHATSAPP_CLIENTE_FINAL", default=False)
# Pagamentos (Pix, boleto, webhook): "falso" (cobranças na memória) ou "asaas" (T-029). A chave
# da conta principal só abre subcontas; cada subconta tem a sua, cifrada no banco (S-05).
GIRO_PROVEDOR_PAGAMENTOS = env("GIRO_PROVEDOR_PAGAMENTOS", default="falso")
GIRO_ASAAS_URL = env("GIRO_ASAAS_URL", default="https://api-sandbox.asaas.com/v3")
GIRO_ASAAS_CHAVE_API = env_literal("GIRO_ASAAS_CHAVE_API")
# Vazio: https://admin.<DOMINIO_BASE>/api/webhooks/pagamentos/asaas/. No desenvolvimento com o
# sandbox, o endereço HTTPS de um túnel até a máquina.
GIRO_URL_WEBHOOK_PAGAMENTOS = env("GIRO_URL_WEBHOOK_PAGAMENTOS", default="")
# Conta principal (faturas da assinatura, T-184): o webhook dela tem token próprio, e aqui fica
# só o SHA-256 dele. Vazio: nenhum aviso é aceito como da conta principal.
GIRO_WEBHOOK_PRINCIPAL_TOKEN_HASH = env_literal("GIRO_WEBHOOK_PRINCIPAL_TOKEN_HASH")
# NFS-e da assinatura (PLT-15): desligada até o cadastro municipal do Giro (T-197).
GIRO_NFSE_ASSINATURA_ATIVA = env.bool("GIRO_NFSE_ASSINATURA_ATIVA", default=False)
# Link do recibo (T-411): desligado até a página pública `/recibo` existir no frontend (T-436).
# Desligado, `acoes.copiar_link_recibo` vem false, copiar responde 409 `recibo_publico_desligado`
# e a consulta pública responde 404.
GIRO_RECIBO_PUBLICO = env.bool("GIRO_RECIBO_PUBLICO", default=False)
# Link público da proposta de venda (VEN-15, T-502 fase 1c): desligado até a revisão da
# Segurança e a página `/proposta` no frontend. Desligado, copiar responde 409
# `proposta_publica_desligada` e a consulta pública responde 404.
GIRO_PROPOSTA_PUBLICA = env.bool("GIRO_PROPOSTA_PUBLICA", default=False)

# --- E-mail ---
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env_literal("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = env("EMAIL_FROM", default="Giro <nao-responda@giro.ceo>")

# --- Sentry (vazio desliga) ---
SENTRY_DSN_BACKEND = env_literal("SENTRY_DSN_BACKEND")
SENTRY_ENVIRONMENT = env("SENTRY_ENVIRONMENT", default="dev")
if SENTRY_DSN_BACKEND:
    import sentry_sdk

    from comum.sentry import opcoes_do_sentry

    # Sem variáveis locais, corpo de requisição nem token do webhook (T-270).
    sentry_sdk.init(**opcoes_do_sentry(SENTRY_DSN_BACKEND, SENTRY_ENVIRONMENT))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
