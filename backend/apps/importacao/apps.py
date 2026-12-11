from django.apps import AppConfig


class ImportacaoConfig(AppConfig):
    name = "apps.importacao"
    label = "importacao"

    def ready(self) -> None:
        from comum.leituras import registrar_uso_da_filial

        from .models import Importacao

        # FIL-07: os veículos que a importação trouxe contam como veículo.
        registrar_uso_da_filial("importacao", Importacao, "filial_padrao")
