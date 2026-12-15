"""Textos da auditoria da importação (IMP-02, IMP-03, IMP-10, IMP-15; conferência da T-542, D2).

Frases em português para a tela de Auditoria, no lugar do texto genérico ("Importacao:
enviar"). Nada aqui lê dado pessoal: o nome do arquivo e as colunas ficam fora do evento.
"""

from typing import Any

from comum.auditoria import Texto

from .models import Importacao, TipoImportacao
from .selectors import frase_do_desfazer

_DO_TIPO = {TipoImportacao.VEICULOS: "de veículos", TipoImportacao.CLIENTES: "de clientes"}


def _tipo(evento: Any, apoio: dict[str, Any]) -> str:
    """O tipo vem no retrato do envio; nos outros eventos, da importação (que a limpeza dos 30
    dias pode ter apagado: aí, vazio)."""
    tipo = evento.depois.get("tipo") or evento.antes.get("tipo")
    if tipo:
        return str(tipo)
    tipos: dict[int, str] = apoio.setdefault("importacao_tipos", {})
    if evento.objeto_id not in tipos:
        achado = (
            Importacao.objects.filter(pk=evento.objeto_id).values_list("tipo", flat=True).first()
        )
        tipos[evento.objeto_id] = str(achado or "")
    return tipos[evento.objeto_id]


def _de(evento: Any, apoio: dict[str, Any]) -> str:
    do_tipo = _DO_TIPO.get(_tipo(evento, apoio))  # type: ignore[call-overload]
    return f" {do_tipo}" if do_tipo else ""


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def _numero(evento: Any, campo: str) -> int | None:
    valor = evento.depois.get(campo)
    return int(valor) if isinstance(valor, int) else None


def enviar(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(f"Enviou uma planilha{_de(evento, apoio)}")


def validar(evento: Any, apoio: dict[str, Any]) -> Texto:
    partes = []
    prontas, com_erro = _numero(evento, "prontas"), _numero(evento, "com_erro")
    if prontas is not None:
        partes.append(_plural(prontas, "pronta", "prontas"))
    if com_erro is not None:
        partes.append(_plural(com_erro, "com erro", "com erro"))
    return Texto(f"Conferiu a planilha{_de(evento, apoio)}", ", ".join(partes))


def ajustar_colunas(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(f"Ajustou as colunas da planilha{_de(evento, apoio)}")


def importar(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(f"Começou a importar a planilha{_de(evento, apoio)}")


def concluir(evento: Any, apoio: dict[str, Any]) -> Texto:
    """ "Importou 22 veículos": as gravadas neste "Importar" (a contagem é da importação toda)."""
    depois, antes = _numero(evento, "importadas"), evento.antes.get("importadas")
    novas = (depois or 0) - (antes if isinstance(antes, int) else 0)
    tipo = _tipo(evento, apoio)
    if depois is None or novas <= 0:
        return Texto(f"Concluiu a importação{_de(evento, apoio)}, sem cadastro novo")
    if tipo == TipoImportacao.VEICULOS:
        return Texto(f"Importou {_plural(novas, 'veículo', 'veículos')}")
    if tipo == TipoImportacao.CLIENTES:
        return Texto(f"Importou {_plural(novas, 'cliente', 'clientes')}")
    return Texto(f"Importou {_plural(novas, 'cadastro', 'cadastros')}")


def pedir_desfazer(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(f"Pediu para desfazer a importação{_de(evento, apoio)}")


def desfazer(evento: Any, apoio: dict[str, Any]) -> Texto:
    resultado = evento.depois.get("resultado_desfazer")
    detalhe = (
        frase_do_desfazer(_tipo(evento, apoio), resultado) if isinstance(resultado, dict) else ""
    )
    return Texto(f"Desfez a importação{_de(evento, apoio)}", detalhe)


def interromper(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(
        f"O desfazer da importação{_de(evento, apoio)} parou no meio",
        "Nada foi desfeito.",
    )


def falhar(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(f"Não deu para ler a planilha{_de(evento, apoio)}")


def cancelar(evento: Any, apoio: dict[str, Any]) -> Texto:
    return Texto(f"Descartou a planilha{_de(evento, apoio)}", "Nada foi importado.")


FORMATADORES = {
    "importacao.enviar": enviar,
    "importacao.validar": validar,
    "importacao.ajustar_colunas": ajustar_colunas,
    "importacao.importar": importar,
    "importacao.concluir": concluir,
    "importacao.pedir_desfazer": pedir_desfazer,
    "importacao.desfazer": desfazer,
    "importacao.interromper": interromper,
    "importacao.falhar": falhar,
    "importacao.cancelar": cancelar,
}
