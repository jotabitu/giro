"""Importação de veículos e clientes por planilha (IMP-02, IMP-03, IMP-09 a IMP-16; ADR 0017).

Arquivo e linhas são dados temporários, não registro de negócio: saem 30 dias depois do envio
(`apagar_em`, tarefa `importacao_limpar`). A importação que gravou algum cadastro fica, sem as
linhas, para as "Importações anteriores" (IMP-15). O que importa são os cadastros criados e a
auditoria. As células da planilha e as linhas de clientes ficam cifradas (ADR 0014).
"""

from typing import TYPE_CHECKING, Any, ClassVar

from django.db import models

from comum.auditoria import Categoria as CategoriaAuditoria
from comum.campos import CampoCifrado
from comum.estados import MaquinaDeEstados
from comum.models import ModeloBase, ModeloComCifra


class TipoImportacao(models.TextChoices):
    VEICULOS = "veiculos", "Veículos"
    CLIENTES = "clientes", "Clientes"


class StatusImportacao(models.TextChoices):
    VALIDANDO = "validando", "Validando"
    VALIDADA = "validada", "Validada"
    IMPORTANDO = "importando", "Importando"
    CONCLUIDA = "concluida", "Concluída"
    DESFAZENDO = "desfazendo", "Desfazendo"
    DESFEITA = "desfeita", "Desfeita"
    FALHOU = "falhou", "Falhou"
    CANCELADA = "cancelada", "Cancelada"


class OrigemImportacao(models.TextChoices):
    """IMP-15: "na implantação" quando a planilha veio do assistente."""

    TELA = "tela", "Tela de importação"
    IMPLANTACAO = "implantacao", "Assistente de implantação"


class EscolhaJaCadastrados(models.TextChoices):
    """IMP-12: o que fazer com quem já é cliente."""

    COMPLETAR = "completar", "Completar o cadastro"
    PULAR = "pular", "Pular essas linhas"


class AcaoDaLinha(models.TextChoices):
    CRIADO = "criado", "Criado pela importação"
    COMPLETADO = "completado", "Completado pela importação"


class StatusLinha(models.TextChoices):
    PRONTA = "pronta", "Pronta"
    COM_ERRO = "com_erro", "Com erro"
    JA_CADASTRADO = "ja_cadastrado", "Já cadastrado"
    IMPORTADA = "importada", "Importada"
    ACIMA_DO_LIMITE = "acima_do_limite", "Acima do limite"
    IGNORADA = "ignorada", "Ignorada"
    DESFEITA = "desfeita", "Desfeita"


S = StatusImportacao
CONTAGENS = (
    "linhas",
    "prontas",
    "com_erro",
    "ja_cadastrados",
    "com_aviso",
    "importadas",
    "acima_do_limite",
    "ignoradas",
    "desfeitas",
)


class Importacao(MaquinaDeEstados, ModeloBase):
    TRANSICOES: ClassVar[dict[str, set[str]]] = {
        # "Ajustar" (IMP-10) volta a conferir as linhas com as ligações novas.
        S.VALIDANDO: {S.VALIDADA, S.FALHOU},
        S.VALIDADA: {S.IMPORTANDO, S.CANCELADA, S.VALIDANDO},
        # Se a gravação falhar no meio (tempo esgotado), tudo é desfeito e ela volta.
        S.IMPORTANDO: {S.CONCLUIDA, S.VALIDADA},
        S.CONCLUIDA: {S.IMPORTANDO, S.DESFAZENDO},
        S.DESFAZENDO: {S.DESFEITA, S.CONCLUIDA},
    }
    REGRA_TRANSICAO = "transicao_importacao"
    CATEGORIA_AUDITORIA = CategoriaAuditoria.CONFIGURACOES
    CAMPOS_AUDITORIA: ClassVar[dict[str, Any]] = {
        # O nome do arquivo e os cabeçalhos de clientes podem trazer dado pessoal (ADR 0014).
        "omitir": ["arquivo_caminho", "arquivo_nome", "colunas"],
        "mascarar": {"enviada_por_nome": "nome", "desfeita_por_nome": "nome"},
    }

    tipo = models.CharField(max_length=10, choices=TipoImportacao.choices)
    status = models.CharField(max_length=12, choices=S.choices, default=S.VALIDANDO)
    origem = models.CharField(
        max_length=12, choices=OrigemImportacao.choices, default=OrigemImportacao.TELA
    )
    # O nome original só aparece na tela; no storage o nome é aleatório (AUD-05).
    arquivo_nome = models.CharField(max_length=255)
    arquivo_caminho = models.CharField(max_length=300, blank=True, default="")
    filial_padrao = models.ForeignKey(
        "filiais.Filial", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # IMP-10: uma entrada por coluna, na ordem da planilha: {"cabecalho", "campo"}. `None` nas
    # importações anteriores à T-542.
    colunas = models.JSONField(null=True, blank=True)
    escolha_ja_cadastrados = models.CharField(
        max_length=10, choices=EscolhaJaCadastrados.choices, blank=True, default=""
    )
    linhas = models.PositiveIntegerField(default=0)
    prontas = models.PositiveIntegerField(default=0)
    com_erro = models.PositiveIntegerField(default=0)
    ja_cadastrados = models.PositiveIntegerField(default=0)
    com_aviso = models.PositiveIntegerField(default=0)
    importadas = models.PositiveIntegerField(default=0)
    acima_do_limite = models.PositiveIntegerField(default=0)
    ignoradas = models.PositiveIntegerField(default=0)
    desfeitas = models.PositiveIntegerField(default=0)
    aviso = models.JSONField(null=True, blank=True)
    enviada_por_id = models.BigIntegerField(null=True, blank=True)
    enviada_por_nome = models.CharField(max_length=150, blank=True, default="")
    enviada_em = models.DateTimeField()
    importada_em = models.DateTimeField(null=True, blank=True)  # o primeiro "Importar" (IMP-15)
    concluida_em = models.DateTimeField(null=True, blank=True)
    # IMP-15: {"em", "sairam", "ficaram", "completados_desfeitos", "mensagem"}, sem dado pessoal.
    resultado_desfazer = models.JSONField(null=True, blank=True)
    desfeita_por_nome = models.CharField(max_length=150, blank=True, default="")
    apagar_em = models.DateField()

    class Meta:
        indexes = [models.Index(fields=["tipo", "status"], name="importacao_tipo_status_idx")]

    def __str__(self) -> str:
        return f"Importação {self.pk} ({self.tipo})"


class LinhaImportacao(ModeloComCifra, ModeloBase):
    """Uma linha da planilha. `dados` (veículos) ou `dados_cifrados` (clientes, JSON cifrado):
    os valores por campo, com as correções. `celulas`: o que veio na planilha, coluna a coluna
    (JSON cifrado nos dois tipos), para o "Ajustar" (IMP-10)."""

    CAMPOS_AUDITORIA: ClassVar[dict[str, Any]] = {
        "omitir": ["dados", "chave_documento"],
        "inteiro": ["chave_placa", "chave_chassi"],  # do veículo, não dado pessoal
    }

    importacao = models.ForeignKey(Importacao, on_delete=models.CASCADE, related_name="itens")
    numero = models.PositiveIntegerField()  # a linha na planilha (o cabeçalho é a 1)
    status = models.CharField(max_length=15, choices=StatusLinha.choices)
    dados = models.JSONField(default=dict, blank=True)
    dados_cifrados = CampoCifrado()
    celulas = CampoCifrado()
    erros = models.JSONField(default=list, blank=True)
    avisos = models.JSONField(default=list, blank=True)  # IMP-13: CNH vencida
    # Para achar a repetição dentro da planilha. O documento vai pelo hash (ADR 0014).
    chave_placa = models.CharField(max_length=10, blank=True, default="")
    chave_chassi = models.CharField(max_length=20, blank=True, default="")
    chave_documento = models.CharField(max_length=64, blank=True, default="")
    objeto_tipo = models.CharField(max_length=10, blank=True, default="")
    objeto_id = models.BigIntegerField(null=True, blank=True)
    # O que a importação fez com o objeto (Segurança no #907, baixo 1): o desfazer só exclui o
    # `criado`; o `completado` só tem os campos preenchidos esvaziados.
    acao = models.CharField(max_length=10, choices=AcaoDaLinha.choices, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["importacao", "numero"], name="linha_importacao_unica")
        ]
        indexes = [models.Index(fields=["importacao", "status"], name="linha_importacao_status")]

    if TYPE_CHECKING:  # criados por CampoCifrado.contribute_to_class

        def dados_cifrados_claro(self) -> str: ...
        def definir_dados_cifrados(self, valor: str | None) -> None: ...
        def celulas_claro(self) -> str: ...
        def definir_celulas(self, valor: str | None) -> None: ...

    def __str__(self) -> str:
        return f"Linha {self.numero}"
