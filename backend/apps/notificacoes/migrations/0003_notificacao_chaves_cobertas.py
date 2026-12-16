import django.contrib.postgres.fields
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("notificacoes", "0002_preferencia_aviso"),
    ]

    operations = [
        migrations.AddField(
            model_name="notificacao",
            name="chaves_cobertas",
            field=django.contrib.postgres.fields.ArrayField(
                base_field=models.CharField(max_length=80), blank=True, default=list, size=None
            ),
        ),
    ]
