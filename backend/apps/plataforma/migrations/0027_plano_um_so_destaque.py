"""T-525, rodada de planos (ADR 0047, item 4): no máximo um plano com o selo "Mais escolhido"."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("plataforma", "0026_textos_do_plano"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="plano",
            constraint=models.UniqueConstraint(
                condition=models.Q(destaque=True),
                fields=["destaque"],
                name="plano_um_so_destaque",
            ),
        ),
    ]
