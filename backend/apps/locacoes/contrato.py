"""O contrato da locação (fluxo da retirada, passo 3; `docs/api/contratos.md`).

`locacoes` monta os valores dos marcadores e chama `contratos`, que não conhece a locação. Os
valores saem prontos para ler: dinheiro em reais, datas no fuso da filial.
"""

import html
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from django.db import connection

from apps.contratos import origens
from apps.contratos import selectors as contratos_selectors
from apps.contratos import services as contratos
from apps.contratos.models import Contrato, Finalidade, StatusContrato
from apps.empresas.selectors import configuracao
from apps.financeiro import selectors as financeiro_selectors
from apps.veiculos.models import Combustivel
from comum import relogio
from comum.dinheiro import aplicar_percentual, formatar_reais
from comum.documentos import placa_com_hifen
from comum.empresa import nome_da_empresa
from comum.erros import Conflito

from .models import (
    FormaPagamento,
    Locacao,
    Periodicidade,
    StatusDesconto,
    StatusLocacao,
    TipoLocacao,
)

ORIGEM = "locacao"
S = StatusLocacao


# --- Formatos ---


def _cpf_ou_cnpj(digitos: str) -> str:
    if len(digitos) == 11:
        return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"
    if len(digitos) == 14:
        return f"{digitos[:2]}.{digitos[2:5]}.{digitos[5:8]}/{digitos[8:12]}-{digitos[12:]}"
    return digitos


def _telefone(digitos: str) -> str:
    if len(digitos) == 11:
        return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"
    if len(digitos) == 10:
        return f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}"
    return digitos


def _data(valor: Any) -> str:
    return valor.strftime("%d/%m/%Y") if valor else ""


def _momento(valor: datetime | None, fuso: str) -> str:
    return valor.astimezone(ZoneInfo(fuso)).strftime("%d/%m/%Y %H:%M") if valor else ""


def _pct(valor: Any) -> str:
    return f"{valor:.2f}%".replace(".", ",")


def _endereco(objeto: Any) -> str:
    partes = [f"{objeto.logradouro}, {objeto.numero}".strip(", ")]
    if objeto.complemento:
        partes.append(objeto.complemento)
    if objeto.bairro:
        partes.append(objeto.bairro)
    if objeto.cidade:
        partes.append(f"{objeto.cidade}/{objeto.uf}")
    return ", ".join(p for p in partes if p)


def _tabela_de_parcelas(locacao: Locacao) -> str:
    """HTML montado aqui, com os valores escapados; entra no texto como está."""
    linhas = "".join(
        f"<tr><td>{conta.numero_parcela}ª parcela</td><td>{_data(conta.vencimento)}</td>"
        f"<td>{html.escape(formatar_reais(conta.valor_centavos))}</td></tr>"
        for conta in financeiro_selectors.contas_da_origem(ORIGEM, locacao.pk)
        if conta.tipo == "parcela"
    )
    return (
        "<table><thead><tr><th>Parcela</th><th>Vencimento</th><th>Valor</th></tr></thead>"
        f"<tbody>{linhas}</tbody></table>"
    )


def valores(locacao: Locacao) -> dict[str, str]:
    """Todos os marcadores da lista fechada, para esta locação."""
    empresa: Any = getattr(connection, "tenant", None)
    filial, cliente, veiculo = locacao.filial, locacao.cliente, locacao.veiculo
    fuso = filial.fuso
    config = configuracao()
    efetivo = locacao.valor_periodo_centavos - aplicar_percentual(
        locacao.valor_periodo_centavos, locacao.desconto_pct
    )
    extras = [f"{e.nome} ({e.quantidade})" for e in locacao.extras.all()]
    cidade_da_empresa = getattr(empresa, "cidade", "") or filial.cidade
    uf_da_empresa = getattr(empresa, "uf", "") or filial.uf
    return {
        "empresa.nome": nome_da_empresa(),
        "empresa.razao_social": str(getattr(empresa, "razao_social", "") or ""),
        "empresa.cnpj": _cpf_ou_cnpj(str(getattr(empresa, "cnpj", "") or "")),
        "empresa.endereco": _endereco(filial),
        "empresa.cidade": f"{cidade_da_empresa}/{uf_da_empresa}",
        "filial.nome": filial.nome,
        "filial.cnpj": _cpf_ou_cnpj(filial.cnpj),
        "filial.endereco": _endereco(filial),
        "filial.telefone": _telefone(filial.telefone),
        "cliente.nome": cliente.nome,
        "cliente.cpf": _cpf_ou_cnpj(cliente.documento_claro()),
        "cliente.nascimento": _data(cliente.nascimento),
        "cliente.endereco": _endereco(cliente),
        "cliente.celular": _telefone(cliente.celular),
        "cliente.email": cliente.email,
        "cliente.cnh_numero": cliente.cnh_numero_claro(),
        "cliente.cnh_categoria": cliente.cnh_categoria or "",
        "cliente.cnh_validade": _data(cliente.cnh_validade),
        "cliente.responsavel_nome": cliente.responsavel_nome,
        "cliente.responsavel_cpf": _cpf_ou_cnpj(cliente.responsavel_cpf_claro()),
        "veiculo.marca": veiculo.marca,
        "veiculo.modelo": veiculo.modelo,
        "veiculo.placa": placa_com_hifen(veiculo.placa),
        "veiculo.chassi": veiculo.chassi,
        "veiculo.renavam": veiculo.renavam,
        "veiculo.ano": f"{veiculo.ano_fabricacao}/{veiculo.ano_modelo}",
        "veiculo.cor": veiculo.cor,
        "veiculo.km_saida": f"{locacao.km_saida or veiculo.km_atual:,}".replace(",", "."),
        "locacao.codigo": locacao.codigo,
        "locacao.inicio": _momento(locacao.inicio, fuso),
        "locacao.fim_previsto": _momento(locacao.fim_previsto, fuso),
        "locacao.periodicidade": str(Periodicidade(locacao.periodicidade).label).lower(),
        "locacao.plano": _nome_do_plano(locacao),
        "locacao.valor": formatar_reais(efetivo),
        "locacao.caucao": formatar_reais(locacao.caucao_centavos),
        "locacao.diaria_atraso": formatar_reais(locacao.diaria_centavos),
        "locacao.extras": ", ".join(extras) or "nenhum",
        "locacao.forma_pagamento": str(FormaPagamento(locacao.forma_pagamento).label),
        "locacao.parcelas": _tabela_de_parcelas(locacao),
        "locacao.tolerancia_atraso": f"{config.tolerancia_atraso_minutos} minutos",
        "cobranca.multa_atraso_pct": _pct(config.multa_atraso_pct),
        "cobranca.juros_mes_pct": _pct(config.juros_mes_pct),
        "contrato.data": relogio.agora().astimezone(ZoneInfo(fuso)).strftime("%d/%m/%Y"),
        "contrato.cidade_assinatura": f"{filial.cidade}/{filial.uf}",
        **_valores_da_compra(locacao),
        **valores_comuns(filial, cliente, veiculo),
    }


_MESES = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)


def data_por_extenso(dia: date) -> str:
    """ "07 de outubro de 2026"."""
    return f"{dia.day:02d} de {_MESES[dia.month - 1]} de {dia.year}"


def _cep(digitos: str) -> str:
    return f"{digitos[:5]}-{digitos[5:]}" if len(digitos) == 8 else digitos


def valores_comuns(filial: Any, cliente: Any, veiculo: Any) -> dict[str, str]:
    """Os marcadores comuns que entraram com o modelo de compra e venda do dono (T-532): e-mail
    da filial, CEP do cliente, combustível e a data do contrato por extenso. A locação e a
    venda preenchem os mesmos.

    Também cobrem a empresa sem os dados fiscais, para a assinatura e o bloco da locadora não
    ficarem sem nome: sem razão social, o nome de exibição; sem CNPJ da empresa, o da filial
    (o mesmo do cabeçalho do PDF). Vêm no fim do dicionário de valores e valem sobre os de cima."""
    hoje = relogio.agora().astimezone(ZoneInfo(filial.fuso)).date()
    combustivel = getattr(veiculo, "combustivel", None)
    empresa: Any = getattr(connection, "tenant", None)
    razao_social = str(getattr(empresa, "razao_social", "") or "") or nome_da_empresa()
    cnpj = str(getattr(empresa, "cnpj", "") or "") or filial.cnpj
    return {
        "empresa.razao_social": razao_social,
        "empresa.cnpj": _cpf_ou_cnpj(cnpj),
        "filial.email": filial.email,
        "cliente.cep": _cep(cliente.cep) if cliente is not None else "",
        # Veículo cadastrado antes da VEI-08 não tem combustível: o texto não fica com a lacuna.
        "veiculo.combustivel": (
            str(Combustivel(combustivel).label) if combustivel else "não informado"
        ),
        "contrato.data_extenso": data_por_extenso(hoje),
    }


def _nome_do_plano(locacao: Locacao) -> str:
    """O plano do veículo ("Semanal", "Entregador"); nas locações de antes, o plano especial ou
    a tabela."""
    if locacao.plano_veiculo is not None:
        return locacao.plano_veiculo.rotulo
    return locacao.plano_especial.nome if locacao.plano_especial else "Tabela"


UNIDADE_DA_COMPRA = {
    Periodicidade.DIARIA: ("dia", "dias"),
    Periodicidade.SEMANAL: ("semana", "semanas"),
    Periodicidade.QUINZENAL: ("quinzena", "quinzenas"),
    Periodicidade.MENSAL: ("mês", "meses"),
}


def _valores_da_compra(locacao: Locacao) -> dict[str, str]:
    """O grupo `compra` (LOC-16), só na locação com intenção de compra: o plano congelado, do
    veículo (VEI-16) ou, nas de antes, da categoria."""
    if locacao.tipo != TipoLocacao.INTENCAO_COMPRA:
        return {}
    if locacao.plano_compra is None and locacao.plano_compra_veiculo_id is None:
        return {}
    parcelas = locacao.compra_parcelas or 0
    valor = locacao.compra_valor_parcela_centavos or 0
    unidade = UNIDADE_DA_COMPRA[Periodicidade(locacao.periodicidade)]
    nome = locacao.plano_compra.nome if locacao.plano_compra else "Locação com compra"
    return {
        "compra.plano": nome,
        "compra.parcelas": str(parcelas),
        "compra.valor_parcela": formatar_reais(valor),
        "compra.ultima_parcela": formatar_reais(max(0, valor - locacao.caucao_centavos)),
        "compra.prazo": f"{parcelas} {unidade[0] if parcelas == 1 else unidade[1]}",
    }


def _com_relacoes(locacao_id: int) -> Locacao | None:
    return (
        Locacao.objects.select_related(
            "filial", "cliente", "veiculo", "plano_especial", "plano_compra", "plano_veiculo"
        )
        .filter(pk=locacao_id)
        .first()
    )


def _valores_por_id(locacao_id: int) -> dict[str, str] | None:
    locacao = _com_relacoes(locacao_id)
    return valores(locacao) if locacao else None


def registrar() -> None:
    """A prévia do modelo com dados reais lê os valores por aqui (chamado no `ready()`)."""
    origens.registrar(ORIGEM, _valores_por_id)


def _dados(locacao: Locacao) -> contratos.DadosDoContrato:
    completa = _com_relacoes(locacao.pk) or locacao
    return contratos.DadosDoContrato(
        origem_tipo=ORIGEM,
        origem_id=completa.pk,
        origem_codigo=completa.codigo,
        filial_id=completa.filial_id,
        cliente_id=completa.cliente_id,
        valores=valores(completa),
        # LOC-16: a locação com intenção de compra usa o modelo da finalidade dela.
        finalidade=(
            Finalidade.LOCACAO_COMPRA
            if completa.tipo == TipoLocacao.INTENCAO_COMPRA
            else Finalidade.LOCACAO
        ),
    )


# --- Ações ---


def contrato_na_hora(locacao: Locacao) -> bool:
    """Antes da retirada, ou depois da retirada à mão com a assinatura pendente (LOC-17)."""
    if locacao.status == S.AGUARDANDO_RETIRADA:
        return True
    return (
        locacao.retirada_a_mao
        and locacao.contrato_assinado_em is None
        and locacao.status in (S.ATIVA, S.DEVOLUCAO_ATRASADA)
    )


def gerar(locacao: Locacao) -> Contrato:
    """Locação `aguardando_retirada`, sem pedido de desconto pendente (o contrato sai com o
    preço decidido) e sem cancelamento em curso (`LOC-12`). 422 `IMP-04` sem modelo publicado;
    409 `contrato_existente`. `selectors.acoes` diz antes se passa (`gerar_contrato`). Também
    na locação retirada à mão sem contrato assinado (pendência da LOC-17)."""
    if not contrato_na_hora(locacao):
        raise Conflito(
            "contrato_fora_de_hora",
            "O contrato sai quando a locação está aguardando retirada.",
            {"status": locacao.status},
        )
    if locacao.desconto_status == StatusDesconto.PENDENTE:
        raise Conflito(
            "desconto_pendente",
            "O contrato sai depois da decisão do pedido de desconto.",
            {"pedido_aprovacao_id": locacao.pedido_desconto_id},
        )
    if locacao.cancelamento_status in (StatusDesconto.PENDENTE, StatusDesconto.APROVADO):
        raise Conflito(  # LOC-12, T-263
            "cancelamento_em_curso",
            "A locação tem um cancelamento em andamento.",
            {"cancelamento": locacao.cancelamento_status},
        )
    return contratos.gerar(_dados(locacao))


def gerar_aditivo(locacao: Locacao) -> Contrato:
    """`LOC-08`: chamado pela renovação (T-091). Não trava a renovação."""
    return contratos.gerar_aditivo(_dados(locacao))


def vigente(locacao: Locacao) -> Contrato | None:
    return contratos_selectors.contrato_vigente(ORIGEM, locacao.pk)


def cancelar_nao_assinados(locacao: Locacao, motivo: str) -> int:
    """Locação cancelada antes da retirada (LOC-12): o link do contrato e dos aditivos que ainda
    não foram assinados deixa de valer. O assinado fica como está."""
    cancelados = 0
    for item in Contrato.objects.filter(
        origem_tipo=ORIGEM,
        origem_id=locacao.pk,
        status__in=(StatusContrato.GERADO, StatusContrato.ENVIADO),
    ):
        contratos.cancelar(item, motivo)
        cancelados += 1
    return cancelados


def _sem_contrato() -> Conflito:
    return Conflito("sem_contrato", "Esta locação ainda não tem contrato. Gere o contrato.")


def reenviar(locacao: Locacao) -> Contrato:
    contrato = vigente(locacao)
    if contrato is None:
        raise _sem_contrato()
    return contratos.reenviar(contrato)


def copiar_link(locacao: Locacao, por: Any, ip: str | None = None) -> tuple[str, Contrato]:
    """Copiar link para assinar (T-411, `locacoes.md`): o link do contrato vigente, gerado agora.
    Não olha o status da locação: o contrato não assinado só existe antes da retirada, e o
    cancelamento da locação o cancela (`LOC-12`). Devolve o link e o contrato."""
    contrato = vigente(locacao)
    if contrato is None:
        raise _sem_contrato()
    token, contrato = contratos.gerar_link(contrato, por, ip)
    host = contratos_selectors.marca_e_host()[1]
    return contratos.link_de_assinatura(host, token), contrato
