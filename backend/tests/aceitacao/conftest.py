"""Fixtures dos testes de aceitação: relógio congelado, planos, empresas e equipe da plataforma."""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from io import StringIO
from typing import Any

import pytest
from django.core.management import call_command
from django.db import connection, connections, transaction
from rest_framework.test import APIClient

HOST_PLATAFORMA = "admin.localhost"
CNPJ_MOTO_RAPIDA = "12.345.678/0001-95"  # T-053: o 0001-10 não passava no dígito verificador


# --- Seed da Moto Rápida, uma vez por worker (T-526) ---


def semear() -> str:
    """Roda o `seed_moto_rapida` de verdade e devolve o que ele escreveu."""
    saida = StringIO()
    call_command("seed_moto_rapida", stdout=saida)
    connection.set_schema_to_public()
    return saida.getvalue()


class ArquivosDoSeed:
    """Os arquivos que o seed gravou no armazenamento falso em memória (fotos dos veículos).

    O armazenamento falso é um dicionário do processo e não volta com a transação: as linhas de
    `FotoVeiculo` da cópia semeada e os arquivos delas têm que andar juntos. Os arquivos ficam
    guardados aqui, entram na memória quando um módulo usa o seed e saem no fim dele. Assim um
    teste que apaga o prefixo `motorapida/` (AUD-08) não leva as fotos dos módulos seguintes, e
    um teste sem seed não encontra arquivo do seed na conta do que apagou (T-526).
    """

    def __init__(self) -> None:
        self.guardados: dict[str, tuple[bytes, str]] = {}
        self.gravados_em: dict[str, datetime] = {}

    def capturar(self, antes: set[str]) -> None:
        """Guarda o que entrou na memória desde `antes` e tira da memória."""
        from comum import arquivos

        novos = [caminho for caminho in arquivos.guardados if caminho not in antes]
        self.guardados = {caminho: arquivos.guardados.pop(caminho) for caminho in novos}
        self.gravados_em = {
            caminho: arquivos.gravados_em.pop(caminho)
            for caminho in novos
            if caminho in arquivos.gravados_em
        }

    def colocar(self) -> None:
        from comum import arquivos

        arquivos.guardados.update(self.guardados)
        arquivos.gravados_em.update(self.gravados_em)

    def tirar(self) -> None:
        from comum import arquivos

        for caminho in self.guardados:
            arquivos.guardados.pop(caminho, None)
            arquivos.gravados_em.pop(caminho, None)


def semear_com_arquivos(arquivos_do_seed: ArquivosDoSeed) -> str:
    """`semear`, guardando à parte os arquivos que ele gravou na memória."""
    from comum import arquivos

    antes = set(arquivos.guardados)
    try:
        return semear()
    finally:
        arquivos_do_seed.capturar(antes)


class BancoSemeado:
    """Cópia do banco de teste do worker (`CREATE DATABASE ... TEMPLATE`) com o seed gravado.

    O seed roda uma vez por worker, não uma vez por arquivo. Cada módulo do seed entra na cópia
    numa transação que volta no fim (`_seed_do_modulo`), e cada teste num savepoint por cima: a
    cópia fica sempre no estado do seed e nenhum teste depende da ordem dos outros. As chamadas
    `on_commit` do seed são descartadas, como quando ele rodava numa transação que nunca
    confirmava. Se a cópia não puder ser feita, `saida` fica `None` e cada módulo semeia de novo.
    """

    def __init__(self) -> None:
        self.origem = str(connection.settings_dict["NAME"])
        self.copia = f"{self.origem}_seed"
        self.saida: str | None = None
        self.arquivos = ArquivosDoSeed()

    def _sem_banco(self, comando: str) -> None:
        connections.close_all()
        with connection._nodb_cursor() as cursor:
            cursor.execute(comando)

    def criar(self) -> None:
        connection.set_schema_to_public()
        self._sem_banco(f'DROP DATABASE IF EXISTS "{self.copia}" WITH (FORCE)')
        try:
            self._sem_banco(f'CREATE DATABASE "{self.copia}" TEMPLATE "{self.origem}"')
        except Exception:  # outra conexão no banco do worker: cada módulo semeia, como antes
            return
        self.entrar()
        try:
            with transaction.atomic():
                saida = semear_com_arquivos(self.arquivos)
                connection.run_on_commit = []
        finally:
            self.sair()
        self.saida = saida

    def entrar(self) -> None:
        connection.set_schema_to_public()
        connections.close_all()
        connection.settings_dict["NAME"] = self.copia

    def sair(self) -> None:
        connection.set_schema_to_public()
        connections.close_all()
        connection.settings_dict["NAME"] = self.origem

    def apagar(self) -> None:
        self._sem_banco(f'DROP DATABASE IF EXISTS "{self.copia}" WITH (FORCE)')


@pytest.fixture(scope="session")
def banco_semeado(django_db_setup, django_db_blocker) -> Iterator[BancoSemeado]:
    with django_db_blocker.unblock():
        banco = BancoSemeado()
        banco.criar()
    yield banco
    with django_db_blocker.unblock():
        banco.apagar()


@pytest.fixture(scope="module")
def _seed_do_modulo(banco_semeado, django_db_blocker) -> Iterator[str]:
    """O seed para os testes de um módulo, numa transação que fica aberta e volta no fim (T-149).

    Cada teste abre o savepoint dele por cima e volta ao estado do seed; quem semeia de novo
    (127_02, 138_08) só escreve dentro do próprio savepoint. Sem commit: nada sobra no banco.
    """
    copia = banco_semeado.saida is not None
    with django_db_blocker.unblock():
        if copia:
            banco_semeado.entrar()
        bloco = transaction.atomic()
        bloco.__enter__()
        try:
            saida = banco_semeado.saida if copia else semear_com_arquivos(banco_semeado.arquivos)
        except BaseException:
            transaction.set_rollback(True)
            bloco.__exit__(None, None, None)
            raise
    banco_semeado.arquivos.colocar()
    yield str(saida)
    banco_semeado.arquivos.tirar()
    with django_db_blocker.unblock():
        connection.set_schema_to_public()
        transaction.set_rollback(True)
        bloco.__exit__(None, None, None)
        if copia:
            banco_semeado.sair()


@pytest.fixture
def semeado(db, relogio, planos, banco_semeado, _seed_do_modulo):
    # Cada teste começa com os arquivos do seed, mesmo que um teste anterior do módulo os apague.
    banco_semeado.arquivos.colocar()
    return _seed_do_modulo


@pytest.fixture
def planos(db) -> dict[str, Any]:
    from apps.plataforma.models import Plano

    return {plano.nome: plano for plano in Plano.objects.all()}


@pytest.fixture
def criar_empresa(publico, relogio, planos) -> Callable[..., Any]:
    """Cria pelo serviço (o mesmo do Django Admin), já de volta ao public."""
    from apps.plataforma.services import Administrador
    from apps.plataforma.services import criar_empresa as servico

    def criar(
        subdominio: str = "motorapida",
        cnpj: str = CNPJ_MOTO_RAPIDA,
        plano: str = "Profissional",
        **campos: Any,
    ) -> Any:
        administrador = campos.pop(
            "administrador",
            Administrador(nome="Mariana Costa", email="mariana@motorapida.com.br"),
        )
        dados = {
            "razao_social": "Moto Rápida Locações Ltda",
            "nome_exibicao": "Moto Rápida",
            "cidade": "Fortaleza",
            "uf": "CE",
            **campos,
        }
        empresa = servico(
            cnpj=cnpj,
            subdominio=subdominio,
            plano=planos[plano],
            administrador=administrador,
            **dados,
        )
        connection.set_schema_to_public()
        return empresa

    return criar


@pytest.fixture
def relogio_jwt(relogio, monkeypatch):
    """Os tokens usam o relógio congelado dos testes: o simplejwt (emissão e `exp`) e o PyJWT
    (`iat` e `exp` na leitura)."""
    from comum import relogio as relogio_do_giro

    class Relogio(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> Any:
            return relogio_do_giro.agora().astimezone(tz or UTC)

    monkeypatch.setattr(
        "rest_framework_simplejwt.tokens.aware_utcnow",
        lambda: relogio_do_giro.agora().astimezone(UTC),
    )
    monkeypatch.setattr("jwt.api_jwt.datetime", Relogio)
    return relogio


# --- API ---


def cliente(host: str, token: str | None = None) -> APIClient:
    api = APIClient(HTTP_HOST=host, REMOTE_ADDR="10.0.0.5", HTTP_USER_AGENT="pytest")
    if token:
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return api


@pytest.fixture(autouse=True)
def _volta_ao_public_depois():
    """Uma requisição de teste deixa a conexão no schema do host; o teste segue no public."""
    yield
    connection.set_schema_to_public()


# --- Equipe da plataforma (PLT-08, PLT-09) ---


SENHA = "senha-forte-giro-2026"
EQUIPE_SEED = {
    "Você": ("dono@girolocadoras.com.br", "dono"),
    "Diego Santos": ("diego@girolocadoras.com.br", "suporte"),
    "Paula Andrade": ("paula@girolocadoras.com.br", "financeiro"),
    "Caio Ribeiro": ("caio@girolocadoras.com.br", "sucesso"),
}


def codigo_atual(dispositivo: Any) -> str:
    """Código do `contas.Autenticador` agora (relógio de verdade, como o do celular)."""
    return f"{dispositivo.totp().token():0{dispositivo.DIGITOS}d}"


def liberar_codigo(dispositivo: Any) -> None:
    """O mesmo código não vale duas vezes no mesmo passo de 30 s (replay)."""
    type(dispositivo).objects.filter(pk=dispositivo.pk).update(ultimo_passo=-1)
    dispositivo.refresh_from_db()


def autenticador_confirmado(usuario: Any) -> Any:
    """Autenticador já confirmado, como se a pessoa tivesse ativado as 2 etapas."""
    from apps.contas.models import Autenticador

    dispositivo = Autenticador(user=usuario, name="autenticador", confirmed=True)
    dispositivo.gerar_chave()
    dispositivo.save()
    return dispositivo


@pytest.fixture
def equipe(publico) -> dict[str, tuple[Any, Any]]:
    """A equipe do seed, ativa e com autenticador confirmado."""
    from apps.contas.models import Usuario

    pessoas = {}
    for nome, (email, funcao) in EQUIPE_SEED.items():
        usuario = Usuario.objects.create_user(email, SENHA, nome=nome, funcao_plataforma=funcao)
        pessoas[nome] = (usuario, autenticador_confirmado(usuario))
    return pessoas


def entrar(usuario: Any, dispositivo: Any) -> str:
    """Access token da plataforma pelo login de verdade."""
    liberar_codigo(dispositivo)
    resposta = cliente(HOST_PLATAFORMA).post(
        "/api/plataforma/auth/entrar/",
        {"email": usuario.email, "senha": SENHA, "codigo": codigo_atual(dispositivo)},
        format="json",
    )
    assert resposta.status_code == 200, resposta.json()
    connection.set_schema_to_public()
    return str(resposta.json()["access"])
