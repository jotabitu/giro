"""T-525 leva 2 (`plataforma.md`, "Ações sobre a empresa"; `modelo-de-dados.md`):

- `Empresa.suspensao_motivo` e `Empresa.suspensa_em` (PLT-17). As empresas já `suspensa`
  ganham `teste_vencido` quando nunca pagaram uma fatura e têm `teste_fim`, e `atraso` nos
  outros casos; nenhuma ganha `uso_indevido`. `suspensa_em` fica nulo nelas (o momento não foi
  guardado).
- A origem `painel` na `Empresa` e no `PedidoCompra` (criar empresa pelo painel, ADR 0040).
- `FaturaAssinatura.cobranca_anterior_id` (PLT-18): a cobrança que a extensão do teste mandou
  cancelar no parceiro.
"""

from typing import Any

from django.db import migrations, models

ORIGENS = [
    ("admin", "Django Admin"),
    ("compra", "Compra pública"),
    ("painel", "Painel da plataforma"),
]


def motivo_das_suspensas(apps: Any, schema_editor: Any) -> None:
    db = schema_editor.connection.alias if schema_editor is not None else "default"
    empresas = apps.get_model("plataforma", "Empresa")._base_manager.using(db)
    faturas = apps.get_model("plataforma", "FaturaAssinatura")._base_manager.using(db)
    pagaram = faturas.filter(status="paga").values("empresa_id")
    # `update()`: nem o `save()` do tenant nem sinal; o motivo não é status (sem auditoria).
    empresas.filter(status="suspensa", suspensao_motivo="", teste_fim__isnull=False).exclude(
        pk__in=pagaram
    ).update(suspensao_motivo="teste_vencido")
    empresas.filter(status="suspensa", suspensao_motivo="").update(suspensao_motivo="atraso")


class Migration(migrations.Migration):
    dependencies = [
        ("plataforma", "0020_link_uso_unico_suporte"),
    ]

    operations = [
        migrations.AddField(
            model_name="empresa",
            name="suspensao_motivo",
            field=models.CharField(
                blank=True,
                choices=[
                    ("atraso", "Atraso de 15 dias"),
                    ("teste_vencido", "Teste vencido"),
                    ("inadimplencia", "Inadimplência"),
                    ("uso_indevido", "Uso indevido"),
                ],
                default="",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="empresa",
            name="suspensa_em",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="empresa",
            name="origem",
            field=models.CharField(choices=ORIGENS, default="admin", max_length=10),
        ),
        migrations.AlterField(
            model_name="pedidocompra",
            name="origem",
            field=models.CharField(choices=ORIGENS, default="compra", max_length=10),
        ),
        migrations.AddField(
            model_name="faturaassinatura",
            name="cobranca_anterior_id",
            field=models.CharField(blank=True, max_length=60, null=True),
        ),
        migrations.RunPython(motivo_das_suspensas, migrations.RunPython.noop),
    ]
