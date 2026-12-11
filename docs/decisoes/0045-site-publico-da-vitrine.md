# Site público da vitrine: páginas, API pública, fotos e contato

**Status:** proposta · 01 dez 2026 · T-483 (regras: `VEN-24`, `VEN-25`, `VEN-26`, `VEN-27`, `VEN-28`, `VEN-21`, `VEN-22`, `VEN-23`, `VEN-14`, `VEI-10`, `PLT-11`, `PLT-12`, `AUD-01`, `AUD-06`; critérios `CA-483-01` a `CA-483-27`; 11 pontos T-483 no padrão A; seis casos de fora das regras combinados com o Produto em 01 dez 2026, item 13; números de limite e anti-robô combinados com a Segurança em 01 dez 2026) · detalha a 0044 (fronteira, item 11), a 0036 (fotos), a 0013 e a 0018 (mesma origem e proxy) e a 0024 (módulos por plano) · contrato em `docs/api/vitrine.md`

## Contexto

A ADR 0044 deixou prontos os dados da vitrine (`ConfiguracaoVitrine`, `VeiculoNaVitrine` com o código público, `SelecaoVitrine`, o recurso de plano `vitrine`) e os endereços que o vendedor já copia (`/vitrine/<prefixo>-<código>` e `/vitrine/selecao/<código>`, montados por `vendas.vitrine.link_do_veiculo` e `link_da_selecao`). Até aqui esses endereços abrem a "não encontrada" do Next.

A T-483 abre o site para o visitante sem login, no subdomínio da empresa: a vitrine (destaque, lista, contato), a página do veículo, a página da seleção, o botão de WhatsApp e o formulário de contato, que cria o interessado em Vendas e avisa a equipe. A revisão da segurança da T-418 (`docs/seguranca/2026-12-01-t418-vitrine.md`, "Para a T-483") listou nove pontos para abrir `/vitrine`.

É caro de desfazer porque é a primeira página do Giro feita para buscadores e para a prévia de link do WhatsApp, a primeira rota que grava dado pessoal vindo de quem não tem conta, e porque cria variantes de foto que passam a existir para toda a galeria.

O que já existe e se reaproveita:

- Mesma origem (ADR 0013, 0018): o nginx manda `/api/` direto ao Django e o resto ao Next, sobrescrevendo `Host`, `X-Forwarded-Host`, `X-Forwarded-For` e `X-Real-IP` com o que viu (`infra/proxy/snippets/giro-locais.conf.template`). O Django resolve a empresa pelo host (`EmpresaProntaMiddleware`, `USE_X_FORWARDED_HOST` em `prod.py`); o IP do cliente sai de `comum.rede.ip_do_cliente`.
- Rotas públicas sem login no host da empresa: o recibo e a proposta (`authentication_classes = []`, `AllowAny`, `ModuloDoPlanoOu404`, limites por IP e por token em `comum/limites.py`).
- `notificacoes.avisar` (sino e, quando pedido, e-mail), `comum.eventos` (assinantes síncronos na transação de quem publica), auditoria com ator Sistema que já leva o IP e o aparelho do pedido sem login (`ator_da_requisicao`).
- `VEN-14` no código: a venda `interessado` aceita só nome e celular, sem cadastro de cliente (`Venda.interessado_nome`, `interessado_celular`).

## Decisão

### 1. Quem serve: o Next, renderizado no servidor, lendo uma API pública do Django

As páginas ficam no Next, num grupo de rotas novo `src/app/(vitrine)/vitrine/`:

| Endereço | Arquivo | O quê |
| --- | --- | --- |
| `/vitrine` | `page.tsx` | destaque, lista com filtro, "Venha ver de perto", contato |
| `/vitrine/[slug]` | `[slug]/page.tsx` | página do veículo; `slug` = `<prefixo>-<código>` |
| `/vitrine/selecao/[codigo]` | `selecao/[codigo]/page.tsx` | página da seleção |
| `/vitrine/sitemap.xml` | `sitemap.xml/route.ts` | item 7 |
| `/robots.txt` | `src/app/robots.ts` | item 7 |

- **Renderização no servidor, sempre dinâmica** (`export const dynamic = "force-dynamic"`, `fetch` com `cache: "no-store"`). O título, a descrição e o Open Graph precisam estar no HTML que chega: o robô do WhatsApp e o dos buscadores não rodam JavaScript (`VEN-24` "Buscadores", `VEN-25` "Texto para compartilhamento").
- **A página só mostra o que a API manda** (ADR 0005): textos prontos ("2 motos à venda", "8 de 12 veículos", "Quero esta moto", "4 revisões registradas", a mensagem do WhatsApp com o link, o preço formatado). O Next não conta, não pluraliza tipo de veículo e não monta link do WhatsApp.
- **O formulário** é um componente de cliente dentro dessas páginas, que recebe do servidor a lista de veículos e a marca anti-robô (item 9) e faz o `POST` direto do navegador para `/api/publico/vitrine/contatos/` (o nginx manda ao Django, com o IP verdadeiro).
- **Marca e cor:** o cabeçalho e o rodapé usam o que a API pública devolve em `empresa` (nome de exibição, logo, cor, razão social, CNPJ), aplicados pelos tokens do white label (ADR 0004). A marca Giro aparece só no rodapé, "Tecnologia Giro", por SVG.

### 2. Resolução da empresa pelo host e isolamento

- O navegador pede `https://motorapida.giro.ceo/vitrine`; o nginx (bloco `*.${DOMINIO_BASE}`) manda ao Next com `Host` e `X-Forwarded-For` sobrescritos.
- O Next confere o host antes de qualquer coisa: precisa ser `<subdomínio>.<DOMINIO_BASE>` e não pode ser um host da landing nem o da plataforma (`mostraLanding`, `SUBDOMINIO_PLATAFORMA`). Fora disso, `notFound()` sem chamar a API.
- **Chamada do servidor do Next ao Django:** um módulo só, `src/lib/vitrine/servidor.ts`, faz `fetch(API_URL_INTERNA + "/api/publico/vitrine/...")` com `X-Forwarded-Host: <host do pedido>` e `X-Forwarded-For: <o X-Forwarded-For que o nginx gravou>`, e `X-Forwarded-Proto: https` fixo (valor nosso, não do visitante: sem ele o Django de produção, com `SECURE_SSL_REDIRECT`, responde 301; T-540), e nenhum outro cabeçalho do visitante (nem cookie, nem `Authorization`). O nginx grava um IP só, então o Django acha o cliente em `xff[-1]` com `GIRO_PROXIES_CONFIAVEIS=1`, porque o contêiner do Next está numa rede de `GIRO_REDES_PROXY` (o DevOps confere em homologação e produção). No desenvolvimento, sem nginx, o cabeçalho vem do navegador; vale só lá.
- O Django resolve a empresa pelo host, como em toda rota, e procura o código **só no schema dela**. O código do veículo (8 caracteres) e o da seleção (12) são únicos por schema; um código de outra empresa não existe neste schema e cai na "não encontrada" (`CA-483-26`).
- Nada fica guardado entre pedidos no Next nem na API (item 6), então não há cache que possa servir a página de um host em outro.
- O formulário grava só no schema do host (o `POST` é resolvido pelo mesmo middleware).

### 3. Quando abre: `vendas.selectors.vitrine_aberta()`

Uma função só, usada pelas rotas públicas, pelo mostruário (faixa) e pelo formulário:

```
vitrine_aberta() = tem_recurso("vitrine")
                   and empresa.status in STATUS_OPERANDO   # em_teste, ativa, inadimplente (ponto T-483 · 1)
                   and configuracao.publicada
```

- **O plano é conferido aqui, não na permissão.** As rotas públicas não barram pelo `ModuloDoPlanoOu404`: ele levantaria `Http404` antes do resolvedor (item 4), com o corpo padrão do Django e menos consultas, e a empresa sem o recurso seria distinguível da que tem. O `tem_recurso("vitrine")` fica dentro de `vitrine_aberta()`, e o plano fechado responde o mesmo 404 do item 4, com `aberta: false`. O `recurso_do_plano = vitrine` segue declarado nas views, para o `test_plt_12_rotas_por_recurso`. (Backend no #731, confirmado pela Segurança em `docs/seguranca/2026-12-01-t483-vitrine-publica.md`.)
- Lê a configuração sem criar a linha (como a leitura sem o Completo da 0044, item 7): sem linha, fechada.
- A empresa `cancelada` nem chega à view (`EmpresaCanceladaMiddleware` responde 403 a tudo); o Next trata qualquer resposta que não seja 200 nem o 404 da vitrine como "fechada" (item 4). A `/entrar` já conta a quem abre que a assinatura foi cancelada, então isso não cria oráculo novo.
- **O estado efetivo da 0044 (item 3) passa a incluir o status da empresa** na faixa do mostruário: com a empresa suspensa, a faixa diz "Vitrine fora do ar". É a mesma regra (`VEN-24`, "Quando abre") vista de dentro.

### 4. Uma "não encontrada" só (`VEN-24`, segurança pontos 2 e 3)

- **Resolver só pelo código.** O Next separa o `slug` no último hífen; o Django recebe só o código. O prefixo nunca é consultado. Com o código achado e o prefixo diferente do atual, a página responde **308** para o `caminho` canônico que a API devolve (`CA-483-03`). Formato inválido vai à API como qualquer outro e volta "não encontrada".
- **Um resolvedor no Django**, `vendas.vitrine_publica.resolver_veiculo(codigo)` (e `resolver_selecao`), que faz sempre as mesmas consultas, na mesma ordem, qualquer que seja o resultado: a configuração, o recurso e o status (em memória), e a linha de `VeiculoNaVitrine` pelo código com o veículo junto. Só depois decide. Nenhum ramo sai mais cedo.
- **A resposta da API** em todos os casos que não abrem é `404 {"codigo": "nao_encontrada", "aberta": <bool>}`, com os mesmos cabeçalhos. `aberta` diz só se `/vitrine` abre, que é público.
- **A página do Next** chama `notFound()`. O `not-found.tsx` do grupo `(vitrine)` lê `GET /api/publico/vitrine/cabecalho/` (marca da empresa e `aberta`) e mostra "Não encontramos esta página. O veículo pode ter sido vendido ou saído do site.", com "Ver veículos à venda" só quando `aberta` (leitura do Produto de 01 dez 2026, item 13, caso 4: igual dentro dos casos com a vitrine aberta e igual dentro dos casos com ela fechada). Status 404, `noindex`, `Cache-Control: no-store`. Sem resposta do `cabecalho` (empresa cancelada), a mesma página sem logo.
- Os 404 da página e da API não levam texto que diga o motivo, nem no corpo, nem nos cabeçalhos, nem no tempo.

### 5. API pública só de leitura, sem dado pessoal

Rotas no `urls.py` das empresas (nunca no `urls_publico.py`), sob `/api/publico/vitrine/`, todas com `authentication_classes = []`, `AllowAny`, `recurso_do_plano = vitrine` declarado (o plano é conferido em `vitrine_aberta()`, item 3, não pelo `ModuloDoPlanoOu404`) e o resolvedor do item 4. O contrato completo, com os payloads, está em `docs/api/vitrine.md`.

| Rota | O quê | Limite (item 9) |
| --- | --- | --- |
| `GET /cabecalho/` | marca da empresa e `aberta` (para o "não encontrada" e o cabeçalho) | páginas |
| `GET /` | a vitrine inteira: empresa, destaque, lista, filtro, contato, WhatsApp, formulário, metadados | páginas |
| `GET /veiculos/{codigo}/` | a página do veículo, com `caminho` canônico e as fotos | páginas |
| `GET /selecoes/{codigo}/` | a página da seleção (vazia: `vazia: true` com o texto) | páginas |
| `GET /veiculos/{codigo}/fotos/{posicao}/{tamanho}/` | 302 para a variante (item 8) | fotos |
| `POST /contatos/` | o formulário (item 9) | contato |

- **App dono:** `vendas`, num módulo novo `vendas/vitrine_publica.py` (resolvedor e montagem) e `vendas/api/vitrine_publica.py` (views e serializers). As leituras de outros apps passam pelos `selectors` deles (ADR 0015): a capa e as fotos por `veiculos.selectors`, a filial exibida por `vendas.selectors.filial_exibida()` (0044), a marca por `empresas.selectors`, as revisões por `manutencao.selectors.concluidas_por_veiculo(ids)` (nova; `vendas`, nível 12, já lê `manutencao`, nível 9).
- **Serializers de lista fechada**, próprios, que não herdam nenhum outro. O veículo público tem: `codigo`, `caminho`, `titulo` ("Honda Biz 125"), `ano_modelo`, `anos` ("2023/2023"), `km` (nulo com "Mostrar km e revisões" desligado), `cor`, `combustivel`, `placa_final` ("…1A07", os 4 últimos), `revisoes` (texto ou nulo), `preco` ("R$ 12.900,00"), `tipo`, `destaque`, `linha_de_dados`, `rotulo_quero`, `fotos` (endereços da rota de foto), `whatsapp` (link `wa.me` pronto). **Nunca:** `id`, placa inteira, chassi, Renavam, compra, custo, despesas, margem, FIPE, dias em estoque, filial do veículo, código sequencial, nada de cliente ou locação (`VEN-25`, "Nunca saem"; `CA-483-11`). Um teste por rota confere o conjunto exato de chaves.
- **Revisões** (`VEN-25`): `Count` das `OrdemServico` `concluida` do veículo desde o cadastro dele, sem as canceladas, numa consulta agrupada para todos os veículos da página. Sai só o número, já em texto.
- **Ordem e filtro** (ponto T-483 · 2): a ordem `em_estoque` da `VEI-18`, a mesma do mostruário; o filtro "Todos", "Motos", "Carros" vem na resposta só quando há os dois tipos, e é aplicado na página sobre a lista que já veio (é um filtro de exibição da lista inteira, sem nova chamada nem cálculo: os textos "1 de 3 veículos" de cada opção vêm prontos).
- **Número de consultas fixo**: a vitrine com 100 veículos no site faz o mesmo número de consultas que com 2 (teste com `django_assert_max_num_queries`), e o tempo da API fica abaixo de 300 ms no p95 com 100 veículos. A medida do p95 ficou pendente por decisão do dono e tem que ser feita antes de ligar em produção (Segurança, I3; a página do veículo também cresce com a frota, porque o `formulario` lista os veículos do site).
- **Textos livres** (etiqueta, título, texto de apoio) saem como texto puro; o React escapa no corpo e a API de metadados do Next escapa no `<title>` e nas `meta` (segurança ponto 6, `CA-483-07`). Proibido `dangerouslySetInnerHTML` no grupo `(vitrine)`; um teste de lint confere.

### 6. Cache e invalidação: nenhum

Nada guarda cópia da página ou dos dados, em lugar nenhum:

- HTML do Next e respostas da API pública com `Cache-Control: no-store` (o HTML pelo `next.config.ts`, em `/vitrine/:path*`; a API por um `cache_control` comum nas views públicas). O nginx não faz cache de proxy; se um dia houver CDN na frente (Cloudflare com proxy), o `no-store` a impede de guardar.
- A API não usa o Redis para os dados da vitrine.

Com isso "No site", destaque, configuração, preço, saída de `a_venda`, chave do site e mudança de plano aparecem no próximo acesso sem nenhum gancho de invalidação (`VEN-24`, "Na hora"; segurança ponto 7; `CA-483-04`). Os estáticos do Next (`/_next/static`) seguem com o cache de sempre: não levam dado da empresa.

Cache entra só com ADR nova e se a medição do item 5 falhar. O desenho já previsto: chave por schema com uma "versão da vitrine" incrementada pelos serviços de `vendas.vitrine`, pelo assinante de `veiculos.saiu_da_venda` e por um evento novo de troca de preço em `veiculos`; é por precisar desse evento e de lembrar de cada gancho que não entra agora.

### 7. Buscadores e prévia do link

- **Metadados por página** com `generateMetadata`, que usa a mesma leitura da página (memorizada no pedido com `cache()` do React, uma chamada à API por página):
  - vitrine: título "<nome de exibição> · Veículos à venda", descrição = título do destaque; `og:title` = nome de exibição, `og:description` = título do destaque, sem imagem;
  - veículo: título "Honda Biz 125 2023 · Moto Rápida" (`VEN-25`), `og:title` "Honda Biz 125 2023 · R$ 12.900,00", `og:image` = a capa no tamanho `cartao` (item 8), `<link rel="canonical">` com o `caminho` atual;
  - seleção: "Veículos escolhidos para você · Moto Rápida", sem imagem.
  - Todos os textos vêm prontos da API em `metadados`.
- **Indexação** (`VEN-24`, "Buscadores"): a vitrine e o veículo com `index, follow`; a seleção com `noindex, nofollow` na `meta` e no cabeçalho `X-Robots-Tag` (`next.config.ts`, `/vitrine/selecao/:path*`), segurança ponto 8; a "não encontrada" com `noindex`.
- **`/robots.txt`** (novo, `src/app/robots.ts`, lê o host): no host de uma empresa, `Allow: /vitrine`, `Disallow: /` e `Sitemap: https://<host>/vitrine/sitemap.xml`; no host da landing e da plataforma, `Allow: /` (o comportamento de hoje, sem arquivo). O `robots.txt` é igual com a vitrine aberta ou fechada.
- **Sitemap sim**, simples: `/vitrine/sitemap.xml` lista `/vitrine` e o `caminho` de cada veículo no site, sem `lastmod`, montado de `GET /api/publico/vitrine/` (nenhuma rota nova). Fechada, o mesmo 404 da "não encontrada". Não lista seleções.
- **Sem JSON-LD** nesta tarefa: pede um `<script>` com os textos da locadora dentro, um lugar a mais para errar o escape, para ganho pequeno.

### 8. Fotos públicas: variantes reduzidas, sem metadados, por uma rota que confere a vitrine

A galeria é privada (ADR 0036) e o original não muda ("Baixar" da ficha entrega o guardado). A vitrine usa **variantes derivadas**, que é o "campo à parte" que a 0036 já previa.

- **Modelo:** `veiculos.FotoVeiculo` ganha `variante_cartao` e `variante_grande` (arquivos no armazenamento privado, nulos) e `variantes_em` (momento, nulo). Dono: `veiculos`. Servem também a outras telas depois (a ficha, o PDF da 0044), sem obrigação nesta tarefa.
- **Tamanhos:** `cartao` 640 px no lado maior (cartões, destaque e `og:image`) e `grande` 1600 px (página do veículo). JPEG qualidade 80, progressivo.
- **Recodificação do zero** (`veiculos.fotos.gerar_variantes(foto)`, segurança ajustes 4): `Image.draft` no JPEG, `ImageOps.exif_transpose` antes de tudo, conversão para sRGB, redução, gravação de uma imagem nova só com os pixels: sem EXIF, XMP, IPTC nem perfil de origem (segurança ponto 5, `CA-483-12`). O limite de pixels do Pillow fica como está (`MAX_IMAGE_PIXELS` intocado).
- **Sempre numa tarefa Celery** (`veiculos.tasks.gerar_variantes_da_foto`, por empresa, ADR 0012), nunca na requisição pública. Disparada no `on_commit` do envio e da troca de foto, e no `on_commit` de "No site" e "Destacar" para as fotos do veículo que ainda não têm variante. Um comando `gerar_variantes_das_fotos` (todas as empresas, idempotente) cobre as fotos que já existem; o DevOps roda uma vez em cada ambiente.
- **Rota pública** `GET /api/publico/vitrine/veiculos/{codigo}/fotos/{posicao}/{tamanho}/`:
  - `posicao` é a ordem pública (1 = capa, depois a ordem da galeria), nunca o `pk` da `FotoVeiculo`, que contaria as fotos da empresa (segurança ajuste 4);
  - passa pelo mesmo resolvedor do item 4 a cada pedido: vitrine fechada, veículo fora do site ou fora de `a_venda`, posição inexistente ou variante ainda não gerada dão o 404 único;
  - só entram as fotos ativas da galeria (`VEI-10`), nunca vistoria, avaria ou documento: a rota lê só `veiculos.selectors.fotos_da_galeria(veiculo)`;
  - responde **302** para uma URL assinada de **120 s** da variante (nunca do original), com `Cache-Control: no-store` na própria resposta. `comum.arquivos.url_assinada` ganha o parâmetro de validade (padrão continua 15 min). O objeto da variante é gravado com `Cache-Control: private, max-age=120`.
  - Assim, tirar o veículo do site corta as fotos no próximo pedido; quem já tinha a URL assinada fica com ela por no máximo 2 minutos.
- **Prévia do WhatsApp:** os robôs de prévia seguem o 302. Se o QA vir no `CA-483-16` que a prévia não mostra a capa, a rota passa a entregar os bytes da variante `cartao` direto (dezenas de KB), sem mudar o endereço; fica decidido aqui para não precisar de outra ADR.
- O CSP já aceita a origem do armazenamento em `img-src` (`GIRO_ARQUIVOS_ORIGEM`); nada muda.
- **A última foto do veículo no site** (`VEN-25`, ponto T-483 · 6, `CA-483-25`): `veiculos.services` publica `veiculos.foto_apagada(veiculo_id, restantes)` dentro da transação do apagar; o assinante de `vendas/eventos.py` levanta 409 `VEN-25` "Tire o veículo do site antes de apagar a última foto." quando `restantes == 0` e a linha de `VeiculoNaVitrine` está com `no_site`. A exceção desfaz a transação inteira (`comum.eventos.publicar` roda os assinantes dentro dela). A troca não publica esse evento. `veiculos` continua sem importar `vendas`.

### 9. Formulário de contato: anti-robô, limites e o que se grava

**Rota:** `POST /api/publico/vitrine/contatos/` com `{nome, whatsapp, veiculo (código), autorizo, marca, site}`. Respostas: 201 `{mensagem}`; 400 por campo com os textos da `VEN-27`; 409 `VEN-27` "Este veículo não está mais à venda. Escolha outro ou fale pelo WhatsApp."; 429 com o texto da regra; 404 único com a vitrine fechada.

**Anti-robô sem serviço externo** (sem desafio para a pessoa, `VEN-27`; mesma linha da compra pública, D-430-09):

- **Marca assinada**: o `GET` da vitrine e o do veículo devolvem `formulario.marca`, um `TimestampSigner` com salt `vitrine-contato:<schema>` (a marca de uma locadora não serve em outra) sobre um nonce aleatório. Nada é gravado ao emitir.
- **No envio**: assinatura válida e idade entre 3 s e 24 h; o nonce é gravado só agora, com `SET NX` e validade de 24 h no Redis (uso único).
- **Campo isca** `site`, escondido do visitante (fora da tela e fora da ordem de tabulação, com `autocomplete="off"`), tem que chegar vazio.
- **Isca preenchida, envio em menos de 3 s ou nonce repetido**: resposta de sucesso falsa, com o mesmo corpo, status e tempo da verdadeira (o serviço faz o mesmo trabalho de leitura antes de decidir), e nada é gravado.
- **Marca vencida (mais de 24 h) ou com assinatura inválida**: 400 no campo `marca` com "A página ficou aberta muito tempo. Atualize e envie de novo." (Produto, item 13, caso 5), e nada é gravado.
- Captcha (Turnstile ou outro) é serviço externo e entra só com ADR nova, se os números da produção pedirem.

**Limites** (números combinados com a Segurança; classes em `comum/limites.py`, taxas em `DEFAULT_THROTTLE_RATES`, 429 com "Recebemos muitos contatos deste aparelho agora. Tente de novo mais tarde ou fale pelo WhatsApp."):

| Escopo | Taxa | Chave | O que conta |
| --- | --- | --- | --- |
| `vitrine_pagina_ip` | 120/min | IP (`chave_do_ip`, IPv6 por /64) | os `GET` de página, cabeçalho e sitemap |
| `vitrine_foto_ip` | 600/min | IP | a rota de foto |
| `vitrine_contato_ip_hora` | 5/hour | IP | toda tentativa de contato |
| `vitrine_contato_ip_dia` | 20/day | IP | toda tentativa de contato |
| `vitrine_contato_whatsapp_dia` | 3/day | `sha256(schema + número)`, nunca o número em claro | toda tentativa com aquele número na empresa |
| `vitrine_contato_empresa_hora` | 100/hour | schema | só os envios que passaram no anti-robô (senão um robô de muitos IPs calaria o formulário da locadora) |

- O limite por empresa não é um `throttle` do DRF: o serviço conta depois da verificação anti-robô, com o mesmo 429.
- **Borda no nginx:** zona nova `giro_vitrine` (10 r/s por `$binary_remote_addr`, `burst=60 nodelay`) em `location /vitrine` (ao Next) e `location /api/publico/vitrine/` (ao Django). O `/64` do IPv6 fica com a API.

**Ordem no serviço** (`vendas.vitrine_publica.receber_contato`), numa transação:

1. Limites por IP e por número (DRF, antes da view; toda tentativa conta, também recusa e repetido).
2. Validação dos campos (`VEN-27`: nome até 80, só com os caracteres que a regra admite, que recusa número, símbolo e caractere de controle ou invisível; WhatsApp com DDD e 9 dígitos, a mesma validação do WhatsApp da vitrine; veículo; autorização marcada). Nada gravado no 400.
3. Marca e isca. Robô: sucesso falso.
4. Limite por empresa.
5. Trava da linha do veículo (`veiculos.services.travar`), `vitrine_aberta()`, veículo `a_venda` e `no_site`. Se não: 409 `VEN-27` (a vitrine fechada já parou no 404 da permissão, antes do passo 1).
6. **Repetido** (ponto T-483 · 7): já há venda do veículo em `interessado`, `proposta`, `negociacao` ou `aguardando_aprovacao` com o mesmo celular (no cliente ou em `interessado_celular`), de qualquer origem: responde o sucesso de sempre, sem venda, sem aviso, sem evento. A trava do passo 5 impede dois envios simultâneos de criarem duas vendas.
7. **Cliente** (ponto T-483 · 8; Produto, item 13, casos 1 e 2): o celular igual ao de clientes da empresa usa o mais recente entre `ativo` e `incompleto`; sem nenhum desses, o mais recente entre `bloqueado` e `inativo`; o cadastro não muda. Sem cadastro, a venda nasce **sem cliente**, com o nome e o celular nela (`interessado_nome`, `interessado_celular`), como a `VEN-14` está no código: o cadastro nasce na proposta, que já pede o CPF.
8. **Venda** (`vendas.services.criar_interessado_do_site`): `interessado`, o veículo, a filial do veículo, sem vendedor, sem preço nem proposta, `origem = balcao`, `contato_site_em = agora`, `nome_no_site` = o nome digitado. Auditoria em nome do Sistema (item 10).
9. **Aviso** no `on_commit` (item 11).

**Campos novos em `vendas.Venda`:**

| Campo | Tipo | Observação |
| --- | --- | --- |
| `contato_site_em` | momento, nulo | preenchido só pelo formulário; é o que mostra "Contato pelo site em 07 out, 10:15" e a origem "Site" |
| `nome_no_site` | texto(80), vazio | o nome digitado ("Nome no site: Carla S." quando há cadastro com outro nome); mascarado na auditoria, como `interessado_nome` |

- Índice parcial em `contato_site_em` (não nulo), para a faixa.
- **`origem` continua `balcao`.** `origem` é o tipo da venda (balcão ou quitação da locação), e o funil, a conversão, a meta e o ticket leem só `balcao` (índices `venda_balcao_*`). A `VEN-28` pede que a venda do site conte como as outras, então ela é de balcão para essas contas; o "Site" vem de `contato_site_em`. Um valor novo em `OrigemVenda` tiraria a venda das contas ou obrigaria a mexer em todas elas.
- `vendas.selectors.contatos_da_vitrine(desde)` passa a contar `Venda` com `contato_site_em >= desde` (a faixa, `VEN-22`, `CA-483-19`, `CA-483-21`).
- **Canal "Site" da T-484:** fica com a T-484, que lê `contato_site_em` para nascer com o canal "Site". Esta ADR não cria o canal.

**LGPD e consentimento** (ponto T-483 · 5, segurança ajuste 5):

- O texto da autorização e do aviso vem pronto da API (`formulario.autorizacao`, `formulario.aviso`), com o nome de exibição e o telefone da filial exibida. A API exige `autorizo: true`.
- **O que se grava:** o evento de auditoria da criação da venda leva, no `detalhe`, a origem "Formulário do site", o texto exato da autorização que estava na tela e o hash sha256 dele; o ator Sistema já leva o IP e o aparelho do pedido. O evento **não** copia o nome nem o celular: só a referência à venda e ao cliente (quando há). Assim a anonimização do titular (`AUD-06`) não esbarra num evento imutável.
- Repetido e robô não gravam nada, nem consentimento.
- Os dados do visitante ficam na venda (ou no cliente já existente) e seguem as regras de qualquer cliente; nada se apaga sozinho por tempo (`VEN-28`).
- **Exclusão a pedido do visitante** (`VEN-28`, "Correção e exclusão a pedido do visitante"; `AUD-06`): na venda sem cadastro, o administrador apaga o nome e o celular pela ação "Apagar dados do interessado", que vale **pelo celular**, para todas as vendas sem cadastro da empresa com aquele número, e não só para a venda aberta. Quem, o que se apaga, o que acontece com a venda em andamento e a auditoria estão na regra; esta ADR não os repete. Rota e payload: `POST /api/vendas/{id}/apagar-dados-interessado/` e `acoes.apagar_dados_interessado`, em `docs/api/vendas.md`. Com cliente, vale a anonimização do cadastro (`AUD-06`), que apaga também o `nome_no_site`. É por isso que o evento de criação acima não copia o nome nem o celular.

### 10. Auditoria (`AUD-01`)

| Ação | `resumo` | `detalhe` |
| --- | --- | --- |
| `venda.criar_pelo_site` (ator Sistema, com IP e aparelho) | Contato pelo site: Honda Biz 125 (PVE-1A07) | origem "Formulário do site", texto da autorização e hash; referência ao cliente, se houver |
| `venda.assumir` | Assumiu a venda VEN-0178 | vendedor antes (vazio) e depois |

Repetido, robô, recusa e limite não gravam evento.

### 11. Aviso à equipe (`VEN-28`, ponto T-483 · 10)

- `notificacoes.avisar(destinatarios, tipo="contato_site", titulo="Novo contato pelo site: Honda Biz 125 (PVE-1A07).", link="/vendas/<id>", chave="contato-site-<id>")`, no `on_commit`, dentro de `tenant_context` da empresa (como a T-420).
- Destinatários, sem repetir: os vendedores ativos da filial do veículo (`vendas.metas.vendedores`), os gerentes ativos dela (`filiais.selectors.gerentes`) e os administradores ativos (`contas.selectors.administradores`).
- **Canais:** só o sino agora (Produto, item 13, caso 3). O push entra com o contrato de notificações, sem mudar a regra nem esta chamada. Sem e-mail.
- O título não leva o nome nem o WhatsApp do visitante (`VEN-28`, "Aviso"): o push que chegou ao celular da equipe não se apaga, e a exclusão a pedido (item 9) não alcançaria o aviso. O nome e o WhatsApp ficam na venda, que o aviso abre.

### 12. A venda sem vendedor: ver e assumir (`VEN-28`, ponto T-483 · 9)

- **Quem vê:** a lista e o detalhe de vendas do vendedor passam a incluir, além das dele, as vendas da filial dele com `vendedor` nulo e `contato_site_em` preenchido (`vendas.selectors`, o filtro de `perfil == "vendedor"`). Gerente e administrador já veem pelo escopo de filial.
- **`POST /api/vendas/{id}/assumir/`** (administrador, gerente e vendedor, no escopo de filial; `vendas_comissoes`): trava a venda (`select_for_update`); com `vendedor` nulo, grava quem pediu e o evento `venda.assumir`; com vendedor, 409 `VEN-28` "Esta venda já foi assumida por Bruna Alves." (Produto, item 13, caso 6), e a tela recarrega. O suporte não assume (403 `PLT-07`, mensagem padrão do suporte): não é pessoa da empresa.
- **Agir sem assumir:** a primeira ação que edita a venda (salvar proposta, pedir aprovação) feita por administrador, gerente ou vendedor numa venda sem vendedor grava quem agiu como vendedor, com o mesmo evento, antes da ação. Assim nenhuma venda chega a `vendida` sem vendedor, e a comissão (`FIN-09`) segue a regra de sempre. As ações que assumem são as da `VEN-28` ("Marcar como perdida sem assumir").
- **Perder sem assumir:** marcar como perdida não assume a venda; quem pode marcar a venda do site sem vendedor está na `VEN-13` e na `VEN-28` (o vendedor só depois de assumir).
- **Trocar o vendedor depois:** pela edição do vendedor que o gerente e o administrador já têm na venda; se a rota não existir, o Backend a cria em `PATCH /api/vendas/{id}/vendedor/` (gerente e administrador, escopo de filial, vendedor ativo da filial).
- **Na tela** (`Vendas` e a venda): a origem "Site" com "Contato pelo site em 07 out, 10:15", o "Nome no site" quando diferente do cadastro, e o botão "Assumir" quando a API manda `acoes.assumir.permitido`.

### 13. Casos de fora das regras, combinados com o Produto (01 dez 2026)

Padrão A em todos, confirmado pelo Produto, que vai escrever 1, 2, 5 e 6 na `VEN-27` e na `VEN-28` num PR próprio:

1. Cliente novo pelo site: segue a `VEN-14` como está no código (venda com nome e celular, sem cadastro; o cadastro nasce na proposta com o CPF).
2. Mais de um cliente com o mesmo celular: o mais recente entre `ativo` e `incompleto`; senão, o mais recente entre `bloqueado` e `inativo`.
3. Canais do aviso: só o sino agora; o push entra com as notificações.
4. "Não encontrada": igual dentro dos casos com a vitrine aberta (com "Ver veículos à venda") e igual dentro dos casos com ela fechada (sem o botão).
5. Marca do formulário vencida: "A página ficou aberta muito tempo. Atualize e envie de novo.", nada gravado.
6. Assumir quando outro já assumiu: 409 "Esta venda já foi assumida por <nome>." e a tela recarrega.

### 14. Os nove pontos da segurança (T-418, "Para a T-483")

| # | Ponto | Onde |
| --- | --- | --- |
| 1 | limite por IP nas páginas | item 9 (`vitrine_pagina_ip`, `vitrine_foto_ip`, borda) |
| 2 | 404 único, sem oráculo de texto ou tempo | item 4 |
| 3 | resolver só pelo código | item 4 |
| 4 | serializer público de lista fechada; revisões só o número | item 5 |
| 5 | fotos sem EXIF, sem URL assinada longa | item 8 |
| 6 | textos livres escapados, também em meta e OG | itens 5 e 7 |
| 7 | sem cache que mantenha o veículo no ar | item 6 |
| 8 | `noindex` na seleção | item 7 |
| 9 | anti-robô, limites, LGPD, revisão antes de ligar | item 9 e a tarefa da Segurança |

## Alternativas consideradas

- **Páginas em template do Django.** Uma camada a menos entre o visitante e os dados, mas refaz no Django a marca, os tokens e os componentes do design system que já estão no Next, e o site público ficaria fora do padrão visual e de teste do resto. Recusada.
- **Next só no navegador (busca no cliente).** Simples e igual ao recibo, mas o HTML chega sem título nem Open Graph: sem prévia no WhatsApp e sem buscadores. Recusada.
- **Páginas estáticas com revalidação (ISR, `revalidateTag`).** Mais rápidas, mas "na hora" passaria a depender de invalidar em cada mudança (No site, destaque, configuração, preço, status, plano, status da empresa); esquecer um gancho deixa o veículo vendido no ar. Recusada até a medição pedir (item 6).
- **Cópia pública das fotos num bucket aberto, com endereço fixo.** Não dá para tirar do ar na hora: o endereço continua servindo. Recusada.
- **A rota de foto entregar os bytes sempre.** Prende uma thread do Gunicorn por foto, lendo do armazenamento remoto, numa VPS pequena; fica só como saída para a prévia do WhatsApp (item 8).
- **Gerar a variante na hora do primeiro pedido público.** Abre um jeito de pôr o Pillow para trabalhar sem login. Recusada pela Segurança; vai por Celery.
- **Captcha (Turnstile, hCaptcha).** Serviço externo e um script de terceiro na página da locadora; a compra pública já decidiu sem captcha (D-430-09). Fica para ADR nova se os números pedirem.
- **`OrigemVenda.SITE`.** Tiraria a venda do funil, da meta e do ticket, que leem `origem = balcao`, contra a `VEN-28`. Recusada; o "Site" vem de `contato_site_em`.
- **Tabela `ContatoVitrine` com cada envio.** Guardaria nome e celular de repetidos e robôs sem necessidade (minimização da LGPD); o consentimento cabe no evento da criação da venda. Recusada.
- **Criar `Cliente` sem documento.** Mudaria a `CLI-01` (CPF único) e o cadastro; recusada com o Produto (item 13, caso 1).

## Consequências

- O site é a primeira página pública feita para robôs: `robots.txt` novo para todos os hosts, sitemap por empresa, e cada mudança de texto da vitrine passa pelo teste de escape.
- `FotoVeiculo` ganha duas variantes; a fila do Celery recebe uma tarefa por foto enviada, em qualquer plano. O espaço no armazenamento cresce uns 15% a 25% por foto. O comando de geração precisa rodar uma vez em cada ambiente.
- `veiculos` publica um evento novo (`veiculos.foto_apagada`); sem assinante, nada muda.
- `Venda` ganha dois campos e um índice; a lista do vendedor passa a mostrar as vendas do site sem vendedor da filial dele.
- Sem cache, cada visita é uma consulta ao banco; o número de consultas é fixo e medido. Uma vitrine com muito tráfego é o primeiro sinal para a ADR de cache.
- O IP do visitante chega ao Django pelo servidor do Next: se `GIRO_REDES_PROXY` não incluir a rede do Next, todos os visitantes viram o mesmo IP e os limites por IP calam o site. O DevOps confere, e o Backend registra no log o IP vazio (`_PorIP` já avisa).
- Nenhuma dependência nova de infraestrutura: Next, Django, Pillow, Redis e Celery já estão no projeto. No nginx, uma zona de limite e duas `location`.

## Divisão em tarefas

| # | Agente | O quê | Depende de |
| --- | --- | --- | --- |
| 0 | Design System | As cinco telas públicas em `docs/telas` (vitrine, veículo, seleção, contato, "não encontrada"), desktop e celular, a partir do canvas "Site de vendas · desktop", sem simulador, juros, garantia, troca nem "Baixou o preço"; o botão "Assumir" e a origem "Site" nas telas `Vendas` e `Venda` (se ainda não estiverem) | regras (#725) |
| 1 | Backend | API pública só de leitura (item 5): `vitrine_aberta()` com o status da empresa (e a faixa do mostruário passando a usá-la), resolvedor com consultas fixas, `cabecalho`, vitrine, veículo, seleção, serializers de lista fechada, revisões (`manutencao.selectors.concluidas_por_veiculo`), `no-store`, limites `vitrine_pagina_ip`; variantes de foto (campos em `FotoVeiculo`, `gerar_variantes`, tarefa Celery, disparo no envio, na troca, no "No site" e no destaque, comando de geração), rota de foto com 302 de 120 s e `url_assinada` com validade, `vitrine_foto_ip`; evento `veiculos.foto_apagada` e o 409 `VEN-25`; seed do caso "Site da vitrine em 07 out" (cor, combustível, 4 OS concluídas e 1 cancelada no PVE-1A07, códigos `k7q2mx4p` e `r3t8wd2n`); OpenAPI e `npm run api:gerar`; testes `test_ven_24_*`, `test_ven_25_*`, `test_ven_26_*` (incluindo o conjunto exato de chaves e o número de consultas) | esta ADR |
| 2 | Backend | Contato (item 9): rota, marca assinada e isca, os quatro limites, a ordem do serviço, repetido com a trava, cliente pelo celular, `Venda.contato_site_em` e `nome_no_site` (migração), `criar_interessado_do_site`, auditoria com o consentimento, aviso no sino, `contatos_da_vitrine`; vendedor vê as do site sem vendedor, `assumir`, agir sem assumir, trocar o vendedor; seed do caso "Contato pelo site em 07 out"; testes `test_ven_27_*`, `test_ven_28_*` | 1 (pode ir no mesmo PR) |
| 3 | DevOps | Zona `giro_vitrine` e as `location` de `/vitrine` e `/api/publico/vitrine/` no nginx; conferir que a rede do Next está em `GIRO_REDES_PROXY` em homologação e produção; rodar `gerar_variantes_das_fotos` depois do deploy | 1 |
| 4 | Frontend | Grupo `(vitrine)`: o módulo de chamada do servidor (host e `X-Forwarded-For`, item 2), as três páginas, o 308 do prefixo, o `not-found.tsx` com o `cabecalho`, `generateMetadata`, `robots.ts`, sitemap, cabeçalhos no `next.config.ts` (`no-store` em `/vitrine/:path*`, `X-Robots-Tag` na seleção), o formulário (isca, marca, textos da API, recusas por campo, 409 e 429), o WhatsApp pelo link da API; nas telas `Vendas` e `Venda`, a origem "Site", "Nome no site" e "Assumir"; teste de lint contra `dangerouslySetInnerHTML` no grupo; testes de componente | 0, e 1 e 2 mesclados (cliente tipado) |
| 5 | Segurança | Revisão antes de ligar: os nove pontos (item 14), o anti-robô e os limites com sondas, o texto da autorização e do aviso, IP do visitante pelo servidor do Next, EXIF das variantes, isolamento entre duas empresas | 1 e 2 (em paralelo ao 4), e de novo depois do 4 para o escape no HTML e nas meta |
| 6 | QA | `CA-483-01` a `CA-483-27` no seed (Completo pelo caso "Mudança de plano" (a)), E2E do formulário ao aviso e ao "Assumir", tempo das respostas do 404 (`CA-483-02`), prévia do WhatsApp (`CA-483-16`, item 8), EXIF (`CA-483-12`), conferência a 1440 e 390 px | 4 e 5 |

Backend 1 e 2 cabem num PR só, se o Backend preferir. O Frontend pode começar o grupo `(vitrine)` com o contrato de `docs/api/vitrine.md` antes do cliente tipado, mas só mescla depois do 1 e do 2.
