# Meu perfil: dados, foto, e-mail, segurança, aparência, avisos e atividade

**Dono:** arquiteto · **Versão:** 08 dez 2026 (T-538, pedido do dono de 08 dez 2026) · **App:** `contas` (schema da empresa), com `notificacoes` e `auditoria` · **Regras:** USR-02, USR-06, USR-10 a USR-17, AUT-20 a AUT-22 (Produto, #860), AUD-01, AUD-05, PLT-07 · **ADRs:** 0008, 0013, 0014, 0032, 0036, 0048 (nova) · **Telas:** `Perfil-Desktop`, `Perfil-Mobile`, `Componente-Perfil` (#858) · **Critérios:** `docs/qa/criterios/T-538.md` (Produto, #860; CA-538-23 e 24 cobrem os bloqueantes A-2 e A-1 da Segurança; CA-538-25 a 27, a forma de tratamento e o sino) · **Decisões do dono (08 dez 2026):** T-538 · 1 A, 2 B, 3 B, 4 A, 5 A (`pontos-em-aberto.md`): a pessoa escolhe a forma de tratamento, e o sino entra nesta tarefa

Convenções gerais em `README.md`. Este contrato estende `contas.md` (login, `eu`, sessões, senha, 2 etapas) e não repete o que lá está; onde muda algo de lá, diz.

## Onde mora o usuário

O usuário da locadora é o `contas.Usuario` do **schema da empresa** (ADR 0008). Tudo deste contrato roda no host da empresa (`<subdominio>.<dominio>/api/`), no schema dela. O `public` só entra em dois pontos, sem dado novo:

- o e-mail é único **dentro da empresa** (a tabela `contas_usuario` existe em cada schema, `Lower(email)` único no schema): a mesma pessoa pode ter o mesmo e-mail em duas locadoras, com duas contas (`USR-12`, item 2);
- `Empresa.responsavel_email` e `email_cobranca` (no `public`, assinatura, `PLT-02`) **não** mudam quando o administrador troca o e-mail de acesso.

O usuário da plataforma (`public`, painel `admin.`) **não** tem Meu perfil nesta tarefa.

**Suporte (`PLT-07`):** todas as rotas novas deste contrato respondem 403 `PLT-07` ao token de suporte, em todos os métodos, também as de leitura (`GET eu/avisos`, `GET eu/atividade`); na view, `suporte_proibido = True` em todas. O `confirmar` da troca de e-mail é público e ignora o `Authorization` (M-1 da Segurança no #859). As que já existem continuam como estão (`contas.md`: o suporte lê o `eu`, não edita). O pé do menu no modo suporte é montado pelo `eu.suporte`, que já existe (`USR-10`, "Modo suporte").

## O que já existe e o que é novo

| Parte da tela | Já existe | Novo nesta tarefa |
| --- | --- | --- |
| Nome, celular | `PATCH /api/auth/eu/` `{ nome, celular }`; evento `usuario.editar_meus_dados` | `apelido`; `iniciais`, `como_chamar`, `cartao`, rótulos prontos no `eu` |
| Foto | — | `foto` no `Usuario`; `PUT`/`DELETE /api/auth/eu/foto/`; `foto_url` no `eu`, em Usuários e na equipe da filial |
| E-mail | — (o `PATCH eu` recusa e-mail) | `TrocaEmail`; pedir, cancelar, confirmar pelo link; avisos ao e-mail antigo |
| Senha | `POST /api/auth/senha/trocar/`; evento `usuario.trocar_senha` | `senha_trocada_em` no `Usuario` e no `eu` |
| 2 etapas | configurar, ativar, desativar, códigos de recuperação, reconfirmar; eventos `usuario.ativar_2fa`, `desativar_2fa`, `novos_codigos_recuperacao` | `obrigatorio_por` no `eu`; 2 etapas recentes para trocar de aparelho, desligar e gerar códigos |
| Aparelhos conectados | `GET /api/auth/sessoes/`, encerrar uma, encerrar as outras; evento `sessao.encerrar` | `cidade` (ADR 0048); a sessão atual primeiro |
| Aparência | — | `tema` no `Usuario`, no `eu` e num `PATCH` próprio |
| Avisos para mim | `notificacoes.Notificacao` e `avisar()` (sino gravado, e-mail opcional). **Não existe:** API do sino, sino na tela, push | `PreferenciaAviso`; `GET`/`PATCH /api/auth/eu/avisos/`; `grupo` no `avisar()`; API do sino e o sino na casca (ponto T-538 · 3, B); avisos novos (`AUT-21`, pedido de aprovação, manutenção chegando); resumo do dia (`AUT-20`) |
| Atividade recente | auditoria com textos prontos; consulta só do administrador | `GET /api/auth/eu/atividade/` (só os eventos da própria pessoa) e a frase curta |
| Perfil no pé do menu | botão "Sair" na casca | `cartao` no `eu` |

## Modelo de dados (migrações só de acréscimo)

`contas.Usuario` (nos dois schemas, como hoje; no `public` os campos ficam vazios e sem uso):

| Campo | Tipo | Observação |
| --- | --- | --- |
| `apelido` | texto(30), vazio | "Primeiro nome ou apelido" (`USR-11`). Vazio: a primeira palavra do nome |
| `foto` | `FileField` privado, vazio | `comum.arquivos.armazenamento_privado`, caminho `<schema>/contas/usuario/<id>/<uuid>.jpg` (`USR-15`) |
| `tema` | enum `claro`, `escuro`, `sistema`; padrão `claro` | `USR-16` |
| `forma_de_tratamento` | enum `feminino`, `masculino`, vazio; padrão vazio | escolhida pela própria pessoa (ponto T-538 · 2, B; `USR-10`, `USR-11`). Nunca deduzida do nome |
| `senha_trocada_em` | momento, nulo | gravado por `trocar_senha`, `redefinir_senha` e pelo aceite do convite (`USR-13`) |

- Migração de dados de `senha_trocada_em`: quem tem convite aceito recebe o `Convite.aceito_em` mais recente; quem não tem fica nulo (a linha fica sem data, `USR-13`). Idempotente (só preenche nulo).
- O `nome` continua texto(150) no banco; a validação de Meu perfil é até 120 (`USR-11`), sem espaço nas pontas.
- `CAMPOS_AUDITORIA` do `Usuario`: `apelido` e `tema` inteiros; `foto` omitida; `senha_trocada_em` inteiro. O `editar_meus_dados` grava só **quais** campos mudaram (`{"alterado": true}` em cada um, `USR-11`), como o produto pede, sem o valor.

`contas.Sessao`: `cidade` texto(80), vazio (ADR 0048). Fica fora dos eventos (omitir).

`contas.TrocaEmail` (novo, schema da empresa, `ModeloBase`):

| Campo | Tipo | Observação |
| --- | --- | --- |
| `usuario` | FK `Usuario`, CASCADE | |
| `email_novo` | email | normalizado em minúsculas |
| `token_hash` | texto(64), único | SHA-256 do token; o token só existe no e-mail |
| `sessao` | FK `Sessao`, nulo, SET_NULL | a sessão que pediu: continua aberta ao confirmar |
| `expira_em` | momento | pedido + 1 hora (`VALIDADE_DO_LINK_DE_SENHA`) |
| `confirmada_em`, `cancelada_em` | momento, nulo | |

- Um pedido em aberto por usuário: `UniqueConstraint(usuario, condition=confirmada_em IS NULL AND cancelada_em IS NULL)`. Pedido novo cancela o anterior na mesma transação, com o usuário travado.
- `CAMPOS_AUDITORIA`: `token_hash` e `email_novo` omitidos (o evento não leva endereço, `USR-12`, item 6).
- Pedidos confirmados, cancelados ou vencidos há mais de 30 dias são apagados pela tarefa diária de limpeza de `contas` (o `email_novo` pode ser de outra pessoa, digitado errado, e não serve depois; M-6 da Segurança). O evento de auditoria não guarda o endereço e fica.

`notificacoes.PreferenciaAviso` (novo, schema da empresa):

| Campo | Tipo | Observação |
| --- | --- | --- |
| `usuario` | FK `contas.Usuario`, CASCADE | |
| `grupo` | enum `parcela_atrasada`, `aprovacao_pedida`, `manutencao_chegando`, `documento_vencendo`, `resumo_do_dia` | `USR-17` |
| `ligado` | bool | |

- Único `(usuario, grupo)`. Sem linha vale o padrão do grupo: ligado para os quatro avisos, desligado para `resumo_do_dia` (`USR-17`). O `PATCH` grava a linha do grupo mudado; a leitura completa os grupos sem linha com o padrão.
- `notificacoes` fica acima de `contas` na ordem da ADR 0011 (já usa `get_user_model()`), então a FK é permitida.

`docs/decisoes/modelo-de-dados.md` já traz estes campos (neste PR).

---

## GET /api/auth/eu/ (acréscimos)

Os campos de hoje continuam iguais. Entram:

```json
{
  "apelido": "Mariana",
  "como_chamar": "Mariana",
  "iniciais": "MC",
  "foto_url": null,
  "tema": "claro",
  "forma_de_tratamento": "",
  "senha_trocada_em": "2026-08-07T14:20:00Z",
  "troca_email_pendente": null,
  "dois_fatores": { "ativo": true, "obrigatorio": true, "obrigatorio_por": "perfil", "codigos_recuperacao_restantes": 8 },
  "rotulo_perfil": "Administrador",
  "rotulo_filiais": "Todas (1)",
  "cartao": { "nome": "Mariana Costa", "iniciais": "MC", "foto_url": null, "linha": "Administrador" }
}
```

(Seed da Mariana em 07 out, `dados-de-teste.md`.)

- `como_chamar`: o `apelido` ou, vazio, a primeira palavra do nome. É o que o "Bom dia" do início usa (`USR-08`, `USR-11`).
- `iniciais`: primeira letra da primeira e da última palavra do nome, maiúsculas ("Lúcia Fernanda de Freitas" → "LF"; uma palavra → uma letra) (`USR-10`).
- `foto_url`: link assinado de 15 minutos, gerado a cada `GET` (`AUD-05`, `USR-15`), ou `null`. O frontend não guarda o link além da vida da consulta do `eu`; vencido, relê o `eu`.
- `senha_trocada_em`: `null` quando não se sabe (`USR-13`). A frase "trocada há 2 meses · 07 ago" é formatação da tela a partir da data, pelas faixas da `USR-13`.
- `troca_email_pendente`: `{ "email_novo": "...", "expira_em": "..." }` com pedido em aberto e não vencido, senão `null`.
- `dois_fatores.obrigatorio_por`: `perfil` (administrador ou financeiro), `empresa` (o administrador tornou obrigatório para todos) ou `null`. Quando o perfil já obriga, vale `perfil`. A tela escolhe a frase da `USR-13` ("obrigatória para administradores", "obrigatória para o financeiro", "obrigatória na empresa") com `obrigatorio_por` e o `perfil`.
- `forma_de_tratamento`: `feminino`, `masculino` ou `""`.
- `rotulo_perfil`: o nome do perfil na forma escolhida (`USR-11`): no feminino, "Administradora", "Gerente", "Vendedora", "Vistoriadora", "Financeiro"; no masculino e sem escolha, o nome do cadastro ("Administrador"). Tabela fechada no backend; a tela nunca flexiona. `rotulo_filiais`: o valor do campo Filiais (`USR-11`): "Todas ({n})" para administrador e financeiro, com n as filiais ativas; para os outros, os nomes curtos das filiais da pessoa, separados por vírgula.
- `cartao.linha` (`USR-10`): o administrador, só o perfil; os outros, o perfil e as filiais separados por " · ": uma filial, o nome dela ("Gerente · Filial Centro"); mais de uma, "{n} filiais"; o financeiro, "todas as filiais".
- **Forma de tratamento** (ponto T-538 · 2, B): `rotulo_perfil` e o perfil em `cartao.linha` saem na forma escolhida ("Administradora · Filial Centro"), no menu, no cabeçalho e no cartão de Mais. O rótulo do apelido ("Como prefere ser chamada" ou "chamado") e o da escolha são textos da tela, pela `USR-11`, a partir de `forma_de_tratamento`. Sem escolha, os textos neutros. Em Usuários e nas outras telas da equipe, o perfil continua com o nome do cadastro.
- No token de suporte, o `eu` continua o de hoje (`dados_do_eu_suporte`); nenhum destes campos vem nele.

## PATCH /api/auth/eu/ (acréscimos)

Corpo: `{ nome?, apelido?, celular?, forma_de_tratamento? }` ("Salvar alterações", `USR-11`). E-mail, perfil e filiais continuam fora (400 `validacao` no campo). 200: igual ao `GET`.

- `nome`: obrigatório, até 120, sem espaço nas pontas ("Informe o nome."). `apelido`: até 30; vazio volta à primeira palavra do nome. `celular`: 10 ou 11 dígitos com DDD, ou vazio ("Informe o celular com DDD."). `forma_de_tratamento`: `feminino`, `masculino` ou `""` (volta aos textos neutros); outro valor, 400 `validacao`. Só a própria pessoa muda, nem o administrador (`USR-11`): a rota de editar usuário não aceita o campo.
- Grava `usuario.editar_meus_dados` (já existe) com os campos que mudaram, sem o valor. Nada mudado: 200 sem evento.

### PATCH /api/auth/eu/tema/
Corpo: `{ "tema": "escuro" }`. Muda na hora, sem "Salvar" (`USR-16`). 200: `{ "tema": "escuro" }`. Sem evento de auditoria (preferência de exibição). O frontend aplica na hora e guarda uma cópia local só para não piscar ao abrir; o valor que vale é o do `eu`. Telas públicas não seguem o tema da pessoa.

## Foto (`USR-15`)

### PUT /api/auth/eu/foto/
`multipart/form-data`, campo `arquivo`.

1. `comum.arquivos.validar` com os tipos e o tamanho desta rota: JPG, PNG ou WebP pelo conteúdo, até 5 MB. Qualquer recusa: 400 `validacao` no campo `arquivo`, com uma mensagem só, "Envie uma foto JPG, PNG ou WebP de até 5 MB." (`validar` ganha os parâmetros de tipos e tamanho; as outras rotas continuam com os padrões de hoje).
2. **Limite próprio de pixels** (A-4 da Segurança no #859): até 50 megapixels, lidos do cabeçalho antes de decodificar, como o `empresas/logo.py` já faz, sem mexer no `Image.MAX_IMAGE_PIXELS` global; de WebP e PNG animados, só o primeiro quadro. Acima, ou imagem que o Pillow não abre: a mesma 400.
3. Orientação do EXIF aplicada aos pixels; recorte do quadrado do centro; redução para 256 × 256 px; regravada do zero em JPG qualidade 85, sem EXIF, GPS, ICC nem texto (`sem_metadados`, ADR 0036, item 2). Síncrono. O original nunca é guardado.
4. Grava a nova com `Content-Type: image/jpeg` fixo (M-9), troca `Usuario.foto` e apaga o arquivo antigo depois do commit (`transaction.on_commit`).

200: igual ao `GET eu`. Evento `usuario.trocar_foto` (`seguranca`, sem a imagem nem o caminho). Limite: 10 envios por hora por usuário (`comum.limites`, 429 `muitas_requisicoes`).

### DELETE /api/auth/eu/foto/
204. Apaga o arquivo depois do commit; volta às iniciais. Evento `usuario.remover_foto`. Sem foto: 204, sem evento.

Quando existir a anonimização do usuário, ela apaga a foto e o apelido (M-9).

**Onde a foto aparece** (`USR-15`): pé do menu e Meu perfil (`eu`), lista e detalhe de Usuários (`GET /api/usuarios/`, campo `foto_url`, mesmo link assinado) e equipe da filial no início do gerente (`painel.md`, bloco da equipe, campo `foto_url`). Nunca em e-mail, contrato ou tela pública.

## Troca de e-mail (`USR-12`)

### POST /api/auth/eu/email/
Corpo: `{ email_novo, senha }`.

1. Confere a senha pela mesma função do `senha/trocar/`: errada conta tentativa da `USR-06` e responde 400 `validacao` no campo `senha`; bloqueado, 429 `USR-06`.
2. **2 etapas recentes** (ADR 0032) para quem tem autenticador: sem `auth_time` dos últimos 15 minutos, 403 `2fa_recente`, "Confirme o código do autenticador para trocar o e-mail de acesso." A tela segue "Como a tela trata o 403 `2fa_recente`" (`contas.md`). Quem não usa 2 etapas passa só com a senha. A senha é conferida antes, para o 403 não servir de oráculo da senha.
3. `email_novo` normalizado (minúsculas, sem espaços). Igual ao atual: 400 `validacao`, "Este já é o seu e-mail de acesso." De outra pessoa da empresa, em qualquer status: 409 `email_em_uso`, "Este e-mail já é usado por outra pessoa desta empresa."
4. Com o usuário travado, cancela o pedido em aberto, cria o `TrocaEmail` com a `sessao` atual e, depois do commit, manda com o remetente da locadora (`notificacoes.remetente()`):
   - ao **e-mail novo**: o link `https://<subdominio>.<dominio>/entrar/confirmar-email#<token>`, válido por 1 hora, de uso único;
   - ao **e-mail atual**: aviso de que foi pedida uma troca do e-mail de acesso, sem link e sem o e-mail novo inteiro (mascarado, `m***@g***.com`), com "Se não foi você, troque sua senha: isso cancela a troca." (A-2).

O token é `secrets.token_urlsafe(32)`; o banco guarda só o `token_hash` (M-2).

202: `{ "mensagem": "Enviamos um link para mariana.costa@gmail.com. O e-mail só muda quando você confirmar.", "troca_email_pendente": { ... } }`. O login continua com o e-mail antigo.

Limite: 3 pedidos por usuário por hora (429 `muitas_requisicoes`). Evento `usuario.pedir_troca_email` (`seguranca`, sem os endereços).

### DELETE /api/auth/eu/email/
Cancela o pedido em aberto. 204 (também sem pedido). Evento `usuario.cancelar_troca_email` quando havia pedido.

### O que cancela o pedido (A-2 da Segurança no #859)

O pedido em aberto ganha `cancelada_em`, na mesma transação, quando a vítima reage ou a conta muda de dono do acesso:

- `trocar_senha` e `redefinir_senha`;
- desativação do usuário (`USR-04`);
- desligar as 2 etapas ou trocar de aparelho (abaixo), e o administrador redefinir as 2 etapas;
- **qualquer revogação da sessão do pedido**: "Desconectar" aquela sessão, "Sair de todos os outros aparelhos" feito de outra sessão, o administrador encerrar, "Sair da conta" nela e o vencimento. O ponto único é `contas.sessoes.revogar` (e a leitura da confirmação, abaixo, para a sessão vencida, que não passa por `revogar`).

Assim, "troque sua senha: isso cancela a troca" é verdade.

### POST /api/auth/eu/email/confirmar/
**Público** (a pessoa pode abrir o link em outro aparelho, sem sessão). Corpo: `{ token }`, nunca na URL: a página lê o fragmento, apaga-o da barra (`history.replaceState`) e manda no corpo, como `/entrar/redefinir`. A página usa `Referrer-Policy: no-referrer` e não carrega script de terceiros (M-2). Limite das rotas públicas de `auth/` (30 por minuto por IP) e `Cache-Control: no-store`.

Na mesma transação, com o pedido (`select_for_update`, busca só pelo `token_hash`) e o usuário travados:

1. Token inexistente, usado, cancelado (substituído) ou vencido; usuário que não está `ativo`; ou **sessão do pedido nula, revogada ou vencida** (A-2): 410 `link_expirado`, "Este link venceu. Peça a troca de novo em Meu perfil." (uma resposta só para todos os casos; o pedido fica cancelado quando ainda estava aberto).
2. `email_novo` passou a ser de outra pessoa da empresa: 409 `email_em_uso`; o pedido fica cancelado. O `IntegrityError` do `Lower(email)` único, numa corrida, também vira 409, nunca 500 (M-3).
3. Troca `Usuario.email` e grava `confirmada_em`.
4. Encerra **todas as sessões da pessoa menos a do pedido**, com o motivo novo `email_alterado` em `MotivoRevogacao` (um `sessao.encerrar` por sessão, como hoje). Senha e 2 etapas não mudam.
5. Depois do commit: ao **e-mail antigo**, "Seu e-mail de acesso mudou." com o novo mascarado e "Se não foi você, fale com o administrador."

200: `{ "mensagem": "Pronto. Seu e-mail de acesso mudou." }`. A página mostra a mensagem e o botão "Entrar". Evento `usuario.trocar_email` (`seguranca`, sem os endereços; ator a própria pessoa, com o IP e o aparelho de quem confirmou).

**O que não muda:** o rótulo da conta no aplicativo autenticador continua com o e-mail antigo (é só um nome no celular da pessoa; o código continua valendo).

## Senha e 2 etapas (`USR-13`; o que muda em `contas.md`)

- `POST /api/auth/senha/trocar/` continua igual e passa a gravar `senha_trocada_em` (também `redefinir_senha` e o aceite do convite). A janela "Trocar senha" fica em Meu perfil: senha atual, senha nova, as exigências de hoje; depois do 204, a mensagem do Produto.
- **2 etapas recentes (ADR 0032)** passam a valer também em `POST /api/auth/2fa/desativar/` e `POST /api/auth/2fa/codigos-recuperacao/` (além da senha). Mensagens do 403: "Confirme o código do autenticador para desligar a verificação em 2 etapas.", "... para gerar códigos novos."
- "Gerenciar" abre a janela das 2 etapas, pelo `eu`: ligar (quem não tem, fluxo de hoje), trocar de aparelho, gerar códigos novos e desligar (só com `obrigatorio` falso).

### Trocar de aparelho do autenticador (novo; A-1 da Segurança no #859)

Hoje `configurar` e `ativar` respondem 409 `2fa_ja_configurado` para quem já tem autenticador confirmado, e o `configurar` aceita o `token_pre_2fa`, que sai só com a senha. A troca é um fluxo novo, com estas travas:

1. **Só access com 2 etapas recentes.** Para quem já tem autenticador confirmado, `configurar` e `ativar` aceitam só o access com `auth_time` dos últimos 15 minutos. Com `token_pre_2fa`: 409 `2fa_ja_configurado`, no `configurar` e no `ativar`, conferido antes das 2 etapas recentes (o comportamento de hoje continua para esse token; um 403 `2fa_recente` levaria a tela a pedir uma reconfirmação que esse token não consegue fazer). Com access sem 2 etapas recentes: 403 `2fa_recente`, "Confirme o código do autenticador para trocar o aparelho." A reconfirmação aceita código de recuperação, então quem perdeu o celular ainda troca.
2. **O antigo vale até o novo ser confirmado.** `configurar` cria o autenticador novo não confirmado; o `novo_autenticador` continua apagando só os não confirmados. Se a pessoa desistir no meio, ela continua com o antigo.
3. **`ativar` da troca** confere as 2 etapas recentes de novo (a janela pode vencer entre os dois passos) e o código do aparelho novo. Na mesma transação, com o usuário travado: apaga o autenticador antigo, confirma o novo, gera 8 códigos de recuperação novos (os antigos deixam de valer), cancela a troca de e-mail em aberto, encerra as outras sessões com o motivo novo `autenticador_trocado` e grava `usuario.trocar_autenticador`. 200: `{ "codigos_recuperacao": [...], "access": "..." }`, como o `ativar` de hoje.
4. Desligar as 2 etapas também cancela a troca de e-mail em aberto.

## Aparelhos conectados (`USR-14`; o que muda em `contas.md`)

`GET /api/auth/sessoes/` ganha `cidade` em cada item ("Fortaleza, CE" ou `""`, ADR 0048) e passa a trazer a sessão `atual` primeiro, depois as outras pelo `ultimo_uso` mais recente. `GET /api/usuarios/{id}/sessoes/` (administrador) ganha `cidade` também.

- **Atribuição da base** (ADR 0048, item 6; decisão do dono de 08 dez 2026, M1 da Segurança no #863): as duas rotas ganham, ao lado de `resultados`, `atribuicao_cidade`: `{ "texto": "IP Geolocation by DB-IP", "url": "https://db-ip.com" }` quando pelo menos um item vem com `cidade`, senão `null`. O texto e o link saem de uma constante de `comum.geoip`, ligada à base em uso; a tela não escreve o nome da base. A tela mostra um link pequeno, com esse texto, no rodapé do bloco Aparelhos conectados (Meu perfil, desktop e celular) e da lista de sessões do usuário (administrador), em nova aba, com `rel="noopener noreferrer"`. Com `null`, não mostra nada. A tela só mostra a cidade junto com a atribuição.

- `aparelho` vazio: a tela mostra "Navegador desconhecido". `tipo` escolhe o ícone. No celular, a atual diz "Este iPhone", "Este Android" ou "Este computador": a API manda `sistema` (`ios`, `android`, `windows`, `macos`, `linux`, `outro`), tirado do mesmo user agent que monta o `aparelho`, para a tela não interpretar texto.
- Último uso: a tela formata pelas faixas da `USR-14` ("agora" com menos de 5 minutos). O `ultimo_uso` é atualizado no máximo a cada 5 minutos (ADR 0014).
- `ip` continua na resposta, mascarado, mas a tela não mostra IP (`USR-14`).
- "Desconectar" e "Sair de todos os outros aparelhos" usam as rotas de hoje, sem confirmação; ambas já gravam `sessao.encerrar`. "Sair da conta" é o `POST /api/auth/sair/`.

## Avisos para mim (`USR-17`)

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
Na ordem da tela, **só os grupos que o perfil da pessoa pode receber** (tabela da `USR-17`): `parcela_atrasada` (administrador, financeiro, gerente), `aprovacao_pedida` (quem aprova algum pedido: administrador, gerente, e quem tem `aprovar_desconto` ou `cancelar_contrato`), `manutencao_chegando` e `documento_vencendo` (administrador, gerente; `manutencao_chegando` **só quando o app `manutencao` está em `GIRO_MODULOS_ATIVOS` e tem as preventivas**: até lá o grupo não vem na lista e o `PATCH` dele responde 400, `USR-17`), `resumo_do_dia` (administrador, gerente, financeiro). Vendedor e vistoriador sem permissão extra recebem lista vazia; o que a tela mostra nesse caso é dos critérios do Produto. Títulos e descrições são textos fixos da tela.

### PATCH /api/auth/eu/avisos/
Corpo: `{ "grupo": "resumo_do_dia", "ligado": true }` (uma chave por clique; muda na hora). 200: a lista inteira. 400 `validacao` para grupo fora da lista ou que o perfil não recebe. Sem evento de auditoria (preferência pessoal, como o tema).

### Como a preferência vale

- `notificacoes.avisar(...)` ganha o parâmetro `grupo` (opcional). Com `grupo`, tira dos destinatários quem desligou o grupo **antes** de gravar o aviso no sino e antes do e-mail que o acompanha. Sem `grupo`, sai para todos, como hoje. Uma consulta para todos os destinatários, não uma por pessoa.
- **Aviso urgente sempre chega:** com `urgente=True` (tarefa urgente da `AUT-06`) a preferência não vale.
- **E-mails de segurança nunca passam pela preferência** (M-7): troca de e-mail, senha, 2 etapas, bloqueio e sessão. Eles não usam o `avisar()`.
- Avisos fora dos cinco grupos (caixa com diferença, contato pelo site, veículo parado, locação não retirada, reembolso a fazer etc.) ficam sem grupo e sempre chegam.
- **As chamadas de cada grupo:**

| Grupo | Hoje | O que entra |
| --- | --- | --- |
| `documento_vencendo` | `veiculos` avisa 30 dias antes (`AUT-06`) | passar `grupo` |
| `aprovacao_pedida` | só `financeiro.despesa_para_aprovar` | passar `grupo`; e o aviso novo do pedido de aprovação (`aprovacoes`, ao criar o pedido, a quem pode aprovar menos quem pediu, `APR-09`), tipo `aprovacao_pedida`, link para Aprovações |
| `parcela_atrasada` | não existe | tarefa `financeiro.avisar_parcelas_atrasadas` (`AUT-21`), 09:00, uma vez por parcela pela `chave` `parcela_atrasada:<id>`, à equipe da regra no escopo da filial da conta; execução perdida avisa na próxima. **Agrupamento** (T-538 · 6, B): por pessoa, acima de 5 parcelas ainda não avisadas a ela na execução, um aviso só, tipo `parcela_atrasada`, `titulo` "{N} parcelas atrasadas hoje", `link` `/financeiro/receber?aba=atrasadas`, `chave` `parcela_atrasada:dia:<aaaa-mm-dd>`; ele guarda as chaves das parcelas em `chaves_cobertas` (campo interno, fora da API), e nenhuma delas gera aviso próprio para aquela pessoa depois |
| `manutencao_chegando` | não existe: o app `manutencao` ainda não tem preventivas (`MAN-03`, `AUT-07`) | o aviso entra com o módulo de manutenção, já com o `grupo`; até lá a chave não aparece (`USR-17`). O enum já tem o valor, para não pedir migração depois |
| `resumo_do_dia` | não existe | `AUT-20`, abaixo |

- **"No sino do sistema e no celular":** o sino é o mesmo no computador e na versão celular. Push nativo não entra nesta tarefa (pede ADR própria). Hoje não há API nem tela do sino; pela decisão do dono (ponto T-538 · 3, B), o sino entra nesta tarefa, com as rotas abaixo e o sino na casca. As chaves valem para o que fica no sino e para o e-mail que acompanha cada aviso.

### Sino (`AUT-22`, ponto T-538 · 3, B)

App `notificacoes`, a pessoa logada, 403 `PLT-07` ao suporte:

- `GET /api/notificacoes/?nao_lidas=true&pagina=` → `{ "resultados": [ { "id", "tipo", "titulo", "link", "urgente", "criado_em", "lida_em" } ], "nao_lidas": 3, "proxima": null }`, mais recentes primeiro, 20 por página.
- `POST /api/notificacoes/{id}/ler/` → 204; `POST /api/notificacoes/ler-todas/` → 204. Só as da própria pessoa (de outra: 404).
- O contador do sino na casca relê a cada 60 s com a aba visível (sem WebSocket). Abrir a lista não marca como lida; clicar num aviso marca aquele e segue o `link`.
- Na tela (`AUT-22`): o contador mostra "9+" acima de 9 (a API manda o número); filtros Todas e Não lidas (`nao_lidas=true`); "Marcar todas como lidas"; "Escolher avisos em Meu perfil" leva a `/perfil`.
- Só a lista, sem escolha por canal (`USR-17`). Os avisos que a pessoa desligou não chegam a ser gravados para ela (`avisar()` com `grupo`, acima), então não há filtro na leitura.
- `link` é sempre um caminho interno da locadora (começa com `/`); o frontend não segue link de fora.

### Resumo do dia (`AUT-20`)

- Tarefa `notificacoes.mandar_resumo_do_dia` no Beat, 19:00 `America/Sao_Paulo`, em cada schema de empresa operando (ADR 0012), para quem está `ativo`, tem perfil que recebe o resumo e ligou `resumo_do_dia`.
- Conteúdo pelo ponto T-538 · 5 (padrão A): no escopo de filiais da pessoa (`USR-07`), locações abertas e devoluções do dia, devoluções atrasadas, recebido no dia (R$), parcelas em atraso (quantidade e valor) e aprovações esperando; para o financeiro, recebido no dia, a receber amanhã e em atraso. Todos os números saem dos selectors dos apps donos (ADR 0015, leituras compostas), nunca de consulta direta de `notificacoes` nos models deles. Dia sem nenhum movimento: não sai.
- Uma vez por pessoa por dia, pela `chave` `resumo:<aaaa-mm-dd>`; execução perdida não manda depois (`AUT-20`).
- Remetente e marca da locadora. Sem evento de auditoria por envio.

## Atividade recente (`USR-17`)

### GET /api/auth/eu/atividade/
Os 3 eventos de auditoria mais recentes da empresa com `ator.tipo = usuario` e `ator.id` = a própria pessoa, sem limite de data. Eventos do Sistema e os feitos no modo suporte não contam.

200:
```json
{
  "resultados": [
    { "id": 50311, "ocorrido_em": "2026-10-07T12:12:00Z", "frase": "entrou pelo Chrome" },
    { "id": 50190, "ocorrido_em": "2026-10-06T18:02:00Z", "frase": "convidou João Silva" }
  ],
  "ver_tudo": true
}
```

- `frase`: texto pronto, curto, verbo no passado, minúsculo, sem o nome da pessoa. **Lista fechada** (A-3 da Segurança no #859): `auditoria.textos` ganha `FRASES_CURTAS`, um formatador por ação, **sem valor em dinheiro, custo, margem, preço, CPF, CNH nem nome de cliente**; o código legível (LOC-2856) e o nome de funcionário podem aparecer. Ação fora da lista usa uma frase genérica pela categoria ("fez uma alteração no financeiro", "fez uma alteração na operação", "mudou as configurações", "fez uma ação de segurança"), **nunca o `resumo`**, que traz valores ("Fez sangria de R$ 500,00"). O perfil da pessoa pode ter mudado (um gerente que virou vistoriador não vê valor). `usuario.entrar` usa o navegador do `aparelho` do evento ("entrou pelo Chrome"; sem navegador, "entrou"). A `USR-17` diz "evento sem frase curta usa o resumo da auditoria"; o Produto acerta para a frase genérica no #860.
- `ver_tudo`: `true` só para quem consulta a auditoria (administrador).
- Lista vazia: a tela mostra "Nada por aqui ainda." Nenhum `antes`/`depois`, IP ou detalhe sai por aqui.
- A versão celular não mostra o bloco (referência `Perfil-Mobile`).
- Consulta pelo índice que a auditoria já tem por ator e data; se não houver, o Backend 1 cria `(ator_id, ocorrido_em DESC)` com `ator_tipo` no filtro.

## Perfil no pé do menu (`USR-10`)

O `cartao` do `eu` alimenta o `.wl-profile` em todas as telas da locadora (desktop) e o cartão do topo de Mais (celular). Clicar no nome abre `/perfil`; o ícone chama `POST /api/auth/sair/`. No modo suporte, o pé usa `eu.suporte` ("Suporte Giro" e a permissão), sem link e sem o ícone de sair. Nenhuma rota nova.

## Rotas novas (resumo)

| Método e rota | Quem | Limite |
| --- | --- | --- |
| `PATCH /api/auth/eu/tema/` | a pessoa | o das rotas de `auth/` |
| `PUT`, `DELETE /api/auth/eu/foto/` | a pessoa | 10 envios por hora |
| `POST`, `DELETE /api/auth/eu/email/` | a pessoa; `POST` com senha e 2 etapas recentes | 3 pedidos por hora |
| `POST /api/auth/eu/email/confirmar/` | público, token no corpo | 30 por minuto por IP |
| `GET`, `PATCH /api/auth/eu/avisos/` | a pessoa | o das rotas de `auth/` |
| `GET /api/auth/eu/atividade/` | a pessoa | o das rotas de `auth/` |
| `GET /api/notificacoes/`, `POST .../ler/`, `POST .../ler-todas/` | a pessoa | o padrão |

Rotas do frontend: `/perfil` (desktop e celular) e a página pública `/entrar/confirmar-email`.

## Eventos de auditoria novos

`seguranca`, objeto o próprio usuário, sem token, senha, código, endereço de e-mail nem caminho de arquivo. Textos da auditoria pelo Produto (`auditoria-e-lgpd.md`, #860):

| Ação | Auditoria | Frase curta |
| --- | --- | --- |
| `usuario.trocar_foto` / `usuario.remover_foto` | "Trocou a foto" / "Removeu a foto" | "trocou a foto" / "removeu a foto" |
| `usuario.pedir_troca_email` | "Pediu para trocar o e-mail de acesso" | "pediu para trocar o e-mail de acesso" |
| `usuario.cancelar_troca_email` | "Cancelou a troca do e-mail de acesso" | "cancelou a troca do e-mail de acesso" |
| `usuario.trocar_email` | "Trocou o e-mail de acesso" | "trocou o e-mail de acesso" |
| `usuario.trocar_autenticador` | "Trocou o aparelho das 2 etapas" | "trocou o aparelho das 2 etapas" |

Já existem e ganham só a frase curta: `usuario.entrar`, `usuario.editar_meus_dados` ("editou os próprios dados"), `usuario.trocar_senha` ("trocou a senha"), `usuario.ativar_2fa`, `usuario.desativar_2fa`, `usuario.novos_codigos_recuperacao`, `sessao.encerrar` ("desconectou um aparelho"), e as ações de negócio mais comuns de cada app (cada app registra as suas, como os textos de hoje).

## Erros (resumo)

| Status | `codigo` | Quando |
| --- | --- | --- |
| 400 | `validacao` | campo inválido; senha errada no pedido de troca de e-mail; e-mail igual ao atual; foto recusada; grupo de aviso fora do perfil |
| 403 | `2fa_recente` | troca de e-mail, trocar de aparelho, desligar 2 etapas, gerar códigos, sem 2 etapas recentes |
| 403 | `PLT-07` | token de suporte em qualquer rota nova |
| 409 | `2fa_ja_configurado` | `configurar` ou `ativar` com `token_pre_2fa` de quem já tem autenticador (antes da conferência das 2 etapas recentes) |
| 409 | `email_em_uso` | e-mail de outra pessoa da empresa, no pedido ou na confirmação |
| 410 | `link_expirado` | link de confirmação vencido, usado, substituído ou inexistente |
| 429 | `USR-06` / `muitas_requisicoes` | bloqueio por tentativas; limites da tabela de rotas |

## Em quantos PRs vai

Depois deste PR (contrato), do #860 (regras e critérios) e do #858 (telas):

1. **Backend 1, dados e segurança da conta:** campos do `Usuario` com a migração de `senha_trocada_em`, `eu` estendido (rótulos, cartão, `obrigatorio_por`), `PATCH eu` e `eu/tema/`, foto (`validar` com tipos e tamanho por rota, WebP, 50 MP, recorte) e `foto_url` em Usuários e na equipe da filial, 2 etapas recentes em desligar e gerar códigos, a troca de aparelho do autenticador, sessões (`sistema`, a atual primeiro), atividade com a frase curta, eventos, OpenAPI.
2. **Backend 2, troca de e-mail:** `TrocaEmail` e a limpeza, as três rotas, os e-mails, os cancelamentos (senha, redefinição, desativação, 2 etapas, revogação da sessão do pedido), `MotivoRevogacao.email_alterado`, eventos. Depois do Backend 1 (o cancelamento pela troca de aparelho é dele).
3. **Backend 3, avisos:** `PreferenciaAviso`, `eu/avisos`, `grupo` no `avisar()` e nas chamadas de hoje, o aviso do pedido de aprovação, `AUT-21` e `AUT-20` no Beat.
4. **Backend 4, sino:** as três rotas de `notificacoes` (seção "Sino"), 403 ao suporte, OpenAPI. Em paralelo ao Backend 3 (o sino lê o que já é gravado hoje).
5. **DevOps + Backend 5, cidade (ADR 0048, ponto T-538 · 4, A):** volume e atualização mensal do `.mmdb` (DevOps); `comum.geoip`, `Sessao.cidade` e `cidade` nas duas listas (backend). Em paralelo aos outros; até entrar, as sessões vêm sem cidade.
6. **Design System:** tema escuro no frontend (`[data-theme="dark"]` de `wl-theme.css` em `frontend/src/design-system`), com o contraste da marca no escuro (`USR-16`), e o `.wl-profile` como componente.
7. **Frontend:** `/perfil` (desktop e celular, iguais às referências salvo os textos da regra), janelas de trocar senha, gerenciar 2 etapas e trocar e-mail, `/entrar/confirmar-email`, o pé do menu e o cartão de Mais, o tema na casca, o sino na casca (contador e lista, computador e celular) e o diálogo `2fa_recente` de sempre. Começa pelo contrato, com os falsos, sem esperar os backends.

São 7 PRs de implementação (com o sino, ponto T-538 · 3, B).

## Testes obrigatórios

- `test_usr_10_cartao_linha_por_perfil_e_filiais`, `test_usr_10_iniciais`
- `test_usr_10_rotulo_perfil_na_forma_escolhida_e_neutro_sem_escolha`, `test_usr_11_patch_eu_forma_de_tratamento`
- `test_usr_11_patch_eu_apelido_nome_120_e_evento_sem_valor`, `test_usr_11_como_chamar_sem_apelido_e_a_primeira_palavra`, `test_usr_11_rotulo_filiais`
- `test_usr_12_pedido_pede_senha_e_2fa_recente`, `test_usr_12_email_so_muda_ao_confirmar`, `test_usr_12_confirmar_encerra_as_outras_sessoes_menos_a_do_pedido`, `test_usr_12_link_vencido_usado_ou_substituido_410`, `test_usr_12_email_em_uso_no_pedido_e_na_confirmacao`, `test_usr_12_avisa_o_email_antigo_no_pedido_e_na_confirmacao`, `test_usr_12_mesmo_email_em_outra_empresa`, `test_usr_12_evento_sem_os_enderecos`, `test_usr_12_tres_pedidos_por_hora`
- `test_usr_12_troca_email_cancelada_pela_troca_de_senha`, `test_usr_12_troca_email_cancelada_ao_encerrar_a_sessao_do_pedido`, `test_usr_12_troca_email_sessao_do_pedido_revogada_410`, `test_usr_12_integrity_error_vira_409`
- `test_usr_13_senha_trocada_em_na_troca_redefinicao_e_convite`, `test_usr_13_desligar_e_codigos_pedem_2fa_recente`, `test_usr_13_obrigatorio_por`
- `test_usr_02_trocar_autenticador_recusa_token_pre_2fa`, `test_usr_02_trocar_autenticador_antigo_vale_ate_confirmar_o_novo`, `test_usr_02_trocar_autenticador_invalida_codigos_antigos`, `test_usr_02_trocar_autenticador_confere_2fa_recente_no_ativar_e_encerra_as_outras_sessoes`
- `test_usr_14_sessao_atual_primeiro_com_sistema`, `test_usr_14_atribuicao_cidade_so_com_cidade` (nas duas rotas) e os da ADR 0048
- `test_usr_15_foto_recorta_256_sem_exif`, `test_usr_15_recusa_gif_e_acima_de_5mb`, `test_usr_15_foto_recusa_acima_de_50_mp`, `test_usr_15_link_assinado_de_15_min`, `test_usr_15_trocar_apaga_a_antiga`
- `test_usr_16_tema_muda_sem_evento`
- `test_usr_17_preferencia_desligada_nao_grava_no_sino_nem_manda_email`, `test_usr_17_aviso_urgente_ignora_preferencia`, `test_usr_17_grupos_por_perfil` (e `manutencao_chegando` fora da lista sem o módulo), `test_usr_17_atividade_so_da_propria_pessoa_sem_sistema_e_suporte`, `test_usr_17_atividade_sem_valores_para_qualquer_acao` (percorre `FRASES_CURTAS` e as frases genéricas: nenhuma com "R$" nem dígitos de CPF), `test_usr_17_ver_tudo_so_administrador`
- `test_aut_22_sino_so_os_avisos_da_propria_pessoa` (de outra: 404), `test_aut_22_sino_ler_e_ler_todas`, `test_aut_22_sino_contador_de_nao_lidas`, `test_aut_22_sino_20_por_pagina`
- `test_usr_11_admin_nao_muda_forma_de_tratamento_de_outro`
- `test_aut_20_resumo_uma_vez_por_dia_e_nao_sai_sem_movimento`, `test_aut_21_parcela_atrasada_uma_vez_por_parcela`
- `test_plt_07_suporte_recebe_403_nas_rotas_de_meu_perfil` (percorre a lista de rotas e métodos deste contrato, sem escolher alguns)
