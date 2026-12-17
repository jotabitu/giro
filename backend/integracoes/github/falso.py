"""GitHub de mentira para os testes (PLT-28): o teste monta branches, PRs e commits."""

from dataclasses import dataclass, field
from typing import ClassVar

from . import Branch, Commit, GitHubIndisponivel, PullRequest, Repositorio


@dataclass
class GitHubFalso:
    repositorio: str
    lista_de_branches: list[Branch] = field(default_factory=list)
    lista_de_prs: list[PullRequest] = field(default_factory=list)
    commits_por_branch: dict[str, list[Commit]] = field(default_factory=dict)
    commits_por_pr: dict[int, list[Commit]] = field(default_factory=dict)
    # sha → branches que já o contêm (ex.: o merge que chegou à main)
    contidos: dict[str, set[str]] = field(default_factory=dict)
    fora_do_ar: bool = False
    consultas: int = 0

    _atual: ClassVar["GitHubFalso | None"] = None

    @classmethod
    def atual(cls, repositorio: str) -> "GitHubFalso":
        if cls._atual is None or cls._atual.repositorio != repositorio:
            cls._atual = cls(repositorio)
        return cls._atual

    @classmethod
    def limpar(cls) -> None:
        cls._atual = None

    def _consultar(self) -> None:
        self.consultas += 1
        if self.fora_do_ar:
            raise GitHubIndisponivel("Sem conexão com o GitHub.")

    def branches(self) -> list[Branch]:
        self._consultar()
        return list(self.lista_de_branches)

    def pull_requests(self) -> list[PullRequest]:
        self._consultar()
        return list(self.lista_de_prs)

    def commits_da_branch(self, base: str, branch: str) -> list[Commit]:
        self._consultar()
        return list(self.commits_por_branch.get(branch, []))

    def commits_do_pr(self, numero: int) -> list[Commit]:
        self._consultar()
        return list(self.commits_por_pr.get(numero, []))

    def contem(self, branch: str, sha: str) -> bool:
        self._consultar()
        return branch in self.contidos.get(sha, set())

    def url_da_branch(self, branch: str) -> str:
        return f"https://github.com/{self.repositorio}/tree/{branch}"

    def sobre(self) -> Repositorio:
        self._consultar()
        return Repositorio(
            nome=self.repositorio,
            descricao="Repositório de teste",
            privado=False,
            branch_padrao="main",
            url=f"https://github.com/{self.repositorio}",
            consultas_restantes=4999,
        )

    def existe_branch(self, branch: str) -> bool:
        self._consultar()
        return branch in {"main", "develop"} | {b.nome for b in self.lista_de_branches}
