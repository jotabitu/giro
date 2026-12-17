"""O plano de compra deixa de contar como preço (VEI-15, CA-543-18; T-543 · 14, opção A).

O veículo `disponivel` sem nenhum plano de aluguel ativo e ligado (o que só tinha a locação com
compra ligada) passa a `indisponivel` "sem preço", com a linha do histórico de status e o evento de
auditoria em nome do Sistema (`AUD-01`), como o serviço gravaria. Os outros estados não mudam:
a volta deles já confere o preço (`VEI-15`, "vale em todo retorno"). O plano de compra fica
guardado, sem uso. Idempotente; a reversa não faz nada. Na empresa nova, nada muda.
"""

from django.db import migrations
from django.utils import timezone

MOTIVO_SEM_PRECO = "Sem preço · ligue um plano"  # VEI-15 (o mesmo de `services`)


def migrar(apps, schema_editor):  # type: ignore[no-untyped-def]
    db = schema_editor.connection.alias if schema_editor is not None else "default"
    veiculo_model = apps.get_model("veiculos", "Veiculo")
    plano_model = apps.get_model("veiculos", "PlanoVeiculo")
    historico_status = apps.get_model("veiculos", "HistoricoStatusVeiculo")
    evento = apps.get_model("auditoria", "EventoAuditoria")
    agora = timezone.now()
    com_aluguel = plano_model._base_manager.using(db).filter(ativo=True, ligado=True)
    sem_preco = (
        veiculo_model._base_manager.using(db)
        .filter(status="disponivel")
        .exclude(pk__in=com_aluguel.values("veiculo_id"))
        .order_by("id")
    )
    for veiculo in sem_preco.iterator():
        veiculo.status = "indisponivel"
        veiculo.motivo_status = MOTIVO_SEM_PRECO
        veiculo.atualizado_em = agora
        veiculo.save(update_fields=["status", "motivo_status", "atualizado_em"])
        historico_status.objects.using(db).create(
            veiculo_id=veiculo.pk,
            de="disponivel",
            para="indisponivel",
            em=agora,
            motivo=MOTIVO_SEM_PRECO,
            origem_tipo="migracao",
        )
        evento.objects.using(db).create(
            ator_tipo="sistema",
            ator_nome="Sistema",
            categoria="operacao",
            objeto_tipo="veiculo",
            objeto_id=veiculo.pk,
            objeto_codigo=veiculo.placa,
            filial_id=veiculo.filial_id,
            acao="veiculo.sem_preco",
            antes={"status": "disponivel", "motivo_status": ""},
            depois={"status": "indisponivel", "motivo_status": MOTIVO_SEM_PRECO},
            motivo=MOTIVO_SEM_PRECO,
            regra="VEI-15",
        )


class Migration(migrations.Migration):
    dependencies = [
        ("auditoria", "0006_ator_equipe"),
        ("veiculos", "0018_a_venda_volta_para_a_frota"),
    ]

    operations = [
        migrations.RunPython(migrar, migrations.RunPython.noop),
    ]
