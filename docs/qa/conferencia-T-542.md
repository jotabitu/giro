# Conferência da T-542 · importar veículos e clientes

**Data:** 15 dez 2026 (relógio simulado em 07 out; 08 out só no teste das 24 horas) · **Base:** `origin/develop` em `3c15efa2` (PRs 907, 909, 912, 914 e regras 906, 910, 913) · **Critérios:** `docs/qa/criterios/T-542.md` · **Quem:** QA, como Mariana (administradora), com Rodrigo (gerente) e Bruna (vendedora) para a permissão.

Método: planilhas montadas pelo QA (lista no fim), enviadas pela API e pela tela (1440 px; 390 px nas telas de clientes), conferindo contagens, linhas, cadastros, auditoria e frota. Nada de código foi corrigido. Os números de linha abaixo são os da API (a linha 1 é o cabeçalho, então a "linha 6" dos dados é a 7).

## Resultado

**Passaram:** CA-542-02 (gerente e vendedora: 403 em todas as rotas e no envio), 03, 04, 05, 06, 07, 08, 09, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 (sem a retirada), 21, 24, 25, 26 e o caso do dono (repetição ao editar). Detalhes por critério abaixo.

**Não conferi ou conferi em parte:** 01 só nas telas (botões e atalhos aparecem; não cliquei os três), 02 do suporte Giro, 20 a retirada recusada pela `CLI-02`, 22 (só a conferência de 5.000 clientes: 5.000 prontos em 11 s; não importei), 23, 27, 28 e 29 (e-mail). Motivos na seção "Lacunas".

**Defeitos:** 3, todos para o dono do módulo (Backend/Frontend). Nenhum bloqueia as regras de negócio.

## Defeitos

### D1 · "Importações anteriores" some quando há muitas planilhas canceladas (médio)
`GET /api/importacoes/?tipo=` devolve as 20 mais recentes **em qualquer status**, inclusive `cancelada`, e a tela filtra depois (`concluida`, `desfazendo`, `desfeita`) e também procura ali a importação em andamento (`ImportarPlanilha.tsx`, linhas 232 e 304). Quem usa "Trocar" cria uma planilha cancelada a cada troca.
- **Reprodução (stack local, Moto Rápida):** a lista de veículos tem 20 importações, todas `cancelada` e datadas de 08 out (restos de testes anteriores com o relógio em 08 out). Entre em `/veiculos/importar`: "Importações anteriores" diz "Nenhuma importação ainda", embora existam importações concluídas e desfeitas. Escolha `lote-honda-dezembro.csv`: o envio responde 202, mas a tela volta a "Enviar a planilha" e nunca mostra a conferência, porque a importação nova (datada 07 out) cai fora das 20 mais novas.
- **Efeito no seed:** a linha "07 out · frota-moto-rapida.xlsx · 83 veículos · Mariana · na implantação" (CA-542-23) não aparece no ambiente de hoje pelo mesmo motivo.
- **Esperado:** o histórico mostra o que entrou (e a tela acha a importação em andamento) mesmo com muitas canceladas. Sugestão: a API deixar de listar as `cancelada`/`falhou` que não gravaram nada, ou a tela pedir só as que interessam.
- **Observação:** parte da causa é dado de teste com data posterior ao relógio; com o relógio no dia real a ordem se corrige. A fragilidade (20 vagas ocupadas por canceladas) continua.
- Por isso a conferência da tela de veículos ficou só na leitura; a API de veículos foi conferida inteira (CA-542-08 a 14, 24, 26).

### D2 · Rótulos crus na auditoria (baixo)
Em `GET /api/auditoria/eventos/` os eventos da importação saem com texto de programador: "Importacao: enviar", "Importacao: validar", "Importacao: importar", "Importacao: desfazer" e "Concluiu o importacao" (sem acento e no gênero errado), com a regra "IMP-03" no `importacao.concluir`. O detalhe do `cliente.editar` do "Completar" mostra a chave interna `cnh_hash: { alterado: true }`. A tela de Auditoria é para o administrador ler.
- **Reprodução:** importe qualquer planilha e abra a auditoria (ou `GET /api/auditoria/eventos/?busca=importacao`).
- **Esperado:** frases em português, como "Importou 22 veículos" e "Desfez a importação", e sem chave interna.

### D3 · "Desfeita: 0 saíram." para quem só completou cadastros (baixo)
Na lista de "Importações anteriores" de clientes, a importação cujo "Completar" voltou a vazio 3 cadastros (`completados_desfeitos: 3`, `sairam: 0`) mostra "Desfeita: 0 saíram.". A pessoa lê que nada foi desfeito.
- **Reprodução:** envie `completar.csv` (4 clientes já cadastrados, "Completar"), importe e toque "Desfazer". A linha da lista fica "Desfeita: 0 saíram.".
- **Esperado:** dizer o que voltou, por exemplo "3 cadastros voltaram ao que eram."

## Conferência por critério

| CA | Resultado | O que vi |
| --- | --- | --- |
| 01 | tela ok | Frota: "Importar veículos"; `Veiculo-Novo`: "Importar planilha"; Clientes: "Importar clientes"; atalhos "Vai trazer clientes/veículos também?" nas duas telas |
| 02 | passou (API) | Rodrigo e Bruna: 403 em lista, modelo, preparo, importar, desfazer e no envio. Não conferi a ausência dos botões na tela deles nem o suporte Giro |
| 03 | passou | `.csv` com `;` e os cabeçalhos exatos das duas planilhas, uma linha de exemplo, sem `filial`, `finalidade` e `modelo_de_preco`; `tipo` inválido: 400 |
| 04 | passou | clientes-indicacoes: "NOME → Nome", "CPF → CPF ou CNPJ", "WHATSAPP → Celular", "9 de 10 colunas reconhecidas · “INDICOU” vai para Observações". "Nº Chassi" ligou a Chassi |
| 05 | passou | INDICOU em "Não importar": 9 de 10 e sem observação; duas colunas em Celular: "Duas colunas vão para Celular. Escolha uma."; sem WHATSAPP: "Falta a coluna Celular." |
| 06 | passou | "ANO FAB/MOD": "2023/2024" gravou 2023/2024 e "2026" gravou 2026 nos dois; "ANO" em branco: "ano em branco" |
| 07 | passou | `filial`, `finalidade`, `modelo_de_preco` ignoradas sem erro (3 colunas não importadas); planilha com `km` foi aceita. Não existe `cpf_cnpj`/`documento` em veículos: "documento" foi para "Não importar" sem erro |
| 08 | passou | Todas 24, Prontas 22, Com erro 2; "placa incompleta" e "chassi já é da QXA-4B21" |
| 09 | passou | Placa trocada para TBF1C11: pronta, 23 prontas e 1 com erro; placa da frota (QXA-4B21): continua erro. A tela salva sozinha cerca de 0,9 s depois da última tecla, uma chamada só, com "Salvo" |
| 10 | passou | 58 / 53 / 2 / 3; "CPF inválido" e "sem celular" sem o valor; a linha de CNH vencida em Prontas com "CNH vencida em 02/2026"; três "já é cliente" |
| 11 | passou | Importou 22, corrigiu a placa e importou de novo na mesma importação: frota de 108 para 109 |
| 12 | passou | "Pop 110i ES · 12", "CG 160 Fan · 10", ambos Moto; "Os veículos entram na Filial Centro." |
| 13 | passou | Resumo 22 / 2 erros / "86 para 108 de 150"; depois: 22 `indisponivel` "Sem preço · ligue um plano", planos desligados em R$ 0,00, `veiculo.cadastrar` de cada |
| 14 | passou | Plano com 87 de 150, planilha de 70: entraram 63, 7 "acima do limite", aviso `IMP-03` "Importamos 63 veículos, o limite do plano Profissional. 7 ficaram de fora" |
| 15 | passou | Cliente com e-mail e sem endereço (criado por planilha): manteve o e-mail, ganhou endereço, CNH, nascimento e observações; evento `cliente.editar` com antes e depois e "Importação de planilha"; botão "Importar 56 clientes"; "3 já cadastrados · têm o cadastro completado (pelo CPF)". Os 3 do seed ganharam só o e-mail (estavam vazios) |
| 16 | passou | Cliente com endereço e CNH preenchidos (um do seed): nada mudou. Com endereço preenchido e CNH vazia, só a CNH entrou. Bloqueado seguiu bloqueado |
| 17 | passou | "Pular": botão "Importar 53 clientes", 3 ignoradas, nenhum evento de edição |
| 18 | passou | Nome e celular de um do seed com outro CPF: pronta e nova. CPF de cliente excluído pelo desfazer: nova. Mesmo CPF duas vezes: "CPF repetido na linha 2" |
| 19 | passou | 53 novos `incompleto`; a lista mostra "Completar cadastro"; resumo com a frase certa; "prontos para alugar" e aviso de privacidade não aparecem; "Ninguém recebe mensagem agora" |
| 20 | passou em parte | Linha com CNH vencida entrou, análise: "CNH vencida há mais de 30 dias" (`vencida_impede`); resumo "1 com CNH vencida entra com aviso; …". Não criei locação para a retirada recusada |
| 21 | passou | "INDICOU: Maria Souza" na ficha. Observação acima de 500 caracteres: "observações longas demais" |
| 22 | em parte | Conferência de 5.000 clientes prontos: 11 s, sem aviso de limite. Não importei |
| 23 | não conferi | Ver D1 |
| 24 | passou, com troca | Importou 23, lançou uma despesa em um (no lugar da locação, que não dá para criar em veículo sem preço), desfez: 22 saíram, 1 ficou ("1 veículo ficou porque já tem despesa."), frota 87, placas livres (a mesma planilha voltou a aceitar), `importacao.desfazer` e `veiculo.excluir` por veículo |
| 25 | passou | Os 53 saíram (404 na ficha, CPF livre). No "Completar" desfeito, e-mail, endereço, CNH e observações voltaram a vazio, e o e-mail mudado na ficha depois ficou |
| 26 | passou | Relógio em 08 out, 24 h e 17 min depois do primeiro "Importar": `desfazer.pode` falso, "Não dá mais para desfazer."; a tela de clientes diz "não dá mais para desfazer" sem o botão; a API responde 409 `IMP-15` |
| 27 | em parte | `Onboarding-Importar` (Moto Rápida): "Traga sua frota e seus clientes", "Passo 6 de 7", sem "Preços das motos", "Pular, cadastro um por um depois" e "Continuar". Não conferi os resumos "86 linhas · 83 prontos…" nem se "Pular" deixa o passo desmarcado |
| 28 | em parte | O texto de "Contratos em andamento não entram por planilha… até 1 dia útil" está na tela. "Dá para desfazer por 24 horas na tela de importação de cada lista" só aparece depois de conferir; não vi no assistente. Nenhuma planilha criou locação, venda ou conta |
| 29 | em parte | "Ninguém recebe mensagem agora" e nenhuma frase de aviso de privacidade na tela. Não conferi o e-mail |

### Os casos que o dono pediu

- **Repetição ao editar** (chassi, placa, CPF): passou. Trocar o valor de uma linha para o de outra deixa a seguinte na planilha com "igual à da linha N" e a primeira pronta; voltar ao valor antigo limpa as duas; "Ignorar" a repetida libera a outra. Uma linha com outro erro (celular em branco) e o CPF repetido mostra os dois erros (a tela mostra só o primeiro: "sem celular"). Trocando a linha 6, a 18 volta a pronta.
- **Editar qualquer célula e salvamento automático:** passou. Uma chamada, cerca de 0,9 s depois de parar de digitar, nenhuma por tecla; a linha vira "pronto" com "Salvo" e as contagens se refazem.
- **Selo sozinho com "Editar" para campo sem coluna:** o painel "Editar" abre os campos que a planilha tem (Nome a Observações); os campos sem coluna (endereço, número, bairro, cidade, UF) não aparecem nele. Não vi um selo sem a ação "Editar". Se a regra pede que "Editar" ofereça todos os campos do cadastro, confira com o Frontend; o texto da tela diz "“Editar” abre todos os campos da linha".
- **Trocar a planilha duas vezes:** passou. Cada "Trocar" cancelou a importação que a tela mostrava (71, depois 72), nenhuma ficou para trás.
- **Coluna que parece documento:** "CPF do cônjuge", "RG" e "Chave PIX" saíram em `parecem_documento` e em "Não importar".
- **Desfazer em 24 h** e **assistente com as abas:** acima. A aba "Clientes" do assistente e o resumo por aba ficaram sem conferir.

## 2ª rodada (15 dez 2026): D1, D2, D3 e o "Excluir" da linha

Conferido na develop `0358c30b` (inclui os PRs 916 a 921), stack local na `giro/`, relógio em 07 out, Mariana (API e tela em Edge, 1440px, e o diálogo no celular de 390px). Planilhas novas: `r2-base.csv`, `r2-completar.csv`, `r2-excluir.csv` (clientes) e `r2-veic.csv`, `r2-mini0..2.csv` (veículos). A `t-542-qa` está sobre a develop atual (1 commit meu à frente).

| Item | Resultado | O que vi |
| --- | --- | --- |
| **D1** · lista de importações | **corrigido** | `GET /api/importacoes/?tipo=veiculos` não traz mais `cancelada`. Fiz 24 envios seguidos, cada um cancelado: a lista continuou com as concluídas e desfeitas, a importação aberta ficou em primeiro e a planilha nova (`lote-honda-dezembro.csv`) apareceu em primeiro. Na tela de veículos, "Importações anteriores" agora lista as anteriores (concluída, desfeitas e a linha "frota-moto-rapida.xlsx · na implantação" de 07 out, CA-542-23, que aparece como "Desfeita: Nenhum veículo saiu."; não investiguei por que esse registro do banco local está desfeito) e o envio leva à conferência. Ao reabrir `/clientes/importar` com uma planilha aberta, a tela retoma a conferência dela. |
| **D2** · auditoria | **corrigido** | Os eventos saem como "Enviou uma planilha de clientes", "Conferiu a planilha de clientes", "Começou a importar a planilha de clientes", "Importou 3 clientes", "Pediu para desfazer a importação de clientes", "Desfez a importação de clientes" (com "3 clientes saíram." no detalhe) e "Descartou a planilha de veículos" ("Nada foi importado."). O "Completar" grava "Editou o cliente · Importação de planilha", sem `cnh_hash` em nenhum evento. |
| **D3** · frase do desfazer | **corrigido** | `completar` de 3 cadastros, importar e desfazer: `desfeita.frase` = "3 cadastros voltaram ao que eram." (`sairam: 0`, `completados_desfeitos: 3`), na importação e na lista da tela ("Desfeita: 3 cadastros voltaram ao que eram."). Importação que criou 3 clientes: "3 clientes saíram." A que fez as duas coisas: "53 clientes saíram e 3 cadastros voltaram ao que eram." |
| **Excluir** · diálogo | passa | Desktop e celular: "Excluir a linha N da importação?", "Ela não entra no cadastro e não volta para esta importação.", botões "Voltar" e "Excluir". "Voltar" não exclui. A palavra "Ignorar" não aparece em nenhuma tela. Toda linha ainda não importada tem "Editar · Excluir" (pronta, com erro, já é cliente). |
| **Excluir** · contagens | passa | Clientes: de "Todas · 5" para "Todas · 4" e depois "Todas · 3"; "Prontas", "Com erro" e "Já cadastrados" acompanham, e o botão e o resumo passam de "Importar 3 clientes" para "Importar 2 clientes". Veículos: "Todas · 4" para "Todas · 3". A API devolve `ignoradas` e tira a linha de `linhas`. |
| **Excluir** · repetida volta a pronta | passa | Clientes: excluir a linha 2 (CPF original) deixa a linha 3 ("CPF repetido na linha 2") como "pronto". Veículos: excluir a linha 2 deixa a 3 (chassi repetido) e a 4 (placa repetida) prontas. Ao importar, entrou só a "Rita Repetida"; a excluída não entrou. |
| **Excluir** · linha "já é cliente" | passa | Excluí a linha da "Xenia" (cliente existente, com "Completar" marcado) pela tela e pela API real: o cadastro dela ficou igual (nome e e-mail antes e depois). Depois de importar o resto, continuou igual. |
| **Excluir** · permissão e estado | passa | Gerente e vendedora: 403 em `POST .../linhas/N/ignorar/`. Importação já concluída: 409 `linha_fechada` ("Esta linha não pode mais ser mudada."). Linha com erro excluída ("CPF inválido") sai da conta de erros. |

### Achados novos da 2ª rodada (nenhum trava)
- **N1 (baixo) · "Cliente: excluir" na auditoria.** Ao desfazer uma importação de clientes, os eventos de cada cliente que saiu aparecem na auditoria como "Cliente: excluir", sem detalhe. É o mesmo tipo de rótulo cru do D2, em outro evento (`cliente.excluir`). Esperado: "Excluiu o cliente", com o motivo "Importação desfeita", como o "Editou o cliente · Importação desfeita" já faz. Reprodução: importe `r2-base.csv`, desfaça e abra `GET /api/auditoria/eventos/?limite=20`.
- **N2 (nit) · erro fica na linha excluída.** Na API, a linha excluída com erro continua com `erros: [cpf_cnpj]` e `status: ignorada`. Não aparece na tela nem entra na conta; só vale saber se alguém ler o JSON.
- **N3 (nit) · concordância.** No resumo da tela, "1 cliente novo entram com o cadastro incompleto" (singular com verbo no plural).

Capturas em `tarefas/handoffs/anexos/T-542/`: `r2-cli-dialogo.png`, `r2-cli-depois-excluir.png`, `r2-cli-ja-cliente-excluida.png`, `r2-cli-celular-dialogo.png`, `r2-vei-inicio.png`, `r2-vei-dialogo.png`, `r2-vei-depois.png`.

Resíduos desta rodada: as planilhas de teste foram canceladas ou desfeitas; ficam no banco local clientes e veículos excluídos (marcados, sem dados pessoais) e as importações `desfeita` e `cancelada` dos testes.

## Lacunas e o que ficou no ambiente

- Suporte Giro (CA-542-02), retirada recusada (CA-542-20), plano Essencial (CA-542-22), assistente de uma empresa nova com os resumos das duas abas (CA-542-27) e o e-mail do cliente importado (CA-542-29): não conferi. Os testes de aceitação do backend (`test_t542_importacao.py`) cobrem os mesmos critérios; não os rodei.
- Telas de veículos pela interface: bloqueadas pelo D1 (conferência só pela API). Telas de clientes: 1440 px e 390 px, sem rolagem lateral no celular.
- A numeração "linha 6" dos critérios corresponde à sexta linha de dados; a API e a tela numeram contando o cabeçalho (linha 7). Vale deixar dito no critério.
- **Resíduos no banco local:** 1 veículo (ZYA1B01, importado e fora do prazo de desfazer), 1 veículo com despesa (ZQE4N14, "ficou" no desfazer), 3 clientes de teste (Xavier, Yara e Zeca Completa Teste) e várias importações canceladas. Não atrapalham outras conferências, mas o `make seed` não os apaga.
- O relógio ficou em 07 out de novo. As sessões caíram duas vezes (recriar o backend e trocar o relógio).

## Planilhas usadas

`lote-honda-dezembro.csv` (24 linhas: 22 prontas, 2 erros), `clientes-indicacoes.csv` (58 linhas, conforme o critério), `veiculos-extras.csv` ("Nº Chassi", "ANO FAB/MOD", placa e chassi repetidos, placa da frota, ano em branco, colunas LOJA/TABELA), `veiculos-antiga.csv` (`km`, `documento`), `clientes-extras.csv` (INDICOU, "CPF do cônjuge", "RG", "Chave PIX", observação longa, CPF repetido), `base.csv` e `completar.csv` (completar o cadastro), `veiculos-70.csv` (limite do plano), `clientes-5000.csv`. Os arquivos ficam fora do repositório (gerados por script na pasta de rascunho do QA). Capturas em `tarefas/handoffs/anexos/T-542/`.
