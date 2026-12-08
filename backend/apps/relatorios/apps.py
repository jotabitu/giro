from django.apps import AppConfig


class RelatoriosConfig(AppConfig):
    name = "apps.relatorios"
    label = "relatorios"

    def ready(self) -> None:
        from comum import resumo_do_dia

        from .resumo_do_dia import montar

        resumo_do_dia.registrar(montar)  # AUT-20: quem manda é `notificacoes`
