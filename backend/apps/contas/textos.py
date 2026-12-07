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

# Nome do campo na tela "Meus dados" (sem o valor).
CAMPOS_DOS_MEUS_DADOS = {"nome": "nome", "email": "e-mail", "celular": "celular"}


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
}


def registrar() -> None:
    from comum.auditoria import registrar_formatador

    for acao, funcao in FORMATADORES.items():
        registrar_formatador(acao, funcao)
