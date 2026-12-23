"""T-544 (ponto 3B, `VEN-04`): toda proposta começa com juros de 0% e grava os dela; a
configuração dos juros da venda parcelada sai. Cada venda já gravou os juros dela."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("empresas", "0009_locacao_compra_ligada")]

    operations = [
        migrations.RemoveConstraint(
            model_name="configuracaoempresa", name="configuracao_juros_venda_nao_negativo"
        ),
        migrations.RemoveField(model_name="configuracaoempresa", name="juros_venda_mes_pct"),
    ]
