# Meu perfil: dados, foto, e-mail, segurança, aparência, avisos e atividade

**Dono:** arquiteto · **Versão:** 08 dez 2026 (T-538, pedido do dono de 08 dez 2026) · **App:** `contas` (schema da empresa), com `notificacoes` e `auditoria` · **Regras:** USR-02, USR-06, USR-10 a USR-17 (Produto, T-538), AUD-01, AUD-05 · **ADRs:** 0008, 0013, 0014, 0032, 0036, 0048 (nova) · **Telas:** `Perfil-Desktop`, `Perfil-Mobile`, `Componente-Perfil` (#858) · **Critérios:** do Produto, T-538

Convenções gerais em `README.md`. Este contrato estende `contas.md` (login, `eu`, sessões, senha, 2 etapas) e não repete o que lá está; onde muda algo de lá, diz.

## Onde mora o usuário

O usuário da locadora é o `contas.Usuario` do **schema da empresa** (ADR 0008). Tudo deste contrato roda no host da empresa (`<subdominio>.<dominio>/api/`), no schema dela. O `public` só entra em dois pontos, sem dado novo:

- o e-mail é único **dentro da empresa** (a tabela `contas_usuario` existe em cada schema, `Lower(email)` único no schema): a mesma pessoa pode ter o mesmo e-mail em duas locadoras, com duas contas;
- `Empresa.responsavel_email` e `email_cobranca` (no `public`, assinatura) **não** mudam quando o administrador troca o e-mail de acesso: são o contato da assinatura e mudam em `Admin-Assinatura`.

O usuário da plataforma (`public`, painel `admin.`) **não** tem Meu perfil nesta tarefa.

O token de suporte (`PLT-07`) recebe 403 `PLT-07` em todas as rotas deste contrato que escrevem, como já acontece no `PATCH eu`. Ele lê o `eu` (faixa do suporte) e nada mais daqui: foto, sessões, atividade e preferências da pessoa não são rotas de leitura do suporte.

## O que já existe e o que é novo

| Parte da tela | Já existe | Novo nesta tarefa |
| --- | --- | --- |
| Nome, celular | `PATCH /api/auth/eu/` `{ nome, celular }` | `apelido` ("Como prefere ser chamado"); `iniciais` e `cartao` no `eu` |
| Foto | — | `foto` no `Usuario`; `PUT`/`DELETE /api/auth/eu/foto/`; `foto_url` no `eu` |
| E-mail | — (o `PATCH eu` recusa e-mail) | `TrocaEmail`; pedir, confirmar pelo link, aviso ao e-mail antigo |
| Senha | `POST /api/auth/senha/trocar/` | `senha_trocada_em` no `Usuario`, no `eu` |
| 2 etapas | configurar, ativar, desativar, códigos de recuperação, reconfirmar | `obrigatorio_por` no `eu`; 2 etapas recentes para trocar de autenticador, desativar e gerar códigos novos |
| Aparelhos conectados | `GET /api/auth/sessoes/`, encerrar uma, encerrar as outras | `cidade` na sessão (ADR 0048) |
| Aparência | — | `tema` no `Usuario`, no `eu` e no `PATCH eu` |
| Avisos para mim | `notificacoes.Notificacao` e `avisar()`; **sem** API do sino, **sem** tela do sino, **sem** push | `PreferenciaAviso`; `GET`/`PATCH /api/auth/eu/avisos/`; filtro no `avisar()`; e-mail do resumo do dia (tarefa do Beat) |
| Atividade recente | auditoria (`AuditEvent`, textos prontos); consulta só do administrador | `GET /api/auth/eu/atividade/`, só os eventos da própria pessoa |
| Perfil no pé do menu | botão "Sair" na casca | `cartao` no `eu` (nome, iniciais, foto, linha de baixo) |

## Modelo de dados (migrações só de acréscimo)

`contas.Usuario` (nos dois schemas, como hoje; no `public` os campos ficam vazios e sem uso):

| Campo | Tipo | Observação |
| --- | --- | --- |
| `apelido` | texto(40), vazio | "Como prefere ser chamado". Vazio: o primeiro nome |
| `foto` | `FileField` privado, vazio | `comum.arquivos.armazenamento_privado`, caminho `<schema>/contas/usuario/<id>/<uuid>.jpg` |
| `tema` | enum `claro`, `escuro`, `sistema`; padrão `claro` | |
| `senha_trocada_em` | momento, nulo | gravado por `trocar_senha`, `redefinir_senha` e pelo aceite do convite (a senha criada) |

- Migração de dados de `senha_trocada_em`: quem tem convite aceito recebe `Convite.aceito_em`; quem não tem fica nulo (a tela não mostra data). Idempotente.
- `CAMPOS_AUDITORIA` do `Usuario`: `apelido` e `tema` inteiros; `foto` omitida (`{"alterado": true}`); `senha_trocada_em` inteiro.

`contas.Sessao`: `cidade` texto(80), vazio (ADR 0048). Classificação na auditoria: omitir (não vai para evento).

`contas.TrocaEmail` (novo, schema da empresa, `ModeloBase`):

| Campo | Tipo | Observação |
| --- | --- | --- |
| `usuario` | FK `Usuario`, CASCADE | |
| `email_novo` | email | normalizado em minúsculas |
| `token_hash` | texto(64), único | SHA-256 do token; o token só existe no e-mail |
| `sessao` | FK `Sessao`, nulo, SET_NULL | a sessão que pediu: continua aberta ao confirmar |
| `expira_em` | momento | pedido + 1 hora (`VALIDADE_DO_LINK_DE_SENHA`) |
| `confirmada_em`, `cancelada_em` | momento, nulo | |

- Restrição: um pedido em aberto por usuário (`UniqueConstraint(usuario) WHERE confirmada_em IS NULL AND cancelada_em IS NULL`). Pedido novo cancela o anterior na mesma transação.
- `CAMPOS_AUDITORIA`: `token_hash` omitido; `email_novo` inteiro (e-mail do funcionário, ADR 0014, item 3).

`notificacoes.PreferenciaAviso` (novo, schema da empresa):

| Campo | Tipo | Observação |
| --- | --- | --- |
| `usuario` | FK `contas.Usuario`, CASCADE | |
| `grupo` | enum `parcela_atrasada`, `aprovacao_pedida`, `manutencao_chegando`, `documento_vencendo`, `resumo_do_dia` | |
| `ligado` | bool | |

- Único `(usuario, grupo)`. Sem linha vale o padrão do grupo: ligado para os quatro avisos, desligado para `resumo_do_dia` (como a tela). O `PATCH` grava a linha do grupo mudado, ligado ou não; a leitura completa os grupos sem linha com o padrão.
- `notificacoes` fica acima de `contas` na ordem da ADR 0011 (já usa `get_user_model()`), então a FK é permitida.

Atualizar `docs/decisoes/modelo-de-dados.md` (item 7 e apoio `Sessao`) está neste PR.

---

## GET /api/auth/eu/ (acréscimos)

Os campos de hoje continuam iguais. Entram:

```json
{
  "apelido": "Mariana",
  "como_chamar": "Mariana",
  "iniciais": "MC",
  "foto_url": "https://.../contas/usuario/4/9f2c...jpg?X-Amz-...",
  "tema": "claro",
  "senha_trocada_em": "2026-10-08T14:20:00Z",
  "troca_email_pendente": { "email_novo": "mariana.costa@gmail.com", "expira_em": "2026-12-08T15:40:00Z" },
  "dois_fatores": { "ativo": true, "obrigatorio": true, "obrigatorio_por": "perfil", "metodo": "aplicativo", "codigos_recuperacao_restantes": 8 },
  "cartao": { "nome": "Mariana Costa", "iniciais": "MC", "foto_url": "...", "linha": "Administrador · todas as filiais" },
  "rotulo_perfil": "Administrador",
  "rotulo_filiais": "Todas (3)"
}
```

- `como_chamar`: o `apelido` ou, vazio, o primeiro nome. É o que o "Bom dia" do início usa.
- `iniciais`: primeira letra do primeiro e do último nome, maiúsculas ("Lúcia Fernanda de Freitas" → "LF"; nome de uma palavra → uma letra).
- `foto_url`: link assinado de 15 minutos, gerado a cada `GET` (`AUD-05`), ou `null` sem foto. O frontend não guarda o link além da vida da consulta do `eu`; vencido, ele relê o `eu`.
- `senha_trocada_em`: `null` quando não se sabe; a tela então mostra a linha "Senha" sem data. A frase "trocada há 2 meses · 08 out" é da tela, a partir da data (datas relativas são formatação, não cálculo de negócio; mesmo padrão das outras telas).
- `troca_email_pendente`: `null` sem pedido em aberto e não vencido.
- `dois_fatores.obrigatorio_por`: `perfil` (administrador e financeiro, `USR-02`), `empresa` ("exigir para todos" em `ConfiguracaoEmpresa`) ou `null` (opcional). `metodo`: `aplicativo` ou `null` (sem 2 etapas). A frase "aplicativo autenticador · obrigatória para administradores" é montada pela tela com esses dois campos e o `rotulo_perfil`, com o texto do Produto.
- `cartao.linha`, `rotulo_perfil` e `rotulo_filiais`: texto pronto da API, pelas regras do Produto (gênero e linha de baixo, T-538). `rotulo_filiais` é o valor do campo só leitura "Filiais".
- Token de suporte: o `eu` do suporte não muda (`dados_do_eu_suporte`); nenhum desses campos vem nele.

## PATCH /api/auth/eu/ (acréscimos)

Corpo: `{ nome?, apelido?, celular?, tema? }`. E-mail, perfil e filiais continuam fora (400 `validacao` no campo, como hoje para `email`). 200: igual ao `GET`.

- `nome`: obrigatório não vazio, até 150. `apelido`: até 40, vazio volta ao primeiro nome. `celular`: só dígitos, 10 ou 11 com DDD (a tela formata), vazio permitido. `tema`: um dos três.
- Evento `usuario.editar_meus_dados` (`seguranca`, objeto o próprio usuário) com `antes`/`depois` dos campos mudados, inclusive `tema`. Nenhum evento quando nada mudou.
- O frontend aplica o `tema` na hora e guarda uma cópia local (só para não piscar ao abrir); o valor que vale é o do `eu`.

## Foto

### PUT /api/auth/eu/foto/
`multipart/form-data`, campo `arquivo`. Qualquer usuário (não o suporte).

1. `comum.arquivos.validar` com os tipos desta rota: JPG, PNG ou WebP pelo conteúdo, até 5 MB. Qualquer recusa responde 400 `validacao` no campo `arquivo` com uma mensagem só: "Envie uma foto JPG, PNG ou WebP de até 5 MB." (`validar` ganha o parâmetro dos tipos aceitos e do tamanho; as outras rotas não mudam).
2. Orientação do EXIF aplicada aos pixels; recorte do quadrado do centro; redução para 256 × 256 px; regravada do zero em JPG qualidade 85, sem EXIF, GPS, ICC nem texto (`sem_metadados`, ADR 0036, item 2). Síncrono.
3. Grava a nova, troca `Usuario.foto` e apaga o arquivo antigo depois do commit (`transaction.on_commit`).

200: igual ao `GET eu` (com o `foto_url` novo). Evento `usuario.trocar_foto` (`seguranca`, sem o arquivo nem o caminho). Limite: 10 envios por hora por usuário (`comum.limites`, 429 `muitas_requisicoes`).

### DELETE /api/auth/eu/foto/
204. Apaga o arquivo depois do commit; a tela volta às iniciais. Evento `usuario.remover_foto`. Sem foto: 204 também, sem evento.

**Quem vê a foto:** a própria pessoa, pelo `eu`. A lista de Usuários e outras telas não mostram foto nesta tarefa; quando mostrarem, sai o mesmo link assinado pelo serializer delas.

## Troca de e-mail

### POST /api/auth/eu/email/
Corpo: `{ email_novo, senha }`.

1. Confere a senha (a mesma função do `senha/trocar/`: senha errada conta tentativa da `USR-06` e responde 400 `validacao` no campo `senha`; bloqueio, 429 `USR-06`).
2. **2 etapas recentes** (ADR 0032) para quem tem autenticador: sem `auth_time` dos últimos 15 minutos, 403 `2fa_recente` com a mensagem "Confirme o código do autenticador para trocar o e-mail de acesso." A tela segue "Como a tela trata o 403 `2fa_recente`" (`contas.md`). Quem não tem 2 etapas passa só com a senha.
3. `email_novo` normalizado (minúsculas, sem espaços). Igual ao atual: 400 `validacao` "Este já é o seu e-mail de acesso." Usado por outra pessoa da empresa (qualquer status): 409 `email_em_uso`, "Este e-mail já é usado por outra pessoa desta empresa." (o administrador já vê essa informação em Usuários; dentro da empresa não é segredo).
4. Cancela o pedido em aberto, cria o `TrocaEmail` com a `sessao` atual e manda, depois do commit, com o remetente da locadora (`notificacoes.remetente()`):
   - ao **e-mail novo**: o link `https://<subdominio>.<dominio>/entrar/confirmar-email#<token>`, válido por 1 hora, uso único;
   - ao **e-mail atual**: o aviso de que foi pedida a troca para `m***@g***.com` (o novo mascarado), sem link, com "Se não foi você, troque sua senha e fale com o administrador."

202: `{ "mensagem": "Enviamos um link para mariana.costa@gmail.com. Ele vale por 1 hora.", "troca_email_pendente": { ... } }`. O e-mail de acesso **não** muda ainda.

Limite: 3 pedidos por usuário por hora (429 `muitas_requisicoes`). Evento `usuario.pedir_troca_email` (`seguranca`, `depois.email_novo` inteiro, sem token).

### DELETE /api/auth/eu/email/
Cancela o pedido em aberto. 204. Evento `usuario.cancelar_troca_email`.

### POST /api/auth/eu/email/confirmar/
**Público** (a pessoa pode abrir o link no celular, sem sessão). Corpo: `{ token }` (nunca na URL; a página lê o fragmento, apaga-o da barra com `history.replaceState` e manda no corpo, como `/entrar/redefinir`). Limite das rotas públicas de `auth/` (30 por minuto por IP).

Na mesma transação, com o usuário travado:

1. Token inexistente, já usado, cancelado ou vencido: 410 `link_expirado`, "Este link venceu. Peça a troca de novo em Meu perfil." (uma resposta só para os quatro casos).
2. Usuário não `ativo`: 410 `link_expirado` também.
3. `email_novo` passou a ser de outra pessoa da empresa entre o pedido e agora: 409 `email_em_uso`; o pedido fica cancelado.
4. Troca `Usuario.email`, grava `confirmada_em`.
5. Encerra **todas as sessões da pessoa menos a do pedido** (`TrocaEmail.sessao`, se ainda ativa), motivo novo `email_alterado` em `MotivoRevogacao`. A senha e as 2 etapas não mudam.
6. Depois do commit: aviso ao **e-mail antigo**, "Seu e-mail de acesso mudou para m***@g***.com. Se não foi você, fale com o administrador."

200: `{ "mensagem": "Pronto. Seu e-mail de acesso agora é mariana.costa@gmail.com." }`. A página mostra a mensagem e o botão "Entrar". Evento `usuario.trocar_email` (`seguranca`, `antes.email` e `depois.email` inteiros, ator o próprio usuário, com IP e aparelho de quem confirmou).

**O que não muda:** o rótulo da conta no aplicativo autenticador continua com o e-mail antigo (é só um nome no celular da pessoa; o código continua valendo). Convites e reenvios não existem para quem já é `ativo`.

## Senha e 2 etapas (o que muda em `contas.md`)

- `POST /api/auth/senha/trocar/` continua igual e passa a gravar `senha_trocada_em`. A tela "Trocar senha" é uma janela em Meu perfil com senha atual, senha nova e a regra de força já existente; depois do 204 mostra "Senha trocada. Os outros aparelhos foram desconectados."
- **2 etapas recentes (ADR 0032)** passam a valer também em:
  - `POST /api/auth/2fa/configurar/` chamado com access de quem **já tem** autenticador confirmado (trocar de celular); quem ainda não tem continua sem essa exigência;
  - `POST /api/auth/2fa/desativar/` (além da senha);
  - `POST /api/auth/2fa/codigos-recuperacao/` (além da senha).
  Mensagens do 403 `2fa_recente`: "Confirme o código do autenticador para trocar o aparelho.", "...para desligar a verificação em 2 etapas.", "...para gerar códigos novos." A reconfirmação aceita código de recuperação, então quem perdeu o celular ainda troca de aparelho.
- "Gerenciar" (2 etapas) abre uma janela com, conforme o `eu`: "Trocar de aparelho" (configurar e ativar, que já trocam o autenticador confirmado pelo novo), "Gerar códigos de recuperação novos" e "Desligar" (só quando `obrigatorio` é falso). Quem não tem 2 etapas vê "Ativar" (fluxo de hoje).
- Eventos: os que já existem (`usuario.ativar_2fa`, `usuario.desativar_2fa`, `usuario.gerar_codigos_recuperacao`); trocar de aparelho grava `usuario.trocar_autenticador`.

## Aparelhos conectados (o que muda em `contas.md`)

`GET /api/auth/sessoes/` ganha `cidade` em cada item ("Fortaleza, CE" ou `""`, ADR 0048). O mesmo campo entra em `GET /api/usuarios/{id}/sessoes/` (administrador). Nada mais muda: `aparelho` ("Chrome no Windows"), `tipo` (ícone de computador ou celular), `ultimo_uso` (a tela formata "agora", "ontem, 21:14"), `atual` ("Este aparelho", sem botão), encerrar uma e encerrar as outras.

- "agora": a tela mostra "agora" para a sessão `atual`; para as outras, a data relativa de `ultimo_uso` (que a API atualiza no máximo a cada 5 minutos, ADR 0014).
- "Sair de todos os outros aparelhos" só aparece com mais de uma sessão; sem confirmação extra (as rotas já existem e não pedem senha).
- "Sair da conta" (topo da tela e ícone do pé do menu) é o `POST /api/auth/sair/` de hoje: encerra só esta sessão, sem confirmação (Componente-Perfil).

## Avisos para mim

### GET /api/auth/eu/avisos/
200:
```json
{
  "resultados": [
    { "grupo": "parcela_atrasada", "ligado": true },
    { "grupo": "aprovacao_pedida", "ligado": true },
    { "grupo": "manutencao_chegando", "ligado": true },
    { "grupo": "documento_vencendo", "ligado": true },
    { "grupo": "resumo_do_dia", "ligado": false }
  ]
}
```
Sempre os cinco, na ordem da tela. Títulos e descrições ("quando um cliente passa do vencimento", "todo dia às 19h") são textos fixos da tela, do Produto.

### PATCH /api/auth/eu/avisos/
Corpo: `{ "grupo": "resumo_do_dia", "ligado": true }` (uma chave por vez, como o clique). 200: a lista inteira. 400 `validacao` para grupo fora da lista. Evento `usuario.preferencia_aviso` (`configuracoes`, `antes`/`depois`).

### Como a preferência vale

- `notificacoes.avisar(...)` ganha o parâmetro `grupo` (opcional). Com `grupo`, tira dos destinatários quem desligou o grupo antes de gravar o aviso no sino **e** antes do e-mail que acompanha o aviso (`por_email`). Sem `grupo`, o aviso sai para todos, como hoje.
- **Aviso urgente sempre chega:** com `urgente=True` (tarefa urgente, ex.: documento vencido com veículo alugado, `AUT-06`), a preferência não vale.
- Cada app passa o `grupo` nas suas chamadas. Hoje: `documento_vencendo` (`veiculos`, `AUT-06`, aviso de 30 dias) e `despesa_para_aprovar` (`financeiro`) → `aprovacao_pedida`. Os outros avisos que já existem (caixa com diferença, contato pelo site, veículo parado, locação não retirada, reembolso a fazer, pendência do pagamento etc.) ficam sem grupo e sempre chegam, até o Produto pôr cada um num grupo.
- **Grupos sem aviso hoje:** os pedidos de aprovação de desconto, cancelamento e estorno (`APR-01` a `APR-06`) não avisam ninguém; `parcela_atrasada` e `manutencao_chegando` não têm aviso. A preferência fica guardada e passa a valer quando o aviso existir. Criar esses avisos é regra do Produto (quem recebe e quando) e não está nesta tarefa, salvo decisão do Orquestrador.
- **"No sino do sistema e no celular":** o sino é o mesmo no computador e na versão celular do sistema. **Push nativo não existe** e não entra nesta tarefa (Web Push pede ADR própria: chaves VAPID, service worker, consentimento). Não existe hoje nem API nem tela do sino: até o sino existir, a preferência só muda os e-mails que acompanham os avisos.

### Resumo do dia por e-mail

- Tarefa `notificacoes.mandar_resumo_do_dia` no Beat, 19:00 `America/Sao_Paulo`, em cada schema de empresa ativa (ADR 0012), para quem está `ativo` e ligou `resumo_do_dia`.
- Conteúdo: definido pelo Produto (T-538). Padrão técnico: os avisos do sino recebidos pela pessoa no dia, em ordem, com o link de cada um; sem aviso no dia, o e-mail não sai.
- Uma vez por pessoa por dia: chave `resumo:<data>` gravada antes do envio; execução perdida não manda o do dia anterior.
- Remetente da locadora, marca da locadora. Sem evento de auditoria por envio.

## Atividade recente

### GET /api/auth/eu/atividade/
Qualquer usuário (não o suporte, 403 `PLT-07`). Os 3 eventos de auditoria mais recentes da empresa com `ator.tipo = usuario` e `ator.id` = a própria pessoa, sem limite de data. Eventos feitos no modo suporte não são da pessoa e não aparecem.

200:
```json
{
  "resultados": [
    { "id": 50311, "ocorrido_em": "2026-12-08T12:12:00Z", "frase": "entrou pelo Chrome" },
    { "id": 50211, "ocorrido_em": "2026-10-07T13:30:00Z", "frase": "aprovou desconto da LOC-2856" },
    { "id": 50190, "ocorrido_em": "2026-10-06T18:02:00Z", "frase": "convidou João Silva" }
  ],
  "ver_tudo": true
}
```

- `frase`: texto pronto, curto, sem o nome de quem fez, começando em minúscula. `auditoria.textos` ganha, por ação, um formatador da frase curta; a ação sem ele usa o `resumo` de sempre com a primeira letra em minúscula. `usuario.entrar` usa o navegador do `aparelho` do evento ("entrou pelo Chrome"). A tela não monta frase.
- `ver_tudo`: `true` só para quem pode consultar a auditoria (administrador); a tela mostra "Ver tudo na auditoria" só então.
- Nenhum `antes`/`depois`, IP ou detalhe do evento sai por aqui.
- A versão celular não mostra a atividade (referência `Perfil-Mobile`); a rota é a mesma.

## Perfil no pé do menu (casca)

O `cartao` do `eu` alimenta o `.wl-profile` em todas as telas da locadora (desktop) e o cartão do topo de Mais (celular): avatar de 40 px com a foto ou as iniciais na cor da marca, `cartao.nome` cortado com reticências (nome inteiro no `aria-label`), `cartao.linha` embaixo, e o ícone "Sair da conta" (`POST /api/auth/sair/`). Clicar no nome abre `/perfil`. Nenhuma rota nova.

## Rotas novas (resumo)

| Método e rota | Quem | Limite |
| --- | --- | --- |
| `PUT`, `DELETE /api/auth/eu/foto/` | a pessoa | 10 envios por hora |
| `POST`, `DELETE /api/auth/eu/email/` | a pessoa; `POST` com senha e 2 etapas recentes | 3 pedidos por hora |
| `POST /api/auth/eu/email/confirmar/` | público, token no corpo | 30 por minuto por IP |
| `GET`, `PATCH /api/auth/eu/avisos/` | a pessoa | o das rotas de `auth/` |
| `GET /api/auth/eu/atividade/` | a pessoa | o das rotas de `auth/` |

Rota da tela no frontend: `/perfil` (desktop e celular). Página pública: `/entrar/confirmar-email`.

## Eventos de auditoria novos

Todos `seguranca`, objeto o próprio usuário, sem token, senha, código nem caminho de arquivo, salvo onde dito:

| Ação | Frase da auditoria | Frase curta |
| --- | --- | --- |
| `usuario.editar_meus_dados` | "Editou os próprios dados" | "editou os próprios dados" |
| `usuario.trocar_foto` / `usuario.remover_foto` | "Trocou a foto" / "Removeu a foto" | igual, minúscula |
| `usuario.pedir_troca_email` | "Pediu a troca do e-mail de acesso" | igual |
| `usuario.cancelar_troca_email` | "Cancelou a troca do e-mail de acesso" | igual |
| `usuario.trocar_email` | "Trocou o e-mail de acesso" | igual |
| `usuario.trocar_autenticador` | "Trocou o aparelho do autenticador" | igual |
| `usuario.preferencia_aviso` (`configuracoes`) | "Mudou os avisos" | "mudou os avisos" |

O tom na auditoria segue a regra de sempre (`info` para `seguranca` e `configuracoes`). Os textos finais são do Produto; estes são o padrão.

## Erros (resumo)

| Status | `codigo` | Quando |
| --- | --- | --- |
| 400 | `validacao` | campo inválido; senha errada no pedido de troca de e-mail; e-mail igual ao atual; foto recusada |
| 403 | `2fa_recente` | troca de e-mail, trocar de autenticador, desligar 2 etapas, gerar códigos, sem 2 etapas recentes |
| 403 | `PLT-07` | token de suporte |
| 409 | `email_em_uso` | e-mail de outra pessoa da empresa, no pedido ou na confirmação |
| 410 | `link_expirado` | link de confirmação vencido, usado, cancelado ou inexistente |
| 429 | `USR-06` / `muitas_requisicoes` | bloqueio por tentativas; limites desta tabela |

## Em quantos PRs vai

Depois deste PR (contrato), do PR do Produto (regras USR-10 a USR-17 e critérios) e com o #858 (telas):

1. **Backend 1, dados e segurança da conta:** campos do `Usuario` (`apelido`, `foto`, `tema`, `senha_trocada_em` com a migração de dados), `eu` estendido, `PATCH eu`, foto (`validar` com tipos e tamanho por rota, WebP, recorte), 2 etapas recentes nas três rotas, atividade (frase curta em `auditoria.textos`), eventos e OpenAPI.
2. **Backend 2, troca de e-mail:** `TrocaEmail`, as três rotas, os dois e-mails, `MotivoRevogacao.email_alterado`, eventos.
3. **Backend 3, avisos:** `PreferenciaAviso`, `GET`/`PATCH eu/avisos`, `grupo` no `avisar()` e nas duas chamadas de hoje, tarefa do resumo do dia no Beat.
4. **DevOps + Backend 4, cidade (ADR 0048):** volume e atualização do `.mmdb` (DevOps); `comum.geoip`, `Sessao.cidade`, `cidade` nas duas listas de sessões (backend). Pode ir em paralelo aos outros.
5. **Design System:** tema escuro no frontend (os tokens `[data-theme="dark"]` de `wl-theme.css` em `frontend/src/design-system`), conferindo o contraste da cor da marca no escuro, e o `.wl-profile` como componente.
6. **Frontend:** tela `/perfil` (desktop e celular, idêntica às referências), janelas de trocar senha, gerenciar 2 etapas e trocar e-mail, página `/entrar/confirmar-email`, o perfil no pé do menu e o cartão de Mais, e o tema aplicado na casca. Começa pelo contrato, sem esperar os backends, com os falsos.

São 6 PRs de implementação; o frontend depende do Design System (5) só para o tema escuro.

## Testes obrigatórios (nomes com os códigos do Produto)

- `test_usr_1x_patch_eu_apelido_tema_e_evento`, `test_usr_1x_como_chamar_sem_apelido_e_o_primeiro_nome`
- `test_usr_1x_foto_recorta_256_sem_exif`, `test_usr_1x_foto_recusa_gif_e_acima_de_5mb`, `test_usr_1x_foto_link_assinado_de_15_min`, `test_usr_1x_trocar_foto_apaga_a_antiga`
- `test_usr_1x_troca_email_pede_senha_e_2fa_recente`, `test_usr_1x_troca_email_so_muda_ao_confirmar`, `test_usr_1x_troca_email_encerra_as_outras_sessoes_menos_a_do_pedido`, `test_usr_1x_troca_email_link_vencido_410`, `test_usr_1x_troca_email_em_uso_no_pedido_e_na_confirmacao`, `test_usr_1x_troca_email_avisa_o_email_antigo_nos_dois_momentos`, `test_usr_1x_email_igual_em_outra_empresa_e_permitido`
- `test_usr_02_trocar_autenticador_pede_2fa_recente`, `test_usr_02_desativar_e_codigos_pedem_2fa_recente`
- `test_usr_1x_senha_trocada_em_gravada_na_troca_e_na_redefinicao`
- `test_usr_1x_preferencia_desligada_nao_grava_no_sino_nem_manda_email`, `test_usr_1x_aviso_urgente_ignora_preferencia`, `test_usr_1x_resumo_do_dia_uma_vez_por_dia_e_nao_sai_vazio`
- `test_usr_1x_atividade_so_os_eventos_da_propria_pessoa`, `test_usr_1x_atividade_sem_eventos_do_suporte`, `test_usr_1x_ver_tudo_so_para_o_administrador`
- `test_plt_07_suporte_nao_usa_as_rotas_de_meu_perfil`
- Os da ADR 0048.
