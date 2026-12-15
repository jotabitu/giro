"""Textos da auditoria das ações de usuário e acesso (`AUD-01`, `AUD-02`), os mesmos na
auditoria da plataforma e na da empresa (`docs/regras/auditoria-e-lgpd.md`, "Textos dos
eventos", "Usuário e acesso"). Registrados no `ready()` por `comum.auditoria.registrar_formatador`.

O detalhe nunca leva senha, código, token nem o autenticador: só o que o evento já guarda.
"""

from collections.abc import Callable
from typing import Any

from apps.auditoria.textos import mascarar_ip_curto
from comum.auditoria import Formatador, Texto

from .models import Usuario

CANAIS = {"painel": "Painel", "admin": "Admin"}

# `usuario.entrar_falhou`: o resumo pelo motivo gravado no login (acesso, plataforma e Admin).
FALHAS_DE_ENTRADA = {
    "senha": "Errou a senha",
    "código": "Errou o código das 2 etapas",
    "e-mail": "Tentou entrar com um e-mail que não existe",
    "desativado": "Tentou entrar com o acesso desativado",
    "convite pendente": "Tentou entrar sem ter aceitado o convite",
    "sem senha": "Tentou entrar sem ter aceitado o convite",
    "convite vencido": "Tentou entrar com o convite vencido",
}
FALHA_SEM_TEXTO = "Não conseguiu entrar"

# Nome do campo na tela "Meus dados" (sem o valor), como no CA-538-06 e no CA-538-25 (achado 5
# da conferência da T-538). O apelido leva sempre "Como prefere ser chamada", qualquer que seja
# a forma de tratamento: o texto da auditoria não revela a escolha da pessoa (USR-11).
CAMPOS_DOS_MEUS_DADOS = {
    "nome": "Nome",
    "forma_de_tratamento": "Forma de tratamento",
    "apelido": "Como prefere ser chamada",
    "email": "E-mail",
    "celular": "Celular",
}


def _juntar(*partes: str) -> str:
    return " · ".join(p for p in partes if p)


def _motivo(evento: Any) -> str:
    return f"motivo: {evento.motivo}" if evento.motivo else ""


def _canal(evento: Any) -> str:
    """Só a plataforma grava o canal (ADR 0046): na empresa, nada."""
    return CANAIS.get(str(evento.depois.get("canal", "")), "")


def _do_usuario(campo: str) -> Callable[[Any, dict[str, Any]], str]:
    def ler(evento: Any, apoio: dict[str, Any]) -> str:
        if evento.objeto_id is None:
            return ""
        cache = apoio.setdefault(f"usuarios_{campo}", {})
        if evento.objeto_id not in cache:
            cache.update(Usuario.objects.filter(pk=evento.objeto_id).values_list("pk", campo))
        return str(cache.get(evento.objeto_id) or "")

    return ler


_email = _do_usuario("email")
_nome = _do_usuario("nome")


def entrar(evento: Any, _: dict[str, Any]) -> Texto:
    return Texto("Entrou", _canal(evento))


def entrar_falhou(evento: Any, _: dict[str, Any]) -> Texto:
    resumo = FALHAS_DE_ENTRADA.get(evento.motivo, FALHA_SEM_TEXTO)
    ip = f"IP {mascarar_ip_curto(evento.ip)}" if evento.ip else ""
    return Texto(resumo, _juntar(_canal(evento), ip))


def _com_email(resumo: str) -> Formatador:
    return lambda evento, apoio: Texto(resumo, _email(evento, apoio))


def _com_nome(resumo: str) -> Formatador:
    return lambda evento, apoio: Texto(resumo, _nome(evento, apoio))


def _fixo(resumo: str) -> Formatador:
    return lambda _evento, _apoio: Texto(resumo)


def _com_motivo(resumo: str) -> Formatador:
    return lambda evento, _apoio: Texto(resumo, _motivo(evento))


def editar_meus_dados(evento: Any, _: dict[str, Any]) -> Texto:
    campos = [CAMPOS_DOS_MEUS_DADOS[c] for c in CAMPOS_DOS_MEUS_DADOS if c in evento.depois]
    return Texto("Editou os próprios dados", ", ".join(campos))


FORMATADORES: dict[str, Formatador] = {
    "usuario.entrar": entrar,
    "usuario.entrar_falhou": entrar_falhou,
    "usuario.destravar": _com_email("Destravou o login"),
    "usuario.criar_dono": _com_email("Criou a conta de dono da plataforma"),
    "usuario.ativar_2fa": _fixo("Ativou as 2 etapas"),
    "usuario.desativar_2fa": _com_motivo("Desativou as 2 etapas"),
    "usuario.redefinir_2fa": _com_motivo("Redefiniu as 2 etapas"),
    "usuario.usar_codigo_recuperacao": _fixo("Entrou com um código de recuperação"),
    "usuario.novos_codigos_recuperacao": _fixo("Gerou novos códigos de recuperação"),
    "usuario.trocar_senha": _fixo("Trocou a senha"),
    "usuario.pedir_redefinicao_senha": _fixo("Pediu para redefinir a senha"),
    "usuario.redefinir_senha": _fixo("Redefiniu a senha"),
    "usuario.editar_meus_dados": editar_meus_dados,
    "usuario.reenviar_convite": _com_nome("Reenviou o convite"),
    "usuario.cancelar_convite": _com_nome("Cancelou o convite"),
    "usuario.reativar_convite": _com_nome("Reativou o convite"),
    "usuario.trocar_foto": _fixo("Trocou a foto"),
    "usuario.remover_foto": _fixo("Removeu a foto"),
    "usuario.trocar_autenticador": _fixo("Trocou o aparelho das 2 etapas"),
    "usuario.pedir_troca_email": _fixo("Pediu para trocar o e-mail de acesso"),
    "usuario.cancelar_troca_email": _fixo("Cancelou a troca do e-mail de acesso"),
    "usuario.trocar_email": _fixo("Trocou o e-mail de acesso"),
}


# --- Frase curta da Atividade recente (USR-17, A-3): só o que o próprio evento diz ---


def _frase_entrar(evento: Any, _: dict[str, Any]) -> str:
    from .sessoes import navegador_do_user_agent

    navegador = navegador_do_user_agent(evento.aparelho or "")
    return f"entrou pelo {navegador}" if navegador else "entrou"


def _frase_fixa(frase: str) -> Callable[[Any, dict[str, Any]], str]:
    return lambda _evento, _apoio: frase


def _frase_com_nome(modelo: str, sem_nome: str) -> Callable[[Any, dict[str, Any]], str]:
    """Nome de funcionário pode aparecer na frase (o objeto é alguém da equipe)."""

    def montar(evento: Any, apoio: dict[str, Any]) -> str:
        nome = _nome(evento, apoio).strip()
        return modelo.format(nome=nome) if nome else sem_nome

    return montar


FRASES_CURTAS: dict[str, Callable[[Any, dict[str, Any]], str]] = {
    "usuario.entrar": _frase_entrar,
    "usuario.editar_meus_dados": _frase_fixa("editou os próprios dados"),
    "usuario.trocar_senha": _frase_fixa("trocou a senha"),
    "usuario.redefinir_senha": _frase_fixa("redefiniu a senha"),
    "usuario.aceitar_convite": _frase_fixa("aceitou o convite"),
    "usuario.ativar_2fa": _frase_fixa("ativou as 2 etapas"),
    "usuario.desativar_2fa": _frase_fixa("desativou as 2 etapas"),
    "usuario.novos_codigos_recuperacao": _frase_fixa("gerou novos códigos de recuperação"),
    "usuario.usar_codigo_recuperacao": _frase_fixa("entrou com um código de recuperação"),
    "usuario.reconfirmar_2fa": _frase_fixa("confirmou as 2 etapas"),
    "usuario.trocar_foto": _frase_fixa("trocou a foto"),
    "usuario.remover_foto": _frase_fixa("removeu a foto"),
    "usuario.trocar_autenticador": _frase_fixa("trocou o aparelho das 2 etapas"),
    "usuario.pedir_troca_email": _frase_fixa("pediu para trocar o e-mail de acesso"),
    "usuario.cancelar_troca_email": _frase_fixa("cancelou a troca do e-mail de acesso"),
    "usuario.trocar_email": _frase_fixa("trocou o e-mail de acesso"),
    "sessao.encerrar": _frase_fixa("desconectou um aparelho"),
    "usuario.desativar": _frase_com_nome("desativou {nome}", "desativou uma pessoa"),
    "usuario.reativar": _frase_com_nome("reativou {nome}", "reativou uma pessoa"),
    "usuario.alterar_perfil": _frase_com_nome(
        "alterou o perfil de {nome}", "alterou o perfil de uma pessoa"
    ),
    # Gravado também pelo convite, no mesmo instante: sem esta frase, a atividade mostrava
    # "fez uma ação de segurança" ao lado de "convidou {nome}" (achado 4 da conferência da T-538;
    # opção (a) do Orquestrador: a auditoria não muda, só a frase).
    "usuario.alterar_filiais": _frase_com_nome(
        "definiu as filiais de {nome}", "definiu as filiais de uma pessoa"
    ),
    "usuario.reenviar_convite": _frase_com_nome(
        "reenviou o convite de {nome}", "reenviou um convite"
    ),
}


def registrar() -> None:
    from comum.auditoria import registrar_formatador, registrar_frase_curta

    for acao, funcao in FORMATADORES.items():
        registrar_formatador(acao, funcao)
    for acao, frase in FRASES_CURTAS.items():
        registrar_frase_curta(acao, frase)
