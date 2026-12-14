"""T-538: achados baixos da conferência do QA (`docs/qa/conferencia-T-538.md`, #897).

- Achado 2 (parte do backend): o aviso novo do sino, da locadora e do painel, nasce com a hora do
  relógio do Giro (a data simulada), não com a da gravação.
- Achado 3: a linha do cartão do pé do menu usa o nome da filial ("Gerente · Filial Centro").
- Achado 4: o seed tem o celular da Mariana e o convite do João em 06 out, feito por ela.
- Achado 5: o texto do `usuario.editar_meus_dados` usa os nomes dos campos da tela.
"""

from datetime import date
from types import SimpleNamespace
from typing import Any

from django.db import connection
from django.utils import timezone
from django_tenants.utils import schema_context, tenant_context

from apps.auditoria.models import EventoAuditoria
from apps.auditoria.selectors import atividade_de
from apps.auditoria.textos import frase_curta
from apps.contas import selectors
from apps.contas.models import Usuario
from apps.contas.textos import editar_meus_dados
from apps.notificacoes.models import Notificacao
from apps.notificacoes.services import avisar
from apps.plataforma import avisos
from apps.plataforma.models import AvisoEquipe, Empresa
from comum.auditoria import Texto

from .test_t127_seed import _seed_do_modulo, semeado  # noqa: F401 - fixtures

FILIAL = {"id": 1, "nome": "Filial Centro", "nome_curto": "Centro"}


def test_usr_10_cartao_linha_com_o_nome_da_filial():
    """Achado 3 (CA-538-02): uma filial, o nome dela; o nome curto fica para o campo Filiais."""
    gerente: Any = SimpleNamespace(perfil="gerente")
    assert selectors.linha_do_cartao(gerente, "Gerente", [FILIAL]) == "Gerente · Filial Centro"
    vendedora: Any = SimpleNamespace(perfil="vendedor")
    assert selectors.linha_do_cartao(vendedora, "Vendedora", [FILIAL]) == (
        "Vendedora · Filial Centro"
    )
    assert selectors.rotulo_das_filiais(gerente, [FILIAL]) == "Centro"


def test_usr_11_texto_do_editar_meus_dados_com_os_nomes_da_tela():
    """Achado 5 (CA-538-06 e CA-538-25), sem os valores."""
    apelido: Any = SimpleNamespace(depois={"apelido": {"alterado": True}, "celular": {}})
    assert editar_meus_dados(apelido, {}) == Texto(
        "Editou os próprios dados", "Como prefere ser chamada, Celular"
    )
    forma: Any = SimpleNamespace(depois={"forma_de_tratamento": {"alterado": True}})
    assert editar_meus_dados(forma, {}).detalhe == "Forma de tratamento"


def test_usr_17_seed_celular_da_mariana_e_convite_do_joao_em_06_out(semeado):  # noqa: F811
    """Achado 4 ("Meu perfil da Mariana em 07 out"): celular (85) 99812-4410 e o evento
    "convidou João Silva" em 06 out, feito pela Mariana."""
    moto = Empresa.objects.get(subdominio="motorapida")
    with tenant_context(moto):
        mariana = Usuario.objects.get(email="mariana@motorapida.com.br")
        joao = Usuario.objects.get(email="joao@motorapida.com.br")
        assert mariana.celular == "85998124410"
        convite = EventoAuditoria.objects.get(acao="usuario.convidar", objeto_id=joao.pk)
        assert (convite.ator_tipo, convite.ator_id) == ("usuario", mariana.pk)
        assert timezone.localtime(convite.ocorrido_em).date() == date(2026, 10, 6)
        frase = frase_curta(convite, {})
        # Os preços da frota de 07 out são do Rodrigo, não dela: a atividade da Mariana começa
        # pelo convite de 06 out (a linha "entrou" vem com o login de quem confere).
        atividade = atividade_de(mariana.pk)
        rodrigo = Usuario.objects.get(email="rodrigo@motorapida.com.br")
        precos = EventoAuditoria.objects.filter(
            acao="veiculo.precos_salvar", ocorrido_em__date=date(2026, 10, 7)
        )
        atores = set(precos.values_list("ator_id", flat=True))
    connection.set_schema_to_public()
    assert frase == "convidou João Silva"
    assert atores == {rodrigo.pk}
    assert "convidou João Silva" in [item["frase"] for item in atividade[:2]]
    assert "fez uma alteração na operação" not in [item["frase"] for item in atividade[:2]]


def test_aut_22_aviso_novo_com_a_hora_do_relogio_do_giro(semeado, relogio):  # noqa: F811
    """Achado 2: com o relógio em 08 out, o aviso da locadora e o do painel nascem em 08 out,
    não no dia de verdade da gravação."""
    agora = relogio.em("2026-10-08 09:15")
    moto = Empresa.objects.get(subdominio="motorapida")
    with tenant_context(moto):
        rodrigo = Usuario.objects.get(email="rodrigo@motorapida.com.br")
        avisar([rodrigo.pk], tipo="teste", titulo="Aviso de teste")
        aviso = Notificacao.objects.filter(destinatario=rodrigo, tipo="teste").get()
        assert aviso.criado_em == agora
    connection.set_schema_to_public()

    with schema_context("public"):
        avisos.compra_espera(SimpleNamespace(pk=99, nome_exibicao="Frota Norte"), falhou=True)
        do_painel = AvisoEquipe.objects.filter(chave="compra_espera:99:falha").get()
        assert do_painel.criado_em == agora
