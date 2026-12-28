"""T-545 (`VEN-02`, `APR-01`): o preço final digitado na venda.

`desconto_por` diz qual dos dois foi digitado; as vendas de antes ficam `percentual`, sem mudar
nada. O desconto aprovado passa a ser comparado em reais: as vendas com desconto aprovado ganham
o `desconto_aprovado_centavos` do percentual aprovado sobre o preço de tabela delas.
"""

from decimal import ROUND_HALF_UP, Decimal

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import comum.campos


def aprovado_em_reais(apps, schema_editor):  # type: ignore[no-untyped-def]
    """Idempotente, sem evento: só as que ainda não têm o valor."""
    db = schema_editor.connection.alias if schema_editor is not None else "default"
    venda = apps.get_model("vendas", "Venda")
    pendentes = venda._base_manager.using(db).filter(
        desconto_aprovado_pct__isnull=False,
        desconto_aprovado_centavos__isnull=True,
        preco_tabela_centavos__isnull=False,
    )
    for item in pendentes.only("pk", "preco_tabela_centavos", "desconto_aprovado_pct"):
        valor = Decimal(item.preco_tabela_centavos) * Decimal(item.desconto_aprovado_pct) / 100
        venda._base_manager.using(db).filter(pk=item.pk).update(
            desconto_aprovado_centavos=int(valor.quantize(Decimal(1), rounding=ROUND_HALF_UP))
        )


class Migration(migrations.Migration):
    dependencies = [
        ("vendas", "0009_parcelamento_da_venda"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="venda",
            name="desconto_por",
            field=models.CharField(
                choices=[("percentual", "Percentual"), ("preco_final", "Preço final")],
                default="percentual",
                max_length=12,
            ),
        ),
        migrations.AddField(
            model_name="venda",
            name="desconto_aprovado_centavos",
            field=comum.campos.CentavosField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="venda",
            name="desconto_pedido_por",
            field=models.CharField(
                blank=True,
                choices=[("percentual", "Percentual"), ("preco_final", "Preço final")],
                default="",
                max_length=12,
            ),
        ),
        migrations.AddField(
            model_name="venda",
            name="preco_tabela_aumentado_por",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddConstraint(
            model_name="venda",
            constraint=models.CheckConstraint(
                condition=models.Q(("desconto_por", "preco_final"), _negated=True)
                | models.Q(("preco_final_centavos__gt", 0)),
                name="venda_preco_final_digitado_positivo",
            ),
        ),
        migrations.RunPython(aprovado_em_reais, migrations.RunPython.noop),
    ]
