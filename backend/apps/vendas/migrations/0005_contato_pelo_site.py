"""A venda que nasce do formulário da vitrine (T-483, `VEN-28`, ADR 0045, item 9)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("vendas", "0004_vitrine")]

    operations = [
        migrations.AddField(
            model_name="venda",
            name="contato_site_em",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="venda",
            name="nome_no_site",
            field=models.CharField(blank=True, default="", max_length=80),
        ),
        migrations.AddIndex(
            model_name="venda",
            index=models.Index(
                condition=models.Q(contato_site_em__isnull=False),
                fields=["contato_site_em"],
                name="venda_contato_site",
            ),
        ),
    ]
