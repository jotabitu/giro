"""Entrada e formato de resposta da importação (docs/api/importacao.md). As regras ficam no
serviço; aqui só a forma."""

from typing import Any

from rest_framework import serializers

from apps.veiculos.models import TipoVeiculo

from ..models import (
    EscolhaJaCadastrados,
    OrigemImportacao,
    StatusImportacao,
    StatusLinha,
    TipoImportacao,
)

# --- Entrada ---


class EnvioSerializer(serializers.Serializer[Any]):
    tipo = serializers.ChoiceField(choices=TipoImportacao.choices)
    arquivo = serializers.FileField(allow_empty_file=True)  # o serviço explica o vazio
    filial_id = serializers.IntegerField(required=False, allow_null=True)
    origem = serializers.ChoiceField(
        choices=OrigemImportacao.choices,
        required=False,
        default=OrigemImportacao.TELA,
        help_text='`implantacao` quando vem do assistente (IMP-15, "na implantação").',
    )


class CorrecaoSerializer(serializers.Serializer[Any]):
    dados = serializers.DictField(
        child=serializers.CharField(allow_blank=True, allow_null=True, trim_whitespace=True),
        required=False,
        help_text="Só os campos corrigidos, com as chaves de `campo` (IMP-11).",
    )
    tipo_veiculo = serializers.ChoiceField(
        choices=TipoVeiculo.choices,
        required=False,
        allow_null=True,
        error_messages={"invalid_choice": "Escolha moto ou carro."},
        help_text=(
            "Veículos (IMP-08): o veículo só desta linha, exceção do modelo; `null` volta a "
            "seguir o modelo. Ausente, não muda."
        ),
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs.get("dados") and "tipo_veiculo" not in attrs:
            raise serializers.ValidationError({"dados": ["Informe o que corrigir."]})
        return attrs


class ModeloEscolhidoSerializer(serializers.Serializer[Any]):
    marca = serializers.CharField(trim_whitespace=True)
    modelo = serializers.CharField(trim_whitespace=True)
    tipo_veiculo = serializers.ChoiceField(
        choices=TipoVeiculo.choices, error_messages={"invalid_choice": "Escolha moto ou carro."}
    )


class EscolhaDeTiposSerializer(serializers.Serializer[Any]):
    modelos = ModeloEscolhidoSerializer(many=True, allow_empty=False)


class LigacaoEntradaSerializer(serializers.Serializer[Any]):
    indice = serializers.IntegerField(min_value=0)
    campo = serializers.CharField(
        allow_null=True, help_text='Um campo de `colunas.opcoes`; `null` é "Não importar".'
    )


class AjusteDeColunasSerializer(serializers.Serializer[Any]):
    ligacoes = LigacaoEntradaSerializer(many=True, allow_empty=False)


class EdicaoDaImportacaoSerializer(serializers.Serializer[Any]):
    ja_cadastrados = serializers.ChoiceField(
        choices=EscolhaJaCadastrados.choices,
        help_text='IMP-12: "Completar o cadastro" ou "Pular essas linhas". Só clientes.',
    )


# --- Saída ---


class FilialDaImportacaoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    nome = serializers.CharField()


class ContagensDaImportacaoSerializer(serializers.Serializer[Any]):
    linhas = serializers.IntegerField(help_text='"Todas".')
    prontas = serializers.IntegerField(help_text='"Prontas"; a linha com aviso conta aqui.')
    com_erro = serializers.IntegerField(help_text='"Com erro".')
    ja_cadastrados = serializers.IntegerField(help_text='"Já cadastrados" (clientes, IMP-12).')
    com_aviso = serializers.IntegerField(help_text="Prontas com aviso (CNH vencida, IMP-13).")
    para_ver = serializers.IntegerField(help_text="Com erro + já cadastrados (IMP-16).")
    importadas = serializers.IntegerField()
    acima_do_limite = serializers.IntegerField()
    ignoradas = serializers.IntegerField()
    desfeitas = serializers.IntegerField(help_text="Saíram no desfazer (IMP-15).")


class PlanoDaImportacaoSerializer(serializers.Serializer[Any]):
    usado = serializers.IntegerField()
    limite = serializers.IntegerField(allow_null=True)
    cabem = serializers.IntegerField(allow_null=True)


class AvisoSerializer(serializers.Serializer[Any]):
    codigo = serializers.CharField()
    mensagem = serializers.CharField()


class ModeloDaImportacaoSerializer(serializers.Serializer[Any]):
    marca = serializers.CharField()
    modelo = serializers.CharField()
    veiculos = serializers.IntegerField()
    tipo_veiculo = serializers.ChoiceField(
        choices=TipoVeiculo.choices, help_text="O escolhido; sem escolha, `moto` (IMP-08)."
    )


class LigacaoSerializer(serializers.Serializer[Any]):
    indice = serializers.IntegerField(help_text="A posição da coluna na planilha, a partir de 0.")
    cabecalho = serializers.CharField(help_text="O nome da coluna na planilha; exiba escapado.")
    campo = serializers.CharField(allow_null=True, help_text='`null`: "Não importar".')
    rotulo = serializers.CharField(allow_null=True)
    reconhecida = serializers.BooleanField(
        help_text="Ligada a um campo, e não sobra mandada para Observações (IMP-10)."
    )


class OpcaoDeColunaSerializer(serializers.Serializer[Any]):
    campo = serializers.CharField()
    rotulo = serializers.CharField()
    obrigatoria = serializers.BooleanField()


class ColunasDaImportacaoSerializer(serializers.Serializer[Any]):
    ligacoes = LigacaoSerializer(many=True)
    reconhecidas = serializers.IntegerField()
    total = serializers.IntegerField()
    para_observacoes = serializers.ListField(
        child=serializers.CharField(), help_text='Clientes: "“INDICOU” vai para Observações".'
    )
    parecem_documento = serializers.ListField(
        child=serializers.CharField(),
        help_text=(
            "Clientes: colunas não reconhecidas que parecem documento (CPF, RG, renda...). Nascem "
            'em "Não importar"; o "Ajustar" pode mandá-las para Observações.'
        ),
    )
    problemas = serializers.ListField(
        child=serializers.CharField(), help_text='"Falta a coluna Celular." Impede importar.'
    )
    opcoes = OpcaoDeColunaSerializer(many=True)
    pode_ajustar = serializers.BooleanField()


class ResumoDaImportacaoSerializer(serializers.Serializer[Any]):
    """IMP-14, "O que vai acontecer": os números da tela antes de "Importar"."""

    a_importar = serializers.IntegerField(help_text='O número do botão "Importar N".')
    novos = serializers.IntegerField()
    ja_cadastrados = serializers.IntegerField()
    cnh_vencida = serializers.IntegerField()
    com_erro = serializers.IntegerField()
    frota_antes = serializers.IntegerField(allow_null=True)
    frota_depois = serializers.IntegerField(allow_null=True)
    limite = serializers.IntegerField(allow_null=True)
    acima_do_limite = serializers.IntegerField()


class DesfazerSerializer(serializers.Serializer[Any]):
    pode = serializers.BooleanField()
    ate = serializers.DateTimeField(allow_null=True)
    motivo = serializers.CharField(allow_null=True)


class DesfeitaSerializer(serializers.Serializer[Any]):
    em = serializers.DateTimeField()
    por = serializers.CharField()
    sairam = serializers.IntegerField()
    ficaram = serializers.IntegerField()
    completados_desfeitos = serializers.IntegerField()
    mensagem = serializers.CharField(allow_null=True)
    frase = serializers.CharField(help_text='IMP-15: o que vem depois de "Desfeita:"')


class ImportacaoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    tipo = serializers.ChoiceField(choices=TipoImportacao.choices)
    arquivo = serializers.CharField(help_text="Nome original do arquivo; exiba escapado.")
    status = serializers.ChoiceField(choices=StatusImportacao.choices)
    origem = serializers.ChoiceField(choices=OrigemImportacao.choices)
    filial_padrao = FilialDaImportacaoSerializer(allow_null=True)
    colunas = ColunasDaImportacaoSerializer(
        allow_null=True, help_text="IMP-10. `null` nas importações anteriores à T-542."
    )
    contagens = ContagensDaImportacaoSerializer()
    ja_cadastrados = serializers.ChoiceField(
        choices=EscolhaJaCadastrados.choices, allow_null=True, help_text="Só clientes (IMP-12)."
    )
    resumo = ResumoDaImportacaoSerializer()
    plano = PlanoDaImportacaoSerializer(
        allow_null=True, help_text="Só em veículos (IMP-03); clientes não têm limite."
    )
    tipos = ModeloDaImportacaoSerializer(
        many=True,
        allow_null=True,
        help_text='Só em veículos: "Veículo de cada modelo" (IMP-08).',
    )
    aviso = AvisoSerializer(allow_null=True)
    desfazer = DesfazerSerializer()
    desfeita = DesfeitaSerializer(allow_null=True)
    enviada_por = serializers.CharField()
    enviada_em = serializers.DateTimeField()
    importada_em = serializers.DateTimeField(
        allow_null=True, help_text="O primeiro Importar: começo das 24 horas do desfazer."
    )
    concluida_em = serializers.DateTimeField(allow_null=True)
    apagar_em = serializers.DateField()


class ListaDeImportacoesSerializer(serializers.Serializer[Any]):
    resultados = ImportacaoSerializer(many=True)
    proximo = serializers.CharField(allow_null=True)
    anterior = serializers.CharField(allow_null=True)


class ErroDaLinhaSerializer(serializers.Serializer[Any]):
    campo = serializers.CharField(help_text="A célula em vermelho.")
    codigo = serializers.CharField(help_text="`VEI-01`, `CLI-01` ou `validacao`.")
    mensagem = serializers.CharField()
    resumo = serializers.CharField(help_text='A forma curta: "placa incompleta".')


class AvisoDaLinhaSerializer(serializers.Serializer[Any]):
    campo = serializers.CharField()
    codigo = serializers.CharField(help_text="`IMP-13`.")
    mensagem = serializers.CharField(help_text='"CNH vencida em 02/2026".')


class ObjetoDaLinhaSerializer(serializers.Serializer[Any]):
    tipo = serializers.ChoiceField(choices=["veiculo", "cliente"])
    id = serializers.IntegerField()


class LinhaSerializer(serializers.Serializer[Any]):
    numero = serializers.IntegerField()
    status = serializers.ChoiceField(choices=StatusLinha.choices)
    situacao = serializers.CharField(
        help_text='O que a tela escreve na linha: "pronto", "placa incompleta", "já é cliente".'
    )
    dados = serializers.DictField(
        child=serializers.CharField(allow_blank=True),
        help_text=(
            "Os valores dos campos ligados. Para o suporte, linha de cliente resumida "
            "(AUD-09): nome, tipo, documento_mascarado e celular."
        ),
    )
    erros = ErroDaLinhaSerializer(many=True)
    avisos = AvisoDaLinhaSerializer(many=True)
    objeto = ObjetoDaLinhaSerializer(allow_null=True)
    tipo_veiculo = serializers.ChoiceField(
        choices=TipoVeiculo.choices, required=False, help_text="Só em veículos (IMP-08)."
    )
    tipo_proprio = serializers.BooleanField(
        required=False, help_text="A linha é exceção do modelo (IMP-08). Só em veículos."
    )


class ListaDeLinhasSerializer(serializers.Serializer[Any]):
    resultados = LinhaSerializer(many=True)
    proximo = serializers.CharField(allow_null=True)
    anterior = serializers.CharField(allow_null=True)


class PreparoSerializer(serializers.Serializer[Any]):
    filiais = FilialDaImportacaoSerializer(many=True)
    pede_filial = serializers.BooleanField()
    filial = FilialDaImportacaoSerializer(allow_null=True)
    pode_importar = serializers.BooleanField()
    motivo = serializers.CharField(allow_null=True)
