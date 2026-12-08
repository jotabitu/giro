"""`python manage.py destravar_login_plataforma <email>` (ADR 0046, item 1, M2).

Destrava, antes dos 15 minutos da `PLT-08`, alguém da equipe da plataforma: zera as contagens de
senhas e de códigos errados, que são as mesmas do painel e do Django Admin, e grava o evento de
segurança `usuario.destravar`. Só pelo servidor; não há rota nem tela para isso.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django_tenants.utils import get_public_schema_name, schema_context

from ... import dois_fatores
from ...models import Usuario


class Command(BaseCommand):
    help = "Destrava o login de alguém da equipe da plataforma (painel e Django Admin)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("email")

    def handle(self, *args: Any, **opcoes: Any) -> None:
        email = str(opcoes["email"]).strip().lower()
        with schema_context(get_public_schema_name()):
            usuario = Usuario.objects.filter(email=email).exclude(funcao_plataforma="").first()
            if usuario is None:
                raise CommandError("Ninguém da equipe da plataforma tem este e-mail.")
            havia = dois_fatores.destravar(usuario)
        if havia:
            self.stdout.write(f"Login de {usuario.email} destravado.")
        else:
            self.stdout.write(f"{usuario.email} não estava bloqueado. As contagens foram zeradas.")
