"""A locação com intenção de compra é uma venda (`VEN-29`, T-523).

A origem `quitacao_locacao` (a venda de R$ 0,00 da `VEN-11`) vira `locacao_compra`, e cada
locação com intenção de compra já retirada passa a ter a sua venda:

- a venda de R$ 0,00 de uma locação quitada passa a ser a venda dela: o valor de venda gravado na
  locação, a data da retirada como `vendida_em` e a data de antes (a quitação) em
  `locacao_quitada_em`; não ganha outra;
- a retirada e ainda aberta ganha a venda `vendida`, com a data da retirada;
- a encerrada antes do fim ganha a venda já `cancelada`, com "Locação LOC-x encerrada antes da
  quitação".

O valor é o `compra_valor_venda_centavos` da locação (VEI-16); a locação de antes do plano do
veículo não o tem, e vale o valor de venda do veículo (sem ele, R$ 0,00). O código sai da mesma
sequência `VEN` da empresa. Escreve com os models históricos (migração não chama serviço), sem
evento de auditoria. Idempotente: a chave é "a locação já tem venda". A reversa não faz nada
(nada de negócio se apaga). Na empresa nova (schema vazio), nada muda.
"""

from django.conf import settings
from django.db import migrations, models

ORIGEM_ANTIGA = "quitacao_locacao"
ORIGEM = "locacao_compra"


def _valor(locacao) -> int:  # type: ignore[no-untyped-def]
    if locacao.compra_valor_venda_centavos is not None:
        return int(locacao.compra_valor_venda_centavos)
    valor = locacao.veiculo.valor_venda_centavos
    return int(valor) if valor is not None else 0


def _codigo(sequencia_model, db):  # type: ignore[no-untyped-def]
    sequencia_model.objects.using(db).get_or_create(chave="VEN")
    sequencia = sequencia_model.objects.using(db).select_for_update().get(chave="VEN")
    sequencia.ultimo_numero += 1
    sequencia.save(update_fields=["ultimo_numero"])
    return sequencia.ultimo_numero, f"VEN-{sequencia.ultimo_numero:04d}"


def migrar(apps, schema_editor):  # type: ignore[no-untyped-def]
    venda_model = apps.get_model("vendas", "Venda")
    locacao_model = apps.get_model("locacoes", "Locacao")
    sequencia_model = apps.get_model("comum", "Sequencia")
    db = schema_editor.connection.alias if schema_editor is not None else "default"

    # 1. A venda de R$ 0,00 da quitação passa a ser a venda da locação.
    antigas = (
        venda_model.objects.using(db)
        .filter(origem=ORIGEM_ANTIGA)
        .select_related("locacao", "locacao__veiculo")
    )
    for venda in antigas.iterator():
        locacao = venda.locacao
        valor = _valor(locacao)
        venda.origem = ORIGEM
        venda.locacao_quitada_em = venda.vendida_em
        venda.vendida_em = locacao.retirada_em or venda.vendida_em
        venda.preco_tabela_centavos = valor
        venda.preco_final_centavos = valor
        venda.descricao = f"Locação com compra da {locacao.codigo}"
        venda.save(
            update_fields=[
                "origem",
                "locacao_quitada_em",
                "vendida_em",
                "preco_tabela_centavos",
                "preco_final_centavos",
                "descricao",
                "atualizado_em",
            ]
        )

    # 2. As retiradas sem venda ganham a delas.
    com_venda = venda_model.objects.using(db).filter(locacao__isnull=False).values("locacao_id")
    sem_venda = (
        locacao_model.objects.using(db)
        .filter(tipo="intencao_compra", retirada_em__isnull=False)
        .exclude(pk__in=com_venda)
        .select_related("veiculo")
        .order_by("retirada_em", "pk")
    )
    for locacao in sem_venda.iterator():
        valor = _valor(locacao)
        antes_do_fim = (
            locacao.quitada_em is None and locacao.encerramento_antecipado_aprovado_em is not None
        )
        numero, codigo = _codigo(sequencia_model, db)
        venda_model.objects.using(db).create(
            numero=numero,
            codigo=codigo,
            filial_id=locacao.filial_id,
            cliente_id=locacao.cliente_id,
            veiculo_id=locacao.veiculo_id,
            vendedor_id=locacao.vendedor_id,
            preco_tabela_centavos=valor,
            preco_final_centavos=valor,
            status="cancelada" if antes_do_fim else "vendida",
            vendida_em=locacao.retirada_em,
            ultimo_contato_em=locacao.retirada_em,
            cancelada_em=locacao.encerramento_antecipado_aprovado_em if antes_do_fim else None,
            motivo_cancelamento=(
                f"Locação {locacao.codigo} encerrada antes da quitação" if antes_do_fim else ""
            ),
            origem=ORIGEM,
            locacao_id=locacao.pk,
            locacao_quitada_em=locacao.quitada_em,
            descricao=f"Locação com compra da {locacao.codigo}",
        )


class Migration(migrations.Migration):
    dependencies = [
        ("comum", "0003_aviso_sem_cartao"),
        ("locacoes", "0010_campos_do_plano_do_veiculo"),
        ("veiculos", "0016_variantes_da_foto"),
        ("vendas", "0005_contato_pelo_site"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveConstraint(model_name="venda", name="venda_quitacao_campos"),
        migrations.RemoveIndex(model_name="venda", name="venda_balcao_vendida_em"),
        migrations.AddField(
            model_name="venda",
            name="locacao_quitada_em",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="venda",
            name="origem",
            field=models.CharField(
                choices=[("balcao", "Balcão"), ("locacao_compra", "Locação com compra")],
                default="balcao",
                max_length=20,
            ),
        ),
        migrations.RunPython(migrar, migrations.RunPython.noop),
        # T-534 (hotfix da v0.3.0): as vendas gravadas acima deixam checagens de FK adiadas na
        # fila da transação, e o PostgreSQL recusa o `CREATE INDEX` seguinte ("pending trigger
        # events"). Conferir as restrições agora esvazia a fila antes do DDL. Não muda o grafo:
        # quem já aplicou a 0006 não roda de novo.
        migrations.RunSQL("SET CONSTRAINTS ALL IMMEDIATE", migrations.RunSQL.noop),
        migrations.AddIndex(
            model_name="venda",
            index=models.Index(fields=["filial", "vendida_em"], name="venda_filial_vendida_em"),
        ),
        migrations.AddConstraint(
            model_name="venda",
            constraint=models.CheckConstraint(
                condition=~models.Q(origem="locacao_compra")
                | models.Q(locacao__isnull=False, status__in=["vendida", "cancelada"]),
                name="venda_locacao_compra_campos",
            ),
        ),
    ]
