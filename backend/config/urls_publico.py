"""Rotas do schema público (admin.<DOMINIO_BASE> e hosts sem empresa).

O Django Admin exige 2FA (OTPAdminSite, PLT-08): o usuário precisa de um dispositivo TOTP. O
login passa pelo bloqueio e pela auditoria da API (`contas.login_admin`, P-01 da T-057).
"""

from django.conf import settings
from django.contrib import admin
from django.urls import URLPattern, URLResolver, include, path
from django_otp.admin import OTPAdminSite
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.contas.api.urls import urls_plataforma as urls_contas
from apps.contas.login_admin import LoginDoAdmin
from apps.financeiro.api.urls import urls_webhooks
from apps.plataforma.api.urls import urls_plataforma
from apps.plataforma.api.urls_compra import urls_compra
from comum.ambiente import AmbienteView

admin.site.__class__ = OTPAdminSite
admin.site.login_form = LoginDoAdmin
# O código na mesma tela da senha em qualquer versão do django-otp (a 1.7.6 só o mostra depois
# que a senha confere, o que o LoginDoAdmin não revela, P-03).
admin.site.login_template = "admin/login_com_2_etapas.html"

urlpatterns: list[URLPattern | URLResolver] = [
    path("admin/", admin.site.urls),
    path("api/plataforma/", include(urls_contas)),
    path("api/plataforma/", include(urls_plataforma)),
    path("api/", include(urls_webhooks)),
    # Compra pública, sem login (docs/api/compra.md): só aqui, nunca no endereço de uma empresa.
    path("api/publico/compra/", include(urls_compra)),
    path("api/plataforma/ambiente/", AmbienteView.as_view(), name="ambiente-plataforma"),
]

# Documentação da API só onde EXPOR_DOCUMENTACAO_DA_API permite (fechada em produção).
if settings.EXPOR_DOCUMENTACAO_DA_API:
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    ]

# Só no desenvolvimento (T-210): a foto do Meu perfil do painel (PLT-22) abre na mesma origem.
if settings.GIRO_ARQUIVOS_FALSOS_BASE.startswith("/"):
    from comum.arquivos_dev import servir as servir_arquivo_falso

    urlpatterns += [path("api/arquivos-dev/<path:caminho>", servir_arquivo_falso)]
