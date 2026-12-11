"""Avisos de exemplo no sino do painel (PLT-23, T-539), para a equipe Giro ver o sino com avisos.

Saem pelos serviços de verdade (`plataforma.avisos`), com as mesmas chaves de idempotência: rodar
o seed de novo não duplica, e um aviso que o seed já criou (a empresa nova) só ganha a hora e a
leitura daqui. Em 07 out (relógio do seed): hoje e ontem, lidos e não lidos, um urgente.
"""

from datetime import datetime
from types import SimpleNamespace

from django_tenants.utils import get_public_schema_name, schema_context

from apps.plataforma import avisos
from apps.plataforma.models import AvisoEquipe, Empresa, FaturaAssinatura

from .relogio import FUSO

HOJE = "2026-10-07"
ONTEM = "2026-10-06"

# A compra acima do teto do dia é só de exemplo: nenhum pedido do seed passa do teto. O nome
# é fictício e o aviso abre a lista Empresas.
PEDIDO_DE_EXEMPLO = SimpleNamespace(pk=0, nome_exibicao="Frota Norte")


def _hora(dia: str, hora: str) -> datetime:
    return datetime.fromisoformat(f"{dia}T{hora}").replace(tzinfo=FUSO)


def _carimbar(chave: str, criado_em: datetime, lidos_por: tuple[str, ...] = ()) -> None:
    """A hora do aviso e quem já leu (pelo e-mail da pessoa); os outros ficam não lidos."""
    AvisoEquipe.objects.filter(chave=chave).update(criado_em=criado_em, lida_em=None)
    if lidos_por:
        AvisoEquipe.objects.filter(chave=chave, destinatario__email__in=lidos_por).update(
            lida_em=criado_em
        )


def carregar(criado: list[str]) -> None:
    with schema_context(get_public_schema_name()):
        empresas = {
            e.subdominio: e
            for e in Empresa.objects.filter(subdominio__in=("estradafacil", "ventosul", "rodavida"))
        }
        if len(empresas) < 3:
            return
        novos = 0

        # Hoje: a compra que espera a equipe (urgente, não lida, só o Dono).
        novos += avisos.compra_espera(PEDIDO_DE_EXEMPLO, falhou=False)
        _carimbar("compra_espera:0:teto", _hora(HOJE, "09:48"))

        # Hoje: empresa nova, não lida (Dono e Caio).
        estrada = empresas["estradafacil"]
        novos += avisos.empresa_nova(estrada, exceto=None)
        _carimbar(f"empresa_nova:{estrada.pk}", _hora(HOJE, "08:30"))

        # Ontem: outra empresa nova, já lida pelos dois.
        vento = empresas["ventosul"]
        novos += avisos.empresa_nova(vento, exceto=None)
        _carimbar(
            f"empresa_nova:{vento.pk}",
            _hora(ONTEM, "17:40"),
            lidos_por=("dono@giro.example", "caio@giro.example"),
        )

        # Ontem: a FAT-0003 da Roda Vida atrasada; o Dono já leu, a Paula não.
        fatura = FaturaAssinatura.objects.filter(
            empresa=empresas["rodavida"], codigo="FAT-0003"
        ).first()
        if fatura is not None:
            novos += avisos.fatura_atrasada(fatura)
            _carimbar(
                f"fatura_atrasada:{fatura.pk}",
                _hora(ONTEM, "09:05"),
                lidos_por=("dono@giro.example",),
            )
        if novos:
            criado.append("avisos da equipe no sino")
