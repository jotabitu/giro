"""Rotas de `contas`.

`urls_plataforma`: login e convite da equipe, no host admin (public).
`urls_empresa`: login, 2 etapas, sessões, `eu` e senha (T-011), usuários e convite (T-069), no
host da empresa. O token do convite vai sempre no corpo, nunca no caminho (P-09).
"""

from django.urls import URLPattern, path

from . import acesso, plataforma, usuarios

urls_empresa: list[URLPattern] = [
    path("auth/entrar/", acesso.EntrarView.as_view(), name="entrar"),
    path("auth/2fa/verificar/", acesso.Verificar2FAView.as_view(), name="2fa-verificar"),
    path("auth/2fa/configurar/", acesso.Configurar2FAView.as_view(), name="2fa-configurar"),
    path("auth/2fa/ativar/", acesso.Ativar2FAView.as_view(), name="2fa-ativar"),
    path("auth/2fa/desativar/", acesso.Desativar2FAView.as_view(), name="2fa-desativar"),
    path(
        "auth/2fa/codigos-recuperacao/",
        acesso.CodigosRecuperacaoView.as_view(),
        name="2fa-codigos-recuperacao",
    ),
    path("auth/2fa/reconfirmar/", acesso.Reconfirmar2FAView.as_view(), name="2fa-reconfirmar"),
    path("auth/renovar/", acesso.RenovarView.as_view(), name="renovar"),
    path("auth/sair/", acesso.SairView.as_view(), name="sair"),
    path("auth/eu/", acesso.EuView.as_view(), name="eu"),
    path("auth/eu/tema/", acesso.TemaView.as_view(), name="eu-tema"),
    path("auth/eu/foto/", acesso.FotoView.as_view(), name="eu-foto"),
    path("auth/eu/atividade/", acesso.AtividadeView.as_view(), name="eu-atividade"),
    path("auth/eu/email/", acesso.TrocaEmailView.as_view(), name="eu-email"),
    path(
        "auth/eu/email/confirmar/",
        acesso.ConfirmarTrocaEmailView.as_view(),
        name="eu-email-confirmar",
    ),
    path("auth/sessoes/", acesso.SessoesView.as_view(), name="sessoes"),
    path(
        "auth/sessoes/encerrar-outras/",
        acesso.EncerrarOutrasSessoesView.as_view(),
        name="sessoes-encerrar-outras",
    ),
    path(
        "auth/sessoes/<int:id>/encerrar/",
        acesso.EncerrarSessaoView.as_view(),
        name="sessao-encerrar",
    ),
    path("auth/senha/trocar/", acesso.TrocarSenhaView.as_view(), name="senha-trocar"),
    path("auth/senha/esqueci/", acesso.EsqueciSenhaView.as_view(), name="senha-esqueci"),
    path("auth/senha/redefinir/", acesso.RedefinirSenhaView.as_view(), name="senha-redefinir"),
    path("auth/suporte/entrar/", acesso.SuporteEntrarView.as_view(), name="suporte-entrar"),
    path("auth/suporte/sair/", acesso.SuporteSairView.as_view(), name="suporte-sair"),
    # Convite (público, token no corpo)
    path("convites/consultar/", usuarios.ConsultarConviteView.as_view(), name="convite-consultar"),
    path("convites/aceitar/", usuarios.AceitarConviteView.as_view(), name="convite-aceitar"),
    # Usuários (administrador)
    path("usuarios/", usuarios.UsuariosView.as_view(), name="usuarios"),
    path("usuarios/convites/", usuarios.ConvidarView.as_view(), name="usuarios-convidar"),
    path("usuarios/<int:pk>/", usuarios.UsuarioView.as_view(), name="usuario"),
    path(
        "usuarios/<int:pk>/reenviar-convite/",
        usuarios.ReenviarConviteView.as_view(),
        name="usuario-reenviar-convite",
    ),
    path(
        "usuarios/<int:pk>/link-convite/",
        usuarios.LinkDoConviteView.as_view(),
        name="usuario-link-convite",
    ),
    path(
        "usuarios/<int:pk>/cancelar-convite/",
        usuarios.CancelarConviteView.as_view(),
        name="usuario-cancelar-convite",
    ),
    path(
        "usuarios/<int:pk>/desativar/",
        usuarios.DesativarUsuarioView.as_view(),
        name="usuario-desativar",
    ),
    path(
        "usuarios/<int:pk>/reativar/",
        usuarios.ReativarUsuarioView.as_view(),
        name="usuario-reativar",
    ),
    path(
        "usuarios/<int:pk>/redefinir-2fa/",
        usuarios.Redefinir2FAView.as_view(),
        name="usuario-redefinir-2fa",
    ),
    path(
        "usuarios/<int:pk>/sessoes/",
        usuarios.SessoesDoUsuarioView.as_view(),
        name="usuario-sessoes",
    ),
    path(
        "usuarios/<int:pk>/sessoes/<int:sid>/encerrar/",
        usuarios.EncerrarSessaoDoUsuarioView.as_view(),
        name="usuario-sessao-encerrar",
    ),
]

urls_plataforma: list[URLPattern] = [
    path("auth/entrar/", plataforma.EntrarView.as_view(), name="plataforma-entrar"),
    path(
        "auth/2fa/configurar/",
        plataforma.Configurar2FAView.as_view(),
        name="plataforma-2fa-configurar",
    ),
    path(
        "auth/2fa/verificar/",
        plataforma.Verificar2FAView.as_view(),
        name="plataforma-2fa-verificar",
    ),
    path(
        "auth/2fa/reconfirmar/",
        plataforma.Reconfirmar2FAView.as_view(),
        name="plataforma-2fa-reconfirmar",
    ),
    path("auth/renovar/", plataforma.RenovarView.as_view(), name="plataforma-renovar"),
    path("auth/sair/", plataforma.SairView.as_view(), name="plataforma-sair"),
    path("auth/eu/", plataforma.EuView.as_view(), name="plataforma-eu"),
    # Meu perfil do painel (PLT-22, T-539)
    path("auth/eu/tema/", plataforma.TemaDaEquipeView.as_view(), name="plataforma-eu-tema"),
    path("auth/eu/foto/", plataforma.FotoDaEquipeView.as_view(), name="plataforma-eu-foto"),
    path(
        "auth/eu/atividade/",
        plataforma.AtividadeDaEquipeView.as_view(),
        name="plataforma-eu-atividade",
    ),
    path("auth/eu/email/", plataforma.TrocaEmailDaEquipeView.as_view(), name="plataforma-eu-email"),
    path(
        "auth/eu/email/confirmar/",
        acesso.ConfirmarTrocaEmailView.as_view(),
        name="plataforma-eu-email-confirmar",
    ),
    path("auth/sessoes/", plataforma.SessoesDaEquipeView.as_view(), name="plataforma-sessoes"),
    path(
        "auth/sessoes/encerrar-outras/",
        plataforma.EncerrarOutrasSessoesDaEquipeView.as_view(),
        name="plataforma-sessoes-encerrar-outras",
    ),
    path(
        "auth/sessoes/<int:id>/encerrar/",
        plataforma.EncerrarSessaoDaEquipeView.as_view(),
        name="plataforma-sessao-encerrar",
    ),
    path(
        "auth/senha/trocar/",
        plataforma.TrocarSenhaDaEquipeView.as_view(),
        name="plataforma-senha-trocar",
    ),
    path(
        "auth/2fa/ativar/", plataforma.Ativar2FADaEquipeView.as_view(), name="plataforma-2fa-ativar"
    ),
    path(
        "auth/2fa/codigos-recuperacao/",
        plataforma.CodigosRecuperacaoDaEquipeView.as_view(),
        name="plataforma-2fa-codigos-recuperacao",
    ),
    path(
        "convites/consultar/",
        plataforma.ConsultarConviteView.as_view(),
        name="plataforma-convite-consultar",
    ),
    path(
        "convites/aceitar/",
        plataforma.AceitarConviteView.as_view(),
        name="plataforma-convite-aceitar",
    ),
]
