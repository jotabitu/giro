"""Planos pelo painel (PLT-21, PLT-11, PLT-12, PLT-05; ADR 0047, itens 3 e 4; `plataforma.md`,
"Planos"). Só o Dono escreve (`planos_e_precos`), com 2 etapas recentes: a view confere.

- `empresas_nos_planos`: o `{N}` das travas, com as empresas que estão nascendo (B-2 da
  Segurança, #836).
- `criar_plano` e `editar_plano`: validam o corpo inteiro (erros de campo num 400 só), conferem
  as travas com a linha do plano travada (B-3) e gravam a auditoria `plano.*` no `public`.

Ordem das travas: o `PATCH` trava só linhas de `Plano` (sempre por `id`, numa consulta só) e conta
empresas e pedidos sem travá-los. As portas que põem uma empresa no plano (`mudar_plano`,
`reservar_empresa`, o pedido de compra) travam a `Empresa` antes e o `Plano` depois; como aqui
nenhuma `Empresa` é travada, a ordem nunca se inverte.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Max, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify
from django_tenants.utils import get_public_schema_name, schema_context

from comum.auditoria import Categoria, registrar_evento
from comum.erros import Conflito, ErroDeValidacao, NaoEncontrado

from .models import (
    Empresa,
    PedidoCompra,
    Plano,
    Recurso,
    StatusPedidoCompra,
    limpar_texto_publico,
    validar_texto_publico,
)

# --- Textos (CA-525-28 a 35) ---

NOME_VAZIO = "Escreva o nome do plano."
NOME_LONGO = "Use até 40 letras, sem quebra de linha."
NOME_REPETIDO = "Já existe um plano com esse nome."
PRECO_FORA = "Use um preço de R$ 1,00 a R$ 100.000,00."
MESES_FORA = "Use de 1 a 12 meses."
LIMITE_FORA = "Use um número de 1 a 100.000, ou marque Sem limite."
TEXTO_FORA = "Use até 120 letras, sem quebra de linha."
ITENS_DEMAIS = "Use até 8 itens."
RECURSO_FORA = "Use só os módulos da lista."
RECURSOS_FIXOS_FALTANDO = (
    "Locação e vistoria, Contas a receber e Contrato digital estão em todo plano."
)
A_VENDA_SEM_TEXTOS = "Para pôr à venda, escreva a frase curta e o que o plano inclui."
SELO_FORA_DA_VENDA = "O selo só vai num plano à venda."
ORDEM_FORA = "Use um número de 1 a 100."
SIM_OU_NAO = "Escolha sim ou não."
ATUALIZADO_EM_FALTANDO = "Envie o atualizado_em do plano que você abriu."
ULTIMO_A_VENDA = "Deixe pelo menos um plano na página de compra."
PLANO_MUDOU = "Este plano mudou depois que você abriu. Abra de novo para ver como ficou."
NOME_TRAVADO = "O nome não muda com empresas no plano."
# PLT-06: a oferta do cancelamento procura o Essencial pelo nome (`PLANO_DA_ALTERNATIVA`).
NOME_DO_ESSENCIAL_TRAVADO = "O nome do Essencial não muda."

PRECO_MINIMO, PRECO_MAXIMO = 100, 10_000_000
LIMITE_MAXIMO = 100_000
TEXTO_MAXIMO, ITENS_MAXIMOS, NOME_MAXIMO = 120, 8, 40
RECURSOS_FIXOS = (Recurso.LOCACOES_VISTORIA, Recurso.CONTAS_RECEBER, Recurso.CONTRATO_DIGITAL)
LIMITES = ("limite_veiculos", "limite_filiais", "limite_usuarios")
CAMPOS_DO_PRECO = ("preco_mensal_centavos", "meses_cobrados_no_anual")
# A ordem dos campos no evento e no `detalhes.campos` do 409.
CAMPOS = (
    "nome",
    "preco_mensal_centavos",
    "meses_cobrados_no_anual",
    *LIMITES,
    "recursos",
    "descricao",
    "inclui",
    "a_mais",
    "a_venda",
    "destaque",
    "ordem",
)
PEDIDOS_EM_ANDAMENTO = (
    StatusPedidoCompra.AGUARDANDO_CONFIRMACAO,
    StatusPedidoCompra.CONFIRMADO,
    StatusPedidoCompra.CRIANDO,
)


def _plano_da_alternativa() -> str:
    from .selectors import PLANO_DA_ALTERNATIVA

    return PLANO_DA_ALTERNATIVA


# --- Empresas no plano e travas ---


def empresas_nos_planos() -> dict[int, int]:
    """`empresas_no_plano` de cada plano (`plataforma.md`, `GET planos/`): as empresas não
    `cancelada` com o plano, as não `cancelada` com ele agendado (`plano_proximo`, sem contar de
    novo a que agendou só o ciclo) e os pedidos de compra em andamento que ainda não reservaram a
    empresa (B-2 da Segurança, #836; a reserva já é uma `Empresa`). Sem trava: o `PATCH` trava só
    o `Plano`, e quem põe empresa no plano espera essa trava."""
    contagem: dict[int, int] = {}

    def somar(linhas: Any) -> None:
        for plano_id, quantas in linhas:
            if plano_id is not None:
                contagem[plano_id] = contagem.get(plano_id, 0) + int(quantas)

    with schema_context(get_public_schema_name()):
        # A reserva conta: é a empresa que está nascendo, e o pedido dela sai da conta abaixo.
        vivas = Empresa.objects.exclude(  # inclui-reserva
            status=Empresa.Status.CANCELADA
        ).exclude(schema_name=get_public_schema_name())
        somar(vivas.values("plano_id").annotate(n=Count("id")).values_list("plano_id", "n"))
        somar(
            vivas.filter(plano_proximo__isnull=False)
            .exclude(plano_proximo_id=F("plano_id"))
            .values("plano_proximo_id")
            .annotate(n=Count("id"))
            .values_list("plano_proximo_id", "n")
        )
        somar(
            PedidoCompra.objects.filter(status__in=PEDIDOS_EM_ANDAMENTO, empresa__isnull=True)
            .values("plano_id")
            .annotate(n=Count("id"))
            .values_list("plano_id", "n")
        )
    return contagem


def empresas_no_plano(plano: Plano) -> int:
    return empresas_nos_planos().get(plano.pk, 0)


def _empresas(n: int) -> str:
    return "1 empresa" if n == 1 else f"{n} empresas"


def mensagem_das_travas(n: int) -> str | None:
    if n == 0:
        return None
    return (
        f"Este plano tem {_empresas(n)}. Para baixar limite ou tirar módulo, crie um plano novo "
        "e mude as empresas para ele."
    )


def mensagem_do_preco(n: int) -> str | None:
    """A frase do preço da `Plat-Plano-Editar` (PLT-05, CA-525-29). Nula sem empresas."""
    if n == 0:
        return None
    if n == 1:
        quem = "A empresa que já assina continua com o preço que contratou."
    else:
        quem = f"As {n} empresas que já assinam continuam com o preço que contrataram."
    return f"Preço novo vale só para novas assinaturas. {quem}"


def nome_travado(plano: Plano, n: int) -> bool:
    return n > 0 or plano.nome == _plano_da_alternativa()


def travas(plano: Plano, n: int) -> dict[str, Any]:
    return {"empresas": n, "mensagem": mensagem_das_travas(n), "nome": nome_travado(plano, n)}


def plano_detalhado(plano: Plano, n: int | None = None) -> dict[str, Any]:
    """O plano de `GET planos/{id}/`, com as travas e a frase do preço."""
    if n is None:
        n = empresas_no_plano(plano)
    plano.empresas_no_plano = n  # type: ignore[attr-defined]
    return {
        "plano": plano,
        "travas": travas(plano, n),
        "mensagem_do_preco": mensagem_do_preco(n),
    }


def plano_do_painel(plano_id: int) -> Plano:
    with schema_context(get_public_schema_name()):
        plano = Plano.objects.filter(pk=plano_id).first()
    if plano is None:
        raise NaoEncontrado("nao_encontrado", "Plano não encontrado.")
    return plano


# --- Validação do corpo ---


def _inteiro(valor: Any) -> int | None:
    """Inteiro estrito: `true`, `"16000"` e `16000.0` não valem (M-1, #836)."""
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None
    return int(valor)


def _no_intervalo(valor: Any, minimo: int, maximo: int) -> int | None:
    inteiro = _inteiro(valor)
    return inteiro if inteiro is not None and minimo <= inteiro <= maximo else None


def _texto(valor: Any, maximo: int, mensagem: str, *, vazio: bool) -> str | None:
    if not isinstance(valor, str):
        return None
    texto = limpar_texto_publico(valor)
    if (not texto and not vazio) or len(texto) > maximo:
        return None
    try:
        validar_texto_publico(texto, mensagem)
    except DjangoValidationError:
        return None
    return texto


def _lista_de_textos(valor: Any, erros: dict[str, list[str]], campo: str) -> list[str] | None:
    if not isinstance(valor, list):
        erros[campo] = [TEXTO_FORA]
        return None
    if len(valor) > ITENS_MAXIMOS:
        erros[campo] = [ITENS_DEMAIS]
        return None
    itens = [_texto(item, TEXTO_MAXIMO, TEXTO_FORA, vazio=False) for item in valor]
    if any(item is None for item in itens):
        erros[campo] = [TEXTO_FORA]
        return None
    return [item for item in itens if item is not None]


def chave_do_nome(nome: str) -> str:
    """Nome sem diferença de maiúscula, acento ou espaço: o mesmo `codigo` da compra
    (`codigo_do_plano`, `?plano=profissional`)."""
    return slugify(nome)


def _validar(corpo: Mapping[str, Any], obrigatorios: bool) -> dict[str, Any]:
    """Os campos do corpo que vieram, validados e limpos. `obrigatorios` (criar): os que não têm
    padrão precisam vir. `ativo`, `id`, `preco_anual_centavos`, `empresas_no_plano` e `travas`
    são ignorados."""
    erros: dict[str, list[str]] = {}
    dados: dict[str, Any] = {}

    def veio(campo: str) -> bool:
        return campo in corpo

    def faltou(campo: str, mensagem: str) -> None:
        if obrigatorios and not veio(campo):
            erros[campo] = [mensagem]

    faltou("nome", NOME_VAZIO)
    if veio("nome"):
        bruto = corpo["nome"]
        if not isinstance(bruto, str) or not limpar_texto_publico(bruto):
            erros["nome"] = [NOME_VAZIO]
        else:
            nome = _texto(bruto, NOME_MAXIMO, NOME_LONGO, vazio=False)
            if nome is None:
                erros["nome"] = [NOME_LONGO]
            elif not chave_do_nome(nome):
                erros["nome"] = [NOME_VAZIO]
            else:
                dados["nome"] = nome

    faltou("preco_mensal_centavos", PRECO_FORA)
    if veio("preco_mensal_centavos"):
        preco = _no_intervalo(corpo["preco_mensal_centavos"], PRECO_MINIMO, PRECO_MAXIMO)
        if preco is None:
            erros["preco_mensal_centavos"] = [PRECO_FORA]
        else:
            dados["preco_mensal_centavos"] = preco

    faltou("meses_cobrados_no_anual", MESES_FORA)
    if veio("meses_cobrados_no_anual"):
        meses = _no_intervalo(corpo["meses_cobrados_no_anual"], 1, 12)
        if meses is None:
            erros["meses_cobrados_no_anual"] = [MESES_FORA]
        else:
            dados["meses_cobrados_no_anual"] = meses

    for campo in LIMITES:
        faltou(campo, LIMITE_FORA)
        if veio(campo):
            if corpo[campo] is None:
                dados[campo] = None
            else:
                limite = _no_intervalo(corpo[campo], 1, LIMITE_MAXIMO)
                if limite is None:
                    erros[campo] = [LIMITE_FORA]
                else:
                    dados[campo] = limite

    faltou("recursos", RECURSOS_FIXOS_FALTANDO)
    if veio("recursos"):
        recursos = corpo["recursos"]
        if (
            not isinstance(recursos, list)
            or any(r not in Recurso.values for r in recursos)
            or len(set(recursos)) != len(recursos)
        ):
            erros["recursos"] = [RECURSO_FORA]
        elif any(fixo not in recursos for fixo in RECURSOS_FIXOS):
            erros["recursos"] = [RECURSOS_FIXOS_FALTANDO]
        else:
            # Na ordem do enum, como os planos de hoje.
            dados["recursos"] = [r for r in Recurso.values if r in recursos]

    if veio("descricao"):
        descricao = _texto(corpo["descricao"], TEXTO_MAXIMO, TEXTO_FORA, vazio=True)
        if descricao is None:
            erros["descricao"] = [TEXTO_FORA]
        else:
            dados["descricao"] = descricao
    for campo in ("inclui", "a_mais"):
        if veio(campo):
            lista = _lista_de_textos(corpo[campo], erros, campo)
            if lista is not None:
                dados[campo] = lista

    for campo in ("a_venda", "destaque"):
        if veio(campo):
            if not isinstance(corpo[campo], bool):
                erros[campo] = [SIM_OU_NAO]
            else:
                dados[campo] = corpo[campo]

    if veio("ordem") and not obrigatorios:  # no criar, a ordem é a maior + 1
        ordem = _no_intervalo(corpo["ordem"], 1, 100)
        if ordem is None:
            erros["ordem"] = [ORDEM_FORA]
        else:
            dados["ordem"] = ordem

    if erros:
        raise ErroDeValidacao(erros)
    return dados


def _conferir_o_resultado(plano: Plano, erros: dict[str, list[str]]) -> None:
    """As regras que olham o plano inteiro, já com o que mudou (PLT-11, PLT-21)."""
    if plano.a_venda and (not plano.descricao or not plano.inclui):
        erros["a_venda"] = [A_VENDA_SEM_TEXTOS]
    if plano.destaque and not plano.a_venda:
        erros["destaque"] = [SELO_FORA_DA_VENDA]


def _nome_livre(nome: str, menos: int | None = None) -> bool:
    chave = chave_do_nome(nome)
    outros = Plano.objects.exclude(pk=menos) if menos is not None else Plano.objects.all()
    return all(chave_do_nome(p.nome) != chave for p in outros.only("id", "nome"))


# --- Auditoria ---


def _valores(plano: Plano, campos: tuple[str, ...] = CAMPOS) -> dict[str, Any]:
    return {campo: getattr(plano, campo) for campo in campos}


def _auditar(acao: str, plano: Plano, antes: dict[str, Any], depois: dict[str, Any]) -> None:
    registrar_evento(
        acao,
        Categoria.CONFIGURACOES,
        objeto=plano,
        antes=antes,
        depois=depois,
        contexto={"canal": "painel"},
        regra="PLT-11",
    )


def _tirar_o_selo_dos_outros(plano: Plano) -> None:
    """Ligar o selo num plano tira do outro, na mesma transação, com a auditoria nos dois."""
    for outro in Plano.objects.select_for_update().filter(destaque=True).exclude(pk=plano.pk):
        outro.destaque = False
        outro.save(update_fields=["destaque", "atualizado_em"])
        _auditar("plano.editar", outro, {"destaque": True}, {"destaque": False})


def _travar_os_planos(
    plano_id: int | None, com_selo: bool, *, todos: bool = False
) -> dict[int, Plano]:
    """Uma consulta só, por `id`: o plano editado e, se o selo vai ser ligado, quem tem o selo
    hoje. Dois `PATCH` que ligam o selo em planos diferentes travam na mesma ordem. `todos`:
    criar, mudar o nome ou tirar da venda conferem os outros planos (nome equivalente, último à
    venda), e travar todos, na mesma ordem, impede que duas gravações ao mesmo tempo passem
    as duas (Segurança, #847)."""
    filtro = Q(pk=plano_id) if plano_id is not None else Q(pk__in=[])
    if com_selo:
        filtro |= Q(destaque=True)
    planos = Plano.objects.select_for_update()
    planos = planos.all() if todos else planos.filter(filtro)
    return {p.pk: p for p in planos.order_by("pk")}


@dataclass(frozen=True)
class PlanoGravado:
    plano: Plano
    mensagem: str
    empresas: int


# --- Criar ---


def criar_plano(corpo: Any) -> PlanoGravado:
    """`POST planos/`: nasce `ativo`, com `ordem` = a maior + 1 e sem empresas. `duplicado_de`
    só muda a ação da auditoria (`plano.duplicar`); a API não copia nada sozinha."""
    if not isinstance(corpo, Mapping):
        raise ErroDeValidacao({"corpo": ["Envie os dados do plano."]})
    dados = _validar(corpo, obrigatorios=True)
    duplicado_de = corpo.get("duplicado_de")
    with schema_context(get_public_schema_name()), transaction.atomic():
        if duplicado_de is not None:
            origem = _inteiro(duplicado_de)
            if origem is None or not Plano.objects.filter(pk=origem).exists():
                raise ErroDeValidacao({"duplicado_de": ["Escolha um dos planos da lista."]})
        _travar_os_planos(None, dados.get("destaque") is True, todos=True)
        plano = Plano(
            **{"a_venda": False, "destaque": False, **dados},
            ativo=True,
            ordem=(Plano.objects.aggregate(m=Max("ordem"))["m"] or 0) + 1,
        )
        erros: dict[str, list[str]] = {}
        if not _nome_livre(plano.nome):
            erros["nome"] = [NOME_REPETIDO]
        _conferir_o_resultado(plano, erros)
        if erros:
            raise ErroDeValidacao(erros)
        if plano.destaque:
            _tirar_o_selo_dos_outros(plano)
        _salvar(plano, criar=True)
        depois = _valores(plano)
        acao = "plano.criar"
        if duplicado_de is not None:
            acao, depois["duplicado_de"] = "plano.duplicar", duplicado_de
        _auditar(acao, plano, {}, depois)
    return PlanoGravado(plano, f"Plano {plano.nome} criado.", 0)


def _salvar(plano: Plano, *, criar: bool = False, campos: list[str] | None = None) -> None:
    """A corrida do selo ou do nome que passou pelas conferências cai na restrição do banco."""
    try:
        with transaction.atomic():
            if criar:
                plano.save()
            else:
                plano.save(update_fields=[*(campos or []), "atualizado_em"])
    except IntegrityError as erro:
        raise Conflito("plano_mudou", PLANO_MUDOU) from erro


# --- Editar ---


def _mesmo_momento(enviado: Any, gravado: datetime) -> bool:
    """O `atualizado_em` que a tela recebeu e o gravado, os dois do mesmo relógio (o `auto_now`
    do banco). A API manda os momentos sem fração de segundo (ADR 0020, `comum.renderizacao`):
    a comparação é até o segundo, em UTC. Duas gravações do mesmo plano no mesmo segundo não se
    distinguem; para a tela do Dono, isso basta."""
    momento = parse_datetime(enviado) if isinstance(enviado, str) else None
    if momento is None or timezone.is_naive(momento):
        return False
    return momento.astimezone(UTC).replace(microsecond=0) == gravado.astimezone(UTC).replace(
        microsecond=0
    )


def _diferente(campo: str, antes: Any, depois: Any) -> bool:
    if campo == "recursos":  # a ordem não importa
        return set(antes or []) != set(depois or [])
    return bool(antes != depois)


def _baixou(campo: str, antes: Any, depois: Any) -> bool:
    if campo in LIMITES:
        # Sem limite (nulo) para um número, ou um número menor.
        return depois is not None and (antes is None or depois < antes)
    if campo == "recursos":
        return bool(set(antes or []) - set(depois or []))
    return False


def editar_plano(plano_id: int, corpo: Any) -> PlanoGravado:
    """`PATCH planos/{id}/` (PLT-21, PLT-12, PLT-05): trava a linha do plano e, sob a trava,
    confere o `atualizado_em`, as travas e grava. Com empresas no plano, subir limite e ligar
    módulo valem na hora; baixar, tirar e mudar o nome são recusados. O preço muda só a tabela:
    nenhum preço contratado, preço agendado ou fatura muda (PLT-05, ADR 0047)."""
    if not isinstance(corpo, Mapping):
        raise ErroDeValidacao({"corpo": ["Envie os dados do plano."]})
    if "atualizado_em" not in corpo:
        raise ErroDeValidacao({"atualizado_em": [ATUALIZADO_EM_FALTANDO]})
    dados = _validar({k: v for k, v in corpo.items() if k != "duplicado_de"}, obrigatorios=False)
    with schema_context(get_public_schema_name()), transaction.atomic():
        travados = _travar_os_planos(
            plano_id,
            dados.get("destaque") is True,
            todos="nome" in dados or dados.get("a_venda") is False,
        )
        plano = travados.get(plano_id)
        if plano is None:
            raise NaoEncontrado("nao_encontrado", "Plano não encontrado.")
        if not _mesmo_momento(corpo.get("atualizado_em"), plano.atualizado_em):
            raise Conflito("plano_mudou", PLANO_MUDOU)
        n = empresas_no_plano(plano)
        mudou = [c for c in CAMPOS if c in dados and _diferente(c, getattr(plano, c), dados[c])]
        antes = _valores(plano, tuple(mudou))
        if n > 0:
            baixou = [c for c in mudou if _baixou(c, antes[c], dados[c])]
            if baixou:
                raise Conflito(
                    "plano_com_empresas",
                    mensagem_das_travas(n) or "",
                    {"empresas": n, "campos": baixou},
                )
        if "nome" in mudou and nome_travado(plano, n):
            raise Conflito(
                "plano_com_empresas",
                NOME_TRAVADO if n > 0 else NOME_DO_ESSENCIAL_TRAVADO,
                {"empresas": n, "campos": ["nome"]},
            )
        tirou_da_venda = "a_venda" in mudou and dados["a_venda"] is False
        if (
            tirou_da_venda
            and not Plano.objects.filter(ativo=True, a_venda=True).exclude(pk=plano.pk).exists()
        ):
            raise Conflito("ultimo_a_venda", ULTIMO_A_VENDA)
        for campo in mudou:
            setattr(plano, campo, dados[campo])
        if tirou_da_venda and plano.destaque:  # desligar o `a_venda` tira o selo
            plano.destaque = False
            if "destaque" not in mudou:
                antes["destaque"] = True
                mudou.append("destaque")
        erros: dict[str, list[str]] = {}
        if "nome" in mudou and not _nome_livre(plano.nome, menos=plano.pk):
            erros["nome"] = [NOME_REPETIDO]
        _conferir_o_resultado(plano, erros)
        if erros:
            raise ErroDeValidacao(erros)
        if not mudou:
            return PlanoGravado(plano, f"Plano {plano.nome} salvo.", n)
        if "destaque" in mudou and plano.destaque:
            _tirar_o_selo_dos_outros(plano)
        _salvar(plano, campos=mudou)
        _auditar("plano.editar", plano, antes, _valores(plano, tuple(mudou)))
    preco_mudou = any(c in mudou for c in CAMPOS_DO_PRECO)
    mensagem = (mensagem_do_preco(n) if preco_mudou else None) or f"Plano {plano.nome} salvo."
    return PlanoGravado(plano, mensagem, n)
