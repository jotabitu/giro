from django.apps import AppConfig


class VeiculosConfig(AppConfig):
    name = "apps.veiculos"
    label = "veiculos"

    def ready(self) -> None:
        from apps.plataforma.services import registrar_contador
        from comum import leituras
        from comum.auditoria import registrar_formatador

        from . import eventos, exclusao, selectors, textos  # noqa: F401 - eventos: assinantes

        registrar_formatador(
            ("categoria.definir_preco", "categoria.trocar_preco_agendado"), textos.tabela_de_preco
        )
        registrar_formatador(tuple(textos.RESUMOS_DA_GALERIA), textos.foto_da_galeria)  # T-460
        registrar_formatador(tuple(textos.RESUMOS_DO_CADASTRO), textos.cadastro_do_veiculo)  # T-464
        registrar_formatador("veiculo.vendido", textos.vendido)  # T-420
        registrar_formatador(tuple(textos.RESUMOS_DOS_PRECOS), textos.precos_do_veiculo)  # VEI-17
        registrar_formatador(tuple(textos.RESUMOS_DO_STATUS), textos.status_do_veiculo)  # AUD-01

        registrar_contador("veiculos", selectors.contar_veiculos_do_plano)  # PLT-03
        exclusao.registrar()  # VEI-22: a transferência conta como histórico
        # FIL-07: o veículo excluído (VEI-22) fica fora pelo manager e não conta.
        from .models import TransferenciaVeiculo, Veiculo

        leituras.registrar_uso_da_filial("veiculo", Veiculo)
        leituras.registrar_uso_da_filial(
            "transferencia", TransferenciaVeiculo, "filial_origem", "filial_destino"
        )
        # Operação que impede desativar a filial (FIL-06) e indicadores da lista de filiais.
        leituras.registrar_contador(
            selectors.ALVO_FILIAL, "veiculos", selectors.veiculos_em_operacao
        )
        leituras.registrar_anotacao(
            selectors.ALVO_FILIAL,
            "indicadores",
            selectors.anotar_indicadores,
            selectors.montar_indicadores,
        )
