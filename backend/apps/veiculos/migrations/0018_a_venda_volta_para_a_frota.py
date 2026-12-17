"""Os veículos que estavam `a_venda` voltam à frota (T-543 · 6, opção A; `veiculos.md`, "Os
veículos que estavam `a_venda`").

Cada veículo `a_venda` passa a `disponivel`, ou a `indisponivel` "sem preço" quando não tem plano
de aluguel ligado (`VEI-15`), com o aluguel desativado (`VEI-21`), para não voltar sozinho à Nova
locação. O valor de venda, a referência FIPE, o "No site" e o destaque ficam como estão, e a venda
aberta dele continua. Grava a linha do histórico de status, a do histórico de preços (o aluguel) e
os dois eventos de auditoria em nome do Sistema (`AUD-01`), como os serviços gravariam: a migração
não chama serviço, então escreve pelos models históricos. Idempotente: a chave é o status
`a_venda`. A reversa não faz nada (nada de negócio volta a um estado que não existe mais). Na
empresa nova (schema vazio), nada muda.
"""

import uuid

from django.db import migrations
from django.utils import timezone

MOTIVO_SEM_PRECO = "Sem preço · ligue um plano"  # VEI-15 (o mesmo de `services`)


def migrar(apps, schema_editor):  # type: ignore[no-untyped-def]
    db = schema_editor.connection.alias if schema_editor is not None else "default"
    veiculo_model = apps.get_model("veiculos", "Veiculo")
    plano_model = apps.get_model("veiculos", "PlanoVeiculo")
    historico_status = apps.get_model("veiculos", "HistoricoStatusVeiculo")
    historico_preco = apps.get_model("veiculos", "HistoricoPrecoVeiculo")
    evento = apps.get_model("auditoria", "EventoAuditoria")
    agora = timezone.now()
    a_venda = veiculo_model._base_manager.using(db).filter(status="a_venda").order_by("id")
    for veiculo in a_venda.iterator():
        ligado = (
            plano_model._base_manager.using(db)
            .filter(veiculo_id=veiculo.pk, ativo=True, ligado=True)
            .exists()
        )
        para, motivo = ("disponivel", "") if ligado else ("indisponivel", MOTIVO_SEM_PRECO)
        aluguel_antes = veiculo.aluguel_ligado
        veiculo.status = para
        veiculo.motivo_status = motivo
        veiculo.aluguel_ligado = False
        veiculo.atualizado_em = agora
        veiculo.save(update_fields=["status", "motivo_status", "aluguel_ligado", "atualizado_em"])
        historico_status.objects.using(db).create(
            veiculo_id=veiculo.pk,
            de="a_venda",
            para=para,
            em=agora,
            motivo=motivo or "Fim do estado à venda (T-543)",
            origem_tipo="migracao",
        )
        comum = {
            "ator_tipo": "sistema",
            "ator_nome": "Sistema",
            "categoria": "operacao",
            "objeto_tipo": "veiculo",
            "objeto_id": veiculo.pk,
            "objeto_codigo": veiculo.placa,
            "filial_id": veiculo.filial_id,
        }
        evento.objects.using(db).create(
            **comum,
            acao="veiculo.sem_preco" if motivo else "veiculo.disponivel",
            antes={"status": "a_venda", "motivo_status": ""},
            depois={"status": para, "motivo_status": motivo},
            motivo=motivo,
            regra="VEN-01",
        )
        if aluguel_antes:
            lote = uuid.uuid4()
            historico_preco.objects.using(db).create(
                veiculo_id=veiculo.pk,
                em=agora,
                origem="migracao",
                alvo="aluguel",
                campo="aluguel_ligado",
                de=True,
                para=False,
                lote=lote,
            )
            evento.objects.using(db).create(
                **comum,
                acao="veiculo.precos_salvar",
                depois={
                    "lote": str(lote),
                    "origem": "migracao",
                    "mudancas": [
                        {
                            "alvo": "aluguel",
                            "alvo_nome": "",
                            "campo": "aluguel_ligado",
                            "de": True,
                            "para": False,
                        }
                    ],
                },
                regra="VEI-21",
            )


class Migration(migrations.Migration):
    dependencies = [
        ("auditoria", "0006_ator_equipe"),
        ("veiculos", "0017_sem_a_venda"),
    ]

    operations = [
        migrations.RunPython(migrar, migrations.RunPython.noop),
    ]
