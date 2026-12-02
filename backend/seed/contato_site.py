"""Caso "Contato pelo site em 07 out" (T-483, `VEN-27`, `VEN-28`; `docs/regras/dados-de-teste.md`).

Sobre o caso "Site da vitrine em 07 out", com a Moto Rápida no Completo (caso "Mudança de plano"
(a)): às 10:15 a Carla Souza (fictícia, (85) 98888-1234, sem cadastro) pede o PVE-1A07; às 10:40
manda o mesmo de novo (repetido, nada muda); às 11:00 pede o PVF-2B18; às 11:30 alguém pede o
PVE-1A07 com o celular do Lucas Ferreira e o nome "Lucas F.". Depois, a Bruna assume a venda da
Carla do PVE-1A07.

Fica fora do `make seed` (o seed está no Profissional, e o caso "Veículos à venda" pede nenhum
contato): roda com `seed_moto_rapida --caso contato-site`, que confere a vitrine aberta. Tudo pelo
serviço do formulário, como o visitante, em nome do Sistema. Idempotente: com algum contato pelo
site já gravado, não faz nada.
"""

import secrets
from typing import Any

from django.db import transaction
from django_tenants.utils import tenant_context

from apps.clientes.models import Cliente
from apps.contas.models import Usuario
from apps.plataforma.models import Empresa
from apps.vendas import selectors, services, vitrine_publica
from apps.vendas.models import Venda
from comum.auditoria import ATOR_SISTEMA, usar_ator
from comum.erros import ErroDeNegocio

from .ator import como
from .relogio import RelogioDoSeed

CARLA = ("Carla Souza", "85988881234")
BIZ, FAN = "k7q2mx4p", "r3t8wd2n"
ENVIOS: tuple[tuple[str, str, str | None, str], ...] = (
    # (hora, nome, celular; None = o do Lucas Ferreira, código do veículo)
    ("2026-10-07 10:15", CARLA[0], CARLA[1], BIZ),
    ("2026-10-07 10:40", CARLA[0], CARLA[1], BIZ),
    ("2026-10-07 11:00", CARLA[0], CARLA[1], FAN),
    ("2026-10-07 11:30", "Lucas F.", None, BIZ),
)
SEM_VITRINE = (
    "A vitrine da Moto Rápida não está aberta. Ponha a empresa no Completo (caso Mudança de "
    "plano (a)) antes do caso contato-site."
)


def _marca_de_um_minuto() -> str:
    """A marca do formulário como se a página estivesse aberta há um minuto."""
    emitida = vitrine_publica._agora_em_segundos() - 60
    return vitrine_publica._assinador().sign(f"{secrets.token_urlsafe(16)}.{emitida}")


def _enviar(nome: str, celular: str, codigo: str) -> None:
    dados: dict[str, Any] = {
        "nome": nome,
        "whatsapp": celular,
        "veiculo": codigo,
        "autorizo": True,
        "marca": _marca_de_um_minuto(),
        "site": "",
    }
    vitrine_publica.receber_contato(dados, lambda: True)


def simular_contatos(relogio: RelogioDoSeed) -> bool:
    """Os quatro envios e o "Assumir" da Bruna, no schema atual. Devolve se criou algo."""
    if Venda.objects.filter(contato_site_em__isnull=False).exists():
        return False
    if not selectors.vitrine_aberta():
        raise ErroDeNegocio("vitrine_fechada", SEM_VITRINE)
    lucas = Cliente.objects.get(nome="Lucas Ferreira").celular
    with usar_ator(ATOR_SISTEMA):
        for hora, nome, celular, codigo in ENVIOS:
            relogio.em(hora)
            with transaction.atomic():
                _enviar(nome, celular or lucas, codigo)
    relogio.em("2026-10-07 11:45")
    bruna = Usuario.objects.get(email="bruna@motorapida.com.br")
    venda = Venda.objects.get(
        contato_site_em__isnull=False, veiculo__na_vitrine__codigo=BIZ, interessado_celular=CARLA[1]
    )
    with como(bruna), transaction.atomic():
        services.assumir(venda, bruna)
    return True


def semear_contatos(subdominio: str, inicio: str) -> bool:
    empresa = Empresa.objects.get(subdominio=subdominio)
    with RelogioDoSeed(inicio) as relogio, tenant_context(empresa):
        return simular_contatos(relogio)
