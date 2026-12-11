"""Rotas da plataforma. `urls_plataforma` no host admin (public); `urls_empresa` no da empresa."""

from django.urls import URLPattern, path

from . import (
    acoes,
    assinatura,
    auditoria,
    avisos,
    cancelamentos,
    faturas,
    planos,
    recebimentos,
    suporte,
)
from .views import (
    AssinaturaView,
    ContadoresView,
    EmpresaDetalheView,
    EmpresasView,
    VisaoGeralView,
)

urls_plataforma: list[URLPattern] = [
    path("visao-geral/", VisaoGeralView.as_view(), name="plataforma-visao-geral"),
    path("contadores/", ContadoresView.as_view(), name="plataforma-contadores"),
    path("planos/", planos.PlanosView.as_view(), name="plataforma-planos"),
    path("planos/<int:pk>/", planos.PlanoView.as_view(), name="plataforma-plano"),
    path("empresas/", EmpresasView.as_view(), name="plataforma-empresas"),
    path(
        "empresas/checar-cnpj/",
        acoes.ChecarCnpjView.as_view(),
        name="plataforma-empresas-checar-cnpj",
    ),
    path(
        "empresas/checar-subdominio/",
        acoes.ChecarSubdominioView.as_view(),
        name="plataforma-empresas-checar-subdominio",
    ),
    path(
        "empresas/pedidos/<str:chave>/",
        acoes.PedidoDoPainelView.as_view(),
        name="plataforma-empresas-pedido",
    ),
    path("empresas/<int:pk>/", EmpresaDetalheView.as_view(), name="plataforma-empresa"),
    path(
        "empresas/<int:pk>/estender-teste/",
        acoes.EstenderTesteView.as_view(),
        name="plataforma-empresa-estender-teste",
    ),
    path(
        "empresas/<int:pk>/suspender/",
        acoes.SuspenderView.as_view(),
        name="plataforma-empresa-suspender",
    ),
    path(
        "empresas/<int:pk>/reativar/",
        acoes.ReativarView.as_view(),
        name="plataforma-empresa-reativar",
    ),
    path(
        "empresas/<int:pk>/mudar-plano/",
        acoes.MudarPlanoView.as_view(),
        name="plataforma-empresa-mudar-plano",
    ),
    path(
        "empresas/<int:pk>/mudar-plano/simular/",
        acoes.SimularMudarPlanoView.as_view(),
        name="plataforma-empresa-mudar-plano-simular",
    ),
    path(
        "empresas/<int:pk>/acessos-suporte/",
        suporte.AbrirAcessoSuporteView.as_view(),
        name="plataforma-empresa-acessos-suporte",
    ),
    path("faturas/", faturas.FaturasView.as_view(), name="plataforma-faturas"),
    path(
        "faturas/cobrar-atrasadas/",
        faturas.CobrarAtrasadasView.as_view(),
        name="plataforma-faturas-cobrar-atrasadas",
    ),
    path("faturas/<int:pk>/", faturas.FaturaView.as_view(), name="plataforma-fatura"),
    path(
        "faturas/<int:pk>/cobrar/",
        faturas.CobrarView.as_view(),
        name="plataforma-fatura-cobrar",
    ),
    path(
        "cancelamentos/",
        cancelamentos.CancelamentosView.as_view(),
        name="plataforma-cancelamentos",
    ),
    path(
        "auditoria/eventos/",
        auditoria.EventosDaPlataformaView.as_view(),
        name="plataforma-auditoria-eventos",
    ),
    path(
        "auditoria/eventos/<int:pk>/",
        auditoria.EventoDaPlataformaView.as_view(),
        name="plataforma-auditoria-evento",
    ),
    # Sino e "Avisos para mim" do painel (PLT-22, PLT-23; T-539)
    path("auth/eu/avisos/", avisos.AvisosDaEquipeView.as_view(), name="plataforma-eu-avisos"),
    path("notificacoes/", avisos.SinoDaEquipeView.as_view(), name="plataforma-notificacoes"),
    path(
        "notificacoes/ler-todas/",
        avisos.LerTodosDaEquipeView.as_view(),
        name="plataforma-notificacoes-ler-todas",
    ),
    path(
        "notificacoes/<int:pk>/ler/",
        avisos.LerAvisoDaEquipeView.as_view(),
        name="plataforma-notificacao-ler",
    ),
]

urls_empresa: list[URLPattern] = [
    path("assinatura/", AssinaturaView.as_view(), name="assinatura"),
    path("implantacao/", assinatura.ImplantacaoView.as_view(), name="implantacao"),
    path("recebimentos/", recebimentos.RecebimentosView.as_view(), name="recebimentos"),
    path(
        "assinatura/planos/",
        assinatura.PlanosDaAssinaturaView.as_view(),
        name="assinatura-planos",
    ),
    path(
        "assinatura/mudanca-plano/simular/",
        assinatura.SimularMudancaPlanoView.as_view(),
        name="assinatura-mudanca-plano-simular",
    ),
    path(
        "assinatura/mudanca-plano/",
        assinatura.MudancaPlanoView.as_view(),
        name="assinatura-mudanca-plano",
    ),
    path(
        "assinatura/forma-pagamento/",
        assinatura.FormaPagamentoView.as_view(),
        name="assinatura-forma-pagamento",
    ),
    path("assinatura/faturas/", assinatura.FaturasView.as_view(), name="assinatura-faturas"),
    path(
        "assinatura/faturas/<str:codigo>/",
        assinatura.FaturaView.as_view(),
        name="assinatura-fatura",
    ),
    path(
        "assinatura/faturas/<str:codigo>/pagar/",
        assinatura.PagarFaturaView.as_view(),
        name="assinatura-fatura-pagar",
    ),
    path(
        "assinatura/dados-fiscais/",
        assinatura.DadosFiscaisView.as_view(),
        name="assinatura-dados-fiscais",
    ),
    path(
        "assinatura/cancelamento/",
        assinatura.CancelamentoView.as_view(),
        name="assinatura-cancelamento",
    ),
    path("assinatura/pausa/", assinatura.PausaView.as_view(), name="assinatura-pausa"),
    path("suporte/", suporte.SuporteView.as_view(), name="suporte"),
    path("suporte/bloquear/", suporte.BloquearSuporteView.as_view(), name="suporte-bloquear"),
    path("suporte/liberar/", suporte.LiberarSuporteView.as_view(), name="suporte-liberar"),
    path(
        "suporte/acessos/<int:pk>/revogar/",
        suporte.RevogarAcessoSuporteView.as_view(),
        name="suporte-acesso-revogar",
    ),
]
