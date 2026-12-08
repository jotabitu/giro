"""Rotas de `notificacoes`, no host da empresa."""

from django.urls import URLPattern, path

from . import views

urlpatterns: list[URLPattern] = [
    path("auth/eu/avisos/", views.MeusAvisosView.as_view(), name="eu-avisos"),
]
