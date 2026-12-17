"""Leitura do repositório no GitHub para as Demandas do Giro (PLT-28, T-543).

O Giro só lê: branches, pull requests e commits de um repositório (`dono/nome`). Nada é escrito no
GitHub. Quem chama diz o repositório e o token (a configuração das demandas, ou o ambiente).
`GIRO_PROVEDOR_GITHUB` escolhe o provedor: `github` (a API pública) ou `falso` (testes).
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from django.conf import settings


@dataclass(frozen=True)
class Branch:
    nome: str
    sha: str


@dataclass(frozen=True)
class PullRequest:
    numero: int
    titulo: str
    url: str
    branch: str  # a branch de origem (head)
    base: str
    estado: str  # rascunho, aberto, mesclado ou fechado
    atualizado_em: datetime
    merge_sha: str


@dataclass(frozen=True)
class Commit:
    sha: str
    mensagem: str  # só a 1ª linha
    autor_nome: str
    autor_login: str
    data: datetime
    url: str


@dataclass(frozen=True)
class Repositorio:
    """O que a tela de configuração mostra ao testar a ligação."""

    nome: str
    descricao: str
    privado: bool
    branch_padrao: str
    url: str
    consultas_restantes: int | None  # do limite por hora; None se o GitHub não disse


class GitHubIndisponivel(Exception):
    """O GitHub não respondeu, recusou o token ou passou do limite de consultas."""


class ProvedorDoGitHub(Protocol):
    repositorio: str

    def branches(self) -> list[Branch]: ...

    def pull_requests(self) -> list[PullRequest]: ...

    def commits_da_branch(self, base: str, branch: str) -> list[Commit]: ...

    def commits_do_pr(self, numero: int) -> list[Commit]: ...

    def contem(self, branch: str, sha: str) -> bool:
        """O commit `sha` já está na `branch` (ex.: o merge do PR chegou à main)."""
        ...

    def url_da_branch(self, branch: str) -> str: ...

    def sobre(self) -> Repositorio: ...

    def existe_branch(self, branch: str) -> bool: ...


def provedor(repositorio: str, token: str = "") -> ProvedorDoGitHub | None:
    """`None` com a integração desligada (sem repositório)."""
    if not repositorio:
        return None
    if getattr(settings, "GIRO_PROVEDOR_GITHUB", "github") == "falso":
        from .falso import GitHubFalso

        return GitHubFalso.atual(repositorio)
    from .api import GitHubApi

    return GitHubApi(repositorio, token)
