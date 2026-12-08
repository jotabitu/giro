# ruff: noqa: F811 - as fixtures importadas voltam como parâmetro dos testes
"""T-526: as fotos do seed andam junto com a cópia semeada do banco.

O seed roda uma vez por worker; o armazenamento falso em memória não volta com a transação. Um
teste que apaga o prefixo `motorapida/` (AUD-08) não pode levar as fotos dos testes seguintes,
que leem a mesma linha de `FotoVeiculo` da cópia (o PDF do mostruário quebrava no CI da develop,
runs 47835522298 e 47837770035). Os testes deste arquivo rodam na ordem em que estão escritos.
"""

from django_tenants.utils import tenant_context

from apps.plataforma.models import Empresa
from apps.veiculos.models import FotoVeiculo
from comum import arquivos

from .test_t127_seed import _seed_do_modulo, semeado  # noqa: F401 - fixtures


def _fotos_do_seed() -> list[str]:
    with tenant_context(Empresa.objects.get(subdominio="motorapida")):
        return [str(nome) for nome in FotoVeiculo.objects.values_list("arquivo", flat=True)]


def test_t526_fotos_do_seed_estao_no_armazenamento(semeado):
    fotos = _fotos_do_seed()
    assert fotos
    assert all(arquivos.provedor().existe(foto) for foto in fotos)


def test_t526_teste_que_apaga_o_prefixo_da_empresa(semeado):
    assert arquivos.apagar_arquivos_da_empresa("motorapida") >= len(_fotos_do_seed())
    assert not any(arquivos.provedor().existe(foto) for foto in _fotos_do_seed())


def test_t526_fotos_voltam_no_teste_seguinte(semeado):
    fotos = _fotos_do_seed()
    assert fotos
    assert all(arquivos.provedor().ler(foto) for foto in fotos)
