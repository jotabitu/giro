"""A etapa Preços sai do funil da implantação (IMP-05, ADR 0043, T-522).

A empresa parada em `precos` passa para a etapa que o cálculo de sempre dá sem o passo Preços,
com `etapa_implantacao_desde` na hora da migração: ela não cai em "precisam de ajuda" por um
passo que não fez. O `"precos"` já guardado em `UsoEmpresa.passos_implantacao` fica e é ignorado.
Idempotente; a reversa não volta ninguém para Preços.
"""

from django.db import migrations, models
from django.utils import timezone

# O `FUNIL` de `plataforma.services` sem Preços, congelado aqui: a migração não importa o app.
FUNIL = (
    ("conta", "conta"),
    ("marca", "marca"),
    ("filial", "filial"),
    ("dados", "importar"),
    ("primeira_locacao", "primeira_locacao"),
)


def etapa_sem_precos(passos):
    for etapa, passo in FUNIL:
        if passo not in passos:
            return etapa
    return "concluida"


def tirar_da_etapa_precos(apps, schema_editor):
    db = schema_editor.connection.alias if schema_editor is not None else "default"
    empresa = apps.get_model("plataforma", "Empresa")
    uso = apps.get_model("plataforma", "UsoEmpresa")
    agora = timezone.now()
    empresas = empresa._base_manager.using(db)
    for pk in empresas.filter(etapa_implantacao="precos").values_list("pk", flat=True):
        passos = (
            uso._base_manager.using(db)
            .filter(empresa_id=pk)
            .values_list("passos_implantacao", flat=True)
            .first()
        ) or {}
        # `update()`: nem o `save()` do tenant nem sinal; a etapa não é status (sem auditoria).
        empresas.filter(pk=pk).update(
            etapa_implantacao=etapa_sem_precos(passos), etapa_implantacao_desde=agora
        )


class Migration(migrations.Migration):
    dependencies = [("plataforma", "0016_precos_novos_dos_planos")]

    operations = [
        migrations.RunPython(tirar_da_etapa_precos, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="empresa",
            name="etapa_implantacao",
            field=models.CharField(
                choices=[
                    ("conta", "Conta"),
                    ("marca", "Marca"),
                    ("filial", "Filial"),
                    ("dados", "Dados"),
                    ("primeira_locacao", "1ª locação"),
                    ("concluida", "Concluída"),
                ],
                default="conta",
                max_length=20,
            ),
        ),
    ]
