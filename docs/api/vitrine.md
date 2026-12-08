# API pública da vitrine (T-483)

ADR 0045. Regras `VEN-24` a `VEN-28`. Host da empresa (`<subdomínio>.<DOMINIO_BASE>`), base `/api/publico/vitrine/`, sem login (`authentication_classes = []`), recurso de plano `vitrine` declarado e conferido dentro de `vitrine_aberta()`, não pelo `ModuloDoPlanoOu404` (ADR 0045, item 3). Todas as respostas com `Cache-Control: no-store`. Quem chama os `GET` é o servidor do Next (ADR 0045, item 2); o `POST` de contato sai do navegador.

Valores de exemplo: seed Moto Rápida, caso "Site da vitrine em 07 out", no Completo.

## A "não encontrada" (todas as rotas)

Qualquer caso que não abre (código que não existe, formato inválido, inclusive com caractere fora do alfabeto como o NUL, veículo fora do site, fora de `a_venda`, vitrine fora do ar, sem o Completo, empresa que não opera, foto inexistente ou sem variante):

```
404
{"codigo": "nao_encontrada", "aberta": true}
```

`aberta` diz só se `/vitrine` abre. Mesmo corpo, mesmos cabeçalhos, mesmas consultas (ADR 0045, item 4). Código fora do alfabeto dos códigos públicos (`[a-z0-9]`, até 20) é trocado por um valor que nunca existe e segue as mesmas consultas (segurança, S2 de 01 dez 2026). A empresa `cancelada` recebe o 403 `empresa_cancelada` do middleware, como em qualquer rota; o Next mostra a "não encontrada" sem logo.

## Blocos comuns

`empresa` (em toda resposta 200):

```json
{
  "nome_exibicao": "Moto Rápida",
  "logo_url": "https://motorapida.giro.ceo/api/marca/logo/",
  "cor_marca": "<cor de Administração › Marca>",
  "rodape": "Moto Rápida Locações Ltda · CNPJ 12.345.678/0001-95"
}
```

`contato` (a filial exibida; inativa, a matriz):

```json
{
  "titulo": "Venha ver de perto",
  "filial": "Filial Centro",
  "endereco": "<endereço da Filial Centro no seed>",
  "horario": "<horário da Filial Centro no seed, FIL-01>",
  "telefone": "(85) 3212-3344"
}
```

(endereço, horário e telefone vêm do cadastro da filial, `FIL-01`; sem telefone na filial, o WhatsApp da vitrine. O `(85) 99999-0000` do seed é só o WhatsApp da vitrine, `VEN-22`.)

`whatsapp` (link pronto, `VEN-26`): `{"rotulo": "Falar no WhatsApp", "link": "https://wa.me/5585999990000?text=..."}`. A mensagem já vem codificada; a página não monta link.

`veiculo` (lista fechada; o teste confere o conjunto exato de chaves):

```json
{
  "codigo": "k7q2mx4p",
  "caminho": "/vitrine/honda-biz-125-2023-k7q2mx4p",
  "titulo": "Honda Biz 125",
  "tipo": "moto",
  "ano_modelo": 2023,
  "anos": "2023/2023",
  "km": "9.120 km",
  "cor": "branca",
  "combustivel": "flex",
  "linha_de_dados": "2023 · 9.120 km · branca",
  "placa_final": "Placa final …1A07",
  "revisoes": "4 revisões registradas",
  "preco": "R$ 12.900,00",
  "destaque": false,
  "rotulo_quero": "Quero esta moto",
  "capa": {
    "cartao": "/api/publico/vitrine/veiculos/k7q2mx4p/fotos/1/cartao/",
    "grande": "/api/publico/vitrine/veiculos/k7q2mx4p/fotos/1/grande/"
  },
  "whatsapp": {"rotulo": "Falar no WhatsApp", "link": "https://wa.me/5585999990000?text=Ol%C3%A1%2C%20vi%20no%20site..."}
}
```

- `km` e `revisoes` são `null` com "Mostrar km e revisões" desligado; `revisoes` é `null` sem nenhuma OS concluída; `combustivel` é `null` sem o campo.
- Nunca: `id`, placa inteira, chassi, Renavam, compra, custo, despesas, margem, FIPE, dias em estoque, filial do veículo, código sequencial, dado de cliente ou de locação.

`metadados` (para `generateMetadata`; textos puros, a página escapa): `{"titulo", "descricao", "og_titulo", "og_descricao", "og_imagem" (nulo ou a URL absoluta da capa `cartao`), "canonico" (nulo ou a URL absoluta), "indexar": bool}`.

`formulario` (vitrine e veículo):

```json
{
  "marca": "<TimestampSigner, salt vitrine-contato:<schema>>",
  "veiculos": [
    {"codigo": "k7q2mx4p", "rotulo": "Honda Biz 125 2023 · …1A07"},
    {"codigo": "r3t8wd2n", "rotulo": "Honda CG 160 Fan 2023 · …2B18"}
  ],
  "escolhido": null,
  "autorizacao": "Autorizo a Moto Rápida a usar meu nome e WhatsApp para falar comigo sobre este veículo.",
  "aviso": "Seus dados ficam só com a Moto Rápida, para este atendimento. Para pedir a correção ou a exclusão, fale com a loja pelo telefone (85) 3212-3344.",
  "botao": "Quero ser chamado"
}
```

Na página do veículo, `escolhido` é o código dele. O "Quero esta moto" do destaque leva a `/vitrine?veiculo=<código>#contato`; a página passa o código ao formulário só se ele estiver em `veiculos`.

## `GET /cabecalho/`

200 `{"aberta": true, "empresa": {...}}`. Sempre 200 para empresa que não está cancelada (com `aberta: false` fechada). Com a vitrine fechada, `empresa.rodape` vem `null` (só o nome de exibição, o logo e a cor, como `/api/marca/`): a razão social e o CNPJ só saem com o site no ar (segurança, S5 de 01 dez 2026). Limite próprio, `vitrine_cabecalho_ip` (120 por minuto por IP), fora do `vitrine_pagina_ip`: o Next pede o cabeçalho a mais em toda visita, para a "não encontrada".

## `GET /`

```json
{
  "empresa": {...},
  "whatsapp": {...},
  "destaque": {
    "etiqueta": "Seminovas revisadas da nossa frota",
    "titulo": "Moto revisada, com histórico de cada quilômetro",
    "texto_apoio": "Todas passaram pela nossa oficina e têm manutenções registradas.",
    "contagem": "2 motos à venda",
    "veiculo": { "...veiculo, destaque: true..." }
  },
  "lista": {
    "titulo": "Motos à venda",
    "filtros": null,
    "veiculos": [ { "...PVE-1A07..." }, { "...PVF-2B18, destaque: true..." } ],
    "contagem": "2 de 2 motos",
    "vazia": null
  },
  "contato": {...},
  "formulario": {...},
  "metadados": {...}
}
```

- `destaque.etiqueta` e `texto_apoio` vazios vêm `null` (a linha não aparece); `destaque.veiculo` é `null` sem destaque.
- `lista.filtros` só com os dois tipos no site: `[{"valor": "todos", "rotulo": "Todos", "contagem": "3 de 3 veículos"}, {"valor": "moto", "rotulo": "Motos", "contagem": "2 de 3 veículos"}, {"valor": "carro", "rotulo": "Carros", "contagem": "1 de 3 veículos"}]`. A página filtra a lista que veio pelo `tipo` e mostra a `contagem` da opção.
- Sem veículo no site: `lista.veiculos = []`, `lista.vazia = {"texto": "Nenhum veículo à venda agora. Fale com a gente pelo WhatsApp.", "whatsapp": {...}}`.
- Ordem: `VEI-18`, o mais parado primeiro.

## `GET /veiculos/{codigo}/`

`codigo`: só o código (o Next separa o `slug` no último hífen). 200:

```json
{
  "empresa": {...},
  "veiculo": { "...veiculo...", "fotos": [ {"grande": ".../fotos/1/grande/", "cartao": ".../fotos/1/cartao/"}, {"grande": ".../fotos/2/grande/", "cartao": ".../fotos/2/cartao/"} ] },
  "contato": {...},
  "formulario": {...},
  "whatsapp": {...},
  "metadados": {"titulo": "Honda Biz 125 2023 · Moto Rápida", "og_titulo": "Honda Biz 125 2023 · R$ 12.900,00", "og_imagem": "https://motorapida.giro.ceo/api/publico/vitrine/veiculos/k7q2mx4p/fotos/1/cartao/", "canonico": "https://motorapida.giro.ceo/vitrine/honda-biz-125-2023-k7q2mx4p", "indexar": true, "...": "..."}
}
```

Com o `slug` diferente de `veiculo.caminho`, a página responde 308 para o `caminho`. Fotos: capa primeiro, depois a ordem da galeria; só as que já têm variante.

## `GET /selecoes/{codigo}/`

200:

```json
{
  "empresa": {...},
  "titulo": "Veículos escolhidos para você",
  "contagem": "Moto Rápida · 2 motos",
  "whatsapp": {...},
  "veiculos": [ {...}, {...} ],
  "vazia": null,
  "contato": {...},
  "metadados": {"titulo": "Veículos escolhidos para você · Moto Rápida", "og_imagem": null, "indexar": false, "...": "..."}
}
```

Só os escolhidos que continuam `a_venda` e no site, na ordem da seleção. Sem nenhum: `veiculos: []`, `contagem: null`, `vazia: {"texto": "Estes veículos não estão mais à venda.", "botao": "Ver veículos à venda", "caminho": "/vitrine"}`.

`contagem` (`VEN-25`, "Página da seleção", ponto T-483 qa · 1, opção C): o nome de exibição e a contagem dos que aparecem, como a do destaque: "Moto Rápida · 2 motos"; com 1, "Moto Rápida · 1 moto"; com motos e carros, "Moto Rápida · 3 veículos". Texto pronto; a página não conta. `contato`: o mesmo objeto da vitrine (bloco "Venha ver de perto" da filial exibida; `null` só sem filial). A seleção **não** tem `formulario`: quem abre recebeu o link de um vendedor (`VEN-21`). Lista fechada de chaves: `empresa`, `titulo`, `contagem`, `whatsapp`, `veiculos`, `vazia`, `contato`, `metadados`. Seleção que não existe: a "não encontrada".

## `GET /veiculos/{codigo}/fotos/{posicao}/{tamanho}/`

`posicao` ≥ 1 (1 = capa); `tamanho` `cartao` (640 px) ou `grande` (1600 px). 302 para a URL assinada de 120 s da variante, `Cache-Control: no-store`. Caso que não abre: a "não encontrada". Limite `vitrine_foto_ip`.

## `POST /contatos/`

```json
{"nome": "Carla Souza", "whatsapp": "85988881234", "veiculo": "k7q2mx4p", "autorizo": true, "marca": "<do formulario>", "site": ""}
```

| Resposta | Quando |
| --- | --- |
| 201 `{"mensagem": "Recebemos seu contato. A Moto Rápida vai chamar você no WhatsApp."}` | criou a venda; também no repetido e no robô (isca, menos de 3 s, nonce repetido), com o mesmo corpo |
| 400 `{"codigo": "validacao", "campos": {...}}` | `nome`: "Digite seu nome." (também acima de 80, com caractere de controle, de formato ou separador de linha, categorias Unicode `Cc`, `Cf`, `Zl` e `Zp`, e com algo além de letras de qualquer alfabeto, com ou sem acento, espaço, apóstrofo, hífen e ponto; o ponto só fecha uma abreviação, seguido de espaço ou no fim, como em "J. Pereira", e "www.exemplo.com" é recusado; `VEN-27`, ponto T-483 seg · 5; o nome vai em NFC, com os espaços repetidos juntados); `whatsapp`: "Digite o WhatsApp com DDD, só números."; `veiculo`: "Escolha o veículo."; `autorizo`: "Marque a autorização para enviarmos seu contato."; `marca`: "A página ficou aberta muito tempo. Atualize e envie de novo." |
| 409 `{"codigo": "VEN-27", "mensagem": "Este veículo não está mais à venda. Escolha outro ou fale pelo WhatsApp."}` | o veículo saiu do site ou de `a_venda` |
| 429 `{"codigo": "muitas_requisicoes", "mensagem": "Recebemos muitos contatos deste aparelho agora. Tente de novo mais tarde ou fale pelo WhatsApp."}` | limites por IP (5/h, 20/dia), por número (3/dia, chave em hash) ou por empresa (100/h, só envios que passaram no anti-robô) |
| 404 | vitrine fechada (a "não encontrada") |

Nada é gravado em 400, 409, 429, 404, repetido ou robô. Todo 201 (verdadeiro, repetido e robô) sai depois do mesmo piso de tempo desde o início do pedido (`GIRO_VITRINE_PISO_DO_CONTATO_MS`, 300 ms), para o tempo não contar qual dos casos foi (segurança, S4 de 01 dez 2026). O 201 de verdade cria a venda `interessado` (`contato_site_em`, `nome_no_site`, sem vendedor), o evento `venda.criar_pelo_site` com o texto da autorização e avisa no sino com "Novo contato pelo site: Honda Biz 125 (PVE-1A07).", sem o nome nem o WhatsApp do visitante (`VEN-28`, ponto T-483 seg · 3; ADR 0045, itens 9 a 11).

## Rotas internas novas (com login, `docs/api/vendas.md`)

- `POST /api/vendas/{id}/assumir/` (administrador, gerente, vendedor; escopo de filial): 200 com a venda; 409 `VEN-28` "Esta venda já foi assumida por Bruna Alves."; suporte 403 `PLT-07`.
- Venda no detalhe e na lista ganha `origem_site: {"texto": "Contato pelo site em 07 out, 10:15"} | null`, `nome_no_site: "Carla S." | null` (só quando diferente do cadastro) e `acoes.assumir: {permitido, motivo}`.
- `POST /api/vendas/{id}/perder/`: na venda do site sem vendedor, o vendedor recebe 403 `VEN-28` "Assuma a venda antes de marcar como perdida." (ponto T-483 seg · 4).
- `POST /api/vendas/{id}/apagar-dados-interessado/` (administrador) e `acoes.apagar_dados_interessado: {permitido, motivo, janela}` (pontos T-483 seg · 1 e 2), em `docs/api/vendas.md`.
- `PATCH /api/vendas/{id}/vendedor/` (gerente e administrador) só se a troca de vendedor ainda não existir.
