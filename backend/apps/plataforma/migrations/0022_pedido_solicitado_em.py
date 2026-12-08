"""T-525 leva 2: `PedidoCompra.solicitado_em`, o momento do pedido do painel pelo
`comum.relogio`, comparado na tarefa com o `auth_time` (`solicitado_verificado_em`). O
`criado_em` é o relógio real e não bate com a data simulada (ADR 0021). Pedidos antigos ficam
nulos: o do painel sem ele é recusado como `verificacao_vencida`, como já seria."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("plataforma", "0021_suspensao_e_painel"),
    ]

    operations = [
        migrations.AddField(
            model_name="pedidocompra",
            name="solicitado_em",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
