"""T-536 (hotfix): a matriz da empresa recém-criada aparece no campo Filial do veículo.

A empresa nasce pelo serviço de criar empresa (compra pública, Django Admin, painel), sem
filial; a matriz nasce no assistente de implantação (`POST /api/filiais/`, FIL-01). O campo
Filial da tela de novo veículo lê `filiais` do `GET /api/auth/eu/`. Este teste prova que a API
já devolve a matriz logo depois de criada; o defeito estava na tela, que não refazia o `eu`
(`frontend/src/lib/filial.test.ts`).
"""

from typing import Any

from django_tenants.utils import tenant_context

from apps.contas.models import Usuario
from apps.contas.selectors import dados_do_eu
from apps.filiais import services as filiais_services
from apps.filiais.selectors import filiais_do_usuario
from seed.moto_rapida import CENTRO


def test_fil_01_matriz_da_empresa_recem_criada_entra_no_eu_do_administrador(
    criar_empresa: Any,
) -> None:
    empresa = criar_empresa()
    with tenant_context(empresa):
        mariana = Usuario.objects.get(email="mariana@motorapida.com.br")
        assert dados_do_eu(mariana, empresa)["filiais"] == []  # nasce sem filial

        matriz = filiais_services.criar_filial({**CENTRO, "matriz": True}, mariana)

        assert matriz.matriz and matriz.ativo
        assert filiais_do_usuario(mariana) == {matriz.pk}
        assert dados_do_eu(mariana, empresa)["filiais"] == [
            {"id": matriz.pk, "nome": "Filial Centro", "nome_curto": "Centro"}
        ]
