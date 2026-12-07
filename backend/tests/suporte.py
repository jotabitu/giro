"""Apoio dos testes do modo suporte (PLT-07; ADR 0013, adendo de 06 dez 2026).

O link de entrada leva um código de uso único, não o token: para ter o token de suporte, o teste
abre o acesso e troca o código como a página de entrada faz (`trocar_codigo_do_suporte`).
"""

from typing import Any

from apps.plataforma.models import AcessoSuporte
from apps.plataforma.services import abrir_acesso_suporte, trocar_codigo_do_suporte


def abrir_e_entrar_como_suporte(
    empresa: Any, usuario: Any, **dados: Any
) -> tuple[AcessoSuporte, str]:
    """Abre o acesso e já entra pelo link: devolve o acesso e o token de suporte."""
    acesso, codigo = abrir_acesso_suporte(empresa, usuario, **dados)
    return acesso, trocar_codigo_do_suporte(codigo, acesso.empresa_id)
