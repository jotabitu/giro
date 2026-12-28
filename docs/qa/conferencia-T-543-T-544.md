# Conferência da T-543 e da T-544 · 1ª e 2ª rodadas (a 2ª está no fim)

**Data:** 26 dez 2026 (relógio simulado em 07 out) · **Base:** stack local da cópia principal, `develop` + #942 (inclui o #933) · **Critérios:** `docs/qa/criterios/T-543.md` e `T-544.md` · **Quem:** QA, como Mariana (administradora) na tela e na API; Bruna e Rodrigo na API até o limite de login por IP travar (cerca de 50 min). Capturas em `tarefas/handoffs/anexos/T-543/` e `T-544/` (arquivos `qa-*`, 1440 e 390 px). Nenhum código nem a stack foram alterados; os dados que criei (VEN-0002 a VEN-0006, LOC-2866, os dois modelos de contrato) ficaram na base local.

## Ambiente: diferenças do seed
- O host é `motorapida.localhost`, não `moto-rapida`.
- O seed local só tem a VEN-0001. Não há VEN-0177, RTA-2C55 nem SAK-1D39 livre (está `alugada`). Montei os casos por API com outros veículos e os mesmos números (preço de tabela R$ 22.900,00 digitado, 8%).
- Não havia modelo de contrato de compra e venda nem de locação com compra publicado. Conferi as recusas `IMP-04` e `LOC-16` antes e publiquei os dois (modelos prontos) como Mariana.
- O caixa de 07 out está `fechado_sem_conferencia`, então não há como baixar a entrada em dinheiro (ver "Não conferi").

## Defeitos

### D1 · BLOQUEANTE (corrigido no #949, conferido na 2ª rodada) · A Nova venda e o detalhe da venda com compra quebram a tela
"Locação com intenção de compra" + um veículo + condições na Nova venda, e o detalhe de qualquer venda com compra (`/vendas/4`), caem em "Runtime TypeError: pct.replace is not a function" (`frontend/src/lib/precos-veiculo.ts:146`, `textoDosJuros`, chamado de `ParcelaNasPeriodicidades`, `components/vendas/CondicoesDaCompra.tsx:32`).
- **Causa:** `calculo.compra` (simulação e detalhe) devolve `juros_mes_pct`, `meses_do_prazo`, `taxa_periodo_pct`, `margem_sobre_pago_pct`, `pago_sobre_recebe_pct` e `lucro_sobre_recebe_pct` como número (1, 24, 0.23, 28.76). O contrato (`docs/api/vendas.md`) e a tela esperam texto com 2 casas ("1.00", "28.76"). Na venda normal (`calculo.parcelamento`) vêm como texto e a tela funciona.
- **Reprodução:** Mariana, `/vendas/nova`, "Locação com intenção de compra", Escolher DNK-9C20, preencher parcelas, entrada e juros; ou abrir `/vendas/4`. Capturas: `T-543/qa-nova-venda-compra-preenchida-desktop.png`, `qa-venda-locacao-compra-desktop.png`.
- **Efeito:** a tela inteira da locação com compra (CA-543-28 a 39, na tela) não funciona. Pela API, tudo passa.
- **Dono:** Backend (serializar como texto, como no contrato) ou Frontend (aceitar número).

### D2 · Detalhe (corrigido no #949) · Texto de desligar a chave está antigo (CA-543-41)
`GET /api/regras-de-negocio/` traz "A Nova locação deixa de oferecer a locação com intenção de compra, e os planos de compra dos veículos ficam guardados. ...". O critério pede "A Nova venda deixa de oferecer a locação com intenção de compra. As locações desse tipo já confirmadas continuam até o fim, com as parcelas, a quitação e a venda.". Também a explicação da chave diz "Cada locação desse tipo também aparece em Vendas."
- **Dono:** Backend (texto vem da API).

### D3 · Detalhe (corrigido no #949) · Faixa da Vitrine diz "2 de 6 veículos à venda aparecem no site" (CA-543-24)
O critério pede "2 de 12 veículos do mostruário aparecem no site". "à venda" é o texto do estado que acabou. (O 6 é o que o mostruário tem hoje: só 6 vendáveis com valor de venda.)
- **Dono:** Frontend/Backend, conforme de onde vem o texto.

### D4 · Detalhe (corrigido em parte no #949, ver 2ª rodada) · Rótulos crus na auditoria
Eventos da T-543 saem como "Veículo: reservar para venda", "Veículo: soltar da venda", "Contrato: gerar". A leitura da auditoria é do administrador (mesmo tipo do D2 da T-542).

### D5 · Observação · Ordem das recusas de "No site"
Veículo sem valor de venda e sem foto (DRG-4P73) responde "Envie uma foto do veículo antes de colocá-lo no site.". O critério lista primeiro "Informe o valor de venda do veículo antes de colocá-lo no site.". Não consegui testar o caso só sem valor (não há como enviar foto pela API sem multipart; fica para a 2ª rodada).

### D6 · Observação · Veículo volta com motivo antigo
Depois do cancelamento da LOC-2867 (venda com compra), o DNK-9C20 volta `disponivel` com `motivo_status` "Cancelamento da LOC-2867". Só texto; confirmar se é esperado.

## T-543 · resultado por critério

| CA | Resultado | O que vi |
| --- | --- | --- |
| 01 | passou | `vendavel=true`: 60 = 28 disponíveis + 25 indisponíveis + 7 em manutenção; nenhum alugado, reservado, vendido ou baixado; 409 `VEN-01` "Este veículo está alugado na LOC-2791." e "...reservado na LOC-2857." Sem veículo `em_movimentacao` na base |
| 02 | passou | NQU-7I66 (indisponível "sem preço", valor de venda R$ 9.000,00): proposta aceita (VEN-0003); ficha: "A tabela de preços desta moto não está preenchida. Preencha para alugar." Não conferi a recusa `VEI-15` nem a troca `LOC-09` |
| 03 | não conferi | VEN-0002 aberta no CDL-0B10; falta ver o aviso na Nova locação (2ª rodada) |
| 04 | passou | VEN-0006: preparar assinatura → CB `reservado` "Reservado na VEN-0006" (Frota e ficha, fora do `vendavel`); cancelar assinatura → `disponivel`; eventos gravados. Fora da Nova locação não conferi |
| 05 | em parte | só `IMP-04` e os textos `alugado`/`reservado` da criação. Os 6 textos da assinatura ficam para a 2ª rodada |
| 06 | não conferi | exige venda `vendida` cancelada |
| 07 | passou | `simular` sem valor: "Este veículo não tem valor de venda. Informe o preço de tabela na proposta."; ficha mostra o aviso (captura `qa-ficha-sem-valor-*`); interessado registrado; enviar: 400 "Informe o preço de tabela." |
| 08 | em parte | Mariana: aceita; vistoriador: 403. Falta Bruna/Rodrigo no mesmo caso e vendedora de outra pessoa |
| 09 | passou | VEN-0002 com R$ 12.480,00 gravou o valor de venda do CDL-0B10; evento `veiculo.precos_salvar` (Bruna, `venda: VEN-0002`, `origem: venda`, de nulo para 1248000, `VEI-17`) |
| 10 | passou | preço da VEN-0002 mudou para R$ 12.900,00; o veículo ficou R$ 12.480,00; nova venda: preço travado R$ 12.480,00 |
| 11 | passou | 8%: desconto R$ 998,40, preço final R$ 11.481,60, vai para aprovação; pedido do gerente e detalhe: "Preço de tabela digitado por Bruna Alves" |
| 12 | passou | valor de venda do veículo mudado para R$ 13.000,00 pela Mariana; a venda ficou R$ 12.480,00 |
| 13 | em parte | referência mandada na edição e na tela de preços não grava. Não vi o valor da rotina (nenhum veículo tem preço da FIPE; a rotina não rodou na base local) |
| 14 | em parte | textos "escolher_versao" (administrador/gerente e vendedora), "aguardando" ("A referência FIPE chega na próxima atualização, feita de madrugada.") passaram. Sem veículo com referência digitada nem de dois meses atrás |
| 15 | passou | ficha de PVE-1A07: desktop, topo só "Editar", painel "Ações" com Movimentar, Transferir, Oficina, "Dar baixa", "Excluir" no fim; celular, "Mais ações" tem Editar e Dar baixa. Sem "Colocar à venda" nem "Voltar para a frota" em nenhuma tela. Rotas antigas: não testei |
| 16 | passou (Mariana) | texto do diálogo bate (`qa-excluir-com-historico-desktop.png`). Falta o do Rodrigo |
| 17 | passou (API) | 409 `VEN-10` "Este veículo tem uma venda em andamento (VEN-0002)."; o complemento "Encerre ou marque..." vem da tela (teste de unidade), não olhei o diálogo |
| 18 | em parte | tela de preços sem o bloco da locação com compra; "Valor de venda: Opcional. É o preço de tabela da venda." A referência FIPE ao lado não apareceu (veículo sem referência) |
| 19 | passou | os 12 migrados estão `disponivel` com "Aluguel desativado", contam em "Disponível" na Frota, sem chip "À venda"; PVE-1A07 no site, PVF-2B18 em destaque. Eventos do Sistema: não conferi |
| 20 | passou | PVG-3C29: ligar o aluguel (`aluguel_ligado: true`) mantém `disponivel` e valor de venda. Não vi na Nova locação |
| 21 | passou | nenhum dos termos aparece em Início, Frota, Vendas, Marca e ficha (desktop e celular); API de veículos sem `a_venda_desde`, `dias_em_estoque`, `parado`. Não conferi o início do Rodrigo nem o `Dashboard-Mobile` |
| 22, 23 | não conferi | rotina das 07:00 e ocupação |
| 24 | em parte | topo e ordem certos ("Entram aqui os veículos livres com valor de venda..."); a faixa diz outra coisa (D3) |
| 25 | não conferi | exige locação do PVF-2B18 |
| 26 | em parte | D5 |
| 27 | não conferi | formulário público |
| 28 | passou (API) | modalidade muda e limpa (venda ↔ compra), mantém veículo, cliente, preço; funil conta; a tela: D1 |
| 29 | passou (API) | TBC-5H21, 4 periodicidades (730 × 27,19; 104 × 191,01; 52 × 382,39; 24 × 830,39), financiado 14.900, recebe 17.768,96, juros 1.868,96, lucro 3.968,96, margem 28,76 (Mariana e Rodrigo); Bruna sem custo, lucro e margem |
| 30 | em parte | digitado R$ 170,00 → 1,46% e texto de confirmação certos; "A parcela não cobre o preço final." certo. Falta enviar sem e com confirmação |
| 31 | não conferi | exige a CG livre |
| 32 | passou (API) | 8%: preço final R$ 14.628,00, financiado R$ 13.628,00, precisa de aprovação |
| 33 | não conferi | PDF e e-mail |
| 34 | passou (API) | VEN-0004 → LOC-2866 `aguardando_retirada`, intenção de compra, Lucas, TBC-5H21 `reservado` "Reservado na LOC-2866", Bruna, sem contrato de compra e venda nem conta da entrada da venda. Passos da tela: D1 |
| 35 | em parte | `LOC-16` 422 (antes de publicar), "já foi gerada" 409, `LOC-18` 409 |
| 36 | em parte | lista "Aguardando retirada · LOC-2866"; editar 409 `VEN-29` com o texto certo. `AUT-19` não conferi |
| 37 | passou | LOC-2867 cancelada → VEN-0005 `perdida` "Locação LOC-2867 cancelada antes da retirada"; veículo volta `disponivel` (D6) |
| 38, 39 | não conferi | exigem a retirada (vistoria de saída) |
| 40 | em parte | Nova locação sem o tipo "Com intenção de compra" (captura `qa-nova-locacao-*`); falta a recusa da API e o rascunho antigo |
| 41 | passou (API) | chave desligada: modalidades `mostrar: false`; criar, enviar e gerar locação 409 `LOC-18`; venda existente muda para "Venda normal". Texto da confirmação: D2 |
| 42, 43 | não conferi | exigem o plano Essencial (Pedalada) e o plano de compra antigo |
| 44 | em parte | migrado: `movimentar` permitido; reservado para venda: recusado "O veículo está reservado na VEN-0006." Não movimentei de fato |

## T-544 · resultado por critério

| CA | Resultado | O que vi |
| --- | --- | --- |
| 01, 02 | passou | seção "Pagamento" com "À vista" e "Entrada + parcelas"; campos periodicidade, parcelas, entrada, juros, modo, parcela, sem adicional nem caução; adicional e caução mandados são ignorados |
| 03 | em parte | juros em 0,00% (`parcelamento.juros_mes_pct`); não vi o campo vazio na tela nem a ausência nas configurações |
| 04 | não conferi | |
| 05 | passou | 12 × R$ 1.339,00; 52 × R$ 309,00; total R$ 21.068,00; juros R$ 0,00 |
| 06 | passou | 365 diárias: R$ 44,02 e a última R$ 44,72 (soma R$ 16.068,00) |
| 07 | passou | mensal 12 × 1.427,62 (total 22.131,44, juros 1.063,44); semanal 52 × 328,19 (22.065,88; 997,88); 12,68% ao ano |
| 08 | passou | diárias 365 × 46,71, semanais 52 × 328,19, quinzenais 26 × 657,14, mensais 12 × 1.427,62 (tela e API) |
| 09 | passou | 2 e 1000 aceitas; 1 e 1001: "Use de 2 a 1000 parcelas." |
| 10 | passou | entrada 0 aceita; R$ 21.068,00: "A entrada tem que ser menor que o preço final." |
| 11 | passou | R$ 400,00 recusado ("A parcela não cobre o preço final."); R$ 405,16 aceito; R$ 450,00: 1,76% ao mês, 23,29% ao ano, total R$ 23.400,00, juros R$ 2.332,00, aviso e texto da caixa certos |
| 12 | em parte | 8% vai para a aprovação (VEN-0006); 5% com 3%: sem aprovação e com confirmação (simulação) |
| 13 a 15 | não conferi | exigem Bruna (travada) |
| 16 | passou (API) | TBC-5H21, R$ 1.000,00, 104 semanais, 1%: parcela R$ 161,24, total R$ 17.768,96, juros R$ 1.868,96, lucro R$ 3.968,96, margem "28.76" para Mariana e Rodrigo; Bruna sem as chaves. Tela: não conferi |
| 17 | passou (API) | 14% de desconto: "Preço final abaixo do que foi pago: o lucro vem só dos juros."; só para quem vê o custo |
| 18 a 20 | não conferi | exigem a venda concluída |
| 21 | em parte | VEN-0006: conta da entrada de R$ 5.000,00 vence hoje; assinada (link público); falta pagar. O caixa do dia está fechado (ambiente) |
| 22 | não conferi | régua e atraso |
| 23 | passou (previsto) | comissão R$ 632,04 prevista e no resumo; vendida: não conferi |
| 24 | passou | lista e resumo: "entrada + 52× semanais de R$ 328,19"; o cartão do resumo mostra Juros e Total a prazo certos (`T-544/qa-venda-entrada-parcelas-desktop.png`) |
| 25 a 27 | não conferi | venda de antes, PDF e contrato |

## 2ª rodada (depois que o limite de login passar)
Bruna e Rodrigo: CA-543-05 (os 6 textos), 08, 16 (Rodrigo), 30, 35 (cadastro e cliente bloqueado); CA-544-13, 14, 15, 20, 24 (sem entrada). Pedidos ao Orquestrador: reabrir o caixa do dia ou andar o relógio para a entrada, rodar a rotina da FIPE e um veículo com foto.

---

# 2ª rodada · stack com develop + #942 + #948 + #949

Bruna e Rodrigo voltaram a entrar (o limite por IP passou); a sessão da Mariana segue por renovação. O FIPE da rotina rodou (provedor falso). Dados criados nesta rodada: VEN-0007 a VEN-0015 (VEN-0014 = id 16), LOC-2868 e LOC-2869, MOV-0001 e a retirada da LOC-2866.

## Os defeitos da 1ª rodada
- **D1 corrigido.** `calculo.compra` agora manda texto ("1.00", "24.00", "0.23", "28.76"). A Nova venda com compra a 1440 e a 390 px, com veículo e condições preenchidos, mostra a comparação das 4 periodicidades (Semanais 104 × R$ 171,95 etc.) e o resumo sem erro; o detalhe da VEN-0004 e da VEN-0007 abre (`qa-nova-venda-compra-preenchida-*`, `qa-venda-compra-detalhe-*`). Os "passos" da venda são "Negócio", "Documentos" e "Locação".
- **D2 corrigido:** "A Nova venda deixa de oferecer a locação com intenção de compra. As locações desse tipo já confirmadas continuam até o fim, com as parcelas, a quitação e a venda.".
- **D3 corrigido:** "2 de 6 veículos do mostruário aparecem no site · 1 contato nos últimos 7 dias".
- **D4 só em parte.** Saíram os rótulos da reserva do veículo. Continuam crus: "Veículo: referencia fipe rotina" (sem acento, da rotina nova), "Contrato: enviado", "Contrato: assinado" e "Contratos: contrato assinado" (também duplicado).
- **D5 e D6** seguem como estavam (D5 sem como testar o caso só sem valor).

## Defeito novo
### D7 · Detalhe · A referência FIPE na tela de preços sai sem o mês
Com o PVE-1A07 já com a referência da rotina, a API manda `rotulo: "Referência FIPE · outubro de 2026"`, mas a tela de preços mostra "Referência FIPE: R$ 15.330,00" e a ficha, "Referência FIPE R$ 15.330,00", sem "· outubro de 2026" (CA-543-13). A referência fica ao lado do "Valor de venda", só para leitura, e não há campo para digitá-la (conferido). Captura: `T-543/qa-fipe-precos-desktop.png`.

## Resultado dos critérios que ficaram abertos

| CA | Resultado | O que vi |
| --- | --- | --- |
| 543-03 | passou | ficha do CDL-0B10 com a VEN-0002 aberta: "Este veículo tem a venda VEN-0002 em andamento."; o veículo segue `disponivel` |
| 543-05 | passou | 409 `VEN-01` com o texto certo: "Este veículo está na oficina. Prepare a assinatura depois da OS."; "...está em movimentação. Prepare a assinatura depois da chegada."; "...reservado na VEN-0006."; "...alugado na LOC-2791."; "...reservado na LOC-2857."; vendido: "Este veículo não pode mais ser vendido." A venda continua aberta |
| 543-06 | não conferível | a rota de cancelar a venda não existe (`acoes.cancelar` é falso até a `VEN-07` da fase 2) |
| 543-08 | passou | Mariana e Rodrigo digitam o preço de tabela (simulação); vistoriador 403 |
| 543-13 | passou menos D7 | referência da rotina no veículo; mandar `referencia_fipe_centavos` na edição ou nos preços não grava |
| 543-16 | passou | texto do Rodrigo: "...o administrador desativa o aluguel dela em Planos e preços. ... peça a baixa ao administrador (perda total, roubo ou sucata)." |
| 543-28 | passou | modalidade muda em `proposta`; mudar para "Venda normal" limpa as condições (`condicoes_compra: null`) e mantém veículo, cliente e preço; a tela mostra "Condições da locação com compra" no lugar do "Pagamento" |
| 543-30 | passou | R$ 170,00: 1,46%; enviar sem confirmar: 409 `VEN-30`; com `confirmar_juros`: enviada e evento `venda.confirmar_juros` (Bruna, hora, `VEN-30`) |
| 543-34 | passou | na tela (VEN-0007): "Gerar locação" → LOC-2868, "Aguardando retirada · LOC-2868" e "Ver locação" |
| 543-35 | passou | `LOC-16`, `LOC-18`, `CLI-03` (com a lista de pendências, Xavier), `CLI-05` ("O cliente está bloqueado e não pode comprar.", Rafael), `APR-01`, "A locação desta venda já foi gerada." |
| 543-38 | passou | LOC-2866 retirada (vistoria de saída pela tela e retirada pela API): VEN-0004 vira `vendida` em 07 out com R$ 15.900,00, etiqueta "Locação com compra", TBC-5H21 `alugado`; as vendidas do mês contam a venda; sem comissão de venda |
| 543-39 | passou | 8% aprovado: preço final R$ 14.628,00 (financiado R$ 13.628,00, parcela R$ 177,25); LOC-2869 retirada → VEN-0014 `vendida` com R$ 14.628,00, e o resumo do mês soma esse valor |
| 543-40 | passou | `POST /api/locacoes/` com `intencao_compra`: 409 `LOC-16` "A locação com intenção de compra agora começa em Vendas. Mude para Comum ou descarte este rascunho." (a Nova locação não mostra o tipo; não abri o rascunho antigo) |
| 543-44 | passou | SUD-7S46 (migrado) movimentado: `em_movimentacao`; o veículo reservado para venda: 409 `MOV-03`; o vendido: "Veículo vendido não se movimenta." |

| CA | Resultado | O que vi |
| --- | --- | --- |
| 544-04 | em parte | trocar para "À vista" limpa o parcelamento (`parcelamento: null`, "Pix à vista"); voltar para "Entrada + parcelas" sem mandar os campos responde 400 (campos vazios, como o critério); não vi os juros em 0,00% na tela |
| 544-12 | passou | 5% com 3,00%: sem aprovação, exige a confirmação dos juros (409 `VEN-30`); 8% vai para aprovação em qualquer forma |
| 544-13 | passou | sem confirmar: 409 `VEN-30` com o texto e "Entendo e confirmo os juros de 1,76% ao mês"; confirmada: enviada, e a auditoria grava `venda.confirmar_juros` (Bruna, data e hora, regra `VEN-04`, juros 1,76% no detalhe). Vale na criação com pedido de aprovação e no "Preparar assinatura" |
| 544-14 | passou | em `negociacao`, a parcela mudou para R$ 470,00 (2,52%): confirmação apagada; preparar sem confirmar: 409; reenviar com os mesmos juros não pede de novo |
| 544-15 | passou | 1,00% ao mês: enviar sem confirmação (VEN-0015) |
| 544-18 | passou | concluídas em 07 out: semanal 52 (1ª 14 out 2026, 52ª 06 out 2027), quinzenal 26 (21 out; 06 out 2027), mensal 12 (07 nov; 07 out 2027), diária 365 (08 out; 07 out 2027); somas exatas em R$ 16.068,00 (sem entrada: R$ 22.900,00) e a diferença na última. Não conferi o 31 jan |
| 544-19 | passou | VEN-0008: 52 contas "Parcela 1 de 52" a "Parcela 52 de 52", origem "VEN-0008", detalhe "3 de 52 parcelas"; texto da conclusão: "As 52 parcelas estão em Contas a receber, a comissão de R$ 632,04 foi lançada e o veículo saiu da frota de locação.". A lista mostra só as 3 do mês (período padrão), não é defeito |
| 544-20 | passou | sem entrada (R$ 450,00 semanais, 1,76%): "Preparar assinatura" não cria conta da entrada; ao assinar, a venda vira `vendida` na hora, o CB fica `vendido`, nascem as 52 parcelas e a comissão fica R$ 632,04 (no preço final de R$ 21.068,00) |
| 544-23 | passou | comissão R$ 632,04 (3%) sobre o preço final; o valor da venda é R$ 21.068,00 |
| 544-24 | passou | "52× semanais de R$ 450,00" (sem entrada) e "entrada + 52× semanais de R$ 328,19" na lista, no detalhe e no resumo |

## Ainda não conferi
- **CA-544-21 e 22:** estavam bloqueados pelo relógio simulado em 07 out (caixa `fechado_sem_conferencia`, 409 ao abrir). Com a stack na data real, o 21 passou e o 22 passou em parte; ver "Rodada na data real (27 dez 2026)" no fim.
- **CA-544-25 a 27:** PDF, e-mail e texto do contrato, e a venda de antes (o seed não tem a VEN-0177).
- **CA-543-02** (troca de veículo `LOC-09`), **04** (sair da Nova locação), **22, 23, 25, 27, 31, 33, 36** (`AUT-19`), **37 pela tela, 41 pela tela, 42** (plano Essencial: preciso do código de 2 etapas do administrador da Pedalada), **43**, e o detalhe de **D5**.

## 3ª passada (mesmo dia)

| CA | Resultado | O que vi |
| --- | --- | --- |
| 543-42 | passou | Pedalada (Essencial), como o administrador (código de 2 etapas): `GET /api/vendas/modalidades/` responde 403 `PLT-12` "Seu plano não inclui Vendas e comissões." (a Nova venda nem existe, então não há "Modalidade"); `GET /api/regras-de-negocio/` volta com `regras: []`, sem a chave. Não conferi a locação com compra já confirmada seguir até o fim nem a volta ao Profissional |
| 544-27 | passou | PDF do contrato assinado, texto de pagamento: com entrada (VEN-0006) "entrada de R$ 5.000,00 e 52 parcelas semanais de R$ 328,19, a primeira 7 dias depois da conclusão da venda, com juros de 1,00% ao mês (12,68% ao ano), total a prazo de R$ 22.065,88."; sem entrada e a 2,52% (VEN-0008) "52 parcelas semanais de R$ 470,00, a primeira 7 dias depois da conclusão da venda, com juros de 2,52% ao mês (34,80% ao ano), total a prazo de R$ 24.440,00.". Não conferi o modelo antigo com `{{venda.entrada}}` e os outros marcadores nem o contrato sem juros |
| 544-25, 26 | não conferi | a proposta (PDF e e-mail) só sai pelo link público, desligado na stack local (`proposta_publica_desligada`), e não há como baixar o PDF pela API; o seed não tem a VEN-0177 de antes. Para ler o e-mail, preciso do registro do envio no log do backend (o Orquestrador pode copiar) |

## CA-544-26 · PDF e e-mail da proposta (material gerado pelo Orquestrador com o serviço `vendas/envio.py`, VEN-0006 em 07 out)

| CA | Resultado | O que vi |
| --- | --- | --- |
| 544-26 | passou | PDF (lido com `pdftotext`) e HTML trazem: preço de tabela R$ 22.900,00; desconto "8,00% · R$ 1.832,00"; preço final e "Preço à vista" R$ 21.068,00; entrada R$ 5.000,00; "52 parcelas semanais de R$ 328,19"; 1ª parcela "7 dias depois da conclusão da venda"; juros "1,00% ao mês (12,68% ao ano)"; total a prazo R$ 22.065,88; validade 14/10/2026 e atendimento "Bruna Alves · Filial Centro". O e-mail: assunto "(marca): proposta da VEN-0006" (o Orquestrador disse que "(marca)" é o nome da locadora) e corpo "Moto Rápida: proposta de venda da Honda Biz 125 (VEN-0006), por R$ 21.068,00. ... vale até 14/10/2026." Não conferi as variações: sem juros (linha de 0,00%) e sem entrada (linha fora) |
| 544-25 | não conferi | o seed não tem a VEN-0177 de antes da T-544 |

Observação: a "Forma de pagamento" do PDF diz "Entrada e parcelas semanais, por boleto ou Pix"; o critério não pede esse texto, só confirmo que está de acordo com a venda.

## Reconferência do D4 (auditoria, backend reiniciado com o #949 atualizado)
Gerei eventos novos (VEN-0015: preparar assinatura, copiar link, reenviar, assinar, concluir; VEN-0016: gerar locação e cancelar a locação) e li em `GET /api/auditoria/eventos/`.
- **Corrigidos:** "Reservou o veículo GGK7E40 para a VEN-0015", "Gerou o contrato da VEN-0015", "Contrato da VEN-0015 enviado para assinatura", "Reenviou o contrato", "Copiou o link para assinar o contrato", "O cliente assinou o contrato da VEN-0015", "Assinatura do contrato da VEN-0015: link entregue por cópia", "Venda VEN-0015 concluída", "Vendeu o veículo GGK-7E40", "Marcou como perdida a venda VEN-0016".
- **Ainda crus** (mesmo tipo, de outras ações do mesmo fluxo): "Veículo: disponivel" (ao cancelar a LOC-2870; também "Veículo: alugado" e "Veículo: reservado" nas retiradas e reservas de locação), "Vistoria: iniciar saida", "Vistoria: concluir saida", "Locação LOC-xxxx: vistoria saida", "Venda VEN-xxxx: gerar locacao" e "Venda VEN-xxxx: concluir da locacao" (estes três vistos antes do reinício; não regerei).
- **Rotina da FIPE:** "Veículo: referencia fipe rotina" não foi reconferido; o evento só nasce quando a rotina roda de novo.

## Rodada na data real (27 dez 2026)

A pedido do dono, a stack saiu da data simulada (07 out) e a API responde no dia real. Abri o caixa de hoje com Rodrigo (troco R$ 100,00, `FIN-07`) e refiz o que estava travado.

| CA | Resultado | O que vi |
| --- | --- | --- |
| 544-21 | passou | **Assinatura antes da entrada (VEN-0006, 52 semanais, entrada R$ 5.000,00):** com o contrato assinado e a entrada aberta, a venda ficou em `proposta`; paga a entrada em dinheiro (`conta_entrada` "Paga em 27 dez, 21:14 · Dinheiro"), virou `vendida` em 27 dez, comissão R$ 632,04, texto "Venda concluída. As 52 parcelas estão em Contas a receber, a comissão de R$ 632,04 foi lançada e o veículo saiu da frota de locação.". **Entrada antes da assinatura (VEN-0018, 12 mensais, entrada R$ 2.000,00):** a conta da entrada nasce ao preparar a assinatura e vence no dia ("Aguardando pagamento · vence hoje"); paga, a venda segue "Aguardando assinatura"; depois do aceite, `vendida` e comissão R$ 387,00 (3% de R$ 12.900,00). As duas ordens funcionam. |
| 544-22 | passou em parte | **Parcelas da VEN-0006:** 52 contas, "Parcela 1 de 52" a "Parcela 52 de 52", todas de R$ 328,19, vencimentos de 7 em 7 dias, a 1ª em 03 jan 2027 (7 dias depois da conclusão, como a 14 out depois de 07 out), a última em 26 dez 2027; soma R$ 17.065,88 (com a entrada, R$ 22.065,88 = R$ 21.068,00 + juros R$ 997,88). **Não conferi:** o lembrete na véspera, a cobrança no dia, D+3, D+7, o bloqueio do cliente em D+15 e a multa e os juros no valor do dia. As rotinas das 09:00 não deixaram evento hoje na auditoria, e as parcelas da VEN-0006 só vencem em 2027 (a lista de Contas a receber só mostra o mês). Sobra o atraso das parcelas antigas (ver "o que mudou por causa da data"). |

**O que mudou por causa da data (não é defeito):**
- As contas que criei com a data simulada em 07 out (LOC-2866/2869, VEN-0008 a VEN-0015) hoje estão `atrasada` há 80 dias ou mais (`dias_atraso` 79 a 81). Em `valor_hoje` o atraso vem 1, com multa de 2% e juros de R$ 0,02 numa parcela de R$ 62,73, porque a `FIN-03` conta a partir do dia seguinte ao dia em que a conta **nasceu**, e o carimbo de nascimento é do dia real (26/27 dez), não de 07 out. Nas contas do seed, de verdade antigas (LOC-2790, LOC-2841), `valor_hoje.dias_atraso` bate com `dias_atraso` (106 e 88). Caução e entrada da locação antes da retirada não cobram juros (`cobra_juros: false`), como manda a `FIN-03`.
- A lista de Contas a receber passou a mostrar 243 de 258 atrasadas, e a rotina avisa "6 parcelas atrasadas hoje" (`AUT-21`, acima de 5 vira um aviso só). Parcela vencida há mais de 7 dias não gera aviso, como a regra diz.
- Diego Martins (cliente da maior parte das vendas de teste) aparece `ativo` com a situação "Parcela atrasada". O bloqueio em D+15 (`CLI-05`) sai na rotina das 09:00, que ainda não rodou desde a mudança da data; não confirmo nem descarto até ela rodar.
- Os números de 07 out (caixa, gaveta R$ 281,00) não se aplicam mais à tela de hoje; o caixa de 07 out segue fechado sem conferência (aviso "Confira o caixa de 07/10").

**Reconferência do D4 na data real (#949 na stack).** Gerei os fluxos de novo (VEN-0017: locação com compra, gerar locação, vistoria de saída, pagamentos, retirada; VEN-0006: concluir pela entrada). Textos da auditoria:
- **Bons:** "Abriu o caixa com troco de R$ 100,00", "Registrou entrada de R$ 5.000,00 no caixa" (detalhe "Diego Martins · VEN-0006 · entrada"), "Entrada da VEN-0006 paga", "Venda VEN-0006 concluída" (detalhe "Contrato assinado e entrada paga"), "Vendeu o veículo AXG-6M53", "Criou a venda VEN-0017", "Criou a locação LOC-2871" (detalhe "Gerada pela VEN-0017"), "Confirmou a locação LOC-2871", "Lançou a comissão", "Confirmou a comissão".
- **Ainda crus (código do evento no lugar do texto):** "Veículo: reservado" e "Veículo: alugado" (detalhes "Reserva da LOC-2871", "Retirada da LOC-2871"), "Vistoria: iniciar saida", "Vistoria: concluir saida", "Locação LOC-2871: vistoria saida", "Locação LOC-2871: primeiro pagamento", "Locação LOC-2871: retirada", "Venda VEN-0017: gerar locacao" e "Venda VEN-0017: concluir da locacao". Os detalhes dos dois últimos e o da retirada ("Retirada registrada à mão. Motivo: ... Faltava: assinatura do contrato") estão certos; o defeito é o resumo.
- **Detalhe menor:** "Registrou o pagamento da conta a receber" e "Criou a conta a receber" não dizem qual conta (sem detalhe nem código), e "Registrou o pagamento" vem sempre logo depois de "Registrou entrada de R$ X no caixa", que diz.
- **Rotina da FIPE:** sem evento hoje; a rotina não rodou desde a mudança da data.

**Outro detalhe visto na vistoria de saída da LOC-2871:** o painel lateral mostra "Período 27 dez a 24 dez · semanal" (104 semanais, 24 dez de 2028): sem o ano, o fim parece anterior ao começo.

**Depois de o Orquestrador rodar AUT-03, AUT-21 e a rodada da FIPE (27 dez):**
- **CA-544-22, bloqueio em D+15 (`CLI-05`, `AUT-03`): passou.** Diego Martins passou de `ativo` para `bloqueado`: motivo "atraso", "Conta com 80 dias de atraso desde 08/10/2026", `desbloqueia_sozinho: true`. A auditoria tem 53 eventos do sistema, entre eles 33 "Bloqueou o cliente" com o texto "Conta com N dias de atraso desde dd/mm/aaaa" (N de 63 a 88), de contas atrasadas há mais de 15 dias. O texto está em português e com a data.
- **CA-544-22, aviso de parcela atrasada (`AUT-21`): passou em parte.** O sino do Rodrigo ganhou "11 parcelas atrasadas hoje" (acima de 5 vira um aviso só, como na regra). Não conferi quais parcelas entraram nas 11, nem a regra "vencida há mais de 7 dias não avisa", porque não vejo a lista que a rotina usou.
- **Ainda sem conferir:** lembrete na véspera, cobrança no dia e a multa e os juros no valor do dia sobre parcelas de venda concluída na data real (as da VEN-0006 só vencem em 03 jan 2027). Os e-mails da régua não passam pela API que eu uso.
- **FIPE:** a rodada terminou com 0 pedidos (o provedor falso não tem o que buscar), então não nasce o evento "Veículo: referencia fipe rotina"; o rótulo dele não dá para conferir aqui.
- Efeito da data: os 33 bloqueios são o seed e as contas de teste de 07 out, não defeito.

## Reconferência do D7 (#942 atualizado, 27 dez 2026)
Veículo 83 (PVE-1A07, única referência da FIPE no seed local), como Mariana, 1440 e 390 px; capturas `T-543/qa-fipe-ficha-*` e `qa-fipe-precos-*`.
- **Ficha, desktop: corrigido.** "Referência FIPE · outubro de 2026 R$ 15.330" (na faixa com "Compra ago 2026" e "Valor de venda R$ 12.900").
- **Tela de preços, desktop e celular: continua o D7.** "Referência FIPE: R$ 15.330,00", sem "· outubro de 2026".
- **Ficha, celular: sem referência da FIPE** (nem a faixa Compra, Referência e Valor de venda). Já era assim na 1ª rodada, então não é regressão; é uma diferença entre desktop e celular, a confirmar com o Design System se a faixa devia existir no celular.
- O veículo 83 agora está `vendido` (VEN-0018, teste da entrada antes da assinatura), e o 84 e os demais não têm referência (a rodada da FIPE trouxe 0 pedidos); a conferência foi feita só no 83.

## Reconferência do resto do D4 (#949 atualizado, 27 dez 2026)
Fluxos novos: VEN-0021 (LOC-2872: gerar locação, vistoria de saída, pagamento das 3 contas, retirada com motivo) e VEN-0022 (LOC-2873: gerar locação e cancelar antes da retirada). Lidos em `GET /api/auditoria/eventos/`.

| Antes | Agora |
| --- | --- |
| "Veículo: reservado" | "Veículo PVF-2B18 reservado para a LOC-2873" |
| "Veículo: alugado" | "Veículo PVG-3C29 alugado na LOC-2872" |
| "Veículo: disponivel" | "Veículo PVF-2B18 disponível" (detalhe "Cancelamento da LOC-2873") |
| "Vistoria: iniciar saida" / "concluir saida" | "Iniciou a vistoria de saída da LOC-2872" / "Concluiu a vistoria de saída da LOC-2872" |
| "Locação LOC-xxxx: vistoria saida" | "Vistoria de saída da LOC-2872 registrada" |
| "Locação LOC-xxxx: primeiro pagamento" | "1º pagamento da LOC-2872 recebido" |
| "Locação LOC-xxxx: retirada" | "Retirada da LOC-2872 registrada" (detalhe com o motivo e "Faltava: assinatura do contrato") |
| "Venda VEN-xxxx: gerar locacao" | "Gerou a locação LOC-2873 da VEN-0022" |
| "Venda VEN-xxxx: concluir da locacao" | "Venda VEN-0021 concluída na retirada" (detalhe "Locação com intenção de compra") |
| "Registrou o pagamento da conta a receber" | "Registrou o pagamento da parcela 1 de 104 da LOC-2872", "...da caução da LOC-2872", "...da entrada da LOC-2872", cada um com "R$ valor · Dinheiro" |

**Resultado:** todos os rótulos do D4 que apareciam crus saem em português, com o código da venda, da locação ou da placa. O D4 está corrigido, menos o rótulo da rotina da FIPE ("Veículo: referencia fipe rotina"), que não dá para conferir porque a rodada trouxe 0 pedidos.

**Detalhe novo:** ao cancelar a LOC-2873, a auditoria ganhou 105 linhas idênticas "Cancelou a conta a receber" (detalhe "Cliente desistiu antes da retirada"), uma por parcela, sem dizer qual conta (as 104 parcelas e a caução ou entrada). Enche a lista e não ajuda a achar nada; um evento só ("Cancelou as 105 contas da LOC-2873") ou o rótulo da conta em cada linha resolveria.

**Clientes bloqueados nos testes:** Diego Martins e Lucas Ferreira, bloqueados pela régua em D+15, receberam 409 `CLI-05` "O cliente está bloqueado e não pode comprar." ao gerar a locação (confirma o bloqueio, `CLI-05`). Usei Vanessa Leitão e Tales Gondim nas vendas novas. As propostas VEN-0019 e VEN-0020, do Lucas, ficaram `perdida` (as marquei para liberar os veículos).

## Reconferência do cancelamento das contas (#949 atualizado, 27 dez 2026)
LOC-2874 (VEN-0023, Pop 110i, semanal, 104 parcelas), gerada e cancelada antes da retirada.
- **Corrigido:** cada conta cancelada tem a própria linha, com o nome da conta e o motivo no detalhe: "Cancelou a parcela 32 de 104 da LOC-2874" a "Cancelou a parcela 103 de 104 da LOC-2874", todas distintas, detalhe "Cliente desistiu antes da retirada". Li as 105 linhas da LOC-2874: 103 de parcela, "Cancelou a entrada da LOC-2874" e "Cancelou a caução da LOC-2874", todas com texto diferente. O Backend manteve uma linha por conta (AUD-01), então a lista continua longa (cerca de 105 linhas por locação de 104 parcelas); não é defeito, é o desenho.
- **"Parcela 103 de 104" (Pop), corrigido o que escrevi antes:** em **Contas a receber** as contas nascem como "Parcela 1 de 104" a "Parcela 103 de 104", mais "Caução" e "Entrada" (a 104ª de R$ 0,00 não é conta, `LOC-16`). Eu tinha escrito que a ficha da locação mostrava só "Última parcela R$ 0,00": **estava errado**. Eu só tinha visto esse texto no código (`CompraDaLocacao.tsx:165`) e no campo `ultima_parcela_centavos` da API; não tinha aberto a ficha de uma locação ativa. A seção **Pagamentos** da ficha da locação já tem a linha da parcela 104 (capturas `T-543/qa-loc-2872-parcela-104-*` e `qa-loc-2875-...`).

## Parcela 104 na ficha da locação (conferido na tela, 27 dez 2026)
Caminho: **Locações → LOC-2872 (ativa) ou LOC-2875 (aguardando retirada) → seção "Pagamentos"**; o resumo "Última parcela R$ 0,00" fica no cartão **Resumo** da mesma ficha. No detalhe da venda (`/vendas/26`, VEN-0023) só há o texto da caução ("Abatida só da última parcela. A sobra volta na quitação."), sem a linha da parcela.

| Tela | Antes de a caução entrar (LOC-2875) | Com a caução paga (LOC-2872) |
| --- | --- | --- |
| Pagamentos, desktop (tabela Parcela, Vencimento, Valor, Situação) | "104 · 17 dez · R$ 0,00 · será paga com a caução" | "104 · 17 dez · R$ 0,00 · paga com a caução"; linha da caução "Abatida na última parcela" |
| Pagamentos, celular | "Parcela 104 · será paga com a caução · Vence 17 dez · R$ 0,00" | "Parcela 104 · paga com a caução · Vence 17 dez · R$ 0,00" |

**Diferença para o texto do Produto ("Parcela 104 de 104 · R$ 0,00 · paga com a caução"):** o texto da situação confere nos dois estados. O que difere é o rótulo: a ficha mostra só "104" (desktop, sob a coluna "Parcela") ou "Parcela 104" (celular), sem o "de 104"; o "104" aparece no cabeçalho da seção ("2 de 104 parcelas pagas"). O vencimento sai "17 dez" sem o ano (é 17 dez 2028), o mesmo caso do período da vistoria. Não é a divergência que eu tinha descrito; é só o "de 104" e o ano. O "103 de 104" fica restrito a Contas a receber, onde a 104ª não existe como conta, e não precisa de aviso lá.

## Reconferência do #942 (D7, card Valores e período da vistoria), 28 dez 2026
Capturas `T-543/qa-d7-*`.
- **D7, tela de preços (`/veiculos/83/precos`), desktop e celular: corrigido.** "Referência FIPE · outubro de 2026: R$ 15.330,00".
- **Card Valores na ficha do veículo, celular: corrigido.** "Valores · Compra ago 2026 · R$ 11.200 · Referência FIPE · outubro de 2026 R$ 15.330 · Valor de venda R$ 12.900", com o aviso "Esta referência é de outubro de 2026 e não foi atualizada." (o desktop já estava certo na rodada anterior).
- **Período da vistoria de saída com o ano: não consegui conferir.** Hoje a Moto Rápida está `suspensa` (`GET /api/assinatura/`: `status: suspensa`, próxima fatura "Plano Completo · 22 out a 21 nov", vencida em 22 out). É efeito da data real, não defeito: a rotina da plataforma passou a empresa para suspensa depois do prazo da fatura. Com isso a API recusa qualquer escrita (403 \`empresa_sem_operacao\`) e a tela da vistoria abre só com "Sua empresa está sem operação no momento. Você pode ver e exportar os dados." e o botão "Voltar para a locação", sem o painel lateral (LOC-2871 e LOC-2875, desktop e celular). Para conferir, alguém da plataforma precisa regularizar a fatura da Moto Rápida (ou voltar o status para \`ativa\`); não mexo nisso.
- **Detalhe parecido, na ficha da locação (lida em modo leitura):** "Fim previsto 24 dez" sem o ano (LOC-2871, desktop e celular), que é 2028. É o mesmo problema do período da vistoria e da data da parcela 104; o ajuste do #942 só cobriu a vistoria.
- **Efeito da data (a lembrar para quem refizer a conferência):** com a empresa suspensa não dá mais para abrir caixa, criar venda ou locação nem registrar pagamento na stack local.

## Passada de 28 dez 2026 (empresa ativa de novo, caixa de 28/12 aberto)
Capturas `T-543/qa-periodo-*`, `qa-site-reservado-404-*`, `qa-site-sem-veiculo-*`, `qa-plano-antigo-condicoes-*`.

| CA | Resultado | O que vi |
| --- | --- | --- |
| 543-22 | passou (em parte) | `aut_18_veiculos_parados` não está na agenda do Beat (teste `test_aut_18_rotina_saiu`). A única notificação "à venda há 31 dias" é de 07 out 10:00 (seed); nenhuma nasceu nas rotinas de 27 e 28 dez. As 07:00 de 07 e 08 out não dá para reproduzir na data real |
| 543-23 | não conferi | a ocupação é uma janela móvel até hoje; outubro não se reproduz na data real |
| 543-25 | passou (em parte) | PVF-2B18 no site e em destaque: ao gerar a LOC-2876 ficou `reservado` e saiu da lista, do destaque ("0 veículos à venda") e da página (404, "Não encontramos esta página. O veículo pode ter sido vendido ou saído do site.", desktop e celular); depois da retirada (`alugado`) continuou fora. Nenhum evento de "tirou do site". Mesmo com o CDL-0B10: cancelar a reserva (LOC-2877) devolveu o veículo ao site sozinho. **Não conferi a volta pela devolução**: a devolução da LOC-2876 (locação com compra, fim em dez 2028) é recusada com `DEV-07` ("A devolução é antes do fim do contrato. Peça o encerramento antecipado ao gerente."). Vendido ou baixado: não conferi |
| 543-27 | passou | página aberta (marca anti-robô obtida), veículo reservado depois (LOC-2879), envio 4 s depois: 409 `VEN-27`, "Este veículo não está mais à venda. Escolha outro ou fale pelo WhatsApp."; nenhuma venda nova |
| 543-31 | passou (API) | Pop ZQE-4N14, pago R$ 13.900, tabela R$ 12.480 digitada, sem entrada, 1,00%, 104 semanais: parcela R$ 135,05, recebe pela moto R$ 14.045,20; alerta "Preço final abaixo do que foi pago: o lucro vem só dos juros." para o Rodrigo, sem alerta nem custo para a Bruna; a proposta foi enviada (VEN-0034, "104× semanais de R$ 135,05", vence em 04 jan = envio + 7). Não foi a QXA-4B21 (alugada no seed); o "pago" da API é R$ 13.950,00 (custo + R$ 50,00, não investiguei de onde) |
| 543-33 | não conferi | o e-mail e o PDF: os clientes do seed não têm e-mail ("A proposta foi salva, mas este cliente não tem e-mail cadastrado. Copie o link e envie para ele.") e a API não serve o PDF. O vencimento em 7 dias (`VEN-13`) conferiu |
| 543-36 | passou (em parte) | com a `AUT-19` rodada pelo Orquestrador (04:50 UTC): a VEN-0003 virou `perdida` "proposta vencida" (evento do Sistema, "7 dias sem resposta do cliente"); a VEN-0004, com locação gerada, não foi tocada. As vendas com locação em `aguardando_retirada` (VEN-0024, VEN-0033) foram criadas hoje, então ainda não têm 7 dias: o caso "depois de 12 out com locação aguardando" não se reproduz |
| 543-43 | passou (em parte) | Nova venda como Bruna: ao escolher "Locação com intenção de compra", parcelas, entrada, juros, adicional e caução começam vazios; ao escolher um Pop (ZQE-4N14), seguem vazios (só o preço de tabela vem). A API não mostra se o veículo tem plano de compra antigo guardado, então não sei se esse Pop tinha |

**Período da vistoria de saída com o ano (item 3 do #942): passou.** LOC-2879 "Período 28 dez 2026 a 25 dez 2028 · semanal"; LOC-2875 "27 dez 2026 a 24 dez 2028 · semanal"; desktop e celular. A ficha da locação segue com "Fim previsto 25 dez" sem o ano (vai para a tarefa do Fullstack, junto com "Parcela 104 de 104").

**Pendência registrada (não dá para conferir hoje):** lembrete da véspera, cobrança no dia e multa e juros do dia nas parcelas novas (a 1ª parcela da VEN-0006 vence 03 jan 2027); CA-543-06 (fase 2); CA-543-42 (plano Essencial: a sessão da Pedalada expirou e pede o código de 2 etapas); CA-544-25 e 26 (sem VEN-0177 no seed; PDF e e-mail); rótulo da rotina FIPE; volta ao site pela devolução; ocupação de outubro.

**Dados que criei hoje na base local:** caixa de 28/12 aberto; VEN-0025 (LOC-2876, PVF-2B18 `alugado`, vistoria de devolução concluída, devolução em rascunho), VEN-0033 (LOC-2879, CDL-0B10 `reservado`), VEN-0034 (proposta enviada, ZQE-4N14), VEN-0026 a 0032 perdidas ou canceladas (tentativas, contatos do site de teste); fotos de teste nos veículos 4, 68 e 82; o CDL-0B10 e o Fiat Mobi ficaram no site/fora conforme os passos acima (o Mobi foi desligado de volta).
