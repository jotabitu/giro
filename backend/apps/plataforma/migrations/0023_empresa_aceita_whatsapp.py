"""T-525 leva 2: `Empresa.aceita_whatsapp`, o aceite do responsável para o WhatsApp da régua e
do Cobrar (`PLT-02`, `PLT-19`). As empresas que já existem recebem o aceite do pedido que as
criou; sem pedido, `False` (`docs/api/plataforma.md`, "Aceite do WhatsApp"). A apagada fica
`False` (AUD-08)."""

from typing import Any

from django.db import migrations, models


def copiar_do_pedido(apps: Any, schema_editor: Any) -> None:
    Empresa = apps.get_model("plataforma", "Empresa")
    PedidoCompra = apps.get_model("plataforma", "PedidoCompra")
    com_aceite = (
        PedidoCompra.objects.filter(aceita_whatsapp=True, empresa__isnull=False)
        .values_list("empresa_id", flat=True)
        .distinct()
    )
    Empresa.objects.filter(pk__in=list(com_aceite), apagada_em__isnull=True).update(
        aceita_whatsapp=True
    )


class Migration(migrations.Migration):
    dependencies = [
        ("plataforma", "0022_pedido_solicitado_em"),
    ]

    operations = [
        migrations.AddField(
            model_name="empresa",
            name="aceita_whatsapp",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(copiar_do_pedido, migrations.RunPython.noop),
    ]
