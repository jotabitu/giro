"""T-525, rodada de planos (ADR 0047, item 4): os textos da PLT-11 e o selo "Mais escolhido"
saem de `catalogo.py` e passam para o `Plano`, editados pelo Dono no painel.

A migração copia os textos de hoje, pelo nome, e liga o selo no Profissional. Plano fora desta
lista fica sem textos, como já ficava. A restrição do selo único entra na 0027.
"""

from typing import Any

from django.db import migrations, models

# O `catalogo.CATALOGO` de 08 dez 2026, congelado aqui: depois desta migração, ele sai do código.
TEXTOS: dict[str, dict[str, Any]] = {
    "Essencial": {
        "descricao": "Para quem está começando a frota.",
        "inclui": [
            "Locação, vistoria e contas a receber",
            "Contrato digital, assinado pelo cliente no celular",
            "Sua marca e seu endereço de acesso",
        ],
        "a_mais": [],
    },
    "Profissional": {
        "descricao": "Para locadoras com equipe e mais de uma loja.",
        "inclui": ["Tudo do Essencial, mais despesas", "Pix e boleto automáticos"],
        "a_mais": [
            "Despesas",
            "Pix e boleto automáticos",
            "Até 150 veículos, 3 filiais e 10 usuários",
        ],
    },
    "Completo": {
        "descricao": "Para redes e operações maiores.",
        "inclui": [
            "Tudo do Profissional",
            "Veículos, filiais e usuários sem limite",
            "Implantação acompanhada por chamada",
            "Suporte prioritário",
        ],
        "a_mais": [
            "Veículos, filiais e usuários sem limite",
            "Implantação acompanhada por chamada",
            "Suporte prioritário",
        ],
    },
}
EM_DESTAQUE = "Profissional"


def copiar_textos(apps: Any, schema_editor: Any) -> None:
    Plano = apps.get_model("plataforma", "Plano")
    for nome, textos in TEXTOS.items():
        Plano.objects.filter(nome=nome).update(**textos, destaque=nome == EM_DESTAQUE)


class Migration(migrations.Migration):
    dependencies = [
        ("plataforma", "0025_empresa_preco_proximo_com_plano_proximo"),
    ]

    operations = [
        migrations.AddField(
            model_name="plano",
            name="descricao",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
        migrations.AddField(
            model_name="plano",
            name="inclui",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="plano",
            name="a_mais",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="plano",
            name="destaque",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(copiar_textos, migrations.RunPython.noop),
    ]
