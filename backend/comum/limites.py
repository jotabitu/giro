"""Limite de requisições nas rotas públicas de acesso (P-03 da T-057; S-17 no proxy), no link
de assinatura de contrato (S-15) e na busca de CEP (F-05 da T-064).

Contam no cache (Redis, com a chave por schema de `make_key`). Por IP do cliente
(`comum.rede`, que só confia no `X-Forwarded-For` do proxy; IPv6 pelo /64; sem IP, não conta)
e, em `entrar`, também pelo e-mail informado (em hash), exista ele ou não. CEP, por usuário.
Estourar responde 429 `muitas_requisicoes` (`comum.erros`). As taxas ficam em
`REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]`.
"""

import hashlib
import ipaddress
import logging
from typing import Any

from rest_framework.request import Request
from rest_framework.throttling import SimpleRateThrottle

from .rede import ip_do_cliente

logger = logging.getLogger(__name__)
PREFIXO_IPV6 = 64  # quem tem um /64 troca de endereço à vontade (F-04 da T-064)


def chave_do_ip(ip: str | None) -> str | None:
    """IPv4 inteiro; IPv6 pelo prefixo /64. Sem IP, `None`: o limite por IP não se aplica."""
    if not ip:
        return None
    endereco = ipaddress.ip_address(ip)
    if endereco.version == 6:
        return str(ipaddress.ip_network((endereco, PREFIXO_IPV6), strict=False))
    return str(endereco)


class _PorIP(SimpleRateThrottle):
    def get_cache_key(self, request: Request, view: Any) -> str | None:
        ident = chave_do_ip(ip_do_cliente(request))
        if ident is None:
            # Nunca juntar todo mundo numa chave vazia: o proxy está mal configurado (ADR 0018).
            logger.warning(
                "Requisição sem IP do cliente: limite por IP não aplicado (%s)", self.scope
            )
            return None
        return self.cache_format % {"scope": self.scope, "ident": ident}


class _PorUsuario(SimpleRateThrottle):
    def get_cache_key(self, request: Request, view: Any) -> str | None:
        usuario = getattr(request, "user", None)
        if usuario is None or not usuario.is_authenticated:
            return None
        # O suporte não tem usuário na empresa: conta pelo acesso (PLT-07).
        ident = usuario.pk if usuario.pk is not None else f"suporte-{usuario.acesso_suporte_id}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class _PorEmail(SimpleRateThrottle):
    def get_cache_key(self, request: Request, view: Any) -> str | None:
        email = request.data.get("email") if hasattr(request.data, "get") else None
        if not isinstance(email, str) or not email.strip():
            return None
        # Hash para o e-mail não ficar em claro nas chaves do Redis.
        ident = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}


class EntrarPorIPMinuto(_PorIP):
    scope = "entrar_ip_minuto"


class EntrarPorIPHora(_PorIP):
    scope = "entrar_ip_hora"


class EntrarPorEmailMinuto(_PorEmail):
    scope = "entrar_email_minuto"


class EntrarPorEmailHora(_PorEmail):
    scope = "entrar_email_hora"


class _PorToken(SimpleRateThrottle):
    """Pelo token do corpo, em hash: o mesmo link não é testado à vontade de IPs diferentes."""

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        token = request.data.get("token") if hasattr(request.data, "get") else None
        if not isinstance(token, str) or not token:
            return None
        ident = hashlib.sha256(token.encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}


class AmbientePorIP(_PorIP):
    """`GET /api/ambiente/`, pública (ADR 0021)."""

    scope = "ambiente_ip"


class AcessoPorIP(_PorIP):
    """Convite (ver e aceitar), renovar e a etapa de 2 etapas."""

    scope = "acesso_ip"


class LinkConvitePorAdministrador(_PorUsuario):
    """Copiar link do convite: 20 por hora por administrador (USR-01, T-249)."""

    scope = "link_convite_administrador"


class LinkConvitePorConvidado(SimpleRateThrottle):
    """Copiar link do convite: 5 por hora por pessoa convidada (USR-01, T-249)."""

    scope = "link_convite_convidado"

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        convidado = view.kwargs.get("pk")
        if convidado is None:
            return None
        return self.cache_format % {"scope": self.scope, "ident": convidado}


LIMITES_DO_LINK_CONVITE = [LinkConvitePorConvidado, LinkConvitePorAdministrador]


class MarcaPorIP(_PorIP):
    """Marca e logo da empresa, públicas e lidas em toda abertura do login (`empresas.md`)."""

    scope = "marca_ip"


class LeituraDocumentoPorUsuario(_PorUsuario):
    """Leitura de documento em PDF: 30 por hora por usuário, somando CRLV-e e CNH-e (ADR 0026,
    item 6). As recusas (400 e 422) também contam: a contagem vem antes do filho."""

    scope = "leitura_documento_usuario"


class LeituraDocumentoPorEmpresa(SimpleRateThrottle):
    """Leitura de documento em PDF: 200 por hora por empresa (ADR 0026, item 6). A chave do cache
    já leva o schema (`make_key`), então o identificador é fixo."""

    scope = "leitura_documento_empresa"

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": "empresa"}


LIMITES_DA_LEITURA_DE_DOCUMENTO = [LeituraDocumentoPorUsuario, LeituraDocumentoPorEmpresa]


class RecebimentosPorEmpresa(SimpleRateThrottle):
    """Conectar os recebimentos: 10 envios por hora por empresa, porque cada recusa chama o
    parceiro de novo (B-02 da T-384). A chave já leva o schema (`make_key`)."""

    scope = "recebimentos_empresa"

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": "empresa"}


class MarcaSimularPorUsuario(_PorUsuario):
    """Prévia das cores da marca: chamada a cada cor escolhida ou digitada (`empresas.md`)."""

    scope = "marca_simular_usuario"


class MarcaSalvarPorUsuario(_PorUsuario):
    """Salvar a marca, com upload do logo: 30 por hora por usuário (`empresas.md`)."""

    scope = "marca_salvar_usuario"


class FotoDePerfilPorUsuario(_PorUsuario):
    """Trocar a foto de Meu perfil: 10 envios por hora por pessoa (`perfil.md`, USR-15)."""

    scope = "foto_perfil_usuario"


class AvisosDaEquipePorUsuario(_PorUsuario):
    """O sino e "Avisos para mim" do painel (PLT-22, PLT-23): por pessoa, não por IP, para a
    equipe no mesmo escritório não dividir o limite (achado 5 do QA, T-539)."""

    scope = "avisos_equipe_usuario"


class CepPorUsuario(_PorUsuario):
    """Busca de CEP: cada CEP novo é uma chamada ao ViaCEP (F-05 da T-064)."""

    scope = "cep_usuario"


class ChecarEmpresaPorUsuario(_PorUsuario):
    """Criar empresa pelo painel: `checar-cnpj/` (serviço de fora, ADR 0039) e
    `checar-subdominio/`, 30 por minuto por usuário, somando as duas (S2, T-525 leva 2)."""

    scope = "checar_empresa_usuario"


class AssinaturaPorIP(_PorIP):
    """Link de assinatura de contrato: 10 por minuto por IP (S-15)."""

    scope = "assinatura_ip"


class AssinaturaPorToken(_PorToken):
    """Link de assinatura de contrato: 20 por minuto por token (S-15)."""

    scope = "assinatura_token"


LIMITES_DE_ASSINATURA = [AssinaturaPorIP, AssinaturaPorToken]
LIMITES_DE_ENTRAR = [EntrarPorIPMinuto, EntrarPorIPHora, EntrarPorEmailMinuto, EntrarPorEmailHora]


class WebhookPorIP(_PorIP):
    """Webhook do parceiro de pagamentos, sem login (S-14, contrato de financeiro)."""

    scope = "webhook_ip"


# --- Compra pública, sem login (docs/api/compra.md, "Proteção da rota pública") ---
# Por e-mail e por CNPJ, o limite conta no banco (`plataforma.compra`), porque o pedido que
# substitui outro do mesmo e-mail e CNPJ não conta de novo.


class CompraCnpjPorIP(_PorIP):
    scope = "compra_cnpj_ip"


class CompraSubdominioPorIP(_PorIP):
    scope = "compra_subdominio_ip"


class CompraPedidoPorIPHora(_PorIP):
    scope = "compra_pedido_ip_hora"


class CompraPedidoPorIPDia(_PorIP):
    scope = "compra_pedido_ip_dia"


class CompraConfirmarPorIP(_PorIP):
    scope = "compra_confirmar_ip"


class CompraReenviarPorIP(_PorIP):
    scope = "compra_reenviar_ip"


class _PorObjetoDaURL(SimpleRateThrottle):
    """Pelo `pk` da URL (a locação ou a devolução). A chave do cache já leva o schema
    (`make_key`), então o mesmo `pk` em outra empresa conta à parte."""

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        objeto = view.kwargs.get("pk")
        if objeto is None:
            return None
        return self.cache_format % {"scope": self.scope, "ident": objeto}


class LinkContratoPorContrato(_PorObjetoDaURL):
    """Copiar link para assinar: 5 por hora por contrato (T-411, `copiar-link.md`). Conta pela
    locação da URL, que tem um contrato vigente só."""

    scope = "link_contrato_contrato"


class LinkContratoPorUsuario(_PorUsuario):
    """Copiar link para assinar: 20 por hora por pessoa (T-411)."""

    scope = "link_contrato_usuario"


LIMITES_DO_LINK_CONTRATO = [LinkContratoPorContrato, LinkContratoPorUsuario]


class LinkReciboPorDevolucao(_PorObjetoDaURL):
    """Copiar link do recibo: 5 por hora por devolução (T-411)."""

    scope = "link_recibo_devolucao"


class LinkReciboPorUsuario(_PorUsuario):
    """Copiar link do recibo: 20 por hora por pessoa (T-411)."""

    scope = "link_recibo_usuario"


LIMITES_DO_LINK_RECIBO = [LinkReciboPorDevolucao, LinkReciboPorUsuario]


class ReciboPublicoPorIP(_PorIP):
    """Página pública do recibo: 10 por minuto por IP, com escopo próprio (B-03 da T-411)."""

    scope = "recibo_publico_ip"


class ReciboPublicoPorToken(_PorToken):
    """Página pública do recibo: 20 por minuto por token, com escopo próprio (B-03 da T-411)."""

    scope = "recibo_publico_token"


LIMITES_DO_RECIBO_PUBLICO = [ReciboPublicoPorIP, ReciboPublicoPorToken]


class LinkPropostaPorVenda(_PorObjetoDaURL):
    """Copiar link da proposta: 5 por hora por venda (VEN-15, T-502 fase 1c)."""

    scope = "link_proposta_venda"


class LinkPropostaPorUsuario(_PorUsuario):
    """Copiar link da proposta: 20 por hora por pessoa."""

    scope = "link_proposta_usuario"


LIMITES_DO_LINK_PROPOSTA = [LinkPropostaPorVenda, LinkPropostaPorUsuario]


class PdfDoMostruarioPorUsuario(_PorUsuario):
    """PDF do mostruário: 10 por minuto por pessoa (VEN-21). Síncrono, com até 24 veículos e 4
    fotos reduzidas na hora por veículo: sem limite, uma pessoa prende os workers (T-418 S)."""

    scope = "pdf_mostruario_usuario"


class SelecaoDaVitrinePorUsuario(_PorUsuario):
    """Link de vários veículos da vitrine: 60 por hora por pessoa (VEN-21). Cada um grava uma
    `SelecaoVitrine` sem prazo (T-418 S)."""

    scope = "selecao_vitrine_usuario"


class PropostaPublicaPorIP(_PorIP):
    """Página pública da proposta: 10 por minuto por IP, com escopo próprio (como o recibo)."""

    scope = "proposta_publica_ip"


class PropostaPublicaPorToken(_PorToken):
    """Página pública da proposta: 20 por minuto por token."""

    scope = "proposta_publica_token"


LIMITES_DA_PROPOSTA_PUBLICA = [PropostaPublicaPorIP, PropostaPublicaPorToken]


# --- Site público da vitrine (T-483, ADR 0045, item 9; números combinados com a Segurança) ---


class VitrinePaginaPorIP(_PorIP):
    """As páginas da vitrine (vitrine, veículo, seleção): 120 por minuto por IP."""

    scope = "vitrine_pagina_ip"


class VitrineCabecalhoPorIP(_PorIP):
    """O cabeçalho da vitrine (a marca da "não encontrada" do Next, que o Next pede a mais em toda
    visita): 120 por minuto por IP, num limite próprio para não gastar o das páginas."""

    scope = "vitrine_cabecalho_ip"


class VitrineFotoPorIP(_PorIP):
    """A rota de foto da vitrine: 600 por minuto por IP (uma página puxa várias)."""

    scope = "vitrine_foto_ip"


class VitrineContatoPorIPHora(_PorIP):
    """O formulário de contato: 5 tentativas por hora por IP (recusa e repetido também contam)."""

    scope = "vitrine_contato_ip_hora"


class VitrineContatoPorIPDia(_PorIP):
    scope = "vitrine_contato_ip_dia"


class VitrineContatoPorWhatsappDia(SimpleRateThrottle):
    """O formulário de contato: 3 tentativas por dia por número de WhatsApp na empresa. A chave é
    `sha256(schema + número)`: o número nunca fica em claro no Redis."""

    scope = "vitrine_contato_whatsapp_dia"

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        from .conexao import schema_atual
        from .documentos import so_digitos

        bruto = request.data.get("whatsapp") if hasattr(request.data, "get") else None
        numero = so_digitos(str(bruto or ""))
        if not numero:
            return None
        ident = hashlib.sha256(f"{schema_atual()}:{numero}".encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}


LIMITES_DO_CONTATO_DA_VITRINE = [
    VitrineContatoPorIPHora,
    VitrineContatoPorIPDia,
    VitrineContatoPorWhatsappDia,
]


class VitrineContatoPorEmpresa(SimpleRateThrottle):
    """100 envios por hora por empresa, contados pelo serviço só depois da verificação contra
    robôs (senão um robô de muitos IPs calaria o formulário da locadora). Não é `throttle` da
    view: `permite_contato_da_empresa()` conta e responde. A chave já leva o schema."""

    scope = "vitrine_contato_empresa_hora"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": "empresa"}


def permite_contato_da_empresa() -> bool:
    return bool(VitrineContatoPorEmpresa().allow_request(None, None))  # type: ignore[arg-type]
