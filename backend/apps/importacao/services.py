"""Regras da importação por planilha (IMP-02, IMP-03, IMP-05, IMP-09 a IMP-16;
docs/api/importacao.md).

Único lugar que grava em `Importacao` e `LinhaImportacao`. O status da importação muda só por
`comum.estados.transicionar`, com auditoria. Cada cadastro passa pelo serviço do app dono
(`veiculos.services.cadastrar`, `clientes.services.cadastrar`, `clientes.services.
completar_cadastro`, os `excluir` no desfazer), que audita em nome de quem pediu a importação
(o administrador ou o "Suporte Giro", nunca o Sistema).
"""

import json
import os
from datetime import timedelta
from typing import Any

from django.db import transaction
from django.db.models import Count, Q

from apps.clientes import exclusao as exclusao_de_clientes
from apps.clientes import services as clientes
from apps.clientes.models import Cliente
from apps.contas import selectors as contas
from apps.filiais.models import Filial
from apps.notificacoes.services import avisar
from apps.plataforma.services import registrar_passo_implantacao, vagas_no_plano
from apps.veiculos import exclusao as exclusao_de_veiculos
from apps.veiculos import services as veiculos
from apps.veiculos.models import Origem, Veiculo
from comum import arquivos, estados, relogio
from comum.auditoria import Categoria as CategoriaAuditoria
from comum.auditoria import TipoAtor, ator_atual, registrar_evento, retrato
from comum.erros import (
    Conflito,
    ErroDeNegocio,
    ErroDeRegra,
    ErroDeValidacao,
    LimiteDoPlano,
    NaoEncontrado,
)
from comum.tarefas import ator_para_fila, schema_atual

from . import colunas, linhas, planilha
from .models import (
    CONTAGENS,
    AcaoDaLinha,
    EscolhaJaCadastrados,
    Importacao,
    LinhaImportacao,
    StatusImportacao,
    StatusLinha,
    TipoImportacao,
)
from .selectors import celulas_da_linha, nome_generico, prazo_para_desfazer, valores

S = StatusImportacao
L = StatusLinha
DIAS_PARA_APAGAR = 30
EM_ANDAMENTO = (S.VALIDANDO, S.IMPORTANDO, S.DESFAZENDO)
ABERTAS = (S.VALIDADA, S.CONCLUIDA)  # aceitam correção, ignorar e importar
A_GRAVAR = (L.PRONTA, L.ACIMA_DO_LIMITE)  # mudando de plano, as de fora entram de novo
CORRIGIVEIS = (L.PRONTA, L.COM_ERRO, L.JA_CADASTRADO)
TIPO_DO_CONTEUDO = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
}
SUPORTE_GIRO = "Suporte Giro"


# --- Dados da linha (cifrados em clientes, ADR 0014) ---


def _guardar(linha: LinhaImportacao, tipo: str, dados: dict[str, str]) -> None:
    if tipo == TipoImportacao.CLIENTES:
        linha.definir_dados_cifrados(json.dumps(dados, ensure_ascii=False, sort_keys=True))
        linha.dados = {}
    else:
        linha.dados = dados


def _aplicar(linha: LinhaImportacao, resultado: linhas.Resultado) -> None:
    linha.erros = resultado.erros
    linha.avisos = resultado.avisos
    if resultado.erros:
        linha.status = L.COM_ERRO
    elif resultado.existente_id is not None:
        linha.status = L.JA_CADASTRADO  # IMP-12
    else:
        linha.status = L.PRONTA
    ja_cliente = linha.status == L.JA_CADASTRADO
    linha.objeto_tipo = "cliente" if ja_cliente else ""
    linha.objeto_id = resultado.existente_id if ja_cliente else None
    linha.chave_placa = resultado.chaves.get("placa", "")
    linha.chave_chassi = resultado.chaves.get("chassi", "")
    linha.chave_documento = resultado.chaves.get("documento", "")


def _contar(importacao: Importacao) -> None:
    por_status = dict(importacao.itens.values_list("status").annotate(n=Count("id")).order_by())
    # "Todas" (IMP-11, CA-542-09d): a linha excluída da importação (ignorada) sai da conta e
    # fica só em `ignoradas`.
    importacao.linhas = sum(n for status, n in por_status.items() if status != L.IGNORADA)
    importacao.prontas = por_status.get(L.PRONTA, 0)
    importacao.com_erro = por_status.get(L.COM_ERRO, 0)
    importacao.ja_cadastrados = por_status.get(L.JA_CADASTRADO, 0)
    importacao.importadas = por_status.get(L.IMPORTADA, 0)
    importacao.acima_do_limite = por_status.get(L.ACIMA_DO_LIMITE, 0)
    importacao.ignoradas = por_status.get(L.IGNORADA, 0)
    importacao.desfeitas = por_status.get(L.DESFEITA, 0)
    importacao.com_aviso = (
        importacao.itens.filter(status=L.PRONTA).exclude(Q(avisos=[]) | Q(avisos=None)).count()
    )


def _salvar_contagens(importacao: Importacao) -> None:
    _contar(importacao)
    importacao.save(update_fields=[*CONTAGENS, "atualizado_em"])


def _travar(importacao: Importacao) -> Importacao:
    travada: Importacao = Importacao.objects.select_for_update().get(pk=importacao.pk)
    return travada


def _apagar_arquivo(importacao: Importacao) -> None:
    if importacao.arquivo_caminho:
        arquivos.apagar_temporario(importacao.arquivo_caminho)
        importacao.arquivo_caminho = ""
        importacao.save(update_fields=["arquivo_caminho", "atualizado_em"])


def _fechada(importacao: Importacao) -> Conflito:
    return Conflito(
        "importacao_fechada",
        "Esta importação não aceita mudanças agora.",
        {"status": importacao.status},
    )


def _nome_do_ator() -> tuple[int | None, str]:
    ator = ator_atual()
    if ator.tipo == TipoAtor.SUPORTE:
        return None, SUPORTE_GIRO
    return (ator.id if ator.tipo == TipoAtor.USUARIO else None), ator.nome


# --- Envio ---


def _filial_padrao(tipo: str, filial_id: int | None) -> Filial | None:
    """IMP-08: uma filial por planilha. Com uma filial ativa só, ela, sem pergunta; com mais de
    uma, a escolhida no envio. Clientes não têm filial."""
    if tipo != TipoImportacao.VEICULOS:
        return None
    if filial_id is not None:
        escolhida: Filial | None = Filial.ativos.filter(pk=filial_id).first()
        if escolhida is None:
            raise ErroDeValidacao({"filial_id": ["Escolha uma filial ativa."]})
    else:
        ativas: list[Filial] = list(Filial.ativos.order_by("id")[:2])
        if not ativas:
            raise ErroDeValidacao({"filial_id": ["Cadastre a filial antes de importar veículos."]})
        if len(ativas) > 1:
            raise ErroDeValidacao({"filial_id": ["Escolha a filial dos veículos."]})
        escolhida = ativas[0]
    return escolhida


def em_andamento(tipo: str) -> Conflito:
    return Conflito(
        "importacao_em_andamento",
        "Já há uma planilha deste tipo sendo conferida, importada ou desfeita. Espere terminar.",
    )


def enviar(
    tipo: str, arquivo: Any, filial_id: int | None = None, *, origem: str = "tela"
) -> Importacao:
    """POST /api/importacoes/: confere o arquivo na hora (400) e agenda a ligação das colunas e
    a conferência de cada linha. Nada é gravado nos cadastros."""
    nome = os.path.basename(str(arquivo.name or "planilha"))[:255]
    conteudo = arquivo.read(planilha.MAX_BYTES + 1)
    planilha.ler(nome, conteudo)  # limites e conteúdo conferidos na hora (400)
    filial = _filial_padrao(tipo, filial_id)
    id_do_ator, nome_do_ator = _nome_do_ator()
    agora = relogio.agora()
    with transaction.atomic():
        if Importacao.objects.filter(tipo=tipo, status__in=EM_ANDAMENTO).exists():
            raise em_andamento(tipo)
        importacao = Importacao.objects.create(
            tipo=tipo,
            origem=origem,
            arquivo_nome=nome,
            filial_padrao=filial,
            escolha_ja_cadastrados=(
                EscolhaJaCadastrados.COMPLETAR if tipo == TipoImportacao.CLIENTES else ""
            ),
            enviada_por_id=id_do_ator,
            enviada_por_nome=nome_do_ator,
            enviada_em=agora,
            apagar_em=relogio.hoje() + timedelta(days=DIAS_PARA_APAGAR),
        )
        # Nome aleatório sob o prefixo do schema (AUD-05); o original fica só na tela.
        ext = planilha.extensao(nome)
        caminho = arquivos.caminho_privado(importacao, f"planilha.{ext}")
        arquivos.provedor().salvar(caminho, conteudo, TIPO_DO_CONTEUDO[ext])
        importacao.arquivo_caminho = caminho
        importacao.save(update_fields=["arquivo_caminho", "atualizado_em"])
        registrar_evento(
            "importacao.enviar",
            CategoriaAuditoria.CONFIGURACOES,
            objeto=importacao,
            depois=retrato(importacao),
            regra="IMP-02",
        )
        _agendar("importacao_validar", importacao)
    return importacao


def _agendar(nome: str, importacao: Importacao) -> None:
    from . import tasks

    tarefa = getattr(tasks, nome)
    schema = schema_atual()
    ator = ator_para_fila()
    transaction.on_commit(lambda: tarefa.delay(schema, importacao.pk, ator=ator))


# --- Conferência (task importacao_validar) ---


def _ler_celulas(importacao: Importacao) -> list[tuple[int, list[str]]] | None:
    """No envio, do arquivo (e as ligações nascem do cabeçalho, IMP-10); no "Ajustar", das
    células guardadas. `None` quando o arquivo não se lê (a importação falha)."""
    if importacao.colunas is not None:
        return [
            (item.numero, celulas_da_linha(item) or [])
            for item in importacao.itens.order_by("numero")
        ]
    try:
        conteudo = arquivos.provedor().ler(importacao.arquivo_caminho)
        leitura = planilha.ler(importacao.arquivo_nome, conteudo)
    except (ErroDeNegocio, KeyError, OSError) as problema:
        campos = getattr(problema, "campos", None) or {}
        mensagens = [m for lista in campos.values() for m in lista]
        importacao.aviso = {
            "codigo": "validacao",
            "mensagem": mensagens[0] if mensagens else "Não conseguimos ler a planilha.",
        }
        estados.transicionar(
            importacao, S.FALHOU, acao="importacao.falhar", regra="IMP-02", mais_campos=("aviso",)
        )
        _apagar_arquivo(importacao)
        return None
    importacao.colunas = colunas.ligar(importacao.tipo, leitura.cabecalhos)
    return [(lida.numero, lida.celulas) for lida in leitura.linhas]


def validar(importacao_id: int) -> None:
    """IMP-02, IMP-10, IMP-11: liga as colunas e confere cada linha, sem gravar nos cadastros.
    Idempotente: só age em importação `validando`, e uma nova tentativa começa as linhas do
    zero (as células guardadas ficam)."""
    importacao = Importacao.objects.filter(pk=importacao_id).first()
    if importacao is None or importacao.status != S.VALIDANDO:
        return
    lidas = _ler_celulas(importacao)
    if lidas is None:
        return
    tipo = importacao.tipo
    ligacoes = importacao.colunas or []
    contexto = linhas.Contexto.carregar(importacao.filial_padrao_id)
    primeiras: dict[tuple[str, str], int] = {}

    def repetida(campo: str, chave: str) -> int | None:
        return primeiras.get((campo, chave))

    novas = []
    for numero, celulas in lidas:
        linha = LinhaImportacao(importacao=importacao, numero=numero)
        linha.definir_celulas(json.dumps(celulas, ensure_ascii=False))
        lidos, longas = linhas.cortar(colunas.valores(tipo, ligacoes, celulas))
        _guardar(linha, tipo, lidos)
        resultado = linhas.validar(tipo, lidos, contexto, repetida, longas=longas)
        _aplicar(linha, resultado)
        for campo, chave in resultado.chaves.items():
            if chave:
                primeiras.setdefault((campo, chave), numero)
        novas.append(linha)
    with transaction.atomic():
        importacao.itens.all().delete()
        LinhaImportacao.objects.bulk_create(novas, batch_size=500)
        _contar(importacao)
        estados.transicionar(
            importacao,
            S.VALIDADA,
            acao="importacao.validar",
            regra="IMP-02",
            mais_campos=(*CONTAGENS, "colunas"),
        )
    # O de clientes sai assim que as linhas cifradas estão gravadas.
    if tipo == TipoImportacao.CLIENTES:
        _apagar_arquivo(importacao)


# --- "Ajustar" as colunas (IMP-10) ---


def _colunas_fixas() -> Conflito:
    return Conflito("colunas_fixas", "As colunas desta importação não mudam mais.")


def ajustar_colunas(importacao: Importacao, mudancas: list[dict[str, Any]]) -> Importacao:
    """POST .../colunas/: muda as ligações e refaz a conferência de todas as linhas, a partir
    das células enviadas (as correções feitas antes se perdem). Só em `validada`, antes do
    primeiro "Importar"."""
    tipo = importacao.tipo
    nomes = colunas.por_nome(tipo)
    with transaction.atomic():
        travada = _travar(importacao)
        if (
            travada.status != S.VALIDADA
            or travada.importada_em is not None
            or travada.colunas is None
        ):
            raise _colunas_fixas()
        ligacoes = [dict(lig) for lig in travada.colunas]
        for mudanca in mudancas:
            indice, campo = mudanca["indice"], mudanca.get("campo")
            if (
                indice >= len(ligacoes)
                or not ligacoes[indice]["cabecalho"]
                or (campo is not None and campo not in nomes)
            ):
                raise ErroDeValidacao({"ligacoes": ["Escolha um campo da lista."]})
            ligacoes[indice]["campo"] = campo or ""
        frases = colunas.repetidas(tipo, ligacoes) + colunas.problemas(tipo, ligacoes)
        if frases:
            raise ErroDeValidacao({"ligacoes": frases})
        travada.colunas = ligacoes
        estados.transicionar(
            travada,
            S.VALIDANDO,
            acao="importacao.ajustar_colunas",
            regra="IMP-10",
            mais_campos=("colunas",),
        )
        _agendar("importacao_validar", travada)
    importacao.refresh_from_db()
    importacao._status_salvo = importacao.status
    return importacao


# --- Quem já é cliente (IMP-12) ---


def escolher_ja_cadastrados(importacao: Importacao, escolha: str) -> Importacao:
    """PATCH: "Completar o cadastro" ou "Pular essas linhas". Só clientes."""
    if importacao.tipo != TipoImportacao.CLIENTES:
        raise ErroDeRegra("so_clientes", "Só a importação de clientes tem quem já é cliente.")
    with transaction.atomic():
        travada = _travar(importacao)
        if travada.status not in ABERTAS:
            raise _fechada(travada)
        travada.escolha_ja_cadastrados = escolha
        travada.save(update_fields=["escolha_ja_cadastrados", "atualizado_em"])
    importacao.refresh_from_db()
    return importacao


# --- Correção e ignorar ---


def _linha_aberta(importacao: Importacao, numero: int, permitidos: tuple[str, ...]) -> Any:
    if importacao.status not in ABERTAS:
        raise _fechada(importacao)
    linha = importacao.itens.select_for_update().filter(numero=numero).first()
    if linha is None:
        raise NaoEncontrado("nao_encontrado", "Linha não encontrada.")
    if linha.status not in permitidos:
        raise Conflito(
            "linha_fechada", "Esta linha não pode mais ser mudada.", {"status": linha.status}
        )
    return linha


def _repetida_no_banco(linha: LinhaImportacao) -> linhas.Repetida:
    """IMP-11, VEI-01, CLI-01: repetição de placa, chassi ou CPF/CNPJ com as outras linhas da
    importação, menos as ignoradas e as desfeitas, qualquer que seja o status (a linha com
    outro erro também conta). A primeira ocorrência na planilha fica sem o erro e as seguintes
    com ele; a já importada vale sempre, porque já está no cadastro."""

    def repetida(campo: str, chave: str) -> int | None:
        outra = (
            LinhaImportacao.objects.filter(
                importacao_id=linha.importacao_id, **{f"chave_{campo}": chave}
            )
            .exclude(pk=linha.pk)
            .exclude(status__in=(L.IGNORADA, L.DESFEITA))
            .filter(Q(numero__lt=linha.numero) | Q(status=L.IMPORTADA))
            .order_by("numero")
            .values_list("numero", flat=True)
            .first()
        )
        return int(outra) if outra is not None else None

    return repetida


def _chaves(linha: LinhaImportacao) -> set[tuple[str, str]]:
    return {
        (campo, chave)
        for campo, chave in (
            ("placa", linha.chave_placa),
            ("chassi", linha.chave_chassi),
            ("documento", linha.chave_documento),
        )
        if chave
    }


def _reconferir(
    importacao: Importacao, chaves: set[tuple[str, str]], exceto: int
) -> list[LinhaImportacao]:
    """IMP-11: depois de corrigir ou ignorar uma linha, as outras que tinham a chave antiga
    dela ou têm a nova (placa, chassi ou CPF/CNPJ) são conferidas de novo, e a repetição
    aparece ou some. A célula longa demais continua com o erro (o guardado já vem cortado)."""
    filtro = Q()
    for campo, chave in chaves:
        filtro |= Q(**{f"chave_{campo}": chave})
    if not filtro:
        return []
    contexto = linhas.Contexto.carregar(importacao.filial_padrao_id)
    outras = (
        importacao.itens.select_for_update()
        .filter(filtro, status__in=CORRIGIVEIS)
        .exclude(pk=exceto)
        .order_by("numero")
    )
    mudadas = []
    for outra in outras:
        longas = [e["campo"] for e in outra.erros or [] if e.get("resumo") == linhas.LONGA]
        resultado = linhas.validar(
            importacao.tipo,
            valores(outra, importacao.tipo),
            contexto,
            _repetida_no_banco(outra),
            longas=longas,
        )
        _aplicar(outra, resultado)
        outra.save()
        mudadas.append(outra)
    return mudadas


# --- Veículo de cada modelo (IMP-08) ---


def _segue_o_modelo(dados: dict[str, Any]) -> bool:
    return dados.get(linhas.TIPO_PROPRIO) != "1"


def _chave(dados: dict[str, Any]) -> str:
    return linhas.chave_do_modelo(str(dados.get("marca", "")), str(dados.get("modelo", "")))


def tipo_do_modelo(importacao: Importacao, chave: str, exceto: int) -> str:
    """O veículo escolhido para o modelo: o das linhas dele que seguem o modelo, inclusive as
    já importadas. Vazio quando o modelo ainda não tem escolha (a linha fica em Moto)."""
    for item in importacao.itens.exclude(status=L.IGNORADA).exclude(pk=exceto).order_by("numero"):
        if _segue_o_modelo(item.dados) and _chave(item.dados) == chave:
            escolhido = str(item.dados.get(linhas.TIPO, ""))
            if linhas.tipo_valido(escolhido):
                return escolhido
    return ""


def _tipo_valido(tipo: Any) -> str:
    if not linhas.tipo_valido(tipo):
        raise ErroDeValidacao({"tipo_veiculo": ["Escolha moto ou carro."]})
    return str(tipo)


def escolher_tipos(importacao: Importacao, modelos: list[dict[str, Any]]) -> Importacao:
    """POST .../tipos/: o veículo (moto ou carro) de cada modelo vale para as linhas dele que
    seguem o modelo (as exceções de "Corrigir aqui" ficam como estão)."""
    if importacao.tipo != TipoImportacao.VEICULOS:
        raise ErroDeRegra("so_veiculos", "Só a importação de veículos escolhe o veículo.")
    with transaction.atomic():
        travada = _travar(importacao)
        if travada.status not in ABERTAS:
            raise _fechada(travada)
        escolhas = {
            linhas.chave_do_modelo(m["marca"], m["modelo"]): _tipo_valido(m["tipo_veiculo"])
            for m in modelos
        }
        mudadas = []
        for item in travada.itens.filter(status__in=(*A_GRAVAR, L.COM_ERRO)):
            tipo = escolhas.get(_chave(item.dados))
            if tipo and _segue_o_modelo(item.dados):
                item.dados = {**item.dados, linhas.TIPO: tipo}
                mudadas.append(item)
        LinhaImportacao.objects.bulk_update(mudadas, ["dados"], batch_size=500)
    importacao.refresh_from_db()
    return importacao


def _tipo_na_correcao(
    importacao: Importacao,
    linha: LinhaImportacao,
    atuais: dict[str, str],
    tipo_veiculo: str | None,
    mudar_tipo: bool,
) -> dict[str, str]:
    """A exceção da linha (`tipo_veiculo`) ou o veículo do modelo dela, que pode ter mudado
    com a correção da marca ou do modelo."""
    campos = {c: t for c, t in atuais.items() if c not in linhas.INTERNAS}
    proprio = tipo_veiculo is not None if mudar_tipo else not _segue_o_modelo(linha.dados)
    if proprio:
        escolhido = tipo_veiculo if mudar_tipo else linha.dados.get(linhas.TIPO)
        campos[linhas.TIPO] = _tipo_valido(escolhido)
        campos[linhas.TIPO_PROPRIO] = "1"
        return campos
    do_modelo = tipo_do_modelo(importacao, _chave(campos), exceto=linha.pk)
    if do_modelo:
        campos[linhas.TIPO] = do_modelo
    return campos


def corrigir(
    importacao: Importacao,
    numero: int,
    dados: dict[str, Any],
    tipo_veiculo: str | None = None,
    *,
    mudar_tipo: bool = False,
) -> LinhaImportacao:
    """Corrigir na célula (IMP-11): junta os campos corrigidos e confere a linha na hora. Em
    veículos, com `mudar_tipo`, `tipo_veiculo` dá à linha um veículo só dela (exceção do
    modelo) e `None` a faz voltar a seguir o modelo. A linha que segue o modelo fica com o
    veículo que o modelo tem; o modelo novo, só na correção, começa em Moto (IMP-08)."""
    conhecidas = {c.nome for c in colunas.campos(importacao.tipo)} - {colunas.ANO_JUNTO}
    with transaction.atomic():
        travada = _travar(importacao)
        linha = _linha_aberta(travada, numero, CORRIGIVEIS)
        antigas = _chaves(linha)
        atuais = valores(linha, travada.tipo)
        for coluna, valor in dados.items():
            if coluna in conhecidas:  # o que não é campo é descartado
                atuais[coluna] = planilha.texto(valor)
        atuais = {coluna: texto for coluna, texto in atuais.items() if texto}
        atuais, longas = linhas.cortar(atuais)
        if travada.tipo == TipoImportacao.VEICULOS:
            atuais = _tipo_na_correcao(travada, linha, atuais, tipo_veiculo, mudar_tipo)
        contexto = linhas.Contexto.carregar(travada.filial_padrao_id)
        resultado = linhas.validar(
            travada.tipo, atuais, contexto, _repetida_no_banco(linha), longas=longas
        )
        _guardar(linha, travada.tipo, atuais)
        _aplicar(linha, resultado)
        linha.save()
        _reconferir(travada, antigas | _chaves(linha), exceto=linha.pk)
        _salvar_contagens(travada)
    importacao.refresh_from_db()
    return linha  # type: ignore[no-any-return]


def ignorar(importacao: Importacao, numero: int) -> LinhaImportacao:
    """Tira a linha da importação."""
    with transaction.atomic():
        travada = _travar(importacao)
        linha = _linha_aberta(travada, numero, (*CORRIGIVEIS, L.ACIMA_DO_LIMITE))
        linha.status = L.IGNORADA
        linha.save(update_fields=["status", "atualizado_em"])
        _reconferir(travada, _chaves(linha), exceto=linha.pk)  # a repetida dela fica livre
        _salvar_contagens(travada)
    importacao.refresh_from_db()
    return linha  # type: ignore[no-any-return]


def cancelar(importacao: Importacao) -> Importacao:
    """Só `validada`; nada vai para os cadastros."""
    estados.transicionar(importacao, S.CANCELADA, acao="importacao.cancelar")
    return importacao


# --- Importar (task importacao_importar) ---


def nada_para_importar() -> ErroDeRegra:
    return ErroDeRegra("nada_para_importar", "Não há linha pronta para importar.")


def importar(importacao: Importacao) -> Importacao:
    """POST .../importar/: `importando`, e a task grava as linhas prontas e completa (ou pula)
    quem já é cliente. O primeiro "Importar" começa as 24 horas do desfazer (IMP-15)."""
    with transaction.atomic():
        travada = _travar(importacao)
        if travada.status in ABERTAS:
            faltando = (
                colunas.problemas(travada.tipo, travada.colunas or []) if travada.colunas else []
            )
            if faltando:
                raise ErroDeRegra("ajustar_colunas", faltando[0])
            if not travada.itens.filter(status__in=(*A_GRAVAR, L.JA_CADASTRADO)).exists():
                raise nada_para_importar()
        mais: tuple[str, ...] = ()
        if travada.importada_em is None:
            travada.importada_em = relogio.agora()
            mais = ("importada_em",)
        estados.transicionar(
            travada, S.IMPORTANDO, acao="importacao.importar", regra="IMP-03", mais_campos=mais
        )
        _agendar("importacao_importar", travada)
    importacao.refresh_from_db()
    importacao._status_salvo = importacao.status
    return importacao


def _cadastrar(importacao: Importacao, dados: dict[str, Any]) -> Any:
    if importacao.tipo == TipoImportacao.VEICULOS:
        origem = veiculos.OrigemDaMudanca(Origem.IMPORTACAO, importacao.pk)
        return veiculos.cadastrar(dados, origem=origem)
    return clientes.cadastrar(dados)


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def _aviso_do_limite(gravadas: int, fora: int, plano: str) -> dict[str, str]:
    ficaram = "ficou" if fora == 1 else "ficaram"
    return {
        "codigo": "IMP-03",
        "mensagem": (
            f"Importamos {_plural(gravadas, 'veículo', 'veículos')}, o limite do plano {plano}. "
            f"{fora} {ficaram} de fora: mude de plano para importar o resto."
        ),
    }


def _completar(linha: LinhaImportacao, texto: dict[str, str], dados: dict[str, Any]) -> None:
    """IMP-12: completa o cliente que já existe e guarda, na linha cifrada, o que preencheu."""
    try:
        with transaction.atomic():
            preenchidos = clientes.completar_cadastro(int(linha.objeto_id or 0), dados)
    except NaoEncontrado:
        linha.status = L.COM_ERRO
        linha.objeto_tipo, linha.objeto_id = "", None
        linha.erros = [
            linhas.erro(
                "cpf_cnpj",
                "O cliente foi excluído. Corrija a linha para importar como cliente novo",
                "CLI-13",
                "cliente excluído",
            )
        ]
        return
    except ErroDeNegocio as problema:
        linha.status = L.COM_ERRO
        linha.erros = linhas.erros_do_cadastro(TipoImportacao.CLIENTES, problema, texto)
        return
    _guardar(
        linha,
        TipoImportacao.CLIENTES,
        {**texto, linhas.PREENCHIDOS: json.dumps(preenchidos, ensure_ascii=False)},
    )
    linha.status, linha.erros = L.IMPORTADA, []
    linha.acao = AcaoDaLinha.COMPLETADO


def gravar(importacao_id: int) -> None:
    """IMP-03, IMP-12: grava as linhas prontas na ordem da planilha, cada uma no próprio
    savepoint, até o limite do plano (o `UsoEmpresa` fica travado do começo ao fim). Quem já é
    cliente é completado ou pulado, pela escolha da importação. Idempotente: só age em
    importação `importando`."""
    importacao = Importacao.objects.filter(pk=importacao_id).first()
    if importacao is None or importacao.status != S.IMPORTANDO:
        return
    tipo = importacao.tipo
    with transaction.atomic():
        importacao = _travar(importacao)
        vagas = vagas_no_plano("veiculos") if tipo == TipoImportacao.VEICULOS else None
        contexto = linhas.Contexto.carregar(importacao.filial_padrao_id)
        pular = importacao.escolha_ja_cadastrados == EscolhaJaCadastrados.PULAR
        gravadas = fora = 0
        a_gravar = importacao.itens.filter(status__in=(*A_GRAVAR, L.JA_CADASTRADO))
        for linha in a_gravar.order_by("numero"):
            texto = valores(linha, tipo)
            convertida = linhas.converter(tipo, texto, contexto)
            if linha.status == L.JA_CADASTRADO and pular:
                linha.status = L.IGNORADA  # IMP-12: nenhum cadastro muda
            elif linha.status == L.JA_CADASTRADO:
                _completar(linha, texto, convertida.dados)
                gravadas += linha.status == L.IMPORTADA
            elif vagas is not None and vagas.cabem is not None and gravadas >= vagas.cabem:
                linha.status, linha.erros = L.ACIMA_DO_LIMITE, []
            elif convertida.erros:
                linha.status, linha.erros = L.COM_ERRO, convertida.erros
            else:
                try:
                    with transaction.atomic():
                        objeto = _cadastrar(importacao, convertida.dados)
                except LimiteDoPlano:
                    linha.status, linha.erros = L.ACIMA_DO_LIMITE, []
                except Conflito as problema:
                    if tipo == TipoImportacao.CLIENTES and problema.codigo == "CLI-01":
                        # O CPF virou de um cliente no meio do caminho: já cadastrado.
                        linha.status, linha.erros = L.JA_CADASTRADO, []
                        linha.objeto_tipo = "cliente"
                        linha.objeto_id = (problema.detalhes or {}).get("cliente_id")
                    else:
                        linha.status = L.COM_ERRO
                        linha.erros = linhas.erros_do_cadastro(tipo, problema, texto)
                except ErroDeNegocio as problema:
                    linha.status = L.COM_ERRO
                    linha.erros = linhas.erros_do_cadastro(tipo, problema, texto)
                else:
                    gravadas += 1
                    linha.status, linha.erros = L.IMPORTADA, []
                    linha.acao = AcaoDaLinha.CRIADO
                    linha.objeto_tipo = "veiculo" if tipo == TipoImportacao.VEICULOS else "cliente"
                    linha.objeto_id = objeto.pk
            fora += linha.status == L.ACIMA_DO_LIMITE
            linha.save()
        importacao.aviso = _aviso_do_limite(gravadas, fora, vagas.plano) if fora and vagas else None
        importacao.concluida_em = relogio.agora()
        _contar(importacao)
        estados.transicionar(
            importacao,
            S.CONCLUIDA,
            acao="importacao.concluir",
            regra="IMP-03",
            mais_campos=(*CONTAGENS, "aviso", "concluida_em"),
        )
        registrar_passo_implantacao("importar")  # IMP-05: etapa "Dados" do funil
        _avisar_conclusao(importacao, gravadas)


def interromper(importacao_id: int) -> None:
    """A gravação passou do tempo: nada ficou gravado e a importação volta para `validada`."""
    importacao = Importacao.objects.filter(pk=importacao_id, status=S.IMPORTANDO).first()
    if importacao is not None:
        estados.transicionar(
            importacao, S.VALIDADA, acao="importacao.interromper", motivo="Tempo esgotado"
        )


def _avisar_conclusao(importacao: Importacao, gravadas: int) -> None:
    ator = ator_atual()
    if ator.tipo == TipoAtor.USUARIO and ator.id is not None:
        destinatarios: list[int] = [ator.id]
    else:
        destinatarios = list(contas.administradores().values_list("id", flat=True))
    if importacao.tipo == TipoImportacao.VEICULOS:
        o_que = _plural(gravadas, "veículo importado", "veículos importados")
        link = "/veiculos"
    else:
        o_que = _plural(gravadas, "cliente importado", "clientes importados")
        link = "/clientes"
    avisar(
        destinatarios,
        tipo="importacao_concluida",
        titulo=f"Importação concluída: {o_que}",
        link="/implantacao" if importacao.origem == "implantacao" else link,
    )


# --- Desfazer (IMP-15, task importacao_desfazer) ---


def fora_do_prazo() -> Conflito:
    return Conflito("IMP-15", "Passaram 24 horas do primeiro Importar: não dá mais para desfazer.")


def desfazer(importacao: Importacao) -> Importacao:
    """POST .../desfazer/: até 24 horas do primeiro "Importar". `desfazendo`, e a task tira o
    que a importação criou e ainda não tem histórico."""
    with transaction.atomic():
        travada = _travar(importacao)
        if travada.status != S.CONCLUIDA:
            raise _fechada(travada)
        ate = prazo_para_desfazer(travada)
        if ate is None or relogio.agora() > ate:
            raise fora_do_prazo()
        _, travada.desfeita_por_nome = _nome_do_ator()
        estados.transicionar(
            travada,
            S.DESFAZENDO,
            acao="importacao.pedir_desfazer",
            regra="IMP-15",
            mais_campos=("desfeita_por_nome",),
        )
        _agendar("importacao_desfazer", travada)
    importacao.refresh_from_db()
    importacao._status_salvo = importacao.status
    return importacao


def _excluir_veiculo(veiculo_id: int, desde: Any) -> tuple[bool, list[str]] | None:
    """`(saiu, histórico achado)`; `None` quando o veículo já não existe ou não nasceu desta
    importação (criado antes dela: nunca se exclui o que a importação não criou)."""
    veiculo = Veiculo.objects.filter(pk=veiculo_id, criado_em__gte=desde).first()
    if veiculo is None:
        return None
    try:
        with transaction.atomic():
            veiculos.excluir(veiculo, clientes.MOTIVO_IMPORTACAO_DESFEITA)
    except Conflito as problema:
        return False, list((problema.detalhes or {}).get("historico") or [])
    return True, []


def _excluir_cliente(cliente_id: int, desde: Any) -> tuple[bool, list[str]] | None:
    cliente = Cliente.objects.filter(pk=cliente_id, criado_em__gte=desde).first()
    if cliente is None:
        return None
    try:
        with transaction.atomic():
            clientes.excluir(cliente, clientes.MOTIVO_IMPORTACAO_DESFEITA)
    except Conflito as problema:
        historico = list((problema.detalhes or {}).get("historico") or [])
        return False, historico or ["bloqueado"]
    return True, []


def _por_que_ficaram(tipo: str, ficaram: int, achados: set[str]) -> str | None:
    """ "1 veículo ficou porque já tem locação.", "2 clientes ficaram porque já têm locação e
    conta." Os tipos de histórico na ordem e com os nomes da VEI-22 e da CLI-13."""
    if not ficaram:
        return None
    if tipo == TipoImportacao.VEICULOS:
        quem = _plural(ficaram, "veículo ficou", "veículos ficaram")
        ordem: tuple[tuple[str, str], ...] = exclusao_de_veiculos.HISTORICO
    else:
        quem = _plural(ficaram, "cliente ficou", "clientes ficaram")
        ordem = exclusao_de_clientes.HISTORICO
    nomes = [nome for codigo, nome in ordem if codigo in achados]
    partes = []
    if nomes:
        tem = "tem" if ficaram == 1 else "têm"
        partes.append(f"já {tem} {exclusao_de_veiculos.juntar(nomes)}")
    if "bloqueado" in achados:
        partes.append("está bloqueado" if ficaram == 1 else "estão bloqueados")
    return f"{quem} porque {' ou '.join(partes)}."


def executar_desfazer(importacao_id: int) -> None:
    """IMP-15: numa transação só, cada veículo ou cliente criado sai como no "Excluir" (VEI-22,
    CLI-13), o que tem histórico fica, e os campos que o "Completar" preencheu voltam a vazio
    se ninguém os mudou. Idempotente: só age em importação `desfazendo`."""
    importacao = Importacao.objects.filter(pk=importacao_id).first()
    if importacao is None or importacao.status != S.DESFAZENDO:
        return
    tipo = importacao.tipo
    with transaction.atomic():
        importacao = _travar(importacao)
        sairam = ficaram = completados = 0
        achados: set[str] = set()
        # Os cadastros desta importação nasceram depois dela (mesmo relógio do banco).
        desde = importacao.criado_em
        for linha in importacao.itens.filter(status=L.IMPORTADA).order_by("numero"):
            objeto_id = int(linha.objeto_id or 0)
            if linha.acao == AcaoDaLinha.COMPLETADO:  # IMP-12: só volta o que foi preenchido
                texto = valores(linha, tipo)
                preenchidos = json.loads(texto.get(linhas.PREENCHIDOS) or "{}")
                completados += bool(clientes.esvaziar_completados(objeto_id, preenchidos))
                linha.status = L.DESFEITA
                linha.save(update_fields=["status", "atualizado_em"])
                continue
            if linha.acao != AcaoDaLinha.CRIADO:
                continue  # sem a ação gravada, nada se exclui (Segurança no #907, baixo 1)
            if tipo == TipoImportacao.VEICULOS:
                feito = _excluir_veiculo(objeto_id, desde)
            else:
                feito = _excluir_cliente(objeto_id, desde)
            if feito is None:
                continue  # já excluído à mão: fica como está
            saiu, historico = feito
            if saiu:
                sairam += 1
                linha.status = L.DESFEITA
                linha.save(update_fields=["status", "atualizado_em"])
            else:
                ficaram += 1
                achados.update(historico)
        importacao.resultado_desfazer = {
            "em": relogio.agora().isoformat(),
            "sairam": sairam,
            "ficaram": ficaram,
            "completados_desfeitos": completados,
            "mensagem": _por_que_ficaram(tipo, ficaram, achados),
        }
        _contar(importacao)
        estados.transicionar(
            importacao,
            S.DESFEITA,
            acao="importacao.desfazer",
            regra="IMP-15",
            mais_campos=(*CONTAGENS, "resultado_desfazer"),
        )


def interromper_desfazer(importacao_id: int) -> None:
    """O desfazer passou do tempo: nada saiu, e a importação volta para `concluida`."""
    importacao = Importacao.objects.filter(pk=importacao_id, status=S.DESFAZENDO).first()
    if importacao is not None:
        estados.transicionar(
            importacao, S.CONCLUIDA, acao="importacao.interromper", motivo="Tempo esgotado"
        )


# --- Limpeza (task importacao_limpar) ---


def limpar_vencidas() -> int:
    """Arquivo e linhas saem 30 dias depois do envio: não são registro de negócio. A importação
    que gravou algum cadastro fica, sem as linhas, para as "Importações anteriores" (IMP-15)."""
    vencidas = list(Importacao.objects.filter(apagar_em__lte=relogio.hoje()))
    limpas = 0
    for importacao in vencidas:
        if importacao.arquivo_caminho:
            arquivos.apagar_temporario(importacao.arquivo_caminho)
        if importacao.importada_em is None and not importacao.importadas:
            importacao.delete()
            limpas += 1
            continue
        if importacao.itens.exists() or importacao.arquivo_caminho or _com_nomes(importacao):
            importacao.itens.all().delete()
            importacao.arquivo_caminho = ""
            if importacao.tipo == TipoImportacao.CLIENTES:
                _sem_nomes(importacao)
            importacao.save(
                update_fields=["arquivo_caminho", "arquivo_nome", "colunas", "atualizado_em"]
            )
            limpas += 1
    return limpas


def _com_nomes(importacao: Importacao) -> bool:
    """A importação de clientes que ainda tem o nome do arquivo ou os cabeçalhos da planilha."""
    if importacao.tipo != TipoImportacao.CLIENTES:
        return False
    cabecalhos = [lig.get("cabecalho", "") for lig in importacao.colunas or []]
    return importacao.arquivo_nome != nome_generico(importacao) or any(
        c and not c.startswith("Coluna ") for c in cabecalhos
    )


def _sem_nomes(importacao: Importacao) -> None:
    """Segurança no #907 (médio 2): o nome do arquivo e os cabeçalhos de clientes podem trazer
    dado pessoal (a planilha sem cabeçalho põe a primeira linha ali). Na importação que fica
    depois dos 30 dias, o arquivo vira "planilha de clientes.csv" e cada cabeçalho, "Coluna N";
    as ligações (`campo`) ficam."""
    importacao.arquivo_nome = nome_generico(importacao)
    importacao.colunas = [
        {"cabecalho": f"Coluna {indice + 1}" if lig.get("cabecalho") else "", "campo": lig["campo"]}
        for indice, lig in enumerate(importacao.colunas or [])
    ]
