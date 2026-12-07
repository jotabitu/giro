from django.apps import AppConfig


class ContasConfig(AppConfig):
    name = "apps.contas"
    label = "contas"

    def ready(self) -> None:
        from apps.plataforma.compra import registrar_link_do_convite
        from apps.plataforma.services import registrar_contador
        from comum.auditoria import registrar_consulta
        from comum.permissoes import registrar_pode

        from . import eventos, selectors, services, sessoes, textos

        registrar_contador("usuarios", eventos.contar_usuarios)
        registrar_link_do_convite(services.link_do_convite_da_compra)  # compra.md, D-430-06
        registrar_pode(selectors.pode)  # USR-03, USR-05
        sessoes.registrar()  # ADR 0014, item 1
        sessoes.ligar_encerramento_da_equipe()  # ADR 0046, item 2 (M4)
        registrar_consulta("emails_de_usuarios", selectors.emails_de_usuarios)  # T-018
        textos.registrar()  # AUD-01, AUD-02: "Textos dos eventos", usuário e acesso
