"""Excluir a filial nunca usada (FIL-07, T-537): o uso, as frases e a ação do detalhe.

O uso vem dos apps de baixo pelo registro de contadores (ADR 0015): cada um registra, no
`ready()`, `uso_<tipo>` no alvo `filiais.Filial`, sem `recurso=`: o uso conta mesmo com o módulo
desligado no plano (PLT-12). Contador sem fornecedor vale 0. O `usuario_ligado` é deste app.

Lido por `services.excluir` (a recusa 409 `FIL-07`), pelo detalhe (`acoes.excluir`), para a tela
mostrar sem calcular, e pela conferência diária das excluídas (`tarefas`).
"""

import unicodedata
from typing import Any

from django.contrib.auth import get_user_model

from comum import leituras

from .models import Filial, UsuarioFilial

ALVO = "filiais.Filial"
# Na ordem e com os nomes da frase da recusa (FIL-07).
USO = (
    ("veiculo", "veículo"),
    ("transferencia", "transferência"),
    ("movimentacao", "movimentação"),
    ("locacao", "locação"),
    ("contrato", "contrato"),
    ("venda", "venda"),
    ("meta_venda", "meta de venda"),
    ("caixa", "caixa"),
    ("conta_receber", "conta a receber"),
    ("reembolso", "reembolso"),
    ("despesa", "despesa"),
    ("aprovacao", "aprovação"),
    ("importacao", "importação"),
    ("usuario_ligado", "usuário ligado"),
)
NOME_DO_TIPO = dict(USO)
# USR-07: administrador e financeiro veem todas as filiais sem depender do vínculo.
PERFIS_LIGADOS = ("gerente", "vendedor", "vistoriador")
STATUS_LIGADOS = ("ativo", "convite_pendente")

FILIAL_ATIVA = "Desative a filial antes de excluir."
EXPLICACAO = "Só para filial criada por engano e nunca usada"
TEXTO = (
    "A filial sai de todas as listas e do seletor de filial, com o horário e os feriados."
    " O nome fica livre para uma filial nova. Não dá para desfazer."
)
ROTULO_CONFIRMACAO = "Digite o nome da filial para confirmar"


def contador(tipo: str) -> str:
    return f"uso_{tipo}"


def pessoas_ligadas(filial_id: int) -> int:
    """`usuario_ligado`: pessoas ativas ou com convite pendente, de perfil gerente, vendedor ou
    vistoriador, com o vínculo ativo (FIL-07). O vínculo desfeito e o de pessoa desativada não
    contam."""
    usuarios = get_user_model().objects.filter(perfil__in=PERFIS_LIGADOS, status__in=STATUS_LIGADOS)
    return int(
        UsuarioFilial.objects.filter(filial_id=filial_id, ativo=True, usuario__in=usuarios)
        .values("usuario_id")
        .distinct()
        .count()
    )


def registrar() -> None:
    leituras.registrar_contador(ALVO, contador("usuario_ligado"), pessoas_ligadas)


def contagem(filial_id: int) -> dict[str, int]:
    """`{tipo: quantos}` de todos os tipos, na ordem da frase."""
    contados = leituras.contar(ALVO, filial_id, [contador(tipo) for tipo, _ in USO])
    return {tipo: contados[contador(tipo)] for tipo, _ in USO}


def uso(filial_id: int) -> tuple[list[str], int]:
    """Os tipos achados, na ordem da frase, e o número de pessoas ligadas."""
    contados = contagem(filial_id)
    return [tipo for tipo, _ in USO if contados[tipo] > 0], contados["usuario_ligado"]


def juntar(nomes: list[str]) -> str:
    """ "veículo", "veículo e despesa", "veículo, locação e despesa" (como na VEI-22)."""
    if len(nomes) <= 1:
        return "".join(nomes)
    return f"{', '.join(nomes[:-1])} e {nomes[-1]}"


def motivo_do_uso(achados: list[str], pessoas: int) -> str:
    if achados == ["usuario_ligado"]:
        if pessoas == 1:
            return (
                "Esta filial está ligada a 1 pessoa. Tire a filial dela em Usuários para excluir."
            )
        return (
            f"Esta filial está ligada a {pessoas} pessoas. Tire a filial delas em Usuários para"
            " excluir."
        )
    nomes = juntar([NOME_DO_TIPO[tipo] for tipo in achados])
    return f"Esta filial já tem {nomes}. Ela fica desativada e não pode ser excluída."


def normalizar_nome(nome: str) -> str:
    """NFC (o acento digitado no celular), sem espaço nas pontas e sem diferença de maiúsculas.
    Espaço do meio e acento contam."""
    return unicodedata.normalize("NFC", nome or "").strip().casefold()


def nome_confere(filial: Filial, digitado: str) -> bool:
    return bool(digitado) and normalizar_nome(digitado) == normalizar_nome(filial.nome)


def impedimento(filial: Filial) -> tuple[str, dict[str, Any]] | None:
    """O motivo da recusa e os `detalhes` do 409, ou `None` quando pode excluir."""
    if filial.ativo or filial.matriz:
        return FILIAL_ATIVA, {"ativa": True, "uso": [], "pessoas_ligadas": 0}
    achados, pessoas = uso(filial.pk)
    if achados:
        return motivo_do_uso(achados, pessoas), {
            "ativa": False,
            "uso": achados,
            "pessoas_ligadas": pessoas if "usuario_ligado" in achados else 0,
        }
    return None


def pode_excluir(usuario: Any) -> bool:
    """Só o administrador, e nunca o suporte Giro (PLT-07)."""
    return getattr(usuario, "perfil", "") == "administrador" and not getattr(
        usuario, "e_suporte", False
    )


def acao(filial: Filial, usuario: Any) -> dict[str, Any] | None:
    """`acoes.excluir` do detalhe. `None` para quem não exclui (o botão não aparece)."""
    if not pode_excluir(usuario):
        return None
    recusa = impedimento(filial)
    if recusa is not None:
        motivo, detalhes = recusa
        return {
            "permitido": False,
            "motivo": motivo,
            "uso": detalhes["uso"],
            "explicacao": None,
            "titulo": None,
            "texto": None,
            "rotulo_confirmacao": None,
            "nome_confirmacao": None,
        }
    return {
        "permitido": True,
        "motivo": None,
        "uso": [],
        "explicacao": EXPLICACAO,
        "titulo": f"Excluir a {filial.nome}?",
        "texto": TEXTO,
        "rotulo_confirmacao": ROTULO_CONFIRMACAO,
        "nome_confirmacao": filial.nome,
    }
