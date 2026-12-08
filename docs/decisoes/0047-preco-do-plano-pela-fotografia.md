# Plano editável: o preço vale pela fotografia, e os textos ficam no plano

**Status:** aceita · 08 dez 2026 · revisada pela Segurança no #836 (M-1, M-2, B-1 a B-3 no contrato) · T-525, rodada de planos e preços · complementa a 0024 (recursos do plano) e a 0040 (pedido de criação de empresa)

## Contexto

Na rodada de planos, o Dono passa a editar o plano pelo painel (`Plat-Planos`, `Plat-Plano-Editar`, `Plat-Plano-Novo`). A `PLT-05` diz que o preço novo vale só para as novas assinaturas, e que quem já assina continua com o preço contratado. O caso de 16 nov 2026 já aconteceu assim: quem assinava continuou com R$ 199,00 ou R$ 449,00.

Hoje o modelo funciona assim:

- `Plano.preco_mensal_centavos` e `meses_cobrados_no_anual` são o preço de tabela. `Empresa.preco_contratado_centavos` é o preço da assinatura, gravado quando a empresa nasce (`criar_empresa`) e na mudança de plano (`PLT-04`).
- A fatura do período, a volta da pausa e a reativação usam o preço contratado. Por isso, mudar o preço de tabela já não muda o que quem assina paga.

O código tem quatro lugares em que o preço de tabela é lido **depois** de a pessoa ter visto o valor. Quando o preço não mudava, essa diferença não aparecia. Com o preço editável, ela aparece:

1. **Compra pública e criar empresa pelo painel.** O `PedidoCompra` guarda o plano e o ciclo, mas não guarda o preço. A empresa nasce pelo preço de tabela da hora em que a tarefa roda (`executar_pedido_compra`), que pode vir até 24 h depois do pedido. Além disso, o catálogo da compra fica 5 minutos em cache (`max-age=300`).
2. **Downgrade e ciclo agendados.** `_o_que_vale_na_virada`, `ciclo_agendado` e `aplicar_mudanca_agendada` leem `preco_no_ciclo(plano_proximo, ciclo)` na hora de gerar a fatura e de novo na virada. O e-mail da equipe (`PLT-04`, L2-1) já disse o valor no dia do agendamento.
3. **Simular e confirmar a mudança de plano.** O `confirmar_valor_centavos` confere só a diferença do upgrade. No teste e no downgrade, a diferença é 0, e um preço que mudou entre o simular e o confirmar passa sem aviso.
4. **Textos do catálogo no código.** `catalogo.py` guarda os textos da `PLT-11` (frase curta, "O que inclui", o cartão do plano acima com "Até 150 veículos, 3 filiais e 10 usuários" escrito à mão) e o selo "Mais escolhido", tudo pelo nome do plano. Um plano criado pelo painel nasce sem textos, e o texto dos limites fica errado quando os limites mudam.

Havia duas formas de resolver: guardar versões do plano (uma tabela `PrecoPlano` com vigência, e a assinatura apontando para a versão) ou fotografar o preço em cada lugar que o promete.

## Decisão

### 1. Sem versões do plano: o preço vale pela fotografia

- `Plano` continua com uma linha por plano, e o preço de tabela é o de agora.
- Quem promete um preço guarda o valor em centavos no próprio registro, na hora em que a pessoa o vê ou o aceita. Daí em diante, esse registro não relê a tabela:

| Onde | Campo | Gravado quando | Usado em |
| --- | --- | --- | --- |
| `Empresa` | `preco_contratado_centavos` (já existe) | a empresa nasce; a mudança de plano vale | fatura do período, pausa, reativação, receita recorrente (`PLT-10`) |
| `Empresa` | `preco_proximo_centavos` (novo, nulo) | o downgrade ou o ciclo são agendados (`PLT-04`) | geração da fatura da virada e `aplicar_mudanca_agendada`, que o copia para `preco_contratado_centavos` |
| `PedidoCompra` | `preco_centavos` (novo, nulo nos pedidos antigos) | `POST pedidos/` da compra ou `POST empresas/` do painel, pelo ciclo do pedido | `executar_pedido_compra` → `criar_empresa(preco_centavos=...)` |
| `FaturaAssinatura` | `valor_centavos` (já existe) | a fatura nasce | — |

- **Pedido antigo, sem `preco_centavos`:** usa o preço de tabela, como hoje. A migração não preenche nada.
- **Empresa com `plano_proximo` e `preco_proximo_centavos` nulo** (agendada antes da migração): a migração de dados grava o preço de tabela de hoje, que é o valor que o e-mail e a simulação mostraram, porque o preço não mudou desde 16 nov 2026. A migração confere isso e falha se houver fatura da virada já gerada com outro valor.
- `preco_proximo_centavos` é limpo junto com `plano_proximo` e `ciclo_proximo` em todos os lugares que os limpam hoje: desfazer, upgrade que desfaz o downgrade, downgrade que não cabe na virada e cancelamento. Uma `CheckConstraint` (os dois nulos ou os dois preenchidos) guarda isso no banco. O preço é gravado dentro do serviço `mudar_plano`, para valer em todas as portas (Segurança, #836, M-2).
- A virada grava `preco_proximo_centavos` em `preco_contratado_centavos` e confere se ele é o valor da fatura da virada. Se o valor divergir, a mudança não é aplicada, e o erro é registrado (M-2).
- Cada porta lê o preço de tabela uma vez, dentro da transação, confere e grava essa mesma variável. Nunca grava o valor do corpo nem relê a tabela (M-1).

### 2. A porta confere o preço que a tela mostrou

- **Compra e criar empresa.** O corpo ganha `preco_centavos`, o preço que a tela mostrou no ciclo escolhido. Se esse valor for diferente do preço de tabela de agora, a resposta é 409 `preco_mudou`, com o preço de agora, e nada é gravado. O campo é opcional no primeiro PR do backend, para o frontend que já está no ar não quebrar, e passa a ser obrigatório no PR do frontend que começa a mandá-lo.
- **Mudar plano (empresa e painel).** O corpo ganha `confirmar_preco_centavos` = `preco_novo_centavos` do simular. Se ele não bater com o preço de agora, a resposta é o mesmo 409 `valor_mudou`, agora com `detalhes.preco_novo_centavos`. Também é opcional até o frontend mandar.
- **Cache do catálogo da compra.** O `max-age` cai de 300 para 60 segundos. A conferência acima cobre o resto.

### 3. Histórico do preço pela auditoria, sem tabela nova

- Toda escrita no plano grava `plano.criar`, `plano.editar` ou `plano.duplicar` na auditoria do `public` (categoria `configuracoes`), com `antes` e `depois` dos campos que mudaram. Assim a pergunta "quanto custava o Profissional em 10 nov?" tem resposta.
- Nenhuma tela do MVP precisa de uma lista de preços com vigência. Se o reajuste de quem já assina entrar (`PLT-05`, aviso de 30 dias, fora desta rodada), ele grava um novo `preco_contratado_centavos` com data, por serviço próprio, e pode pedir uma ADR nova.

### 4. Os textos e o selo do catálogo viram campos do plano

Decisão do Produto em 08 dez 2026, por delegação do dono (critérios da T-525, planos). Os textos da `PLT-11` deixam `catalogo.py` e passam para o `Plano`, editados pelo Dono no painel. A chave deixa de ser o nome e passa a ser o próprio plano:

- `Plano.descricao` (texto até 120), a frase curta da `Compra-Planos`;
- `Plano.inclui` (lista de até 8 textos de até 120), o "O que inclui";
- `Plano.a_mais` (mesma forma), os itens do cartão "Precisa de mais veículos ou filiais?";
- `Plano.destaque` (bool), o selo "Mais escolhido". No máximo um plano com `true`, garantido por uma restrição única parcial (`destaque=true`). Ligar o selo num plano tira do outro, no mesmo serviço e na mesma transação.

A migração de dados preenche os três textos a partir de `CATALOGO`, por nome, e liga `destaque` no Profissional. Depois dela, `catalogo.py` guarda só `TITULO_DA_OFERTA`, e `catalogo.textos(plano)` lê o plano. `PLANO_EM_DESTAQUE` sai. O texto da linha dos limites no `a_mais` passa a ser do Dono, como o resto, e a tela de edição mostra os limites ao lado para ele conferir.

`PLANO_DA_ALTERNATIVA` (o Essencial da oferta do cancelamento, `PLT-06`) continua pelo nome nesta rodada, e por isso o nome do Essencial não muda pela tela (ver o contrato, "Nome").

## Alternativas

- **Versões do plano (`PrecoPlano` com vigência).** Resolve a pergunta do histórico e permite agendar um preço novo, mas leva a uma FK nova na `Empresa`, no pedido e na fatura, a uma migração de todas as empresas e a uma conta de vigência em cada leitura. Nenhuma regra pede um preço agendado. A fotografia resolve os quatro furos com três campos.
- **Recusar a edição do preço com pedido aberto ou mudança agendada.** Travaria o Dono por até 24 h (pedido) ou um ciclo inteiro (agendamento), e não resolve o cache.
- **Reler a tabela e avisar por e-mail.** Contraria a `PLT-05`: o valor que a pessoa aceitou mudaria depois do aceite.

## Consequências

- Migração `plataforma`: `Empresa.preco_proximo_centavos` e `PedidoCompra.preco_centavos` (centavos, nulos); `Plano.descricao`, `inclui`, `a_mais` e `destaque`, com a restrição do selo; e as migrações de dados dos itens 1 e 4.
- `_o_que_vale_na_virada`, `ciclo_agendado`, `aplicar_mudanca_agendada`, `mudar_plano` e `criar_empresa` mudam, junto com os seus testes. O preço de tabela passa a ser lido só em `preco_no_ciclo`, chamado na simulação, no pedido e na criação sem pedido (Django Admin).
- Um teste guarda a regra: `test_plt_05_preco_novo_nao_muda_o_que_foi_prometido`, que muda o preço depois do pedido, depois do agendamento e entre o simular e o confirmar.
- O frontend manda `preco_centavos` e `confirmar_preco_centavos` e trata os dois 409, recarregando o catálogo ou simulando de novo.
