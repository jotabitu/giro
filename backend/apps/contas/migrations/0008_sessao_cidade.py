from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("contas", "0007_sessao_teto_em_alter_sessao_tipo"),
    ]

    operations = [
        migrations.AddField(
            model_name="sessao",
            name="cidade",
            field=models.CharField(blank=True, default="", max_length=80),
        ),
    ]
