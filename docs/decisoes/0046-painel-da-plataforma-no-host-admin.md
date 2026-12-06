# Painel da plataforma no host admin

**Status:** aceita · 06 dez 2026 · T-525, leva 1 · revisada pela Segurança no #774 · complementa a 0013 (item 4) e a 0029; não muda nenhuma das duas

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
