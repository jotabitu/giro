# Plataforma

**Dono:** arquiteto · **Versão:** 08 dez 2026 (T-525, rodada de planos e preços: listar, criar e editar plano no painel, textos e selo no plano, travas do plano com empresas, preço pela fotografia na compra, no criar empresa, no mudar plano e no agendamento, ADR 0047); 07 dez 2026 (T-525, Cancelamentos: o tempo de casa pelo relógio do domínio e `receita_que_sai.empresas` só com as pagantes, #828; a fatura no painel pelo `id`, porque o `FAT-` se repete entre empresas; leva 2 fechada: ações sobre a empresa com as `acoes`, mudar plano pela tela, criar empresa pela tela, Cancelamentos, contadores e menu, divisão em PRs); 06 dez 2026 (T-525, link de entrada do suporte de uso único, ADR 0013, adendo; levas 1 e 2 do painel: login, menu, Visão geral da `PLT-10`, conferência de empresas, detalhe, acesso de suporte e auditoria; suspender (`PLT-17`), estender o teste (`PLT-18`), faturas de todas as empresas e Cobrar (`PLT-19`); ADR 0046); 30 nov 2026 (T-522 B2: sem o passo e a etapa Preços, ADR 0043; T-236, empresa apagada e compra de quem já foi cliente; T-201, andamento do assistente; T-193; T-183; T-055; T-030) · **App:** `plataforma` (+ `contas` no schema `public`, ADR 0008) · **Regras:** PLT-01, PLT-02, PLT-03, PLT-04, PLT-05, PLT-06, PLT-07, PLT-08, PLT-09, PLT-10, PLT-11, PLT-12, PLT-14, PLT-16, PLT-17, PLT-18, PLT-19, PLT-21, AUD-02, AUD-08, IMP-01, IMP-05 · **ADRs:** 0013, 0029, 0046, 0047 · **Critérios:** `docs/qa/criterios/T-525.md` · **Telas:** Plat-Login, Plat-Login-Recuperar, Plataforma, Plat-Empresas, Plat-Empresa-Detalhe, Plat-Suporte-Acesso, Plat-Auditoria, Plat-Estender-Teste, Plat-Suspender, Plat-Mudar-Plano, Plat-Empresa-Nova, Plat-Empresa-Acoes, Plat-Cancelamentos, Plat-Cobranca, Plat-Fatura, Plat-Cobrar, Plat-Cobrar-Lote, Plat-Planos, Plat-Plano-Novo, Plat-Plano-Editar, Plat-Equipe, Admin-Assinatura, a moldura do assistente (`Onboarding-*`)

Convenções gerais em `docs/api/README.md`. Modelo em `docs/decisoes/modelo-de-dados.md` (itens 1 a 5 e apoio do public).

## Fases

| Fase | O que entra | Tarefa |
| --- | --- | --- |
| 1 (MVP) | login da equipe com 2 etapas, `eu`, convite da equipe por comando, leitura de planos e empresas, serviço `criar_empresa` (chamado pelo Django Admin), uso do plano visto pela empresa e a checagem de limite usada pelos outros apps | T-010 |
| 1 (MVP, decisões de 14 out 2026) | assinatura e cobrança do lado da empresa (`assinatura.md`); faturas de todas as empresas, mudança de ciclo e reativação da `cancelada` pelo Django Admin (seção "Faturas de todas as empresas") | T-184 a T-187 |
| 2 | criar empresa pela tela, estender teste, mudar plano, suspender, editar planos (rodada de planos), equipe interna pela tela, entrar como suporte, a tela `Plat-Cobranca` | T-525, por levas (abaixo) |

Os endpoints da fase 2 já estão descritos para o frontend planejar as telas; o backend só os implementa quando a tarefa existir. Endpoint de fase 2 chamado antes disso responde 404.

**Levas do painel (T-525, `docs/plano-painel-plataforma.md`).** A fase 2 da plataforma entra por levas:

| Leva | O que entra neste contrato | Seções |
| --- | --- | --- |
| 0 | ações "Entrar como suporte" e "Mudar plano ou ciclo" no Django Admin (#766, #771) | "Abrir o acesso de suporte pelo Django Admin", "Faturas de todas as empresas" |
| 1 | login do painel, moldura e menu, Visão geral (`PLT-10`), Empresas, Detalhe (leitura), Entrar como suporte, Auditoria. Só o Dono usa, mas as telas seguem o `pode` e as `acoes` que a API manda | "Painel da plataforma · leva 1" e as notas "Leva 1" em Empresas e no acesso de suporte |
| 2 | estender teste (`PLT-18`), suspender (`PLT-17`), reativar, mudar plano e criar empresa pela tela; faturas de todas as empresas e Cobrar (`PLT-19`); Cancelamentos, só leitura (`PLT-06`, `PLT-10`) | "Painel da plataforma · leva 2", "Ações sobre a empresa", "POST empresas/", "Faturas e cobrança · leva 2" e "Cancelamentos · leva 2" |
| planos (08 dez 2026, antes do resto da leva 3) | listar, criar e editar plano; o preço que a pessoa viu vale na compra, no criar empresa, no mudar plano e no agendamento (`PLT-05`, ADR 0047) | "Planos" |
| 3 e 4 | equipe, implantações, notas, finanças e configurações | contrato de cada leva, quando ela for liberada |

## Funções e permissões (PLT-09)

A API devolve em `eu.pode` o que a pessoa pode fazer; o frontend usa isso para mostrar ou esconder menu e botões (`USR-05`), sem repetir a tabela abaixo.

| Permissão (`pode.*`) | Dono | Suporte | Financeiro | Sucesso |
| --- | --- | --- | --- | --- |
| `ver_empresas` | sim | sim | sim | sim |
| `entrar_como_suporte` | sim | sim | — | sim |
| `estender_teste_e_mudar_plano` | sim | — | — | sim |
| `cobranca_e_faturas` | sim | — | sim | — |
| `suspender_empresa` | sim | — | sim | — |
| `planos_e_precos` | sim | — | — | — |
| `equipe_interna` | sim | — | — | — |
| `criar_empresa` (leva 2) | sim | — | — | — |
| `demandas` (T-543, `PLT-24`) | sim | sim | sim | sim |
| `configurar_github` (T-543, `PLT-28`) | sim | — | — | — |

`criar_empresa` é chave nova da leva 2. A `PLT-09` não dá a criação de empresa a outra função ("Dono: tudo"), e a tela precisa saber se mostra "Criar empresa".

Sem a permissão: 403 `{ "codigo": "PLT-09", "mensagem": "Sua função não permite esta ação" }`.

---

## Autenticação da equipe (fase 1)

Base: `admin.<dominio>/api/plataforma/auth/`. 2 etapas obrigatórias para todos (`PLT-08`). Fluxo, claims e cookie na ADR 0013.

**Tokens.** O access vai no corpo e fica só em memória no frontend. O refresh vai no cookie `__Host-giro_refresh` (`HttpOnly`, `Secure`, `SameSite=Strict`, host-only, `Path=/`) e nunca aparece no corpo. `renovar` e `sair` exigem o cabeçalho `X-Requested-With: giro`. Todo token leva `schema`, `empresa_id`, `sid` (sessão, ADR 0014) e `amr`; aqui é sempre `amr: ["pwd", "otp"]`. Sessão encerrada ou revogada responde 401 `{ "codigo": "sessao_encerrada" }` já na requisição seguinte.

### POST /api/plataforma/auth/entrar/
Público.
Corpo: `{ email, senha, codigo }` (6 dígitos do autenticador) **ou** `{ email, senha, codigo_recuperacao }` ("Perdi o acesso ao autenticador"). A tela manda os três campos juntos; o backend faz as duas etapas na mesma chamada.
200 (e o cookie do refresh):
```json
{
  "access": "<jwt>",
  "usuario": { "id": 1, "nome": "Você", "email": "dono@girolocadoras.com.br", "funcao": "dono",
               "pode": { "ver_empresas": true, "entrar_como_suporte": true, "...": true } }
}
```
200 `{ "etapa": "configurar_2fa", "token_pre_2fa": "<jwt, 5 min>" }`: senha certa, mas a pessoa ainda não tem autenticador (ex.: dono criado por comando). O frontend segue para `2fa/configurar/`.
400 `validacao`: `email` ou `senha` faltando.
401 `{ "codigo": "credenciais_invalidas", "mensagem": "E-mail, senha ou código incorretos" }`: a resposta não diz qual dos três errou. Quem tem autenticador e não manda código recebe este 401, com a senha certa ou errada (T-058).
429 `{ "codigo": "PLT-08", "mensagem": "Acesso bloqueado por 15 minutos depois de 3 códigos errados", "detalhes": { "tentar_de_novo_em": "..." } }`: o 3º código errado bloqueia e grava evento de segurança na auditoria do `public`. A 5ª senha errada (ou sem código) também bloqueia, com a mensagem "Acesso bloqueado por 15 minutos depois de 5 senhas erradas". Enquanto o bloqueio vale, nem a senha é conferida.
429 `{ "codigo": "muitas_requisicoes", "mensagem": "Muitas tentativas seguidas. Espere um pouco e tente de novo.", "detalhes": { "tentar_de_novo_em_segundos": 42 } }` e cabeçalho `Retry-After`: limite de requisições, 10 por minuto e 50 por hora por IP e por e-mail. `convites/`, `renovar`, `sair` e `2fa/` têm 30 por minuto por IP. As taxas ficam em `REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]`; o limite no proxy (S-17) é do devops e soma a este.
403 `{ "codigo": "usuario_inativo" }`: convite pendente ou desativado.
Auditoria: `seguranca`, `usuario.entrar` (sucesso) e `usuario.entrar_falhou` (com IP e aparelho).
Regras: PLT-08.

### POST /api/plataforma/auth/2fa/configurar/
Aceita só `Authorization: Bearer <token_pre_2fa>`.
200: `{ "otpauth_uri": "otpauth://totp/Giro:<email>?secret=<...>&issuer=Giro" }`. O frontend mostra o QR code a partir da URI. Chamar de novo troca o segredo (dispositivo ainda não confirmado).

### POST /api/plataforma/auth/2fa/verificar/
Aceita só `Authorization: Bearer <token_pre_2fa>`. Corpo: `{ codigo }`.
200: igual ao `entrar` (access + cookie), mais `"codigos_recuperacao": ["xxxx-xxxx", "..."]` quando o dispositivo acabou de ser confirmado; os códigos só aparecem esta vez.
401 `credenciais_invalidas`; 429 `PLT-08` (mesma contagem de 3 erros, com a linha do usuário travada: tentativas em paralelo passam uma de cada vez).

### POST /api/plataforma/auth/renovar/
Sem corpo; lê o cookie. 200: `{ access }` e cookie novo (refresh rotativo; o anterior vai para a blacklist). 401 se vencido, na blacklist, de usuário inativo ou de outra empresa (`schema`/`empresa_id`).

### POST /api/plataforma/auth/sair/
Sem corpo; lê o cookie. 204. Põe o refresh na blacklist e apaga o cookie.

### GET /api/plataforma/auth/eu/
Qualquer função. 200: o mesmo `usuario` de `entrar`, mais `{ "dois_fatores_ativo": true, "codigos_recuperacao_restantes": 8 }`.

### Convite da equipe

Fase 1: o primeiro dono e os convites saem pelo comando `python manage.py convidar_equipe_plataforma <email> <funcao>`, que imprime o link `https://admin.<dominio>/convite#<token>`. As telas usam os endpoints abaixo desde a fase 1, porque o link do convite abre uma página. A página lê o fragmento, apaga-o da barra de endereço (`history.replaceState`) e guarda o token só em memória, como em `/suporte/entrar#<codigo>`. O fragmento não vai ao servidor nem ao proxy, então o token não cai em log de acesso nem no Sentry (P-09 da T-057, T-072). A API recebe o token sempre no corpo.

**POST /api/plataforma/convites/consultar/** · público
Corpo: `{ token }`. Só lê o convite para a tela.
200: `{ "email": "larissa@girolocadoras.com.br", "nome": "Larissa Melo", "funcao": "suporte", "expira_em": "..." }`
404 `nao_encontrado`; 410 `{ "codigo": "convite_expirado", "mensagem": "Este convite venceu. Peça um novo." }` (7 dias).

**POST /api/plataforma/convites/aceitar/** · público
Corpo: `{ token, senha }`. Senha validada pelos validadores do Django.
200: `{ "etapa": "configurar_2fa", "token_pre_2fa": "<jwt, 5 min>" }`. O convite fica usado; a pessoa só vira `ativo` ao confirmar o código em `2fa/verificar/`. Se o token pré-2FA vencer, ela entra por `entrar` com e-mail e senha e recebe outro.

**Endereço do convite (T-525, ADR 0046, item 3 e adendo de 07 dez 2026).** O link é `https://admin.<dominio>/convite#<token>`. No host admin, `/convite` é a página do painel; no host da empresa, a da locadora. Convite enviado antes com `/plataforma/convite#<token>` continua abrindo: o Next redireciona (308) e o navegador mantém o fragmento. Teste: `test_plt_09_link_do_convite_da_equipe`.

---

## Painel da plataforma · leva 1 (T-525)

Só o Dono usa o painel na leva 1 (decisão 6 da T-525). As rotas e as telas já seguem o `pode` e as `acoes` da API, e as funções da `PLT-09` passam a valer sem mudar contrato quando a leva 3 trouxer a equipe.

### Host, login e sessão (ADR 0046)

- **Onde** (adendo de 07 dez 2026 à ADR 0046): páginas do Next na raiz de `admin.<dominio>` (no desenvolvimento, `admin.localhost`), sem prefixo. `/` é a Visão geral, `/entrar` o login, `/convite#<token>` o convite, e `/empresas`, `/empresas/{id}`, `/empresas/{id}/suporte` e `/auditoria` as outras telas. No host admin, `/plataforma/...` dá 308 para a mesma rota sem o prefixo, e as telas da locadora respondem 404. Em qualquer outro host, `/plataforma/...` responde 404, e `/entrar` e `/convite` são os da locadora. A API continua em `/api/plataforma/`.
- **Painel e Django Admin** (`OTPAdminSite`, ADR 0029):
  - o mesmo `Usuario` do `public`, o mesmo autenticador e os mesmos códigos de recuperação;
  - a mesma contagem de tentativas: 3 códigos ou 5 senhas errados, em qualquer um dos dois, bloqueiam os dois por 15 minutos (`PLT-08`);
  - sessões separadas: o painel usa os tokens daqui, e o Admin usa a sessão do Django. Entrar ou sair de um não mexe no outro;
  - a lista de IPs vale só para `/admin/`; o painel atende qualquer IP;
  - o painel não pede `is_staff`, e nada nele o marca.
- **Fluxo da tela `Plat-Login`:**
  1. Um formulário com e-mail, senha e código chama `POST auth/entrar/`.
  2. **200 com `access`:** vai para `/`, ou para o `?proximo=`. Um `/plataforma` na frente sai (link antigo). Depois disso, o `?proximo=` só vale se, como veio e depois de decodificado, for um caminho que começa com uma barra só, sem `..`, sem `\`, sem caractere de controle, sem `//` e sem `:` em segmento; `/entrar`, `/convite`, `/api/...` e `/_next/...` não valem. Qualquer outro valor é ignorado (ADR 0046, adendo, item 4).
  3. **200 com `etapa: "configurar_2fa"`:** passo "Configure o autenticador". Chama `2fa/configurar/`, mostra o QR code feito no navegador a partir da `otpauth_uri` e pede o código, que vai para `2fa/verificar/`. Os `codigos_recuperacao` aparecem uma vez, e a pessoa confirma que guardou antes de seguir. A tela não guarda nem manda os códigos para lugar nenhum.
  4. **"Perdi o acesso ao autenticador"** (`Plat-Login-Recuperar`) troca o campo do código pelo `codigo_recuperacao`, na mesma chamada. Abaixo, a tela diz "Não tem os códigos? Fale com o Dono da plataforma." (`PLT-08`), sem o e-mail de segurança da referência.
  5. **Erros:** a tela mostra a `mensagem` da API para `credenciais_invalidas`, `PLT-08` (com `tentar_de_novo_em`), `muitas_requisicoes`, `usuario_inativo` e `convite_expirado`.
- **Sessão no frontend** (um cliente próprio, separado do da empresa):
  - ao abrir uma página do painel sem access em memória, chama `POST auth/renovar/` com `X-Requested-With: giro`. Com 200, chama `GET auth/eu/`; com 401, vai para `/entrar?proximo=<caminho>`;
  - 401 `sessao_encerrada` em qualquer rota leva ao login;
  - "Sair" chama `POST auth/sair/` e vai para o login.
- **Recusas que já existem:** token emitido para o schema de uma empresa recebe 401, e o token de suporte recebe 403 `PLT-07` em toda rota daqui.
- **Prazo da sessão do painel** (ADR 0046, item 2, sem a `USR-06`):
  - `POST auth/entrar/` ignora o `aparelho`, se vier;
  - a sessão cai depois de 1 hora sem `renovar` e, em qualquer caso, 12 horas depois do login. O teto absoluto não se estende;
  - passado o prazo, `renovar` responde 401 `sessao_encerrada`;
  - o frontend renova o access enquanto a tela está aberta e em uso, e não renova numa aba esquecida para manter a sessão viva.
- **Trocar a senha ou desativar a pessoa** encerra as sessões do painel e as sessões do Django dela no `public` (Admin).
- **Bloqueio da `PLT-08`:** além do evento, o Dono (todos os `dono` ativos) recebe e-mail a cada bloqueio, no painel ou no Admin, com o e-mail bloqueado, o canal, o IP mascarado (/24) e o fim do bloqueio. Os eventos `usuario.entrar`, `usuario.entrar_falhou` e `usuario.bloqueado` levam `canal: "painel" | "admin"`. Destravar antes dos 15 minutos é só pelo servidor: `python manage.py destravar_login_plataforma <email>`, que zera as duas contagens e grava evento `seguranca`.
- **O login não mostra números da plataforma** (ADR 0046, item 1): nenhuma rota pública manda contagens, e nenhuma página pública mostra o e-mail de alguém da equipe. O painel da esquerda da `Plat-Login` sai sem os "148 empresas, 23 em implantação, 5 chamados".
- **Borda (devops), no host admin inteiro:**
  - `giro_auth` (10 por minuto por IP) em `/api/plataforma/auth/` e `/api/plataforma/convites/`;
  - `X-Robots-Tag: noindex, nofollow`, e `robots.txt` com `Disallow: /`;
  - `frame-ancestors 'none'`, `X-Frame-Options: DENY` e `Referrer-Policy: no-referrer`;
  - `Cache-Control: no-store` em `/api/plataforma/`;
  - o bloco `geo $painel_permitido`, aberto por padrão.

  O layout do grupo `(plataforma)` leva `meta robots noindex`.
- Testes:
  - `test_plt_08_painel_e_admin_contam_as_mesmas_tentativas`;
  - `test_plt_08_token_de_empresa_no_host_admin_401`;
  - `test_plt_08_sessao_do_painel_sem_30_dias` (aparelho ignorado, 1 h sem uso, teto de 12 h);
  - `test_plt_08_trocar_senha_encerra_painel_e_admin`;
  - `test_plt_08_bloqueio_avisa_o_dono`;
  - `test_plt_08_canal_no_evento_de_login`;
  - `test_plt_08_destravar_pelo_servidor`.

### POST /api/plataforma/auth/2fa/reconfirmar/ (ADR 0032, ADR 0046, item 5)

Igual à rota da empresa (`contas.md`, "Reconfirmar as 2 etapas"):
- corpo `{ codigo }` ou `{ codigo_recuperacao }`;
- 200 `{ access }`, só um access novo na mesma sessão (mesmo `sid`), com `auth_time` = agora, sem refresh nem cookie;
- 401 `credenciais_invalidas`; 429 `PLT-08`, com o erro contando na mesma contagem do login;
- auditoria `usuario.reconfirmar_2fa` e `usuario.reconfirmar_2fa_falhou`.

**Ações com 2 etapas recentes:** "Entrar como suporte" (leva 1) e, na leva 2, os `POST` de `suspender`, `reativar`, `estender-teste`, `mudar-plano`, `empresas/` (criar) e `faturas/cobrar-atrasadas/`; na rodada de planos, `POST planos/` e `PATCH planos/{id}/`. Os `GET`, os `simular`, as conferências de CNPJ e subdomínio e o Cobrar de uma fatura só não pedem.
- Sem `otp` no `amr` ou com `auth_time` de mais de 15 minutos, 403 `{ "codigo": "2fa_recente", "mensagem": "Confirme o código do autenticador para continuar." }`.
- A tela não pergunta antes: no 403, pede o código, chama esta rota e repete o mesmo pedido uma vez, sem recarregar.

Teste: `test_plt_08_reconfirmar_na_plataforma`.

### Menu: `navegacao` em `GET auth/eu/`

Como o `eu` da empresa (`contas.md`, "Menu e início"): a API manda o menu pronto, e o frontend só liga cada `chave` à rota e ao ícone. O `eu` da plataforma ganha:

```json
"navegacao": {
  "inicio": { "rota": "/" },
  "menu": [
    { "grupo": null, "itens": [
        { "chave": "visao_geral", "rotulo": "Visão geral", "contador": null },
        { "chave": "empresas", "rotulo": "Empresas", "contador": "empresas" } ] },
    { "grupo": "Configurar", "itens": [
        { "chave": "auditoria", "rotulo": "Auditoria de acessos", "contador": null } ] }
  ]
}
```

- **Quando um item vem:** com a permissão da pessoa e com a tela entregue. A lista das telas entregues é a configuração `GIRO_TELAS_PLATAFORMA` do backend, global, como `GIRO_MODULOS_ATIVOS`; ao fim da leva 1, `visao_geral,empresas,auditoria`. Item sem permissão ou sem tela não vem; nunca vem desabilitado. Grupo vazio não vem.
- **Itens, na ordem do menu novo das telas da T-409:**

| Grupo | `chave` | `rotulo` | Quem vê | `contador` | Leva |
| --- | --- | --- | --- | --- | --- |
| — | `visao_geral` | Visão geral | todas as funções | — | 1 |
| — | `empresas` | Empresas | `ver_empresas` | `empresas` | 1 |
| — | `implantacoes` | Implantações | contrato da leva 3 | contrato da leva 3 | 3 |
| — | `cancelamentos` | Cancelamentos | `cobranca_e_faturas` (`PLT-10`, "Quem vê") | `cancelamentos` | 2 |
| Finanças | `cobranca` | Cobrança das assinaturas | `cobranca_e_faturas` | `cobranca` | 2 |
| Finanças | `financeiro`, `despesas`, `notas` | Financeiro, Despesas, Notas fiscais | contrato da leva 4 | contrato da leva 4 | 4 |
| Configurar | `planos` | Planos e preços | `planos_e_precos` (só o Dono) | — | planos |
| Configurar | `equipe` | Equipe interna | `equipe_interna` | — | 3 |
| Configurar | `auditoria` | Auditoria de acessos | só o Dono (como a rota) | — | 1 |
| Configurar | `configuracoes` | Configurações | contrato da leva 4 (`PLT-20`) | — | 4 |

- **Sem o item "Suporte"** (`PLT-07`, "Sem chamados no Giro"): o menu das telas da T-409 tem "Suporte" com o número de chamados; esse item não existe. "Entrar como suporte" fica no detalhe da empresa.
- No celular, a moldura usa o mesmo `menu`.
- Teste: `test_plt_09_menu_da_plataforma` (o Dono recebe os três itens da leva 1; uma pessoa do Suporte não recebe `auditoria`; item fora de `GIRO_TELAS_PLATAFORMA` não vem).

### GET /api/plataforma/contadores/

Qualquer função. Os números do menu:

```json
{ "contadores": { "empresas": 148 }, "atualizado_em": "2026-10-07T12:00:00Z" }
```

- Vêm só as chaves `contador` dos itens que o `eu` montou para a pessoa, pela mesma função de navegação (`painel.md`, "Contadores e menu andam juntos").
- `empresas` é o `contagens.todas` de `GET empresas/`.
- `cobranca` (leva 2) é o `resumo.atrasadas` de `GET faturas/`: as faturas `atrasada`, de qualquer mês. No exemplo da tela, 6.
- `cancelamentos` (leva 2) é o `contagens.saindo` de `GET empresas/`: as empresas com cancelamento marcado, que "ainda dá para conversar". No exemplo da tela, 2.
- A resposta pode vir de cache de até 60 segundos, por função. O frontend consulta a cada 60 segundos, como o da empresa. Uma ação do painel não limpa o cache: o número se acerta na consulta seguinte.

### GET /api/plataforma/visao-geral/ (`PLT-10`, `IMP-05`)

Funções: todas (`ver_empresas`). Tela `Plataforma`. Lê só o `public` (`Empresa`, `UsoEmpresa`, `FaturaAssinatura`, `FotoMensalPlataforma`); nunca entra no schema de uma empresa. Sem cache.

200 (exemplo da tela, em 07 out 2026):

```json
{
  "mes": "2026-10-01",
  "atualizado_em": "2026-10-07T12:00:00Z",
  "receita_recorrente": { "valor_centavos": 5460000, "empresas_pagantes": 125 },
  "em_teste": { "empresas": 23, "com_primeira_locacao": 8 },
  "inadimplentes": { "empresas": 6, "suspendem_em_3_dias": 2 },
  "cancelamentos": { "no_mes": 2, "taxa_percentual": "1.60" },
  "funil": { "empresas": 23, "etapas": [
      { "etapa": "conta", "rotulo": "Conta", "empresas": 23 },
      { "etapa": "marca", "rotulo": "Marca", "empresas": 19 },
      { "etapa": "filial", "rotulo": "Filial", "empresas": 17 },
      { "etapa": "dados", "rotulo": "Dados", "empresas": 11 },
      { "etapa": "primeira_locacao", "rotulo": "1ª locação", "empresas": 8 } ] },
  "precisam_de_voce": [
    { "codigo": "implantacao_parada", "rotulo": "Implantações paradas", "detalhe": "Há 3 dias ou mais no mesmo passo", "empresas": 5 },
    { "codigo": "fatura_atrasada", "rotulo": "Assinaturas atrasadas", "detalhe": "2 serão suspensas em 3 dias", "empresas": 6 },
    { "codigo": "perto_do_limite", "rotulo": "Perto do limite do plano", "detalhe": "Boas chances de upgrade", "empresas": 3 }
  ]
}
```

Definições. Todas contam só as empresas não apagadas (`apagada_em` nulo), e o "hoje" é o do relógio do domínio (ADR 0021):

| Campo | Conta | Regra |
| --- | --- | --- |
| `mes` | dia 1 do mês de hoje, em `America/Sao_Paulo` | — |
| `receita_recorrente.valor_centavos` | soma do valor mensal da assinatura das empresas `ativa` e `inadimplente`: no mensal, `preco_contratado_centavos`; no anual, o valor da fatura anual ÷ 12 (`PLT-10`). Soma exata, com um arredondamento no total (`ROUND_HALF_UP`). Entra a `ativa` com cancelamento marcado, que ainda é `ativa`; não entram o downgrade agendado nem a fatura da diferença do upgrade, que não é recorrente | `PLT-10` |
| `receita_recorrente.empresas_pagantes` | empresas `ativa` e `inadimplente`, as mesmas da lista Empresas | `PLT-10` |
| `em_teste.empresas` | empresas `em_teste` | — |
| `em_teste.com_primeira_locacao` | dessas, as com o passo `primeira_locacao` marcado | `IMP-01` |
| `inadimplentes.empresas` | empresas `inadimplente` | — |
| `inadimplentes.suspendem_em_3_dias` | dessas, as em que o D+15 da fatura atrasada mais antiga (vencimento + 15 dias) cai entre amanhã e daqui a 3 dias (`PLT-10`) | `PLT-02` |
| `cancelamentos.no_mes` | empresas que viraram `cancelada` no mês (`cancelada_em` no mês, em `America/Sao_Paulo`), sem as que cancelaram no teste sem ter pago a 1ª fatura (`PLT-10`) | `PLT-10`, `PLT-06` |
| `cancelamentos.taxa_percentual` | `no_mes` ÷ `empresas_pagantes` da `FotoMensalPlataforma` do mês × 100, com 2 casas (`ROUND_HALF_UP`), em texto decimal. `null` sem a foto do mês ou com 0 pagantes nela (a tela mostra "—") | `PLT-10`, ADR 0046, item 4 |
| `funil` | empresas `em_teste`; cada etapa conta as que já concluíram aquela etapa do funil, isto é, as que estão numa etapa posterior. Conta = todas; 1ª locação = as da etapa `concluida`, o mesmo número de `com_primeira_locacao` | `IMP-05` (seed: 23 → 19 → 17 → 11 → 8) |
| `precisam_de_voce[].empresas` | empresas cuja `situacao.codigo` (a primeira que vale, tabela de `GET empresas/`) é o `codigo` do cartão. Assim, o número bate com a lista filtrada por `?codigo=`, e o cartão leva a `/empresas?codigo=<codigo>`. Por isso, o cartão `fatura_atrasada` pode ser menor que `inadimplentes.empresas`, quando a inadimplente também marcou o cancelamento (`cancelando` vem antes) | `IMP-05`, `PLT-03` |
| `precisam_de_voce[].detalhe` | `fatura_atrasada`: "N serão suspensas em 3 dias", contado como em `suspendem_em_3_dias` sobre as empresas do cartão (`null` com 0). Os outros têm texto fixo | — |

- **Os três cartões de `precisam_de_voce` vêm sempre**, mesmo com 0, nesta ordem. O cartão "Chamados de suporte abertos" da tela não existe (`PLT-07`, CA-525-03).
- **Quem vê os números financeiros** (`PLT-10`, `PLT-09`): sem `cobranca_e_faturas`, `receita_recorrente`, `inadimplentes` e `cancelamentos` vêm `null`, e o cartão `fatura_atrasada` não vem. Na leva 1, só o Dono entra, e ele vê tudo.
- **A lista "Empresas" da Visão geral** usa `GET empresas/` com a aba escolhida (`?situacao=`) e a ordem `-ultimo_acesso_em`, e mostra as 4 primeiras. Na leva 1, a linha só tem "Abrir".
- **Foto do início do mês** (ADR 0046, item 4): a tarefa `plataforma.fotografar_mes` grava `empresas_pagantes` e `receita_recorrente_centavos` pela mesma função desta rota (`plataforma.selectors.indicadores`). O seed cria a foto do mês da data de referência.
- Testes: `test_plt_10_receita_recorrente` (mensal, anual, cancelamento marcado, apagada fora), `test_plt_10_taxa_de_cancelamento_pela_foto` (2 de 125 = "1.60"; sem foto, `null`), `test_plt_10_foto_do_mes_idempotente`, `test_imp_05_funil_da_visao_geral` (23 → 19 → 17 → 11 → 8), `test_plt_09_visao_geral_sem_numeros_financeiros`.

---

## Painel da plataforma · leva 2 (T-525)

Liberada pelo dono em 07 dez 2026. O Dono usa; as rotas já seguem a `PLT-09` para a leva 3.

### Páginas do painel na leva 2

No host admin, sem prefixo (ADR 0046, adendo de 07 dez 2026):

| Página | Tela | Rotas da API |
| --- | --- | --- |
| `/empresas/nova` | `Plat-Empresa-Nova` | `POST empresas/checar-cnpj/`, `POST empresas/checar-subdominio/`, `POST empresas/`, `GET empresas/pedidos/{chave}/` |
| `/empresas/{id}/estender-teste` | `Plat-Estender-Teste` | `GET` e `POST empresas/{id}/estender-teste/` |
| `/empresas/{id}/mudar-plano` | `Plat-Mudar-Plano` | `GET empresas/{id}/mudar-plano/`, `POST .../simular/`, `POST empresas/{id}/mudar-plano/` |
| `/empresas/{id}/suspender` | `Plat-Suspender` | `GET` e `POST empresas/{id}/suspender/` |
| diálogo no detalhe | "Reativar" | `POST empresas/{id}/reativar/` |
| `/cobranca` | `Plat-Cobranca` | `GET faturas/` |
| `/cobranca/{id}` | `Plat-Fatura` | `GET faturas/{id}/` |
| `/cobranca/{id}/cobrar` | `Plat-Cobrar` | `GET` e `POST faturas/{id}/cobrar/` |
| `/cobranca/cobrar-atrasadas` | `Plat-Cobrar-Lote` | `GET` e `POST faturas/cobrar-atrasadas/` |
| `/cancelamentos` | `Plat-Cancelamentos` | `GET cancelamentos/` |

- No celular, os botões do detalhe ficam no menu de ações (`Plat-Empresa-Acoes-Mobile`), com as mesmas `acoes`.
- Página de ação aberta sem a `acao` correspondente `true` em `GET empresas/{id}/` volta ao detalhe, como a do suporte na leva 1.
- Depois de uma ação com 200, a tela usa o detalhe que vem na resposta, sem recarregar.
- As faturas de `faturas_recentes` no detalhe levam a `/cobranca/{id}` só para quem tem `cobranca_e_faturas`. Para os outros, a linha não é link.

### Menu e contadores

- `GIRO_TELAS_PLATAFORMA` ganha `cobranca` e `cancelamentos`. Cada chave entra no padrão de `config/settings/base.py` no PR de frontend da tela dela, numa linha, para o item não aparecer antes de a página existir.
- O item `cancelamentos` entra no `MENU` de `plataforma/navegacao.py`, entre `empresas` e o grupo "Finanças", com o contador `cancelamentos`. O item `cobranca` já está lá; ganha o contador `cobranca`.
- "Criar empresa", "Estender teste", "Mudar plano", "Suspender" e "Reativar" não são itens do menu.
- Os contadores estão em `GET contadores/`, acima.
- Teste: `test_plt_09_menu_da_leva_2` (o Dono recebe `cancelamentos` e `cobranca` com os contadores; uma pessoa do Sucesso não recebe nenhum dos dois).

### `acoes` do detalhe na leva 2

`GET empresas/{id}/` manda as cinco chaves. Cada uma vem `true` só quando a rota aceitaria o pedido agora, pela função e pelo estado. A empresa apagada tem tudo `false`. As conferências ficam numa função só, `plataforma.selectors.acoes_da_empresa`, a mesma que os serviços usam para recusar, para a tela e a API não discordarem.

| Chave | Função (`pode`) | Estado da empresa |
| --- | --- | --- |
| `entrar_como_suporte` | `entrar_como_suporte` | leva 1: não `cancelada` e suporte não bloqueado |
| `estender_teste` | `estender_teste_e_mudar_plano` | `em_teste`, 1ª fatura não paga, sem cancelamento marcado (`PLT-18`) |
| `mudar_plano` | `estender_teste_e_mudar_plano` | `em_teste` ou `ativa`, sem cancelamento marcado (`PLT-04`, `PLT-06`) |
| `suspender` | `suspender_empresa` | `em_teste`, `ativa` ou `inadimplente` (`PLT-17`) |
| `reativar` | `suspender_empresa` | `suspensa` sem fatura `atrasada`; ou `cancelada` com `apagar_em` depois de hoje e sem fatura `atrasada` (`PLT-06`, `PLT-17`) |

- O detalhe ganha `suspensao`: `null`, ou, na `suspensa`, `{ "motivo": "uso_indevido", "rotulo": "Uso indevido", "desde": "2026-10-28T12:00:00Z" }` (`desde` = `suspensa_em`, `modelo-de-dados.md`; `null` nas suspensas de antes da migração). Os rótulos são "Atraso de 15 dias", "Teste vencido", "Inadimplência" e "Uso indevido". A `situacao` da `suspensa` continua "Suspensa".
- Na `suspensa` ou na `cancelada` com fatura atrasada, `reativar` vem `false`, e o detalhe ganha `reativar_recusa`: "Receba a fatura em atraso antes de reativar.". Nos outros casos, `reativar_recusa` vem `null`. A tela mostra a frase no lugar do botão, como no suporte bloqueado.
- Teste: `test_plt_09_acoes_do_detalhe_na_leva_2`, com uma linha por chave, por função e por estado.

### Auditoria e e-mails da leva 2

| Ação | Evento (`public` e empresa) | Categoria no `public` | E-mail aos administradores |
| --- | --- | --- | --- |
| estender o teste | `empresa.estender_teste` | `financeiro` | sim (`PLT-18`) |
| suspender | `empresa.suspender` | `financeiro` | sim (`PLT-17`) |
| reativar | `empresa.reativar`, com `de: "suspensa" \| "cancelada"` | `financeiro` | não há regra (ponto L2-2 abaixo) |
| mudar plano ou ciclo | `empresa.mudar_plano`, `empresa.mudar_ciclo` ou `empresa.desfazer_ciclo` | `financeiro` | sim, também ao e-mail de cobrança (ponto L2-1) |
| criar empresa | `empresa.solicitar_criacao` (só `public`) e `empresa.criar` | `configuracoes` | o convite do administrador (`USR-01`) |
| cobrar | `fatura_assinatura.cobrar` (só `public`) | `financeiro` | é o próprio envio (`PLT-19`) |

- O ator é a pessoa da equipe (`Usuario` do `public`), com `canal: "painel"`. No Admin, continua `canal: "admin"`.
- Os e-mails saem depois do commit, por tarefa, e nunca levam o `detalhe` nem o `motivo` escrito pela equipe.

### Divisão em PRs da leva 2

O backend vai em **três PRs**, nesta ordem. Cada um com as suas rotas, os testes com o código da regra no nome e o OpenAPI gerado:

1. **Ações sobre a empresa** (`PLT-04`, `PLT-06`, `PLT-17`, `PLT-18`, `PLT-09`): as `acoes` e `suspensao` do detalhe; `estender-teste`, `suspender`, `reativar` (também da suspensa) e `mudar-plano` com o `simular`; o campo `Empresa.suspensao_motivo` e a migração; a chave `criar_empresa` em `pode`. **Criar empresa vai junto, no mesmo PR**: a Segurança aprovou o desenho com os ajustes S1 a S4, já neste contrato.
2. **Faturas e cobrança** (`PLT-14`, `PLT-19`, `PLT-02`): `faturas/`, o detalhe, o Cobrar, o Cobrar todas atrasadas, o contador `cobranca` e o campo `Empresa.aceita_whatsapp`, que o Cobrar e a régua passam a olhar.
3. **Cancelamentos** (`PLT-06`, `PLT-10`): `cancelamentos/`, o item do menu e o contador `cancelamentos`. É pequeno e só lê; pode ir junto com o 2 se o mesmo agente pegar os dois.

**O frontend em paralelo,** a partir deste contrato e do OpenAPI de cada PR, com dados falsos enquanto a rota não chega:
- já: as páginas de ação (estender, suspender, mudar plano, reativar) e o menu de ações do celular, com o 403 `2fa_recente` pelo mesmo reconfirmar da leva 1; `/cobranca` e `/cobranca/{id}`; `/cancelamentos`;
- depois do PR 1: ligar as ações e o detalhe nas rotas reais;
- depois do PR 1: `/empresas/nova` com o acompanhamento do pedido;
- depois do PR 2: Cobrar e Cobrar todas atrasadas.

O frontend pode ir em dois PRs (empresa; cobrança e cancelamentos), cada um depois do backend da sua parte, para o QA conferir com a rota real. Frontend e backend da leva 2 vão para a produção no mesmo lote.

### Pontos da leva 2 que não são do arquiteto

| Ponto | De quem | Padrão neste contrato |
| --- | --- | --- |
| L2-1. Mudar o plano ou o ciclo pela equipe manda e-mail aos administradores? A tela tinha a caixa "Avisar a administradora por e-mail" | dono, pelo Produto | sim, sempre, sem a caixa, com os textos do Produto (#812) em "Mudar plano ou ciclo". Se o dono decidir que não, o PR 1 tira só o envio |
| L2-2. Reativar manda e-mail aos administradores? | dono, pelo Produto | não, como a reativação da cancelada pelo Admin hoje |
| L2-3. "Ficaram após a oferta", a coluna "Oferta · recusou", a frase do cliente e a "Média de 12 meses" da `Plat-Cancelamentos` | dono, pelo Produto | saem: o sistema não grava a oferta vista, nem texto do cliente, e a foto mensal só existe desde a leva 1 |
| L2-4. Criar empresa pelo painel: como a tarefa da fila `banco` prova quem pediu, e o que o pedido guarda do aceite | Segurança | **aprovado em 07 dez 2026** com os ajustes S1 a S4 (PR #813), já em "POST empresas/" |
| L2-5. O Cobrar mostra os e-mails dos administradores e o celular do responsável ao Financeiro | Segurança | **aprovado em 07 dez 2026**, com `destino` `null` quando o WhatsApp não vai |

## Planos

Leitura desde a fase 1. A edição entra na **rodada de planos e preços da T-525** (liberada pelo dono em 08 dez 2026, antes do resto da leva 3). Regras: `PLT-03`, `PLT-04`, `PLT-05`, `PLT-09`, `PLT-11`, `PLT-12`, `PLT-21` (edição de planos, do Produto). Critérios: CA-525-28 a 35. Modelo: ADR 0047.

**Nesta rodada não entram:** o reajuste de quem já assina (`PLT-05`, aviso de 30 dias), desativar ou apagar plano (`ativo` não muda pela tela) e os adicionais (`PLT-03`; `GET adicionais/` não existe e responde 404). A rota `POST planos/{id}/duplicar/` da fase 2 sai: duplicar é abrir o "Novo plano" já preenchido (abaixo).

### Páginas, menu e permissão

| Página | Tela | Rotas da API |
| --- | --- | --- |
| `/planos` | `Plat-Planos` | `GET planos/` |
| `/planos/novo` e `/planos/novo?de={id}` | `Plat-Plano-Novo` | `GET planos/{id}/` (para "Começar de"), `POST planos/` |
| `/planos/{id}/editar` | `Plat-Plano-Editar` | `GET planos/{id}/`, `PATCH planos/{id}/` |

- **Quem:** as escritas e as três páginas são de quem tem `planos_e_precos`, que é só o Dono (`PLT-09`, "Só o Dono mexe em planos"). Sem ela: 403 `PLT-09`. `GET planos/` continua aberto a quem tem `ver_empresas`, como na fase 1.
- **Menu:** o item `planos` ("Planos e preços", grupo "Configurar", antes de `equipe`) vem com `planos_e_precos` e com `planos` em `GIRO_TELAS_PLATAFORMA`. Não tem contador. A chave entra no padrão de `config/settings/base.py` no PR do frontend da tela, como na leva 2. Na tabela do menu ("Menu: `navegacao`"), a linha `planos` passa a ser "`planos_e_precos` · sem contador · rodada de planos".
- **2 etapas recentes:** `POST planos/` e `PATCH planos/{id}/` pedem, com o mesmo 403 `2fa_recente` e o mesmo reconfirmar da leva 1. Os `GET` não pedem.
- **"Ver página de compra"** abre `https://<domínio principal>/compra` numa aba nova. Nenhuma rota nova.
- Testes: `test_plt_09_so_o_dono_edita_planos` (Suporte, Financeiro e Sucesso recebem 403 no `POST` e no `PATCH`), `test_plt_09_menu_com_planos`, `test_plt_08_planos_pedem_2fa_recente`.

### GET /api/plataforma/planos/

`ver_empresas`. Sem paginação (poucos itens). Todos os planos, `ativo` ou não, na `ordem`.

```json
{ "resultados": [
  { "id": 2, "nome": "Profissional", "ativo": true, "a_venda": true, "destaque": true, "ordem": 2,
    "preco_mensal_centavos": 16000, "meses_cobrados_no_anual": 10, "preco_anual_centavos": 160000,
    "limite_veiculos": 150, "limite_filiais": 3, "limite_usuarios": 10,
    "recursos": ["locacoes_vistoria", "contas_receber", "contrato_digital", "vendas_comissoes", "manutencao_despesas", "conciliacao", "relatorios", "recebimento_parceiro", "cobranca_whatsapp"],
    "descricao": "Para locadoras com equipe e mais de uma loja.",
    "inclui": ["Tudo do Essencial, mais despesas", "Pix e boleto automáticos"],
    "a_mais": ["Despesas", "Pix e boleto automáticos", "Até 150 veículos, 3 filiais e 10 usuários"],
    "empresas_no_plano": 71, "atualizado_em": "2026-12-08T12:00:00Z" }
], "proximo": null, "anterior": null }
```

- `limite_*` nulo = sem limite. `preco_anual_centavos` = `preco_mensal_centavos` × `meses_cobrados_no_anual`, calculado pela API. A tela escreve "anual com {12 − meses} meses grátis" a partir dele; com 12, não escreve nada.
- `a_venda` passa a ser o campo do plano. Antes era `ativo e a_venda`. Os planos de hoje estão todos `ativo`, então nada muda para quem já lê.
- `destaque`: o selo "Mais escolhido" da `Compra-Planos` e do card. No máximo um plano tem `true`.
- `descricao`, `inclui`, `a_mais`: os textos da `PLT-11`, que antes ficavam em `catalogo.py` (ADR 0047, item 4). `inclui` é o "O que inclui" da compra e da `Admin-Assinatura`; `a_mais` é o cartão "Precisa de mais veículos ou filiais?" do plano de baixo.
- `empresas_no_plano`: as empresas não `cancelada` com este `plano`, mais as não `cancelada` com este `plano_proximo` (downgrade ou ciclo agendado para ele), mais os `PedidoCompra` em `aguardando_confirmacao`, `confirmado` ou `criando` com este plano (empresas que estão nascendo; parecer da Segurança no #836, B-2). É o `{N}` das travas abaixo. *Antes, contava só o `plano`.*
- `atualizado_em`: vai de volta no `PATCH`.
- Valores de `recursos` (ADR 0024, `PLT-12`): `locacoes_vistoria`, `contas_receber`, `contrato_digital`, `vendas_comissoes`, `manutencao_despesas`, `conciliacao`, `relatorios`, `recebimento_parceiro`, `cobranca_whatsapp`, `suporte_prioritario`, `vitrine` (só o Completo, `VEN-23`, ADR 0044). Os três planos de hoje:

| Plano | `recursos` |
| --- | --- |
| Essencial | `locacoes_vistoria`, `contas_receber`, `contrato_digital` |
| Profissional | os do Essencial, mais `vendas_comissoes`, `manutencao_despesas`, `conciliacao`, `relatorios`, `recebimento_parceiro`, `cobranca_whatsapp` |
| Completo | os do Profissional, mais `suporte_prioritario` e `vitrine` |

- **Rótulos dos módulos na tela** (o card e a lista de liga e desliga): a tela não guarda os rótulos. Eles vêm de `GET planos/` em `"rotulos_recursos": { "locacoes_vistoria": "Locação e vistoria", ... }`, no mesmo nível de `resultados`, com os mesmos nomes do 403 `PLT-12` (`Recurso.label`): "Locação e vistoria", "Contas a receber", "Contrato digital", "Vendas e comissões", "Manutenção e despesas", "Conciliação", "Relatórios", "Pix e boleto automáticos", "Cobrança pelo WhatsApp" e "Suporte prioritário". São os `label` de hoje do enum `Recurso`, mais "Vitrine de vendas" para `vitrine`.

### GET /api/plataforma/planos/{id}/

`planos_e_precos`. Um plano, com os mesmos campos de `GET planos/`, mais `travas`, que a tela usa para mostrar o que não pode ser mudado e por quê:

```json
{ "...": "...os campos acima...",
  "travas": { "empresas": 71,
              "mensagem": "Este plano tem 71 empresas. Para baixar limite ou tirar módulo, crie um plano novo e mude as empresas para ele.",
              "nome": true },
  "mensagem_do_preco": "Preço novo vale só para novas assinaturas. As 71 empresas que já assinam continuam com o preço que contrataram." }
```

- `travas.empresas` = `empresas_no_plano`. Com 0, `travas` vem `{ "empresas": 0, "mensagem": null, "nome": false }`, e tudo fica livre.
- `travas.nome`: `true` quando o nome não pode mudar (abaixo, "Nome").
- `mensagem_do_preco`: a frase da tela de edição, pronta. Com 0 empresas, vem `null`.
- 404 `nao_encontrado`.

### POST /api/plataforma/planos/ · criar

`planos_e_precos`, 2 etapas recentes. Corpo:

```json
{ "nome": "Profissional Plus", "preco_mensal_centavos": 22000, "meses_cobrados_no_anual": 10,
  "limite_veiculos": 300, "limite_filiais": 5, "limite_usuarios": 20,
  "recursos": ["locacoes_vistoria", "contas_receber", "contrato_digital", "manutencao_despesas", "recebimento_parceiro"],
  "descricao": "Para quem passou dos 150 veículos.", "inclui": ["Tudo do Profissional", "Até 300 veículos"], "a_mais": [],
  "a_venda": false, "destaque": false,
  "duplicado_de": 2 }
```

- **201:** `{ "mensagem": "Plano {nome} criado.", "plano": { ...GET planos/{id}/... } }`. A tela volta para `/planos` e mostra a `mensagem`.
- O plano nasce `ativo`, com `ordem` = a maior + 1, e sem nenhuma empresa.
- `duplicado_de` (opcional): o `id` do plano usado em "Começar de". Só vai para a auditoria (`plano.duplicar` em vez de `plano.criar`). A tela preenche o formulário com o `GET planos/{id}/` do plano escolhido, com o nome "{nome} (cópia)", `a_venda` `false` e `destaque` `false` (Produto, 08 dez 2026). A API não copia nada sozinha.
- Validações em "Campos e validações", abaixo.

### PATCH /api/plataforma/planos/{id}/ · editar

`planos_e_precos`, 2 etapas recentes. Corpo: os campos do `POST` que mudam (sem `duplicado_de`), mais `atualizado_em`, obrigatório, o do `GET`.

- **200:** `{ "mensagem": "Plano Profissional salvo.", "plano": { ...GET planos/{id}/... } }` ("Plano {nome} salvo."). Quando o preço mudou e o plano tem empresas, a `mensagem` é a `mensagem_do_preco`.
- **Trava** (parecer da Segurança no #836, B-3): o `PATCH` trava a linha do `Plano` (`select_for_update`) e, com ela travada, confere o `atualizado_em` e as travas e grava. As portas que põem uma empresa no plano (`criar_empresa`, a criação do pedido, `mudar_plano`) também travam a linha do plano escolhido antes de conferir e gravar. Assim, uma empresa não entra no plano entre a conferência das travas e a gravação.
- **409 `plano_mudou`:** o `atualizado_em` não bate. "Este plano mudou depois que você abriu. Abra de novo para ver como ficou." Nada é gravado.
- **409 `plano_com_empresas`** (`PLT-03`, `PLT-12`; decisão do Produto em 08 dez 2026): com `empresas_no_plano` > 0, baixar um limite (inclusive de sem limite para um número) ou tirar um recurso. "Este plano tem {N} empresas. Para baixar limite ou tirar módulo, crie um plano novo e mude as empresas para ele.", com `detalhes: { "empresas": N, "campos": ["limite_veiculos", "recursos"] }`. Nada é gravado. Subir limite e pôr recurso valem na hora para todas as empresas do plano (módulos pela `PLT-12`, limites pela `PLT-03`, no próximo pedido). Sem empresas, tudo é livre.
- Validações em "Campos e validações", abaixo.

**O preço não muda quem já assina (`PLT-05`, ADR 0047).** Mudar `preco_mensal_centavos` ou `meses_cobrados_no_anual` muda só o preço de tabela. Não mexe em `Empresa.preco_contratado_centavos`, em `preco_proximo_centavos` nem em fatura nenhuma, aberta ou não. O preço novo vale para:
- a compra pública e o criar empresa do painel, a partir do pedido seguinte (abaixo, "Preço que muda no meio do caminho");
- a mudança de plano para este plano (`PLT-04`: "O plano novo entra pelo preço de tabela dele"), simulada depois da edição;
- a mudança só de ciclo, pelo preço de tabela do dia (decisão do Produto em 08 dez 2026, como hoje, `preco_no_ciclo`).

Não valem para o preço novo: a fatura do período, a volta da pausa, a reativação da `cancelada` e da `suspensa` (a mesma assinatura, pelo `preco_contratado_centavos`), nem o downgrade ou o ciclo já agendados (pelo `preco_proximo_centavos`). A empresa `em_teste` também não muda: a 1ª fatura já nasceu com o preço contratado.

### Campos e validações

Erros de campo em 400 `validacao`, com `detalhes` por campo, como no resto da API. Os textos de cada campo estão nos CA-525-28 a 35 (Produto).

| Campo | Regra |
| --- | --- |
| `nome` | obrigatório, 1 a 40, texto público (abaixo), único sem diferença de maiúscula, acento ou espaço nas pontas ("Já existe um plano com esse nome."). Ver "Nome", abaixo |
| `preco_mensal_centavos` | inteiro de 100 a 10.000.000 (R$ 1,00 a R$ 100.000,00) |
| `meses_cobrados_no_anual` | inteiro de 1 a 12 |
| `limite_veiculos`, `limite_filiais`, `limite_usuarios` | `null` (sem limite) ou inteiro de 1 a 100.000 |
| `recursos` | lista sem repetição, só valores do enum (ADR 0024), sempre com `locacoes_vistoria`, `contas_receber` e `contrato_digital` (`PLT-11`, `PLT-12`, `PLT-21`). Sem algum deles: "Locação e vistoria, Contas a receber e Contrato digital estão em todo plano." |
| `descricao` | até 120, texto público (abaixo) |
| `inclui`, `a_mais` | listas de até 8 textos, cada um de 1 a 120, texto público (abaixo) |
| `a_venda` | bool. `true` pede `descricao` e `inclui` não vazios (a `Compra-Planos` mostra os dois, `PLT-11`) |
| `destaque` | bool. `true` só com `a_venda` `true`. Ligar num plano tira do outro na mesma transação, e a auditoria grava os dois |
| `ordem` | inteiro de 1 a 100. Não precisa ser única: o desempate é o `id` |
| `ativo`, `id`, `preco_anual_centavos`, `empresas_no_plano`, `travas` | ignorados se vierem |

- **Texto público** (`nome`, `descricao`, `inclui`, `a_mais`; parecer da Segurança no #836, B-1): vão à página de compra, à `Admin-Assinatura`, aos e-mails e ao PDF da fatura. A API tira os espaços das pontas, normaliza em NFC e só então conta os caracteres. Recusa caractere de controle C0 e C1 (`\x00-\x1f`, `\x7f-\x9f`, inclusive o NEL), `U+2028`, `U+2029` e os controles bidi (`U+202A` a `U+202E`, `U+2066` a `U+2069`). Um validador só, `validar_texto_publico`, em `plataforma.models`, que `validar_nome_sem_quebra` passa a chamar. Nenhum template usa `|safe` com esses textos, e o frontend nunca os põe por `dangerouslySetInnerHTML`. Em `metadata` ou JSON-LD, eles entram por `JSON.stringify`.
- **Tirar da venda** (`a_venda` `false`; decisão do Produto em 08 dez 2026): ninguém novo entra no plano, nem pela compra nem pela equipe (`Criar empresa` e `Mudar plano` oferecem só `a_venda` mais o plano atual da empresa, como hoje com o Completo). Quem já está continua, com o mesmo preço contratado, e pode mudar de plano normalmente. O downgrade ou o ciclo já agendados para ele continuam. Desligar o `a_venda` tira o `destaque`.
- **Último plano à venda:** tirar da venda o único plano com `a_venda` é recusado com 409 `ultimo_a_venda`, "Deixe pelo menos um plano na página de compra.".
- **Nome:** muda só enquanto `empresas_no_plano` é 0 (`travas.nome`). Com empresas, 409 `plano_com_empresas`, "O nome não muda com empresas no plano.". O nome vai nas faturas, nos e-mails e no endereço da compra (`?plano=profissional`, `codigo_do_plano`). O Essencial também tem o nome travado, porque a oferta do cancelamento o procura pelo nome (`PLT-06`, `PLANO_DA_ALTERNATIVA`).

### Auditoria

Só no `public`, categoria `configuracoes`, regra `PLT-11`, ator a pessoa da equipe, `canal: "painel"`, com IP e aparelho (`AUD-01`), como os outros eventos do painel:

| Ação | Evento | `antes` e `depois` |
| --- | --- | --- |
| criar | `plano.criar` | `depois` com todos os campos |
| criar com "Começar de" | `plano.duplicar` | idem, mais `duplicado_de` |
| editar | `plano.editar` | só os campos que mudaram. Preço em centavos |
| o selo que saiu de outro plano | `plano.editar` no outro plano | `destaque` |

Nenhum e-mail sai: o preço de quem assina não muda. O histórico do preço é este evento (ADR 0047, item 3). O Django Admin continua mostrando o `Plano` só para leitura.

### Preço que muda no meio do caminho (ADR 0047)

O preço que a pessoa viu é o que vale. Cada porta confere esse preço e guarda o valor:

- **Compra pública** (`compra.md`, `POST pedidos/`): o corpo ganha `preco_centavos`, o preço do plano no ciclo escolhido que a `Compra-Checkout` mostrou. Diferente do de agora: 409 `{ "codigo": "preco_mudou", "mensagem": "O preço do plano {plano} mudou para {valor}. Confira antes de continuar.", "detalhes": { "mensal_centavos": ..., "anual_centavos": ... } }`. Nenhum pedido é criado, e a tela recarrega o catálogo. O pedido grava `preco_centavos`, e a empresa nasce com ele em `preco_contratado_centavos`, mesmo se o preço mudar até a confirmação do código. Plano tirado da venda entre o pedido e a confirmação: o pedido já aceito segue e cria a empresa. O catálogo da compra passa de `max-age=300` para `max-age=60`.
- **Criar empresa pelo painel** (`POST empresas/`): o mesmo `preco_centavos` e o mesmo 409, gravado no mesmo `PedidoCompra`. A tela manda o preço que mostrou, o de `GET planos/`.
- **Mudar plano** (empresa, `assinatura.md`; painel, "Mudar plano ou ciclo"): o corpo do `POST` ganha `confirmar_preco_centavos` = `preco_novo_centavos` do simular. Diferente do de agora: o mesmo 409 `valor_mudou`, com `detalhes.preco_novo_centavos` ao lado de `detalhes.diferenca_centavos`. A tela simula de novo.
- **Downgrade e ciclo agendados:** `Empresa.preco_proximo_centavos` guarda o `preco_novo_centavos` da simulação confirmada. A fatura da virada sai por ele, e `aplicar_mudanca_agendada` o copia para `preco_contratado_centavos`. O e-mail da equipe (L2-1), a `Admin-Assinatura` e o `ciclo_agendado` do painel mostram esse valor.
- **Ler uma vez, conferir e gravar a mesma variável** (parecer da Segurança no #836, M-1): dentro da transação, o serviço lê `preco_no_ciclo(plano, ciclo)` uma vez, compara com o valor do corpo e grava essa mesma variável em `PedidoCompra.preco_centavos` ou em `Empresa.preco_proximo_centavos` (e em `preco_contratado_centavos`, quando vale na hora). Nunca grava o valor do corpo, e não lê a tabela de novo depois da comparação. Os campos do corpo são `IntegerField` estritos: `true`, `"16000"` e `16000.0` dão 400 `validacao`.
- **O agendamento em todas as portas** (M-2): `preco_proximo_centavos` é gravado dentro do serviço `mudar_plano`, e não na view, para valer também no "Mudar plano ou ciclo" do Django Admin (#771), no painel e na `Admin-Assinatura`. `aplicar_mudanca_agendada` grava `preco_proximo_centavos` em `preco_contratado_centavos` e confere se ele é o `valor_centavos` da fatura da virada. Se o valor divergir, a mudança não é aplicada, e o erro vai ao Sentry e à auditoria (`empresa.mudar_plano_divergente`). Uma `CheckConstraint` garante que `plano_proximo` e `preco_proximo_centavos` estão os dois nulos ou os dois preenchidos. Ela entra depois da migração de dados, para que nenhum dos cinco lugares que limpam o agendamento esqueça o preço.
- **Compatibilidade:** `preco_centavos` e `confirmar_preco_centavos` são opcionais no PR 1 do backend, para o frontend que já está no ar não quebrar. Sem eles, a porta usa o preço de agora, como hoje. Os dois passam a ser obrigatórios no PR do frontend que começa a mandá-los, junto com o OpenAPI.

Outros pontos do código que leem o plano e mudam nesta rodada:
- `selectors.primeiro_plano_com` (o aviso "Vendas faz parte do plano Profissional."): passa a olhar só os planos `a_venda`, para não indicar um plano que ninguém pode contratar;
- `catalogo.textos(plano)`, `compra.catalogo_a_venda` e as ofertas da `Admin-Assinatura` passam a ler `descricao`, `inclui`, `a_mais` e `destaque` do plano (ADR 0047, item 4). O serializer do catálogo público tem uma lista fechada de campos: nunca leva `empresas_no_plano`, `travas`, `atualizado_em` nem plano fora da venda.

Testes:
- `test_plt_05_editar_preco_nao_muda_quem_assina`: Profissional de R$ 160,00 para R$ 180,00. A Moto Rápida continua com 16000, e a fatura de 22 nov também. Um pedido novo e a simulação de mudança para ele dão 18000;
- `test_plt_05_preco_novo_nao_muda_o_que_foi_prometido`: preço mudado depois do pedido (a empresa nasce com o do pedido), depois do agendamento do downgrade (a virada usa o agendado) e entre o simular e o confirmar (409 `valor_mudou`);
- `test_plt_05_compra_com_preco_velho_409`;
- `test_plt_12_plano_com_empresas_nao_baixa_limite_nem_tira_modulo` (409, e o subir e o pôr passam);
- `test_plt_11_plano_fora_da_venda_nao_recebe_ninguem` (compra, criar empresa e mudar plano);
- `test_plt_11_um_selo_so`;
- `test_plt_11_textos_do_plano_na_compra` (o catálogo da compra lê os campos novos; a migração copia os de hoje);
- `test_plt_11_ultimo_a_venda`;
- `test_plt_11_nome_travado_com_empresas`;
- `test_plt_11_editar_plano_concorrente` (409 `plano_mudou`);
- `test_plt_11_auditoria_do_plano` (criar, duplicar, editar só com o que mudou, selo nos dois);
- do parecer da Segurança (#836): `test_plt_05_preco_gravado_e_o_lido_na_conferencia` (M-1, com o corpo de tipo errado), `test_plt_05_virada_usa_preco_proximo_e_confere_a_fatura` (M-2, com a `CheckConstraint`), `test_plt_11_texto_do_plano_recusa_controle_e_bidi` (B-1), `test_plt_12_pedido_aberto_trava_o_plano` (B-2). No frontend, o teste "sem HTML cru" da vitrine (`components/vitrine/SemHtmlCru.test.ts`) passa a cobrir `(publico)/compra` e a `Admin-Assinatura`.

### Divisão em PRs da rodada de planos

O backend vai em **dois PRs**, nesta ordem. O 1 precisa entrar antes de o preço poder ser editado:

1. **Preço pela fotografia** (`PLT-05`, `PLT-04`, ADR 0047, itens 1 e 2; critérios M-1 e M-2 da Segurança): `Empresa.preco_proximo_centavos` e `PedidoCompra.preco_centavos`, com as migrações e a `CheckConstraint`; a virada, a geração da fatura e o `ciclo_agendado` pelo preço agendado; `preco_centavos` na compra e no `POST empresas/`, e `confirmar_preco_centavos` nos dois mudar plano, opcionais; o `max-age=60`. Não tem tela nova. Os testes mudam o preço direto no banco.
2. **Planos no painel** (`PLT-11`, `PLT-12`, `PLT-09`, ADR 0047, itens 3 e 4): `descricao`, `inclui`, `a_mais` e `destaque` no `Plano`, com a migração de dados a partir de `catalogo.py`; o catálogo da compra, a `Admin-Assinatura` e o `primeiro_plano_com` lendo o plano; `GET planos/` com os campos novos e `rotulos_recursos`; `GET planos/{id}/`, `POST` e `PATCH`, com as travas, a auditoria e o item `planos` no `MENU`.

**O frontend em paralelo**, a partir deste contrato:
- já: `/planos`, `/planos/novo` e `/planos/{id}/editar`, com dados falsos e o 403 `2fa_recente` pelo reconfirmar da leva 1;
- depois do PR 1: a compra, o criar empresa e os dois mudar plano mandam `preco_centavos` e `confirmar_preco_centavos` e tratam o 409 `preco_mudou` e o `valor_mudou`. Esse PR torna os dois campos obrigatórios no backend (uma linha em cada serializer), para o QA conferir com a rota real;
- depois do PR 2: ligar as três páginas nas rotas reais, mais a chave `planos` em `GIRO_TELAS_PLATAFORMA`.

O frontend vai em dois PRs (preço que muda; telas de planos), cada um depois do backend da sua parte. Os quatro vão para a produção no mesmo lote, e a chave `planos` só entra com as telas.

---

## Empresas

### GET /api/plataforma/empresas/ · fase 1
Funções: todas (`ver_empresas`).
Query: `?situacao=em_teste|com_problema|saindo|ativa`, `?codigo=<situacao.codigo>` (leva 1: um dos códigos da tabela abaixo, para os cartões da Visão geral; código fora da lista, 400 `validacao`), `?plano=<id>`, `?status=<enum da empresa>`, `?busca=` (nome, subdomínio, CNPJ), `?ordem=-ultimo_acesso_em|nome|-criado_em`.
200:
```json
{
  "contagens": { "todas": 148, "pagantes": 125, "em_teste": 23, "ativa": 117, "com_problema": 14, "saindo": 2 },
  "resultados": [
    { "id": 12, "nome_exibicao": "Moto Rápida", "cnpj": "12345678000195", "subdominio": "motorapida", "cidade": "Fortaleza", "uf": "CE",
      "apagada": false, "ja_foi_cliente": false,
      "plano": { "id": 2, "nome": "Profissional" },
      "status": "em_teste",
      "uso": { "veiculos": 86, "limite_veiculos": 150, "filiais": 1, "usuarios": 5 },
      "situacao": { "codigo": "em_teste", "rotulo": "Teste · dia 1", "tom": "info" },
      "ultimo_acesso_em": "2026-10-07T12:12:00Z" }
  ],
  "proximo": "...", "anterior": null
}
```
`situacao` é decidida pela API, na ordem (a primeira que valer):

| `codigo` | Quando | `rotulo` (exemplo) | `tom` | Aba |
| --- | --- | --- | --- | --- |
| `cancelando` | cancelamento marcado: `acesso_ate` preenchido e `status` diferente de `cancelada` (`cancelamento.md`) | "Cancela em 30 out" (dia seguinte a `acesso_ate`) | `alerta` | saindo |
| `suspensa` | `suspensa` | "Suspensa" | `perigo` | com_problema |
| `fatura_atrasada` | `inadimplente` | "Fatura 12 dias atrasada" | `perigo` | com_problema |
| `implantacao_parada` | em teste e 3 dias ou mais no mesmo passo (`IMP-05`) | "Parada no passo 4" | `alerta` | com_problema |
| `perto_do_limite` | algum uso ≥ 90% do limite (`PLT-03`) | "Perto do limite" | `alerta` | com_problema |
| `em_teste` | `em_teste` | "Teste · dia 1" | `info` | em_teste |
| `pausada` | `pausada` | "Pausada até 07 jan" (`pausada_ate`) | `neutro` | — |
| `ativa` | `ativa` | "Ativa" | `sucesso` | ativa |
| `cancelada` | `cancelada` | "Cancelada" ("Dados apagados" com `apagada_em`) | `neutro` | — |

**Empresa apagada** (`AUD-08`, `cancelamento.md`, T-236): `apagada: true`, `nome_exibicao` `null`, `situacao` `cancelada` com o rótulo "Dados apagados", `uso` `null` e `ultimo_acesso_em` `null` (a `UsoEmpresa` saiu). A tela mostra o CNPJ no lugar do nome. `cidade`, `uf` e `subdominio` continuam (o subdomínio fica reservado). `?busca=` acha a apagada pelo CNPJ, enquanto ele existir na linha. `ja_foi_cliente` (`PLT-16`): `true` na empresa criada pela compra de um CNPJ já apagado.

`uso` e `ultimo_acesso_em` vêm de `UsoEmpresa` (resumo no `public`, ver modelo), sem entrar no schema de cada empresa a cada lista.

### GET /api/plataforma/empresas/{id}/ · fase 1
Funções: todas.
200:
```json
{
  "id": 12, "razao_social": "Moto Rápida Locações Ltda", "nome_exibicao": "Moto Rápida", "cnpj": "12345678000195",
  "subdominio": "motorapida", "endereco_acesso": "motorapida.girolocadoras.com.br", "cidade": "Fortaleza", "uf": "CE",
  "responsavel": { "nome": "Mariana Costa", "email": "mariana@motorapida.com.br", "telefone": "85998124410" },
  "cliente_desde": "2026-10-07", "apagada": false, "ja_foi_cliente": null,
  "plano": { "id": 2, "nome": "Profissional" }, "ciclo": "mensal", "preco_contratado_centavos": 16000,
  "status": "em_teste", "situacao": { "codigo": "em_teste", "rotulo": "Teste · dia 1", "tom": "info" },
  "teste": { "inicio": "2026-10-07", "fim": "2026-10-21", "dias_restantes": 14 },
  "uso": {
    "veiculos": { "usado": 86, "limite": 150, "aviso": false },
    "filiais":  { "usado": 1,  "limite": 3,   "aviso": false },
    "usuarios": { "usado": 5,  "limite": 10,  "aviso": false }
  },
  "implantacao": {
    "etapa_funil": "dados", "concluidos": 5, "total": 9,
    "passos": [ { "passo": "conta", "rotulo": "Conta e acesso", "concluido_em": "2026-10-07" },
                { "passo": "contrato", "rotulo": "Contrato", "concluido_em": null, "observacao": null },
                { "passo": "equipe", "rotulo": "Equipe", "concluido_em": "2026-10-07", "observacao": "4 convites" } ]
  },
  "locacoes_total": 0,
  "suporte_bloqueado": false,
  "faturas_recentes": [ { "id": 4, "codigo": "FAT-0001", "vencimento": "2026-10-22", "valor_centavos": 16000, "status": "aberta", "observacao": "1ª cobrança após o teste" } ],
  "acoes": { "entrar_como_suporte": true, "estender_teste": true, "mudar_plano": true, "suspender": true, "reativar": false }
}
```
- `contagens` (conferido na T-055 com a T-010): `em_teste` e `ativa` contam o **status** da empresa; `com_problema` e `saindo` contam a **aba da situação** da tabela acima. Por isso uma empresa em teste com implantação parada conta em `em_teste` e em `com_problema`. `pagantes` = `ativa` + `inadimplente` (`PLT-10`, decisão do dono de 06 dez 2026; antes era todas menos as `em_teste`), por isso `todas`, `pagantes` e `em_teste` podem não somar. O filtro `?situacao=` segue a mesma regra de cada chave.
- `fatura_atrasada` sai com os dias da fatura atrasada mais antiga ("Fatura 12 dias atrasada") quando as faturas existirem (T-184); antes, "Fatura atrasada", sem os dias.
- `implantacao_parada` conta os 3 dias desde que a empresa chegou à etapa atual do funil (`IMP-05`); o rótulo "Parada no passo N" usa o primeiro dos 9 passos ainda aberto.
- `teste.fim` e o vencimento da 1ª fatura seguem `PLT-01`: teste de 07 a 21 out, 1ª fatura vence em 22 out (dia seguinte ao fim). `dias_restantes` = `teste.fim` − hoje (em 07 out: 14). Só a empresa `em_teste` tem dias de teste: nas outras, `dias_restantes` vem `null` e a tela não mostra o bloco; `inicio` e `fim` continuam, como história (achado do QA na leva 1, T-525).
- `cliente_desde` é o dia em que a empresa foi criada, em `America/Sao_Paulo`. O seed grava nas empresas o dia do relógio do seed (Moto Rápida 07 out, Roda Vida 17 jul, Pedalada 02 ago...), e não o dia em que o seed rodou.
- `locacoes_total` é o total de locações confirmadas da empresa (toda locação que saiu do rascunho, até a cancelada), em `UsoEmpresa`. A mesma confirmação que marca o passo `primeira_locacao` (`IMP-01`) soma 1 (`contar_locacao`), e a tarefa noturna `plataforma_recalcular_uso` corrige contando no schema. Por isso o detalhe e a Visão geral (`com_primeira_locacao`, `IMP-05`) não se contradizem.
- **Empresa apagada** (T-236): `razao_social`, `nome_exibicao`, `responsavel` e `implantacao` vêm `null`; `uso` `null`; `cnpj`, plano, ciclo, preço, datas, `cidade` e `uf` continuam; `faturas_recentes` continua (as faturas ficam, com o tomador). `acoes` com tudo `false`.
- `ja_foi_cliente` (`PLT-16`): `null`, ou `{ "empresa_id": 12, "apagada_em": "2027-01-20" }` quando a empresa nasceu da compra de um CNPJ já apagado (`Empresa.empresa_anterior`, a apagada mais recente com o mesmo CNPJ). A tela diz "Já foi cliente" com a data.
- `acoes` já combina a função de quem pede com o estado da empresa; o frontend mostra só o que vier `true`.
- Passos da implantação, nesta ordem: `conta`, `marca`, `filial`, `ramo`, `contrato`, `recebimentos`, `importar`, `equipe`, `primeira_locacao` (9). `etapa_funil` é a etapa do funil de `IMP-05` (`conta`, `marca`, `filial`, `dados`, `primeira_locacao`, `concluida`): a primeira etapa do funil cujo passo ainda não foi concluído, com `dados` = passo `importar`. Os passos `ramo`, `contrato`, `recebimentos` e `equipe` contam em `concluidos`, mas não movem o funil.
- **O passo e a etapa Preços saíram** (T-522, ADR 0043, `IMP-05`): o preço é de cada veículo. A migração `plataforma 0017_funil_sem_precos` passa a empresa que estava parada em `precos` para a etapa que o cálculo dá sem ele, com `etapa_implantacao_desde` na hora da migração (ela não cai em "precisam de ajuda" por um passo que não fez). O `"precos"` já marcado em `UsoEmpresa.passos_implantacao` fica guardado e não conta em `concluidos`, `total`, `passos` nem no funil; `registrar_passo_implantacao("precos")` levanta `ValueError`.
- `faturas_recentes`: as 5 faturas mais novas da empresa (`FaturaAssinatura`, T-184), da mais nova para a mais antiga; vazio até a T-184.
- Na fase 1, `acoes` vem com tudo `false` (as ações são da fase 2). O exemplo acima mostra a fase 2.

**Leva 1: conferência da lista e do detalhe com as telas e com o backend** (T-525, `Plat-Empresas`, `Plat-Empresa-Detalhe`):

- **`chamados_abertos` sai** do detalhe (`PLT-07`, "Sem chamados no Giro"; CA-525-03). O cartão "Chamados" da tela sai junto.
- **`acoes.entrar_como_suporte`** liga na leva 1: `true` quando a pessoa tem `entrar_como_suporte`, a empresa não está `cancelada` nem apagada e o suporte não está bloqueado (`suporte_bloqueado`). Com o suporte bloqueado, a tela mostra, no lugar do botão, a frase da recusa: "O administrador da empresa bloqueou o acesso do suporte". As outras `acoes` continuam `false` até a leva 2.
- **`acoes.reativar`** é chave nova (leva 2), porque a ação `reativar` existe (abaixo) e o detalhe não tinha a chave. Até a leva 2, vem `false`.
- **O que falta no backend de hoje** (o contrato já pedia, T-236):
  - a lista não manda `cnpj`, `apagada` nem `ja_foi_cliente`;
  - o detalhe não manda `apagada` nem `ja_foi_cliente`;
  - com a empresa apagada, `nome_exibicao` `null` precisa passar pelos serializers (hoje `CharField` sem `allow_null`);
  - em `GET auditoria/eventos/`, `empresa` não manda `cnpj` nem `apagada` (`auditoria.md`).
- **"Últimas atividades"** (`GET empresas/{id}/atividades/`) fica fora das levas 1 e 2 (decisão do dono, ponto T-525 · P6). A rota lê a auditoria do schema da empresa, com nomes de pessoas da locadora, e depende da revisão da segurança (T-032). O "Ver auditoria" do bloco leva a `/auditoria?empresa=<id>`, que mostra os eventos do `public` daquela empresa.
- **Botões da tela sem regra:** "Exportar" (Empresas), "Oferecer upgrade" e "Ligar" (Visão geral) não têm rota e saem das telas (decisão do dono, ponto T-525 · P12; a exportação da plataforma é da fase 2, `AUD-07`). "Criar empresa" é da leva 2 (`POST empresas/`).
- **Cartão "Saindo · cancelam até 31 out":** a API não manda a data. O cartão fica com "cancelamento marcado", sem data.
- **"Mostrando 8 de 148":** o total é o da aba escolhida, em `contagens`. A paginação continua por cursor.
- Testes: `test_plt_07_acao_entrar_como_suporte_no_detalhe` (bloqueado, cancelada e função sem permissão dão `false`), `test_aud_08_empresa_apagada_na_lista_e_no_detalhe`, `test_plt_07_detalhe_sem_chamados`.

### GET /api/plataforma/empresas/{id}/atividades/ · fase 2
Últimas atividades da empresa (Plat-Empresa-Detalhe). Lê um resumo dos eventos de auditoria do schema da empresa, só das categorias `configuracoes` e `seguranca` e sem dados pessoais. Pendente de revisão da segurança (T-032) antes de implementar.

### POST /api/plataforma/empresas/ · leva 2 (`PLT-01`, `PLT-16`, ADR 0040)
Função: `criar_empresa` (só o Dono). Tela `Plat-Empresa-Nova` ("Para venda feita pela equipe."). Pede 2 etapas recentes (403 `2fa_recente`).

**A criação não acontece na requisição** (ADR 0040, itens 1 e 6). Como o "Criar empresa" do Django Admin (`compra.solicitar_criacao_pelo_admin`), o `POST` grava um `PedidoCompra` em `criando` e enfileira `plataforma.criar_empresa` na fila `banco`. A tela acompanha o pedido. *Antes, este contrato dizia 201 com a empresa pronta, de antes da ADR 0040.*

Corpo:
```json
{ "razao_social": "Motos do Litoral Locações Ltda", "nome_exibicao": "Motos do Litoral", "cnpj": "...",
  "subdominio": "motoslitoral", "cidade": "Fortaleza", "uf": "CE",
  "plano_id": 2, "ciclo": "mensal",
  "administrador": { "nome": "Fernanda Lima", "email": "fernanda@motoslitoral.com.br", "celular": "85998124410",
                     "aceita_whatsapp": true } }
```

- **Campos:** como no checkout da compra (`compra.md`, "POST pedidos/"), sem `forma_pagamento` e sem `aceite_termos`. A tela ganha o campo "Razão social", que vem preenchido pela consulta do CNPJ, e a caixa "Mensagens pelo WhatsApp" do responsável (`PLT-02`, T-387). `cidade` e `uf` são opcionais. `ciclo` é `mensal` ou `anual`, padrão `mensal`; a tela mostra o preço do plano no ciclo escolhido.
- **Planos:** só os à venda (`PLT-11`, catálogo da fase 1). Outro plano, 400 `validacao` com "O plano {nome} ainda não está à venda.". A tela lê a lista de `GET planos/` com `a_venda: true`.
- **Teste grátis:** não se escolhe. A caixa "Começar com teste grátis de 14 dias" sai. A API decide pela situação do CNPJ (`PLT-16`): `nova`, com teste; `ja_foi_cliente`, sem teste, 1ª fatura hoje. A tela mostra o que `checar-cnpj/` disse.
- **Sem o limite diário da compra pública:** o teto de criações por dia e o limite por IP são da rota pública.

**202:**
```json
{ "pedido": { "chave": "3f0c...", "status": "criando" } }
```
A tela vai para o acompanhamento e consulta `GET empresas/pedidos/{chave}/` a cada 2 segundos enquanto o `status` for `criando`.

**Erros:**
- 400 `validacao`, com `campos`: CNPJ que não confere, subdomínio fora do formato ou reservado (abaixo), e-mail ou celular inválido, plano fora da venda, nome vazio.
- 409 `subdominio_em_uso` ("Este endereço já está em uso. Escolha outro."), 409 `cnpj_em_uso` e 409 `fatura_anterior_em_atraso`, com as mensagens da `PLT-16` (abaixo). São conferidos no `POST` e de novo na tarefa; se a situação mudar entre os dois, o pedido vira `falhou` com a mensagem da `PLT-16`, como na compra.
- 403 `PLT-09` e 403 `2fa_recente`.

**Pedido do painel e a tarefa** (ADR 0040, item 10: a fila não prova quem pediu). Ponto L2-4, com o parecer da Segurança:
- `PedidoCompra.origem` ganha o valor `painel`. O pedido guarda `solicitado_por` (o `Usuario` do `public`) e `solicitado_verificado_em` (o `auth_time` do token, que a checagem de 2 etapas recentes já conferiu).
- A tarefa só cria se, no banco, quem pediu ainda é `ativo`, tem a função com `criar_empresa` pela mesma tabela `permissoes.PODE` da view (sem lista copiada), tem autenticador confirmado, e se `solicitado_verificado_em` é de no máximo 15 minutos antes do `criado_em` do pedido (a janela do `2fa_recente`). Assim, um pedido gravado sem passar pela view, pelo shell ou pelo Redis, não é aceito.
- Pedido recusado por quem pediu vira `falhou`, sem criar nada, com evento `seguranca` no `public` com o id do pedido e o motivo (`inativo`, `sem_funcao`, `sem_autenticador` ou `verificacao_vencida`), sem dado pessoal.
- **O corpo não escolhe a origem:** o serializer não aceita `origem`, `solicitado_por`, `solicitado_verificado_em`, `situacao_cnpj` nem `forma_pagamento`. A view grava esses campos a partir de `request.user` e do token. Campo a mais é ignorado, e o pedido fica `painel`.
- O pedido guarda `aceita_whatsapp`, que passa à `Empresa` (abaixo, "Aceite do WhatsApp").
- Auditoria `empresa.solicitar_criacao` (com `origem: "painel"`, quem pediu e `aceita_whatsapp`) e, na tarefa, `empresa.criar` (com `aceita_whatsapp` e quem marcou o aceite: a pessoa da equipe, ou `compra` quando foi o próprio responsável). Prova o consentimento (LGPD, art. 8º, § 2º).

**GET /api/plataforma/empresas/pedidos/{chave}/** · `criar_empresa`. O andamento, no formato de `GET /api/publico/compra/pedidos/{chave}/` (`compra.md`), com duas diferenças:
- **sem convite a mais** (parecer da Segurança, S1, condição): a rota não chama `andamento_do_pedido` como ele está, porque ele chama `_link_de_acesso`, que cria um convite a mais do administrador e grava `acesso_entregue_em` na primeira leitura depois do `pronto`. O andamento do painel não gera convite e não grava `acesso_entregue_em`: a montagem ganha um parâmetro (`com_acesso=False`) ou é uma função separada. O único convite é o do e-mail (`USR-01`). `acessar` não vem na resposta. A tela diz "{nome} recebe um e-mail para criar a senha e seguir o assistente.";
- no `pronto`, vem `empresa.id`, e a tela leva ao detalhe (`/empresas/{id}`).

Pedido de outra origem, ou de mais de 24 horas depois do `pronto`: 404 `pedido_nao_encontrado`.

**POST /api/plataforma/empresas/checar-cnpj/** e **POST /api/plataforma/empresas/checar-subdominio/** · `criar_empresa`. As mesmas conferências da compra (`compra.md`, "POST cnpj/" e "POST subdominio/"), pelas mesmas funções (`compra.checar_cnpj` e `compra.checar_subdominio`), com o mesmo corpo e a mesma resposta. Sem o limite por IP da rota pública; no lugar, um escopo por usuário, como o `cep_usuario`: `checar_empresa_usuario`, 30 por minuto, somando as duas rotas, com 429 `muitas_requisicoes` e `Retry-After` no formato de sempre (S2; o `checar-cnpj/` consulta um serviço de fora, ADR 0039). A tela usa a primeira para preencher razão social, nome, cidade e UF e mostrar o aviso da `PLT-16`, e a segunda para o "disponível" e a sugestão do endereço.

**Aceite do WhatsApp** (`PLT-02`, T-387; vai no PR 2 da leva 2). A `Empresa` ganha `aceita_whatsapp` (booleano, padrão `false`), o aceite do responsável. Hoje o aceite fica só no `PedidoCompra` (`compra.md`), e a régua da assinatura manda WhatsApp a qualquer `responsavel_telefone`, contra a `PLT-02`.
- `criar_empresa` grava o aceite do pedido.
- A migração preenche as empresas que já existem com o `aceita_whatsapp` do pedido que as criou; sem pedido, `false`.
- A régua (D0 e D+3) e o Cobrar só mandam WhatsApp com `aceita_whatsapp` e com telefone.
- Apagar a empresa (`AUD-08`) volta o campo a `false`.
- Teste: `test_plt_02_whatsapp_so_com_aceite`.

Testes da criação pelo painel: `test_plt_01_criar_empresa_pelo_painel` (202, pedido `painel`, empresa em teste com o aceite; `origem: "compra"` no corpo não muda a origem), `test_plt_01_andamento_do_painel_nao_gera_convite` (o pedido `pronto` lido duas vezes: `acesso_entregue_em` continua nulo e há um convite só), `test_plt_01_tarefa_recusa_verificacao_vencida`, `test_plt_01_checar_empresa_limite_por_usuario`, `test_plt_16_criar_pelo_painel_ja_foi_cliente`, `test_plt_09_so_o_dono_cria_empresa`, `test_plt_08_criar_empresa_pede_2fa_recente`, `test_plt_01_tarefa_recusa_pedido_do_painel_sem_dono_ativo`.

As regras abaixo valem para as três portas (compra, Django Admin e painel), porque todas chamam `criar_empresa`. O serviço, numa transação: cria `Empresa` (`em_teste`, `teste_inicio` = hoje, `teste_fim` = hoje + 14, `preco_contratado_centavos` = preço do plano), `Dominio`, o schema (`migrate_schemas` daquela empresa), `UsoEmpresa`, `ConfiguracaoEmpresa` padrão e o administrador como `Usuario` `convite_pendente` com convite por e-mail (`USR-01`). O e-mail sai depois do commit.
Recusas da `PLT-16`: 409 `{ "codigo": "cnpj_em_uso", "mensagem": "Este CNPJ já tem uma assinatura no Giro. Para voltar, fale com a equipe Giro." }`; 409 `{ "codigo": "fatura_anterior_em_atraso", "mensagem": "Há uma fatura em aberto da assinatura anterior. Fale com a equipe Giro para pagar antes de assinar de novo." }` (abaixo).

**CNPJ único só entre empresas não apagadas** (achado B-02 da T-230, T-236): a restrição de `Empresa.cnpj` é parcial, `UniqueConstraint(fields=["cnpj"], condition=Q(apagada_em__isnull=True))`, com um índice comum em `cnpj` para achar as apagadas. Uma empresa apagada e uma nova podem ter o mesmo CNPJ; duas não apagadas, não.

**Compra de quem já foi cliente** (`PLT-16`, decisão do dono de 15 out 2026, T-235; CA-ASS-61 e 62). `criar_empresa`, antes de criar, chama `plataforma.selectors.situacao_do_cnpj(cnpj)`, que devolve uma de quatro situações, nesta ordem:

| Situação | Quando | O que a criação faz |
| --- | --- | --- |
| `em_uso` | há `Empresa` com o CNPJ e `apagada_em` nulo, em qualquer estado (inclusive a `cancelada` nos 90 dias) | recusa com 409 `cnpj_em_uso`; a volta da `cancelada` é pela reativação (`assinatura.md`) |
| `fatura_em_atraso` | há empresa apagada com o CNPJ e alguma `FaturaAssinatura` dela `atrasada` | recusa com 409 `fatura_anterior_em_atraso`; paga a fatura pela 2ª via (baixa pelo webhook, `cancelamento.md`), a compra segue |
| `ja_foi_cliente` | há empresa apagada com o CNPJ, sem fatura atrasada | cria a empresa **sem teste** (abaixo) |
| `nova` | nenhuma linha com o CNPJ (ou o CNPJ já saiu da linha apagada, fim do prazo de guarda) | criação de sempre, com teste |

Sem teste (`ja_foi_cliente`):
- `Empresa` nasce `ativa`, com `teste_inicio` e `teste_fim` nulos, `empresa_anterior` = a apagada mais recente com o CNPJ, `dia_vencimento` = dia de hoje, e subdomínio novo (o antigo continua reservado na linha apagada; pedir o mesmo dá 409 `subdominio_em_uso`).
- A 1ª fatura (`mensalidade`, `aberta`, valor do plano) vence hoje e cobre de hoje até a véspera do mesmo dia no mês seguinte (`proximo_periodo`; no anual, 12 meses). CA-ASS-61: compra em 01 mar 2027 → R$ 160,00 vencendo em 01 mar, "Plano Profissional · 01 mar a 31 mar", e as seguintes todo dia 1.
- A empresa nasce sem forma de pagamento (a compra não pede cartão, ADR 0023). Na `Admin-Assinatura`, `acoes.pagar` vem `true` nessa fatura (vence hoje) e o administrador paga com o `meio`, ou escolhe a forma, que vale para a fatura em aberto (`PLT-13`). Sem pagamento, a régua é a da `ativa`: `inadimplente` em D+1 (`assinatura.md`).
- Sem a linha do teste em `faturas/` (empresa que não passou por teste), com `teste` `null` no detalhe da plataforma e no `GET /api/assinatura/`, e sem os avisos da `IMP-06`, que só olham a `em_teste`. O assistente de implantação é o de sempre.
- Auditoria `empresa.criar` com `ja_foi_cliente` e o `empresa_anterior` (só ids; os dados da empresa vão como "alterado" no `public`, `auditoria.md`).

A tela de compra (`Compra-Checkout`, fase 2, sem rota pública ainda) usa o mesmo `situacao_do_cnpj` para avisar ao reconhecer o CNPJ: `ja_foi_cliente` → "Este CNPJ já usou o teste grátis. A 1ª fatura vence hoje."; as duas recusas com as mensagens acima. No MVP, a equipe cria pelo Django Admin, que mostra o mesmo aviso no formulário e as recusas como erro. Testes `test_plt_16_compra_de_novo_sem_teste` (CA-ASS-61) e `test_plt_16_compra_de_novo_recusada` (CA-ASS-62, os dois casos).
400 `validacao`: subdomínio só aceita `a-z`, `0-9` e `-`, de 3 a 30 caracteres, e não pode ser reservado (`admin`, `www`, `api`, `app`, `suporte`, `status`).
Regras: PLT-01.

### Ações sobre a empresa · leva 2
Todas `POST /api/plataforma/empresas/{id}/<acao>/`, com motivo obrigatório, e respondem 200 com o corpo de `GET /empresas/{id}/` (o `mudar-plano` manda também a `mensagem`, abaixo). Transição fora da tabela de estados → 409 `{ "codigo": "transicao_empresa", "mensagem": "..." }`. Empresa que não existe, ou apagada: 404.

| Ação | `pode` | Corpo | Regra |
| --- | --- | --- | --- |
| `estender-teste` | `estender_teste_e_mudar_plano` (Dono, Sucesso) | abaixo | PLT-18 |
| `mudar-plano` | `estender_teste_e_mudar_plano` (Dono, Sucesso) | abaixo | PLT-04 |
| `suspender` | `suspender_empresa` (Dono, Financeiro) | abaixo | PLT-17 |
| `reativar` | `suspender_empresa` (Dono, Financeiro) | abaixo, da `suspensa` e da `cancelada` | tabela de estados, PLT-06, PLT-17 |

As `acoes` do detalhe dizem quais destas a tela mostra ("Painel da plataforma · leva 2", "`acoes` do detalhe").

**Ordem das conferências**, igual em todas: 403 `PLT-09` (função), depois 403 `2fa_recente` (só nos `POST`), depois 404, depois 400 `validacao`, depois o estado (409 ou 422). A função vem antes para quem não pode nunca ser levado a reconfirmar o código à toa.

**2 etapas recentes** (ADR 0046, item 5): os `POST` de `estender-teste`, `mudar-plano`, `suspender` e `reativar` respondem 403 `2fa_recente`. Os `GET` de opções e o `simular` não pedem. Teste parametrizado pelas seis rotas da leva 2 que pedem (estas quatro, `POST empresas/` e `faturas/cobrar-atrasadas/`), para uma rota nova não sair sem a checagem: `test_plt_08_acoes_da_leva_2_pedem_2fa_recente`.

**Travas:** cada serviço trava a `Empresa` (`SELECT ... FOR UPDATE`), como `mudar_plano` e `reativar_empresa` já fazem. Duas ações ao mesmo tempo na mesma empresa passam uma de cada vez, e a segunda confere o estado que a primeira deixou.

#### Estender o teste · leva 2 (`PLT-18`, CA-525-07 e 08)

**GET /api/plataforma/empresas/{id}/estender-teste/** · `estender_teste_e_mudar_plano`. Monta a tela `Plat-Estender-Teste` com as datas calculadas pela API:

```json
{ "teste_fim": "2026-10-21",
  "opcoes": [
    { "dias": 3,  "novo_fim": "2026-10-24", "primeira_fatura": { "vencimento": "2026-10-25", "valor_centavos": 16000 } },
    { "dias": 7,  "novo_fim": "2026-10-28", "primeira_fatura": { "vencimento": "2026-10-29", "valor_centavos": 16000 } },
    { "dias": 14, "novo_fim": "2026-11-04", "primeira_fatura": { "vencimento": "2026-11-05", "valor_centavos": 16000 } } ],
  "motivos": [
    { "codigo": "implantacao_parada", "rotulo": "Implantação parada" },
    { "codigo": "esperando_dados", "rotulo": "Esperando dados do sistema antigo" },
    { "codigo": "pedido_comercial", "rotulo": "Pedido comercial" },
    { "codigo": "problema_no_giro", "rotulo": "Problema no Giro" } ] }
```

**POST /api/plataforma/empresas/{id}/estender-teste/** · `estender_teste_e_mudar_plano`. Corpo `{ "dias": 7, "motivo": "esperando_dados", "detalhe": "Esperando a planilha de clientes do sistema antigo." }`. `detalhe` é obrigatório, com até 500 caracteres.

- **200:** o corpo de `GET empresas/{id}/`.
- **409 `transicao_empresa`:** a empresa não está `em_teste`, ou a 1ª fatura já foi paga, com a mensagem "Só a empresa em teste, com a 1ª fatura ainda não paga, tem o teste estendido.".
- **Cancelamento marcado:** 409 `transicao_empresa`, com a mesma mensagem (`PLT-18`).
- **400 `validacao`:** `dias` fora de 3, 7 e 14, motivo fora da lista ou detalhe vazio.
- **403 `PLT-09`:** pessoa sem a permissão.

O serviço `plataforma.services.estender_teste`, numa transação, com a `Empresa` travada:
1. `teste_fim` += `dias`.
2. A 1ª fatura passa a vencer em `teste_fim` + 1 dia, que vira o `dia_vencimento` das seguintes (`PLT-01`). O período e a competência são recalculados por `proximo_periodo`, com o mesmo valor.
3. **Fatura já emitida no parceiro:** depois do commit, a tarefa `plataforma_reemitir_fatura` cancela a cobrança antiga no parceiro, com novas tentativas, e emite a nova pelo caminho de sempre se a data de emissão nova (vencimento − 5 dias, `PLT-02`) já chegou. Se ainda não chegou, a emissão diária a pega. Um pagamento da cobrança antiga que chegar antes do cancelamento ainda dá baixa na fatura: o backend guarda o id antigo até o cancelamento ser confirmado.
4. A faixa e os avisos do teste (`IMP-06`) leem `teste_fim` e já saem com o novo fim.
5. Grava o evento `empresa.estender_teste` (regra `PLT-18`, com motivo, detalhe, dias e as datas antes e depois) no `public` e no schema da empresa.
6. Manda o e-mail aos administradores depois do commit (assunto e texto na `PLT-18`, sem o detalhe da equipe).

Sem limite de vezes. Testes: `test_plt_18_estender_teste` (CA-525-07: 21 → 28 out, FAT-0001 em 29 out, re-emitida; uma segunda extensão de 3 dias leva a 31 out e 01 nov) e `test_plt_18_quem_nao_estende` (CA-525-08).

#### Suspender · leva 2 (`PLT-17`, CA-525-04 a 06)

**GET /api/plataforma/empresas/{id}/suspender/** · `suspender_empresa`. Monta a tela `Plat-Suspender`:

```json
{ "motivos": [ { "codigo": "uso_indevido", "rotulo": "Uso indevido" } ],
  "confirmacao": { "nome": "Moto Rápida" } }
```

- Vêm só os motivos que o estado permite: `inadimplencia` só na `inadimplente`; `uso_indevido` na `em_teste`, na `ativa` e na `inadimplente`.
- Em outro estado, 409 `transicao_empresa`.
- "Pedido do cliente" não existe (`PLT-17`).

**POST /api/plataforma/empresas/{id}/suspender/** · `suspender_empresa`. Corpo `{ "motivo": "inadimplencia", "detalhe": "...", "nome_confirmacao": "Moto Rápida" }`.

- **200:** o corpo de `GET empresas/{id}/`.
- **409 `transicao_empresa`:** motivo que o estado não permite (CA-525-06).
- **422 `nome_nao_confere`:** o nome é comparado pela mesma regra do cancelamento (`cancelamento.md`, `nome_confirmacao`).
- **400 `validacao`:** detalhe vazio ou com mais de 500 caracteres.
- **403 `PLT-09`:** pessoa sem a permissão (CA-525-05).

O serviço `plataforma.services.suspender_empresa` grava o estado `suspensa` e um campo novo da `Empresa`, `suspensao_motivo`. Os valores são `atraso` (D+15), `teste_vencido`, `inadimplencia` e `uso_indevido`; a suspensão automática passa a gravar os dois primeiros.

- **`suspensa_em`:** toda entrada na `suspensa` (pela equipe ou automática) grava o momento; sair o limpa.
- **Migração:** as empresas já `suspensa` ganham `teste_vencido` quando nunca pagaram uma fatura e têm `teste_fim`, e `atraso` nos outros casos. Nenhuma ganha `uso_indevido`. Fora da `suspensa`, o campo fica vazio; sair da `suspensa`, por qualquer caminho, o limpa.
- **Cancelamento marcado:** a `PLT-17` não o exclui. A empresa com cancelamento marcado pode ser suspensa, e o cancelamento segue o caso da suspensa (`PLT-06`).

- **Na baixa de uma fatura** (webhook), a volta da `suspensa` para `ativa` na hora só acontece quando `suspensao_motivo` não é `uso_indevido`; com `uso_indevido`, a fatura fica paga e a empresa continua `suspensa`.
- A régua e as faturas continuam, como na suspensão do D+15. O D+15 de uma empresa já suspensa não muda nada.
- O evento `empresa.suspender` (regra `PLT-17`, com motivo e detalhe) vai para as duas auditorias.
- O e-mail aos administradores sai depois do commit, com o assunto e o texto de cada motivo na `PLT-17`, sem o detalhe da equipe. Não há WhatsApp: a caixa "Avisar por e-mail e WhatsApp" da tela sai.

Testes: `test_plt_17_suspender_por_inadimplencia` (CA-525-04: suspensa em 28 out, volta a `ativa` ao pagar), `test_plt_17_uso_indevido_so_volta_por_reativar` (CA-525-05), `test_plt_17_motivos_e_estados` (CA-525-06).

#### Reativar a suspensa · leva 2 (`PLT-17`)

**POST /api/plataforma/empresas/{id}/reativar/** · `suspender_empresa`. Corpo `{ "motivo": "Uso indevido resolvido com a empresa em 08 out." }`, texto obrigatório, até 500 caracteres. Não há tela própria: é um diálogo no detalhe, com o campo do motivo.

O serviço `reativar_empresa` passa a aceitar a `suspensa`; hoje ele só aceita a `cancelada`. As duas origens:

- **Da `suspensa`** (`PLT-17`, "Reativar a suspensa"): vale para qualquer motivo de suspensão. A empresa volta a `em_teste` se hoje ≤ `teste_fim`, senão a `ativa`. Nenhuma fatura nasce nem muda: as faturas e a régua continuaram durante a suspensão. `suspensao_motivo` é limpo.
- **Da `cancelada`** (`PLT-06`): como hoje, dentro dos 90 dias (`apagar_em` depois de hoje), → `ativa`, com a fatura nova da `assinatura.md` ("Mudança de ciclo e reativação pela equipe").

Respostas:
- **200:** o corpo de `GET empresas/{id}/`.
- **409 `fatura_em_atraso`**, "Receba a fatura em atraso antes de reativar.": há fatura `atrasada`, nas duas origens.
- **409 `transicao_empresa`:** a empresa não está `suspensa` nem `cancelada`, ou a `cancelada` já passou do prazo de apagamento.
- **400 `validacao`:** motivo vazio ou longo demais.

Auditoria `empresa.reativar` nos dois lugares, com `de: "suspensa"` (e o `suspensao_motivo` que tinha) ou `de: "cancelada"`, o motivo e quem fez. E-mail aos administradores: ponto L2-2.

Testes: `test_plt_17_reativar_a_suspensa` (uso indevido em teste volta a `em_teste`; depois do fim do teste, a `ativa`; com fatura atrasada, 409) e os da `cancelada` que já existem (`test_plt_06_reativar_no_periodo_pago`, `test_plt_06_reativar_so_com_atrasada_paga`).

#### Mudar plano ou ciclo · leva 2 (`PLT-04`, `PLT-11`, tela `Plat-Mudar-Plano`)

O mesmo serviço do "Mudar plano ou ciclo" do Admin (leva 0), `mudar_plano_pela_equipe`: muda o plano, muda o ciclo e desfaz o ciclo agendado. As recusas e os textos são os da `PLT-04` e da `assinatura.md`; nada é novo aqui, só a porta.

**GET /api/plataforma/empresas/{id}/mudar-plano/** · `estender_teste_e_mudar_plano`. Monta a tela:

```json
{ "empresa": { "id": 12, "nome_exibicao": "Moto Rápida", "status": "em_teste" },
  "atual": { "plano": { "id": 2, "nome": "Profissional" }, "ciclo": "mensal", "preco_contratado_centavos": 16000 },
  "resumo": "Moto Rápida · hoje no Profissional, em teste",
  "ciclo_agendado": null,
  "planos": [
    { "id": 1, "nome": "Essencial", "atual": false,
      "preco_centavos": { "mensal": 13000, "anual": 130000 }, "meses_cobrados_no_anual": 10,
      "limites": { "veiculos": 30, "filiais": 1, "usuarios": 3 },
      "cabe": false, "nao_cabe": "Não cabe: 86 veículos para um limite de 30, 5 usuários para um limite de 3, 1 despesa aguardando aprovação e 2 despesas a pagar." },
    { "id": 2, "nome": "Profissional", "atual": true,
      "preco_centavos": { "mensal": 16000, "anual": 160000 }, "meses_cobrados_no_anual": 10,
      "limites": { "veiculos": 150, "filiais": 3, "usuarios": 10 },
      "cabe": true, "nao_cabe": null } ],
  "aviso": "A empresa está em teste: o plano muda agora, sem cobrança. A 1ª fatura já vem com o valor novo." }
```

- `planos`: os à venda (`a_venda`, `PLT-11`) e o atual, na ordem do catálogo. O Completo não vem enquanto não estiver à venda.
- `meses_cobrados_no_anual`: o mesmo campo de `GET planos/`. É o texto do cartão Anual: "{meses} mensalidades pagam 12 meses · R$ X por ano", com o X vindo de `preco_centavos.anual`.
- `cabe` e `nao_cabe` vêm de `excede_no_plano`, o mesmo cálculo da recusa 422 `PLT-04`: `cabe` é `false` quando algo não cabe. `nao_cabe` lista **tudo** o que não cabe numa frase só (CA-525-14): primeiro os itens acima do limite, na ordem do catálogo (veículos, filiais, usuários), como "{usado} {item} para um limite de {limite}", depois o que está aberto nos módulos que saem (`PLT-12`, os textos de `abertos`), separados por vírgula e com "e" antes do último. Se o plano não aceita a atividade da empresa, a frase é só "Não cabe: o plano {nome} não inclui vendas.". No plano atual e nos que cabem, `null`.
- `ciclo_agendado`: `null`, ou `{ "plano": {...}, "ciclo": "anual", "vale_em": "2026-11-22", "texto": "Ciclo anual agendado a partir de 22 nov." }` (`PLT-04`, "Desfazer o ciclo agendado"). Com ele, a tela abre no ciclo agendado.
- `aviso`: o texto do estado: em teste com a 1ª fatura em aberto, o do exemplo; senão, "O aumento vale na hora e cobra a diferença proporcional. A redução vale na próxima fatura.".
- A tela ganha o seletor de ciclo ("Mensal" e "Anual"). O motivo é um campo de texto, como no Admin; a lista "Pedido do cliente", "Passou do limite", "Oferta de retenção" e "Correção" sai. A caixa "Avisar a administradora por e-mail" sai: o e-mail sai sempre (ponto L2-1, abaixo).
- Na empresa fora de `em_teste` e `ativa`, ou com cancelamento marcado, 409 `transicao_empresa` com a mensagem da `PLT-04` ("Pague a fatura em atraso antes de mudar de plano." ou "Desfaça o cancelamento antes de mudar de plano.").

**POST /api/plataforma/empresas/{id}/mudar-plano/simular/** · `estender_teste_e_mudar_plano`. Corpo `{ "plano_id": 3, "ciclo": "mensal" }`. Não grava nada (ADR 0005) e não pede 2 etapas recentes. Responde como o simular da empresa (`assinatura.md`, "POST /api/assinatura/mudanca-plano/simular/"), pela mesma `simular_mudanca_plano` com `por=POR_EQUIPE`, com dois casos a mais:
- mudança de ciclo: `tipo: "ciclo"`, `vale_em` = a próxima fatura ainda não gerada, `mensagem` "O plano Profissional anual vale a partir de 22 nov.";
- o plano e o ciclo de hoje com um ciclo agendado: `tipo: "desfazer_ciclo"`, `mensagem` "A mudança para o anual será desfeita. A empresa continua no mensal.". Depois de a fatura sair, 409 com "A fatura de 22 nov já saiu no ciclo anual. A mudança não se desfaz mais.".

A tela mostra "Hoje", "Depois" e "Diferença" com `preco_novo_centavos`, `diferenca_centavos`, `fatura_diferenca` e `proxima_fatura`, e a `mensagem`. Ela não calcula nada. As recusas são as do `POST`, abaixo.

**POST /api/plataforma/empresas/{id}/mudar-plano/** · `estender_teste_e_mudar_plano`. Corpo `{ "plano_id": 3, "ciclo": "mensal", "motivo": "Pedido da Mariana por e-mail em 08 out.", "confirmar_valor_centavos": 0 }`. `motivo` é obrigatório, até 500 caracteres. `confirmar_valor_centavos` é o `diferenca_centavos` do simular.

- **200:** `{ "mensagem": "O plano Completo vale agora. A primeira fatura, em 22 out, fica em R$ 899,00.", "empresa": { ...o corpo de GET empresas/{id}/... } }`. A tela mostra a `mensagem` no detalhe. É a única ação que manda a `mensagem`, porque a `PLT-04` tem um texto para cada caso (desfazer o ciclo inclusive).
- **409 `valor_mudou`:** a diferença mudou entre simular e confirmar, com `detalhes.diferenca_centavos`. Nada é gravado; a tela simula de novo.
- **422 `PLT-04`:** o uso não cabe, com os `detalhes` completos (limites, `abertos`, `atividade`), como na `assinatura.md`.
- **422 `mesmo_plano`**, "Este já é o seu plano.": o plano e o ciclo de hoje, sem ciclo agendado.
- **409 `transicao_empresa`:** estado (acima), downgrade já agendado ("Já existe uma mudança agendada para 22 nov. Desfaça antes de escolher outra."), ciclo já agendado ("O ciclo anual já está agendado a partir de 22 nov.") e fatura que já saiu no ciclo agendado.
- **400 `validacao`:** motivo vazio ou longo, ciclo fora de `mensal` e `anual`, plano fora da venda ("O plano Completo ainda não está à venda.").

Efeitos: os de `mudar_plano` (fatura da diferença, agendamento, troca no teste) e a auditoria `empresa.mudar_plano`, `empresa.mudar_ciclo` ou `empresa.desfazer_ciclo`, com o motivo e quem fez.

**E-mail** (ponto L2-1, padrão A; textos do Produto no #812). Sai depois do commit, aos administradores ativos e ao e-mail de cobrança (`destinatarios_da_cobranca`), sem o motivo. Vale também para o "Mudar plano ou ciclo" do Django Admin, que chama o mesmo serviço. Datas como `dia_e_mes` ("22 nov"), valores em reais. Assunto: "A assinatura da empresa {empresa} no Giro mudou". Texto pelo `tipo` da simulação:

| Caso | Texto |
| --- | --- |
| no teste, troca livre | "A equipe Giro mudou o plano da empresa {empresa} para o {plano}. O teste grátis continua até {fim do teste}, e a 1ª fatura, de {valor}, vence em {data}." |
| upgrade com período pago | "A equipe Giro mudou o plano da empresa {empresa} para o {plano}, a partir de hoje. A diferença de {valor}, de {início} a {fim}, vence em {data}. A partir de {próximo vencimento}, a fatura é de {valor do plano}." |
| downgrade | "A equipe Giro agendou a mudança da empresa {empresa} para o plano {plano}, a partir de {data}. Até lá, a empresa continua no {plano atual}." |
| ciclo | "A equipe Giro mudou a assinatura da empresa {empresa} para o ciclo {ciclo}, a partir de {data}. A fatura de {data} será de {valor}." |
| desfazer o ciclo | "A mudança da empresa {empresa} para o ciclo {ciclo agendado} foi desfeita. A assinatura continua no {ciclo atual}, de {valor}." |

A mudança feita pelo próprio administrador na `Admin-Assinatura` não manda este e-mail. Teste: `test_plt_04_equipe_muda_plano_avisa_por_email` (os cinco casos, sem o motivo no texto).

Desfazer o downgrade que o administrador agendou (`DELETE /api/assinatura/mudanca-plano/`) continua só do lado da empresa: a `PLT-04` dá esse desfazer ao administrador, e o painel não tem a rota.

Testes: `test_plt_04_equipe_muda_plano_pelo_painel` (upgrade em teste, CA-ASS-13; downgrade que não cabe, CA-ASS-15), `test_plt_04_equipe_muda_e_desfaz_ciclo_pelo_painel`, `test_plt_11_painel_sem_plano_fora_da_venda`, `test_plt_09_quem_nao_muda_plano`.

### POST /api/plataforma/empresas/{id}/acessos-suporte/ · leva 1 (a rota já existe)
Função com `entrar_como_suporte`. Corpo: `{ motivo, duracao_minutos: 15|30|60, permissao: "ver"|"ver_editar" }`. `motivo` é texto livre, obrigatório, com até 500 caracteres; nele vai o número do chamado de fora, se houver. `chamado_id` sai do corpo (`PLT-07`, "Sem chamados no Giro").
201: `{ "acesso_suporte_id": 31, "fim": "...", "url_entrada": "https://motorapida.girolocadoras.com.br/suporte/entrar#<codigo>" }`. O link leva um **código de entrada de uso único** (`PLT-07`, "Link de entrada de uso único"; ADR 0013, adendo de 06 dez 2026), não o token. O código vai no fragmento da URL, não na query, para não ficar em log; o banco guarda só o hash dele. A página de entrada troca o código pelo token de suporte uma vez (`POST /api/auth/suporte/entrar/`, `contas.md`, "Página de entrada"); aberto de novo, em qualquer navegador, o link mostra "Este link já foi usado. Abra um novo acesso de suporte." e não entra. Sem prazo curto para o primeiro uso: o código vale até ser usado ou até o acesso acabar. O token que sai da troca é do tipo `suporte` (ADR 0013): sem refresh, sem usuário da empresa, vence no `fim`, fica só em memória na aba (recarregar a aba encerra a sessão) e é conferido no `public` a cada requisição, junto com o `jti` da troca. Com permissão `ver`, só as rotas marcadas como "só ver" respondem (sem exportação, URL assinada nem dado pessoal completo).
422 `{ "codigo": "PLT-07", "mensagem": "O administrador da empresa bloqueou o acesso do suporte" }`.
409 `{ "codigo": "empresa_cancelada", "mensagem": "Esta empresa cancelou a assinatura. O suporte não entra." }` (já existe no serviço e faltava aqui).
403 `2fa_recente` (ADR 0046, item 5), antes de qualquer outra conferência; a tela reconfirma e repete. Teste: `test_plt_07_suporte_pede_2fa_recente`.
Efeitos: e-mail aos administradores da empresa na hora; evento `suporte.entrar` nas duas auditorias (a abertura). A entrada efetiva pelo link grava `suporte.link_usado`, e a tentativa de usar de novo, `suporte.link_reusado` (`contas.md`, "Página de entrada").
O código e o token nunca vão para log, auditoria nem Sentry. A resposta 201 sai com `Cache-Control: no-store`.

**Leva 1: tela `Plat-Suporte-Acesso`** (`/empresas/{id}/suporte`, CA-525-03):
- Lê o nome da empresa e as `acoes` de `GET empresas/{id}/`. Sem `acoes.entrar_como_suporte`, a página volta ao detalhe.
- **O motivo é um campo de texto** com a dica "Se houver, o número do chamado.". As opções prontas da referência ("Chamado #1042 · ...", "Ajudar na implantação", "Investigar erro relatado") e o "Detalhe (opcional)" viram esse campo único.
- **O aviso** diz "Os administradores da empresa recebem um aviso por e-mail agora.", porque o e-mail vai a todos os administradores, e não só à responsável da compra.
- **Com 201,** a tela abre `url_entrada` numa aba nova, com `noopener` e `noreferrer`, e mostra o fim do acesso. O link não é guardado no estado da tela, no armazenamento do navegador, no log nem no Sentry. Ele vale para uma entrada só: para entrar de novo (outro navegador, aba recarregada ou fechada), abre-se outro acesso.
- **Erros:** a tela mostra a `mensagem` de 422 `PLT-07`, 409 `empresa_cancelada` e 403 `PLT-09`.
- A tela `Plat-Modo-Suporte` é a faixa do lado da empresa, que já existe (`contas.md`, "Modo suporte").
- Teste: `test_plt_07_acesso_sem_chamado_id`.

### Abrir o acesso de suporte pelo Django Admin · fase 1 (`PLT-07`, T-358)

No MVP, a equipe abre o acesso pelo Django Admin, sem a tela `Plat-Suporte-Acesso` (decisão do dono de 25 out 2026).

- **Onde:** na lista de `Empresa` do Admin, a ação "Entrar como suporte" abre um formulário com:
  - motivo, obrigatório, de preferência o número do chamado;
  - duração: 15, 30 ou 60 minutos;
  - permissão: "Só ver" ou "Ver e editar".
- **O que chama:** `plataforma.services.abrir_acesso_suporte`, o mesmo serviço da rota acima. O operador é o usuário do Admin (`nome` do `AcessoSuporte`). Valem os mesmos efeitos: e-mail ao administrador, evento nas duas auditorias e a recusa `PLT-07` quando a empresa bloqueou o suporte. A recusa aparece como erro no formulário e não cria acesso.
- **O link de entrada** (`url_de_entrada_do_suporte(acesso, codigo)`, com o código de uso único no fragmento, ADR 0013, adendo de 06 dez 2026) aparece **uma vez**, na página de resposta da ação, com `Cache-Control: no-store`. Ali estão o botão "Abrir" (nova aba) e o fim do acesso, com a frase "O link vale para uma entrada só.". Aberto de novo, o link mostra "Este link já foi usado. Abra um novo acesso de suporte.".
  - O link **não** vai para o framework de mensagens do Django, que pode guardar o texto em cookie ou na sessão.
  - O link não vai para log nem para o histórico do Admin (`LogEntry` só com "Abriu acesso de suporte" e o id).
  - Para ter outro link, abre-se outro acesso.
- **Quem:** só o dono, que é quem entra no Admin (ADR 0029, lista de IPs e 2 etapas).
- Teste: `test_plt_07_admin_abre_suporte_pelo_servico`. O teste confere que o acesso foi criado, que saiu o e-mail, que o link não está na sessão nem em `LogEntry` e que a recusa com a empresa bloqueada não cria acesso.

### Faturas de todas as empresas · Django Admin (fase 1)

Até a `Plat-Cobranca` (fase 2), a equipe Giro vê as faturas de todas as empresas pelo Django Admin (`PLT-14`, U13 das decisões de 14 out 2026). Só leitura, no `public`:

- `FaturaAssinatura`: lista com código, empresa (razão social e CNPJ; na fatura com tomador gravado, o tomador dela, `assinatura.md`, "Tomador da fatura"; da empresa apagada sem tomador, "Dados apagados" e o CNPJ), tipo, período, valor, vencimento, status, forma, pago em, tentativas do cartão e situação da nota; filtros por status, tipo, vencimento, forma e "nota pendente"; busca por código, razão social e CNPJ (também os do tomador); filtro "empresa apagada". Na fatura `atrasada` de empresa apagada, o detalhe mostra o `email_cobranca` da fatura e o link da 2ª via da cobrança, para a equipe cobrar à mão (`AUD-08`, `cancelamento.md`). Sem incluir, editar nem apagar: a baixa vem só do webhook, e fatura paga não se edita (`PLT-14`). Ação "Pedir a nota de novo" nas faturas pagas com a nota em `erro` ou pendente (`PLT-15`, `assinatura.md`).
- `Empresa`: ações "Mudar plano ou ciclo" e "Reativar", com motivo obrigatório, que chamam `mudar_plano` e `reativar_empresa` (os mesmos serviços das ações acima) e gravam a auditoria nos dois lugares com o usuário da equipe.
- Quem entra no Django Admin é só o dono (`is_superuser` no `public`); as funções da `PLT-09` valem nas ações pela tela, na fase 2.

### Auditoria da plataforma · leva 1 (tela `Plat-Auditoria`)

A rota já existe e está em `auditoria.md` ("Auditoria da plataforma"): `GET /api/plataforma/auditoria/eventos/`, só o Dono, com `?categoria=`, `?ator=`, o período e `?empresa=`. Conferência com a tela:

- As abas "Tudo", "Acessos de suporte", "Cobrança", "Configurações" e "Segurança" usam `?categoria=`.
- O filtro "Empresa" usa `?empresa=`, que também atende o "Ver auditoria" do detalhe.
- **Lista do filtro "Empresa":** não há rota nova. O campo é uma busca: a tela chama `GET empresas/?busca=<texto>&ordem=nome` (nome, subdomínio ou CNPJ, também a empresa apagada pelo CNPJ) e mostra a primeira página, com `id` e `nome_exibicao` (na apagada, "Dados apagados" e o CNPJ). Quem vê a auditoria (o Dono) já tem `ver_empresas`. Com o `?empresa=<id>` vindo do "Ver auditoria", o nome do chip sai de `GET empresas/{id}/`. Teste: `test_aud_02_filtro_empresa_pela_busca_de_empresas`.
- O filtro "Pessoa" sai até a leva 3, porque não há rota que liste a equipe (`GET equipe/`).
- **Cartões:** `indicadores` já tem os quatro números. Para as linhas "hoje, 08:02" e "ontem", ele ganha `ultimo_login_bloqueado_em` e `ultima_mudanca_de_preco_em` (momentos, ou `null`). A linha "todos com chamado" sai (`PLT-07`).
- "Exportar CSV" sai: a exportação da plataforma é da fase 2 (`auditoria.md`). "Guardado por 5 anos" é a `AUD-02`.
- Teste: `test_aud_02_indicadores_da_plataforma_com_os_momentos`.

---

## Faturas e cobrança · leva 2 (`PLT-14`, `PLT-19`, CA-525-09 e 10)

Função: `cobranca_e_faturas` (Dono e Financeiro), em todas as rotas. Telas `Plat-Cobranca`, `Plat-Fatura`, `Plat-Cobrar` e `Plat-Cobrar-Lote`. Lê só o `public` (`FaturaAssinatura`, `Empresa` e os eventos do `public`). A leitura pelo Django Admin continua como está.

**A fatura no painel é pelo `id`** (pk da `FaturaAssinatura` no `public`). O código `FAT-` é sequencial por empresa (`PLT-14`) e se repete entre empresas: no seed, Pedalada, Vento Sul, Estrada Fácil e Moto Rápida têm todas a FAT-0001. As rotas, as páginas e o lote usam o `id`; o `codigo` vem junto em toda resposta, só para mostrar. A API da empresa (`assinatura.md`) continua por `{codigo}`, que lá é único. Id que não existe: 404.

### GET /api/plataforma/faturas/

Query:
- `?aba=todas|atrasadas|abertas|pagas` (padrão `todas`);
- `?mes=AAAA-MM` (vencimento no mês; padrão, o mês de hoje). A aba `atrasadas` ignora o mês e lista todas as atrasadas (`PLT-14`);
- `?empresa=<id>`;
- `?busca=` (código, razão social, CNPJ, também os do tomador);
- `?forma=cartao|pix_automatico|boleto`;
- `?nota=pendente`.

A fatura `cancelada` só aparece com `?status=cancelada`. Paginação por cursor, ordem `vencimento`, `id`.

**O mês na lista** (`PLT-14`, ponto T-525 · P14): as faturas "do mês" são as que vencem no mês **mais as atrasadas de qualquer mês**. Assim, com `?mes=2026-09`, a aba `todas` e `contagens.todas` trazem as que vencem em setembro e todas as `atrasada` de hoje, também a de outubro. A aba `abertas` e a `pagas` ficam só no mês. `resumo.faturas_do_mes` e `resumo.faturas_pagas` contam só as que vencem no mês. Teste: `test_plt_14_faturas_do_mes_com_as_atrasadas`.

200:

```json
{ "mes": "2026-10-01",
  "resumo": { "recebido_centavos": 4900000, "faturas_pagas": 112, "faturas_do_mes": 125,
              "em_aberto": 7, "atrasadas": 6, "suspendem_em_3_dias": 2,
              "cartao_recusado": 3, "nova_tentativa_amanha": 3 },
  "contagens": { "todas": 125, "atrasadas": 6, "abertas": 7, "pagas": 112 },
  "resultados": [
    { "id": 812, "codigo": "FAT-2209", "empresa": { "id": 31, "nome_exibicao": "Rota Sul Locadora", "cnpj": "...", "apagada": false },
      "plano": { "id": 3, "nome": "Completo" }, "tipo": "mensalidade", "descricao": "Plano Completo · 25 set a 24 out",
      "vencimento": "2026-09-25", "valor_centavos": 89900, "status": "atrasada",
      "forma": "boleto", "forma_rotulo": "Boleto", "cartao_recusado": false,
      "situacao": { "rotulo": "12 dias atrasada", "detalhe": "Suspende em 3 dias", "tom": "perigo" },
      "pago_em": null, "acoes": { "cobrar": true, "recibo": false } } ],
  "proximo": null, "anterior": null }
```

**`resumo`:**
- `recebido_centavos`: soma das faturas pagas com `pago_em` no mês.
- `faturas_pagas` e `faturas_do_mes`: as faturas com vencimento no mês, sem as canceladas.
- `em_aberto`: faturas `aberta`.
- `atrasadas`: faturas `atrasada`, de qualquer mês.
- `suspendem_em_3_dias`: como na Visão geral (`PLT-10`).
- `cartao_recusado`: faturas abertas ou atrasadas com `cartao_recusado_em`.
- `nova_tentativa_amanha`: dessas, as com uma recusa só (`PLT-02`, nova tentativa no dia seguinte).

**`situacao`**, pronta da API:

| `status` | `rotulo` | `detalhe` |
| --- | --- | --- |
| `atrasada` | "N dias atrasada" | "Suspende em N dias" quando o D+15 cai em até 3 dias e a empresa está `inadimplente`; senão, o último marco da régua enviado ("Lembrete D+7 enviado"); senão, `null` |
| `aberta` | "Vence hoje" ou "Vence em N dias" | o marco da régua de hoje ("Lembrete D-3 hoje") ou o último enviado; senão, `null` |
| `paga` | "Paga" | "Paga em 05 out" |
| `cancelada` | "Cancelada" | `null` |

- Os marcos vêm dos eventos `fatura_assinatura.regua` do `public`, que já são a marca de cada envio. Sem a régua rodar (o seed não a roda), a aberta e a atrasada ficam com `detalhe` `null`. O "Suspende em N dias" não depende de evento: sai sempre que a empresa está `inadimplente` e o D+15 cai em até 3 dias.
- `acoes.cobrar` vem `true` na `aberta` e na `atrasada`, menos na fatura de empresa apagada sem cobrança viva (abaixo, "Empresa apagada" do Cobrar); `acoes.recibo` vem `true` na `paga` com `recibo_url`.
- **Empresa apagada:** como no Django Admin, o tomador gravado na fatura, ou "Dados apagados" com o CNPJ.
- Sem "Exportar" (`AUD-07`, fase 2) e sem "Editar régua": a régua é fixa (`PLT-02`, `PLT-20`). O bloco da régua na tela é só leitura.

### GET /api/plataforma/faturas/{id}/

O detalhe da `Plat-Fatura`:

```json
{ "id": 799, "codigo": "FAT-2196", "empresa": { "id": 40, "nome_exibicao": "Vai de Moto", "cnpj": "...", "apagada": false },
  "plano": { "id": 2, "nome": "Profissional" }, "descricao": "Plano Profissional · 05 out a 04 nov",
  "vencimento": "2026-10-05", "valor_centavos": 16000, "status": "paga",
  "pagamento": { "forma": "pix", "forma_rotulo": "Pix", "pago_em": "2026-10-05T12:14:00Z", "recibo_url": "https://..." },
  "nota": { "situacao": "processando", "rotulo": "Processando", "numero": "", "url": "" },
  "historico": [ { "em": "2026-09-25T09:00:00Z", "rotulo": "Fatura criada" },
                 { "em": "2026-10-02T09:00:00Z", "rotulo": "Lembrete D-3 por e-mail" },
                 { "em": "2026-10-05T12:14:00Z", "rotulo": "Paga pelo Pix" } ],
  "acoes": { "cobrar": false, "recibo": true } }
```

- `historico` vem dos eventos do `public` cujo objeto é a fatura: criação, marcos da régua, cobranças à mão (`fatura_assinatura.cobrar`, com quem enviou e os canais), baixa e cancelamento.
- **Sem "Desconto":** a assinatura não tem desconto.
- **Sem "Taxa do Asaas · entrou em Despesas":** as despesas da plataforma são da leva 4 e ainda não têm regra.
- O "Recibo enviado a ..." só aparece quando houver evento dele.

### GET e POST /api/plataforma/faturas/{id}/cobrar/ (`PLT-19`)

**GET** monta a `Plat-Cobrar`:

```json
{ "id": 812, "codigo": "FAT-2209", "empresa": { "id": 31, "nome_exibicao": "Rota Sul Locadora" }, "plano": { "nome": "Completo" },
  "valor_centavos": 89900, "vencimento": "2026-09-25", "dias_atraso": 12, "suspensao_automatica_em": "2026-10-10",
  "canais": [
    { "canal": "email", "destinatarios": ["financeiro@rotasul.com.br", "marcelo@rotasul.com.br"] },
    { "canal": "whatsapp", "destino": "(81) 99801-4477 · Marcelo", "vai": true, "motivo": null } ],
  "mensagem": "<texto fixo pronto, com o link de pagamento>",
  "ja_enviado": [ { "em": "2026-09-25T09:00:00Z", "rotulo": "Vence hoje · e-mail e WhatsApp" } ] }
```

- **E-mail:** vai ao e-mail de cobrança e aos administradores ativos.
- **WhatsApp:** vai ao responsável só com `Empresa.aceita_whatsapp` e com telefone (`PLT-02`; o campo está em "POST empresas/", "Aceite do WhatsApp"). Sem aceite, `vai: false` e `motivo: "Sem o aceite de mensagens pelo WhatsApp."`; sem telefone, `motivo: "Sem celular do responsável."`. Com `vai: false`, por qualquer motivo, `destino` vem `null`, sem o número (L2-5, minimização).
- **Provedor de WhatsApp:** hoje só existe o provedor `falso` (`integracoes/whatsapp`). Enquanto o provedor real não entrar, a produção não manda WhatsApp de verdade. Lá, o canal vem com `vai: false` e `motivo: "O envio pelo WhatsApp ainda não está ligado."`, para a tela não prometer o que não sai. Quem decide se o provedor está ligado é uma função de `integracoes.whatsapp` (`provedor_real()`), que os testes trocam.
- **Os canais não se escolhem** (`PLT-19`): as caixas "E-mail", "WhatsApp" e "Incluir link de pagamento" da tela viram a lista acima, só para ler.
- **Mensagem:** o texto é fixo, sem campo para editar e sem multa: os textos da aberta e da atrasada e o assunto do e-mail estão na `PLT-19`. O "sem multa até 10 out" da tela sai.
- **`suspensao_automatica_em`:** o D+15 da fatura atrasada mais antiga, só com a empresa `inadimplente`; senão, `null`.

**POST**, sem corpo:

- **200:** `{ "enviado_em": "...", "canais": ["email", "whatsapp"], "ja_enviado": [ ... ] }`.
- **O link:** é o link de pagamento atual, pelo mesmo serviço do "Pagar" da empresa (`assinatura.md`), que cria a cobrança no parceiro se a fatura ainda não foi emitida.
  - Com cobrança viva, é a página do cartão ou o boleto dela. Sem cobrança viva e com forma cadastrada, o `POST` a cria pelo `pagar_fatura`. Sem forma, é a página Assinatura da empresa, onde fica o "Pagar".
  - O `GET` não chama o parceiro: a `mensagem` mostra o link de agora, e o `POST` pode mandar o da cobrança que acabou de criar.
- **409 `{ "codigo": "PLT-19", "mensagem": "Só a fatura aberta ou atrasada pode ser cobrada." }`:** a fatura `paga` ou `cancelada`, no `GET` e no `POST`. Com o 409 no `GET`, a tela volta ao detalhe da fatura.
- **503 `parceiro_indisponivel`:** nada é enviado.
- **Clique repetido:** um segundo POST da mesma fatura em até 60 segundos responde 200 com o mesmo envio, sem mandar de novo.
- **O que não muda:** o vencimento e os marcos da régua. A régua só olha os eventos `fatura_assinatura.regua`, e o envio à mão grava `fatura_assinatura.cobrar`, com a regra `PLT-19`, quem enviou e os canais.
- **Envio:** e-mail e WhatsApp saem por tarefa depois do commit.
- **Empresa apagada** (`AUD-08`): vai só ao `email_cobranca` guardado na fatura, sem administradores e sem WhatsApp (`PLT-19`). O link é só o da cobrança viva; nunca a página Assinatura, que não existe mais com o schema apagado, nem uma cobrança nova, porque o apagamento tirou a `FormaPagamentoAssinatura` com o cliente no parceiro. Sem cobrança viva (a empresa que nunca escolheu a forma), não há link para mandar: `acoes.cobrar` vem `false` na lista e no detalhe, e o `GET` e o `POST` respondem 409 `{ "codigo": "PLT-19", "mensagem": "Esta fatura não tem link de pagamento: a empresa foi apagada sem cobrança emitida." }`, sem enviar nada e sem evento. Decisão do dono de 07 dez (opção A do ponto L2-4), registrada na `PLT-19`.

### GET e POST /api/plataforma/faturas/cobrar-atrasadas/ (`PLT-19`, `Plat-Cobrar-Lote`)

- **GET:** `{ "faturas": [ { "id", "codigo", "empresa": { "id", "nome_exibicao" }, "dias_atraso", "valor_centavos" } ], "total_centavos": 239400 }`, com todas as faturas `atrasada`.
- **POST:** corpo `{ "faturas": [812, 815, ...] }`, com os `id` das faturas que a tela mostrou.
  - Manda uma cobrança por fatura, como o POST acima, só às que ainda estão `atrasada`.
  - **202:** `{ "enviadas": 6, "ignoradas": [ { "id": 820, "codigo": "FAT-2226", "motivo": "paga" } ] }`.
  - Cada envio é uma tarefa, com o seu evento.
  - Pede 2 etapas recentes: 403 `2fa_recente` (ADR 0046, item 5). O Cobrar de uma fatura só não pede.
- A fatura `aberta` nunca entra (CA-525-10). Mandada ao `POST`, o que só acontece pela API (o `GET` traz só as atrasadas, e a atrasada não volta a `aberta`), vai em `ignoradas` como `nao_encontrada`, com `codigo` `null`, como o `id` que não existe.

- **Lote grande:** o `POST` aceita até 200 faturas (400 `validacao` acima disso, ou com item que não é inteiro). Um `id` repetido conta uma vez. Um `id` que não existe vai em `ignoradas` com `codigo: null` e `motivo: "nao_encontrada"`. O envio repetido de uma fatura em até 60 segundos vai em `ignoradas` com `motivo: "enviada_agora"`.
- **Empresa apagada sem cobrança viva:** a fatura continua no `GET` (é `atrasada`), mas o `POST` não manda nada a ela e a põe em `ignoradas` com `motivo: "apagada_sem_link"` (`PLT-19`, decidido pelo dono em 07 dez).
- **Motivos de `ignoradas`:** `paga`, `cancelada`, `enviada_agora`, `nao_encontrada` e `apagada_sem_link`. A frase de cada um, que a tela mostra depois do envio, está na `PLT-19`.

Testes: `test_plt_19_cobrar_uma_fatura` (CA-525-09: canais, sem mudar o vencimento nem o D+7, "Já enviado", evento), `test_plt_19_cobrar_todas_atrasadas` (CA-525-10), `test_plt_19_paga_ou_cancelada_409`, `test_plt_19_apagada_sem_link_409_e_ignorada` (`acoes.cobrar` `false`, 409 no `GET` e no `POST`, `apagada_sem_link` no lote), `test_plt_09_faturas_so_dono_e_financeiro`, `test_plt_02_whatsapp_so_com_aceite`.

---

## Cancelamentos · leva 2 (`PLT-06`, `PLT-10`, tela `Plat-Cancelamentos`)

Só leitura. `pode`: `cobranca_e_faturas` (Dono e Financeiro; `PLT-10`, "Quem vê"). Lê só o `public` (`Empresa`, `FaturaAssinatura`, `FotoMensalPlataforma`). Contas pelo relógio do domínio (ADR 0021), sem as empresas apagadas na lista "Saindo", mas com elas nas contagens de 12 meses (o motivo e as datas ficam na linha apagada, `cancelamento.md`, "Linha da Empresa").

### GET /api/plataforma/cancelamentos/

Query: `?mes=AAAA-MM` (padrão, o mês de hoje). O seletor da tela mostra o mês de hoje e os 11 anteriores.

200 (exemplo da tela, em 07 out 2026):

```json
{ "mes": "2026-10-01",
  "taxa": { "taxa_percentual": "1.60", "cancelamentos": 2, "empresas_pagantes": 125 },
  "receita_que_sai": { "valor_centavos": 29000, "empresas": 2 },
  "saindo": [
    { "empresa": { "id": 51, "nome_exibicao": "Garupa Motos" },
      "plano": { "id": 2, "nome": "Profissional" }, "meses_de_casa": 7,
      "cancela_em": "2026-10-30", "rotulo": "Cancela em 30 out",
      "valor_mensal_centavos": 16000,
      "motivo": { "codigo": "faltou_funcao", "rotulo": "Faltou alguma função" } } ],
  "por_que_cancelam": { "cancelamentos": 31, "motivos": [
      { "codigo": "preco_alto", "rotulo": "Preço alto para o meu tamanho", "empresas": 9, "percentual": "29.03" },
      { "codigo": "faltou_funcao", "rotulo": "Faltou alguma função", "empresas": 6, "percentual": "19.35" },
      { "codigo": "outro_sistema", "rotulo": "Vou usar outro sistema", "empresas": 3, "percentual": "9.68" },
      { "codigo": "fechar_ou_pausar", "rotulo": "Vou fechar ou pausar a locadora", "empresas": 7, "percentual": "22.58" },
      { "codigo": "outro", "rotulo": "Outro motivo", "empresas": 6, "percentual": "19.35" } ] },
  "quando_saem": { "cancelamentos": 31, "faixas": [
      { "faixa": "ate_3_meses", "rotulo": "Até 3 meses", "empresas": 14, "percentual": "45.16" },
      { "faixa": "3_a_12_meses", "rotulo": "3 a 12 meses", "empresas": 12, "percentual": "38.71" },
      { "faixa": "mais_de_12_meses", "rotulo": "Mais de 12 meses", "empresas": 5, "percentual": "16.13" } ] } }
```

| Campo | Conta | Regra |
| --- | --- | --- |
| `taxa` | a do mês pedido, pela mesma função de `GET visao-geral/` (`cancelamentos.no_mes` e `taxa_percentual`, com a foto do mês). Sem foto do mês, `taxa_percentual` e `empresas_pagantes` vêm `null`, e a tela mostra "—" | `PLT-10` |
| `receita_que_sai` | soma do valor mensal (`PLT-10`: no mensal, o preço contratado; no anual, a fatura anual ÷ 12, um arredondamento no total) das pagantes (`ativa` e `inadimplente`) da lista `saindo`; `empresas` é quantas somaram, e não o tamanho da lista, porque a em teste não soma (`PLT-10`, "Receita que sai"). Não depende do `?mes=` | `PLT-10` |
| `saindo` | as empresas com cancelamento marcado (`acesso_ate` preenchido, `status` diferente de `cancelada`), hoje, ordem `cancela_em`. Não depende do `?mes=`. São as mesmas de `contagens.saindo` de `GET empresas/` e do contador `cancelamentos` | `PLT-06` |
| `saindo[].cancela_em` | `acesso_ate` + 1 dia, o dia em que vira `cancelada`; `rotulo` como o `situacao.rotulo` da lista Empresas | `PLT-06` |
| `saindo[].meses_de_casa` | meses completos do início da casa (abaixo) até hoje | `PLT-10` |
| `saindo[].valor_mensal_centavos` | o da `receita_que_sai`, por linha; `null` na que não é pagante (na prática, a `em_teste`), e a tela mostra "Em teste" | `PLT-10` |
| início da casa | o dia em que a empresa foi criada (`PLT-10`), pelo relógio do domínio: o `teste_inicio`; sem teste (`PLT-16`), o `periodo_inicio` da 1ª fatura. Não usa o `criado_em`, que é do relógio real e, com `GIRO_DATA_REFERENCIA`, não se compara com o `cancelada_em` (ADR 0021). Em produção, os dois caem no mesmo dia. O `cliente_desde` do detalhe da empresa continua pelo `criado_em` | `PLT-10`, ADR 0021 |
| `saindo[].motivo` | `motivo_cancelamento`, com o rótulo de `cancelamento.md` | `PLT-06` |
| `por_que_cancelam`, `quando_saem` | os cancelamentos dos 12 meses que terminam no mês pedido (o mês e os 11 anteriores, por `cancelada_em` em `America/Sao_Paulo`), contados como os `cancelamentos.no_mes` da `PLT-10`: sem quem nunca pagou uma fatura | `PLT-10` |
| `motivos` | sempre os cinco da `PLT-06`, nesta ordem, também com 0 | `PLT-06` |
| `faixas` | tempo de casa do início da casa até o dia do `cancelada_em` (`America/Sao_Paulo`), em meses completos: `ate_3_meses` com menos de 3; `3_a_12_meses` de 3 a 11; `mais_de_12_meses` com 12 ou mais | `PLT-10` |
| `percentual` | `empresas` ÷ `cancelamentos` × 100, 2 casas, `ROUND_HALF_UP`, em texto decimal; com 0 cancelamentos, `null` | — |

- A linha de "Saindo" tem só "Abrir", que leva ao detalhe da empresa (`/empresas/{id}`).
- **Saem da tela:** "Ligar" e "Exportar" (decisão do dono, ponto T-525 · P12; `AUD-07`); o "Difícil de usar" e os rótulos da tela, que dão lugar aos cinco motivos da `PLT-06` (divergência 4 de `docs/plano-painel-plataforma.md`); e, pelo ponto L2-3, "Ficaram após a oferta", a coluna "Oferta · recusou", a frase do cliente entre aspas e a "Média de 12 meses". A frase final da tela ("O motivo é obrigatório no cancelamento...") fica.
- A frase do bloco "Quando saem" fica (`PLT-10`): "{percentual} saem nos 3 primeiros meses.", com o `percentual` da faixa `ate_3_meses` como a API manda, também com 0,00%; com 0 cancelamentos (`percentual` `null`), a frase não aparece. A tela só monta o texto; a conta é a da API.
- 400 `validacao` com `?mes=` fora do formato ou fora dos 12 meses do seletor.
- Testes: `test_plt_10_cancelamentos_do_mes_e_12_meses` (quem nunca pagou fica fora; apagada conta nos 12 meses; percentuais), `test_plt_06_saindo_e_receita_que_sai` (mensal e anual), `test_plt_09_cancelamentos_so_dono_e_financeiro`.

---

## Pontos decididos pelo dono (T-525, 06 dez 2026)

Os pontos P1 a P15 do #774 foram decididos pelo dono no padrão A (#775) e estão nas regras; este contrato segue as regras:

| Pontos | Regra | No contrato |
| --- | --- | --- |
| P1 a P5 (pagantes, receita do anual, cancelamentos do mês, suspensas em 3 dias, quem vê) | `PLT-10` | Visão geral; `contagens.pagantes` da lista Empresas; `resumo` das faturas |
| P6 ("Últimas atividades") e P12 ("Oferecer upgrade", "Ligar", "Exportar") | `docs/regras/pontos-em-aberto.md`, T-525 · P6 e P12; `AUD-07` | notas da leva 1 em Empresas |
| P7 e P13 (texto do Cobrar, empresa apagada) | `PLT-19` | Cobrar |
| P8 (e-mails), P9 (estender com cancelamento marcado), P10 (reativar a suspensa) | `PLT-17`, `PLT-18` | ações sobre a empresa |
| P11 ("Não tem os códigos?") | `PLT-08` | login (`Plat-Login-Recuperar`) |
| P14 (faturas do mês) | `PLT-14` | `GET faturas/` |
| P15 (caso dos indicadores) | `docs/regras/dados-de-teste.md`, "Indicadores da plataforma em 07 out" | `test_plt_10_receita_recorrente` e `test_plt_10_taxa_de_cancelamento_pela_foto` usam também esse caso: receita R$ 290,00, 2 pagantes, 3 em teste, 1 inadimplente, taxa "0.00" (0 de 2) |

---

## Meu perfil e sino do painel (T-539, `PLT-22`, `PLT-23`)

Tudo no host admin (`public`), com o access do painel, `IsAuthenticated` e a função da `PLT-09` (`ver_empresas`: as quatro funções). Token de suporte: recusado, como em todo o painel. As formas, as mensagens e as regras são as de `perfil.md` (T-538), menos o que está escrito aqui. Usuário do `public` só tem a linha da equipe Giro: nada destas rotas lê ou grava no schema de uma empresa.

### Rotas (resumo)

| Rota | O que faz | Igual em `perfil.md` |
| --- | --- | --- |
| `GET /api/plataforma/auth/eu/` | o `eu` de hoje, mais os campos do perfil (abaixo) | `GET /api/auth/eu/` |
| `PATCH /api/plataforma/auth/eu/` | `{ nome?, celular?, forma_de_tratamento? }` | `PATCH /api/auth/eu/` |
| `PATCH /api/plataforma/auth/eu/tema/` | `{ tema }` | igual |
| `PUT` e `DELETE /api/plataforma/auth/eu/foto/` | foto (`multipart`, campo `arquivo`) | igual |
| `POST` e `DELETE /api/plataforma/auth/eu/email/` | pedir e cancelar a troca do e-mail | igual, com a mensagem da equipe |
| `POST /api/plataforma/auth/eu/email/confirmar/` | confirmar o e-mail novo (público, token no corpo) | igual |
| `GET /api/plataforma/auth/eu/atividade/` | os 3 eventos da pessoa na auditoria da plataforma | igual |
| `GET` e `PATCH /api/plataforma/auth/eu/avisos/` | "Avisos para mim" | mesma forma, grupos da `PLT-23` |
| `GET /api/plataforma/auth/sessoes/` | aparelhos conectados, com `atribuicao_cidade` | `GET /api/auth/sessoes/` |
| `POST /api/plataforma/auth/sessoes/{id}/encerrar/` | desconectar uma sessão minha | igual |
| `POST /api/plataforma/auth/sessoes/encerrar-outras/` | sair de todos os outros aparelhos | igual |
| `POST /api/plataforma/auth/senha/trocar/` | `{ senha_atual, senha_nova }` | `POST /api/auth/senha/trocar/` |
| `POST /api/plataforma/auth/2fa/configurar/` | aceita também o access: trocar de aparelho | `perfil.md`, "Trocar de aparelho" |
| `POST /api/plataforma/auth/2fa/ativar/` | `{ codigo }`: confirma o aparelho novo da troca | igual |
| `POST /api/plataforma/auth/2fa/codigos-recuperacao/` | `{ senha }`: 8 códigos novos | igual |
| `GET /api/plataforma/notificacoes/?nao_lidas=&pagina=` | o sino: lista, 20 por página, e o contador `nao_lidas` | `GET /api/notificacoes/` |
| `POST /api/plataforma/notificacoes/{id}/ler/` | marcar um aviso como lido (de outra pessoa: 404) | igual |
| `POST /api/plataforma/notificacoes/ler-todas/` | marcar todos como lidos | igual |

Não existe `2fa/desativar/` no painel: as 2 etapas são sempre obrigatórias para a equipe (`PLT-08`). Não há rota de resumo do dia (ponto T-539 · 4, A).

### GET /api/plataforma/auth/eu/ (acréscimos)

Os campos de hoje (`id`, `nome`, `email`, `funcao`, `pode`, `dois_fatores_ativo`, `codigos_recuperacao_restantes`, `navegacao`) continuam iguais. Entram:

```json
{
  "celular": "(85) 98888-1234",
  "iniciais": "DG",
  "foto_url": null,
  "tema": "sistema",
  "forma_de_tratamento": "",
  "rotulo_funcao": "Dono",
  "rotulos_da_funcao": { "feminino": "Dona", "masculino": "Dono" },
  "senha_trocada_em": null,
  "troca_email_pendente": null,
  "dois_fatores": { "ativo": true, "obrigatorio": true, "obrigatorio_por": "plataforma", "codigos_recuperacao_restantes": 8 },
  "cartao": { "nome": "Dono Giro", "iniciais": "DG", "foto_url": null, "linha": "Dono" }
}
```

- `celular`: só dígitos, como na locadora, ou `null`.
- `rotulo_funcao` (`PLT-22`, ponto T-539 · 1, A): a função na forma escolhida. No feminino, "Dona"; as outras funções não mudam ("Suporte", "Financeiro", "Sucesso do cliente"). No masculino e sem escolha, o nome do cadastro. É o texto do pé do menu, do cabeçalho e do campo Função. Na auditoria e nas listas, a função continua com o nome do cadastro.
- `cartao.linha`: só a função, na forma escolhida (sem filial e sem " · ").
- `dois_fatores.obrigatorio` é sempre `true` e `obrigatorio_por` é sempre `"plataforma"` (a tela escreve "obrigatória para a equipe Giro").
- Não há `apelido`, `como_chamar`, `rotulo_perfil`, `rotulo_filiais` nem `filiais` no painel (`PLT-22`: sem "Como prefere ser chamada" e sem Filiais).
- A dica "Quem muda é o Dono." embaixo da Função é texto da tela, pela `funcao` (nada para o Dono).
- As opções de "Como devemos escrever" vêm escritas na forma da função: a tela usa `rotulos_da_funcao`, `{ "feminino": "Dona", "masculino": "Dono" }` (para as outras funções, as duas iguais ao nome do cadastro).

### PATCH /api/plataforma/auth/eu/

Corpo: `{ nome?, celular?, forma_de_tratamento? }`. Mesmas validações e mensagens da locadora ("Informe o nome.", "Informe o celular com DDD."). `apelido`, `email`, `funcao` e `funcao_plataforma`: 400 `validacao` no campo, "Este campo não muda em Meu perfil.". 200: igual ao `GET`. Grava `usuario.editar_meus_dados` na auditoria da plataforma, com os campos que mudaram e sem os valores; nada mudado, sem evento.

### Troca de e-mail

Igual à da locadora, com três diferenças:

- E-mail de outra pessoa da equipe Giro, em qualquer status (também a desativada): 409 `email_em_uso`, "Este e-mail já é usado por outra pessoa da equipe Giro.".
- O link vai para `https://admin.<dominio>/plataforma/entrar/confirmar-email#<token>`, com a marca Giro no remetente e no texto. A página confirma por `POST /api/plataforma/auth/eu/email/confirmar/` e leva ao login do painel.
- A limpeza diária dos pedidos antigos (M-6) também roda no `public`.

### Foto, tema e senha

Iguais à locadora. A foto fica em `public/contas/usuario/<id>/`, com link de 15 minutos, e aparece só no painel (pé do menu e Meu perfil). Eventos `usuario.trocar_foto` e `usuario.remover_foto` na auditoria da plataforma. Trocar a senha grava `senha_trocada_em` e encerra as outras sessões, como hoje.

### 2 etapas

- `configurar` aceita o `token_pre_2fa` (1º acesso, como hoje) ou o access com 2 etapas recentes (trocar de aparelho). Com `token_pre_2fa` de quem já tem autenticador: 409 `2fa_ja_configurado`, como hoje. Com access sem 2 etapas recentes: 403 `2fa_recente`, "Confirme o código do autenticador para trocar o aparelho." Resposta: `{ "otpauth_uri", "chave" }`, com o emissor "Giro".
- `ativar` só com access e 2 etapas recentes; confirma o aparelho novo, apaga o antigo, gera 8 códigos novos, cancela a troca de e-mail em aberto e encerra as outras sessões (`autenticador_trocado`). 200: `{ "codigos_recuperacao", "access" }`.
- `codigos-recuperacao`: senha e 2 etapas recentes, como na locadora.
- A reconfirmação é o `POST /api/plataforma/auth/2fa/reconfirmar/` que já existe.

### Aparelhos conectados

Só as sessões do painel (`tipo = painel`); a entrada no Django Admin não é sessão da API e não aparece. Mesma forma da locadora: a atual primeiro, `sistema`, `cidade` e `atribuicao_cidade` (`null` quando nenhuma sessão tem cidade). Desconectar e sair dos outros gravam `sessao.encerrar` na auditoria da plataforma.

### Atividade recente

`{ "resultados": [ { "id", "ocorrido_em", "frase" } ], "ver_tudo": bool }`: os 3 eventos mais recentes da auditoria da plataforma feitos pela própria pessoa, sem Sistema. Frase curta sem valor em R$ ("cobrou a fatura FAT-0003"). `ver_tudo` só para o Dono.

### Avisos para mim

`GET` → `{ "resultados": [ { "grupo": "empresa_nova", "ligado": true } ] }`, na ordem da tabela da `PLT-23`, só os grupos com chave que a função recebe, todos ligados por padrão:

| Função | Grupos |
| --- | --- |
| Dono | `empresa_nova`, `teste_acabando`, `fatura_atrasada`, `cartao_recusado`, `empresa_suspensa`, `cancelamento_marcado`, `suporte_bloqueado` |
| Financeiro | `fatura_atrasada`, `cartao_recusado`, `empresa_suspensa` |
| Sucesso do cliente | `empresa_nova`, `teste_acabando`, `empresa_suspensa`, `cancelamento_marcado`, `suporte_bloqueado` |
| Suporte | `empresa_suspensa`, `suporte_bloqueado` |

`PATCH` `{ "grupo", "ligado" }` → 200 com a lista inteira. Grupo que a função não recebe, urgente ou que não existe no painel (como `resumo_do_dia`): 400 `validacao` no campo `grupo`, sempre com "Este aviso não está disponível para a sua função.". Sem evento de auditoria.

### Sino

Mesma forma do sino da locadora: `{ "resultados": [ { "id", "tipo", "titulo", "link", "urgente", "criado_em", "lida_em" } ], "nao_lidas": 3, "proxima": null }`. `tipo` é o grupo; o nome que a tela mostra em cima é o rótulo do grupo, e `titulo` é a linha de baixo. `link` é sempre um caminho interno do painel.

| `tipo` | Nome na tela | `titulo` (exemplo) | `link` | Urgente | Quem recebe |
| --- | --- | --- | --- | --- | --- |
| `empresa_nova` | Empresa nova | "Motos Litoral criou a conta" | `/plataforma/empresas/{id}` | não | Dono, Sucesso do cliente |
| `compra_espera` | Compra que espera a equipe | "Frota Norte passou do teto do dia" ou "Frota Norte: a compra falhou ao criar a empresa" | `/plataforma/empresas` | sim | Dono |
| `teste_acabando` | Teste acabando sem forma de pagamento | "Estrada Fácil Aluguel, em 3 dias" | `/plataforma/empresas/{id}` | não | Sucesso do cliente, Dono |
| `fatura_atrasada` | Fatura atrasada | "FAT-0001 de Moto Rápida venceu em 22 out" | `/plataforma/cobranca/{fatura_id}` | não | Financeiro, Dono |
| `cartao_recusado` | Cartão recusado | "Moto Rápida, pela 2ª vez" | `/plataforma/cobranca/{fatura_id}` | não | Financeiro, Dono |
| `ligar_para_empresa` | Ligar para a empresa | "Roda Vida Locações · FAT-0003 atrasada há 7 dias" | `/plataforma/cobranca/{fatura_id}` | sim | Financeiro, Dono |
| `empresa_suspensa` | Empresa suspensa | "Roda Vida Locações, por falta de pagamento" (ou "pela equipe", "pelo fim do teste") | `/plataforma/empresas/{id}` | não | as quatro funções |
| `cancelamento_marcado` | Cancelamento marcado | "Moto Rápida, para 21 out" ou "Moto Rápida desfez o cancelamento" | `/plataforma/empresas/{id}` | não | Dono, Sucesso do cliente |
| `acesso_bloqueado` | Acesso da equipe bloqueado | "Paula Andrade, por tentativas erradas" | `/plataforma/auditoria` | sim | Dono |
| `suporte_bloqueado` | Suporte bloqueado pela empresa | "Moto Rápida bloqueou o acesso do suporte" | `/plataforma/empresas/{id}` | não | Suporte, Sucesso do cliente, Dono |

- Só pessoas `ativo` da equipe recebem. Quem fez a ação no painel não recebe o aviso dela. Os urgentes ignoram a chave.
- Cada aviso chega uma vez por pessoa e por fato (`chave` de idempotência): `fatura_atrasada` e `cartao_recusado` por fatura, `ligar_para_empresa` por fatura, `teste_acabando` por empresa.
- Nenhum aviso manda e-mail. Os e-mails de hoje (bloqueio da `PLT-08`, ligação do D+7 e compra à caixa da equipe) continuam, e a chave não os desliga (ponto T-539 · 3, A).
- **Teste acabando** (aviso novo): tarefa diária `plataforma_avisar_teste_acabando` (Beat, 09:00), para cada empresa `em_teste` sem forma de pagamento cujo teste acaba nos próximos 3 dias; uma vez por empresa.
- O contador relê a cada 60 s com a aba visível, como na locadora.
- Limite das rotas do sino e de "Avisos para mim" do painel: 60 por minuto **por pessoa** (não por IP: a equipe no mesmo escritório não divide o limite). Acima, 429 `muitas_requisicoes`.

---

## Demandas do Giro (`PLT-24` a `PLT-28`, T-543)

As quatro funções (`pode.demandas`); sem ela, 403 `PLT-09`. Item `demandas` no primeiro grupo do `navegacao`, depois de `cancelamentos`, com o contador `demandas` (em andamento e em revisão) em `GET contadores/`. Telas: `/demandas` (quadro), `/demandas/nova`, `/demandas/{codigo}` e `/demandas/configuracoes` (versões do app e GitHub) no host do painel; referência `Plat-Demanda-Nova` e `Plat-Demanda-Detalhe`.

`GET /api/plataforma/demandas/` (`?canceladas=true` traz também as canceladas): tudo numa ida só.

```json
{
  "versoes": [ { "id", "numero": "0.5.1", "objetivo", "previsao" | null, "lancada_em" | null,
                 "status": "planejada | em_desenvolvimento | lancada | cancelada",
                 "totais": { "demandas", "entregues", "pontos", "pontos_entregues" },
                 "acoes": { "iniciar", "lancar", "cancelar", "editar" } } ],
  "backlog": { "demandas", "entregues", "pontos", "pontos_entregues" },
  "demandas": [ { "id", "codigo": "DEM-001", "titulo", "tipo", "prioridade", "status", "area", "prazo",
                  "pontos", "versao_id", "responsavel": { "id", "nome", "iniciais" } | null,
                  "empresa": { "id", "nome" } | null, "criterios": { "total", "feitos" },
                  "git": { "branch", "pr_numero", "pr_estado" }, "commits", "imagens", "atualizado_em" } ],
  "opcoes": { "tipos", "prioridades", "status", "areas", "status_versao": [ { "valor", "rotulo" } ],
              "colunas": ["ideias", "priorizado", "em_andamento", "em_revisao", "entregue"],
              "pessoas", "empresas", "versoes": [ { "id", "numero" } ], "proximo_codigo": "DEM-008",
              "prefixos_da_branch": { "melhoria": "feat", "ajuste": "ajuste", "correcao": "fix", "nova_funcao": "feat" } },
  "git": { "ligada", "repositorio": "dono/nome", "url", "branch_base": "develop", "branch_de_entrega": "main", "com_token",
           "sincronizado_em" | null, "erro": "" }
}
```

Versões (`PLT-26`): a em desenvolvimento, as planejadas da menor para a maior e as 5 últimas lançadas. Demandas: as dessas versões e as do backlog, por prioridade (urgente primeiro) e número. `acoes` diz o que a tela oferece em cada versão (`iniciar` é "Começar desenvolvimento").

`GET demandas/opcoes/`: o mesmo `opcoes`, para o formulário.

`POST demandas/`: `{ "titulo", "tipo"?, "detalhes"?, "prioridade"?, "status"?, "area"?, "empresa_id"?, "prazo"?, "pontos"?, "criterios"?: [ { "texto", "feito"? } ], "versao_id"?, "responsavel_id"? }` → 201 `{ "mensagem": "Demanda DEM-008 criada.", "codigo" }`. `status` só uma das cinco colunas (padrão Ideias). Critério de texto vazio é descartado. 400 com versão lançada ou cancelada ("A versão 0.5.1 está lançada."), responsável fora da equipe ativa ou empresa cancelada.

`GET demandas/{codigo}/`: a página. O resumo acima mais `detalhes`, `criterios` (a lista), `criterios_feitos`, `criado_por`, `criado_em`, `entregue_em`, `versao` (`{ id, numero }` ou nulo), `comentarios` (`[ { id, autor, texto, criado_em } ]`, do mais antigo), `branch_sugerida` e `git_detalhe`:

```json
{ "ligada", "branch", "branch_url", "pr": { "numero", "titulo", "estado", "base", "url" } | null,
  "linha_do_tempo": [ { "tipo": "commit", "quando", "sha": "a91f2c3", "texto", "autor", "url" },
                      { "tipo": "evento", "quando", "texto": "Branch criada → movida para Em andamento", "automatico": true } ],
  "regra": "Criando a branch com o código, vai para Em andamento. Ao abrir o PR, vai para Em revisão. No merge na main, para Entregue." }
```

A linha do tempo vem do mais novo: os últimos 30 commits e, da auditoria, a criação e cada mudança de coluna ("Priorizado por você", "Criada por Diego Santos").

`PATCH demandas/{codigo}/`: só os campos que mudaram. `status` move pela `PLT-25` (409 fora da tabela). Na cancelada, só `{ "status": "ideias" }` (reabrir); o resto, 409 "Reabra a demanda antes de editar.". Resposta `{ "mensagem": "Demanda DEM-008 salva.", "codigo" }`.

`POST demandas/{codigo}/comentarios/`: `{ "texto" }` → 201 `{ "mensagem": "Comentário publicado." }`.

Imagens de referência (`PLT-24`): `POST demandas/{codigo}/imagens/` em `multipart/form-data`, campo `arquivo`, uma por envio → 201 `{ "mensagem": "Imagem anexada.", "imagem": { "id", "nome", "tamanho", "url", "url_expira_em", "enviada_por", "criado_em" } }`. 400 em `campos.arquivo`: "Envie uma imagem PNG, JPG ou WebP de até 10 MB." ou "A demanda já tem 20 imagens. Tire uma antes.". `POST demandas/{codigo}/imagens/{id}/tirar/` → "Imagem tirada da demanda." (404 se já saiu). Na cancelada, 409 "Reabra a demanda antes de editar.". A página traz `imagens_de_referencia` (da mais antiga, com link assinado de 15 minutos) e o resumo, `imagens` (quantas). Auditoria `demanda.anexar_imagem` e `demanda.tirar_imagem`, com o nome do arquivo e sem a imagem.

`POST demandas/git/sincronizar/`: lê o GitHub agora (`PLT-28`), sem esperar os 10 minutos. `{ "mensagem", "estado" }`, com `mensagem` "Sincronizado com o GitHub." (mais "1 demanda mudou de coluna." quando muda), "A integração com o GitHub está desligada." ou o erro do GitHub. Erro do GitHub responde 200 com o erro em `estado.erro`.

Versões (`PLT-26`, toda a equipe): `POST demandas/versoes/` `{ "numero", "objetivo"?, "previsao"? }` → 201 "Versão 0.5.1 criada." (400 em `campos.numero`: formato ou repetida); `PATCH demandas/versoes/{id}/` `{ "numero"?, "objetivo"?, "previsao"? }` (planejada ou em desenvolvimento; 409 nas outras); `POST demandas/versoes/{id}/iniciar/` → "Versão 0.5.1 em desenvolvimento." (409 "Lance a versão {número} antes de começar outra."), `.../lancar/` → "Versão 0.5.1 lançada. 1 demanda voltou ao backlog." e `.../cancelar/` (só a planejada).

`GET demandas/configuracao/`: a tela de configuração, numa ida só.

```json
{ "git": { "repositorio", "branch_base", "branch_entrega", "origem": "tela | ambiente", "token_de": "tela | ambiente | " },
  "estado": { "...": "o mesmo git do quadro" },
  "versoes": [ "todas, da maior para a menor, no formato do quadro" ],
  "proxima_versao": "0.5.2", "status_versao": [ { "valor", "rotulo" } ], "pode_configurar_github": true }
```

O token nunca volta: `token_de` só diz de onde ele vem. `origem: "ambiente"` enquanto ninguém salvou a tela.

`PATCH demandas/configuracao/github/` (só `configurar_github`, o Dono; 403 `PLT-09` nas outras): `{ "repositorio"?, "branch_base"?, "branch_entrega"?, "token"? }`. `repositorio` aceita `dono/nome` ou o endereço do GitHub (com ou sem `.git`); vazio desliga. `token` ausente mantém o salvo; vazio tira. O token vai cifrado (`CampoCifrado`, chave dos segredos). 400 em `campos`: "Use dono/nome, como jotabitu/giro.", "Nome de branch inválido.", "A branch de entrega é outra, não a de trabalho.". Resposta `{ "mensagem": "Configuração salva.", "estado" }`. Auditoria `demandas.configurar_github`, categoria configurações, sem o token. A leitura anterior (`sincronizado_em`, `erro`) é apagada.

`POST demandas/configuracao/github/testar/` (toda a equipe): lê o repositório e confere as duas branches, sem mover demanda. 200 `{ "ok": true, "mensagem": "Ligado a dono/nome.", "repositorio": { "nome", "descricao", "privado", "branch_padrao", "url", "consultas_restantes" | null } }` ou `{ "ok": false, "mensagem" }` ("A branch producao não existe em dono/nome.", o erro do GitHub ou "Preencha o repositório para ligar o GitHub.").

Ambiente (`.env`), usado até alguém salvar a tela: `GIRO_GITHUB_REPOSITORIO` (vazio desliga), `GIRO_GITHUB_TOKEN` (opcional; vale também quando a tela não tem token), `GIRO_GITHUB_BRANCH_BASE` (padrão `develop`), `GIRO_GITHUB_BRANCH_ENTREGA` (padrão `main`). Tarefa do Beat `plataforma_sincronizar_demandas_git`, a cada 2 minutos.

## Equipe interna · fase 2

`GET /api/plataforma/equipe/` (dono): `{ "resultados": [ { "id", "nome", "email", "funcao", "status", "dois_fatores_ativo", "ultimo_acesso_em", "convite_enviado_em" } ] }`.
`POST /api/plataforma/equipe/convites/` `{ nome, email, funcao }` → 201. `POST /api/plataforma/equipe/{id}/reenviar-convite/`. `PATCH /api/plataforma/equipe/{id}/` `{ funcao }`. `POST /api/plataforma/equipe/{id}/desativar/` (encerra a sessão na hora, ADR 0008). Não é possível desativar ou rebaixar o último dono: 422 `{ "codigo": "ultimo_dono" }`.

---

## Do lado da empresa: assinatura e uso do plano · fase 1

Servido em `<subdominio>.<dominio>/api/` (schema da empresa), implementado em `plataforma/api/` e lido do `public`.

O resto da tela `Admin-Assinatura` (mudar e comparar planos, forma de pagamento, faturas, dados da nota fiscal, cartão do plano Completo e os campos novos deste `GET`: `teste.inicio`, `proxima_fatura`, `plano_proximo` e os blocos do administrador) está em `docs/api/assinatura.md` (T-183). A ação `mudar-plano` abaixo e a da empresa usam o mesmo serviço `plataforma.services.mudar_plano`.

### GET /api/assinatura/
Perfis: todos (cada tela mostra o que precisa; o administrador vê tudo).
200:
```json
{
  "plano": { "nome": "Profissional", "preco_contratado_centavos": 16000, "ciclo": "mensal" },
  "status": "em_teste",
  "teste": { "fim": "2026-10-21", "dias_restantes": 14 },
  "faixa_aviso": null,
  "uso": {
    "veiculos": { "usado": 86, "limite": 150, "aviso": false, "bloqueado": false },
    "filiais":  { "usado": 1,  "limite": 3,   "aviso": false, "bloqueado": false },
    "usuarios": { "usado": 5,  "limite": 10,  "aviso": false, "bloqueado": false }
  },
  "somente_leitura": false
}
```
- `aviso` = uso ≥ 90%; `bloqueado` = uso ≥ 100% (só novos cadastros daquele item, `PLT-03`).
- `faixa_aviso`: texto pronto da faixa do topo quando a empresa está `inadimplente`, `suspensa` ou `pausada`; `null` se não houver.
- `somente_leitura` = empresa `suspensa`, `pausada` ou `cancelada`; todo endpoint de escrita responde 403 `{ "codigo": "empresa_sem_operacao" }` nesse caso, fora a lista explícita de exceções (pagar e forma de pagamento na `suspensa`, `assinatura.md`; cancelar na `suspensa` e na `pausada` e voltar da pausa, `cancelamento.md`). A `cancelada` não chega aqui: todo pedido dela recebe 403 `empresa_cancelada` (`cancelamento.md`, `AUD-08`).
- Contagem: veículos que não estão `vendido` nem `baixado`; filiais ativas; usuários `ativo` e `convite_pendente` (`USR-01`, `USR-04`).

Caso do seed: Moto Rápida → 86 de 150, 1 de 3, 5 de 10, nenhum `aviso` (`PLT-03`).

### GET /api/implantacao/ · andamento do assistente (T-201)
Perfis: administrador e token de suporte (só leitura); os demais, 403 `{ "codigo": "permissao" }`. As rotas `/implantacao/*` do frontend são só do administrador. Lido do `public` (`UsoEmpresa.passos_implantacao`) por `plataforma.selectors.andamento_do_assistente(empresa)`, como o `GET /api/assinatura/`. Decisão da T-190 (proposta 9, T-172): a moldura do assistente marca os passos feitos pelo que a API manda, e não por conta própria.

200 (empresa no Profissional com 5 dos 9 passos da implantação, o exemplo da faixa de `Configurações`):
```json
{
  "concluida": false,
  "total": 7,
  "feitos": 4,
  "proximo": "contrato",
  "passos": [
    { "passo": "marca",        "numero": 1, "rotulo": "Empresa e marca",     "feito": true,  "feito_em": "2026-10-07" },
    { "passo": "filial",       "numero": 2, "rotulo": "Primeira filial",     "feito": true,  "feito_em": "2026-10-07" },
    { "passo": "ramo",         "numero": 3, "rotulo": "O que a empresa faz", "feito": true,  "feito_em": "2026-10-07" },
    { "passo": "contrato",     "numero": 4, "rotulo": "Modelo de contrato",  "feito": false, "feito_em": null },
    { "passo": "recebimentos", "numero": 5, "rotulo": "Recebimentos",        "feito": false, "feito_em": null },
    { "passo": "importar",     "numero": 6, "rotulo": "Importar dados",      "feito": false, "feito_em": null },
    { "passo": "equipe",       "numero": 7, "rotulo": "Convidar equipe",     "feito": true,  "feito_em": "2026-10-07" }
  ]
}
```
- **Os passos do assistente** são os 9 passos da implantação (acima, "Passos da implantação") menos `conta` (feito na compra, antes do assistente) e `primeira_locacao` (feita fora dele, na nova locação): 7 passos, nesta ordem, com os rótulos da tela (diferentes dos rótulos do painel da plataforma em `contrato` e `equipe`). No Essencial (sem `recebimento_parceiro`, `PLT-12`), `recebimentos` sai: 6 passos, e `importar` é o 5 ("Passo 5 de 6"). O passo `precos` ("Tabela de preços", `Onboarding-Precos`) saiu na T-522. Passo `recebimentos` guardado continua guardado e volta ao subir de plano.
- `numero` e `total` são o "Passo N de M" da tela; a tela acha o próprio passo pela chave e não conta nada. `feito_em` é a data, em `America/Sao_Paulo`, em que o passo foi marcado.
- `feito` vem de `registrar_passo_implantacao` (cada contrato diz qual ação marca o seu passo: `empresas.md` a marca, `filiais.md` a filial, `importacao.md` o importar, e assim por diante). Pular ("Pular por agora", "Cadastrar um por um depois") e "Salvar e sair" **não** marcam passo: o passo continua `feito: false` e o assistente só navega. Não há rota de pular. Isso fecha o ponto que `empresas.md` deixava para "o contrato do assistente".
- `proximo`: o primeiro passo do assistente ainda não feito, na ordem; `null` quando todos estão feitos.
- `concluida` = `IMP-01` (passo `primeira_locacao` marcado). Com `true`, a tela inicial deixa de ser a de implantação (`contas.md`, `inicio.variante`); o assistente continua abrindo para quem quiser terminar um passo.
- Contagens diferentes de propósito: aqui conta o assistente (4 de 7); a faixa de `Configurações` e o painel da plataforma contam os 9 passos da implantação (5 de 9). A tela não mostra os dois lado a lado (T-200).
- O botão "Continuar implantação" da `Configurações` (`configuracoes.md`, `acao`) leva ao `proximo` daqui desde a casca do assistente (T-335): `acao.passo` é o `proximo`, inclusive para passo ainda sem tela (T-340).
- Teste (T-202): `test_imp_05_andamento_do_assistente` (o exemplo acima dá 4 de 7 com `proximo: "contrato"`; no Essencial, 6 passos sem `recebimentos`; pular não marca; vendedor 403; token de suporte 200).

### Quando cada passo conta como feito (`IMP-07`, T-358)

`registrar_passo_implantacao` é idempotente, e o passo feito continua feito: desfazer depois não desmarca. Por exemplo, cancelar o convite (`IMP-07`). Vale tanto no assistente quanto na tela de Configurações que faz a mesma coisa.

| Passo | O que marca | Onde marca | Situação no código |
| --- | --- | --- | --- |
| `marca` | "Continuar" do passo, que grava a marca | `PATCH /api/marca/` (`empresas.md`) | já existe |
| `filial` | a criação da filial matriz | `POST /api/filiais/` (`filiais.md`). A primeira filial nasce sempre matriz | marca só quando a filial nasce matriz (T-366) |
| `ramo` | gravar o ramo | `PUT /api/ramo/` (`empresas.md`) | já existe |
| `contrato` | o primeiro modelo de contrato de locação publicado (`IMP-04`) | `POST /api/contratos/modelos/{id}/publicar/` (`contratos.md`) | já existe |
| `recebimentos` | a subconta **aprovada** pelo parceiro (`FIN-04`), só com `recebimento_parceiro` (`PLT-12`) | transição `pendente → aprovada` da `ContaPagamento` (abaixo, "Recebimentos da empresa") | feito na T-366: marca na transição para `aprovada`, em `atualizar_recebimentos`; `conectar_recebimentos` não marca mais |
| `importar` | concluir uma importação | `importacao.md` | já existe. "Cadastrar um por um depois" é pular |
| `equipe` | o primeiro convite enviado, mesmo sem aceite (`USR-01`) | `POST /api/usuarios/convites/` (`contas.md`) | feito na T-366. O convite do administrador da compra (`criar_empresa`) não conta: ele é o passo `conta` |

O passo `precos` e a conferência dele na leitura (o preço agendado que chegava à data) saíram na T-522 (ADR 0043): nenhum app registra conferência de passo hoje.

Testes: `test_imp_07_sem_passo_precos`, `test_imp_07_equipe_marca_no_primeiro_convite`, `test_imp_07_recebimentos_so_com_a_subconta_aprovada`, `test_imp_07_filial_marca_na_matriz` e `test_imp_07_desfazer_nao_desmarca`.

### Rotas de cada passo do assistente (T-358)

O assistente (`/implantacao/[passo]`) não tem rotas próprias além do `GET /api/implantacao/`. Cada passo usa as rotas de Configurações, e a tela acha o passo pela chave. Os botões são sempre os mesmos:
- "Pular por agora" só navega para o `proximo`;
- "Continuar" grava pela rota do passo e depois relê `GET /api/implantacao/`;
- "Salvar e sair" grava, se houver o que gravar, e volta ao início.

| Passo (tela) | Lê | Grava | Observação |
| --- | --- | --- | --- |
| Primeira filial (`Onboarding-Filial`) | `GET /api/filiais/` (se já há matriz, o passo já está feito e mostra a matriz) | `POST /api/filiais/` com `matriz: true` (campos da Nova filial, `filiais.md`) | O aviso do endereço da nota (`PLT-15`) já está em `filiais.md`. Limite do plano: 422 `PLT-03` |
| Modelo de contrato (`Onboarding-Contrato`) | `GET /api/contratos/modelos-prontos/` e `GET /api/contratos/modelos/` | `POST /api/contratos/modelos/` `{ nome, a_partir_de }`, depois `POST /api/contratos/modelos/{id}/publicar/` | A prévia usa `POST .../previa/`. Editar o texto é na tela `Modelos de contrato` |
| Recebimentos (`Onboarding-Recebimentos`) | `GET /api/recebimentos/` | `POST /api/recebimentos/` | Abaixo. Não aparece no Essencial |
| Convidar equipe (`Onboarding-Equipe`) | `GET /api/usuarios/?situacao=convites` e `GET /api/filiais/` | `POST /api/usuarios/convites/`, um por pessoa | Limite do plano: 422 `PLT-03`; e-mail em uso: 409 |

## Recebimentos da empresa (`FIN-04`, passo 10) · fase 1 (T-358)

Servido no host da empresa e implementado em `plataforma/api/`. Usa `conectar_recebimentos` e `atualizar_recebimentos`, que já existem (T-029), e a `ContaPagamento` no `public` (ADR 0007). Liga o Pix e o boleto pelo parceiro: `POST .../cobranca/` de `financeiro.md` deixa de responder `recebimentos_desligados` quando a subconta fica `aprovada`.

**Quem:**
- Administrador. Outro perfil: 403 `permissao`.
- Token de suporte: 403 `PLT-07` nos dois modos, porque os dados são cadastrais e financeiros da empresa no parceiro.
- Plano sem `recebimento_parceiro` (Essencial): 403 `PLT-12` nas duas rotas, com a mensagem de `financeiro.md` ("Seu plano não inclui Pix e boleto automáticos. Para usar, mude de plano.").

### GET /api/recebimentos/

200:
```json
{ "situacao": "pendente",
  "rotulo": "Em análise pelo parceiro",
  "mensagem": "O parceiro está conferindo o cadastro. Enquanto isso, registre os pagamentos à mão em Contas a receber.",
  "conectado_em": "2026-10-07T13:20:00Z",
  "sugestao": null,
  "acoes": { "conectar": false } }
```

**`situacao`, `rotulo` e `mensagem` (textos prontos):**

| `situacao` | `rotulo` | `mensagem` |
| --- | --- | --- |
| `desconectado` | "Não conectado" | "Conecte para gerar Pix e boleto e dar baixa sozinho." |
| `pendente` | "Em análise pelo parceiro" | o texto do exemplo acima |
| `aprovada` | "Recebimentos ligados" | "Pix e boleto saem pelo parceiro, e a baixa é feita sozinha." |
| `recusada` | "Cadastro recusado" | "O parceiro recusou o cadastro. Fale com a equipe Giro." |

- **`acoes.conectar`:** `true` só em `desconectado`. Um novo pedido depois da recusa fica com a equipe Giro no MVP, e o produto decide se a tela ganha isso.
- **`sugestao`:** só em `desconectado`, com os campos pré-preenchidos para o formulário: `{ nome, documento, email, celular, cep, logradouro, numero, complemento, bairro }`. Vêm da razão social e do CNPJ da empresa, do e-mail e do celular do administrador que está logado e do endereço da matriz (B-03 da T-384). O administrador confere e corrige.
- **Consulta ao parceiro:** em `pendente`, o `GET` chama `atualizar_recebimentos` no máximo uma vez por minuto por empresa, com trava atômica no Redis (`cache.add`) por empresa. Quem não pega a trava responde a situação gravada (B-01 da T-384). Se o parceiro está fora do ar, responde a situação gravada, sem erro. Na transição para `aprovada`, marca o passo `recebimentos` (`IMP-07`, acima) e grava `conta_pagamento.aprovada` na auditoria `configuracoes`, regra `FIN-04`. Na transição para `recusada`, grava `conta_pagamento.recusada`.

### POST /api/recebimentos/

Corpo:
```json
{ "nome": "Moto Rápida Locadora LTDA", "documento": "12345678000195", "email": "financeiro@motorapida.com.br",
  "celular": "85998124410", "cep": "60110000", "logradouro": "Av. Santos Dumont", "numero": "1500",
  "complemento": "", "bairro": "Aldeota", "faturamento_mensal_centavos": 5000000, "tipo_empresa": "LIMITED" }
```

`tipo_empresa` vem da lista do parceiro: `MEI`, `LIMITED`, `INDIVIDUAL`, `ASSOCIATION`.

- **201:** o corpo do `GET`, com `situacao: "pendente"`. Chama `conectar_recebimentos` e grava `conta_pagamento.criar` (já existe). **Não marca o passo:** o passo só conta na aprovação.
- **400 `validacao`:** CNPJ ou CPF com dígito errado, CEP fora de 8 dígitos, celular fora de 10 ou 11 dígitos, faturamento menor ou igual a zero.
- **409 `recebimentos_conectados`:** já existe subconta, em qualquer situação.
- **422 `parceiro_recusou`:** com a mensagem do parceiro. Nada é gravado (CA-029-02).
- **503 `parceiro_indisponivel`:** nada é gravado.
- **A chave da subconta e o token do webhook nunca saem na resposta** (S-05, S-14).
- **Trava (M-01 da T-384):** trava a empresa antes de chamar o parceiro. Dois envios ao mesmo tempo criam uma subconta só, e o outro recebe 409 `recebimentos_conectados`.
- **O corpo vai só ao parceiro (B-02 da T-384):** não é gravado no Giro, não entra no evento `conta_pagamento.criar` nem em log.
- **Limite (B-02 da T-384):** 10 envios por hora por empresa; acima disso, 429 `muitas_requisicoes`.

**A tela de referência pede mais do que a API faz** (`Onboarding-Recebimentos`; o design-system ajusta a tela):
- **Banco, agência, conta e chave Pix:** a transferência automática para a conta da locadora fica para depois (S-05, `financeiro.md`, "Devoluções ao cliente").
- **Interruptores de Pix automático, boleto e cartão recorrente:** as formas vêm do plano e da cobrança, sem escolha por empresa no MVP. O boleto já vem com o Pix (T-305).
- **"Lembretes no WhatsApp":** é a régua da `AUT-03`, fixa, sem configuração.
- **O que o formulário tem:** os campos do corpo acima.

Testes: `test_fin_04_conectar_recebimentos`, `test_fin_04_recebimentos_aprovada_liga_a_cobranca`, `test_plt_12_recebimentos_essencial_403`, `test_plt_07_recebimentos_recusa_suporte` e `test_imp_07_recebimentos_so_com_a_subconta_aprovada`.

---

## Módulos por plano (`PLT-12`, ADR 0024)

O conjunto da empresa é `recursos_da_empresa()`: os `recursos` do plano atual, menos `locacoes_vistoria` quando o ramo (`ConfiguracaoEmpresa.atividade`, passo 7) não aluga e menos `vendas_comissoes` quando não vende. `GIRO_MODULOS_ATIVOS` continua global e só esconde do menu o app ainda não entregue.

**Recusa.** Rota de módulo desligado, em leitura e escrita, para qualquer perfil e para o token de suporte, antes da conferência de perfil e filial:

| HTTP | Corpo |
| --- | --- |
| 403 | `{ "codigo": "PLT-12", "mensagem": "Seu plano não inclui {módulo}. Para usar, mude de plano.", "detalhes": { "recurso": "<recurso>", "motivo": "plano" } }` |
| 403 | `{ "codigo": "PLT-12", "mensagem": "Sua empresa não está configurada para {alugar\|vender}. Mude em Configurações.", "detalhes": { "recurso": "<recurso>", "motivo": "ramo" } }` |

`{módulo}` é o nome do recurso: Locação e vistoria, Contas a receber, Contrato digital, Vendas e comissões, Manutenção e despesas, Conciliação, Relatórios, Pix e boleto automáticos, Cobrança pelo WhatsApp.

**Rotas por recurso.** As views declaram `recurso_do_plano` (ou `recurso_por_acao`); o teste das rotas confere esta tabela.

| Recurso | Rotas |
| --- | --- |
| `locacoes_vistoria` | `/api/locacoes/...`, `/api/vistorias/...` (inclusive agenda e avarias), `/api/devolucoes/...`. Ficam abertas (núcleo, `veiculos`): `/api/extras/...` e os preços do veículo. `/api/planos-especiais/...`, `/api/planos-compra/...` e `/api/categorias/...` saíram na T-522 |
| `contas_receber` | nenhuma rota fecha no MVP (todos os planos têm): `/api/financeiro/contas-receber/...`, `/api/financeiro/caixas/...`, devoluções ao cliente |
| `contrato_digital` | nenhuma rota fecha (todos os planos têm) |
| `vendas_comissoes` | `/api/vendas/...` (fase 2), `/api/financeiro/comissoes/...` (fase 2) |
| `manutencao_despesas` | `/api/manutencao/...` (fase 2), `/api/financeiro/despesas/...` (inclusive exportar) |
| `conciliacao` | `/api/financeiro/conciliacao/...` (fase 2) |
| `relatorios` | `/api/relatorios/...` (fase 2). **Não** fecham: `/api/painel/...` e `/api/configuracoes/` |
| `recebimento_parceiro` | `POST /api/financeiro/contas-receber/{id}/cobranca/` (Pix e boleto pela subconta), cobrança recorrente (`AUT-04`), passo `recebimentos` e as rotas da subconta da empresa (`ContaPagamento`). O webhook do parceiro não fecha: pagamento de cobrança gerada antes do downgrade ainda baixa a conta |
| `cobranca_whatsapp` | nenhuma rota fecha: `cobrar/` e `cobrar-em-lote/` continuam, só sem o canal WhatsApp (`financeiro.md`) |
| núcleo (nenhum recurso) | `POST /api/veiculos/{id}/excluir/` (`VEI-22`) e `POST /api/clientes/{id}/excluir/` (`CLI-13`), T-515: abertas em todos os planos. O histórico que impede excluir conta mesmo com o módulo desligado (os contadores `historico_*` não levam `recurso=`) |

Rotas que ainda não existem entram na tabela com o contrato do módulo delas; quem escreve o contrato diz o recurso.

**Implantação.** Sem `recebimento_parceiro`, o passo `recebimentos` sai da lista de `PASSOS_IMPLANTACAO` da empresa: no Essencial são 8 passos, e `concluidos`, `total` e `faltam` (`configuracoes.md`, `GET /api/plataforma/empresas/{id}/`) contam 8. Passo `recebimentos` já marcado continua guardado e volta a contar ao subir de plano.

**Downgrade.** O que está aberto nos módulos que saem recusa o downgrade (`assinatura.md`, 422 `PLT-04` com `detalhes.abertos`; grupos na ADR 0024, item 7), e também a atividade que o plano novo não aceita (`detalhes.atividade`: quem só vende não vai para o Essencial, ADR 0024, item 10). O painel da plataforma (`mudar-plano`, fase 2) usa o mesmo serviço e a mesma recusa.

**Ramo.** Trocar o ramo (passo 7 e Configurações, `PUT /api/ramo/` em `empresas.md`) passa pela mesma conta: as atividades aceitas no plano atual (Essencial: `aluga` e `ambos`) e o que está aberto nos módulos que saem, com o grupo `locacoes` a mais (422 `PLT-12`, ADR 0024, item 9).

## Interface interna para os outros apps (não é HTTP)

Os apps da empresa usam só estas funções do `plataforma` (ADR 0011):

| Função | Uso |
| --- | --- |
| `plataforma.selectors.empresa_atual()` | `Empresa` do schema corrente (via `connection.tenant`). |
| `plataforma.selectors.uso_do_plano()` | O mesmo dicionário `uso` de `GET /api/assinatura/`. |
| `plataforma.services.exigir_limite(item)` | `item` ∈ `veiculos`, `filiais`, `usuarios`. Levanta `LimiteDoPlano` → 422 `{ "codigo": "PLT-03", "mensagem": "Seu plano permite até 3 filiais. Para abrir outra, mude de plano.", "detalhes": { "item": "filiais", "usado": 3, "limite": 3 } }`. Chamada pelo serviço de criação de filial, veículo (inclusive importação, `IMP-03`) e convite de usuário, dentro da transação, com `SELECT ... FOR UPDATE` no `UsoEmpresa` para duas criações simultâneas não passarem do limite. |
| `plataforma.services.atualizar_uso(item, delta)` | Mantém `UsoEmpresa` em dia; chamada pelos mesmos serviços ao criar, desativar ou reativar. A tarefa noturna `plataforma.recalcular_uso` corrige qualquer diferença contando de verdade em cada schema. |
| `plataforma.services.registrar_passo_implantacao(passo)` | Marca o passo da implantação e move o funil (`IMP-05`). |
| `plataforma.services.copiar_endereco_da_matriz(endereco)` | Chamada por `filiais.services.criar_filial` quando a filial nasce matriz; grava o endereço da nota da assinatura só se a empresa ainda não tem (`PLT-15`, `assinatura.md`). |
| `plataforma.services.concluir_implantacao(objeto)` | Na confirmação da 1ª locação (ou venda), marca o passo `primeira_locacao` uma vez só, com o evento `implantacao.concluir` na auditoria da empresa (`IMP-01`). |
| `plataforma.services.contar_locacao()` | Na confirmação de cada locação, soma 1 a `UsoEmpresa.locacoes_total` depois do commit, sem trava longa (T-525). `locacoes` também registra o contador `locacoes_total` (`registrar_contador`) para a correção noturna. |
| `plataforma.services.registrar_acesso()` | Atualiza `ultimo_acesso_em` (no máximo 1 escrita a cada 5 min por empresa). |
| `plataforma.selectors.recursos_para(plano, atividade)` | Função pura: `plano.recursos` menos `locacoes_vistoria` quando `atividade` não aluga e menos `vendas_comissoes` quando não vende. Base de `recursos_da_empresa`, do downgrade e da troca de ramo (ADR 0024, itens 2, 7 e 9). |
| `plataforma.selectors.atividades_aceitas(plano)` | Atividades com pelo menos um módulo de operação (`locacoes_vistoria` ou `vendas_comissoes`) em `recursos_para(plano, atividade)`, na ordem `aluga`, `vende`, `ambos`. Essencial: `("aluga", "ambos")` (ADR 0024, item 10). |
| `plataforma.selectors.recursos_da_empresa(empresa=None)` | `frozenset` dos recursos ligados (plano e ramo, ADR 0024). Os apps de cima usam `comum.empresa.tem_recurso(recurso)`, que `plataforma` registra no `ready()`; no `public`, `True`. Lido uma vez por pedido. |
| `plataforma.services.pendencias_dos_modulos(empresa, recursos_que_saem)` | Entra no schema da empresa e soma os grupos registrados em `comum.modulos.registrar_pendencia` para os recursos que saem; devolve a lista `abertos` de `assinatura.md` (só grupos com quantidade > 0). Com `empresa=None`, conta no schema corrente. Usada por `mudar_plano` (pedido, simulação e `excede`), por `gerar_faturas` e por `empresas.services.mudar_ramo` (ADR 0024, item 9). |

Ao chegar a 90% de um item, `exigir_limite`/`atualizar_uso` agendam a notificação "limite do plano em 90%" para os administradores (uma vez por item e por mês).
