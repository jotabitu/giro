"""Regras de contratos: modelos (S-09), contrato gerado, link de assinatura (S-15) e aditivo
(`LOC-08`). Interface para os outros apps em `docs/api/contratos.md`.

Quem chama (`locacoes`; `vendas` na fase 2) monta os valores dos marcadores e manda a origem
genérica: este app não conhece a locação. O PDF e o envio do link saem numa tarefa depois do
commit; o token é criado na tarefa e nunca passa pela fila.
"""

import hashlib
import secrets
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.http import Http404
from rest_framework import status

from comum import enderecos, relogio
from comum.auditoria import Categoria, auditar, registrar_evento
from comum.erros import Conflito, ErroDeNegocio, ErroDeRegra, ErroDeValidacao
from comum.estados import transicionar
from comum.eventos import publicar
from comum.tarefas import ator_para_fila, schema_atual

from . import marcadores, pdf, prontos, sanitizacao, selectors
from .models import (
    CanalDoToken,
    Contrato,
    Finalidade,
    ModeloContrato,
    OrigemContrato,
    StatusContrato,
    TipoContrato,
)

S = StatusContrato
VALIDADE_DO_LINK = timedelta(days=7)  # S-15
LINK_MODELOS = "/admin/contratos"


# --- Erros ---


class LinkIndisponivel(ErroDeNegocio):
    status_http = status.HTTP_410_GONE


def link_expirado() -> LinkIndisponivel:
    return LinkIndisponivel("link_expirado", "Este link venceu. Peça um novo à locadora.")


def ja_assinado() -> LinkIndisponivel:
    return LinkIndisponivel("contrato_ja_assinado", "Este contrato já foi assinado.")


class NomeNaoConfere(ErroDeValidacao):
    def __init__(self) -> None:
        super().__init__({"nome_completo": ["O nome não confere com o cadastro."]})
        self.codigo = "nome_nao_confere"
        self.mensagem = "Digite seu nome completo como está no cadastro"


def sem_modelo_publicado(finalidade: str = Finalidade.LOCACAO) -> ErroDeRegra:
    """422 `IMP-04` com o atalho para publicar. A venda tem o texto dela (VEN-15, ADR 0042,
    item 6); a locação e a locação com compra, o de sempre."""
    if finalidade == Finalidade.VENDA:
        mensagem = "Publique um modelo de contrato de compra e venda antes de concluir a venda."
    else:
        mensagem = "Publique um modelo de contrato antes de concluir a locação"
    return ErroDeRegra("IMP-04", mensagem, {"link": LINK_MODELOS})


# --- Modelos (S-09, LOC-15, IMP-04) ---


def _texto_limpo(texto: str, finalidade: str = Finalidade.LOCACAO) -> str:
    if len(texto) > sanitizacao.TAMANHO_MAXIMO:
        raise ErroDeValidacao({"texto": ["O texto passa do tamanho máximo do modelo."]})
    limpo = sanitizacao.limpar(texto)
    marcadores.conferir(limpo, finalidade)
    return limpo


def _versoes(grupo: Any, travar: bool = False) -> QuerySet[ModeloContrato]:
    consulta = ModeloContrato.objects.filter(grupo=grupo)
    if travar:
        consulta = consulta.select_for_update()
    return consulta.order_by("-versao")


def ultima_versao(modelo: ModeloContrato) -> ModeloContrato:
    return _versoes(modelo.grupo).first() or modelo


def criar_modelo(nome: str, finalidade: str, texto: str) -> ModeloContrato:
    """Rascunho, versão 1."""
    modelo = ModeloContrato(nome=nome, finalidade=finalidade, texto=_texto_limpo(texto, finalidade))
    with auditar(modelo, "modelo_contrato.criar", Categoria.CONFIGURACOES):
        modelo.save()
    return modelo


def criar_de_pronto(nome: str | None, chave: str) -> ModeloContrato:
    pronto = prontos.POR_CHAVE.get(chave)
    if pronto is None:
        raise ErroDeValidacao({"a_partir_de": ["Modelo pronto desconhecido."]})
    return criar_modelo(nome or pronto.nome, pronto.finalidade, pronto.texto)


def editar_modelo(
    modelo: ModeloContrato, nome: str | None = None, texto: str | None = None
) -> ModeloContrato:
    """Rascunho muda no lugar. Publicado não muda: nasce o rascunho da versão seguinte (`LOC-15`:
    contrato assinado mantém o texto da versão dele)."""
    with transaction.atomic():
        ultima = _versoes(modelo.grupo, travar=True).first() or modelo
        if ultima.arquivado:
            raise Conflito("modelo_arquivado", "Este modelo está arquivado.")
        limpo = _texto_limpo(texto, ultima.finalidade) if texto is not None else ultima.texto
        if ultima.publicado or ultima.publicado_em is not None:
            rascunho = ModeloContrato(
                grupo=ultima.grupo,
                finalidade=ultima.finalidade,
                versao=ultima.versao + 1,
                nome=nome or ultima.nome,
                texto=limpo,
            )
            with auditar(rascunho, "modelo_contrato.nova_versao", Categoria.CONFIGURACOES):
                rascunho.save()
            return rascunho
        with auditar(ultima, "modelo_contrato.editar", Categoria.CONFIGURACOES):
            ultima.nome = nome or ultima.nome
            ultima.texto = limpo
            ultima.save(update_fields=["nome", "texto", "atualizado_em"])
        return ultima


def publicar_modelo(modelo: ModeloContrato) -> ModeloContrato:
    """A última versão passa a valer para contratos novos; a anterior sai de uso (fica no
    histórico). Marcador fora da lista: 400. Publicar o primeiro de locação conclui o passo
    `contrato` da implantação (`IMP-04`)."""
    with transaction.atomic():
        versoes = list(_versoes(modelo.grupo, travar=True))
        ultima = versoes[0] if versoes else modelo
        if ultima.arquivado:
            raise Conflito("modelo_arquivado", "Este modelo está arquivado.")
        marcadores.conferir(ultima.texto, ultima.finalidade)
        if ultima.publicado:
            return ultima
        for anterior in versoes[1:]:
            if anterior.publicado:
                anterior.publicado = False
                anterior.save(update_fields=["publicado", "atualizado_em"])
        with auditar(ultima, "modelo_contrato.publicar", Categoria.CONFIGURACOES, regra="IMP-04"):
            ultima.publicado = True
            ultima.publicado_em = relogio.agora()
            ultima.save(update_fields=["publicado", "publicado_em", "atualizado_em"])
        if ultima.finalidade == Finalidade.LOCACAO:
            from apps.plataforma.services import registrar_passo_implantacao

            registrar_passo_implantacao("contrato")
    return ultima


def arquivar_modelo(modelo: ModeloContrato) -> ModeloContrato:
    """Tira de uso, sem apagar. O último modelo de locação publicado não sai (`IMP-04`)."""
    with transaction.atomic():
        versoes = list(_versoes(modelo.grupo, travar=True))
        ultima = versoes[0] if versoes else modelo
        if ultima.arquivado:
            return ultima
        publicado = any(v.publicado for v in versoes)
        if publicado and ultima.finalidade == Finalidade.LOCACAO:
            outros = (
                ModeloContrato.objects.select_for_update()
                .filter(finalidade=Finalidade.LOCACAO, publicado=True, arquivado=False)
                .exclude(grupo=ultima.grupo)
            )
            if not outros.exists():
                raise ErroDeRegra(
                    "IMP-04", "A empresa precisa de ao menos um modelo de locação publicado"
                )
        for versao in versoes:
            with auditar(versao, "modelo_contrato.arquivar", Categoria.CONFIGURACOES):
                versao.arquivado = True
                versao.save(update_fields=["arquivado", "atualizado_em"])
    return ultima


def previa(modelo: ModeloContrato, valores: dict[str, str] | None = None) -> str:
    """ "Ver com dados reais": o HTML montado, sem PDF e sem gravar. Sem valores, os exemplos.

    A tela põe o HTML na página (S-09): limpa de novo depois de preencher, sem depender de todo
    texto gravado ter passado por `_texto_limpo` (B-01 da T-388)."""
    ultima = ultima_versao(modelo)
    return sanitizacao.limpar(marcadores.substituir(ultima.texto, valores or marcadores.EXEMPLOS))


# --- Contrato de uma origem ---


@dataclass(frozen=True)
class DadosDoContrato:
    """O que a origem manda: quem, de onde e os valores já formatados dos marcadores."""

    origem_tipo: str
    origem_id: int
    origem_codigo: str
    filial_id: int
    cliente_id: int
    valores: dict[str, str] = field(default_factory=dict)
    # A finalidade do modelo; vazia, a do `origem_tipo` (LOC-16: a locação com intenção de
    # compra pede a `locacao_compra`).
    finalidade: str = ""


def _titulo(nome_do_modelo: str) -> str:
    return f"Contrato de {nome_do_modelo[:1].lower()}{nome_do_modelo[1:]}"


def _agendar_preparo(contrato: Contrato) -> None:
    from .tasks import contratos_preparar_e_enviar

    schema = schema_atual()
    ator = ator_para_fila()
    na_fila = relogio.agora().isoformat()  # B-02 da T-411
    transaction.on_commit(
        lambda: contratos_preparar_e_enviar.delay(
            schema, contrato.pk, enfileirado_em=na_fila, ator=ator
        )
    )


def _criar(dados: DadosDoContrato, **campos: Any) -> Contrato:
    contrato = Contrato(
        origem_tipo=dados.origem_tipo,
        origem_id=dados.origem_id,
        origem_codigo=dados.origem_codigo,
        filial_id=dados.filial_id,
        cliente_id=dados.cliente_id,
        **campos,
    )
    try:
        with transaction.atomic(), auditar(contrato, "contrato.gerar", Categoria.OPERACAO):
            contrato.save()
    except IntegrityError as erro:
        raise contrato_existente() from erro
    _agendar_preparo(contrato)
    return contrato


def contrato_existente() -> Conflito:
    return Conflito(
        "contrato_existente", "Esta locação já tem contrato. Use reenviar para mandar de novo."
    )


def gerar(dados: DadosDoContrato) -> Contrato:
    """O contrato com a versão publicada do modelo da finalidade. 422 `IMP-04` sem modelo; 409
    `contrato_existente` se já há um vigente. O PDF e o link saem depois do commit."""
    finalidade = dados.finalidade or dados.origem_tipo
    modelo = selectors.modelo_publicado(finalidade)
    if modelo is None:
        raise sem_modelo_publicado(finalidade)
    if selectors.contrato_vigente(dados.origem_tipo, dados.origem_id) is not None:
        raise contrato_existente()
    return _criar(
        dados,
        modelo=modelo,
        versao_modelo=modelo.versao,
        tipo=TipoContrato.CONTRATO,
        titulo=_titulo(modelo.nome),
        versao_texto_html=marcadores.substituir(modelo.texto, dados.valores),
        clausula_juros=marcadores.tem_clausula_juros(modelo.texto),
    )


def gerar_aditivo(dados: DadosDoContrato) -> Contrato:
    """`LOC-08`: aditivo da renovação, com o texto padrão do sistema. Não trava a renovação."""
    return _criar(
        dados,
        tipo=TipoContrato.ADITIVO,
        titulo="Aditivo de renovação",
        versao_texto_html=marcadores.substituir(prontos.TEXTO_ADITIVO, dados.valores),
    )


def contrato_ja_assinado() -> Conflito:
    return Conflito("contrato_assinado", "Este contrato já foi assinado.")


def cancelar(contrato: Contrato, motivo: str) -> Contrato:
    """O contrato não assinado: o link deixa de valer na hora. O assinado não sai por aqui (a
    venda perdida usa `cancelar_assinado`)."""
    if contrato.status == S.ASSINADO:
        raise contrato_ja_assinado()
    contrato.token_assinatura_hash = None
    contrato.token_assinatura_expira_em = None
    contrato.cancelado_em = relogio.agora()
    contrato.motivo_cancelamento = motivo[:200]
    transicionar(
        contrato,
        S.CANCELADO,
        motivo=motivo,
        mais_campos=(
            "token_assinatura_hash",
            "token_assinatura_expira_em",
            "cancelado_em",
            "motivo_cancelamento",
        ),
    )
    return contrato


def cancelar_assinado(contrato: Contrato, motivo: str) -> Contrato:
    """`assinado` → `cancelado`, só no contrato de uma venda (`VEN-13`, `VEN-07`; ADR 0042, item
    6a, padrão A): a venda perdida não deixa um contrato de compra e venda em vigor. O PDF
    assinado, o hash e a prova da assinatura (IP, data e hora, aparelho) ficam guardados, e o
    token não muda (o link do assinado já responde 410). A locação não passa por aqui."""
    if contrato.origem_tipo != OrigemContrato.VENDA:
        raise Conflito("contrato_assinado", "O contrato assinado de uma locação não se cancela.")
    if contrato.status != S.ASSINADO:
        raise Conflito("transicao_contrato", "Este contrato não está assinado.")
    contrato.cancelado_em = relogio.agora()
    contrato.motivo_cancelamento = motivo[:200]
    transicionar(
        contrato,
        S.CANCELADO,
        motivo=motivo,
        acao="contrato.cancelar_assinado",
        mais_campos=("cancelado_em", "motivo_cancelamento"),
    )
    return contrato


# --- PDF, link e envio (rodam na tarefa) ---


def hash_do_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def link_de_assinatura(host: str, token: str) -> str:
    """O token vai no fragmento: não chega a logs de servidor nem ao `Referer` (S-15)."""
    return enderecos.link(host, f"/assinar#{token}")


def novo_token(
    contrato: Contrato,
    canal: str = CanalDoToken.WHATSAPP_EMAIL,
    por: Any = None,
    ip: str | None = None,
) -> str:
    """Token de 32 bytes, 7 dias. O anterior deixa de valer. Devolve o token em claro uma vez.
    Grava como o link chega ao cliente (`LOC-15`, M-02 da T-411): `copiado`, com quem copiou e
    o IP da cópia, ou `whatsapp_email`, sem os dois."""
    copiado = canal == CanalDoToken.COPIADO
    token = secrets.token_urlsafe(32)
    contrato.token_assinatura_hash = hash_do_token(token)
    contrato.token_assinatura_expira_em = relogio.agora() + VALIDADE_DO_LINK
    contrato.token_assinatura_canal = canal
    contrato.token_assinatura_gerado_por = por if copiado else None
    contrato.token_assinatura_gerado_ip = ip if copiado else None
    contrato.save(
        update_fields=[
            "token_assinatura_hash",
            "token_assinatura_expira_em",
            "token_assinatura_canal",
            "token_assinatura_gerado_por",
            "token_assinatura_gerado_ip",
            "atualizado_em",
        ]
    )
    return token


def gerado_em(contrato: Contrato) -> datetime | None:
    """Quando o token vivo foi gerado: a validade é sempre de 7 dias a partir dali."""
    expira = contrato.token_assinatura_expira_em
    return expira - VALIDADE_DO_LINK if expira is not None else None


def token_mais_novo_que(contrato: Contrato, momento: datetime | None) -> bool:
    """B-02 da T-411: a tarefa de envio que entrou na fila em `momento` não troca um token
    gerado depois (um link copiado, ou outro envio). Sem `momento` (tarefa antiga), não barra."""
    gerado = gerado_em(contrato)
    if momento is None or gerado is None:
        return False
    return gerado > momento


def titular_anonimizado() -> Conflito:
    return Conflito("titular_anonimizado", "Os dados deste cliente foram anonimizados.")


def gerar_link(contrato: Contrato, por: Any, ip: str | None = None) -> tuple[str, Contrato]:
    """Copiar o link para assinar (T-411, `copiar-link.md`): token novo na hora, sem enviar nada;
    o link anterior (WhatsApp, e-mail ou outro copiado) deixa de valer. O status e o `enviado_em`
    não mudam. Devolve o token em claro uma vez e o contrato relido. Trava o contrato com o mesmo
    lock da tarefa de envio. O evento leva o vencimento novo, nunca o link nem o token."""
    with transaction.atomic():
        travado = (
            Contrato.objects.select_for_update(of=("self",))
            .select_related("cliente", "modelo")
            .get(pk=contrato.pk)
        )
        if travado.status == S.CANCELADO:
            raise Conflito("contrato_cancelado", "Este contrato foi cancelado.")
        if travado.status == S.ASSINADO:
            raise Conflito(
                "contrato_assinado",
                "Este contrato já foi assinado. Para mandar o PDF assinado, use Reenviar.",
            )
        if travado.cliente.anonimizado_em is not None:
            raise titular_anonimizado()
        if travado.status == S.GERADO and not travado.pdf:
            raise Conflito(
                "contrato_em_preparo",
                "O contrato ainda está sendo gerado. Tente de novo em alguns segundos.",
            )
        token = novo_token(travado, CanalDoToken.COPIADO, por=por, ip=ip)
        registrar_evento(
            "contrato.copiar_link",
            Categoria.SEGURANCA,
            objeto=travado,
            depois={"token_assinatura_expira_em": travado.token_assinatura_expira_em.isoformat()},
            regra="S-15",
        )
    return token, travado


def cabecalho_do_pdf(contrato: Contrato) -> pdf.Cabecalho:
    """O cabeçalho e o rodapé do PDF no layout da referência do dono (T-532), na venda e na
    locação. A data é a de criação do contrato, no fuso da filial: o PDF assinado repete o
    cabeçalho do enviado."""
    emitido = contrato.criado_em.astimezone(ZoneInfo(contrato.filial.fuso)).strftime("%d/%m/%Y")
    return _cabecalho_da_referencia(contrato, emitido)


def _digitos_formatados(digitos: str) -> str:
    """CNPJ (14) ou telefone (10 ou 11), como nos marcadores; fora disso, como está."""
    if len(digitos) == 14:
        return f"{digitos[:2]}.{digitos[2:5]}.{digitos[5:8]}/{digitos[8:12]}-{digitos[12:]}"
    if len(digitos) == 11:
        return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"
    if len(digitos) == 10:
        return f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}"
    return digitos


def _cabecalho_da_referencia(contrato: Contrato, emitido: str) -> pdf.Cabecalho:
    """O cabeçalho da referência do dono (T-532): o nome da marca, "CNPJ · Tel" e o endereço da
    filial à esquerda; "Data do contrato", a data e a cidade-UF à direita (na locação, também o
    código: "LOC-2856" ou "Aditivo · LOC-2856"); no rodapé, a empresa, o telefone e o e-mail da
    filial. Iniciais da marca quando não há logo. A venda fica igual à referência, sem código."""
    from django.db import connection

    from comum.empresa import marca as marca_da_empresa

    filial = contrato.filial
    empresa: Any = getattr(connection, "tenant", None)
    dados = marca_da_empresa()
    cnpj = _digitos_formatados(str(getattr(empresa, "cnpj", "") or filial.cnpj or ""))
    telefone = _digitos_formatados(filial.telefone)
    cep = f"CEP {filial.cep[:5]}-{filial.cep[5:]}" if len(filial.cep) == 8 else ""
    rua = f"{filial.logradouro}, {filial.numero}".strip(", ")
    partes = (rua, filial.complemento, filial.bairro, f"{filial.cidade}/{filial.uf}", cep)
    contato = " · ".join(
        p for p in (f"CNPJ: {cnpj}" if cnpj else "", f"Tel: {telefone}" if telefone else "") if p
    )
    nome = str(dados.get("nome_exibicao") or "")
    codigo = ""
    if contrato.origem_tipo != OrigemContrato.VENDA:
        aditivo = contrato.tipo == TipoContrato.ADITIVO
        codigo = f"Aditivo · {contrato.origem_codigo}" if aditivo else contrato.origem_codigo
    return pdf.Cabecalho(
        codigo_documento=codigo,
        codigo=emitido,
        rotulo="Data do contrato",
        detalhe=f"{filial.cidade}-{filial.uf}",
        rodape=" | ".join(p for p in (nome.upper(), telefone, filial.email) if p),
        variante="referencia",
        linhas_da_marca=tuple(p for p in (contato, ", ".join(p for p in partes if p)) if p),
        iniciais=str(dados.get("iniciais") or ""),
    )


def gravar_pdf(contrato: Contrato, marca: pdf.Marca) -> None:
    """Só para o contrato sem PDF (a tarefa confere): um PDF gravado não é gerado de novo."""
    conteudo = pdf.gerar(contrato.versao_texto_html, marca, cabecalho=cabecalho_do_pdf(contrato))
    contrato.hash_pdf = pdf.sha256(conteudo)
    contrato.pdf.save(f"{contrato.origem_codigo}.pdf", ContentFile(conteudo), save=False)
    contrato.save(update_fields=["pdf", "hash_pdf", "atualizado_em"])


def marcar_enviado(contrato: Contrato) -> None:
    contrato.enviado_em = relogio.agora()
    if contrato.status == S.GERADO:
        transicionar(contrato, S.ENVIADO, mais_campos=("enviado_em",))
    else:
        contrato.save(update_fields=["enviado_em", "atualizado_em"])


def reenviar(contrato: Contrato) -> Contrato:
    """Novo link (o anterior deixa de valer agora) e novo envio. Assinado: reenvia o PDF
    assinado. Cancelado: 409. A tarefa leva o momento em que entrou na fila (B-02 da T-411)."""
    from .tasks import contratos_preparar_e_enviar, contratos_reenviar

    if contrato.status == S.CANCELADO:
        raise Conflito("contrato_cancelado", "Este contrato foi cancelado.")
    schema = schema_atual()
    ator = ator_para_fila()
    with transaction.atomic():
        if contrato.status != S.ASSINADO:
            with auditar(contrato, "contrato.reenviar", Categoria.OPERACAO):
                contrato.token_assinatura_hash = None
                contrato.token_assinatura_expira_em = None
                contrato.save(
                    update_fields=[
                        "token_assinatura_hash",
                        "token_assinatura_expira_em",
                        "atualizado_em",
                    ]
                )
        else:
            registrar_evento("contrato.reenviar", Categoria.OPERACAO, objeto=contrato)
        tarefa = contratos_preparar_e_enviar if contrato.status == S.GERADO else contratos_reenviar
        na_fila = relogio.agora().isoformat()
        transaction.on_commit(
            lambda: tarefa.delay(schema, contrato.pk, enfileirado_em=na_fila, ator=ator)
        )
    return contrato


# --- Assinatura pelo link (S-15) ---


def _pelo_token(token: str, travar: bool = False) -> Contrato:
    """404 para token desconhecido; 410 se já assinado ou vencido."""
    if not token:
        raise Http404
    consulta = Contrato.objects.select_related("cliente").filter(
        token_assinatura_hash=hash_do_token(token)
    )
    if travar:
        consulta = consulta.select_for_update(of=("self",))
    contrato: Contrato | None = consulta.first()
    # `gerado` só abre com o PDF pronto: o link copiado antes de qualquer envio (T-411).
    if (
        contrato is None
        or contrato.status == S.CANCELADO
        or (contrato.status == S.GERADO and not contrato.pdf)
    ):
        raise Http404
    if contrato.status == S.ASSINADO:
        raise ja_assinado()
    expira = contrato.token_assinatura_expira_em
    if expira is None or expira <= relogio.agora():
        raise link_expirado()
    return contrato


def consultar(token: str) -> Contrato:
    return _pelo_token(token)


def _normalizar_nome(nome: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", nome)
    letras = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(letras.casefold().split())


def _registrar_canal_da_assinatura(contrato: Contrato, ip: str | None) -> None:
    """`LOC-15`, M-02 da T-411: o evento `contratos.contrato_assinado` da auditoria diz como o
    link chegou; com o link copiado e o IP da assinatura igual ao de quem copiou, marca
    `mesmo_ip_de_quem_copiou`. Nada é bloqueado: serve à auditoria e a uma disputa."""
    depois: dict[str, Any] = {"token_assinatura_canal": contrato.token_assinatura_canal}
    if contrato.token_assinatura_canal == CanalDoToken.COPIADO:
        depois["token_assinatura_gerado_por"] = contrato.token_assinatura_gerado_por_id
        depois["mesmo_ip_de_quem_copiou"] = bool(
            ip and contrato.token_assinatura_gerado_ip and ip == contrato.token_assinatura_gerado_ip
        )
    registrar_evento(
        "contratos.contrato_assinado",
        Categoria.SEGURANCA,
        objeto=contrato,
        depois=depois,
        regra="LOC-15",
    )


def texto_do_canal(contrato: Contrato, fuso: str) -> str:
    """A linha "Como o link chegou" do registro da assinatura no PDF assinado (`LOC-15`, T-411)."""
    if contrato.token_assinatura_canal == CanalDoToken.COPIADO:
        por = contrato.token_assinatura_gerado_por
        nome = getattr(por, "nome", "") or "alguém da locadora"
        gerado = gerado_em(contrato)
        quando = (
            " em " + gerado.astimezone(ZoneInfo(fuso)).strftime("%d/%m/%Y, %H:%M") if gerado else ""
        )
        return f"Link entregue por cópia, gerado por {nome}{quando}"
    if contrato.token_assinatura_canal == CanalDoToken.WHATSAPP_EMAIL:
        return "Link enviado por WhatsApp ou e-mail ao cliente"
    return "não informado"


def assinar(token: str, nome_completo: str, ip: str | None, aparelho: str) -> Contrato:
    """O nome tem que conferir com o cadastro, sem diferenciar maiúsculas e acentos. Grava o
    momento, o IP, o aparelho e publica `contratos.contrato_assinado`."""
    with transaction.atomic():
        contrato = _pelo_token(token, travar=True)
        if _normalizar_nome(nome_completo) != _normalizar_nome(contrato.cliente.nome):
            raise NomeNaoConfere()
        contrato.assinado_em = relogio.agora()
        contrato.assinado_ip = ip
        contrato.assinatura_aparelho = (aparelho or "")[:200]
        transicionar(
            contrato,
            S.ASSINADO,
            mais_campos=("assinado_em", "assinado_ip", "assinatura_aparelho"),
        )
        _registrar_canal_da_assinatura(contrato, ip)
        publicar(
            "contratos.contrato_assinado",
            contrato_id=contrato.pk,
            origem_tipo=contrato.origem_tipo,
            origem_id=contrato.origem_id,
            tipo=contrato.tipo,
            assinado_em=contrato.assinado_em,
        )
        from .tasks import contratos_registrar_assinatura

        schema = schema_atual()
        transaction.on_commit(lambda: contratos_registrar_assinatura.delay(schema, contrato.pk))
    return contrato


def gravar_pdf_assinado(contrato: Contrato, marca: pdf.Marca, quando: str) -> None:
    """O PDF final ganha o registro da assinatura no fim: data e hora, IP /24, aparelho e o hash
    do PDF que foi assinado. Gravado uma vez só: a tarefa não age se o PDF assinado já existe."""
    from comum.classificacao import mascarar_ip

    registro = [
        ("Documento", f"{contrato.titulo} · {contrato.origem_codigo}"),
        ("Assinado por", contrato.cliente.nome),
        ("Data e hora", quando),
        ("IP", mascarar_ip(contrato.assinado_ip) if contrato.assinado_ip else "não informado"),
        ("Aparelho", contrato.assinatura_aparelho or "não informado"),
        ("Como o link chegou", texto_do_canal(contrato, contrato.filial.fuso)),
        ("Hash do PDF assinado (SHA-256)", contrato.hash_pdf),
    ]
    conteudo = pdf.gerar(
        contrato.versao_texto_html, marca, registro, cabecalho=cabecalho_do_pdf(contrato)
    )
    contrato.hash_pdf_assinado = pdf.sha256(conteudo)
    contrato.pdf_assinado.save(
        f"{contrato.origem_codigo}-assinado.pdf", ContentFile(conteudo), save=False
    )
    contrato.save(update_fields=["pdf_assinado", "hash_pdf_assinado", "atualizado_em"])


# --- LOC-08: aditivo sem assinatura em 7 dias vira tarefa para os gerentes da filial ---

LINK_DA_ORIGEM = {OrigemContrato.LOCACAO: "/locacoes/{id}", OrigemContrato.VENDA: "/vendas/{id}"}


def avisar_aditivos_sem_assinatura(agora: datetime | None = None) -> int:
    """Aditivo enviado há 7 dias (o prazo do link) e não assinado. Idempotente: cada aditivo
    avisa uma vez (`lembrete_aditivo_em` e a chave do aviso)."""
    from apps.filiais.selectors import gerentes
    from apps.notificacoes.services import avisar

    agora = agora or relogio.agora()
    avisados = 0
    pendentes = Contrato.objects.select_related("filial").filter(
        tipo=TipoContrato.ADITIVO,
        status=S.ENVIADO,
        enviado_em__lte=agora - VALIDADE_DO_LINK,
        lembrete_aditivo_em__isnull=True,
    )
    for contrato in pendentes:
        with transaction.atomic():
            avisar(
                [g["id"] for g in gerentes(contrato.filial)],
                tipo="aditivo_sem_assinatura",
                titulo=f"Aditivo da {contrato.origem_codigo} sem assinatura há 7 dias",
                link=LINK_DA_ORIGEM[OrigemContrato(contrato.origem_tipo)].format(
                    id=contrato.origem_id
                ),
                chave=f"aditivo-{contrato.pk}",
            )
            Contrato.objects.filter(pk=contrato.pk).update(
                lembrete_aditivo_em=agora, atualizado_em=agora
            )
        avisados += 1
    return avisados
