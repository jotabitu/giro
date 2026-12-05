"""A chave da locação com intenção de compra (`LOC-18`, T-523): nasce ligada em toda empresa."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("empresas", "0008_limite_dias_parado")]

    operations = [
        migrations.AddField(
            model_name="configuracaoempresa",
            name="locacao_compra_ligada",
            field=models.BooleanField(default=True),
        ),
    ]
