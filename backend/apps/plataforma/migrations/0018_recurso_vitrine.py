"""Recurso `vitrine` no plano Completo (VEN-23, PLT-11; ADR 0044, item 2; T-418).

Só o plano chamado "Completo" ganha o recurso; planos criados à mão não mudam. Idempotente. A
reversa tira o recurso do Completo.
"""

from django.db import migrations

VITRINE = "vitrine"


def _planos(apps, schema_editor):
    db = schema_editor.connection.alias if schema_editor is not None else "default"
    return apps.get_model("plataforma", "Plano")._base_manager.using(db)


def ligar(apps, schema_editor):
    for plano in _planos(apps, schema_editor).filter(nome="Completo"):
        recursos = list(plano.recursos or [])
        if VITRINE not in recursos:
            plano.recursos = [*recursos, VITRINE]
            plano.save(update_fields=["recursos"])


def desligar(apps, schema_editor):
    for plano in _planos(apps, schema_editor).filter(nome="Completo"):
        recursos = list(plano.recursos or [])
        if VITRINE in recursos:
            plano.recursos = [r for r in recursos if r != VITRINE]
            plano.save(update_fields=["recursos"])


class Migration(migrations.Migration):
    dependencies = [("plataforma", "0017_funil_sem_precos")]

    operations = [migrations.RunPython(ligar, desligar)]
