"""T-525 leva 1 · achados da conferência do QA no painel da plataforma.

- Locações do detalhe e a 1ª locação da Visão geral da mesma fonte (`IMP-05`).
- "Cliente desde" no dia de São Paulo, e o seed com a data do relógio do seed.
- Os dias de teste só na empresa `em_teste` (`PLT-01`).
- Os textos dos eventos da plataforma e de usuário (`AUD-01`, `AUD-02`;
  `docs/regras/auditoria-e-lgpd.md`, "Textos dos eventos"). O Cache-Control do acesso de suporte
  está em `test_plt_07_suporte_pede_2fa_recente`.
"""

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.db import connection

from apps.auditoria.models import EventoAuditoria
from apps.auditoria.textos import texto
from apps.contas.textos import FORMATADORES as DE_USUARIO
from apps.plataforma import selectors, services
from apps.plataforma.models import Empresa, FaturaAssinatura, UsoEmpresa
from apps.plataforma.textos import FORMATADORES as DA_PLATAFORMA
from comum.auditoria import TipoAtor
from comum.estados import transicionar

from .test_t015_locacoes import cenario  # noqa: F401 - fixture

SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def _detalhe(pk: int) -> dict[str, Any]:
    """Como a view: a empresa com a situação anotada."""
    return selectors.detalhe_empresa(selectors.com_situacao().get(pk=pk))


# --- Item 2: locações do detalhe (IMP-05) ---


def _locacoes_total(cenario) -> int:  # noqa: F811
    return UsoEmpresa.objects.get(empresa=cenario.moto.empresa).locacoes_total


def test_imp_05_locacoes_do_detalhe_contam_a_primeira_locacao(
    cenario,  # noqa: F811
    django_capture_on_commit_callbacks,
):
    """A confirmação que marca `primeira_locacao` soma a locação no resumo; o rascunho não."""
    rascunho = cenario.criar()
    assert _locacoes_total(cenario) == 0
    with django_capture_on_commit_callbacks(execute=True):
        resposta = cenario.confirmar(rascunho["id"])
    assert resposta.status_code == 200, resposta.json()
    uso = UsoEmpresa.objects.get(empresa=cenario.moto.empresa)
    assert "primeira_locacao" in uso.passos_implantacao
    assert uso.locacoes_total == 1
    # A tarefa noturna conta de verdade e chega ao mesmo número.
    assert services.recalcular_uso(cenario.moto.empresa)["locacoes_total"] == 1


def test_imp_05_recalcular_corrige_o_total_de_locacoes(cenario):  # noqa: F811
    """Sem o `on_commit` (seed antigo, falha no meio), a correção noturna acerta o total."""
    cenario.confirmada()
    UsoEmpresa.objects.filter(empresa=cenario.moto.empresa).update(locacoes_total=0)
    services.recalcular_uso(cenario.moto.empresa)
    assert _locacoes_total(cenario) == 1
    connection.set_schema_to_public()
    assert _detalhe(cenario.moto.empresa.pk)["locacoes_total"] == 1


# --- Itens 3 e 4: cliente desde e dias de teste (PLT-01) ---


def test_plt_01_cliente_desde_no_dia_de_sao_paulo(criar_empresa):
    empresa = criar_empresa()
    connection.set_schema_to_public()
    # 07 out às 01:00 UTC ainda é 06 out em São Paulo.
    Empresa.objects.filter(pk=empresa.pk).update(
        criado_em=datetime(2026, 10, 7, 1, 0, tzinfo=ZoneInfo("UTC"))
    )
    assert str(_detalhe(empresa.pk)["cliente_desde"]) == "2026-10-06"


def test_plt_01_seed_grava_cliente_desde_pelo_relogio(criar_empresa):
    from seed.moto_rapida import _cliente_desde

    empresa = criar_empresa()
    connection.set_schema_to_public()
    _cliente_desde(empresa.subdominio, "2026-07-17 09:00")
    empresa = Empresa.objects.get(pk=empresa.pk)
    assert empresa.criado_em.astimezone(SAO_PAULO).date().isoformat() == "2026-07-17"


def test_plt_01_dias_de_teste_so_na_empresa_em_teste(criar_empresa, relogio):
    relogio.em("2026-10-07 09:00")
    empresa = criar_empresa()
    connection.set_schema_to_public()
    empresa = Empresa.objects.get(pk=empresa.pk)
    assert empresa.status == Empresa.Status.EM_TESTE
    assert _detalhe(empresa.pk)["teste"]["dias_restantes"] == 14
    transicionar(empresa, Empresa.Status.ATIVA, regra="PLT-01")
    teste = _detalhe(empresa.pk)["teste"]
    assert teste["dias_restantes"] is None
    assert teste["inicio"] is not None and teste["fim"] is not None  # a história fica


# --- Item 5: textos dos eventos (AUD-01, AUD-02) ---


def _evento(acao: str, **campos: Any) -> EventoAuditoria:
    return EventoAuditoria(
        acao=acao,
        categoria=campos.pop("categoria", "financeiro"),
        ator_tipo=TipoAtor.SISTEMA,
        ator_nome="Sistema",
        antes=campos.pop("antes", {}),
        depois=campos.pop("depois", {}),
        ocorrido_em=campos.pop("ocorrido_em", datetime(2026, 10, 7, 12, tzinfo=SAO_PAULO)),
        **campos,
    )


def _texto(acao: str, **campos: Any) -> tuple[str, str]:
    pronto = texto(_evento(acao, **campos), {})
    return pronto.resumo, pronto.detalhe


ACOES_DA_LISTA = [
    "empresa.solicitar_criacao", "empresa.dados_fiscais", "empresa.mudar_plano",
    "empresa.mudar_plano_recusado", "empresa.desfazer_mudanca_plano", "empresa.mudar_ciclo",
    "empresa.desfazer_ciclo", "empresa.pausar", "empresa.desistir_pausa", "empresa.voltar_pausa",
    "empresa.desfazer_cancelamento", "empresa.virar_cancelada", "empresa.avisar_apagamento",
    "empresa.apagar", "empresa.em_teste", "empresa.ativa", "empresa.inadimplente",
    "empresa.suspensa", "empresa.pausada", "empresa.cancelada",
    "fatura_assinatura.criar", "fatura_assinatura.pagar", "fatura_assinatura.cancelar",
    "fatura_assinatura.substituir", "fatura_assinatura.atrasar",
    "fatura_assinatura.emitir_cobranca", "fatura_assinatura.cancelar_cobranca",
    "fatura_assinatura.cobrar_cartao", "fatura_assinatura.cartao_recusado",
    "fatura_assinatura.mudar_valor", "fatura_assinatura.pedir_ligacao", "fatura_assinatura.regua",
    "assinatura.forma_pagamento", "assinatura.forma_ativa", "assinatura.forma_situacao",
    "assinatura.forma_encerrada", "assinatura.cartao_guardado", "conta_pagamento.criar",
    "compra.pedido", "compra.confirmar", "compra.liberar", "compra.criar_empresa",
    "compra.falhou", "compra.expirar", "compra.substituir",
    "usuario.entrar", "usuario.entrar_falhou", "usuario.destravar", "usuario.criar_dono",
    "usuario.ativar_2fa", "usuario.desativar_2fa", "usuario.redefinir_2fa",
    "usuario.usar_codigo_recuperacao", "usuario.novos_codigos_recuperacao",
    "usuario.trocar_senha", "usuario.pedir_redefinicao_senha", "usuario.redefinir_senha",
    "usuario.editar_meus_dados", "usuario.reenviar_convite", "usuario.cancelar_convite",
    "usuario.reativar_convite",
]  # fmt: skip


def test_aud_02_toda_acao_da_lista_tem_texto_proprio():
    assert set(ACOES_DA_LISTA) <= set(DA_PLATAFORMA) | set(DE_USUARIO)


@pytest.mark.parametrize("acao", ACOES_DA_LISTA)
def test_aud_02_nenhum_texto_tecnico(db, acao):
    """Sem "Usuário: entrar falhou" nem "o fatura assinatura": nem com o evento vazio."""
    depois = {"status": "pronto"} if acao == "compra.criar_empresa" else {}
    if acao == "assinatura.forma_situacao":
        depois = {"status": "recusada"}
    resumo, _ = _texto(acao, depois=depois)
    assert ":" not in resumo or resumo.startswith("Não mudou o plano:")
    assert "_" not in resumo and "fatura assinatura" not in resumo


def test_aud_02_fatura_com_codigo_valor_e_vencimento(relogio):
    relogio.em("2026-10-07 09:00")  # as datas do mesmo ano saem sem o ano
    assert _texto(
        "fatura_assinatura.criar",
        objeto_codigo="FAT-2209",
        depois={"valor_centavos": 19900, "vencimento": "2026-11-10"},
    ) == ("Gerou a fatura", "FAT-2209 · R$ 199,00 · vence 10 nov")
    assert _texto(
        "fatura_assinatura.pagar",
        objeto_codigo="FAT-2209",
        depois={"valor_centavos": 19900, "forma": "boleto"},
    ) == ("Registrou o pagamento da fatura", "FAT-2209 · R$ 199,00 · boleto")
    assert _texto(
        "fatura_assinatura.mudar_valor",
        objeto_codigo="FAT-2209",
        antes={"valor_centavos": 19900},
        depois={"valor_centavos": 14900},
        motivo="downgrade",
    ) == ("Mudou o valor da fatura", "FAT-2209 · R$ 199,00 → R$ 149,00 · motivo: downgrade")
    assert _texto(
        "fatura_assinatura.regua",
        objeto_codigo="FAT-2209",
        depois={"marco": "D0", "whatsapp": True},
    ) == ("Enviou lembrete de cobrança", "FAT-2209 · no dia do vencimento · e-mail e WhatsApp")


def test_aud_02_fatura_ficou_em_atraso_le_a_fatura(criar_empresa):
    empresa = criar_empresa()
    connection.set_schema_to_public()
    fatura = FaturaAssinatura.objects.filter(empresa=empresa).order_by("numero").first()
    assert fatura is not None
    resumo, detalhe = _texto(
        "fatura_assinatura.atrasar",
        objeto_id=fatura.pk,
        objeto_tipo="faturaassinatura",
        objeto_codigo=fatura.codigo,
        antes={"status": "aberta"},
        depois={"status": "atrasada"},
    )
    assert resumo == "Fatura ficou em atraso"
    assert detalhe.startswith(f"{fatura.codigo} · R$ ")
    assert "venceu " in detalhe


def test_aud_02_empresa_plano_ciclo_e_estado(relogio):
    relogio.em("2026-10-07 09:00")  # as datas do mesmo ano saem sem o ano
    assert _texto(
        "empresa.mudar_plano",
        antes={"plano": "Essencial"},
        depois={"plano": "Profissional", "vale_em": "2026-11-01"},
        motivo="pediu",
    ) == ("Mudou o plano", "Essencial → Profissional · a partir de 01 nov · motivo: pediu")
    assert _texto(
        "empresa.mudar_ciclo",
        antes={"ciclo": "mensal"},
        depois={"ciclo": "anual", "vale_em": "2026-10-17"},
    ) == ("Mudou o ciclo de cobrança", "Mensal → Anual · a partir de 17 out")
    assert _texto(
        "empresa.dados_fiscais",
        depois={"razao_social": {"alterado": True}, "endereco_uf": {}, "endereco_cep": {}},
    ) == ("Mudou os dados fiscais", "razão social, endereço")
    assert _texto("empresa.inadimplente", depois={"status": "inadimplente"}) == (
        "Ficou inadimplente",
        "",
    )
    assert _texto(
        "empresa.pausar", depois={"pausa_inicio": "2026-12-01", "pausada_ate": "2027-02-28"}
    ) == ("Pausou a assinatura", "de 01 dez a 28 fev 2027")


def test_aud_02_forma_e_compra_pelo_estado_novo(db):
    assert _texto("assinatura.forma_situacao", depois={"status": "pendente"})[0] == (
        "Forma de pagamento aguardando autorização"
    )
    assert _texto(
        "assinatura.forma_pagamento", antes={"forma": "boleto"}, depois={"forma": "cartao"}
    ) == (
        "Mudou a forma de pagamento",
        "Boleto → Cartão",
    )
    assert _texto(
        "assinatura.cartao_guardado", depois={"cartao_bandeira": "visa", "cartao_final": "4242"}
    ) == ("Guardou o cartão para as próximas faturas", "Visa final 4242")
    assert _texto("compra.criar_empresa", depois={"status": "criando"})[0] == (
        "Começou a criar a empresa do pedido"
    )
    assert _texto("compra.criar_empresa", depois={"status": "pronto"}, regra="PLT-16") == (
        "Criou a empresa pelo site",
        "cliente que voltou",
    )


@pytest.mark.parametrize(
    ("motivo", "resumo"),
    [
        ("senha", "Errou a senha"),
        ("código", "Errou o código das 2 etapas"),
        ("e-mail", "Tentou entrar com um e-mail que não existe"),
        ("desativado", "Tentou entrar com o acesso desativado"),
        ("convite pendente", "Tentou entrar sem ter aceitado o convite"),
        ("sem senha", "Tentou entrar sem ter aceitado o convite"),
        ("convite vencido", "Tentou entrar com o convite vencido"),
        ("sem autenticador", "Não conseguiu entrar"),
    ],
)
def test_aud_02_entrar_falhou_pelo_motivo(db, motivo, resumo):
    assert _texto(
        "usuario.entrar_falhou",
        categoria="seguranca",
        motivo=motivo,
        ip="177.84.10.22",
        depois={"canal": "painel"},
    ) == (resumo, "Painel · IP 177.84.x.x")


def test_aud_02_usuario_entrou_e_destravou(db):
    from apps.contas.models import Usuario

    assert _texto("usuario.entrar", depois={"canal": "admin"}) == ("Entrou", "Admin")
    assert _texto("usuario.entrar") == ("Entrou", "")  # na empresa, sem canal
    pessoa = Usuario.objects.create_user(
        "travado@giro.example", "x", nome="Travado", funcao_plataforma="suporte"
    )
    assert _texto("usuario.destravar", objeto_id=pessoa.pk, objeto_tipo="usuario") == (
        "Destravou o login",
        "travado@giro.example",
    )
    assert _texto("usuario.reenviar_convite", objeto_id=pessoa.pk, objeto_tipo="usuario") == (
        "Reenviou o convite",
        "Travado",
    )
    assert _texto("usuario.editar_meus_dados", depois={"nome": "x", "celular": "y"}) == (
        "Editou os próprios dados",
        "nome, celular",
    )
