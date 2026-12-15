"""Avisos do sino (modelo de dados, "Notificacao"). O mínimo da T-079: alerta e tarefa urgente.

`notificacoes` é canal (ADR 0011): recebe destinatários, texto e link, e não conhece a origem.
"""

from typing import ClassVar

from django.contrib.postgres.fields import ArrayField
from django.db import models

from comum.models import ModeloBase


class Notificacao(ModeloBase):
    destinatario = models.ForeignKey(
        "contas.Usuario", on_delete=models.PROTECT, related_name="notificacoes"
    )
    tipo = models.CharField(max_length=40)
    titulo = models.CharField(max_length=200)
    link = models.CharField(max_length=200, blank=True, default="")
    # Tarefa urgente para a pessoa (ex.: VEI-03 com o veículo alugado), não só um aviso.
    urgente = models.BooleanField(default=False)
    # Idempotência: o mesmo aviso, com a mesma chave, chega uma vez só a cada pessoa.
    chave = models.CharField(max_length=80, blank=True, default="")
    # AUT-21 (T-538 · 6, B): o aviso agrupado vale pelas chaves das parcelas que ele junta; quem
    # o recebeu não recebe depois o aviso próprio de nenhuma delas.
    chaves_cobertas = ArrayField(models.CharField(max_length=80), blank=True, default=list)
    lida_em = models.DateTimeField(null=True, blank=True)

    # "chave" aqui é a de idempotência (ex.: aut06-alerta-9), não segredo.
    CAMPOS_AUDITORIA: ClassVar[dict[str, list[str]]] = {"inteiro": ["chave"]}

    class Meta:
        verbose_name = "notificação"
        verbose_name_plural = "notificações"
        ordering = ["-criado_em", "-id"]
        indexes = [models.Index(fields=["destinatario", "lida_em"], name="notificacao_nao_lidas")]
        constraints = [
            models.UniqueConstraint(
                fields=["destinatario", "chave"],
                condition=~models.Q(chave=""),
                name="notificacao_uma_por_chave",
            )
        ]

    def __str__(self) -> str:
        return f"{self.tipo} · {self.destinatario_id}"


class GrupoAviso(models.TextChoices):
    """As chaves de "Avisos para mim" (USR-17), na ordem da tela."""

    PARCELA_ATRASADA = "parcela_atrasada", "Parcela atrasada"
    APROVACAO_PEDIDA = "aprovacao_pedida", "Aprovação pedida"
    # Sem aviso até o módulo de manutenção ter as preventivas (USR-17); o valor já existe para
    # não pedir migração depois.
    MANUTENCAO_CHEGANDO = "manutencao_chegando", "Manutenção chegando"
    DOCUMENTO_VENCENDO = "documento_vencendo", "Documento vencendo"
    RESUMO_DO_DIA = "resumo_do_dia", "Resumo do dia por e-mail"


# USR-17: sem linha, vale o padrão do grupo (os quatro avisos ligados, o resumo desligado).
DESLIGADOS_POR_PADRAO = frozenset({GrupoAviso.RESUMO_DO_DIA.value})


class PreferenciaAviso(models.Model):
    """A chave de um grupo de avisos de uma pessoa (USR-17). Só existe a linha do grupo que a
    pessoa mudou; os outros valem o padrão. Preferência pessoal, sem auditoria (como o tema)."""

    usuario = models.ForeignKey(
        "contas.Usuario", on_delete=models.CASCADE, related_name="preferencias_de_aviso"
    )
    grupo = models.CharField(max_length=30, choices=GrupoAviso.choices)
    ligado = models.BooleanField()

    class Meta:
        verbose_name = "preferência de aviso"
        verbose_name_plural = "preferências de aviso"
        constraints = [
            models.UniqueConstraint(fields=["usuario", "grupo"], name="preferencia_aviso_unica")
        ]

    def __str__(self) -> str:
        return f"{self.usuario_id} · {self.grupo} · {self.ligado}"
