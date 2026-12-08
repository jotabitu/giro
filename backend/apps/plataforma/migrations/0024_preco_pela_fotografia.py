"""T-525, rodada de planos (ADR 0047, item 1): o preço vale pela fotografia.

`Empresa.preco_proximo_centavos` guarda o preço do downgrade ou do ciclo agendados, e
`PedidoCompra.preco_centavos`, o preço com que a empresa do pedido nasce. Os pedidos antigos
ficam nulos e usam o preço de tabela. As empresas com mudança agendada recebem o preço de tabela
de hoje, que é o que a simulação e o e-mail mostraram: o preço não mudou desde 16 nov 2026. Se a
fatura da virada já saiu com outro valor, a migração falha em vez de adivinhar. A restrição que
junta os dois campos entra na 0025, depois destes dados (M-2 da Segurança, #836).
"""

from typing import Any

from django.db import migrations

import comum.campos


def _preco_no_ciclo(plano: Any, ciclo: str) -> int:
    mensal = int(plano.preco_mensal_centavos)
    return mensal * int(plano.meses_cobrados_no_anual) if ciclo == "anual" else mensal


def fotografar_agendados(apps: Any, schema_editor: Any) -> None:
    Empresa = apps.get_model("plataforma", "Empresa")
    FaturaAssinatura = apps.get_model("plataforma", "FaturaAssinatura")
    agendadas = Empresa.objects.filter(plano_proximo__isnull=False).select_related("plano_proximo")
    for empresa in agendadas:
        ciclo = empresa.ciclo_proximo or empresa.ciclo
        preco = _preco_no_ciclo(empresa.plano_proximo, ciclo)
        ultima = (
            FaturaAssinatura.objects.filter(empresa_id=empresa.pk, tipo="mensalidade")
            .order_by("-periodo_fim")
            .first()
        )
        if (
            ultima is not None
            and ultima.plano_id == empresa.plano_proximo_id
            and ultima.ciclo == ciclo
            and int(ultima.valor_centavos) != preco
        ):
            raise RuntimeError(
                f"ADR 0047: a fatura da virada da empresa {empresa.pk} saiu com "
                f"{ultima.valor_centavos}, e o preço de tabela é {preco}. Confira à mão."
            )
        empresa.preco_proximo_centavos = preco
        empresa.save(update_fields=["preco_proximo_centavos"])


class Migration(migrations.Migration):
    dependencies = [
        ("plataforma", "0023_empresa_aceita_whatsapp"),
    ]

    operations = [
        migrations.AddField(
            model_name="empresa",
            name="preco_proximo_centavos",
            field=comum.campos.CentavosField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="pedidocompra",
            name="preco_centavos",
            field=comum.campos.CentavosField(blank=True, null=True),
        ),
        migrations.RunPython(fotografar_agendados, migrations.RunPython.noop),
    ]
