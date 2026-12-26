"""`resumo` e `detalhe` dos eventos, prontos para a tela (docs/api/auditoria.md).

Primeiro vale o formatador que o app dono registrou em `comum.auditoria.registrar_formatador`;
depois, os daqui, que só leem o próprio evento (valores em `depois`, `motivo`); por fim, o
texto genérico "<verbo> <objeto> <código>" (`Criou a locação LOC-2856`).

O texto sai do evento como foi gravado: `antes` e `depois` já vêm classificados (ADR 0014), e
nada aqui lê dado pessoal completo.
"""

import re
from typing import Any

from django.db.models import Q
from django_tenants.utils import get_public_schema_name

from comum import auditoria
from comum.auditoria import Categoria, Texto
from comum.conexao import schema_atual
from comum.dinheiro import formatar_reais

from .models import EventoAuditoria

# objeto (prefixo da ação) → (artigo, nome)
OBJETOS: dict[str, tuple[str, str]] = {
    "acesso_suporte": ("o", "acesso de suporte"),
    "caixa": ("o", "caixa"),
    "categoria": ("a", "categoria"),
    "cliente": ("o", "cliente"),
    "cobranca": ("a", "cobrança"),
    "comissao": ("a", "comissão"),
    "configuracao": ("as", "configurações"),
    "conta_receber": ("a", "conta a receber"),
    "contrato": ("o", "contrato"),
    "credencial": ("a", "credencial"),
    "despesa": ("a", "despesa"),
    "documento_cliente": ("o", "documento do cliente"),
    "devolucao": ("a", "devolução"),
    "empresa": ("a", "empresa"),
    "exportacao": ("a", "exportação"),
    "filial": ("a", "filial"),
    "implantacao": ("a", "implantação"),
    "importacao": ("a", "importação"),
    "locacao": ("a", "locação"),
    "movimento_caixa": ("o", "movimento do caixa"),
    "pedido_aprovacao": ("o", "pedido de aprovação"),
    "pendencia_pagamento": ("a", "pendência de pagamento"),
    "plano": ("o", "plano"),
    "reembolso": ("o", "reembolso"),
    "renegociacao": ("a", "renegociação"),
    "sessao": ("a", "sessão"),
    "suporte": ("o", "suporte"),
    "usuario": ("o", "usuário"),
    "veiculo": ("o", "veículo"),
    "venda": ("a", "venda"),
    "vistoria": ("a", "vistoria"),
}

VERBOS: dict[str, str] = {
    "abrir": "Abriu",
    "aceitar_convite": "Aceitou o convite d",
    "alterar_filiais": "Alterou as filiais d",
    "alterar_perfil": "Alterou o perfil d",
    "alterar_permissoes": "Alterou as permissões d",
    "aprovar": "Aprovou",
    "ativar": "Ativou",
    "bloquear": "Bloqueou",
    "cadastrar": "Cadastrou",
    "cancelar": "Cancelou",
    "cancelar_assinado": "Cancelou",  # o contrato assinado da venda perdida (ADR 0042, item 6a)
    "cobrar": "Cobrou",
    "concluir": "Concluiu",
    "confirmar": "Confirmou",
    "convidar": "Convidou",
    "corrigir": "Corrigiu",
    "criar": "Criou",
    "desativar": "Desativou",
    "desbloquear": "Desbloqueou",
    "descartar": "Descartou",
    "editar": "Editou",
    "encerrar": "Encerrou",
    "estornar": "Estornou",
    "excluir": "Excluiu",  # cliente.excluir (CLI-13), documento_cliente.excluir
    "fechar": "Fechou",
    "inativar": "Inativou",
    "iniciar": "Iniciou",
    "lancar": "Lançou",
    "liberar": "Liberou",
    "pagar": "Registrou o pagamento d",
    "pedir": "Pediu",
    "reabrir": "Reabriu",
    "reativar": "Reativou",
    "recalcular": "Recalculou",
    "recusar": "Recusou",
    "reenviar": "Reenviou",
    "renegociar": "Renegociou",
    "renovar": "Renovou",
    "revogar": "Revogou",
    "substituir": "Substituiu",
    "transferir": "Transferiu",
}

PERFIS = {
    "administrador": "Administrador",
    "gerente": "Gerente",
    "vendedor": "Vendedor",
    "vistoriador": "Vistoriador",
    "financeiro": "Financeiro",
}
PERMISSOES_DO_SUPORTE = {"ver": "só ver", "ver_editar": "ver e editar"}
STATUS_DA_DESPESA = {
    "aguardando_aprovacao": "aguardando gerente",
    "a_pagar": "a pagar",
    "paga": "pago no caixa",
}


def _objeto(prefixo: str) -> tuple[str, str]:
    return OBJETOS.get(prefixo, ("o", prefixo.replace("_", " ")))


def generico(evento: EventoAuditoria) -> Texto:
    prefixo, _, verbo = evento.acao.partition(".")
    artigo, nome = _objeto(prefixo)
    codigo = f" {evento.objeto_codigo}" if evento.objeto_codigo else ""
    texto_verbo = VERBOS.get(verbo)
    if texto_verbo is None:
        # Transição sem ação própria (`locacao.ativa`): o objeto e o novo estado.
        resumo = f"{nome[0].upper()}{nome[1:]}{codigo}: {verbo.replace('_', ' ')}"
    elif texto_verbo.endswith(" d"):  # "Alterou o perfil d" + "o usuário"
        resumo = f"{texto_verbo}{artigo} {nome}{codigo}"
    else:
        resumo = f"{texto_verbo} {artigo} {nome}{codigo}"
    return Texto(resumo, evento.motivo)


def _valor(evento: EventoAuditoria, campo: str = "valor_centavos") -> str:
    valor = evento.depois.get(campo)
    return formatar_reais(valor) if isinstance(valor, int) else ""


def _juntar(*partes: str) -> str:
    return " · ".join(p for p in partes if p)


# --- Financeiro (as ações da T-017; o app pode registrar as próprias) ---


def _sangria(evento: EventoAuditoria, apoio: dict[str, Any]) -> Texto:
    """FIN-07: o detalhe é o caixa de onde saiu o dinheiro (T-150)."""
    filiais = apoio.setdefault("filiais", {})
    if evento.filial_id is not None and evento.filial_id not in filiais:
        filiais.update(auditoria.consultar("filiais", {evento.filial_id}))
    nome = filiais.get(evento.filial_id) if evento.filial_id is not None else None
    detalhe = f"Caixa da {nome}" if nome else str(evento.depois.get("descricao", ""))
    return Texto(f"Fez sangria de {_valor(evento)}", detalhe)


def _movimento(evento: EventoAuditoria, _: dict[str, Any]) -> Texto:
    tipo = evento.acao.partition(".")[2]
    rotulo = {"entrada": "entrada", "saida": "saída", "estornar": "estorno"}.get(tipo, tipo)
    return Texto(
        f"Registrou {rotulo} de {_valor(evento)} no caixa",
        str(evento.depois.get("descricao", "")),
    )


def _abrir_caixa(evento: EventoAuditoria, _: dict[str, Any]) -> Texto:
    troco = _valor(evento, "troco_centavos")
    return Texto(f"Abriu o caixa com troco de {troco}" if troco else "Abriu o caixa")


def _despesa(evento: EventoAuditoria, _: dict[str, Any]) -> Texto:
    status = STATUS_DA_DESPESA.get(str(evento.depois.get("status", "")), "")
    return Texto(
        f"Lançou despesa de {_valor(evento)}",
        _juntar(str(evento.depois.get("descricao", "")), status),
    )


# --- Pessoas e acesso ---


def _convidar(evento: EventoAuditoria, _: dict[str, Any]) -> Texto:
    nome = str(evento.depois.get("nome", "")) or "uma pessoa"
    return Texto(f"Convidou {nome}", PERFIS.get(str(evento.depois.get("perfil", "")), ""))


def _copiar_link_convite(evento: EventoAuditoria, _: dict[str, Any]) -> Texto:
    """USR-01 (T-250): o evento não tem o link nem o token."""
    return Texto("Copiou o link do convite")


def _fixo(resumo: str) -> auditoria.Formatador:
    """Texto sem detalhe: os eventos de link (T-411) não têm o link nem o token."""
    return lambda _evento, _apoio: Texto(resumo)


def _bloqueio(evento: EventoAuditoria, apoio: dict[str, Any]) -> Texto:
    motivo = evento.motivo or "tentativas erradas"
    emails = apoio.setdefault("emails", {})
    if evento.objeto_id is not None and evento.objeto_id not in emails:
        emails.update(auditoria.consultar("emails_de_usuarios", {evento.objeto_id}))
    email = emails.get(evento.objeto_id, "") if evento.objeto_id is not None else ""
    de_quem = f" de {email}" if email else ""
    ip = mascarar_ip_curto(evento.ip) if evento.ip else ""
    return Texto(f"Login bloqueado após {motivo}{de_quem}", _juntar(evento.regra, ip))


def _reconfirmar_2fa(evento: EventoAuditoria, _: dict[str, Any]) -> Texto:
    """USR-02 (ADR 0032): o evento não tem o código."""
    if evento.acao.endswith("_falhou"):
        return Texto("Errou o código do autenticador", evento.motivo)
    return Texto("Confirmou o código do autenticador")


def mascarar_ip_curto(ip: str) -> str:
    """`177.84.10.22` vira `177.84.x.x`, como a tela da plataforma mostra."""
    partes = ip.split(".")
    if len(partes) == 4:
        return f"{partes[0]}.{partes[1]}.x.x"
    return ip.split(":")[0] + ":…"


# --- Suporte (AUD-03, PLT-07) ---


def _id_do_acesso(evento: EventoAuditoria) -> int | None:
    if evento.objeto_tipo == "acessosuporte":
        return evento.objeto_id
    return evento.acesso_suporte_id


def _acesso(evento: EventoAuditoria, apoio: dict[str, Any]) -> dict[str, Any]:
    id_acesso = _id_do_acesso(evento)
    if id_acesso is None:
        return {}
    acessos = apoio.setdefault("acessos_suporte", {})
    if id_acesso not in acessos:
        acessos.update(auditoria.consultar("acessos_suporte", {id_acesso}))
    return dict(acessos.get(id_acesso) or {})


def _entrar(evento: EventoAuditoria, apoio: dict[str, Any]) -> Texto:
    acesso = _acesso(evento, apoio)
    permissao = PERMISSOES_DO_SUPORTE.get(str(evento.depois.get("permissao", "")), "")
    return Texto(
        "Entrou como suporte", _juntar(evento.motivo or acesso.get("motivo", ""), permissao)
    )


def _alteracoes(evento: EventoAuditoria) -> str:
    """Escritas feitas durante o acesso. Só a empresa tem esse rastro (ADR 0010, item 6)."""
    id_acesso = _id_do_acesso(evento)
    if schema_atual() == get_public_schema_name() or id_acesso is None:
        return ""
    quantas = (
        EventoAuditoria.objects.filter(acesso_suporte_id=id_acesso)
        .filter(~Q(categoria=auditoria.Categoria.SUPORTE))
        .count()
    )
    if quantas == 0:
        return "nenhuma alteração"
    return "1 alteração" if quantas == 1 else f"{quantas} alterações"


def _duracao(acesso: dict[str, Any], evento: EventoAuditoria) -> str:
    inicio = acesso.get("inicio")
    if inicio is None:
        return ""
    minutos = max(0, int((evento.ocorrido_em - inicio).total_seconds() // 60))
    return f"{minutos} min"


def _terminar(resumo: str) -> auditoria.Formatador:
    def formatar(evento: EventoAuditoria, apoio: dict[str, Any]) -> Texto:
        acesso = _acesso(evento, apoio)
        permissao = PERMISSOES_DO_SUPORTE.get(str(acesso.get("permissao", "")), "")
        return Texto(resumo, _juntar(_duracao(acesso, evento), permissao, _alteracoes(evento)))

    return formatar


def _bloqueio_do_suporte(evento: EventoAuditoria, _: dict[str, Any]) -> Texto:
    bloqueou = bool(evento.depois.get("suporte_bloqueado"))
    resumo = "Bloqueou o acesso do suporte" if bloqueou else "Liberou o acesso do suporte"
    return Texto(resumo, evento.motivo)


def _decisao_do_pedido(evento: EventoAuditoria, _: dict[str, Any]) -> Texto | None:
    """APR-09 e APR-10 (T-250): o administrador decidiu o próprio pedido. Sem a marca, o texto
    genérico ("Aprovou o pedido de aprovação")."""
    if not evento.depois.get("decidido_pelo_solicitante"):
        return None
    aprovou = evento.acao.endswith(".aprovar")
    return Texto(
        "Aprovou o próprio pedido" if aprovou else "Recusou o próprio pedido", evento.motivo
    )


def _editar_filial(evento: EventoAuditoria, apoio: dict[str, Any]) -> Texto | None:
    """DEV-01 (T-201): "Mudou o preço do litro", "Filial Centro · R$ 5,50 → R$ 5,90"."""
    if "preco_litro_centavos" not in evento.depois:
        return None
    filiais = apoio.setdefault("filiais", {})
    if evento.objeto_id is not None and evento.objeto_id not in filiais:
        filiais.update(auditoria.consultar("filiais", {evento.objeto_id}))
    nome = filiais.get(evento.objeto_id, "")
    antes, depois = evento.antes.get("preco_litro_centavos"), evento.depois["preco_litro_centavos"]
    valores = " → ".join(
        formatar_reais(v) if isinstance(v, int) else "sem preço" for v in (antes, depois)
    )
    return Texto("Mudou o preço do litro", _juntar(str(nome), valores))


def _do_evento(evento: EventoAuditoria, campo: str) -> str:
    return str((evento.depois or {}).get(campo) or "").strip()


def _veiculo_da_venda(com: str, sem: str) -> auditoria.Formatador:
    """AUD-01 (T-543): "Reservou o veículo RTA-2C55 para a VEN-0177". O evento anterior à
    T-543 não guarda a placa nem a venda: sai `sem`."""

    def montar(evento: EventoAuditoria, _: dict[str, Any]) -> Texto:
        placa, codigo = _do_evento(evento, "placa"), _do_evento(evento, "origem_codigo")
        return Texto(com.format(placa=placa, codigo=codigo) if placa and codigo else sem)

    return montar


def _gerar_contrato(evento: EventoAuditoria, _: dict[str, Any]) -> Texto:
    """AUD-01 (T-543): "Gerou o contrato da VEN-0177", com o código do contrato quando houver."""
    origem = _do_evento(evento, "origem_codigo")
    contrato = f"o contrato {evento.objeto_codigo}" if evento.objeto_codigo else "o contrato"
    return Texto(f"Gerou {contrato} da {origem}" if origem else f"Gerou {contrato}")


def _rotina_fipe(evento: EventoAuditoria, _: dict[str, Any]) -> Texto:
    """AUD-01 (T-543): o lote da rotina da FIPE (ADR 0038, item 6), com o mês e as placas."""
    depois = evento.depois or {}
    veiculos = [v for v in depois.get("veiculos") or [] if isinstance(v, dict)]
    ano, _sep, mes = str(depois.get("mes") or "").partition("-")
    quando = f" de {mes}/{ano}" if ano and mes else ""
    quantos = f"{len(veiculos)} {'veículo' if len(veiculos) == 1 else 'veículos'}"
    placas = ", ".join(str(v.get("placa", "")) for v in veiculos if v.get("placa"))
    return Texto(f"Rotina da FIPE: referência{quando} atualizada em {quantos}", placas)


DESTE_APP: dict[str, auditoria.Formatador] = {
    "veiculo.referencia_fipe_rotina": _rotina_fipe,
    "veiculo.reservar_para_venda": _veiculo_da_venda(
        "Reservou o veículo {placa} para a {codigo}", "Reservou o veículo para uma venda"
    ),
    "veiculo.soltar_da_venda": _veiculo_da_venda(
        "Liberou o veículo {placa} da {codigo}", "Liberou o veículo da venda"
    ),
    "contrato.gerar": _gerar_contrato,
    "filial.editar": _editar_filial,
    "movimento_caixa.sangria": _sangria,
    "movimento_caixa.entrada": _movimento,
    "movimento_caixa.saida": _movimento,
    "movimento_caixa.estornar": _movimento,
    "caixa.abrir": _abrir_caixa,
    "despesa.lancar": _despesa,
    "usuario.convidar": _convidar,
    "usuario.copiar_link_convite": _copiar_link_convite,
    "contrato.copiar_link": _fixo("Copiou o link para assinar o contrato"),
    "devolucao.copiar_link_recibo": _fixo("Copiou o link do recibo"),
    "devolucao.recibo_aberto": _fixo("O cliente abriu o recibo pelo link"),
    "pedido_aprovacao.aprovar": _decisao_do_pedido,
    "pedido_aprovacao.recusar": _decisao_do_pedido,
    "usuario.bloqueado": _bloqueio,
    "usuario.reconfirmar_2fa": _reconfirmar_2fa,
    "usuario.reconfirmar_2fa_falhou": _reconfirmar_2fa,
    "suporte.entrar": _entrar,
    "suporte.link_usado": _fixo("Entrou pelo link do suporte"),
    "suporte.link_reusado": _fixo("Tentou abrir de novo um link de suporte já usado"),
    "suporte.sair": _terminar("Saiu do modo suporte"),
    "suporte.encerrar": _terminar("O acesso de suporte terminou no prazo"),
    "suporte.revogar": _terminar("Revogou o acesso do suporte"),
    "suporte.bloquear": _bloqueio_do_suporte,
    "suporte.liberar": _bloqueio_do_suporte,
}


def texto(evento: EventoAuditoria, apoio: dict[str, Any]) -> Texto:
    funcao = auditoria.formatador(evento.acao) or DESTE_APP.get(evento.acao)
    if funcao is not None:
        pronto = funcao(evento, apoio)
        if pronto is not None:
            return pronto
    return generico(evento)


# --- Frase curta da Atividade recente (USR-17; A-3 da Segurança no #859) ---
#
# Lista fechada, um formatador por ação: verbo no passado, minúsculo, sem o nome de quem fez e
# sem valor em dinheiro, custo, margem, preço, CPF, CNH nem nome de cliente. Pode levar o código
# legível (LOC-2856) e o nome de funcionário. Ação fora da lista sai pela frase da categoria,
# nunca pelo `resumo` da auditoria, que traz valores ("Fez sangria de R$ 500,00"). Os apps de
# cima registram as suas em `comum.auditoria.registrar_frase_curta` (as de `contas`, com o
# navegador do "entrou pelo Chrome").

FRASES_DA_CATEGORIA: dict[str, str] = {
    Categoria.FINANCEIRO: "fez uma alteração no financeiro",
    Categoria.OPERACAO: "fez uma alteração na operação",
    Categoria.CONFIGURACOES: "mudou as configurações",
    Categoria.SEGURANCA: "fez uma ação de segurança",
}
FRASE_SEM_CATEGORIA = "fez uma alteração"


def _com_codigo(frase: str, sem_codigo: str) -> auditoria.FraseCurta:
    """`frase` com `{codigo}`; sem código legível no evento, `sem_codigo`."""

    def montar(evento: EventoAuditoria, _: dict[str, Any]) -> str:
        codigo = evento.objeto_codigo or ""
        return frase.format(codigo=codigo) if _CODIGO_LEGIVEL.match(codigo) else sem_codigo

    return montar


def _frase(texto_fixo: str) -> auditoria.FraseCurta:
    return lambda _evento, _apoio: texto_fixo


def _frase_convidar(evento: EventoAuditoria, _: dict[str, Any]) -> str:
    """Nome de funcionário pode aparecer (o convidado é da equipe)."""
    nome = str(evento.depois.get("nome", "")).strip()
    return f"convidou {nome}" if nome else "convidou uma pessoa"


# Só o código legível de sempre (LOC-2856, VEN-0177, OS-118, FAT-2209): placa, nome ou documento
# que algum evento guarde como código não entram na frase.
_CODIGO_LEGIVEL = re.compile(r"^[A-Z]{2,4}-\d{2,6}$")

FRASES_CURTAS: dict[str, auditoria.FraseCurta] = {
    "usuario.convidar": _frase_convidar,
    "locacao.criar": _com_codigo("criou a locação {codigo}", "criou uma locação"),
    "locacao.confirmar": _com_codigo("confirmou a locação {codigo}", "confirmou uma locação"),
    "locacao.retirada": _com_codigo("registrou a retirada da {codigo}", "registrou uma retirada"),
    "locacao.renovar": _com_codigo("renovou a {codigo}", "renovou uma locação"),
    "locacao.encerrar": _com_codigo("encerrou a {codigo}", "encerrou uma locação"),
    "locacao.editar": _com_codigo("editou a {codigo}", "editou uma locação"),
    "venda.criar": _com_codigo("criou a venda {codigo}", "criou uma venda"),
    "venda.enviar_proposta": _com_codigo("enviou a proposta da {codigo}", "enviou uma proposta"),
    "venda.concluir": _com_codigo("concluiu a venda {codigo}", "concluiu uma venda"),
    "pedido_aprovacao.pedir": _frase("pediu uma aprovação"),
    "pedido_aprovacao.aprovar": _frase("aprovou um pedido"),
    "pedido_aprovacao.recusar": _frase("recusou um pedido"),
    "caixa.abrir": _frase("abriu o caixa"),
    "caixa.fechar": _frase("fechou o caixa"),
    "caixa.fechar_com_diferenca": _frase("fechou o caixa"),
    "caixa.fechar_sem_conferencia": _frase("fechou o caixa"),
    "despesa.lancar": _frase("lançou uma despesa"),
    "despesa.aprovar": _frase("aprovou uma despesa"),
    "despesa.pagar": _frase("pagou uma despesa"),
    "cliente.editar": _frase("editou um cliente"),
    "movimentacao.iniciar": _frase("iniciou uma movimentação"),
    "movimentacao.concluir": _frase("concluiu uma movimentação"),
}


def frase_curta(evento: EventoAuditoria, apoio: dict[str, Any]) -> str:
    funcao = auditoria.frases_curtas().get(evento.acao) or FRASES_CURTAS.get(evento.acao)
    if funcao is not None:
        return funcao(evento, apoio)
    return FRASES_DA_CATEGORIA.get(str(evento.categoria), FRASE_SEM_CATEGORIA)


# --- Tom da linha (T-201, `auditoria.md`) ---

# Ações que pedem o selo de perigo. No MVP, só o login bloqueado (USR-06, PLT-08).
ACOES_PERIGO = frozenset({"usuario.bloqueado"})
CATEGORIAS_INFO = frozenset({"configuracoes", "seguranca"})


def tom(evento: EventoAuditoria) -> str | None:
    """`alerta` no que o suporte fez (AUD-03), `perigo` nas `ACOES_PERIGO`, `info` no resto de
    configurações e segurança, `null` no resto. A tela não escolhe tom.

    "Ligado a um acesso de suporte" é o mesmo critério do campo `suporte` da linha: também o
    evento de categoria `suporte` cujo objeto é o acesso, como o `suporte.entrar` do `public`,
    gravado com o atendente como usuário (T-525, leva 1)."""
    if (
        evento.acesso_suporte_id is not None
        or evento.ator_tipo == "suporte"
        or (evento.categoria == "suporte" and evento.objeto_tipo == "acessosuporte")
    ):
        return "alerta"
    if evento.acao in ACOES_PERIGO:
        return "perigo"
    if evento.categoria in CATEGORIAS_INFO:
        return "info"
    return None
