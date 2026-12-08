# Painel da plataforma no host admin

**Status:** aceita · 06 dez 2026 · T-525, leva 1 · revisada pela Segurança no #774 · complementa a 0013 (item 4) e a 0029; não muda nenhuma das duas · adendo ao item 3 em 07 dez 2026 (rotas do painel sem o prefixo `/plataforma`, ver o fim)

## Contexto

O painel da plataforma (`docs/plano-painel-plataforma.md`) é o sistema da equipe Giro: Next no grupo `(plataforma)`, API em `/api/plataforma/` no schema `public`, tudo no host `admin.<domínio>`. A leva 1 põe o painel no ar para o Dono: login, moldura com o menu, Visão geral, Empresas, Detalhe, Entrar como suporte e Auditoria.

O que já existe e o que falta:

- **Backend:** login com 2 etapas em `/api/plataforma/auth/` (ADR 0013), `eu` com `pode` (`PLT-09`), bloqueio por tentativas (`PLT-08`). O Django Admin (`/admin/`, ADR 0029) usa o mesmo `Usuario` do `public`, o mesmo autenticador e a mesma contagem de tentativas (`contas.login_admin` chama `dois_fatores.tentar_entrar`).
- **Frontend:** no host admin, `/` cai no redirecionamento das empresas para `/entrar` (`src/middleware.ts`), que é o login da locadora e chama `/api/auth/entrar/`, rota que o urlconf do `public` não tem. Por isso o `admin.localhost` não tem por onde entrar (achado do QA de 05 dez 2026). O cliente HTTP (`src/lib/api/http.ts`) só conhece a sessão da empresa (`/api/auth/renovar/`).
- **Proxy:** o host admin tem bloco próprio (ADR 0029). A lista de IPs vale só para `/admin/`. O limite de borda `giro_auth` cobre `/api/auth/`, mas não `/api/plataforma/auth/`.
- **Indicadores:** a taxa de cancelamento da `PLT-10` divide pelos pagantes "no início do mês". Nada guarda o estado das empresas numa data passada.

Três perguntas precisam de resposta antes de dividir a leva: o painel fica atrás da lista de IPs, como o Admin? Que rotas do Next o host admin serve? De onde vem o "início do mês"?

## Decisão

### 1. O painel fica fora da lista de IPs; o Admin continua dentro

- A lista de IPs da ADR 0029 continua só em `/admin/`. As páginas `/plataforma/...` e a API `/api/plataforma/...` atendem qualquer IP.
- **Por quê:** o painel é de uso diário, por pessoas da equipe em IPs que mudam (celular, casa, viagem), e a leva 3 põe Suporte, Financeiro e Sucesso nele. O Admin é a porta para o `public` inteiro, usada poucas vezes por mês. O painel só faz o que cada rota permite, pela função (`PLT-09`), sempre por serviço de domínio e com auditoria.
- **O que protege o painel:**
  - 2 etapas obrigatórias para toda a equipe (`PLT-08`), com o bloqueio de 15 minutos;
  - a contagem de tentativas é a mesma do Admin: 3 códigos errados no painel também bloqueiam o Admin;
  - os limites por IP e por e-mail que a aplicação já tem (`LIMITES_DE_ENTRAR`);
  - o limite de borda `giro_auth` (10 por minuto por IP), que passa a valer também em `/api/plataforma/auth/` e `/api/plataforma/convites/`;
  - no host admin inteiro, e não só em `/admin/` (parecer da Segurança no #774, M3 e B1):
    - `X-Robots-Tag: noindex, nofollow`;
    - `robots.txt` com `Disallow: /`;
    - `meta robots noindex` no layout do grupo `(plataforma)`;
    - `Content-Security-Policy: frame-ancestors 'none'` e `X-Frame-Options: DENY`;
    - `Referrer-Policy: no-referrer`;
    - `Cache-Control: no-store` em `/api/plataforma/`;
  - nenhuma resposta sem login traz números da plataforma: o login não mostra contagens (a referência `Plat-Login` mostra "148 empresas, 23 em implantação, 5 chamados", e esses números saem). Nenhuma página pública mostra o e-mail de alguém da equipe;
  - 2 etapas recentes nas ações que mexem numa empresa (item 5);
  - aviso por e-mail ao Dono a cada bloqueio da `PLT-08`, no painel ou no Admin (M1). Hoje o bloqueio só vira evento;
  - o evento de login (`usuario.entrar`, `usuario.entrar_falhou`, `usuario.bloqueado`) diz o canal, `painel` ou `admin` (B3).
- **Se precisar fechar:** o bloco `geo $painel_permitido` fica pronto no proxy, com padrão aberto. Com ele, o devops põe `/plataforma` e `/api/plataforma/` atrás de uma lista sem mudar código. Fechar por padrão pede ADR nova.
- **Risco aceito: bloqueio do Dono por terceiros** (M2). Quem souber o e-mail do Dono pode errar a senha 5 vezes e travar o painel e o Admin por 15 minutos (`PLT-08`). A Segurança aceitou o risco com três condições:
  - o e-mail da equipe nunca aparece em página pública;
  - o Dono recebe o aviso do bloqueio (M1);
  - o Dono pode destravar pelo servidor, com o comando `python manage.py destravar_login_plataforma <email>`, que zera as duas contagens e grava evento `seguranca`.

  Mudar a `PLT-08` não é desta ADR.
- **Para depois:**
  - o alerta de login de IP ou aparelho novo fica para a leva 3;
  - a chave de segurança (WebAuthn) para o Dono fica para a leva 3, com ADR nova (B4).

### 2. Sessão do painel e sessão do Admin são separadas

- O painel usa os tokens da ADR 0013: o access fica em memória, e o refresh vai no cookie `__Host-giro_refresh` (host-only), com `amr: ["pwd", "otp"]` e `schema: "public"`. O Admin usa a sessão do Django (`sessionid`, 4 horas, ADR 0029).
- Os dois cookies ficam no mesmo host e não dependem um do outro. Entrar no painel não abre o Admin, e entrar no Admin não abre o painel. Sair de um não encerra o outro.
- **A sessão do painel tem prazo próprio, sem a `USR-06`** (A2):
  - no `public`, o `aparelho` do `POST auth/entrar/` é ignorado; não existe sessão de 30 dias nem de 12 horas sem uso;
  - a sessão cai depois de **1 hora sem uso** (sem `renovar`) e, em qualquer caso, **12 horas depois do login**. O teto absoluto conta do login e não se estende com `renovar`;
  - passado o prazo, `renovar` responde 401 `sessao_encerrada`, e a pessoa entra de novo com as 2 etapas.
- **Trocar a senha ou desativar a pessoa encerra as duas sessões** (M4): as sessões do painel (ADR 0014) e as sessões do Django daquele usuário no `public`, que são a sessão do Admin.
- O cookie de refresh da empresa é host-only no host dela. O do painel nunca vai a uma empresa, e o de uma empresa nunca chega ao painel. Token emitido para o schema de uma empresa recebe 401 no host admin, e o token de suporte recebe 403 `PLT-07`, como já é hoje.
- Quem entra no painel: todo `Usuario` do `public` com `funcao_plataforma` e `status` ativo, sem precisar de `is_staff`. Quem entra no Admin: só quem tem `is_staff`, que é só o Dono (ADR 0029). Nada no painel marca `is_staff` (`test_t277_is_staff_so_pelo_createsuperuser` continua valendo).

### 3. Rotas do Next por host

> **Substituído pelo adendo de 07 dez 2026 (fim desta ADR):** no host admin, as telas do painel ficam sem o prefixo `/plataforma`. A tabela abaixo fica como registro do desenho da leva 1.

| Host | `/` | `/plataforma/...` | `/entrar` e as telas da locadora |
| --- | --- | --- | --- |
| `admin.<domínio>` (e `admin.localhost`) | redireciona para `/plataforma` | servidas | `/entrar` redireciona para `/plataforma/entrar`; as outras ficam como estão (a API delas responde 404 no `public`) |
| domínio raiz e `www` | landing (T-489) | 404 | como hoje |
| `<empresa>.<domínio>` | `/entrar` | 404 | como hoje |

- O host da plataforma é `SUBDOMINIO_PLATAFORMA` + `.` + `DOMINIO_BASE`, lidos em execução pelo middleware, como a landing (`src/lib/host-landing.ts`). No desenvolvimento, `admin.localhost`.
- O login do painel fica em `/plataforma/entrar`, e o aceite do convite da equipe em `/plataforma/convite#<token>`. O link do convite da equipe (`contas.services`, usado pelo comando `convidar_equipe_plataforma`) passa a apontar para esse endereço no host admin. Hoje ele aponta para `/convite#<token>`, que abre a página da locadora; o convite da locadora não muda. A decisão 6 da T-525 deixa o convite por comando até a leva 3, então a página precisa abrir.
- No frontend, a sessão do painel é um cliente próprio, com `/api/plataforma/auth/renovar/` e `/api/plataforma/auth/sair/`, sem a filial nem o modo suporte da empresa. Ele é separado do cliente da empresa, para que nenhuma tela da plataforma reaproveite por engano um estado da locadora.

### 4. "Início do mês" por foto mensal

- Model novo `FotoMensalPlataforma` no app `plataforma` (schema `public`):
  - `mes` (data, dia 1, única);
  - `empresas_pagantes` (inteiro);
  - `receita_recorrente_centavos` (inteiro);
  - `tirada_em` (momento).
- A tarefa `plataforma.fotografar_mes` (Celery Beat, todo dia às 00:10 de `America/Sao_Paulo`, pelo relógio do domínio, ADR 0021) cria a foto do mês corrente se ela ainda não existe. A foto é idempotente e nunca é reescrita. Se a tarefa falhar no dia 1, ela cria a foto no dia seguinte, e `tirada_em` mostra o atraso.
- Os pagantes e a receita usam a mesma função da Visão geral (`plataforma.selectors.indicadores`), para que a foto e a tela contem igual.
- Sem foto do mês, a taxa de cancelamento vem `null` e a tela mostra "—". No mês da implantação, isso vale até o dia 1 seguinte. O seed cria a foto do mês da data de referência, para o QA ter os números.
- **Por que não reconstruir pela auditoria:** reconstruir exigiria que toda transição de estado da empresa, inclusive as automáticas da régua, tivesse evento com `antes` e `depois` desde o primeiro dia. Uma transição sem evento erraria o número em silêncio. A foto custa uma linha por mês.

### 5. 2 etapas recentes nas ações sobre uma empresa (ADR 0032)

- As rotas abaixo pedem 2 etapas recentes, pelo mesmo `comum.autenticacao.dois_fatores_recente` da empresa (`otp` no `amr` e `auth_time` de no máximo 15 minutos). Sem isso, respondem 403 `2fa_recente`:
  - "Entrar como suporte", na leva 1 (A1);
  - na leva 2: suspender, reativar, estender o teste, mudar o plano e o Cobrar todas atrasadas.
- A plataforma ganha `POST /api/plataforma/auth/2fa/reconfirmar/`, igual à da ADR 0032:
  - recebe o código do autenticador ou um código de recuperação;
  - devolve só um access novo, na mesma sessão, com `auth_time` = agora;
  - erros contam na mesma contagem da `PLT-08`.
- A tela reage ao 403 como na empresa: pede o código, reconfirma e repete o pedido uma vez.

## Alternativas consideradas

- **Painel atrás da lista de IPs, como o Admin:** recusada pelo item 1. Daria a mesma proteção do Admin, mas a equipe passaria a depender do devops a cada IP novo, e a leva 3 ficaria inviável sem VPN, que pede outra ADR (0029, item 3).
- **Login do painel no `/entrar` da empresa, decidindo pelo host:** recusada. O mesmo caminho com dois formulários e duas APIs confunde o teste, o CSP e o cliente HTTP. `/plataforma/entrar` deixa o grupo `(plataforma)` inteiro sob um prefixo.
- **Taxa de cancelamento sobre os pagantes de agora:** recusada, porque contraria a letra da `PLT-10` ("no início do mês").

## Consequências

- **Backend:**
  - `FotoMensalPlataforma`, a tarefa `plataforma.fotografar_mes` e a entrada dela no Beat;
  - o endereço novo no link do convite;
  - os prazos da sessão do painel (item 2) e o encerramento das duas sessões;
  - a reconfirmação e a exigência em "Entrar como suporte" (item 5);
  - o aviso ao Dono no bloqueio, o canal no evento de login e o comando `destravar_login_plataforma`;
  - o resto está em `docs/api/plataforma.md` (leva 1).
- **Frontend:**
  - o middleware por host (tabela do item 3), `/plataforma/entrar`, `/plataforma/convite` e o cliente de sessão do painel;
  - o `?proximo=` normalizado: só caminho que começa com `/plataforma/`, sem `..`, sem `\`, sem esquema e sem `//` (B2);
  - o `meta robots` e o `robots.txt` do host admin;
  - a reação ao 403 `2fa_recente`.
- **Devops:**
  - `giro_auth` em `/api/plataforma/auth/` e `/api/plataforma/convites/`;
  - os cabeçalhos do item 1 no `server` do host admin inteiro;
  - o bloco `geo $painel_permitido`, aberto por padrão.

  O frontend já recebe `SUBDOMINIO_PLATAFORMA` (vitrine, T-483). Teste de subida:
  - `admin.<domínio>/` leva a `/plataforma`;
  - `/plataforma` em uma empresa responde 404;
  - `/admin/` fora da lista continua 404;
  - os cabeçalhos do item 1 saem em `/plataforma/entrar` e em `/api/plataforma/auth/eu/`.
- **Segurança:** revisou esta ADR no #774 (parecer incorporado nos itens 1, 2 e 5) e confere a implementação do login antes de ir para produção.
- A lista de IPs do Admin pode ficar vazia para sempre quando o painel cobrir o que o Admin faz (ADR 0029), sem mudar esta decisão.

## Adendo ao item 3 · 07 dez 2026: rotas do painel sem o prefixo `/plataforma`

### Contexto

O host admin só serve o painel, então o prefixo `/plataforma` repete na URL o que o host já diz (`admin.giro.ceo/plataforma/empresas`). O dono decidiu em 07 dez 2026 que, no host admin, **todas** as telas do painel perdem o prefixo. A API `/api/plataforma/` não muda; só as rotas de tela.

Três problemas pedem desenho:

- **Colisão de nomes.** `/entrar` e `/convite` existem nos dois lados: na locadora (grupo `(publico)`) e no painel. No App Router, duas pastas não podem servir a mesma URL, nem em grupos diferentes: o build falha.
- **Links antigos.** Convites da equipe já enviados apontam para `/plataforma/convite#<token>`, e há favoritos em `/plataforma/...`.
- **O que decide pelo caminho.** Hoje o `?proximo=`, o escopo do ambiente (`escopoDaRota`), o menu e o proxy reconhecem o painel pelo prefixo.

### Decisão

**1. As pastas ficam onde estão; o middleware reescreve pelo host.**

- As páginas continuam em `src/app/(plataforma)/plataforma/...`. O segmento `plataforma` vira caminho **interno**: nunca aparece na barra de endereço nem em link.
- No host admin, o middleware reescreve (`NextResponse.rewrite`, sem redirecionar) toda rota de tela para o mesmo caminho com `/plataforma` na frente:

  | Na barra (host admin) | Página servida |
  | --- | --- |
  | `/` | `(plataforma)/plataforma/(painel)/page.tsx` (Visão geral) |
  | `/entrar` | `(plataforma)/plataforma/entrar` |
  | `/convite#<token>` | `(plataforma)/plataforma/convite` |
  | `/empresas`, `/empresas/{id}`, `/empresas/{id}/suporte` | `(plataforma)/plataforma/(painel)/empresas/...` |
  | `/auditoria` e as telas das levas 2 e 3 | `(plataforma)/plataforma/(painel)/<tela>` |
  | qualquer outro caminho (`/locacoes`, `/vitrine`, `/admin` no Next) | `/plataforma/<caminho>`, que não existe: 404 |

- **O host decide a colisão.** No host admin, `/entrar` e `/convite` são sempre os do painel; no host da empresa, sempre os da locadora. As telas da locadora deixam de abrir no host admin (antes abriam e a API delas respondia 404), o que é mais seguro.
- **Não passam pela reescrita:**
  - `/api/...` (como hoje);
  - os estáticos do Next, que o `matcher` já exclui (`/_next/static`, `/_next/image`, `/favicon.ico`);
  - caminho cujo último segmento tem extensão de arquivo: `/robots.txt` (`app/robots.ts`), `/icon.ico`, `/apple-icon.png` e `public/marca/...`. As telas do painel nunca têm ponto no caminho.
- **O `matcher` passa a valer também para o prefetch.** Hoje ele pula as requisições com `next-router-prefetch` ou `purpose: prefetch`, porque elas não precisam de CSP. Com a reescrita, um prefetch de `/empresas` sem o middleware buscaria a árvore errada, e o roteador guardaria em cache uma tela 404. O `missing` sai do `matcher`; dentro do middleware, o prefetch fora do host admin segue sem montar o CSP, como hoje.
- **Em qualquer outro host, nada muda:** `/plataforma/...` continua respondendo 404 (`/_plataforma-so-no-host-admin`), e `/`, `/entrar` e `/convite` são os da landing e da locadora.

**2. Quem abrir `/plataforma/...` no host admin é redirecionado para a rota sem o prefixo.**

- `/plataforma` → `/`; `/plataforma/<resto>` → `/<resto>`, com a query igual (`?proximo=`, `?busca=`, `?empresa=`).
- **308**, permanente: a decisão é do produto e não volta. O fragmento não vai ao servidor, mas o navegador o mantém no redirecionamento quando o `Location` não traz um. Assim, `/plataforma/convite#<token>` chega a `/convite#<token>`: os convites já enviados continuam abrindo.
- O redirecionamento olha a URL que o navegador pediu. A reescrita do item 1 não passa de novo pelo middleware, então não há laço.
- Isso vale só no host admin. No host de uma empresa, `/plataforma/...` continua 404, sem redirecionar: o host da empresa não diz que o painel existe.

**3. O painel se reconhece pelo host, não pelo caminho.**

- `escopoDaRota` (`src/lib/ambiente.ts`) decide `plataforma` ou `empresa` por `ehHostDaPlataforma(host)`, e não pelo prefixo.
- O menu (`DESTINOS` em `src/lib/menu-plataforma.ts`) e todos os links e `router.replace` do painel usam as rotas sem prefixo: `/`, `/empresas`, `/empresas/{id}`, `/empresas/{id}/suporte`, `/auditoria?empresa={id}`, `/entrar`.
- A rota ativa do menu e o caminho que vai no `?proximo=` vêm de `usePathname()`. Para não depender de qual caminho ele devolve numa página reescrita (o da barra ou o interno), uma função `rotaDoPainel(caminho)` tira o `/plataforma` da frente, se vier, antes de comparar ou de montar o `?proximo=`.

**4. `?proximo=` do login: o mesmo cuidado, com outro começo** (substitui o item B2 das Consequências; a Segurança revisa).

`proximoSeguro` aceita um caminho que:

- começa com uma barra só (`/`, e não `//`);
- passa nas mesmas recusas de hoje, antes e depois de decodificar, até 2 vezes: sem `..`, sem `\`, sem caractere de controle, sem `//` e sem `:` em nenhum segmento (o que barra `javascript:` e `https:`);
- não é rota de entrada nem rota que não é tela: `/entrar`, `/convite`, `/api/...` e `/_next/...` são recusados.

Antes de conferir, um `/plataforma` na frente sai (link antigo): `?proximo=/plataforma/empresas` vira `/empresas`. Qualquer valor recusado vira `null`, e a pessoa cai em `/`. `loginComProximo` monta `/entrar?proximo=<caminho>`.

**5. Backend: só o que monta endereço de tela muda.**

- O link do convite da equipe (`contas.services`, `convidar_equipe_plataforma`) passa a ser `https://admin.<dominio>/convite#<token>`.
- `navegacao.inicio.rota` em `GET /api/plataforma/auth/eu/` passa a ser `"/"`. É valor, não forma: o contrato não muda de campo.
- Ficam como estão:
  - `url_entrada` do suporte, que aponta para o host da **empresa** (`/suporte/entrar#<codigo>`, adendo à ADR 0013);
  - o e-mail de bloqueio da equipe (`contas_avisar_bloqueio_da_equipe`), que não tem link;
  - as telas do Django Admin, que só apontam para o próprio Admin.

**6. Proxy: o painel passa a morar no `/` do host admin.**

- `location /plataforma` deixa de ser a porta do painel. O Next responde ali o 308 do item 2. A location pode sair: o `location /` leva ao mesmo Next.
- O `geo $painel_permitido`, aberto por padrão, precisa cobrir as telas no `/` do host admin, e não só `/plataforma`. Hoje o `location /` vem do snippet `giro-locais.conf`, comum ao host da empresa, e o nginx não aceita dois `location /` no mesmo `server`. Por isso o `location /` sai do snippet e vai para cada `server`:
  - no host da empresa, como é hoje;
  - no host admin, com o `if ($painel_permitido = 0) { return 404; }` e o include de `giro-painel-cabecalhos.conf`, no mesmo padrão das outras locations do host.
- Continuam valendo, sem mudança:
  - `giro_auth` em `/api/plataforma/(auth|convites)/`, porque a API não mudou;
  - `Cache-Control: no-store` em `/api/plataforma/`;
  - o `robots.txt` do host admin com `Disallow: /`;
  - os cabeçalhos do item 1 no `server` inteiro (`X-Robots-Tag`, `frame-ancestors 'none'`, `X-Frame-Options`, `Referrer-Policy`);
  - a lista de IPs só em `/admin/`.
- `/admin/` do Django e `/entrar` do painel não colidem: `/admin/` nunca chega ao Next no host admin.

### Alternativas consideradas

- **Mover as pastas para a raiz do grupo `(plataforma)`:** recusada. `(plataforma)/entrar` e `(publico)/entrar` serviriam a mesma URL, e o build falha. Também perderia o 404 simples no host da empresa.
- **`basePath` ou um app Next separado para o host admin:** recusada. Dois builds e dois deploys para um painel que hoje tem 7 telas. A reescrita custa um `if` no middleware.
- **Reescrever em `next.config` (`rewrites` com `has: host`):** recusada. O host do painel vem de `SUBDOMINIO_PLATAFORMA` e `DOMINIO_BASE` em execução (como a landing). O `next.config` fixa os valores no build, e a mesma imagem serve homologação e produção.
- **Reescrever no nginx (`/x` → `/plataforma/x`):** recusada. No desenvolvimento não há nginx, e o Next veria um caminho diferente do que o navegador mostra.
- **Redirecionar `/plataforma/...` com 307:** recusada. A mudança é permanente, e o 308 diz isso ao navegador.

### Consequências

- **Frontend:**
  - no middleware: a reescrita e o 308 do host admin (itens 1 e 2), o `matcher` sem o `missing` do prefetch e a exceção dos arquivos com extensão;
  - as rotas sem prefixo em `menu-plataforma.ts` (`DESTINOS`), `painel-plataforma.ts` (`hrefDoCartao`), `sessao-plataforma.tsx`, `EntrarNoPainel`, `AceitarConvitePlataforma`, `VisaoGeral`, `DetalheEmpresa`, `colunasDeEmpresas`, `EntrarComoSuporte` e no falso `falso-plataforma` (`inicio.rota: "/"`);
  - `rotaDoPainel`, `proximoSeguro` e `loginComProximo` (item 4), e `escopoDaRota` pelo host (item 3);
  - o `robots.ts` e o `meta robots` do layout `(plataforma)` continuam como estão;
  - testes:
    - no host admin: `/` serve a Visão geral, `/entrar` o login do painel e `/locacoes` 404;
    - `/plataforma/empresas?busca=x` dá 308 para `/empresas?busca=x`;
    - no host da empresa: `/plataforma/empresas` 404 e `/entrar` o da locadora;
    - prefetch de `/empresas` no host admin reescrito;
    - `?proximo=` com `/plataforma/empresas`, `//evil`, `/entrar`, `/%2e%2e/` e `/api/x`;
    - o menu ativo em `/empresas/{id}`.
- **Backend:** o link do convite e `navegacao.inicio.rota`. Os testes `test_plt_09_link_do_convite_da_equipe` e `test_t525_l1_painel` mudam o que esperam.
- **Devops:** o `location /` do item 6 e o teste de subida, que passa a ser:
  - `admin.<domínio>/` responde 200 com o painel;
  - `/plataforma/empresas` dá 308 para `/empresas`;
  - `/plataforma` no host de uma empresa responde 404;
  - `/admin/` fora da lista continua 404;
  - os cabeçalhos do item 1 saem em `/entrar` e em `/api/plataforma/auth/eu/`.
- **QA:** roteiros e e2e do painel usam as rotas novas, mais um caso com um convite de `/plataforma/convite#<token>` gerado antes do deploy.
- **Segurança:** revisa o `?proximo=` (item 4) e o proxy (item 6) antes de ir para produção.
- **Ordem do deploy:** frontend e backend saem no mesmo lote. Se o backend sair antes, o convite novo (`/convite#<token>`) cai na página da locadora no host admin. Se o frontend sair antes, o convite antigo (`/plataforma/...`) é redirecionado e funciona.
