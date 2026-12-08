"""Galeria dos veículos à venda e a vitrine da Moto Rápida (T-418; caso "Veículos à venda em 07 out"
de `docs/regras/dados-de-teste.md`, `VEN-20` a `VEN-23`, `VEI-10`).

- Galeria (fotos fictícias, geradas na hora): PVE-1A07 com frente (capa) e lateral; PVF-2B18 com
  lateral (capa). PVG-3C29 e os outros 9 à venda ficam sem galeria.
- Vitrine gravada: publicada, com os textos, o WhatsApp (85) 99999-0000 e a Filial Centro; "No
  site" no PVE-1A07 e no PVF-2B18, destaque no PVF-2B18. O seed está no Profissional: a vitrine
  fica guardada e só aparece no Completo (`VEN-23`).
- Site (T-483, caso "Site da vitrine em 07 out"): códigos públicos `k7q2mx4p` (PVE-1A07) e
  `r3t8wd2n` (PVF-2B18); a cor e o combustível vêm do estoque (`seed.estoque`).

Tudo pelos serviços, como a Mariana, em 06 out. Idempotente: cada parte só roda uma vez. O relógio
volta ao ponto em que estava.
"""

from apps.filiais.models import Filial
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import FotoVeiculo, Veiculo
from apps.vendas import vitrine
from apps.vendas.models import TAMANHO_CODIGO_VEICULO, ConfiguracaoVitrine, VeiculoNaVitrine
from comum.documentos import placa_com_hifen

from .ator import administradora, como
from .fotos import imagem_ficticia
from .relogio import FUSO, RelogioDoSeed

# placa → fotos na ordem de envio; a primeira vira a capa (VEI-10).
GALERIAS = {"PVE1A07": ("Frente", "Lateral"), "PVF2B18": ("Lateral",)}
NO_SITE = ("PVE1A07", "PVF2B18")
# Caso "Site da vitrine em 07 out" (T-483): os códigos públicos fixos e os dados do site.
CODIGOS = {"PVE1A07": "k7q2mx4p", "PVF2B18": "r3t8wd2n"}
DADOS_DO_SITE = {
    "PVE1A07": {"cor": "branca", "combustivel": "flex"},
    "PVF2B18": {"cor": "vermelha"},
}
DESTAQUE = "PVF2B18"
CONFIGURACAO = {
    "etiqueta": "Seminovas revisadas da nossa frota",
    "titulo": "Moto revisada, com histórico de cada quilômetro",
    "texto_apoio": "Todas passaram pela nossa oficina e têm manutenções registradas.",
    "mostrar_km_revisoes": True,
    "whatsapp": "85999990000",
}


def _galerias(relogio: RelogioDoSeed) -> bool:
    criou = False
    for placa, rotulos in GALERIAS.items():
        veiculo = Veiculo.objects.filter(placa=placa).first()
        if veiculo is None or FotoVeiculo.objects.filter(veiculo=veiculo).exists():
            continue
        criou = True
        for minuto, rotulo in enumerate(rotulos):
            relogio.em(f"2026-10-06 09:0{minuto}")
            nome = f"{rotulo.lower()}.jpg"
            arquivo = imagem_ficticia(rotulo, nome, placa_com_hifen(placa))
            veiculos_services.enviar_foto(veiculo, arquivo)
    return criou


def _vitrine(centro: Filial, relogio: RelogioDoSeed) -> bool:
    if ConfiguracaoVitrine.objects.exists() or VeiculoNaVitrine.objects.exists():
        return False
    relogio.em("2026-10-06 10:00")
    vitrine.configurar({**CONFIGURACAO, "filial_exibida": centro.pk})
    vitrine.publicar(True)
    for placa in NO_SITE:
        veiculo = Veiculo.objects.filter(placa=placa, status="a_venda").first()
        if veiculo is not None:
            vitrine.ligar_no_site(veiculo, True)
    destaque = Veiculo.objects.filter(placa=DESTAQUE, status="a_venda").first()
    if destaque is not None:
        vitrine.destacar(destaque)
    return True


def _site() -> bool:
    """Caso "Site da vitrine em 07 out" (T-483): os códigos públicos `k7q2mx4p` e `r3t8wd2n` e
    a cor e o combustível do site. Num banco antigo, alinha o que mudou; senão, nada. As 4 ordens
    de serviço do PVE-1A07 entram com o modelo da manutenção (o app ainda não tem ordens)."""
    mudou = False
    for placa, dados in DADOS_DO_SITE.items():
        veiculo = Veiculo.objects.filter(placa=placa).first()
        if veiculo is None:
            continue
        diferentes = {c: v for c, v in dados.items() if getattr(veiculo, c) != v}
        if diferentes:
            # Dado fictício do seed, sem regra de status: direto na linha, só no banco antigo.
            Veiculo.objects.filter(pk=veiculo.pk).update(**diferentes)
            mudou = True
    for placa, codigo in CODIGOS.items():
        linha = VeiculoNaVitrine.objects.filter(veiculo__placa=placa).first()
        if linha is None or linha.codigo == codigo:
            continue
        outro = vitrine.novo_codigo(
            TAMANHO_CODIGO_VEICULO, lambda c: VeiculoNaVitrine.objects.filter(codigo=c).exists()
        )
        VeiculoNaVitrine.objects.filter(codigo=codigo).exclude(pk=linha.pk).update(codigo=outro)
        VeiculoNaVitrine.objects.filter(pk=linha.pk).update(codigo=codigo)
        mudou = True
    return mudou


def garantir_vitrine(centro: Filial, relogio: RelogioDoSeed) -> bool:
    """As galerias e a vitrine do caso. Devolve se criou algo."""
    antes = relogio.agora
    try:
        with como(administradora()):
            galerias = _galerias(relogio)
            gravou = _vitrine(centro, relogio)
            site = _site()
    finally:
        relogio.em(antes.astimezone(FUSO).replace(tzinfo=None).isoformat(sep=" "))
    return galerias or gravou or site
