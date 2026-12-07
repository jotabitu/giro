# Endurecimento da autenticação (tokens, suporte, 2 etapas, Admin, cookie)

**Status:** aceita · 07 out 2026 · complementa a 0008 (revisão de segurança T-032) · adendo ao item 2 em 06 dez 2026 (link de entrada de uso único, `PLT-07`, T-525, ver o fim)

## Contexto

A revisão de segurança da fundação (T-032, `docs/seguranca/2026-10-07-fundacao.md`) encontrou cinco falhas no desenho da 0008:

1. A claim `schema` só era conferida na autenticação das views do DRF; as views do simplejwt (obter, renovar, verificar, sair) não passam por ela. Um refresh da empresa A enviado ao host da B passaria (a blacklist da B não conhece o `jti`) e ainda gravaria `OutstandingToken` no schema B com o `user_id` de outra pessoa.
2. O token de suporte carregava o `user_id` do `public`, que no schema da empresa aponta para outro usuário.
3. O fluxo de 2 etapas com JWT não estava desenhado (o `OTPMiddleware` do django-otp é de sessão), e `exige_2fa` era um campo solto.
4. O Django Admin estaria no urlconf da empresa, com login de sessão, sem 2 etapas e fora dos serviços e da auditoria.
5. O refresh no navegador e o CORS não estavam definidos; com `*.girolocadoras.com.br` todo subdomínio vizinho é *same-site*.

## Decisão

### 1. Todo token é conferido contra a empresa, em todas as views

- Claims obrigatórias em todo token emitido: `schema` (nome do schema) **e** `empresa_id` (PK da `Empresa` no `public`, nunca reaproveitada; o tenant `public` também tem linha em `Empresa`). Nome de schema pode voltar a existir depois que uma empresa cancelada é apagada (`AUD-08`); o `empresa_id` não volta.
- `comum.autenticacao` tem uma função única `conferir_empresa(token)` que exige `schema == connection.schema_name` e `empresa_id == connection.tenant.pk`. Claim ausente ou diferente → 401 `nao_autenticado`.
- Ela é chamada pela classe de autenticação do DRF **e** pelos serializers próprios de obter, renovar, verificar e sair, que substituem os do simplejwt. Os serializers conferem a empresa **antes** de consultar a blacklist ou gravar `OutstandingToken`. As views padrão do simplejwt não são montadas em nenhum urlconf.

### 2. Token de suporte é outro tipo de token

- `token_type = "suporte"`, sem refresh, `exp` = `AcessoSuporte.fim`. Claims: `schema`, `empresa_id`, `acesso_suporte_id`, `permissao`. Sem `user_id`.
- A autenticação reconhece o tipo e **nunca** busca `contas.Usuario` no schema da empresa: monta um `AtorSuporte` (objeto em memória, não é model) com o nome do usuário da plataforma, que age com o alcance de um administrador em todas as filiais.
- A cada requisição confere no `public`: `AcessoSuporte` com status `ativo`, `fim` no futuro, da mesma `empresa_id`, e `Empresa.suporte_bloqueado = False`. Qualquer falha → 401 `{ "codigo": "PLT-07" }`.
- "Só ver" é uma **lista de rotas permitidas**, não "todo GET": cada view marca `suporte_somente_leitura = True` para ficar acessível. Ficam de fora, mesmo sendo GET: exportações (`AUD-07`), geração de URL assinada de documento e foto (`AUD-05`) e dados pessoais completos de cliente (`AUD-04`). Sem a marca → 403 `{ "codigo": "PLT-07" }`.
- O token de suporte é recusado nas rotas de autenticação e em qualquer rota da plataforma.

### 3. Duas etapas com JWT

- `Usuario.exige_2fa` deixa de ser campo e passa a ser propriedade derivada: verdadeiro para todo usuário do `public` (`PLT-08`), para os perfis `administrador` e `financeiro` (`USR-02`), quando `ConfiguracaoEmpresa.exige_2fa_todos` está ligado, e para quem ativou um dispositivo por conta própria.
- Login em duas chamadas: `entrar` (e-mail e senha) devolve tokens só para quem não precisa de 2 etapas. Para os demais, devolve um token `token_type = "pre_2fa"` (5 min, sem refresh, com `schema` e `empresa_id`) que só é aceito em `auth/2fa/verificar/` e, para quem ainda não tem dispositivo, em `auth/2fa/configurar/`. A tela de login da plataforma, que pede e-mail, senha e código num formulário só, envia os três de uma vez e o backend faz as duas etapas na mesma chamada.
- Tokens finais levam a claim `amr`: `["pwd"]` ou `["pwd", "otp"]`. A autenticação recusa com 401 `{ "codigo": "2fa_obrigatorio" }` token sem `"otp"` de usuário que `exige_2fa`. Ligar `exige_2fa_todos` ou promover alguém a administrador ou financeiro derruba, no próximo uso, os tokens sem `otp`.
- O `OTPMiddleware` não é usado na API.

### 4. Django Admin só no `public`, com 2 etapas e pelos serviços

- O Admin é montado só em `PUBLIC_SCHEMA_URLCONF`, no host `admin.<dominio>`, com `django_otp.admin.OTPAdminSite`. Não existe Admin no urlconf da empresa. `django.contrib.admin` sai de `TENANT_APPS` (corrige a tabela da 0011).
- Model de negócio no Admin é só leitura; criar ou mudar algo é por ação ou formulário do Admin que chama o serviço de domínio (ex.: "Criar empresa" chama `plataforma.services.criar_empresa`), o que mantém validação e auditoria.

### 5. Refresh em cookie host-only e API na mesma origem

- O frontend (Next.js) e a API ficam **na mesma origem**: o proxy de cada host manda `/api/` para o Django. Sem CORS: nenhuma origem liberada, nenhum `CORS_ALLOW_CREDENTIALS`.
- No navegador o refresh vai em cookie `__Host-giro_refresh`: `HttpOnly`, `Secure`, `SameSite=Strict`, **sem** `Domain` (host-only), `Path=/` (o prefixo `__Host-` exige `Path=/`; o host-only é o que impede o subdomínio vizinho de ler). `renovar` e `sair` leem o refresh do cookie e exigem o cabeçalho `X-Requested-With: giro`, que formulário de outro site não consegue mandar.
- O access token vai no corpo da resposta e fica só em memória no frontend.

## Consequências

- O contrato de autenticação da plataforma (`docs/api/plataforma.md`) e o futuro `docs/api/contas.md` seguem este fluxo.
- Testes obrigatórios, além dos da 0008: refresh da empresa A recusado no host da B **sem** gravar nada no schema B; token sem `empresa_id` recusado; token de suporte não carrega usuário da empresa e é recusado após `fim`, após bloqueio e em rota sem a marca de "só ver"; token sem `otp` recusado para administrador; Admin inexistente no host da empresa.
- O devops configura o proxy da mesma origem (`/api/` → Django) no Compose e nos ambientes.

## Adendo ao item 2 · 06 dez 2026: link de entrada de uso único (`PLT-07`, T-525 · L0-2)

### Contexto

Até aqui o link de entrada levava o próprio token de suporte no fragmento (`/suporte/entrar#<token>`). Quem tivesse o link entrava, em qualquer navegador, quantas vezes quisesse, até o `fim`, sem nova entrada na auditoria nem novo e-mail ao administrador. O dono do produto decidiu que o link vale para **uma entrada só** (`PLT-07`, "Link de entrada de uso único"). Desenho da Segurança, com duas decisões do dono de 06 dez 2026:

- **(a) Recarregar a aba (F5) encerra a sessão de suporte daquela aba.** Sem cookie e sem renovação: o token continua só em memória.
- **(b) Sem prazo curto para o primeiro uso.** O link vale até ser usado ou até o acesso acabar (`fim`, saída, revogação ou bloqueio), o que vier primeiro.

### Decisão

**1. O link leva um código de entrada, não o token.**
- `abrir_acesso_suporte` gera `codigo = secrets.token_urlsafe(32)`, grava só `hash_do_token(codigo)` (SHA-256, como no convite) e devolve `(acesso, codigo)`. Não emite mais token.
- Campos novos em `AcessoSuporte` (`docs/decisoes/modelo-de-dados.md`, entidade 5): `codigo_entrada_hash` (único, nulo nos acessos de antes), `entrada_usada_em` (momento, nulo) e `token_jti` (texto, nulo).
- O link é `https://<subdominio>.<dominio>/suporte/entrar#<codigo>`. No fragmento, o código não vai ao servidor nem ao proxy (não cai em log de acesso) e a prévia de link de um mensageiro não o queima, porque a prévia não roda JavaScript e o fragmento não chega ao servidor.

**2. A troca do código pelo token é uma rota própria, atômica.**
- `POST /api/auth/suporte/entrar/` com `{ codigo }`, no host da empresa, sem autenticação, sob `recusar_token_de_suporte` e com o limite por IP do login (10 por minuto e 50 por hora).
- Serviço `plataforma.services.trocar_codigo_do_suporte(codigo, empresa_id)`, em `no_publico()`. Gera antes o `TokenSuporte` (que já traz `jti`) e faz **um** `UPDATE` condicional:
  `codigo_entrada_hash = hash` **e** `entrada_usada_em IS NULL` **e** `status = ativo` **e** `fim > agora` **e** `empresa_id = empresa do host` **e** a empresa sem `suporte_bloqueado`, gravando `entrada_usada_em = agora` e `token_jti = jti`.
  - **1 linha:** devolve 200 `{ access }` com aquele token (`exp` = `fim`, como hoje) e grava `suporte.link_usado`.
  - **0 linha:** uma leitura só para escolher a resposta, filtrada pela empresa do host. Se o código é desta empresa e já foi usado: 410 `link_usado` e `suporte.link_reusado`. Em qualquer outro caso (código que não existe, de outra empresa, acesso revogado, encerrado, vencido ou empresa bloqueada antes do uso): 401 `PLT-07` "O acesso de suporte terminou", sem auditoria.
  - Nada de ler, conferir e gravar em passos separados: a corrida entre duas abas se resolve no `UPDATE`, e só uma recebe o token. O `UPDATE` não muda `status`, então não passa por `transicionar`.
  - Código de outra empresa não entra e **não queima**: a condição da empresa está no próprio `UPDATE`.

**3. A sessão de suporte é a mesma de hoje, presa ao `jti` da troca.**
- `TokenSuporte` sem refresh, `exp` = `fim`, só em memória na aba. Claims de hoje mais o `jti` (que o simplejwt já põe).
- `conferir_acesso_suporte` passa a receber o `jti` e confere `jti == AcessoSuporte.token_jti`, além do que já confere. Token sem `jti` ou com outro `jti`: 401 `PLT-07`.
- Por isso, os tokens emitidos antes do deploy morrem no deploy (o `token_jti` deles é nulo), e os acessos abertos antes do deploy não têm código de entrada. Acesso dura no máximo 1 h: quem estiver dentro abre um novo acesso.
- F5, fechar a aba ou abrir o link de novo não recuperam a sessão. O `AcessoSuporte` segue `ativo` até o `fim` (ou até "Sair do suporte", revogação ou bloqueio), mas sem token vivo ninguém o usa. Para voltar, a equipe abre um novo acesso, com motivo, e-mail ao administrador e auditoria.

**4. Auditoria, nas duas (`public` e empresa), categoria `suporte` como os outros eventos do suporte (`AUD-02`, `AUD-03`).**
- `suporte.entrar` continua sendo a **abertura** do acesso (motivo, permissão, fim).
- `suporte.link_usado` (novo): a entrada efetiva, com IP, aparelho e `entrada_usada_em`. Ator: o suporte do acesso.
- `suporte.link_reusado` (novo): a tentativa recusada com 410, com IP e aparelho da tentativa. Ator: o suporte do acesso (o link é dele), com o IP e o aparelho de quem tentou. Aparece na auditoria da empresa com o destaque do suporte (`AUD-03`).
- Código, hash do código e token nunca vão para auditoria, log nem Sentry. O Sentry já não manda corpo de requisição (`comum/sentry.py`); a view não registra o corpo.

**5. Onde o link aparece.** No 201 de `POST /api/plataforma/empresas/{id}/acessos-suporte/` (`url_entrada`, aberto pela tela numa aba nova) e na página de resposta da ação do Django Admin, com `Cache-Control: no-store`. Os dois já mostram o link uma vez; agora ele também só **abre** uma vez.

### Alternativas descartadas

- **Token no link com lista de `jti` já vistos:** a primeira chamada a qualquer rota queimaria o link, e a prévia de link ou um F5 no meio do carregamento queimariam sem entrar. A troca explícita deixa claro o momento do uso.
- **Cookie de sessão de suporte para sobreviver ao F5:** traria de volta um segredo persistido no navegador, que é o que o uso único quer evitar. Recusado pelo dono (a).
- **Prazo curto para o primeiro uso (ex.: 5 min):** recusado pelo dono (b). O `fim` do acesso (até 1 h) já limita.

### Consequências

- Migração em `plataforma` com os três campos e o índice único parcial de `codigo_entrada_hash` (só onde não é nulo).
- `abrir_acesso_suporte` e `url_de_entrada_do_suporte` passam a usar o código; `ConferenciaDeSuporte` ganha o `jti`.
- O frontend troca o código antes de qualquer chamada (`docs/api/contas.md`, "Página de entrada").
- Testes obrigatórios, além dos do item 2: `test_plt_07_link_de_uso_unico`, `test_plt_07_link_corrida`, `test_plt_07_link_de_outra_empresa_nao_queima`, `test_plt_07_link_revogado_antes_de_usar`, `test_plt_07_token_sem_jti_recusado` e `test_plt_07_link_usado_e_reusado_na_auditoria`.
