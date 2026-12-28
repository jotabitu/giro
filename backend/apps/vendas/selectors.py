"""Consultas das vendas (`docs/api/vendas.md`): a lista e o detalhe das duas origens (`VEN-11` e o
fluxo de balcão da T-502, ADR 0042, item 14) e as leituras para os outros apps."""

import re
from collections.abc import Iterable
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from django.db.models import Count, Q, QuerySet, Sum, Value
from django.db.models.functions import Concat

from apps.clientes import selectors as clientes_selectors
from apps.clientes.models import StatusCliente
from apps.contratos import selectors as contratos_selectors
from apps.contratos.models import Contrato, StatusContrato
from apps.empresas import selectors as empresas_selectors
from apps.filiais import selectors as filiais_selectors
from apps.filiais.models import Filial
from apps.financeiro.models import (
    Comissao,
    ContaReceber,
    FormaPagamento,
    StatusComissao,
    StatusConta,
)
from apps.plataforma.models import Recurso
from comum import relogio
from comum.classificacao import mascarar_email, mascarar_nome, mascarar_telefone
from comum.conexao import conexao
from comum.dinheiro import formatar_reais
from comum.documentos import placa_com_hifen
from comum.empresa import STATUS_OPERANDO, tem_recurso
from comum.permissoes import PERFIS_QUE_VEEM_TODAS, filiais_permitidas

from . import calculo, compra, resumo, services
from .models import (
    EM_ANDAMENTO,
    ConfiguracaoVitrine,
    OrigemVenda,
    StatusVenda,
    TipoContrato,
    Venda,
)

RECURSO_VITRINE = Recurso.VITRINE  # só no Completo (ADR 0044, item 2)

RELACIONADOS = (
    "filial",
    "cliente",
    "veiculo",
    "preco_tabela_digitado_por",
    "preco_tabela_aumentado_por",
    "vendedor",
    "locacao",
    "transferencia_registrada_por",
)
FUSO = ZoneInfo("America/Sao_Paulo")
ABAS = ("abertas", "minhas", "aguardando", "vendidas")
MES = re.compile(r"^(\d{4})-(\d{2})$")
# Onde a proposta ainda se edita, se envia e pede desconto (ADR 0042, item 5).
EDITAVEIS = (StatusVenda.INTERESSADO, StatusVenda.PROPOSTA, StatusVenda.NEGOCIACAO)


def base() -> QuerySet[Venda]:
    return Venda.objects.select_related(*RELACIONADOS)


def visiveis(usuario: Any) -> QuerySet[Venda]:
    """As vendas das filiais da pessoa; o vendedor vê só as dele (`USR-08`) e as do site sem
    vendedor (`VEN-28`); o vistoriador,
    nenhuma (a rota responde 403 antes)."""
    perfil = getattr(usuario, "perfil", "")
    qs = base().filter(filial_id__in=filiais_permitidas(usuario))
    if perfil == "vendedor":
        # VEN-28 (ADR 0045, item 12): e as do site ainda sem vendedor, da filial dele.
        qs = qs.filter(
            Q(vendedor_id=usuario.pk) | Q(vendedor__isnull=True, contato_site_em__isnull=False)
        )
    elif perfil not in (*PERFIS_QUE_VEEM_TODAS, "gerente"):
        qs = qs.none()
    return qs


def _limites_do_mes(texto: str) -> tuple[datetime, datetime] | None:
    achado = MES.match(texto or "")
    if achado is None:
        return None
    ano, mes = int(achado[1]), int(achado[2])
    if not 1 <= mes <= 12:
        return None
    inicio = datetime(ano, mes, 1, tzinfo=FUSO)
    fim = datetime(ano + mes // 12, mes % 12 + 1, 1, tzinfo=FUSO)
    return inicio, fim


def filtrar(usuario: Any, parametros: Any) -> QuerySet[Venda]:
    """Filtros da lista (ADR 0042, item 14): `status`, `aba`, `mes` (AAAA-MM; nas vendidas,
    pelo mês da venda, nas outras, pelo da criação), `filial`, e os da T-420."""
    qs = visiveis(usuario)
    if origem := parametros.get("origem"):
        qs = qs.filter(origem=origem)
    if parametros.get("transferencia_pendente") == "true":
        # VEN-11, VEN-17 e VEN-29: a da locação só depois da quitação.
        qs = qs.filter(services.q_transferencia_pendente())
    for campo in ("veiculo", "cliente", "filial"):
        valor = parametros.get(campo)
        if valor and str(valor).isdigit():
            qs = qs.filter(**{f"{campo}_id": int(valor)})
    qs = buscar(qs, parametros.get("busca"), usuario)
    status = parametros.get("status")
    if status in StatusVenda.values:
        qs = qs.filter(status=status)
    aba = parametros.get("aba")
    if aba == "abertas":
        qs = qs.filter(status__in=EM_ANDAMENTO)
    elif aba == "minhas":
        qs = qs.filter(vendedor_id=getattr(usuario, "pk", None))
    elif aba == "aguardando":
        qs = qs.filter(status=StatusVenda.AGUARDANDO_APROVACAO)
    elif aba == "vendidas":
        qs = qs.filter(status=StatusVenda.VENDIDA)
    if parametros.get("ordem") == "ultimo_contato":
        # VEN-16: "Propostas para retornar", da mais antiga para a mais recente (T-502, 1c).
        qs = qs.filter(origem=OrigemVenda.BALCAO, ultimo_contato_em__isnull=False)
    limites = _limites_do_mes(parametros.get("mes", ""))
    if limites is not None:
        inicio, fim = limites
        if aba == "vendidas" or status == StatusVenda.VENDIDA:
            qs = qs.filter(vendida_em__gte=inicio, vendida_em__lt=fim)
        else:
            qs = qs.filter(criado_em__gte=inicio, criado_em__lt=fim)
    return qs.order_by("-id")


def buscar(qs: QuerySet[Venda], busca: Any, usuario: Any) -> QuerySet[Venda]:
    """`?busca=` da tela `Vendas` ("Cliente, veículo ou número", T-503): o nome do cliente ou do
    interessado, a marca e o modelo do veículo ("Honda CB 300F"), a placa (com ou sem hífen) e o
    número da venda ("VEN-0177" ou "177"), sem diferença de maiúsculas. O suporte vê o nome do
    interessado mascarado (`AUD-09`) e por isso não busca por ele."""
    texto = str(busca or "").strip()
    if not texto:
        return qs
    placa = texto.replace("-", "").replace(" ", "").upper()
    filtro = (
        Q(codigo__icontains=texto)
        | Q(cliente__nome__icontains=texto)
        | Q(veiculo_texto__icontains=texto)
        | Q(veiculo__placa__icontains=placa)
    )
    if not _suporte(usuario):
        filtro |= Q(cliente__isnull=True, interessado_nome__icontains=texto)
    return qs.annotate(
        veiculo_texto=Concat("veiculo__marca", Value(" "), "veiculo__modelo")
    ).filter(filtro)


def _pessoa(usuario: Any) -> dict[str, Any] | None:
    return {"id": usuario.pk, "nome": usuario.nome} if usuario is not None else None


def _transferencia(venda: Venda) -> dict[str, Any]:
    return {
        "feita_em": venda.transferencia_feita_em,
        "registrada_por": _pessoa(venda.transferencia_registrada_por),
        "pendente": services.transferencia_pendente(venda),
    }


def _cliente(venda: Venda) -> dict[str, Any] | None:
    if venda.cliente is None:
        return None
    return {"id": venda.cliente_id, "nome": venda.cliente.nome}


def _suporte(usuario: Any) -> bool:
    return bool(getattr(usuario, "e_suporte", False))


def _interessado(venda: Venda, usuario: Any) -> dict[str, Any] | None:
    """`VEN-14`: o interessado sem cadastro. O suporte vê mascarado (`AUD-09`)."""
    if venda.cliente is not None or not venda.interessado_nome:
        return None
    if _suporte(usuario):
        return {
            "nome": mascarar_nome(venda.interessado_nome),
            "celular": mascarar_telefone(venda.interessado_celular),
        }
    return {"nome": venda.interessado_nome, "celular": venda.interessado_celular}


def _comprador(venda: Venda, usuario: Any) -> str:
    nome = services.nome_do_comprador(venda)
    return mascarar_nome(nome) if venda.cliente is None and _suporte(usuario) else nome


def comissoes(vendas: Iterable[Venda]) -> dict[int, int]:
    """A comissão viva (não estornada) de cada venda, numa consulta (`FIN-09`)."""
    ids = [v.pk for v in vendas]
    linhas = (
        Comissao.objects.filter(origem_tipo=services.ORIGEM, origem_id__in=ids)
        .exclude(status=StatusComissao.ESTORNADA)
        .values_list("origem_id", "valor_centavos")
    )
    return {origem_id: valor for origem_id, valor in linhas}


def contratos_com_pdf(vendas: Iterable[Venda]) -> set[int]:
    """Os contratos das vendas que já têm PDF, numa consulta (`VEN-15`): o botão "Contrato"
    da lista segue o mesmo `pdf_disponivel` do detalhe."""
    ids = [v.contrato_id for v in vendas if v.contrato_id is not None]
    if not ids:
        return set()
    linhas = Contrato.objects.filter(pk__in=ids).values_list("pk", "pdf", "pdf_assinado")
    return {pk for pk, pdf, assinado in linhas if pdf or assinado}


def _pdf_disponivel(venda: Venda, com_pdf: set[int] | None) -> bool:
    if venda.contrato_id is None:
        return False
    if com_pdf is not None:
        return venda.contrato_id in com_pdf
    contrato = _contrato_vigente(venda)
    return bool(contrato is not None and (contrato.pdf_assinado or contrato.pdf))


def _calculo(venda: Venda, usuario: Any = None) -> dict[str, Any] | None:
    if venda.origem != OrigemVenda.BALCAO or venda.preco_tabela_centavos is None:
        return None
    conta = services.calculo_da_venda(venda)
    return {
        "compra": services.bloco_da_compra(
            venda, conta.preco_final_centavos, getattr(usuario, "perfil", "")
        ),
        # VEN-04 (T-544): a conta da entrada + parcelas; o custo só para quem vê (USR-09).
        "parcelamento": calculo.parcelamento(
            conta, getattr(usuario, "perfil", "") in compra.VEEM_CUSTO
        ),
        "preco_tabela_centavos": conta.preco_tabela_centavos,
        "desconto_pct": conta.desconto_pct,
        "desconto_centavos": conta.desconto_centavos,
        "preco_final_centavos": conta.preco_final_centavos,
        "forma": conta.forma,
        "entrada_centavos": conta.entrada_centavos,
        "saldo_centavos": conta.saldo_centavos,
        "num_parcelas": conta.num_parcelas,
        "juros_pct": conta.juros_pct,
        "parcela_centavos": conta.parcela_centavos,
        "ultima_parcela_centavos": conta.ultima_parcela_centavos,
        "total_parcelas_centavos": conta.total_parcelas_centavos,
        "comissao_centavos": conta.comissao_centavos,
        "comissao_pct": conta.comissao_pct,
        "precisa_aprovacao": conta.precisa_aprovacao,
        "limite_desconto_pct": calculo.limite_efetivo(venda.desconto_aprovado_pct),
        # VEN-02 (T-545): o preço de tabela que sobe é só ao vivo, no `simular`.
        "desconto_por": conta.desconto_por,
        "preco_tabela_sobe": None,
        "aviso_preco_tabela": None,
    }


def _aprovacao(venda: Venda) -> dict[str, Any] | None:
    if not venda.aprovacao:
        return None
    gerentes = [g["nome"] for g in filiais_selectors.gerentes(venda.filial)]
    return {
        "situacao": venda.aprovacao,
        "pedido_id": venda.pedido_aprovacao_id,
        "desconto_pedido_pct": venda.desconto_pedido_pct,
        "desconto_aprovado_pct": venda.desconto_aprovado_pct,
        "desconto_aprovado_centavos": venda.desconto_aprovado_centavos,
        "motivo_recusa": venda.motivo_recusa or None,
        "texto": services.textos_da_aprovacao(venda, gerentes),
    }


def _origem_site(venda: Venda) -> dict[str, str] | None:
    """ "Contato pelo site em 07 out, 10:15" (`VEN-28`), no fuso da filial."""
    if venda.contato_site_em is None:
        return None
    return {"texto": f"Contato pelo site em {_dia_e_hora(venda.contato_site_em, venda)}"}


def _nome_no_site(venda: Venda, usuario: Any) -> str | None:
    """ "Nome no site: Carla S." só quando há cadastro com outro nome (`VEN-28`). O suporte vê
    mascarado (`AUD-09`)."""
    nome = venda.nome_no_site
    if not nome or venda.cliente is None or nome == venda.cliente.nome:
        return None
    return mascarar_nome(nome) if _suporte(usuario) else nome


def _assumir(venda: Venda, usuario: Any) -> dict[str, Any]:
    """ "Assumir" (`VEN-28`): a venda do site ainda sem vendedor, para quem vende na filial dela.
    Sem motivo quando não aparece: a tela só mostra o botão com `permitido`."""
    return {"permitido": services.pode_assumir(venda, usuario), "motivo": None}


TITULO_APAGAR_DADOS = "Apagar dados do interessado"
EM_ANDAMENTO_VAI_PARA_PERDIDA = "A venda em andamento vai para perdida."
USE_SO_A_PEDIDO = "Use só quando a pessoa pedir."


def _apagar_dados(venda: Venda, usuario: Any, *, com_janela: bool = False) -> dict[str, Any]:
    """ "Apagar dados do interessado" (`VEN-28`, `AUD-06`): só o administrador, na venda sem
    cadastro com o celular guardado. No detalhe, com o botão, a `janela` da confirmação: o nome,
    as vendas sem cadastro com o mesmo celular (todas as filiais) e a frase da venda em andamento
    (sem nenhuma em andamento, `null`). Na lista, a `janela` vem `null`."""
    permitido = services.pode_apagar_dados_interessado(venda, usuario)
    janela = None
    if permitido and com_janela:
        vendas = services.vendas_do_interessado(venda.interessado_celular)
        janela = {
            "titulo": TITULO_APAGAR_DADOS,
            "texto": (
                f"O nome e o celular de {venda.interessado_nome} saem destas vendas, sem volta:"
            ),
            "vendas": [
                {
                    "id": v.pk,
                    "codigo": v.codigo,
                    "veiculo": f"{v.veiculo.marca} {v.veiculo.modelo}".strip(),
                }
                for v in vendas
            ],
            "em_andamento": (
                EM_ANDAMENTO_VAI_PARA_PERDIDA
                if any(v.status in EM_ANDAMENTO for v in vendas)
                else None
            ),
            "aviso": USE_SO_A_PEDIDO,
        }
    return {"permitido": permitido, "motivo": None, "janela": janela}


TITULO_TROCAR_VENDEDOR = "Trocar vendedor"


def _trocar_vendedor(venda: Venda, usuario: Any, *, com_janela: bool = False) -> dict[str, Any]:
    """ "Trocar vendedor" (`VEN-28`, "Trocar o vendedor"): o gerente e o administrador, na venda
    de balcão em andamento que já tem vendedor. No detalhe, com o botão, a `janela`: a frase sem
    nome e as pessoas que podem receber a venda (vendedor, gerente e administrador ativos da
    filial), cada uma com a sua frase e `atual` no vendedor de agora. Na lista, `null`."""
    permitido = services.pode_trocar_vendedor(venda, usuario)
    janela = None
    if permitido and com_janela:
        janela = {
            "titulo": TITULO_TROCAR_VENDEDOR,
            "texto": services.frase_da_troca(None),
            "pessoas": [
                {
                    "id": p.pk,
                    "nome": p.nome,
                    "texto": services.frase_da_troca(p.nome),
                    "atual": p.pk == venda.vendedor_id,
                }
                for p in services.quem_pode_vender(venda)
            ],
            "botao": TITULO_TROCAR_VENDEDOR,
        }
    return {"permitido": permitido, "motivo": None, "janela": janela}


def _acoes(venda: Venda, usuario: Any) -> dict[str, Any]:
    mexe = services.pode_mexer(venda, usuario)
    # VEN-29 (T-543): com a locação gerada, a proposta não se edita mais.
    gerada = services.locacao_gerada(venda)
    edita = mexe and not gerada and venda.contrato_id is None and venda.status in EDITAVEIS
    e_compra = compra.e_compra(venda)
    # Na locação com compra não há contrato de compra e venda (VEN-29).
    na_assinatura = mexe and not e_compra and venda.status in services.NA_ASSINATURA
    sem_assinatura = venda.contrato_assinado_em is None and venda.entrada_paga_em is None
    return {
        "editar": edita,
        "enviar": edita,
        "registrar_resposta": mexe and not gerada and venda.status == StatusVenda.PROPOSTA,
        "pedir_aprovacao": edita,
        "gerar_locacao": (
            mexe
            and e_compra
            and not gerada
            and venda.status in services.NA_ASSINATURA
            and not getattr(usuario, "e_suporte", False)
        ),
        # Com a chave desligada (LOC-18), só a venda que já é compra muda, para voltar à normal.
        "mudar_modalidade": edita and (e_compra or services.compra_ligada_agora()),
        "perder": services.pode_perder(venda, usuario),
        # O cancelamento da venda de balcão é da fase 2; a da quitação nunca (VEN-11).
        "cancelar": False,
        "registrar_transferencia": services.pode_registrar_transferencia(venda, usuario),
        # Fase 1b (VEN-15, VEN-19): a etapa "Assinatura".
        "preparar_assinatura": na_assinatura and venda.contrato_id is None,
        "cancelar_assinatura": na_assinatura and venda.contrato_id is not None and sem_assinatura,
        "copiar_link_contrato": (
            na_assinatura
            and venda.contrato_assinado_em is None
            and contratos_selectors.pode_copiar_link(_contrato_vigente(venda))
        ),
        "reenviar_contrato": na_assinatura and venda.contrato_id is not None,
        "assumir": _assumir(venda, usuario),
        "apagar_dados_interessado": _apagar_dados(venda, usuario),
        "trocar_vendedor": _trocar_vendedor(venda, usuario),
    }


def _contrato_vigente(venda: Venda) -> Contrato | None:
    """O contrato ligado à venda (vigente ou o cancelado da perdida), lido uma vez por objeto."""
    if venda.contrato_id is None:
        return None
    if not hasattr(venda, "_contrato_lido"):
        venda._contrato_lido = (  # type: ignore[attr-defined]
            Contrato.objects.select_related("modelo", "cliente")
            .filter(pk=venda.contrato_id)
            .first()
        )
    contrato: Contrato | None = venda._contrato_lido  # type: ignore[attr-defined]
    return contrato


SITUACAO_DO_CONTRATO = {
    StatusContrato.GERADO: "Contrato gerado",
    StatusContrato.ENVIADO: "Aguardando assinatura. O cliente assina pelo celular.",
    StatusContrato.ASSINADO: "Contrato assinado",
    StatusContrato.CANCELADO: "Contrato cancelado",
}


MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


def _dia_e_hora(momento: datetime, venda: Venda) -> str:
    """O dia e a hora no fuso da filial: "07 out, 10:20"."""
    local = momento.astimezone(ZoneInfo(venda.filial.fuso))
    return f"{local.day:02d} {MESES[local.month - 1]}, {local:%H:%M}"


def _enviado_para(contrato: Contrato, usuario: Any) -> str | None:
    """O e-mail do cliente para onde o link foi (`VEN-15`). O envio só sai por e-mail quando o
    cliente tem e-mail (ADR 0034); o suporte vê mascarado (`AUD-09`)."""
    email = contrato.cliente.email if contrato.enviado_em is not None else ""
    if not email:
        return None
    return mascarar_email(email) if _suporte(usuario) else email


def _contrato(venda: Venda, usuario: Any) -> dict[str, Any] | None:
    """O bloco `contrato` (VEN-15, VEN-19): o resumo de `contratos` e a situação pronta, com
    o envio "Contrato enviado · 07 out, 10:20 · e-mail do cliente"."""
    contrato = _contrato_vigente(venda)
    resumo = contratos_selectors.resumo(contrato)
    if contrato is None or resumo is None:
        return None
    texto = SITUACAO_DO_CONTRATO[StatusContrato(contrato.status)]
    if contrato.status == StatusContrato.CANCELADO and venda.status == StatusVenda.PERDIDA:
        texto = "Cancelado · venda perdida"
    enviado_para = _enviado_para(contrato, usuario)
    enviado_texto = None
    if contrato.enviado_em is not None:
        partes = ["Contrato enviado", _dia_e_hora(contrato.enviado_em, venda)]
        enviado_texto = " · ".join([*partes, enviado_para] if enviado_para else partes)
    return {
        **resumo,
        "situacao_texto": texto,
        "enviado_para": enviado_para,
        "enviado_texto": enviado_texto,
    }


def _conta_entrada(venda: Venda) -> dict[str, Any] | None:
    """O bloco `conta_entrada` (VEN-15, VEN-19): "Aguardando pagamento · vence hoje"."""
    if venda.conta_entrada_id is None:
        return None
    conta: ContaReceber | None = ContaReceber.objects.filter(pk=venda.conta_entrada_id).first()
    if conta is None:
        return None
    pago_em = conta.pago_em if conta.status == StatusConta.PAGA else None
    forma_texto = FormaPagamento(conta.forma).label if pago_em and conta.forma else None
    if pago_em is not None:
        texto = f"Paga em {_dia_e_hora(pago_em, venda)}"
        if forma_texto:
            texto += f" · {forma_texto}"
    elif conta.status == StatusConta.CANCELADA:
        texto = "Cobrança cancelada"
    elif conta.vencimento == relogio.hoje():
        texto = "Aguardando pagamento · vence hoje"
    else:
        texto = f"Aguardando pagamento · venceu em {conta.vencimento:%d/%m/%Y}"
    return {
        "id": conta.pk,
        "status": conta.status,
        "valor_centavos": conta.valor_centavos,
        "vencimento": conta.vencimento,
        "texto": texto,
        "pago_em": pago_em,
        "forma_texto": forma_texto,
        "rotulo": f"Entrada de {formatar_reais(conta.valor_centavos)}",
    }


def _documentos(venda: Venda, usuario: Any) -> dict[str, Any] | None:
    """A etapa "Documentos" (VEN-14, VEN-19): o que falta no cadastro (`CLI-03`) e o cliente
    bloqueado ou inativo (`CLI-05`), com os textos prontos. Só antes de preparar a assinatura."""
    cliente = venda.cliente
    if (
        cliente is None
        or venda.status not in services.NA_ASSINATURA
        or venda.contrato_id is not None
    ):
        return None
    nome = cliente.nome
    pendencias = clientes_selectors.pendencias(cliente)
    gravidade, texto = "", ""
    if cliente.status == StatusCliente.BLOQUEADO:
        gravidade = "critica"
        texto = (
            f"{nome} está bloqueado e não pode comprar. A assinatura fica liberada depois do "
            "desbloqueio."
        )
        if getattr(usuario, "perfil", "") == "vendedor":
            texto += " Peça o desbloqueio ao gerente."
    elif cliente.status == StatusCliente.INATIVO:
        gravidade = "critica"
        texto = (
            f"{nome} está inativo e não pode comprar. O gerente ou o administrador reativa o "
            "cadastro."
        )
    elif pendencias:
        gravidade = "alerta"
        texto = f"Falta completar o cadastro de {nome} para preparar a assinatura."
    return {
        "pendencias": pendencias,
        "gravidade": gravidade or None,
        "texto": texto or None,
        "pode_preparar": not texto,
    }


def _texto_de_perder(venda: Venda, usuario: Any) -> str | None:
    """O diálogo "Marcar como perdida" (VEN-19). Nulo para quem não marca; a exceção é o vendedor
    com a entrada paga, que lê por que não marca. A venda do site sem vendedor, o vendedor só
    marca depois de assumir (`VEN-28`): até lá, nulo."""
    if (
        venda.status not in EM_ANDAMENTO
        or not services.pode_mexer(venda, usuario)
        or services.vendedor_sem_assumir(venda, usuario)
    ):
        return None
    if venda.entrada_paga_em is None:
        return "A venda sai das abertas e o veículo fica livre para outra proposta."
    if not services.pode_perder(venda, usuario):
        return services.SO_GERENTE_PERDE
    valor = venda.entrada_centavos or 0
    return (
        f"A entrada de {formatar_reais(valor)} já foi paga. O valor vira um reembolso a fazer "
        "para o cliente."
    )


def _conclusao(venda: Venda, comissao_centavos: int | None) -> str | None:
    """ "Venda concluída. As 12 parcelas estão em Contas a receber, a comissão de R$ 632,04 foi
    lançada e o veículo saiu da frota de locação." (VEN-19, VEN-0177)."""
    if venda.origem != OrigemVenda.BALCAO or venda.status != StatusVenda.VENDIDA:
        return None
    partes = []
    if venda.forma == "entrada_parcelas" and venda.num_parcelas:
        partes.append(f"as {venda.num_parcelas} parcelas estão em Contas a receber")
    if comissao_centavos:
        partes.append(f"a comissão de {formatar_reais(comissao_centavos)} foi lançada")
    partes.append("o veículo saiu da frota de locação")
    frase = ", ".join(partes[:-1]) + (" e " if len(partes) > 1 else "") + partes[-1]
    return f"Venda concluída. {frase[:1].upper()}{frase[1:]}."


def representacao(
    venda: Venda,
    usuario: Any,
    comissao_centavos: int | None = None,
    com_pdf: set[int] | None = None,
) -> dict[str, Any]:
    """O item da lista de `docs/api/vendas.md`. Na lista, `com_pdf` vem de
    `contratos_com_pdf`; sem ele, o contrato é lido aqui."""
    veiculo = venda.veiculo
    return {
        "id": venda.pk,
        "codigo": venda.codigo,
        "status": venda.status,
        "origem": venda.origem,
        "origem_rotulo": OrigemVenda(venda.origem).label,
        # VEN-29: a etiqueta do tipo de contrato, outra coisa que a origem (balcão ou site).
        "tipo_contrato": tipo_contrato(venda),
        "tipo_contrato_rotulo": TipoContrato(tipo_contrato(venda)).label,
        # VEN-01 (T-543): o preço do veículo vem travado; o digitado traz quem digitou.
        "preco_tabela_travado": services.preco_travado(venda),
        "modalidade": venda.modalidade,
        "condicoes_compra": compra.na_resposta(venda),
        "parcelamento": compra.parcelamento_na_resposta(venda),  # VEN-04 (T-544)
        "preco_tabela_digitado_por": (
            {"id": por.pk, "nome": por.nome}
            if (por := venda.preco_tabela_digitado_por) is not None
            else None
        ),
        "motivo_cancelamento": venda.motivo_cancelamento or None,
        "descricao": venda.descricao,
        "cliente": _cliente(venda),
        "interessado": _interessado(venda, usuario),
        "comprador_nome": _comprador(venda, usuario),
        # VEN-16: o celular do "Chamar no WhatsApp", do cliente ou do interessado (T-502, 1c).
        "comprador_celular": resumo.celular_do_comprador(venda, _suporte(usuario)),
        "veiculo": {
            "id": veiculo.pk,
            "placa": veiculo.placa,
            "modelo": f"{veiculo.marca} {veiculo.modelo}".strip(),
        },
        "filial": {"id": venda.filial_id, "nome": venda.filial.nome},
        "vendedor": _pessoa(venda.vendedor),
        "locacao": (
            {"id": venda.locacao_id, "codigo": venda.locacao.codigo} if venda.locacao else None
        ),
        "valor": venda.preco_final_centavos,
        "preco_final_centavos": venda.preco_final_centavos,
        "forma": venda.forma,
        "forma_texto": services.forma_texto(venda),
        "situacao_texto": services.situacao_texto(venda),
        "motivo_perda": venda.motivo_perda or None,
        "proposta_enviada_em": venda.proposta_enviada_em,
        "proposta_vence_em": services.vence_em(venda),
        "ultimo_contato_em": venda.ultimo_contato_em,
        "perdida_em": venda.perdida_em,
        "vendida_em": venda.vendida_em,
        "comissao_centavos": comissao_centavos,
        "transferencia": _transferencia(venda),
        "contrato_pdf_disponivel": _pdf_disponivel(venda, com_pdf),
        "origem_site": _origem_site(venda),
        "nome_no_site": _nome_no_site(venda, usuario),
        "acoes": _acoes(venda, usuario),
    }


def detalhe(venda: Venda, usuario: Any) -> dict[str, Any]:
    """A venda inteira: o item da lista, o `calculo`, a `aprovacao` e, da fase 1b, o
    `contrato`, a `conta_entrada`, os `documentos` e os textos da etapa (ADR 0042, item 14).
    `envio_texto` (T-503, `VEN-19`): o texto do estado "Proposta enviada"."""
    from . import envio

    comissao = comissoes([venda]).get(venda.pk)
    item = representacao(venda, usuario, comissao)
    item["acoes"]["apagar_dados_interessado"] = _apagar_dados(venda, usuario, com_janela=True)
    item["acoes"]["trocar_vendedor"] = _trocar_vendedor(venda, usuario, com_janela=True)
    return {
        **item,
        "calculo": _calculo(venda, usuario),
        "condicoes_texto": compra.texto_das_condicoes(venda, com_valor=True),
        "preco_tabela_digitado_texto": services.preco_digitado_texto(venda),
        # VEN-02 (T-545, ponto 4B): quem subiu o preço de tabela pelo preço final.
        "preco_tabela_aumentado_por": (
            {"id": por.pk, "nome": por.nome}
            if (por := venda.preco_tabela_aumentado_por) is not None
            else None
        ),
        "preco_tabela_aumentado_texto": services.preco_aumentado_texto(venda),
        "aprovacao": _aprovacao(venda),
        "contrato": _contrato(venda, usuario),
        "conta_entrada": _conta_entrada(venda),
        "documentos": _documentos(venda, usuario),
        "perder_texto": _texto_de_perder(venda, usuario),
        "conclusao_texto": _conclusao(venda, comissao),
        "envio_texto": envio.texto_do_detalhe(venda, _suporte(usuario)),
    }


# --- Interface interna (`vendas.md`) ---


def tipo_contrato(venda: Venda) -> str:
    """VEN-29: "Locação com compra" na modalidade dela (T-543) e na venda que nasceu na retirada;
    "Venda" em todas as outras."""
    if venda.modalidade == "locacao_compra" or venda.origem == OrigemVenda.LOCACAO_COMPRA:
        return TipoContrato.LOCACAO_COMPRA
    return TipoContrato.VENDA


def venda_da_quitacao(locacao_id: int) -> Venda | None:
    return base().filter(locacao_id=locacao_id).first()


def venda_da_locacao(locacao_id: int) -> dict[str, Any] | None:
    """O bloco `compra.venda` do detalhe da locação, sem as `acoes` (montadas por `locacoes`)."""
    venda = venda_da_quitacao(locacao_id)
    if venda is None:
        return None
    return {"id": venda.pk, "codigo": venda.codigo, "transferencia": _transferencia(venda)}


def _pendencia_da_transferencia(venda: Venda) -> dict[str, Any]:
    rotulo = f"Transferência no Detran · {placa_com_hifen(venda.veiculo.placa)}"
    dia = f"{services.data_da_quitacao(venda):%d/%m/%Y}"
    if venda.origem == OrigemVenda.LOCACAO_COMPRA:  # VEN-29: registra-se na ficha da locação
        return {
            "tipo": "transferencia_quitacao",
            "locacao_id": venda.locacao_id,
            "venda_id": venda.pk,
            "destino": {"chave": "locacoes", "id": venda.locacao_id},
            "rotulo": rotulo,
            "detalhe": (
                f"{services.nome_do_comprador(venda)} · "
                f"{venda.locacao.codigo if venda.locacao else ''} quitada em {dia}"
            ),
            "link": f"/locacoes/{venda.locacao_id}",
        }
    return {  # VEN-17 (T-502, fase 1b): a venda de balcão concluída
        "tipo": "transferencia_venda",
        "locacao_id": None,
        "venda_id": venda.pk,
        "destino": {"chave": "vendas", "id": venda.pk},
        "rotulo": rotulo,
        "detalhe": f"{services.nome_do_comprador(venda)} · {venda.codigo} vendida em {dia}",
        "link": f"/vendas/{venda.pk}",
    }


def transferencias_pendentes(filiais: Iterable[int]) -> list[dict[str, Any]]:
    """As vendas `vendida` sem transferência das filiais (a da quitação, `VEN-11`, e a de
    balcão, `VEN-17`), para as `pendencias.itens` do painel (`painel.md`, lido por
    `relatorios`). A mais antiga primeiro."""
    pendentes = base().filter(services.q_transferencia_pendente(), filial_id__in=list(filiais))
    return [_pendencia_da_transferencia(v) for v in pendentes.order_by("vendida_em", "id")]


def vendas_do_veiculo(veiculo_id: int) -> list[dict[str, Any]]:
    """As vendas do veículo para o histórico da ficha (ADR 0015), a mais nova primeiro, com a
    linha da transferência no Detran (CA-420-16). O interessado sem cadastro não entra: o
    histórico do veículo mostra o cliente."""
    itens = []
    vendas = base().filter(veiculo_id=veiculo_id, cliente__isnull=False).order_by("-id")
    for venda in vendas:
        registrada = venda.transferencia_registrada_por
        itens.append(
            {
                "id": venda.pk,
                "codigo": venda.codigo,
                "status": venda.status,
                "origem": venda.origem,
                "origem_rotulo": OrigemVenda(venda.origem).label,
                "descricao": venda.descricao,
                "cliente": _cliente(venda),
                "vendida_em": venda.vendida_em,
                "transferencia": _transferencia(venda),
                "transferencia_texto": (
                    f"Transferência no Detran feita em {venda.transferencia_feita_em:%d/%m/%Y}"
                    + (f" · {registrada.nome}" if registrada is not None else "")
                    if venda.transferencia_feita_em
                    else None
                ),
            }
        )
    return itens


def vendidas_entre(
    filiais: Iterable[int], inicio: Any, fim: Any, vendedor_id: int | None = None
) -> tuple[int, int]:
    """VEN-12: (número, soma dos preços finais) das vendas das filiais que viraram `vendida`
    entre `inicio` (inclusive) e `fim` (exclusive) e continuam `vendida`, das duas origens: a
    venda da locação com intenção de compra conta no mês da retirada (VEN-29). Com
    `vendedor_id`, só as dele (USR-08, o resumo das vendas da T-502)."""
    vendas = _vendidas_entre(filiais, inicio, fim, vendedor_id)
    totais = vendas.order_by().aggregate(quantidade=Count("id"), soma=Sum("preco_final_centavos"))
    return int(totais["quantidade"] or 0), int(totais["soma"] or 0)


def comissao_das_vendidas_entre(
    filiais: Iterable[int], inicio: Any, fim: Any, vendedor_id: int | None = None
) -> int:
    """FIN-09: soma da comissão viva (não estornada) das mesmas vendas de `vendidas_entre`, o
    "comissão R$ 936,00" de "Vendidas em outubro" (T-503). A venda da locação com intenção de
    compra não tem comissão de venda (VEN-29) e não soma nada. Com `vendedor_id`, só as dele."""
    ids = _vendidas_entre(filiais, inicio, fim, vendedor_id).values("id")
    soma = (
        Comissao.objects.filter(origem_tipo=services.ORIGEM, origem_id__in=ids)
        .exclude(status=StatusComissao.ESTORNADA)
        .aggregate(soma=Sum("valor_centavos"))["soma"]
    )
    return int(soma or 0)


def _vendidas_entre(
    filiais: Iterable[int], inicio: Any, fim: Any, vendedor_id: int | None
) -> QuerySet[Venda]:
    vendas = Venda.objects.filter(
        filial_id__in=list(filiais),
        status="vendida",
        vendida_em__gte=inicio,
        vendida_em__lt=fim,
    )
    if vendedor_id is not None:
        vendas = vendas.filter(vendedor_id=vendedor_id)
    return vendas


# --- Vitrine (T-418, ADR 0044, itens 3 e 11; lidos também pela T-483) ---


def configuracao_vitrine() -> ConfiguracaoVitrine:
    """A configuração da vitrine da empresa, criada vazia na primeira leitura (`VEN-22`, "A
    configuração nasce vazia"). Só quem tem o recurso `vitrine` chega aqui."""
    configuracao, _ = ConfiguracaoVitrine.objects.get_or_create(pk=1)
    return configuracao


def filial_exibida(configuracao: ConfiguracaoVitrine | None = None) -> Filial | None:
    """A filial do contato da vitrine e do PDF: a gravada, se ativa; senão a matriz atual (ADR
    0044, item 10, caso 2). Nada é gravado. Sem configuração (leitura do PDF sem o recurso),
    a gravada, se houver linha."""
    if configuracao is None:
        configuracao = ConfiguracaoVitrine.objects.select_related("filial_exibida").first()
    gravada = configuracao.filial_exibida if configuracao is not None else None
    if gravada is not None and gravada.ativo:
        return gravada
    matriz: Filial | None = Filial.objects.filter(matriz=True, ativo=True).first()
    return matriz


def empresa_operando() -> bool:
    """A empresa do schema num estado que opera: `em_teste`, `ativa` ou `inadimplente` (ponto
    T-483 · 1). Sem empresa (testes de unidade no schema de teste), opera."""
    status = getattr(conexao().tenant, "status", None)
    return status is None or status in STATUS_OPERANDO


def vitrine_aberta(configuracao: ConfiguracaoVitrine | None = None) -> bool:
    """O site abre (`VEN-24`, "Quando abre"; ADR 0045, item 3): o recurso `vitrine` no plano, a
    empresa num estado que opera e "Site publicado" ligado. Lê a configuração sem criar a linha:
    sem linha, fechada. Usada pelas rotas públicas, pela faixa do mostruário e pelo formulário."""
    if configuracao is None:
        configuracao = ConfiguracaoVitrine.objects.filter(pk=1).first()
    publicada = configuracao is not None and configuracao.publicada
    return tem_recurso(RECURSO_VITRINE) and empresa_operando() and publicada


def vitrine_no_ar(configuracao: ConfiguracaoVitrine | None = None) -> bool:
    """O estado efetivo da ADR 0044 (item 3), que passa a incluir o status da empresa (ADR 0045,
    item 3): o mesmo que `vitrine_aberta`. Nada é gravado na mudança de plano (`VEN-23`)."""
    return vitrine_aberta(configuracao)


def veiculos_no_site() -> QuerySet[Any]:
    """Os vendáveis com valor de venda e "No site" (`VEN-25`, T-543), com a vitrine no ar; senão
    nenhum (T-483)."""
    from apps.veiculos.models import Q_NO_MOSTRUARIO, Veiculo

    if not vitrine_no_ar():
        return Veiculo.objects.none()
    return Veiculo.objects.filter(Q_NO_MOSTRUARIO, na_vitrine__no_site=True)


def contatos_da_vitrine(desde: datetime) -> int:
    """Contatos recebidos pelo formulário da vitrine desde `desde` (`VEN-22`, ponto T-418 · 9):
    as vendas criadas por ele (`contato_site_em`, T-483). O repetido e o toque no WhatsApp não
    criam venda e não contam (`VEN-28`)."""
    return Venda.objects.filter(contato_site_em__gte=desde).count()


# --- Seção "Modalidade" da Nova venda (VEN-29, T-523) ---

MODALIDADE_VENDA = {
    "valor": "venda",
    "rotulo": "Venda normal",
    "ajuda": "Proposta, assinatura e pagamento da venda.",
}
# T-543: sem o `destino`; a escolha fica gravada na própria venda (`modalidade`).
MODALIDADE_LOCACAO_COMPRA = {
    "valor": "locacao_compra",
    "rotulo": "Locação com intenção de compra",
    "ajuda": (
        "O cliente paga as parcelas e fica com o veículo ao quitar. A proposta leva as parcelas, "
        "e a locação sai daqui."
    ),
}


def modalidades() -> dict[str, Any]:
    """`GET /api/vendas/modalidades/` (VEN-29): a seção "Modalidade" da Nova venda. Vem só com a
    locação com intenção de compra ligada (LOC-18) e o módulo de locação no plano; sem ela, a
    seção não aparece. Desde a T-543, a escolha fica gravada na venda (`modalidade`)."""
    mostrar = empresas_selectors.locacao_compra_ligada() and tem_recurso(Recurso.LOCACOES_VISTORIA)
    return {
        "mostrar": mostrar,
        "titulo": "Modalidade",
        "padrao": MODALIDADE_VENDA["valor"],
        "opcoes": [MODALIDADE_VENDA, MODALIDADE_LOCACAO_COMPRA] if mostrar else [],
    }
