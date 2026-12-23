"""T-544 (`VEN-04`): a entrada + parcelas da venda normal com as condições da `VEN-30`.

A periodicidade e o modo da parcela entram; a confirmação dos juros acima de 1% passa a valer
nas duas modalidades (os `compra_juros_confirmados_*` renomeados, sem perda); o prazo vai a 1000
parcelas. As vendas de antes com entrada + parcelas ficam `mensal` e `calcular`, com os juros e
as parcelas que gravaram ("Vendas de antes" da `VEN-04`), antes das restrições novas.
"""

from django.db import migrations, models


def vendas_de_antes_mensais(apps, schema_editor):  # type: ignore[no-untyped-def]
    """Idempotente, sem evento: só as que ainda não têm a periodicidade."""
    db = schema_editor.connection.alias if schema_editor is not None else "default"
    venda = apps.get_model("vendas", "Venda")
    venda._base_manager.using(db).filter(
        forma="entrada_parcelas", modalidade="venda", periodicidade__isnull=True
    ).update(periodicidade="mensal", parcela_modo="calcular")


class Migration(migrations.Migration):
    dependencies = [("vendas", "0008_modalidade_e_condicoes")]

    operations = [
        migrations.RenameField(
            model_name="venda",
            old_name="compra_juros_confirmados_pct",
            new_name="juros_confirmados_pct",
        ),
        migrations.RenameField(
            model_name="venda",
            old_name="compra_juros_confirmados_por",
            new_name="juros_confirmados_por",
        ),
        migrations.RenameField(
            model_name="venda",
            old_name="compra_juros_confirmados_em",
            new_name="juros_confirmados_em",
        ),
        migrations.AddField(
            model_name="venda",
            name="periodicidade",
            field=models.CharField(
                blank=True,
                choices=[
                    ("diaria", "Diária"),
                    ("semanal", "Semanal"),
                    ("quinzenal", "Quinzenal"),
                    ("mensal", "Mensal"),
                ],
                max_length=10,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name="venda",
            name="parcela_modo",
            field=models.CharField(
                blank=True,
                choices=[("calcular", "Calcular pelos juros"), ("digitar", "Digitar a parcela")],
                max_length=8,
                null=True,
            ),
        ),
        migrations.RemoveConstraint(model_name="venda", name="venda_parcelas_2_a_24"),
        migrations.AddConstraint(
            model_name="venda",
            constraint=models.CheckConstraint(
                condition=~models.Q(forma="entrada_parcelas")
                | models.Q(num_parcelas__gte=2, num_parcelas__lte=1000),
                name="venda_parcelas_2_a_1000",
            ),
        ),
        migrations.RunPython(vendas_de_antes_mensais, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="venda",
            constraint=models.CheckConstraint(
                condition=~models.Q(forma="entrada_parcelas")
                | models.Q(status__in=["interessado", "perdida"])
                | models.Q(periodicidade__isnull=False, parcela_modo__isnull=False),
                name="venda_parcelamento_completo",
            ),
        ),
        migrations.AddConstraint(
            model_name="venda",
            constraint=models.CheckConstraint(
                condition=models.Q(forma="entrada_parcelas", modalidade="venda")
                | models.Q(periodicidade__isnull=True, parcela_modo__isnull=True),
                name="venda_parcelamento_so_na_entrada_parcelas",
            ),
        ),
    ]
