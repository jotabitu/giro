"""API REST do GitHub (api.github.com), só leitura, com a biblioteca padrão (como o ViaCEP e a
BrasilAPI). Sem token vale o limite público de 60 consultas por hora; com token, 5.000."""

import json
import logging
import re
from datetime import datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from . import Branch, Commit, GitHubIndisponivel, PullRequest, Repositorio

logger = logging.getLogger(__name__)
TEMPO_LIMITE_SEGUNDOS = 10
BASE = "https://api.github.com"
PAGINAS_DE_BRANCHES = 10  # até 1.000 branches; o repositório tem ~300 (dez 2026)
REPOSITORIO_VALIDO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def _data(texto: str) -> datetime:
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


def _commit(c: dict[str, Any]) -> Commit:
    dados = c.get("commit") or {}
    autor = dados.get("author") or {}
    conta = c.get("author") or {}
    return Commit(
        sha=str(c["sha"]),
        mensagem=str(dados.get("message", "")).split("\n", 1)[0][:300],
        autor_nome=str(autor.get("name", ""))[:150],
        autor_login=str(conta.get("login", ""))[:100],
        data=_data(str(autor.get("date"))),
        url=str(c.get("html_url", "")),
    )


def _estado(pr: dict[str, Any]) -> str:
    if pr.get("merged_at"):
        return "mesclado"
    if pr.get("state") == "closed":
        return "fechado"
    return "rascunho" if pr.get("draft") else "aberto"


class GitHubApi:
    def __init__(self, repositorio: str, token: str = "") -> None:
        if not REPOSITORIO_VALIDO.match(repositorio):
            raise GitHubIndisponivel("O repositório deve ser dono/nome.")
        self.repositorio = repositorio
        self._token = token
        self.consultas_restantes: int | None = None

    def _get(self, caminho: str, *, ausente: Any = ...) -> Any:
        """`ausente`: o que devolver no 404 em vez do erro (ex.: a branch não existe)."""
        # Host fixo em https; o caminho só leva o repositório validado e nomes com quote().
        pedido = Request(  # noqa: S310
            f"{BASE}/repos/{self.repositorio}{caminho}",
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "Giro",
                "X-GitHub-Api-Version": "2022-11-28",
                **({"Authorization": f"Bearer {self._token}"} if self._token else {}),
            },
        )
        try:
            with urlopen(pedido, timeout=TEMPO_LIMITE_SEGUNDOS) as resposta:  # noqa: S310
                restantes = resposta.headers.get("X-RateLimit-Remaining")
                if restantes is not None and str(restantes).isdigit():
                    self.consultas_restantes = int(restantes)
                return json.load(resposta)
        except HTTPError as erro:
            if erro.code == 404 and ausente is not ...:
                return ausente
            logger.warning("GitHub respondeu HTTP %s em %s", erro.code, caminho.split("?")[0])
            if erro.code == 404:
                raise GitHubIndisponivel(
                    "Repositório não encontrado. Confira o nome e o token na configuração."
                ) from erro
            if erro.code in (401, 403, 429):
                raise GitHubIndisponivel(
                    "O GitHub recusou a consulta: token inválido ou limite de consultas atingido."
                ) from erro
            raise GitHubIndisponivel(f"O GitHub respondeu com erro {erro.code}.") from erro
        except (URLError, TimeoutError, ValueError) as erro:
            raise GitHubIndisponivel("Sem conexão com o GitHub.") from erro

    def branches(self) -> list[Branch]:
        achadas: list[Branch] = []
        for pagina in range(1, PAGINAS_DE_BRANCHES + 1):
            lote = self._get(f"/branches?per_page=100&page={pagina}")
            achadas += [Branch(nome=str(b["name"]), sha=str(b["commit"]["sha"])) for b in lote]
            if len(lote) < 100:
                break
        return achadas

    def pull_requests(self) -> list[PullRequest]:
        lote = self._get("/pulls?state=all&sort=updated&direction=desc&per_page=50")
        return [
            PullRequest(
                numero=int(pr["number"]),
                titulo=str(pr.get("title", ""))[:250],
                url=str(pr.get("html_url", "")),
                branch=str(pr["head"]["ref"]),
                base=str(pr["base"]["ref"]),
                estado=_estado(pr),
                atualizado_em=_data(str(pr["updated_at"])),
                merge_sha=str(pr.get("merge_commit_sha") or "") if pr.get("merged_at") else "",
            )
            for pr in lote
        ]

    def commits_da_branch(self, base: str, branch: str) -> list[Commit]:
        dados = self._get(f"/compare/{quote(base, safe='')}...{quote(branch, safe='')}")
        return [_commit(c) for c in dados.get("commits", [])]

    def commits_do_pr(self, numero: int) -> list[Commit]:
        return [_commit(c) for c in self._get(f"/pulls/{int(numero)}/commits?per_page=100")]

    def contem(self, branch: str, sha: str) -> bool:
        dados = self._get(f"/compare/{quote(branch, safe='')}...{quote(sha, safe='')}")
        return dados.get("status") in ("behind", "identical")

    def url_da_branch(self, branch: str) -> str:
        return f"https://github.com/{self.repositorio}/tree/{quote(branch, safe='/')}"

    def sobre(self) -> Repositorio:
        dados = self._get("")
        return Repositorio(
            nome=str(dados.get("full_name", self.repositorio)),
            descricao=str(dados.get("description") or "")[:300],
            privado=bool(dados.get("private")),
            branch_padrao=str(dados.get("default_branch", "")),
            url=str(dados.get("html_url", "")),
            consultas_restantes=self.consultas_restantes,
        )

    def existe_branch(self, branch: str) -> bool:
        return self._get(f"/branches/{quote(branch, safe='')}", ausente=None) is not None
