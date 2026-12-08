"""T-525, rodada de planos (ADR 0047; M-2 da Segurança, #836): `plano_proximo` e
`preco_proximo_centavos` estão os dois nulos ou os dois preenchidos. Entra depois da 0024, que
preencheu o preço das mudanças já agendadas."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("plataforma", "0024_preco_pela_fotografia"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="empresa",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(plano_proximo__isnull=True, preco_proximo_centavos__isnull=True)
                    | models.Q(plano_proximo__isnull=False, preco_proximo_centavos__isnull=False)
                ),
                name="empresa_preco_proximo_com_plano_proximo",
            ),
        ),
    ]
