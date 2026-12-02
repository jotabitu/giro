"""Variantes da foto da galeria para a vitrine pública (T-483, ADR 0045, item 8)."""

from django.db import migrations, models

import comum.arquivos


def _campo() -> models.FileField:
    return models.FileField(
        blank=True,
        max_length=200,
        null=True,
        storage=comum.arquivos.armazenamento_privado,
        upload_to=comum.arquivos.caminho_privado,
    )


class Migration(migrations.Migration):
    dependencies = [("veiculos", "0015_tipo_pela_categoria")]

    operations = [
        migrations.AddField(model_name="fotoveiculo", name="variante_cartao", field=_campo()),
        migrations.AddField(model_name="fotoveiculo", name="variante_grande", field=_campo()),
        migrations.AddField(
            model_name="fotoveiculo",
            name="variantes_em",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
