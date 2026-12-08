from django.apps import AppConfig


class MovimentacoesConfig(AppConfig):
    name = "apps.movimentacoes"
    label = "movimentacoes"

    def ready(self) -> None:
        from comum.leituras import registrar_uso_da_filial

        from . import eventos, leituras  # noqa: F401 (eventos assina no import)
        from .models import Movimentacao

        leituras.registrar()
        registrar_uso_da_filial("movimentacao", Movimentacao, "filial_saida", "destino")  # FIL-07
