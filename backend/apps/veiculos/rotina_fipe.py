"""A rotina da referência FIPE (ADR 0038, item 6; T-422).

Uma vez por dia, às 04:30, no `public`, com trava no cache do `public` (M-04):

1. pede as referências (1 pedido) e abre ou continua a rodada do mês mais novo;
2. em cada empresa que opera, dentro do schema dela, casa e aplica o que já está guardado e lê
   as pendências, só chaves (`veiculos.fipe.pendencias_fipe`); junta tudo e tira o que já está
   no `public`: um pedido por código e ano no mês, qualquer que seja o número de empresas;
3. pede, um por segundo, primeiro o que os veículos `aguardando` precisam, depois o resto;
4. para no orçamento do dia (`GIRO_FIPE_PEDIDOS_POR_DIA`), com `x-ratelimit-remaining` abaixo de
   20, no 429 (até `x-ratelimit-reset`, limitado a 24 h, B-03) ou com três erros seguidos; o que
   falta fica para o dia seguinte, porque a fila é recalculada a cada dia;
5. `para_cada_empresa(fipe_aplicar_referencias)` copia o que chegou para os veículos;
6. a rodada sem pendências fica concluída; até a próxima virada, a varredura das empresas
   continua (local, sem pedido), e só a versão escolhida depois disso gera pedido: ela chega
   na madrugada seguinte, como diz o aviso (`VEN-01`).
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from django.conf import settings

from apps.plataforma import fipe as publico
from comum import relogio
from comum.tarefas import EmpresaIndisponivel, na_empresa, schemas_das_empresas
from integracoes import fipe
from integracoes.fipe import ErroDoProvedor, LimiteDaApi, NaoEncontrado, Referencia

from .fipe import LIMITE_DE_VARIACAO, Pendencias, aplicar_referencias_fipe, pendencias_fipe

logger = logging.getLogger(__name__)

INTERVALO = 1.0  # um pedido por segundo
RESTANTES_MINIMOS = 20
ERROS_SEGUIDOS = 3
VOLTAS = 3  # anos, depois preços, com o casamento no meio
DIA_DO_AVISO = 15
PRAZO_DA_TRAVA = 70 * 60  # maior que o `time_limit` da tarefa (B-02)


@dataclass(frozen=True)
class Pedido:
    tipo: str
    chave: tuple[Any, ...]  # ("anos", chave) | ("preco", codigo, ano) | ("modelo", m, n, ano)

    def executar(self, provedor: fipe.ProvedorFipe, referencia: Referencia) -> None:
        tipo, (qual, *partes) = self.tipo, self.chave
        if qual == "anos":
            chave = partes[0]
            try:
                if "/" in chave:
                    marca_id, modelo_id = (int(x) for x in chave.split("/"))
                    anos = provedor.anos_do_modelo(tipo, marca_id, modelo_id)
                else:
                    anos = provedor.anos_do_codigo(tipo, chave)
            except NaoEncontrado:
                anos = []
            publico.guardar_anos_fipe(tipo, chave, anos)
        elif qual == "preco":
            codigo, ano = partes
            try:
                preco = provedor.preco(tipo, codigo, ano, referencia)
            except NaoEncontrado:
                preco = None
            _conferir_variacao(tipo, codigo, ano, preco, referencia.mes)
            publico.guardar_preco_fipe(tipo, referencia, ano, preco, codigo_fipe=codigo)
        else:
            marca_id, modelo_id, ano = partes
            try:
                preco = provedor.preco_do_modelo(tipo, marca_id, modelo_id, ano, referencia)
            except NaoEncontrado:
                # Fica guardada pelos ids, sem código: a chave não volta à fila no mês.
                publico.guardar_preco_fipe(
                    tipo, referencia, ano, None, marca_id=marca_id, modelo_id=modelo_id
                )
                return
            _conferir_variacao(tipo, preco.codigo_fipe, ano, preco, referencia.mes)
            publico.guardar_preco_fipe(
                tipo, referencia, ano, preco, marca_id=marca_id, modelo_id=modelo_id
            )


def _conferir_variacao(tipo: str, codigo: str, ano: str, preco: Any, mes: date) -> None:
    """B-06: variação acima de 50% contra o mês anterior vai ao Sentry, só com código, ano e mês.
    O preço fica guardado; quem não o aplica é `aplicar_referencias_fipe`."""
    if preco is None:
        return
    anterior = publico.preco_anterior(tipo, codigo, ano, mes)
    if anterior and abs(preco.valor_centavos - anterior) * 100 > anterior * LIMITE_DE_VARIACAO:
        logger.error(
            "FIPE: variação acima de %s%% em %s %s de %s; não aplicada",
            LIMITE_DE_VARIACAO,
            codigo,
            ano,
            mes.strftime("%Y-%m"),
        )


def pendencias_das_empresas(mes: date) -> Pendencias:
    """Passo 2, empresa por empresa, voltando ao `public` depois de cada uma (`na_empresa`)."""
    total = Pendencias()
    for schema in schemas_das_empresas():
        try:
            with na_empresa(schema, regra="VEN-01"):
                aplicar_referencias_fipe(mes)
                total.juntar(pendencias_fipe(mes))
        except EmpresaIndisponivel:
            continue
    return total


def fila(pendencias: Pendencias, referencia: Referencia) -> list[Pedido]:
    """Tira o que já está no `public` e põe primeiro o que os `aguardando` pedem."""
    anos_guardados = publico.anos_guardados(pendencias.anos)
    precos = publico.precos_do_mes(referencia.mes)
    por_codigo = {(p.tipo, p.codigo_fipe, p.ano_codigo) for p in precos}
    por_modelo: set[tuple[str, int, int, str]] = {
        (p.tipo, p.marca_id, p.modelo_id, p.ano_codigo)
        for p in precos
        if p.marca_id and p.modelo_id
    }
    pedidos: list[tuple[int, int, Pedido]] = []
    for chave_anos in pendencias.anos - set(anos_guardados):
        tipo, chave = chave_anos
        pedidos.append((chave_anos not in pendencias.primeiro, 0, Pedido(tipo, ("anos", chave))))
    for chave_preco in pendencias.precos - por_codigo:
        tipo, codigo, ano = chave_preco
        primeiro = chave_preco not in pendencias.primeiro
        pedidos.append((primeiro, 1, Pedido(tipo, ("preco", codigo, ano))))
    for chave_modelo in pendencias.precos_do_modelo - por_modelo:
        tipo, marca_id, modelo_id, ano = chave_modelo
        primeiro = chave_modelo not in pendencias.primeiro
        pedidos.append((primeiro, 1, Pedido(tipo, ("modelo", marca_id, modelo_id, ano))))
    pedidos.sort(key=lambda item: (item[0], item[1], item[2].tipo, str(item[2].chave)))
    return [pedido for _, _, pedido in pedidos]


def rodada_do_dia(
    provedor: fipe.ProvedorFipe | None = None,
    esperar: Callable[[float], None] = time.sleep,
    aplicar: Callable[[date], Any] | None = None,
) -> dict[str, Any]:
    """Os passos 1 a 6. `aplicar` é o passo 5 (por padrão, `para_cada_empresa`)."""
    with fipe.cache_publico.trava(PRAZO_DA_TRAVA) as pegou:
        if not pegou:
            return {"situacao": "travada"}
        return _rodar(provedor or fipe.provedor(), esperar, aplicar or _aplicar_em_todas)


def _aplicar_em_todas(mes: date) -> int:
    from comum.tarefas import para_cada_empresa

    from .tasks import fipe_aplicar_referencias

    return para_cada_empresa(fipe_aplicar_referencias, mes.isoformat())


def _rodar(
    provedor: fipe.ProvedorFipe,
    esperar: Callable[[float], None],
    aplicar: Callable[[date], Any],
) -> dict[str, Any]:
    try:
        referencia = provedor.referencias()[0]
    except ErroDoProvedor as erro:
        logger.warning("FIPE: referências indisponíveis (%s)", erro)
        return {"situacao": "fora_do_ar", "erro": str(erro)}
    rodada = publico.abrir_rodada_fipe(referencia)
    publico.registrar_pedidos_fipe(rodada)
    agora = relogio.agora()
    if rodada.parada_ate is not None and rodada.parada_ate > agora:
        return {"situacao": "parada", "pedidos": 0}
    orcamento = int(getattr(settings, "GIRO_FIPE_PEDIDOS_POR_DIA", 400))
    feitos, erros, motivo = 0, 0, ""
    sobrou = True
    for _volta in range(VOLTAS):
        pedidos = fila(pendencias_das_empresas(referencia.mes), referencia)
        if not pedidos:
            sobrou = False
            break
        for pedido in pedidos:
            if publico.pedidos_de_hoje(rodada) >= orcamento:
                motivo = "orcamento"
            elif provedor.restantes is not None and provedor.restantes < RESTANTES_MINIMOS:
                motivo = "restantes"
            if motivo:
                break
            esperar(INTERVALO)
            try:
                pedido.executar(provedor, referencia)
                erros = 0
            except LimiteDaApi as erro:
                ate = relogio.agora() + timedelta(seconds=erro.espera_segundos)
                publico.parar_rodada_fipe(rodada, ate, str(erro))
                motivo = "429"
            except ErroDoProvedor as erro:
                erros += 1
                publico.parar_rodada_fipe(rodada, None, str(erro))
                if erros >= ERROS_SEGUIDOS:
                    motivo = "erros"
            finally:
                publico.registrar_pedidos_fipe(rodada)
                feitos += 1
            if motivo:
                break
        if motivo:
            break
    aplicar(referencia.mes)
    if not sobrou and rodada.concluida_em is None:
        publico.concluir_rodada_fipe(rodada)
    elif (
        sobrou
        and rodada.concluida_em is None  # a concluída só pede o que apareceu depois
        and relogio.hoje().day >= DIA_DO_AVISO
        and publico.marcar_aviso_da_rodada(rodada)
    ):
        logger.error(
            "FIPE: a rodada de %s não foi concluída até o dia %s",
            referencia.mes.strftime("%Y-%m"),
            DIA_DO_AVISO,
        )
    return {"situacao": motivo or ("aberta" if sobrou else "concluida"), "pedidos": feitos}
