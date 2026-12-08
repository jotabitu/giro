from django.apps import AppConfig


class FiliaisConfig(AppConfig):
    name = "apps.filiais"
    label = "filiais"

    def ready(self) -> None:
        from apps.plataforma.services import registrar_contador, registrar_endereco_da_matriz
        from comum import leituras
        from comum.auditoria import registrar_consulta, registrar_formatador
        from comum.permissoes import (
            registrar_escopo_de_filial,
            registrar_filial_existe,
            registrar_resumo_de_filiais,
        )

        from . import eventos, exclusao, selectors, textos

        registrar_escopo_de_filial(selectors.filiais_do_usuario)  # USR-07
        registrar_resumo_de_filiais(selectors.resumo_das_filiais)
        registrar_filial_existe(selectors.filial_existe)  # FIL-07: X-Filial da excluída, 404
        exclusao.registrar()  # FIL-07: o usuario_ligado
        registrar_formatador("filial.excluir", textos.excluir)
        registrar_consulta("filiais", selectors.nomes_das_filiais)  # auditoria (T-018)
        registrar_contador("filiais", eventos.contar_filiais_ativas)  # PLT-03
        registrar_endereco_da_matriz(selectors.endereco_da_matriz)  # sugestao dos recebimentos
        leituras.registrar_anotacao(
            selectors.ALVO, "indicadores", selectors.anotar_usuarios, selectors.montar_usuarios
        )
