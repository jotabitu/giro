# Painel da plataforma no host admin

**Status:** aceita · 06 dez 2026 · T-525, leva 1 · complementa a 0013 (item 4) e a 0029; não muda nenhuma das duas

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
  - `X-Robots-Tag: noindex, nofollow` no host admin inteiro, e não só em `/admin/`;
  - nenhuma resposta sem login traz números da plataforma: o login não mostra contagens (a referência `Plat-Login` mostra "148 empresas, 23 em implantação, 5 chamados", e esses números saem).
- **Se precisar fechar:** o devops pode pôr `/plataforma` e `/api/plataforma/` atrás de uma segunda lista (`geo $painel_permitido`, padrão aberto), sem mudar código. Fechar por padrão pede ADR nova.

### 2. Sessão do painel e sessão do Admin são separadas

- O painel usa os tokens da ADR 0013: o access fica em memória, e o refresh vai no cookie `__Host-giro_refresh` (host-only), com `amr: ["pwd", "otp"]` e `schema: "public"`. O Admin usa a sessão do Django (`sessionid`, 4 horas, ADR 0029).
- Os dois cookies ficam no mesmo host e não dependem um do outro. Entrar no painel não abre o Admin, e entrar no Admin não abre o painel. Sair de um não encerra o outro.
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

## Alternativas consideradas

- **Painel atrás da lista de IPs, como o Admin:** recusada pelo item 1. Daria a mesma proteção do Admin, mas a equipe passaria a depender do devops a cada IP novo, e a leva 3 ficaria inviável sem VPN, que pede outra ADR (0029, item 3).
- **Login do painel no `/entrar` da empresa, decidindo pelo host:** recusada. O mesmo caminho com dois formulários e duas APIs confunde o teste, o CSP e o cliente HTTP. `/plataforma/entrar` deixa o grupo `(plataforma)` inteiro sob um prefixo.
- **Taxa de cancelamento sobre os pagantes de agora:** recusada, porque contraria a letra da `PLT-10` ("no início do mês").

## Consequências

- **Backend:** `FotoMensalPlataforma`, a tarefa `plataforma.fotografar_mes` e a entrada dela no Beat; o endereço novo no comando do convite; o resto está em `docs/api/plataforma.md` (leva 1).
- **Frontend:** o middleware por host (tabela do item 3), `/plataforma/entrar`, `/plataforma/convite` e o cliente de sessão do painel.
- **Devops:** `giro_auth` em `/api/plataforma/auth/` e `/api/plataforma/convites/`; `X-Robots-Tag` no `server` do host admin inteiro. O frontend já recebe `SUBDOMINIO_PLATAFORMA` (vitrine, T-483). Teste de subida: `admin.<domínio>/` leva a `/plataforma`, `/plataforma` em uma empresa responde 404, e `/admin/` fora da lista continua 404.
- **Segurança:** revisa o login do painel antes de ele ir para produção, com a pergunta aberta da reconfirmação das 2 etapas (ADR 0032) antes de "Entrar como suporte".
- A lista de IPs do Admin pode ficar vazia para sempre quando o painel cobrir o que o Admin faz (ADR 0029), sem mudar esta decisão.
