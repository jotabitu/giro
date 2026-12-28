"""Textos prontos da auditoria para as ações de `veiculos` (`auditoria.md`, T-201).

Registrados no `ready()` por `comum.auditoria.registrar_formatador`.
"""

from datetime import date
from typing import Any

from django.utils import timezone

from comum.auditoria import Texto
from comum.dinheiro import formatar_reais
from comum.documentos import placa_com_hifen

from .models import Categoria, Veiculo

# Na ordem do texto: diária, semanal, (quinzenal,) mensal e caução.
PERIODOS = (
    ("diaria_centavos", "diária"),
    ("semanal_centavos", "semanal"),
    ("mensal_centavos", "mensal"),
    ("caucao_centavos", "caução"),
)
MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


def tabela_de_preco(evento: Any, _: dict[str, Any]) -> Texto:
    """ "Mudou a tabela de preço", "Street 150–160 · semanal R$ 299,40 → R$ 329,00"; sem preço
    anterior, "Definiu a tabela de preço" com os valores. Preço futuro: "a partir de 15 out"."""
    antes, depois = evento.antes or {}, evento.depois or {}
    nome = (
        Categoria.objects.filter(pk=evento.objeto_id).values_list("nome", flat=True).first() or ""
    )
    if antes:
        resumo = "Mudou a tabela de preço"
        trechos = [
            f"{rotulo} {formatar_reais(antes[campo])} → {formatar_reais(depois[campo])}"
            for campo, rotulo in PERIODOS
            if campo in antes and campo in depois
        ]
    else:
        resumo = "Definiu a tabela de preço"
        trechos = [
            f"{rotulo} {formatar_reais(depois[campo])}"
            for campo, rotulo in PERIODOS
            if isinstance(depois.get(campo), int)
        ]
    vigente = depois.get("vigente_desde")
    if vigente and date.fromisoformat(vigente) > timezone.localdate(evento.ocorrido_em):
        dia = date.fromisoformat(vigente)
        trechos.append(f"a partir de {dia.day:02d} {MESES[dia.month - 1]}")
    return Texto(resumo, " · ".join([nome, *trechos]) if nome else " · ".join(trechos))


# --- Galeria do veículo (VEI-10, T-460) ---

RESUMOS_DA_GALERIA = {
    "veiculo.foto_enviar": "Enviou uma foto do veículo",
    "veiculo.foto_trocar": "Trocou uma foto do veículo",
    "veiculo.foto_capa": "Mudou a capa do veículo",
    "veiculo.foto_apagar": "Apagou uma foto do veículo",
}


def _placa(evento: Any, apoio: dict[str, Any]) -> str:
    """O código gravado no evento; nos eventos de antes da T-460 (sem código), a placa atual do
    veículo, lida uma vez por veículo na página."""
    if evento.objeto_codigo:
        return str(evento.objeto_codigo)
    placas: dict[int, str] = apoio.setdefault("placas_de_veiculos", {})
    if evento.objeto_id is None:
        return ""
    if evento.objeto_id not in placas:
        placa = Veiculo.objects.filter(pk=evento.objeto_id).values_list("placa", flat=True).first()
        placas[evento.objeto_id] = placa_com_hifen(placa) if placa else ""
    return placas[evento.objeto_id]


def _detalhe_da_galeria(acao: str, depois: dict[str, Any]) -> list[str]:
    """Só o nome do arquivo, o número da foto e a capa: nunca a imagem nem dado pessoal (AUD-01).
    Evento antigo sem um dos campos fica sem aquele trecho."""
    numero = depois.get("numero")
    foto = f"foto {numero}" if isinstance(numero, int) else ""
    if acao == "veiculo.foto_capa":
        return [f"a {foto} virou a capa" if foto else ""]
    if acao == "veiculo.foto_apagar":
        era_capa = depois.get("era_capa")
        if era_capa is None:
            capa = ""
        elif not era_capa:
            capa = "não era a capa"
        elif depois.get("nova_capa_id"):
            capa = "era a capa; a mais antiga virou a capa"
        else:
            capa = "era a capa"
        return [foto, capa]
    capa_agora = depois.get("capa")
    if capa_agora is None:
        capa = ""
    elif acao == "veiculo.foto_enviar":
        capa = "virou a capa" if capa_agora else "não é a capa"
    else:
        capa = "é a capa" if capa_agora else "não é a capa"
    return [str(depois.get("arquivo") or ""), foto, capa]


def foto_da_galeria(evento: Any, apoio: dict[str, Any]) -> Texto:
    """ "Enviou uma foto do veículo TBC-5H22", "moto.png · foto 1 · virou a capa". Trocar, capa e
    apagar seguem o mesmo jeito (docs/api/auditoria.md)."""
    placa = _placa(evento, apoio)
    resumo = RESUMOS_DA_GALERIA[evento.acao]
    trechos = _detalhe_da_galeria(evento.acao, evento.depois or {})
    return Texto(f"{resumo} {placa}" if placa else resumo, " · ".join(t for t in trechos if t))


# --- Cadastrar e editar o veículo (VEI-01, T-464) ---

RESUMOS_DO_CADASTRO = {
    "veiculo.cadastrar": "Cadastrou o veículo",
    "veiculo.editar": "Editou o veículo",
    "veiculo.excluir": "Excluiu o veículo",  # VEI-22 (T-515)
}


def cadastro_do_veiculo(evento: Any, apoio: dict[str, Any]) -> Texto:
    """ "Cadastrou o veículo PNB-7C04", "Editou o veículo PNB-7C04", com a placa do código; nos
    eventos de antes da T-464 (sem código), a placa atual do veículo, como nas fotos."""
    placa = _placa(evento, apoio)
    resumo = RESUMOS_DO_CADASTRO[evento.acao]
    return Texto(f"{resumo} {placa}" if placa else resumo, evento.motivo or "")


# --- Veículo vendido (VEN-11, T-420) ---


def vendido(evento: Any, apoio: dict[str, Any]) -> Texto:
    """ "Vendeu o veículo SAK-1D39", com o motivo ("Quitação da LOC-2877"); a placa como nas
    fotos (o código ou, sem ele, a placa atual)."""
    placa = _placa(evento, apoio)
    resumo = "Vendeu o veículo"
    return Texto(f"{resumo} {placa}" if placa else resumo, evento.motivo or "")


# --- Preços por veículo (VEI-17, ADR 0041) ---

RESUMOS_DOS_PRECOS = {
    "veiculo.precos_salvar": "Mudou os preços do veículo",
    "veiculo.precos_agendado_vigente": "Preço agendado passou a valer no veículo",
}
ROTULOS_DOS_CAMPOS = {
    "valor_centavos": "valor",
    "caucao_centavos": "caução",
    "ligado": "ligado",
    "valor_agendado_centavos": "valor agendado",
    "agendado_para": "agendado para",
    "valor_venda_centavos": "valor de venda",
    "juros_mes_pct": "juros ao mês",
    "parcela_moto_centavos": "parcela da moto",
    "dia_atraso_centavos": "dia de atraso",
    "multa_minima_centavos": "multa mínima",
}


def _valor_do_preco(campo: str, valor: Any) -> str:
    if valor is None:
        return "—"
    if isinstance(valor, bool):
        return "sim" if valor else "não"
    if campo.endswith("_centavos") and isinstance(valor, int):
        return formatar_reais(valor)
    if campo.endswith("_pct"):
        return f"{str(valor).replace('.', ',')}%"
    return str(valor)


def precos_do_veiculo(evento: Any, apoio: dict[str, Any]) -> Texto:
    """ "Mudou os preços do veículo TBC-5H21", "Semanal · valor R$ 299,40 → R$ 329,00"; até três
    mudanças, as outras como "e mais N"."""
    placa = _placa(evento, apoio)
    resumo = RESUMOS_DOS_PRECOS[evento.acao]
    mudancas = (evento.depois or {}).get("mudancas") or []
    trechos = []
    for mudanca in mudancas[:3]:
        campo = str(mudanca.get("campo", ""))
        rotulo = ROTULOS_DOS_CAMPOS.get(campo, campo.replace("_", " "))
        de = _valor_do_preco(campo, mudanca.get("de"))
        para = _valor_do_preco(campo, mudanca.get("para"))
        alvo = mudanca.get("alvo_nome") or ""
        trechos.append(" · ".join(t for t in (alvo, f"{rotulo} {de} → {para}") if t))
    if len(mudancas) > 3:
        trechos.append(f"e mais {len(mudancas) - 3}")
    return Texto(f"{resumo} {placa}" if placa else resumo, "; ".join(trechos))


# --- Status do veículo (AUD-01; D4 da QA na T-543) ---

# A ação do status (`veiculo.<status>` e as da venda) → (texto, ligação com a origem). Sem a
# origem no evento (os de antes da T-543), só o texto: "Veículo SAK-1D39 reservado".
RESUMOS_DO_STATUS = {
    "veiculo.reservado": ("reservado", "para a"),
    "veiculo.alugado": ("alugado", "na"),
    "veiculo.disponivel": ("disponível", ""),
    "veiculo.em_manutencao": ("em manutenção", ""),
    "veiculo.indisponivel": ("indisponível", ""),
    "veiculo.sem_preco": ("indisponível sem preço", ""),
    "veiculo.baixado": ("baixado", ""),
    "veiculo.em_movimentacao": ("em movimentação", ""),
    "veiculo.reservar_para_venda": ("reservado", "para a"),
    "veiculo.soltar_da_venda": ("liberado", "da"),
}
# A reserva e a volta da venda, com as frases do D4 (#947): "Reservou o veículo RTA-2C55 para a
# VEN-0177", "Liberou o veículo RTA-2C55 da VEN-0177".
VERBOS_DA_VENDA = {
    "veiculo.reservar_para_venda": ("Reservou", "para uma venda"),
    "veiculo.soltar_da_venda": ("Liberou", "da venda"),
}


def status_do_veiculo(evento: Any, apoio: dict[str, Any]) -> Texto:
    """ "Veículo RTA-2C55 reservado para a VEN-0177", "Veículo SAK-1D39 alugado na LOC-2871";
    o motivo no detalhe ("Manutenção preventiva")."""
    texto, ligacao = RESUMOS_DO_STATUS[evento.acao]
    placa = _placa(evento, apoio)
    origem = str((evento.depois or {}).get("origem_codigo") or "")
    if evento.acao in VERBOS_DA_VENDA:
        verbo, sem_origem = VERBOS_DA_VENDA[evento.acao]
        veiculo = f"o veículo {placa}" if placa else "o veículo"
        fim = f"{ligacao} {origem}" if origem else sem_origem
        return Texto(f"{verbo} {veiculo} {fim}")
    resumo = f"Veículo {placa} {texto}" if placa else f"Veículo {texto}"
    if origem and ligacao:
        resumo += f" {ligacao} {origem}"
    detalhe = evento.motivo or ""
    if origem and ligacao and origem in detalhe:  # "Reservado na VEN-0177": já está no resumo
        detalhe = ""
    elif origem and not ligacao and origem not in detalhe:
        detalhe = " · ".join(p for p in (detalhe, origem) if p)
    return Texto(resumo, detalhe)
