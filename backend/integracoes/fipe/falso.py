"""Provedor FIPE falso, para desenvolvimento, testes e CI (ADR 0038, item 1). Nada sai da máquina.

Responde as duas referências mais novas (o mês corrente e o anterior, pelo relógio do Giro, para
a rotina do seed andar em qualquer data simulada), os anos de 2010 a 2026 em Gasolina e Flex e um
preço fictício fixo por código, ano e mês. Nenhum número das regras depende dele.

O código `000000-0` e a placa `AAA0A00` não existem (404), para os testes.
"""

from datetime import date

from comum import relogio

from . import (
    ANO_CODIGO,
    CODIGO_FIPE,
    PLACA,
    Ano,
    NaoEncontrado,
    Preco,
    Referencia,
    ResultadoDaPlaca,
    VersaoDaPlaca,
    conferir,
    conferir_id,
    tipo_da_api,
)

CODIGO_INEXISTENTE = "000000-0"
PLACA_INEXISTENTE = "AAA0A00"
# A referência "339" é novembro de 2026, como medido na Parallelum em 05 nov 2026 (ADR 0038).
_BASE_DA_REFERENCIA = (2026 * 12 + 10, 339)
COMBUSTIVEIS = (("1", "Gasolina"), ("5", "Flex"))
ANOS = range(2010, 2027)


def codigo_do_modelo(marca_id: int, modelo_id: int) -> str:
    return f"{(marca_id * 7919 + modelo_id) % 1_000_000:06d}-{modelo_id % 10}"


def _referencia_do_mes(mes: date) -> Referencia:
    indice, codigo = _BASE_DA_REFERENCIA
    return Referencia(str(codigo + (mes.year * 12 + mes.month - 1) - indice), mes)


def valor_ficticio(codigo_fipe: str, ano_codigo: str, referencia: Referencia) -> int:
    ano = int(ano_codigo.split("-")[0])
    base = 900_000 + int(codigo_fipe[:6]) % 40 * 25_000
    return base + (min(ano, 2026) - 2010) * 40_000 + int(referencia.codigo) % 100 * 1_000


class FipeFalsa:
    def __init__(self) -> None:
        self.restantes: int | None = None
        self.restantes_da_placa: int | None = None

    def referencias(self) -> list[Referencia]:
        hoje = relogio.hoje()
        este = date(hoje.year, hoje.month, 1)
        anterior = date(este.year - (este.month == 1), (este.month - 2) % 12 + 1, 1)
        return [_referencia_do_mes(este), _referencia_do_mes(anterior)]

    def _anos(self) -> list[Ano]:
        return [
            Ano(f"{ano}-{codigo}", f"{ano} {nome}") for ano in ANOS for codigo, nome in COMBUSTIVEIS
        ]

    def anos_do_modelo(self, tipo: str, marca_id: int, modelo_id: int) -> list[Ano]:
        tipo_da_api(tipo)
        conferir_id(marca_id, "marca_id")
        conferir_id(modelo_id, "modelo_id")
        return self._anos()

    def anos_do_codigo(self, tipo: str, codigo_fipe: str) -> list[Ano]:
        tipo_da_api(tipo)
        if conferir(CODIGO_FIPE, codigo_fipe, "codigo_fipe") == CODIGO_INEXISTENTE:
            raise NaoEncontrado("HTTPError 404")
        return self._anos()

    def _preco(self, codigo: str, ano_codigo: str, referencia: Referencia, nome: str) -> Preco:
        conferir(ANO_CODIGO, ano_codigo, "ano_codigo")
        ano, combustivel = ano_codigo.split("-")
        rotulo = dict(COMBUSTIVEIS).get(combustivel, "Gasolina")
        return Preco(
            codigo_fipe=codigo,
            valor_centavos=valor_ficticio(codigo, ano_codigo, referencia),
            modelo_nome=nome,
            ano_nome=f"{ano} {rotulo}",
            mes=referencia.mes,
        )

    def preco(self, tipo: str, codigo_fipe: str, ano_codigo: str, referencia: Referencia) -> Preco:
        tipo_da_api(tipo)
        codigo = conferir(CODIGO_FIPE, codigo_fipe, "codigo_fipe")
        if codigo == CODIGO_INEXISTENTE:
            raise NaoEncontrado("HTTPError 404")
        return self._preco(codigo, ano_codigo, referencia, f"Versão FIPE {codigo}")

    def preco_do_modelo(
        self, tipo: str, marca_id: int, modelo_id: int, ano_codigo: str, referencia: Referencia
    ) -> Preco:
        tipo_da_api(tipo)
        codigo = codigo_do_modelo(conferir_id(marca_id, "m"), conferir_id(modelo_id, "m"))
        return self._preco(codigo, ano_codigo, referencia, f"Versão FIPE {codigo}")

    def placa(self, placa: str) -> ResultadoDaPlaca:
        if conferir(PLACA, placa, "placa") == PLACA_INEXISTENTE:
            raise NaoEncontrado("HTTPError 404")
        referencia = self.referencias()[0]
        return ResultadoDaPlaca(
            marca="HONDA",
            modelo="CG 160 FAN",
            ano_modelo=2023,
            combustivel="Flex",
            versoes=[
                VersaoDaPlaca(
                    codigo_fipe="811134-0",
                    versao="CG 160 FAN ESDi FLEXONE",
                    ano="2023 Flex",
                    valor_centavos=valor_ficticio("811134-0", "2023-5", referencia),
                    mes=referencia.mes,
                )
            ],
        )
