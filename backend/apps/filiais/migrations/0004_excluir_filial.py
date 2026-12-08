# FIL-07 (T-537): a filial nunca usada pode ser excluída. Migração só de acréscimo.

import django.db.models.deletion
import django.db.models.functions.text
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("filiais", "0003_nome_curto"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="filial",
            options={
                "default_manager_name": "objects",
                "ordering": ["-matriz", "nome", "id"],
                "verbose_name": "filial",
                "verbose_name_plural": "filiais",
            },
        ),
        migrations.AddField(
            model_name="filial",
            name="excluido_em",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="filial",
            name="excluido_por",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RemoveConstraint(model_name="filial", name="filial_nome_unico"),
        migrations.AddConstraint(
            model_name="filial",
            constraint=models.UniqueConstraint(
                django.db.models.functions.text.Lower("nome"),
                condition=models.Q(("excluido_em__isnull", True)),
                name="filial_nome_unico",
            ),
        ),
        migrations.AddConstraint(
            model_name="filial",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("excluido_em__isnull", True),
                    models.Q(("ativo", False), ("matriz", False)),
                    _connector="OR",
                ),
                name="filial_excluida_inativa",
            ),
        ),
    ]
