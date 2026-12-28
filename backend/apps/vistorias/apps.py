from django.apps import AppConfig


class VistoriasConfig(AppConfig):
    name = "apps.vistorias"
    label = "vistorias"

    def ready(self) -> None:
        from . import (
            eventos,  # noqa: F401 - registra os assinantes
            leituras,
            textos,
        )

        leituras.registrar()
        textos.registrar()  # AUD-01: os textos da auditoria das vistorias
