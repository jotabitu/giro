# Filiais

**Dono:** arquiteto · **Versão:** 08 dez 2026 (T-537; T-201, T-213; T-030) · **App:** `filiais` (schema da empresa) · **Regras:** FIL-01 a FIL-07, DEV-01, PLT-03, PLT-15, USR-07, LOC-11 · **Telas:** Filiais, Filial, Onboarding-Filial, seletor de filial · **Critérios:** `docs/qa/criterios/filiais.md` (CA-FIL-01 a 06), `docs/qa/criterios/T-537.md` (CA-537-01 a 14)

Convenções gerais em `docs/api/README.md`. Modelo em `docs/decisoes/modelo-de-dados.md` (item 6).

> **O que mudou na T-201 (decisões do dono de 14 out 2026, regras na T-190).** (1) A filial ganha o `nome_curto` (`FIL-01`), opcional; a API manda o nome pronto para o seletor e as listas curtas (`nome_curto` já com o nome no lugar quando vazio), e o frontend para de cortar "Filial " do nome. (2) O preço do litro (`DEV-01`) fica no bloco Operação da tela `Filial`, editado só pelo administrador, com antes e depois na auditoria. (3) O horário por dia com até 2 intervalos já era o formato deste contrato; só a tela muda (T-200). Ver "O que muda para as tarefas" no fim.

> **O que mudou na T-537 (decisão do dono de 08 dez 2026, opção A, `FIL-07`).** A filial inativa e nunca usada pode ser excluída pelo administrador: `POST /api/filiais/{id}/excluir/`, com o nome digitado no corpo. A filial fica guardada, marcada (`excluido_em`, `excluido_por`), e some de tudo para a locadora, como o veículo e o cliente excluídos (T-515). O detalhe da filial ganha `acoes.excluir`. Ver "Excluir a filial nunca usada" e "O que muda para as tarefas (T-537)".

## Quem pode

| Ação | Administrador | Gerente | Vendedor | Vistoriador | Financeiro |
| --- | --- | --- | --- | --- | --- |
| Ver as próprias filiais (seletor) | todas, e "Todas as filiais" | as suas | as suas | as suas | todas, e "Todas as filiais" |
| Ver o detalhe de uma filial do seu escopo | sim | sim | sim | sim | sim |
| Administrar filiais (listar todas, criar, editar, desativar) | sim | — | — | — | — |
| Excluir a filial nunca usada (`FIL-07`) | sim | — | — | — | — |

"Administração (marca, filiais, usuários, ...)" é só do administrador na tabela de perfis: as ações de administrar (lista, criar, editar, matriz, desativar, reativar, feriados) respondem 403 aos demais perfis. Excluir também; o suporte Giro, mesmo em "ver e editar", recebe 403 `PLT-07` (`suporte_proibido`). Fora do escopo da pessoa, a filial responde 404.

O financeiro vê painel, relatórios e contas de todas as filiais (tabela de perfis, `USR-08`, `financeiro.md` e `painel.md`); por isso o escopo dele é igual ao do administrador, sem depender das filiais ligadas a ele (`USR-07`: "Administrador e financeiro veem todas as filiais ativas, sem depender das filiais ligadas a eles, e podem escolher 'Todas as filiais'"; confirmado pelo produto na T-063, texto da regra corrigido na T-067).

## Representação da filial

```json
{
  "id": 1,
  "nome": "Filial Centro",
  "nome_curto": "Centro",
  "matriz": true,
  "ativo": true,
  "cnpj": "12345678000195",
  "inscricao_estadual": null,
  "inscricao_municipal": null,
  "endereco": { "cep": "60325000", "logradouro": "Av. Bezerra de Menezes", "numero": "1200", "complemento": null,
                "bairro": "São Gerardo", "cidade": "Fortaleza", "uf": "CE" },
  "contato": { "telefone": "8532123344", "whatsapp": "85998124410", "email": "centro@motorapida.com.br" },
  "preco_litro_centavos": 550,
  "horario": {
    "seg": [ { "abre": "08:00", "fecha": "18:00" } ], "ter": [ ... ], "qua": [ ... ], "qui": [ ... ], "sex": [ ... ],
    "sab": [ { "abre": "08:00", "fecha": "12:00" } ],
    "dom": []
  },
  "horario_resumo": "seg a sex 8h–18h · sáb 8h–12h",
  "endereco_resumo": "Av. Bezerra de Menezes, 1200 · Fortaleza, CE",
  "gerentes": [ { "id": 2, "nome": "Rodrigo Pinheiro" } ],
  "feriados_proximos": [ { "data": "2026-10-12", "nome": "Nossa Senhora Aparecida" } ],
  "feriados_ano_seguinte_pendentes": false,
  "criado_em": "2026-10-07T13:00:00Z"
}
```

- `horario`: chaves `seg` a `dom`, cada dia com 0, 1 ou 2 intervalos (para quem fecha no almoço); lista vazia = fechado. Horas em `HH:MM`, no fuso `America/Sao_Paulo`. `fecha` > `abre`; intervalos do mesmo dia não se sobrepõem. É a base de `LOC-11` (devolução fora do horário).
- `horario_resumo` e `endereco_resumo` são montados pela API.
- `gerentes`: usuários ativos com perfil `gerente` ligados à filial (`UsuarioFilial`, `FIL-02`). Só leitura aqui; muda em Usuários. Avisos "para o gerente" vão a todos eles.
- `feriados_proximos`: os 3 próximos feriados da filial (`FIL-03`). `feriados_ano_seguinte_pendentes` fica `true` a partir de 1º de novembro enquanto o administrador não confirmou nenhum feriado do ano seguinte; a tela mostra o aviso e leva às sugestões.
- `acoes`: só no `GET /api/filiais/{id}/` (não vem na lista nem nas outras rotas). Hoje tem só `excluir` (`FIL-07`), descrita em "Excluir a filial nunca usada".
- Não existe status "rascunho": a filial só é salva com os obrigatórios e é ativa ou inativa (`FIL-01`).
- `cnpj`, inscrições e contato são opcionais.
- `nome_curto` (`FIL-01`): opcional, até 30 caracteres, sem espaço nas pontas; vazio sai `null`. Aqui vem o valor guardado (para o formulário da tela `Filial`); nas listas curtas a API já manda o nome a mostrar (abaixo). Não precisa ser único (a `FIL-01` só pede o `nome` único).
- `preco_litro_centavos`: preço da bomba usado no acerto da devolução (`DEV-01`); opcional, inteiro maior que 0 (400 `{ "preco_litro_centavos": ["Informe um preço maior que zero."] }`), editado no `PATCH`, só pelo administrador (os demais perfis: 403, CA-FIL-03). A tela `Filial` mostra o campo no bloco Operação, só para o administrador. Sem ele, o combustível do acerto é informado à mão (CA-FIL-05). O acerto lê o preço da filial na hora do cálculo: mudar o preço vale para o próximo acerto, e acerto já encerrado não muda (CA-FIL-03, CA-FIL-04).

### Nome a mostrar (`FIL-01`)

Onde a regra pede o nome curto, a API manda o texto pronto, nunca os dois para a tela escolher: `nome_curto or nome`. Moto Rápida: "Centro"; "Filial Messejana" sem nome curto: "Filial Messejana" (CA-FIL-02). O frontend não corta nem monta texto do nome (CA-FIL-01).

| Onde | Campo | Contrato |
| --- | --- | --- |
| Seletor de filial (`GET /api/filiais/minhas/`) | `nome_curto` de cada item | este |
| Filiais da pessoa em `Admin-Usuarios` (lista, detalhe e `eu`) | `filiais[].nome_curto` | `contas.md` |
| Resumo do cartão Filiais na `Configurações` | dentro do `resumo` ("1 filial · Centro, Fortaleza") | `configuracoes.md` |

As outras telas (a `Filial`, a lista `Filiais`, listas e relatórios com a filial) continuam com o `nome` ("Filial Centro").

---

## GET /api/filiais/minhas/
Perfis: todos.
Para o seletor de filial do topo do menu (`USR-07`). Sem paginação.
200:
```json
{
  "pode_escolher_todas": true,
  "resultados": [ { "id": 1, "nome": "Filial Centro", "nome_curto": "Centro", "matriz": true, "cidade": "Fortaleza", "uf": "CE" } ]
}
```
- O seletor mostra `nome_curto`, que já vem com o nome quando a filial não tem nome curto ("Filial Messejana", CA-FIL-02). `nome` continua vindo, para o título da tela ou o aviso que precise do nome inteiro.
- Só filiais ativas e ligadas à pessoa. Administrador e financeiro recebem todas as ativas e `pode_escolher_todas: true` ("Todas as filiais").
- O seletor lista só filiais ativas, mas `X-Filial: todas` inclui os dados das filiais desativadas que ainda têm contas em aberto ou histórico: elas mantêm a filial de origem para relatório e DRE (`FIL-06`). Ou seja, "todas" não filtra por filial, em vez de filtrar pelas ativas.
- A filial escolhida vai nas próximas requisições pelo cabeçalho `X-Filial: <id>` (ou `X-Filial: todas`, só para quem pode: administrador e financeiro em qualquer endpoint; quem tem a permissão extra `relatorios_todas_filiais` (`USR-03`) só nos endpoints de painel e relatórios, e nos demais recebe 403 `USR-07`). Sem o cabeçalho, a API usa a matriz, se a pessoa tiver acesso a ela, ou a primeira filial da pessoa. Filial fora do escopo no cabeçalho → 403 `{ "codigo": "USR-07", "mensagem": "Você não tem acesso a esta filial" }`. Filial que não existe para a locadora (id que nunca existiu ou filial excluída, `FIL-07`) → 404 `{ "codigo": "nao_encontrado" }` (CA-537-02; até a T-537 era 403). A regra vale para todos os módulos com filial e é aplicada por `comum.permissoes`.

## GET /api/filiais/
Perfil: administrador.
Query: `?ativo=true|false` (padrão: todas), `?busca=` (nome, cidade). Ordem fixa por `nome` (único na empresa, sem diferenciar maiúsculas), que é a chave do cursor; não há `?ordem=`.
200:
```json
{
  "plano": { "usado": 1, "limite": 3, "aviso": false, "bloqueado": false, "nome_plano": "Profissional" },
  "resultados": [ { ...representação da filial... } ],
  "proximo": null, "anterior": null
}
```
- `plano` é o item `filiais` de `GET /api/assinatura/` (contrato da plataforma). A tela mostra "1 de 3 filiais do plano Profissional" e "Seu plano permite mais 2 filiais" a partir dele; com `bloqueado: true` o botão "Nova filial" leva para a mudança de plano.
- Indicadores por filial vêm no bloco `indicadores` de cada item, por anotação de leitura (ADR 0015): `{ "veiculos": 86, "locacoes_ativas": 42, "usuarios": 5, "ocupacao_pct": "71.00" }`. `veiculos` e `ocupacao_pct` (`VEI-06`, últimos 90 dias) são fornecidos pelo app `veiculos`, `locacoes_ativas` por `locacoes` e `usuarios` por `filiais`. Enquanto o app fornecedor não existe, o campo vem `null`.

## GET /api/filiais/{id}/
Perfis: todos, para filial do seu escopo (assim gerente e demais veem `horario` e `feriados_proximos`). Fora do escopo: 404. 200: representação da filial.
Campos opcionais de texto (CNPJ, inscrições, contato, complemento) vazios saem `null`.

## POST /api/filiais/
Perfil: administrador.
Corpo:
```json
{ "nome": "Filial Caucaia", "nome_curto": "Caucaia", "matriz": false, "cnpj": "12345678000276",
  "endereco": { "cep": "61600000", "logradouro": "...", "numero": "...", "complemento": null, "bairro": "...", "cidade": "Caucaia", "uf": "CE" },
  "contato": { "telefone": null, "whatsapp": null, "email": null },
  "horario": { "seg": [ { "abre": "08:00", "fecha": "18:00" } ], "...": [] } }
```
Obrigatórios: `nome`, `endereco` (todos os campos menos `complemento`), `horario` (as 7 chaves). Opcionais: `nome_curto` (400 `{ "nome_curto": ["Use até 30 caracteres."] }` acima disso; texto vazio ou só espaços vira `null`), `preco_litro_centavos`, CNPJ, inscrições e contato.
201: representação da filial.
400 `validacao`: CNPJ com dígito errado, CEP sem 8 dígitos, UF fora da lista, horário inválido.
409 `{ "codigo": "filial_nome_em_uso", "mensagem": "Já existe uma filial com esse nome" }`.
422 `PLT-03`: limite do plano (mensagem e `detalhes` no contrato da plataforma, `exigir_limite("filiais")`).
Efeitos: se `matriz: true`, a matriz anterior deixa de ser matriz na mesma transação. A primeira filial da empresa é sempre matriz, mesmo que venha `false`. O administrador que criou a filial é ligado a ela. No assistente (Onboarding-Filial) marca o passo `filial` da implantação. Quando a filial nasce matriz, chama `plataforma.services.copiar_endereco_da_matriz(endereco)` na mesma transação: a empresa sem endereço da nota fiscal da assinatura recebe o desta filial, uma vez só (`PLT-15`, `assinatura.md`, "De onde vem o endereço"). Editar a filial, `tornar-matriz` e criar outra matriz depois não mudam o endereço da nota (CA-ASS-48). A tela do passo 6 avisa: "Este endereço também vai na nota fiscal da sua assinatura. Você muda só a nota em Administração › Assinatura."
Na criação, nenhum feriado entra: a filial nasce sem feriados, e os nacionais aparecem como sugestão em `GET /api/filiais/{id}/feriados/sugestoes/` até o administrador confirmar (`FIL-03`, CA-012-08). Nada vale antes da confirmação.
Regras: FIL-01, FIL-03, PLT-03, PLT-15.

## PATCH /api/filiais/{id}/
Perfil: administrador. Corpo: qualquer subconjunto do `POST`, menos `matriz` (use `tornar-matriz`). `endereco`, `contato` e `horario` são trocados inteiros quando enviados.
200: representação da filial. Erros iguais aos do `POST` (sem `PLT-03`).
Mudar o horário vale para as devoluções a partir de agora; o que já foi calculado não muda.
Auditoria: o `PATCH` grava `filial.editar` (categoria `configuracoes`) com `antes` e `depois` só dos campos mudados. Ex.: preço do litro de R$ 5,50 para R$ 5,90 → `"antes": { "preco_litro_centavos": 550 }`, `"depois": { "preco_litro_centavos": 590 }` (CA-FIL-03); o texto pronto é "Mudou o preço do litro" com o detalhe "Filial Centro · R$ 5,50 → R$ 5,90". Endereço e contato da filial não são dado pessoal e saem inteiros.

## POST /api/filiais/{id}/tornar-matriz/
Perfil: administrador. Corpo vazio. 200: representação. A antiga matriz deixa de ser matriz. Filial inativa → 422 `{ "codigo": "filial_inativa" }`.

## POST /api/filiais/{id}/desativar/
Perfil: administrador. Corpo: `{ motivo }`.
200: representação com `ativo: false`.
422 `FIL-06`, sempre com todos os impedimentos de uma vez:
```json
{ "codigo": "FIL-06", "mensagem": "Esta filial ainda não pode ser desativada",
  "detalhes": { "matriz": false, "ultima_filial": false,
                "operacao": { "veiculos": 3, "locacoes": 1, "caixas": 0 } } }
```
- `matriz`: escolha outra matriz antes (`tornar-matriz`). `ultima_filial`: a empresa precisa de ao menos uma ativa.
- `operacao.veiculos`: veículos fora de `vendido` e `baixado` (transfira antes, `VEI-04`); `operacao.locacoes`: locações em `rascunho`, `aguardando_retirada`, `ativa` ou `devolucao_atrasada`; `operacao.caixas`: caixa do dia `aberto` ou `aguardando_aprovacao`.
- Contas a receber em aberto e despesas a pagar **não** impedem: seguem na régua de cobrança e mantêm a filial de origem para relatório e DRE (`FIL-06`).
- Mecanismo: `veiculos`, `locacoes` e `financeiro` registram em `comum.leituras` um contador de operação por filial (ADR 0015); `filiais` soma todos e recusa com a lista completa, sem importar esses apps. Enquanto um app não existe, o contador dele vale 0.
Efeitos: a filial some do seletor de todos; `UsoEmpresa.filiais` diminui (`atualizar_uso`); os vínculos `UsuarioFilial` ficam guardados. Nada é apagado.

## POST /api/filiais/{id}/reativar/
Perfil: administrador. Corpo: `{ motivo }`. 200. 422 `PLT-03` se o plano já estiver no limite. Filial excluída: 404 (ela não volta pela tela, `FIL-07`).

## Excluir a filial nunca usada (`FIL-07`, T-537)

Para a filial criada por engano ou para contornar um problema, e que nunca foi usada. É a única exceção a "nada de negócio é apagado" nas filiais; a filial usada continua só desativada (`FIL-06`). Opção A nos pontos T-537 · 1 e 2: a filial fica guardada no banco, marcada, e some de tudo para a locadora, como o veículo (`VEI-22`) e o cliente (`CLI-13`) excluídos (decisão do dono de 25 nov 2026).

### POST /api/filiais/{id}/excluir/

- **Perfil:** administrador. Gerente, vendedor, vistoriador e financeiro: 403 `permissao`. Suporte Giro, nos dois modos: 403 `PLT-07` (`suporte_proibido`), conferido antes de tudo.
- **Corpo:** `{ "nome_confirmacao": "filial messejana " }`. Sem motivo.
- **200:** `{ "id": 7, "mensagem": "Filial Messejana excluída." }`. A tela volta para Filiais e mostra a `mensagem` como vem; a lista já vem sem a filial.

**Ordem das conferências**, todas dentro da mesma transação, com a filial travada (`select_for_update()`, que é `FOR UPDATE`):

| # | Caso | Resposta |
| --- | --- | --- |
| 1 | perfil sem permissão; suporte Giro | 403 `permissao`; 403 `PLT-07` |
| 2 | filial que não existe ou já excluída | 404 `nao_encontrado` |
| 3 | `nome_confirmacao` ausente, vazio ou diferente do nome | 400 `{ "nome_confirmacao": ["O nome não confere. Digite Filial Messejana."] }` |
| 4 | filial ativa (a matriz está sempre ativa: nunca passa daqui) | 409 `{ "codigo": "FIL-07", "mensagem": "Desative a filial antes de excluir.", "detalhes": { "ativa": true, "uso": [], "pessoas_ligadas": 0 } }` |
| 5 | filial usada | 409 `{ "codigo": "FIL-07", "mensagem": "Esta filial já tem veículo e despesa. Ela fica desativada e não pode ser excluída.", "detalhes": { "ativa": false, "uso": ["veiculo", "despesa"], "pessoas_ligadas": 0 } }` |

- **Nome de confirmação:** confere com `nome` da filial depois de, nos dois lados, normalizar o Unicode (NFC, para o acento digitado no celular), tirar os espaços das pontas e ignorar maiúsculas e minúsculas (`casefold`). Espaço do meio e acento contam: "Filial Mesejana" e "Messejana" não conferem; "FILIAL MESSEJANA" e "filial messejana " conferem (CA-537-11). A frase do erro leva o nome guardado.
- **Matriz:** além da conferência 4, o serviço recusa a matriz pela mesma frase, por defesa (não há como chegar a ela: a matriz não se desativa, `FIL-06`, e `tornar-matriz` exige filial ativa).
- **Frase da recusa por uso:** "Esta filial já tem {tipos}. Ela fica desativada e não pode ser excluída.", com os nomes dos tipos achados na ordem da tabela abaixo, juntados como na `VEI-22` ("veículo", "veículo e despesa", "veículo, locação e despesa"). Quando o único tipo é `usuario_ligado`: "Esta filial está ligada a 1 pessoa. Tire a filial dela em Usuários para excluir." ou "Esta filial está ligada a 2 pessoas. Tire a filial delas em Usuários para excluir." (com o número). `pessoas_ligadas` traz o número sempre que `usuario_ligado` estiver em `uso` (0 nos demais casos).

### O que conta como uso

Qualquer estado, inclusive rascunho, cancelado, recusado, encerrado, perdido, fechado, `baixado` ou `vendido`. Cada app dono registra um contador `uso_<tipo>` no alvo `filiais.Filial` (ADR 0015), **sem `recurso=`**: o uso conta mesmo com o módulo desligado no plano (`PLT-12`), como o histórico da `VEI-22`. Contador sem fornecedor vale 0. O prefixo `uso_` separa estes contadores dos de operação da desativação (`veiculos`, `locacoes`, `caixas`, `FIL-06`), que continuam como estão.

| Ordem | `uso` | Nome na frase | App que conta | O que conta |
| --- | --- | --- | --- | --- |
| 1 | `veiculo` | veículo | `veiculos` | `Veiculo.objects` com `filial` = ela, em qualquer status; o veículo excluído (`VEI-22`) já fica fora pelo manager e não conta (CA-537-07) |
| 2 | `transferencia` | transferência | `veiculos` | `TransferenciaVeiculo` com `filial_origem` ou `filial_destino` = ela |
| 3 | `movimentacao` | movimentação | `movimentacoes` | `Movimentacao` com `filial_saida` ou `destino` = ela |
| 4 | `locacao` | locação | `locacoes` | `Locacao` com `filial` = ela |
| 5 | `contrato` | contrato | `contratos` | `Contrato` com `filial` = ela |
| 6 | `venda` | venda | `vendas` | `Venda` com `filial` = ela (balcão, proposta, perdida e quitação) |
| 7 | `meta_venda` | meta de venda | `vendas` | `MetaVenda` com `filial` = ela |
| 8 | `caixa` | caixa | `financeiro` | `Caixa` com `filial` = ela |
| 9 | `conta_receber` | conta a receber | `financeiro` | `ContaReceber` com `filial` = ela |
| 10 | `reembolso` | reembolso | `financeiro` | `Reembolso` com `filial` = ela |
| 11 | `despesa` | despesa | `financeiro` | `Despesa` com `filial` = ela |
| 12 | `aprovacao` | aprovação | `aprovacoes` | `PedidoAprovacao` com `filial` = ela |
| 13 | `importacao` | importação | `importacao` | `Importacao` com `filial_padrao` = ela (os veículos que ela trouxe contam como veículo) |
| 14 | `usuario_ligado` | usuário ligado | `filiais` | `UsuarioFilial` ativo, de pessoa com status `ativo` ou `convite_pendente` e perfil `gerente`, `vendedor` ou `vistoriador` (o número de pessoas vai em `pessoas_ligadas`) |

- Cada contador conta pelo manager padrão do próprio model, que mostra todos os estados; nenhum filtra por `ativo` nem por status.
- **Não contam** (`FIL-07`): o cadastro da filial, os feriados, o vínculo de administrador e de financeiro, os vínculos já desfeitos (`ativo=false`), os de pessoas desativadas, a vitrine (`ConfiguracaoVitrine.filial_exibida`), os eventos de auditoria (que guardam `filial_id` sem chave estrangeira) e a `Categoria.filial` antiga (sem efeito desde a T-522, ADR 0043; fica como está).
- **Registro novo com filial:** todo model novo com chave estrangeira para `filiais.Filial` precisa do contador `uso_<tipo>` aqui e de um nome na frase (`FIL-07`, "todo registro de negócio que passar a apontar para a filial entra nesta lista"). O teste de arquitetura `test_fil_07_todo_fk_de_filial_tem_contador` lista os FKs para `Filial` em `apps.get_models()` e falha com FK sem contador, fora a lista dos que não contam acima.

### O que acontece

Na mesma transação, com a filial travada, depois das conferências:

1. `excluido_em` = agora e `excluido_por` = o administrador. `ativo` continua `false`, `matriz` continua `false`, o nome fica guardado.
2. Os feriados da filial ficam `ativo=false` (não aparecem em lugar nenhum).
3. Os vínculos `UsuarioFilial` que ainda estiverem ativos (administrador, financeiro, pessoas desativadas) ficam `ativo=false`. Sem evento `usuario.alterar_filiais` por pessoa: o número e os `usuario_id` vão no evento da exclusão (B-2 da Segurança no #855). A pessoa continua com as outras filiais (CA-537-09).
4. `filiais` publica `filiais.filial_excluida(filial_id, matriz_id)`; o assinante em `vendas` troca `ConfiguracaoVitrine.filial_exibida` para a matriz quando ela apontava para a filial excluída (`VEN-22`, CA-537-10), na mesma transação. `filiais` não importa `vendas` (ADR 0011).
5. O uso do plano não muda: a filial inativa já não contava (`PLT-03`).
6. Evento `filial.excluir` (`AUD-01`), categoria `configuracoes`, `regra="FIL-07"`, com quem, quando, IP e aparelho, como todo evento. `antes`: `nome`, `nome_curto`, `cnpj`, `cep`, `logradouro`, `numero`, `complemento`, `bairro`, `cidade`, `uf` (endereço e contato da filial não são dado pessoal, ADR 0014, item 3). `detalhes`: `{ "feriados": 2, "vinculos_encerrados": 2, "usuarios_dos_vinculos": [1, 5] }` (só os ids, sem nome nem e-mail). O texto pronto é "Excluiu a filial" com o detalhe "Filial Messejana". O rótulo do evento é o nome: a busca "Messejana" acha este evento e os anteriores (criar, editar, desativar), que já guardam o nome (CA-537-03), mesmo depois de outra filial ser criada com ele.

### Depois

- **Manager:** `Filial.objects` (o padrão) tira a excluída de todas as consultas; `Filial.ativos` também (a excluída é sempre inativa); `Filial.todas` vê também as excluídas (conferência da equipe Giro). O `_base_manager` continua sem filtro: o `auditar` e uma FK que ainda aponte para ela (vínculo desfeito, feriado, `Categoria` antiga) abrem a linha.
- **Some de tudo para a locadora** (CA-537-02): a lista `GET /api/filiais/` (com `?ativo=false` também), `GET /api/filiais/{id}/` e todas as rotas de uma filial (editar, matriz, desativar, reativar, feriados, excluir de novo) respondem 404 `nao_encontrado`, sem nada além do código e da mensagem padrão; o seletor (`/filiais/minhas/`), "Todas as filiais" (`TodasAsFiliais.ids`; também o DRE e os relatórios por filial), os filtros, os relatórios, o `eu.filiais` e as filiais da pessoa em `Admin-Usuarios` (`resumo_das_filiais`, `contas.md`), o cartão de Configurações (`resumo_das_filiais_ativas`) e o `X-Filial` com o id dela (404, depois do 401 da autenticação: quem não está autenticado recebe 401 antes de qualquer conferência de filial). Tudo isso já passa por `Filial.objects`/`Filial.ativos` ou pelos vínculos ativos; não há filtro à mão a acrescentar.
- **Só a conferência abre as excluídas** (B-1 da Segurança no #855): rotas, serializers e selectors da locadora não usam `Filial.todas` nem `Filial._base_manager`. O teste de arquitetura `test_fil_07_excluida_nao_aparece_pela_locadora` procura esses dois nomes em `apps/*/api/`, `apps/*/selectors.py` e `apps/*/leituras.py` e falha fora da lista de exceções (a conferência abaixo e o Admin).
- **Conferência das excluídas** (B-3 da Segurança no #855): a tarefa Celery `filiais.conferir_filiais_excluidas`, uma vez por dia no Beat (03:30, `America/Sao_Paulo`), em cada schema de empresa, roda os contadores `uso_<tipo>` sobre `Filial.todas.filter(excluido_em__isnull=False)`. Contador acima de 0 manda um alerta ao Sentry (`filial_excluida_com_uso`, com a empresa, o `filial_id` e os tipos, sem dado pessoal), para a equipe Giro conferir: o registro gravado na janela da corrida apontaria para uma filial que não aparece em lugar nenhum, inclusive no DRE. A tarefa não muda nada; o conserto, se houver, é manual. Teste `test_fil_07_conferencia_alerta_uso_em_excluida`.
- **Nome livre** (`FIL-01`): a constraint `filial_nome_unico` (`Lower(nome)`) passa a valer só com `excluido_em IS NULL`, e `_conferir_nome` lê por `Filial.objects`. Uma filial nova "Filial Messejana" é criada sem 409 `filial_nome_em_uso`.
- **Vínculo novo:** ligar uma pessoa à filial excluída responde como para a inativa, 422 `filial_invalida` (`contas.md`), porque `definir_filiais_do_usuario` só aceita `Filial.ativos`.

### Corrida com quem grava na filial (CA-537-13 e 14)

O caso dos critérios é a exclusão contra a reativação (critérios acertados pelo Produto no #856): as duas travam a filial com `FOR UPDATE`. Se a reativação entra antes, a exclusão vê a filial ativa e recebe 409 `FIL-07`, "Desative a filial antes de excluir." (CA-537-14: outra pessoa reativa com a janela aberta; a janela fecha e a tela mostra a frase). Se a exclusão entra antes, a reativação relê pelo manager e recebe 404. O vínculo novo recebe 422 `filial_invalida` antes e depois da exclusão.


A exclusão trava a filial com `FOR UPDATE`. O `INSERT` de um registro com FK para a filial pega `FOR KEY SHARE` na linha dela, que espera esse `FOR UPDATE`: o registro gravado antes da trava aparece nos contadores (409); o gravado depois esperaria a exclusão terminar e entraria apontando para uma filial excluída. Para fechar esse lado:

- **Quem grava numa filial inativa** relê a filial travada pelo manager, como o `clientes.services.travar_para_vincular` (MEMORY, CLI-13): `filiais.services.travar_para_gravar(filial_id)` faz `Filial.objects.select_for_update(no_key=True)` (que espera o `FOR UPDATE` da exclusão) e responde 404 com a filial excluída. Usam: `PATCH`, `reativar`, `desativar` (que já trava), feriados (confirmar e remover) e a gravação de `ConfiguracaoVitrine.filial_exibida` em `vendas` (a vitrine aceita filial inativa).
- **Quem grava na operação** (veículo, locação, caixa, venda, despesa, movimentação, transferência, importação) só aceita filial ativa, e a exclusão só aceita filial inativa: entre os dois há a desativação, que trava a filial com `FOR UPDATE` e conta a operação. Esses serviços **não** chamam `travar_para_gravar` (travar a filial a cada locação enfileiraria a operação inteira da filial). Fica a janela em que desativar e excluir terminam, os dois, entre a leitura da filial ativa e o `INSERT` de uma mesma requisição: risco aceito pela Segurança (#855), porque são duas ações do administrador com a janela de confirmação no meio, e vigiado pela conferência das excluídas.
- **Vínculo:** `definir_filiais_do_usuario` já recusa filial inativa (422 `filial_invalida`): o vínculo não entra numa filial que pode ser excluída. O vínculo que já existe é o que conta (`usuario_ligado`).

### No detalhe: `acoes.excluir`

Só no `GET /api/filiais/{id}/`. `null` para quem não exclui (gerente, vendedor, vistoriador, financeiro e o suporte Giro): o botão não aparece. Para o administrador, sempre um objeto:

| Campo | Pode excluir | Filial ativa (ou matriz) | Filial usada |
| --- | --- | --- | --- |
| `permitido` | `true` | `false` | `false` |
| `motivo` | `null` | "Desative a filial antes de excluir." | a frase do 409 (com o número de pessoas, quando for o caso) |
| `uso` | `[]` | `[]` | os tipos achados, na ordem da tabela |
| `explicacao` | "Só para filial criada por engano e nunca usada" | `null` | `null` |
| `titulo` | "Excluir a Filial Messejana?" | `null` | `null` |
| `texto` | "A filial sai de todas as listas e do seletor de filial, com o horário e os feriados. O nome fica livre para uma filial nova. Não dá para desfazer." | `null` | `null` |
| `rotulo_confirmacao` | "Digite o nome da filial para confirmar" | `null` | `null` |
| `nome_confirmacao` | "Filial Messejana" (o nome que a tela escreve acima do campo e com que libera o botão) | `null` | `null` |

- O botão "Excluir filial" (tom de perigo, junto de "Reativar") só aparece com `permitido` `true`; com `false` não há botão nem aviso de exclusão na tela (`FIL-07`). Os botões da janela ("Excluir filial", "Manter filial") são da tela.
- A tela libera "Excluir filial" quando o texto digitado confere com `nome_confirmacao` pela mesma comparação da API (sem espaço nas pontas, sem diferença de maiúsculas). Quem decide é a API, que confere de novo.
- Com a recusa ao confirmar (400, 409, 404), a janela fecha e a tela mostra a `mensagem` (ou o erro do campo); a filial continua como estava (CA-537-14).

## Feriados (FIL-03)

Perfil: administrador (os demais veem os próximos na representação).

### GET /api/filiais/{id}/feriados/?ano=2026
200: `{ "resultados": [ { "id": 14, "data": "2026-10-12", "nome": "Nossa Senhora Aparecida", "origem": "nacional" } ] }`. `origem`: `nacional` (veio da sugestão) ou `local`.

### GET /api/filiais/{id}/feriados/sugestoes/?ano=2027
200: `{ "resultados": [ { "data": "2027-01-01", "nome": "Confraternização Universal", "ja_cadastrado": false } ] }`. Os 10 feriados nacionais de lei do ano, calculados pelo backend (datas fixas e Sexta-feira Santa, pela Páscoa), sem integração externa. Carnaval e Corpus Christi são ponto facultativo e não entram na sugestão: a filial que fecha nesses dias cadastra como feriado local.

### POST /api/filiais/{id}/feriados/
Corpo: `{ "feriados": [ { "data": "2027-01-01", "nome": "Confraternização Universal", "origem": "nacional" }, { "data": "2027-03-19", "nome": "São José", "origem": "local" } ] }`. Confirma sugestões e acrescenta locais numa chamada. 201 com a lista do ano. Data já cadastrada na filial é ignorada.

### POST /api/filiais/{id}/feriados/{feriado_id}/remover/
200. O feriado deixa de valer (`ativo = false`); devoluções já acertadas não mudam.

Feriado conta como dia fechado em `esta_aberta` e `proxima_abertura`: o atraso de `LOC-11` não corre nesses dias, e a devolução prevista para um feriado pode ser feita na abertura seguinte sem atraso.

## GET /api/enderecos/cep/{cep}/
Perfis: todos (usado também no cadastro de cliente, `CLI-01`).
200: `{ "cep": "60325000", "logradouro": "Av. Bezerra de Menezes", "bairro": "São Gerardo", "cidade": "Fortaleza", "uf": "CE" }`.
404 `{ "codigo": "cep_nao_encontrado", "mensagem": "Não achamos esse CEP. Preencha o endereço à mão." }`.
Implementado em `backend/integracoes/cep/` atrás de uma interface, com implementação falsa em desenvolvimento e testes; o provedor real é escolhido pelo backend e registrado no PR. Resposta guardada em cache por 30 dias.

---

## Interface interna para os outros apps

| Função | Uso |
| --- | --- |
| `filiais.selectors.filiais_do_usuario(usuario)` | ids das filiais ativas da pessoa (todas, para administrador). Registrada em `comum.permissoes` no `AppConfig.ready()` (`USR-07`). |
| `filiais.selectors.filtrar_por_filial(queryset, request, campo="filial")` | **o único jeito de um módulo filtrar pelo escopo de filial** (T-068, F-02 da T-064). Com uma filial, filtra por ela. Com "todas", filtra por `campo__in` com todas as filiais da empresa, ativas e desativadas (a desativada ainda tem contas e histórico, `USR-07` e `FIL-06`). Pessoa sem filial ativa e sem `X-Filial` recebe 403 `{ "codigo": "USR-07", "mensagem": "Você não tem acesso a nenhuma filial" }`. |
| `filiais.selectors.filial_da_requisicao(request)` | usada por `filtrar_por_filial`; nenhum outro app a chama (teste de arquitetura em `tests/test_permissoes_das_rotas.py`). Devolve a `Filial` do `X-Filial` (só ativa do escopo) ou `TodasAsFiliais(ids)`, nunca `None`. Sem cabeçalho, devolve a matriz, se a pessoa tem acesso a ela, ou a primeira filial dela. Sem filial nenhuma, 403 `USR-07`. `/filiais/minhas/` e `/auth/eu/` não chamam a função: continuam respondendo, com a lista vazia. |
| `comum.permissoes.com_padrao(*extras)` | permissões de uma view: as padrão (`IsAuthenticated`, `EmpresaOperando`, `EscopoDeFilial`) mais as extras. Declarar a lista à mão derruba as padrão (F-01 da T-064). |
| `filiais.selectors.esta_aberta(filial, momento) -> bool` e `proxima_abertura(filial, momento)` | `LOC-11`; consideram horário e feriados ativos (`FIL-03`). |
| `filiais.selectors.resumo_das_filiais(usuario)` | `[{id, nome, nome_curto}]` para o `eu` e para Usuários (`contas.md`), registrada em `comum.permissoes` (`resumo_das_filiais`); `nome_curto` já com o nome quando vazio (T-201). |
| `filiais.selectors.resumo_das_filiais_ativas()` | o cartão Filiais da `Configurações` (`configuracoes.md`): `ativas`, `cidades` e, com uma só, `nome` (o nome a mostrar: `nome_curto or nome`, T-201) e `cidade`. |
| `filiais.services.travar_para_gravar(filial_id)` | para quem grava numa filial que pode estar inativa (a vitrine, em `vendas`): trava com `FOR NO KEY UPDATE` e relê pelo manager; 404 com a filial excluída (`FIL-07`, corrida com o excluir). |
| contadores `uso_<tipo>` no alvo `filiais.Filial` | cada app dono registra o seu no `ready()`, sem `recurso=` (`FIL-07`, tabela "O que conta como uso"). |
| evento `filiais.filial_excluida(filial_id, matriz_id)` | publicado na exclusão, dentro da transação; `vendas` assina para trocar a filial da vitrine pela matriz. |
| `comum.permissoes`: `filial_existe(filial_id)` | registrada por `filiais` no `ready()`; `filial_pedida` usa para responder 404 ao `X-Filial` de filial que não existe ou foi excluída, sem importar `filiais`. |
| assinante de `contas.filiais_do_usuario_definidas` | grava `UsuarioFilial` no convite e na edição de usuário (ver `contas.md`); `contas` não chama `filiais` direto (ADR 0011). |

## O que a filial não tem (FIL-04, FIL-05)

Decidido pelo produto em 07 out 2026 (T-037). A tela `Filial` será corrigida na T-028.

- Sem tabela de preço padrão: o preço é da categoria, da empresa ou da filial (`veiculos.md`).
- Sem vagas no pátio e sem centro de custo: a própria filial é o centro de custo da DRE (`FIN-13`).
- Sem conta de recebimento por filial: o recebimento é da empresa, numa subconta só (`plataforma.ContaPagamento`). O sistema não emite nota fiscal.
- Sem frota compartilhada e sem devolução em outra filial: a devolução é na filial da locação, e usar o veículo de outra filial exige transferência antes (`VEI-04`).

## O que muda para as tarefas (T-201)

- **T-202 (backend):** campo `Filial.nome_curto` (texto 30, vazio = `""`, migração sem preencher nada); seed com "Centro" na Filial Centro; `POST` e `PATCH` aceitam e validam (`strip`, até 30, vazio → `""`); representação com `nome_curto` (`null` quando vazio); `minhas/`, `resumo_das_filiais` e `resumo_das_filiais_ativas` com o nome a mostrar; `preco_litro_centavos` maior que 0; formatador de `filial.editar` para o preço do litro. Testes: `test_fil_01_nome_curto` (seletor "Centro", Usuários "Centro", Configurações "1 filial · Centro, Fortaleza", sem nome curto vale o nome, CA-FIL-01 e 02); `test_dev_01_preco_litro_pelo_administrador` (gerente 403, evento com antes e depois, próximo acerto com R$ 5,90, CA-FIL-03).
- **T-203 (frontend):** seletor, filiais da pessoa em `Admin-Usuarios` e Configurações pelo campo que a API manda, sem cortar "Filial "; na tela `Filial`, o campo "Nome curto" e o preço do litro no bloco Operação, só para o administrador; o horário por dia com até 2 intervalos no formato `horario` deste contrato (CA-FIL-01 a 05).

## O que muda para as tarefas (T-537)

- **Backend:** em `filiais.Filial`, `excluido_em` (data e hora, nulo) e `excluido_por` (FK `contas.Usuario`, nulo, `PROTECT`), migração só de acréscimo, sem preencher nada; `objects` sem as excluídas, `todas` com elas, `ativos` sem elas; `filial_nome_unico` com `condition=Q(excluido_em__isnull=True)`; `CHECK (excluido_em IS NULL OR (NOT ativo AND NOT matriz))`. Serviço `excluir(filial, nome_confirmacao, por)` com as conferências na ordem deste contrato; `travar_para_gravar`; os 14 contadores `uso_<tipo>` (cada app o seu); evento `filiais.filial_excluida` e o assinante em `vendas`; `filial_existe` em `comum.permissoes` e o 404 do `X-Filial`; `acoes.excluir` no detalhe; formatador do texto de `filial.excluir`; OpenAPI e cliente gerado. Testes com os nomes dos CA-537-01 a 13 (`test_fil_07_...`) , `test_fil_07_todo_fk_de_filial_tem_contador`, `test_fil_07_excluida_nao_aparece_pela_locadora` e `test_fil_07_conferencia_alerta_uso_em_excluida` (tarefa `filiais.conferir_filiais_excluidas` no Beat).
- **Frontend:** na tela `Filial`, o botão e a janela pelo que o Design System desenhar, ligados a `acoes.excluir` (só com `permitido`), o campo de confirmação liberando o botão pelo `nome_confirmacao`, a volta para Filiais com a `mensagem` e a recusa mostrada como vem (CA-537-01, 04, 05, 08, 12, 14).
