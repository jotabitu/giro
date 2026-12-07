from django.apps import AppConfig


class EmpresasConfig(AppConfig):
    name = "apps.empresas"
    label = "empresas"

    def ready(self) -> None:
        from comum.auditoria import registrar_formatador
        from comum.empresa import (
            registrar_atividade,
            registrar_exige_2fa_todos,
            registrar_logo,
            registrar_marca,
        )

        from . import eventos, selectors, textos  # noqa: F401 - eventos registra os assinantes

        registrar_exige_2fa_todos(selectors.exige_2fa_todos)  # USR-02
        registrar_marca(selectors.marca)  # docs/api/empresas.md
        registrar_logo(selectors.logo)  # o logo no PDF do contrato (T-530)
        registrar_atividade(selectors.atividade)  # PLT-12, ADR 0024
        registrar_formatador("empresa.mudar_locacao_compra", textos.mudar_locacao_compra)  # LOC-18
