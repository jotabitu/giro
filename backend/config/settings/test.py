"""Testes: rodam dentro do container (make backend-check) contra o Postgres do Compose."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "chave-so-para-testes")
os.environ.setdefault("DATABASE_URL", "postgres://giro:giro-dev-trocar@db:5432/giro")
# Chaves fixas só para testes (32 bytes em base64), para não depender do .env.
os.environ.setdefault(
    "GIRO_CHAVE_DADOS_PESSOAIS", "1:" + "MTExMTExMTExMTExMTExMTExMTExMTExMTExMTExMTE="
)
os.environ.setdefault("GIRO_CHAVE_SEGREDOS", "1:" + "MjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjI=")
os.environ.setdefault("GIRO_PEPPER_HMAC", "pepper-so-para-testes")

from config.settings.base import *  # noqa: F403
from config.settings.base import SHARED_APPS, TENANT_APPS

DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CELERY_TASK_ALWAYS_EAGER = True
# ADR 0021: os testes usam a fixture `relogio`; quem testa a data de referência usa
# override_settings.
GIRO_DATA_REFERENCIA = None
CELERY_TASK_EAGER_PROPAGATES = True
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "KEY_FUNCTION": "django_tenants.cache.make_key",
        "REVERSE_KEY_FUNCTION": "django_tenants.cache.reverse_key",
    }
}
GIRO_REDES_PROXY = ["10.0.0.0/8"]
GIRO_PROXIES_CONFIAVEIS = 1
# O teste do piso de tempo do contato da vitrine liga o piso e troca o relógio (S4).
GIRO_VITRINE_PISO_DO_CONTATO_MS = 0
# T-029: os testes nunca falam com o Asaas de verdade, mesmo com a chave do sandbox no ambiente
# (os testes do sandbox criam o cliente deles).
GIRO_PROVEDOR_PAGAMENTOS = "falso"

# T-526: o schema de cada empresa de teste nasce por cópia de um schema base já migrado (criado
# uma vez por sessão no `django_db_setup` do conftest), não pelas migrações. O `Empresa.save()`
# usa estas opções do django-tenants; o `plataforma.banco.criar_schema` usa a mesma base por um
# gancho do conftest. Código de produção não muda.
TENANT_BASE_SCHEMA = "base_testes"
TENANT_CREATION_FAKES_MIGRATIONS = True

# App só de teste com um model que usa ModeloComCodigo e MaquinaDeEstados.
TENANT_APPS = [*TENANT_APPS, "tests.app_exemplo"]
INSTALLED_APPS = list(SHARED_APPS) + [app for app in TENANT_APPS if app not in SHARED_APPS]
