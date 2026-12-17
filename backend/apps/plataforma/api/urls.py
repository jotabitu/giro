"""Rotas da plataforma. `urls_plataforma` no host admin (public); `urls_empresa` no da empresa."""

from django.urls import URLPattern, path

from . import (
    acoes,
    assinatura,
    auditoria,
    avisos,
    cancelamentos,
    demandas,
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
    # Demandas do Giro (PLT-24 a PLT-28, T-543).
    path("demandas/", demandas.QuadroDeDemandasView.as_view(), name="plataforma-demandas"),
    path(
        "demandas/opcoes/",
        demandas.OpcoesDasDemandasView.as_view(),
        name="plataforma-demandas-opcoes",
    ),
    path(
        "demandas/git/sincronizar/",
        demandas.SincronizarGitView.as_view(),
        name="plataforma-demandas-git-sincronizar",
    ),
    path(
        "demandas/configuracao/",
        demandas.ConfiguracaoDasDemandasView.as_view(),
        name="plataforma-demandas-configuracao",
    ),
    path(
        "demandas/configuracao/github/",
        demandas.LigacaoDoGitView.as_view(),
        name="plataforma-demandas-configuracao-github",
    ),
    path(
        "demandas/configuracao/github/testar/",
        demandas.TestarGitView.as_view(),
        name="plataforma-demandas-configuracao-github-testar",
    ),
    path("demandas/versoes/", demandas.VersoesView.as_view(), name="plataforma-demandas-versoes"),
    path(
        "demandas/versoes/<int:pk>/",
        demandas.VersaoView.as_view(),
        name="plataforma-demandas-versao",
    ),
    path(
        "demandas/versoes/<int:pk>/iniciar/",
        demandas.IniciarVersaoView.as_view(),
        name="plataforma-demandas-versao-iniciar",
    ),
    path(
        "demandas/versoes/<int:pk>/lancar/",
        demandas.LancarVersaoView.as_view(),
        name="plataforma-demandas-versao-lancar",
    ),
    path(
        "demandas/versoes/<int:pk>/cancelar/",
        demandas.CancelarVersaoView.as_view(),
        name="plataforma-demandas-versao-cancelar",
    ),
    path("demandas/<str:codigo>/", demandas.DemandaView.as_view(), name="plataforma-demanda"),
    path(
        "demandas/<str:codigo>/imagens/",
        demandas.ImagensDaDemandaView.as_view(),
        name="plataforma-demanda-imagens",
    ),
    path(
        "demandas/<str:codigo>/imagens/<int:imagem_id>/tirar/",
        demandas.TirarImagemView.as_view(),
        name="plataforma-demanda-imagem-tirar",
    ),
    path(
        "demandas/<str:codigo>/comentarios/",
        demandas.ComentariosView.as_view(),
        name="plataforma-demanda-comentarios",
    ),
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
