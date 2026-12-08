"""Rotas de `notificacoes`, no host da empresa."""

from django.urls import URLPattern, path

from . import views

urlpatterns: list[URLPattern] = [
    path("auth/eu/avisos/", views.MeusAvisosView.as_view(), name="eu-avisos"),
    path("notificacoes/", views.SinoView.as_view(), name="notificacoes"),
    path("notificacoes/ler-todas/", views.LerTodasView.as_view(), name="notificacoes-ler-todas"),
    path("notificacoes/<int:pk>/ler/", views.LerView.as_view(), name="notificacao-ler"),
]
