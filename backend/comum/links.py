"""O link de um aviso do sino é sempre um caminho interno (AUT-22, PLT-23).

Vale para o sino da locadora (`notificacoes`) e para o do painel da plataforma (`plataforma`),
que não se importam um ao outro (ADR 0011): a regra mora aqui.
"""

import re
from urllib.parse import urlsplit

# M1 da Segurança no #868, a mesma regra do `linkSeguro` do frontend (S1 do #864): o navegador
# tira tab, nova linha e retorno e trata a contrabarra como "/", então "/<tab>/mal.com" e
# "/\mal.com" viram "//mal.com". Caractere de controle (com o DEL), espaço e contrabarra: fora.
PROIBIDOS_NO_LINK = re.compile(r"[\x00-\x20\x7f\\]")


def link_interno(link: str) -> str:
    """O `link` é sempre um caminho interno: começa com `/` (nunca `//`), sem caractere de
    controle, espaço nem contrabarra, e sem esquema nem host. Qualquer outro vira vazio, na
    gravação e na leitura, e a tela não segue link de fora."""
    if not link.startswith("/") or link.startswith("//") or PROIBIDOS_NO_LINK.search(link):
        return ""
    partes = urlsplit(link)
    if partes.scheme or partes.netloc:
        return ""
    return link
