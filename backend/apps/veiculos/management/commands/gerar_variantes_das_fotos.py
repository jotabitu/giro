"""`python manage.py gerar_variantes_das_fotos [<schema>]` (T-483, ADR 0045, item 8).

Gera as variantes `cartao` e `grande` das fotos ativas da galeria que ainda não as têm, para a
vitrine pública. Roda uma vez em cada ambiente depois do deploy da T-483 (o DevOps).
Sem schema, todas as empresas (também as suspensas: a foto é a mesma). Idempotente:
a segunda vez não gera nada.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandParser
from django_tenants.utils import schema_context

from comum.tarefas import schemas_das_empresas

from ...fotos import gerar_da_foto, sem_variante


class Command(BaseCommand):
    help = "Gera as variantes das fotos da galeria para a vitrine pública (ADR 0045)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("schema", nargs="?", default="")

    def handle(self, *args: Any, **opcoes: Any) -> None:
        schemas = (
            [opcoes["schema"]] if opcoes["schema"] else schemas_das_empresas(inclui_suspensas=True)
        )
        for schema in schemas:
            with schema_context(schema):
                ids = list(sem_variante().values_list("pk", flat=True))
                geradas = sum(1 for foto_id in ids if gerar_da_foto(foto_id))
            self.stdout.write(f"{schema}: {geradas} de {len(ids)} foto(s) com variantes novas.")
