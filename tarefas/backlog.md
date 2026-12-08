# Backlog

Ordem = prioridade. A fase 1 entrega o MVP (rodar uma locação de ponta a ponta numa filial piloto). O orquestrador revisa esta lista a cada fim de tarefa.

## Decisões

As pendências de regra foram decididas em 07 out 2026 (seção "Decisões de 07 out 2026" de `docs/regras-de-negocio.md`). Continuam com o dono do produto, fora do código:

- [bloqueada] Registrar girolocadoras.com.br e girolocacao.com.br.
- [bloqueada] Busca no INPI da marca "Giro" (classes 42 e 9).
- [bloqueada] Abrir a conta do Asaas (a integração começa no sandbox, não depende disso).
- (T-013) A transferência de veículo com categoria só da filial (`VEI-04`) foi decidida em 08 out 2026 pelo dono do produto: opção B, recomendada pelo produto (na transferência, pedir a categoria do destino só quando a atual não vale lá). Virou regra na T-082 (PR #71) e vira código na T-083.
- (T-081) Aprovar uma correção de km (`APR-06`) depois que outra leitura mudou o km foi decidido em 08 out 2026 pelo dono do produto: fica como está. A aprovação responde 409 `km_mudou`, o pedido continua pendente, e o gerente recusa e pede de novo com o km atual. Assim a leitura mais nova não é apagada. O produto registra a regra na próxima tarefa de regras de veículos.
- (T-079) Documento (CRLV ou seguro) que vence com o veículo `reservado` ou em `manutencao` foi decidido em 08 out 2026 pelo dono do produto: as duas coisas juntas. A `AUT-06` gera tarefa urgente aos gerentes, como no `alugado`, e a retirada é recusada até renovar. Virou regra na T-084 (PR #76); a tarefa urgente vai na T-085 e a recusa da retirada na T-016.
- (T-014) As duas leituras do backend foram confirmadas em 09 out 2026 pelo dono do produto: CNH C, D ou E aluga carro (`CLI-02`, CTB art. 143), e cliente `bloqueado` não pode ser inativado sem antes desbloquear (`CLI-09`). Viraram regra na T-087 (PR #83); os testes ganham os casos novos na T-089.
- (T-088) A ocupação da `VEI-06` com mudança de status no meio do dia foi decidida em 09 out 2026 pelo dono do produto: opção A, vale a fração de dia, como o código da T-013 já faz. Virou regra na T-094 (PR #89); o teste entra na T-096.

A dúvida da segurança S-02 (T-032: o suporte Giro vê CPF e CNH completos?) foi decidida em 07 out 2026 e virou a regra `AUD-09` (mascarado, nunca completo).

As dúvidas levantadas pelo arquiteto em T-006 foram aprovadas em 07 out 2026 e viraram regra (T-031; ver "Decisões de 07 out 2026" em `docs/regras-de-negocio.md`).

As dúvidas de filiais da T-030 e de contas da T-036 (itens 6 a 10) foram decididas em 07 out 2026 e viraram regra (T-037: seção Filiais, `LOC-11`, `VEI-04`, `USR-01`, `USR-06`). O item 12 (desbloqueio manual) foi decidido em 07 out 2026 e virou regra (`CLI-05`, `APR-05`, T-041). Os itens 11 e 13 de clientes foram decididos em 07 out 2026 e viraram regra (`CLI-07`, `CLI-09`, T-041). As dúvidas da T-038 (locações e vistorias) e a do pro rata dos juros foram decididas em 07 out 2026 e viraram regra (T-041: `FIN-03`, `DEV-01`, `DEV-03`, `LOC-08`, `LOC-09`, `FIN-09` e a tabela de perfis); no merge da branch do arquiteto, as linhas `[decisão]` da T-038 saem.

A dúvida do backend na T-069 (reativar quem teve o convite cancelado) foi analisada na T-075 e decidida em 08 out 2026: opção B. Vira regra na T-076 e código na T-077.

Levantadas pelo arquiteto em T-030 (07 out 2026):

- [decisão] (qa, T-019) Troca de óleo da QXA-4B21 (CA-019-10: última aos 18.900 km, próxima aos 19.900) não tem onde morar: `apps/manutencao` é só README (`MAN-03`). `xfail` em `test_man_03_seed_019_10_proxima_troca_de_oleo_aos_19900`; o seed ganha o dado quando o módulo existir.
- [decisão] (qa, T-019) Sem módulo no backend, os casos da fase 2 (CA-019-31) seguem `xfail`: venda VEN-0177, comissões, conciliação e DRE de setembro. Orquestrador: criar as tarefas de backend desses módulos; o seed ganha os dados com cada um.
- [decisão] (seguranca, T-369; para o produto) **Contrato do cliente anonimizado (`AUD-06`).** A regra diz que contratos e registros financeiros "ficam guardados pelo prazo legal, anonimizados". O `anonimizar_titular` anonimiza o cadastro, e o contrato e o financeiro continuam ligados a ele. Mas o texto final do contrato (`versao_texto_html`) e os PDFs, o gerado e o assinado, ainda têm o nome, o CPF e o endereço do cliente. Padrão no código: ficam como estão, porque o PDF assinado (com o hash) é a prova do contrato no prazo legal. Alternativa: trocar o texto e gerar um PDF novo, anonimizados, guardando só o hash do assinado. A validar com o jurídico.
- Resolvido na T-211 (dono, 14 out 2026): **Reativar a empresa `cancelada` com fatura em atraso** (arquiteto, T-193): opção A, a equipe só reativa depois de receber a atrasada, como o contrato já recusa (`PLT-06`, CA-ASS-46).
- Resolvido na T-211 (dono, 14 out 2026): **Endereço da empresa para a NFS-e da assinatura** (arquiteto, T-193): opção B, a compra não pede; o endereço nasce do endereço da filial matriz do passo 6, copiado uma vez, e se edita nos dados fiscais; o seed leva o da Filial Centro, CEP 60325-000 (`PLT-15`, CA-ASS-47 e 48).
- Resolvido na T-229 (dono, 15 out 2026): opção A nos 5 casos abaixo, o padrão do contrato (`PLT-06`, `AUD-08`, CA-ASS-54 a 58). A desistência da pausa vai até o último dia do período pago; mudar de plano e pausar com o cancelamento marcado são recusados; um downgrade já agendado continua e só vale se o cancelamento for desfeito. O prazo de guarda das faturas fica com o dono e o contador ("Pontos em aberto" das regras), e o MEI e o empresário individual, com a segurança (T-230).
- [divergência] Dados de exemplo nas telas da plataforma (para T-028): `Plat-Empresa-Detalhe` mostra CNPJ 41.208.733/0001-52 (seed: 12.345.678/0001-10), FAT-0001 vencendo em 21 out (PLT-01: dia seguinte ao fim do teste, 22 out) e "13 dias" de teste em 07 out (contrato: 14); `Plat-Empresas` mostra Moto Rápida com 4 usuários (seed: 5).

Levantadas pelo arquiteto em T-036 (07 out 2026):

- [divergência] `Frota` mostra a reserva do Kwid como `RES-0412`, mas a reserva é uma locação `aguardando_retirada` com código `LOC-` (regras, Veículos e Locação). `docs/api/veiculos.md` mostra o código `LOC-`. Para T-028, junto com as diárias da Frota que não batem com a tabela (CG 160 R$ 49,90, Pop R$ 39,90, NMax R$ 69,90, Mobi R$ 119,00).

Levantadas pelo arquiteto em T-038 (07 out 2026); as dúvidas foram decididas pelo dono do produto (T-041) e já estão nos contratos:

- [divergência] Telas de locação (para T-028): `Devolucao` mostra "faltou 1/2 tanque" para LOC-2836, mas o seed fecha R$ 32,00 com chegada em 3/4 (16 L × 1/4 × R$ 5,50 + R$ 10); `Locacao` diz "Com 3 dias de atraso numa parcela, o contrato entra na lista de bloqueio" (`CLI-05`: 15 dias) e tem o campo "Filial de devolução" (`FIL-05`: a devolução é na filial da locação); `Vistoria` mostra LOC-2856 com diária R$ 44,90, 30 dias, franquia de 3.000 km, caução R$ 500 e total R$ 1.347 (é semanal Street: R$ 329,00 + caução R$ 300,00, km livre); `Locacoes` mostra ROE-2A88 como Pop 110i e RHT-9F02 como Biz 125 (na `Frota` são Mobi e Kwid) e LOC-2848 com Kwid QYC-4D72 (no `Vistoriador`, QYC-4D72 é uma CG 160); `Contratos-Modelos` tem "Termo de devolução" como modelo, mas modelo de contrato só tem finalidade locação ou venda e o recibo da devolução é documento do sistema.

Levantadas pelo arquiteto em T-043 (07 out 2026):

- Decidido em 07 out 2026 (DEV-02, item 21): devolução de caução e reembolsos por Pix: no MVP o sistema registra o valor a devolver (`Reembolso`, `a_fazer`) e a pessoa faz o Pix pela conta da locadora e marca como feito com o comprovante; transferência automática pelo parceiro só depois das proteções de saque da subconta (S-05). Confirmar se atende o botão "Encerrar e devolver R$ 183,00 por Pix" da `Devolucao`.
- [divergência] Telas do financeiro e da auditoria (para T-028): `Receber` usa faixas 1–7, 8–15, 16–30 e 30+ (`FIN-02`: 1–7, 8–30, mais de 30) e mostra Rafael com parcela de R$ 350,00 de 05 set; `Caixa` gera Pix de R$ 299,40 para a parcela atrasada de Carlos (com multa e juros, `FIN-03`, são R$ 306,09); `Admin-Auditoria` diz "3 senhas erradas" (`USR-06`: 5); `Admin-Exportar` mostra Lúcia (financeiro) exportando, mas exportar é da Administração (só administrador).

Levantadas pelo produto em T-037, T-041 e T-047 (07 out 2026); estavam no commit 0a81a9b e saíram no merge 1050b77, restauradas pela T-049. Em todas vale o seed:

- [divergência] `Filial` (para T-028): mostra "3 de 3 filiais" e as filiais Caucaia e Messejana, mas o seed tem 1 filial (`Filiais` mostra "1 de 3"); "após o check-in" deve ser "após a devolução".
- [divergência] Telas de acesso e filial (T-036, para T-028): `Login` e `Convite` dizem que o gerente usa 2 etapas (`USR-02`: só administrador e financeiro); `Admin-Usuarios` convida só por celular (o e-mail é obrigatório, `USR-01`); tirar "Manter conectado" do `Login` (`USR-06`); o campo "Gerente responsável" da `Filial` vira só leitura (`FIL-02`); tirar da `Filial` vagas, tabela de preço padrão, conta de recebimento, centro de custo, nota fiscal, "aceita devolução de outras filiais", "compartilha a frota" e "Rascunho"; trocar "Domingo e feriados" por domingo e uma lista de feriados (`FIL-03`).
- [divergência] `Frota` (T-037, para T-028): diz "52 motos e 34 carros", mas o seed tem 80 motos e 6 carros; as diárias certas são as da tabela (Street R$ 54,90 para a CG 160, Urbana R$ 44,90 para a Pop 110i, Carro compacto R$ 109,00 para o Mobi).
- [divergência] Financeiro e auditoria (T-041, para T-028): `Caixa` e `Financeiro` dizem "Terça, 07 out", mas 07 out 2026 é quarta; no `Caixa`, "Diego Martins · LOC-2848 · 3 diárias R$ 179,70" não bate com a diária do Kwid (R$ 109,00): o valor fica (o total de R$ 1.182,60 depende dele) e a descrição muda; o `Caixa` diz que a parcela 2 de 5 do Carlos "venceu 07 out", mas ela venceu em 30 set; em `Receber`, o Rafael aparece com R$ 350,00 e 32 dias, mas o seed tem R$ 1.347,00 e 25 dias; `Despesas` mostra o IPVA de R$ 186,40 "Aguardando gerente", mas pela `FIN-05` ele nasce `a_pagar`, e o valor aguardando é R$ 1.200,00; `Admin-Auditoria` mostra "Street semanal R$ 319 → R$ 329" em 06 out, e pelo seed é R$ 299,40 → R$ 329,00, valendo desde 01 out.
- [divergência] `Gerente` (T-047, `USR-08`, para T-028): mostra 3 devoluções atrasadas (seed: 1, Rafael), 5 em manutenção (seed: 7), frota de 83 veículos (seed: 86), "4 pneus" (em `Despesas` são 2) e uma "Carla Andrade · Atendente" que não existe no seed, num perfil que não existe (os perfis são administrador, gerente, vendedor, vistoriador e financeiro); e QXA-4B21 aparece "Atrasado" pela LOC-2841, que tem parcela atrasada e não devolução atrasada (a situação "Atrasado" é só de `devolucao_atrasada`).

Levantadas pelo produto em T-053 (08 out 2026):

- [divergência] CNPJ do seed (T-010, resolvido pelo produto): 12.345.678/0001-10 não passa no dígito verificador; o CNPJ da Moto Rápida e da Filial Centro passa a ser **12.345.678/0001-95** (regras e critérios T-010, T-012 e T-014 já trocados). Falta trocar nas telas (`Admin-Assinatura`, `Admin-Marca`, `Compra-Checkout`, `Contratos-Modelos`, `Filiais`, `Filial`, `Onboarding-Contrato`, `Onboarding-Marca`, `Onboarding-Recebimentos` (chave Pix), `Plat-Empresa-Detalhe`), para o design-system, e em `docs/api/filiais.md` e `docs/api/plataforma.md` (`12345678000195`), para o arquiteto. O exemplo da Filial Caucaia em `filiais.md` (`12345678000200`) também tem dígito errado: o certo é `12345678000276`.
- Decidido em 08 out 2026 pelo dono do produto (`FIN-15`): a base do "Recebido" da tela `Receber` é a opção A, só as contas que vencem no mês e já foram pagas.
- [divergência] Contadores do menu (`FIN-15`, `docs/api/painel.md`): a barra lateral das 32 telas desktop e o `Menu-Mobile` mostram "Contas a receber 7", "Despesas 3" e "Conciliação 6"; pelo seed em 07 out (Mariana) são 2 (parcelas atrasadas de Carlos e Rafael), 1 (os pneus aguardando aprovação) e sem número (conciliação é fase 2, contador `null`). Em 30 das 32 telas desktop (todas menos `Main` e `Pos-Dashboard`), a barra lateral ainda mostra "Manutenções 5" (o seed tem 7, como no `Menu-Mobile`; o contador real é `null` até o app de manutenção existir). Para o design-system.
- [divergência] Números de outubro do `Receber` (e "Entra hoje" do `Financeiro`): "Previsto no mês" R$ 74,2 mil em 318 parcelas, "Recebido" R$ 21,6 mil, "Vence hoje" R$ 1.890 em 9 parcelas, "A vencer" 226 e "Pagas" 72 não saem do seed e não fecham com as regras (9 parcelas custam pelo menos R$ 2.511,00; 42 locações dão no máximo 210 vencimentos no mês; as abas somam 309, não 318). Proposta: o qa monta a carteira de outubro no seed (parcelas das 42 locações pela tabela de preços), o produto registra os números em "Dados de referência para testes" e o design-system troca as telas. Até lá, o teste da `FIN-15` usa um caso pequeno próprio. Para o arquiteto: em `docs/api/financeiro.md`, `recebido_pct` de 21,6 sobre 74,2 é "29.11", e as `contagens` seguem as abas da `FIN-15` ("todas" = soma das quatro); os mesmos 189000 e "9 parcelas" estão em `docs/api/painel.md`.

Levantadas pelo produto em T-059 (08 out 2026):

- Decidido em 08 out 2026 pelo dono do produto: o cartão de R$ 179,70 do Diego (LOC-2848) no caixa de 07 out vira a renovação de 1 diária do Kwid, R$ 109,00 (`LOC-08`). O caixa passa a R$ 1.111,90. A carteira de outubro está registrada em "Dados de referência para testes" (`FIN-15`).
- [divergência] Carteira de outubro (T-056, para o qa): `gerar.py` e os CSV precisam de duas mudanças. (1) A LOC-2841 começa em 23 set: parcela 1 paga em 23 set, a 2 atrasada em 30 set, a 3 vencendo em 07 out, e a 4 e a 5 em 14 e 21 out; sai a de 28 out. (2) A LOC-2848 ganha uma parcela de R$ 109,00 com vencimento em 07 out, paga no cartão. Números esperados: Previsto R$ 52.002,10 em 128; Recebido R$ 13.401,70 em 30 (25,77%); Vence hoje R$ 2.625,80 em 6; A vencer R$ 35.974,60 em 92; abas 130 / 2 / 6 / 92 / 30. O README da carteira e os testes `test_fin_15_*` também mudam.
- [divergência] Telas do caixa e das locações (T-059, para o design-system, junto com a T-060):
  - `Caixa` (desktop e celular): "Entrou hoje" R$ 1.111,90; cartão R$ 109,00; a linha do Diego vira "LOC-2848 · renovação de 1 diária"; o Pix de R$ 44,90 não é do Marcos (que é mensal, pago em 01 out) e sim da diária Urbana retirada hoje (LOC-2826; o nome do cliente vem da T-019).
  - `Locacoes`: LOC-2841 de "23 set → 28 out" e LOC-2848 de "06 out → 10 out".
  - `Comissoes`: a locação LOC-2848 vale R$ 436,00 (3 diárias + a renovação), não R$ 179,70; a comissão de R$ 16,00 não muda, porque renovação não gera comissão (`FIN-09`).
  - Nos números do `Receber` e do `Financeiro` da T-060 valem os da linha nova das regras: R$ 52,0 mil em 128 parcelas, R$ 13,4 mil (26%), abas 130 / 2 / 6 / 92 / 30. O README da T-056 diz 25% e 93 / 29.
- [divergência] Contratos (T-059, para o arquiteto): em `docs/api/financeiro.md`, o caixa de exemplo passa a 111190 (cartão 10900); em `docs/api/painel.md`, `caixa_hoje` fica com `recebido_centavos` 111190 e `saldo_dia_centavos` 106390; em `docs/api/veiculos.md`, a LOC-2841 é "assinada em 23 set".

Levantadas pelo produto em T-112 (09 out 2026), estado do QXA-4B21 em 07 out (caso "Estado do QXA-4B21 em 07 out" nos dados de referência):

- [divergência] Telas, para o design-system (T-028): `Frota-Desktop` e `Frota-Mobile` trocam "Atrasado" por "Alugado" (tom `solido`), 2024 prata por 2023 vermelha, 14.212 km por 18.950 km e próxima manutenção 15.000 km por 19.900 km. `Veiculo-Desktop` e `Veiculo-Mobile`: Km atual "atualizado 23 set" (não 07 out); LOC-2841 de 23 set a 28 out (não 30 set a 04 nov); a LOC-2702 termina até 12 set (hoje vai a 29 set e cruza com a LOC-2841); troca de óleo de 12 set aos 18.900 km (não 17.900; `MAN-03`, a cada 1.000 km); chassi 9C2KC2210PR004401 do seed (não 9C2KC2210PR004417), e o Renavam 01289934410 é o da SAK1D39 no seed, não pode se repetir. `Main`: a LOC-2841 sai de "Devoluções da semana" (devolve em 28 out, não em 10 out). `Vistoriador-Desktop` e `Vistoriador-Mobile`: a devolução "ontem 18h, Atrasada" do QXA-4B21 sai da agenda de 07 out; a única devolução atrasada do seed é a LOC-2790 (Rafael).
- [divergência] Contratos, para o arquiteto: os exemplos de `devolucoes_semana` em `docs/api/painel.md` e de `GET /api/vistorias/agenda/` em `docs/api/vistorias.md` usam a LOC-2841 como devolução atrasada de 06 out. Trocar pela LOC-2790 (Rafael, `devolucao_atrasada`).
- [divergência] Dados falsos, para o frontend: `falso-frota.ts` já tem `alugado` e 18.950 km, mas a ficha mostra "Atrasado" por seguir a Frota; passa a "Alugado" (tom `solido`), LOC-2841 de 23 set a 28 out. `falso-painel.ts` tira a LOC-2841 das devoluções da semana e da agenda (como em `painel.md` e `vistorias.md`).
- [divergência] `Manutencao-Desktop` (para o design-system, T-028): a OS-119 do QXA-4B21 aparece "Agendada, automática por km" com 950 km faltando, mas a `MAN-03` só cria a OS automática quando faltam 500 km. Em 07 out ela ainda não existe; a ficha só mostra "próxima: troca de óleo aos 19.900 km".
- [divergência] `Veiculo-Desktop` e `Veiculo-Mobile` do dono (T-238, para T-242): a ficha do QXA-4B21 mostra a LOC-2841 de 30 set a 04 nov, "Alugada desde 30 set", vistoria de saída em 30 set e km "atualizado 07 out"; as regras (estado do QXA-4B21 em 07 out) dizem de 23 set 09:00 a 28 out 09:00, vistoria de saída e km de 23 set. O chassi é 9C2KC2210PR004417 e as regras dizem 9C2KC2210PR004401. Última troca de óleo em 12 set aos 17.900 km, e as regras dizem 18.900 km (a próxima aos 19.900 km, faltando 950, bate nos dois). A tela vale na estrutura; os dados valem os das regras.
  - **Atendida (T-267, design-system):** `Veiculo-Desktop` e `Veiculo-Mobile` com a LOC-2841 de 23 set a 28 out ("Alugada desde 23 set", vistoria de saída e km "atualizado 23 set"), chassi 9C2KC2210PR004401 e troca de óleo aos 18.900 km (intervalo de 1.000 km pela `MAN-03`, barra em 5%, OS agendada aos 500 km). A LOC-2702 passou a terminar em 22 set para não cruzar com a LOC-2841.
- [divergência] Movimentações (T-238, para T-246): as telas `Movimentacoes-*`, `Movimentacao-Nova-*` e `Movimentacao-Chegada-Mobile` não têm regra (T-246 as escreve). Código mostrado `MOV-0043`, a tarefa pede `MT-`; "MT-03" no texto é o modelo Yamaha MT-03, e vira confusão com um código `MT-`. Os menus dessas telas trazem contadores antigos (Manutenções 5, Contas a receber 7, Despesas 3, Conciliação 6, Usuários 2) que não são os do seed (`FIN-15`); placas SBM-3T03, QYC-4D72, PMZ-3E17, RHT-9F02 e PNB-9A11 não estão no seed. A lavagem aparece como R$ 25,00, R$ 35,00 e R$ 45,00 em telas diferentes. Moto Peças CE e a OS-0193 pedem conferência com a Manutenção.
  - **Respondida (15 out 2026, produto, T-246):** o código fica `MOV-` (como nas telas; o `MT-` se confundiria com a Yamaha MT-03), seção "Movimentações de veículos" das regras (`MOV-01` a `MOV-06`). Os valores de lavagem diferentes são de movimentações diferentes (moto e carro) e não divergem: o valor é de cada parada, sem tabela. PMZ-3E17 (Pop 110i, `em_manutencao`) e RHT-9F02 estão no seed; o RHT-9F02 do seed é um Renault, e a tela o mostra como Honda Biz 125. Ficam para o design-system: os contadores do menu, as placas e modelos fora do seed (usar SAK-1D39, PMZ-3E17 e os critérios `docs/qa/criterios/T-246.md`), o "Pátio Maraponga" como origem (a saída é sempre a filial do veículo, `MOV-01`), o destino "Filial ou local" (o destino é sempre uma filial) e a OS-0193 (número fora do seed).
  - **Atendida (T-255, design-system):** as cinco telas usam o menu e os contadores da `Frota` da `main`; os veículos são SAK-1D39 (CG 160 Fan) e PMZ-3E17 (Pop 110i), do seed, sem placa inventada; a origem é sempre a Filial Centro e o destino é uma filial (Caucaia, de exemplo); a OS aparece como `OS-118` (código-exemplo da `MAN-05`; o número real vem da API); o RHT-9F02 saiu das telas (é Kwid reservado e não se movimenta). Restam as divergências abaixo.
- [divergência] `Veiculo-Desktop` e `Veiculo-Mobile`, bloco Movimentações (T-255, para T-242): mostram "29 set · Centro → Lava Rápido → Centro · lavagem antes da LOC-2841" com o QXA-4B21 alugado desde 23 set (`MOV-03`: veículo alugado não se movimenta), "Pátio Maraponga → Centro" como origem (`MOV-01`: a saída é a filial do veículo), a OS-0181 e "7 no ano", fora do seed. Na ficha do SAK-1D39 ou do PMZ-3E17 o bloco se mostra pelos critérios da T-246; a ficha do QXA-4B21 não tem movimentação.
  - **Atendida (T-267, design-system):** o bloco Movimentações da ficha do QXA-4B21 diz "Nenhuma movimentação" (veículo alugado, `MOV-03`), o botão Movimentar do desktop fica desativado, e saíram o Pátio Maraponga, a OS-0181, a lavagem de 29 set e o "7 no ano".
- [divergência] Pasta de telas do dono, 13 out (T-238): os 125 arquivos de `docs/telas/html` dele são, fora os 9 de 14 out, uma cópia anterior à `main` (CNPJ 12.345.678/0001-10 em vez de -95, Messejana com CNPJ -02-90 em vez de 0003-57, "Terça, 07 out", contadores do menu 5/7/3/6, diárias de 49,90 e 119,00, devolução "hoje" em vez de 14 out, cartão do Diego de R$ 179,70 no caixa, que as regras fixam em R$ 109,00). Não subiram: a `main` já tem a versão corrigida. Entraram só o que é novo ou do dono em 14 out: as 5 telas de movimentação, o botão Movimentações da `Frota` (desktop e celular), a ficha `Veiculo-*` (Movimentar, locação atual, movimentações, categoria) e os links de `Clientes-*` para `Cliente-Detalhe-*`. Se o dono editou algo mais nos arquivos de 13 out, ele manda de novo, de uma cópia atualizada da `main`.

Levantadas pelo backend em T-015 (09 out 2026):

- (T-091) As 2 divergências foram resolvidas na T-106 e as 5 decisões aprovadas pelo dono em 09/10, todas na opção A; regra na T-110 (PR #110) e código na T-111.
- (T-104) As telas de referência com a LOC-2836 antiga ("Devolve hoje" em 07 out) são corrigidas pelo design-system na T-107.
- (T-015) O preço da LOC-2836 foi decidido em 09 out 2026 pelo dono do produto: opção A. A LOC-2836 é confirmada em 01 out, com início em 30 set, e paga R$ 329,00 pela tabela da Street a partir de 01 out (`LOC-15`); a tabela não muda. Os dados de referência mudam na T-097 e o teste do CA-015-15 na T-098.

Levantadas pelo backend em T-091 (09 out 2026), para o produto. O código segue o que está entre parênteses:

Levantadas pelo backend em T-016 parte 1 (09 out 2026):


Levantadas pelo backend em T-109 (09 out 2026). O código segue o que está entre parênteses:

- (T-109) As duas decisões (ordem da caução no `DEV-02` e parcela do dia no `DEV-01`) e a devolução antes do fim sem encerramento aprovado foram decididas em 09 out 2026 pelo dono do produto: `DEV-02` opção A com o ajuste (a parcela que não cabe inteira vai para `renegociada` e entra na conta única do saldo), `DEV-01` opção B e a nova `DEV-07` (opção A). Regra e critérios na T-113 (CA-016-13, 22, 23 e 24); o código muda numa tarefa do backend (handoff da T-113).

Levantadas pelo arquiteto na revisão da T-114 (09 out 2026), para o produto:

- (T-114) A devolução depois do dia aprovado no encerramento antecipado foi decidida em 10 out 2026 pelo dono do produto: opção B, com o ajuste. Vale o dia da devolução: as parcelas que vencem até esse dia entram no acerto, e a multa e o crédito são recalculados nesse dia; a aprovação não cancela parcelas (`DEV-07`, `LOC-12`). Regra e critério (CA-016-25) na T-116; o código muda numa tarefa do backend (handoff da T-116).

Levantadas pelo backend em T-117 (10 out 2026), para o produto. O código segue o que está entre parênteses:

- (T-117) O encerramento antecipado aprovado com a devolução no dia do fim previsto ou depois foi decidido em 10 out 2026 pelo dono do produto: opção A. A devolução não é antecipada: não há multa nem crédito da `LOC-12`, e passando do prazo cobra o atraso da `LOC-10` (`DEV-07`). Regra e caso de referência na T-118; o código da T-117 já faz assim; teste na T-119.

Levantadas pelo produto em T-118 (10 out 2026), para o dono do produto:

- (T-118) O status final da locação com o encerramento antecipado aprovado e a devolução no dia do fim previsto ou depois foi decidido em 10 out 2026 pelo dono do produto: opção A. A locação termina `encerrada` (`DEV-06`), como numa devolução comum, e o pedido aprovado fica registrado, sem efeito (`DEV-07`). O código da T-117 a deixava `cancelada`; muda na T-119.

Levantadas pelo backend em T-111 (09 out 2026), para o produto. O código segue o que está entre parênteses:

- (T-111) O extra desativado antes da renovação foi decidido em 09 out 2026 pelo dono do produto: opção A. O extra continua nas locações que já o têm, renovações incluídas, pelo último valor do cadastro (`LOC-08`). Regra e critério (CA-015-27) na T-115; o código da T-111 já faz assim.

Levantadas pelo backend em T-092 (10 out 2026), para o produto:

- (T-092) As 5 dúvidas da troca de veículo foram decididas em 10 out 2026 pelo dono do produto, com a 6ª levantada pelo produto: (1) preço da nova categoria pelo dia do pedido, guardado na troca (A, com o ajuste); (2) taxa de combustível por veículo (A); (3) parcela refeita inteira pelo preço novo, com todos os descontos e o plano contando desde o começo (B); (4) rota para cancelar a troca pendente (B); (5) renovação permitida e cancelamento recusado com 409 `troca_pendente`; (6) diferença proporcional dos dias restantes do período em curso no acerto final, crédito se a categoria for mais barata (B). Regras (`LOC-08`, `LOC-09`, `LOC-12`, `DEV-01`, `DEV-02`) e caso "Troca de veículo LOC-2836" na T-121; contrato na T-122; código na T-123.

Levantadas pelo arquiteto em T-122 (10 out 2026), para o produto:

- (T-122) As 2 dúvidas do contrato da troca foram decididas em 10 out 2026 pelo dono do produto, com as opções do contrato: (1) cancelar a troca com a saída do veículo novo já concluída é recusado com 409 `troca_saida_concluida`; (2) no mensal em 4 semanais, a diferença do período em curso desconta o que as parcelas refeitas já subiram (`ja_refeito_centavos`). O estado `descartada` da vistoria entrou na tabela de estados. Regras na T-124 (`LOC-09`); o contrato da T-122 já segue as duas; código na T-123.

Levantadas pelo backend em T-017 (12 out 2026), para o produto:

- (T-017) As 3 dúvidas da T-017 foram decididas em 12 out 2026 pelo dono do produto, com as recomendações do produto, e viraram regra na T-147: (1) histórico da análise com o atraso pela `FIN-03` e o cliente novo `ok` "Cliente novo na empresa" (`CLI-04`, B); (2) semana de segunda a domingo e caução fora das abas e da lista geral (`FIN-15`, A); (3) bloqueio uma vez por conta e textos da régua reescritos, com e-mail (`AUT-03`, `CLI-05`, `AUT-05`, B). Código na T-148 (feita, PR a abrir).

Levantada pelo arquiteto em T-337 (19 out 2026), para o dono (análise em `tarefas/handoffs/T-337-arquiteto.md`):

- [decisão] (T-337) **De onde vem o catálogo completo de marcas e modelos** (`VEI-08`, ADR 0026, item 7). Hoje são 29 modelos em `backend/apps/veiculos/dados/catalogo_modelos.csv`, num repositório público. Opções:
  - **A. Nomes da FIPE pelo site público** (veiculos.fipe.org.br), só marca, modelo e tipo, sem preço. Sem custo, com o tipo pronto (108 marcas de carro, 103 de moto, alguns milhares de modelos) e o nome que a tela promete ("Da lista FIPE"). Mas a FIPE não publica licença aberta, o site não tem API oficial e recusa coleta automática (429 no teste de 19 out). O dono aceita o risco de guardar a lista no repositório público, com "Fonte: FIPE".
  - **B. FIPE licenciada** (contrato com a FIPE ou API paga de terceiro). Licença limpa, e serve também para a referência de preço da `VEN-01` mais tarde. Tem custo mensal, a cotar. Se o contrato proibir publicar a lista, o CSV sai do git e vem do armazenamento privado no deploy.
  - **C. Renavam do Senatran** (dados.transportes.gov.br, domínio público, mensal). Livre para o repositório e com o mesmo texto do CRLV-e ("HONDA/POP 110I ES"), o que melhora a leitura. Mas não tem o tipo (moto ou carro), traz caminhões e reboques (38.082 nomes em jun 2025), siglas ("VW", "GM", "I/") e muda o texto da tela "Da lista FIPE" (produto e design).
  - Recomendação do arquiteto: **B**, se o custo couber, porque a `VEN-01` vai precisar da FIPE de qualquer jeito; senão **A**. O contrato da rota não muda em nenhuma delas.
  - **Decidido (20 out 2026, dono): B.** Cotação na T-338 (arquiteto) e carga na T-339 (backend), depois do contrato.

## Fase 0 · Fundação

Concluída. As tarefas entregues estão em `tarefas/feito.md`.

## Fase 1 · MVP

### Fechamento da fase 1 · fechada em 28 out 2026

A fase 1 fechou no ambiente de desenvolvimento, pelas decisões do dono em `MEMORY.md` ("Escopo de fechamento da fase 1", de 25 out, e "O que já existe e é da fase 2 fica como está", de 28 out). As tarefas T-356 a T-407 estão no `feito.md`. A última é a parte 2 da T-375 (PR #445), o E2E dos critérios de pronto do `plano.md`, com o resultado em `tarefas/handoffs/T-375-qa-e2e.md`.

- **Ficam para a fase 2:**
  - a subida de homologação e produção (T-373, abaixo) e as contas de produção (domínio, VPS, Asaas, WhatsApp pela Meta, e-mail transacional e Sentry);
  - a T-378 (Completo fora da venda) e o preço do Profissional, na seção "Fase 2 em diante";
  - a NFS-e da assinatura (T-197), à mão até o contador; a cotação da FIPE licenciada (T-338), com a fonte provisória da ADR 0031 valendo; o remetente do WhatsApp (`[decisão]` acima);
  - os botões da ficha do veículo, parados por decisão do dono;
  - o placeholder da busca que ainda corta a 1440 px por causa do chip Ctrl K (visual, do E2E da T-375).

### T-373 · Ambiente de produção
- **Agente:** devops · **Depende de:** T-357 (opção B, ADR 0033) · **Pronto quando:** homologação e produção no ar com o frontend, o banco, o backup cifrado com restauração testada, o Sentry, o domínio e o certificado, e as chaves de produção no cofre (M-02 da T-355).
- **Estado (26 out 2026):** a parte que não depende da conta está no PR #399 (compose da VPS, backup, restauração, certificado e roteiro). **A subida fica para a fase 2**, por decisão do dono em 25 out 2026: as contratações (domínio, VPS, Asaas de produção, WhatsApp, e-mail transacional e Sentry) são da fase 2.


### Notas do dono de 15 out 2026 (testes na mão)

Registradas pelo orquestrador a partir das notas do dono. Ordem: bugs primeiro, depois telas, depois o que pede regra. As três dúvidas do fim contrariavam regras já escritas e foram decididas pelo dono no mesmo dia.


- **Nota da T-012 (08/10):** a S-12 (SVG do logo sanitizado e exibido só por `<img>`) vale para `ConfiguracaoEmpresa.logo` (app `empresas`), e não para a filial. Entra na tarefa da marca da empresa (`Admin-Marca`), a criar.

### T-346 · Reconfirmar as 2 etapas nas ações sensíveis
- **Agente:** arquiteto (contrato), depois backend e frontend · **Depende de:** T-345 (PR #381), T-198 (PR #380) · **Regras:** PLT-06, S-15, USR-02 · **Origem:** M-01 da T-199, feito na T-345 · **Pronto quando:** hoje o `auth_time` só nasce no login completo com código (`comum.autenticacao`), então cancelar a assinatura (e o backup completo, S-15) só funciona até 15 min depois do login, e a única saída para o 403 `2fa_recente` é sair e entrar de novo. O arquiteto define a reconfirmação (por exemplo, uma rota que recebe o código do autenticador e devolve o token com `auth_time` novo, com o mesmo bloqueio por tentativas do login) em `contas.md`; o backend implementa com teste; o frontend trata o 403 `2fa_recente` na `Admin-Cancelar` pedindo o código e repetindo o pedido, sem recarregar a página.
- **Estado (21 out 2026):** contrato escrito pelo arquiteto, PR #383 (branch `t-346-reconfirmar-2-etapas`); a implementação segue na T-347 (backend) e na T-348 (frontend). Inclui `POST /api/auth/2fa/reconfirmar/` em `contas.md` e a ADR 0032 (aceita). A rota devolve só um access novo, com `auth_time`, na mesma sessão (mesmo `sid` e `amr`), sem refresh nem cookie. Usa o bloqueio da `USR-06` por `verificar_codigo`, aceita código de recuperação, responde 409 `2fa_inativo` sem autenticador e grava os eventos `usuario.reconfirmar_2fa` e `usuario.reconfirmar_2fa_falhou`. A tarefa do backend e a do frontend estão em `tarefas/handoffs/T-346-arquiteto.md`, para o orquestrador numerar.

### T-183 · Contrato da Assinatura completa
- **Agente:** arquiteto · **Depende de:** T-170, T-029 · **Regras:** PLT-01 a PLT-05, AUT-13 · **Telas:** Admin-Assinatura (desktop e celular) · **Estado:** contrato escrito, PR a abrir (`docs/api/assinatura.md`, ADR 0023, modelo de dados). Decisão do dono em 14 out 2026: a tela entra inteira no MVP. Cancelar e pausar (`PLT-06`) ficam com o produto.
- **Tarefas (numeradas pelo orquestrador em 14 out 2026):**
  - **Achados da T-189 (PR #258), numerados pelo orquestrador em 16 out 2026:**
    1. **T-268 · backend · M-01 (média) · Aviso do parceiro gravado sem o token do cartão (ADR 0023).** `registrar_webhook_principal` e `financeiro.registrar_webhook` gravam o `bruto` com `payment.creditCard.creditCardToken` em claro. Gravar sem `payment.creditCard` (um ponto só para os dois) e migração de dados que limpa os avisos já gravados no `public` e nos schemas. **Pronto quando:** `test_adr_0023_aviso_guardado_sem_o_token_do_cartao` passa sem o `xfail`. **Estado (20 out 2026):** feita no PR #367; handoff `tarefas/handoffs/T-268-backend.md`.
    2. **T-269 · backend · M-02 (média) · Subconta sem chave nunca usa a chave da conta principal (ADR 0007).** `Asaas._chave` cai em `GIRO_ASAAS_CHAVE_API` quando a chave da subconta volta vazia. A chave do ambiente só para `conta_externa_id == CONTA_PRINCIPAL`; subconta sem chave levanta erro antes de chamar o parceiro. **Pronto quando:** `test_adr_0007_subconta_sem_chave_nunca_usa_a_chave_principal` passa sem o `xfail`. **Estado (20 out 2026):** feita no PR #368; handoff `tarefas/handoffs/T-269-backend.md`.
    3. **T-270 · devops · B-01 (baixa) · feita no PR #277.** · Sentry sem o token do webhook nem o corpo do aviso.** `before_send` ou `EventScrubber` que tire `asaas-access-token`, `creditCardToken` e o corpo das rotas `/api/webhooks/`; conferido com um erro provocado.
    4. **T-271 · backend · B-02 (baixa) · `ParceiroRecusou` na baixa da fatura vira resultado.** `processar_webhook_fatura` grava `parceiro_recusou` e loga, em vez de a tarefa falhar sem marcar o aviso.
    5. **T-185 recebe os requisitos** da seção "Para a T-185" do relatório: `suporte_proibido` com a mensagem do contrato nos dois modos; exceção da `suspensa` por atributo da view em `EmpresaOperando` (não pela lista `EXCECOES`), com teste das 3 rotas e da `pausada`/`cancelada`; token fora da API; trocar de forma apaga o token na linha travada; faturas por `codigo` filtradas pela empresa.
- **[D-1] a [D-10] respondidas na T-190 (14 out 2026):** regras `PLT-01` a `PLT-06` e `PLT-11` a `PLT-15`, tabela "Decisões de 14 out 2026". Muda o que o contrato recomendava em [D-1] (a forma de pagamento não ativa a empresa; só a 1ª fatura paga) e [D-10] (o cartão do Completo sem domínio próprio e API, título "Precisa de mais veículos ou filiais?"); as outras seguem o contrato. T-185 e T-186 seguem a tabela de estados nova; o ajuste do contrato é a proposta 2 da T-190.

### T-190 · Regras das decisões do dono de 14 out 2026
- **Agente:** produto · **Depende de:** T-183 · **Regras:** PLT-01 a PLT-06, PLT-11 a PLT-15, FIL-01, DEV-01, APR-08, APR-12, AUT-03, AUD-07, AUD-08 · **Estado:** regras e critérios escritos, PR a abrir. O dono aprovou o padrão nos 18 itens da "Lista única" (U1 a U18, análise do produto fora do git, `C:/Users/Jota/Documents/giro-produto/analise-decisoes-telas.md`), inclusive nas divergências: U1, U10 e U11 pelo produto (U10 com ADR do arquiteto), U4 e U13 pelo arquiteto. Critérios: `docs/qa/criterios/assinatura.md` (CA-ASS-01 a 39), `aprovacoes.md` (CA-APR-01 a 10) e `filiais.md` (CA-FIL-01 a 06). `plano.md`: planos, cobrança, cancelar e pausar saem da fase 3 para o MVP. Três pontos em aberto com padrão nas regras (downgrade agendado que deixa de caber, início da pausa, desfazer o cancelamento).
- **Tarefas da T-190 (numeradas pelo orquestrador em 14 out 2026):**
  1. **T-192 · arquiteto · ADR dos módulos por plano (`PLT-12`).** `GIRO_MODULOS_ATIVOS` passa a valer por empresa (plano e ramo da implantação); tabela de app por plano; o código da recusa da rota de módulo desligado; navegação (`contas.navegacao`) e Configurações pelo conjunto da empresa; recusa do downgrade com o que está aberto em cada módulo (como a `FIL-06`); `AUT-03` só por e-mail e passo 10 fora no Essencial; `plataforma.md`, "Planos": sem `dominio_proprio` e `api_integracoes` nos `recursos` (`PLT-11`). CA-ASS-20 a 25. **Estado (14 out 2026):** ADR 0024 e contratos ajustados, PR a abrir; handoff `tarefas/handoffs/T-192-arquiteto.md`.
  2. **T-193 · arquiteto · Contrato da assinatura pelas decisões.** `assinatura.md` sem as marcas [D-n]: a forma não ativa a empresa e `forma_pagamento.prazo` (U1), uma tentativa só do cartão (U8), NFS-e pelo parceiro depois de paga e o e-mail de cobrança (U9, `PLT-15`), `oferta` com o título "Precisa de mais veículos ou filiais?" e os textos da `PLT-11` (U11), mudança no teste com a 1ª fatura já paga (`PLT-04`), ciclo e reativação da cancelada pela equipe; `plataforma.md`: faturas de todas as empresas pelo Django Admin até a `Plat-Cobranca` (U13). Avisar T-184 a T-189 do que mudar. CA-ASS-01 a 21 e 26 a 29. **Estado (14 out 2026):** contrato ajustado, PR a abrir (`assinatura.md` com "O que muda para as tarefas abertas", `plataforma.md` "Faturas de todas as empresas", modelo de dados); handoff `tarefas/handoffs/T-193-arquiteto.md`.
  3. **T-194 · arquiteto · Contrato de cancelar e pausar (`PLT-06`, `AUD-08`).** Rotas (cancelar com motivo e nome digitado, pausar por 1 a 3 meses, voltar da pausa), `acoes.cancelar` e `acoes.pausar` e as datas de acesso e de pausa no `GET /api/assinatura/`, faturas canceladas, régua parada, os três pontos em aberto pelo padrão, a tarefa que apaga no 90º dia e o aviso de 7 dias. CA-ASS-30 a 39. **Estado (15 out 2026):** contrato `docs/api/cancelamento.md` e ADR 0025 escritos, com o acréscimo da T-211, PR a abrir (branch empilhada sobre a T-217); handoff `tarefas/handoffs/T-194-arquiteto.md`; 5 casos fora da regra em `[decisão]`, com padrão.
  4. **T-195 · backend · Cancelar, pausar e apagamento** (depois da T-194). `test_plt_06_*`, `test_aud_08_*`, CA-ASS-30 a 39. O apagamento tem de existir antes do 90º dia do primeiro cancelamento real.
  5. **T-196 · backend · Módulos por plano** (depois da T-192). `test_plt_12_*`, CA-ASS-22 a 25. **Estado (25 out 2026):** feita, PR a abrir (branch `t-196-modulos-por-plano`); handoff `tarefas/handoffs/T-196-backend.md`.
  6. **T-197 · backend · NFS-e da assinatura (`PLT-15`).** Emissão pelo parceiro depois da baixa; `[bloqueada]` até o contador confirmar e o cadastro municipal do Giro existir. CA-ASS-29.
  7. **T-198 · frontend · Cancelar assinatura e pausa** (depois da T-195). `Admin-Cancelar` (motivo, oferta de pausar só na `ativa` e de mudar para o Essencial, "O que acontece" pela API, nome digitado) e pausa e volta na `Admin-Assinatura`. CA-ASS-30, 31, 35 a 38. **Estado (21 out 2026):** feita na branch `t-198-cancelar-pausar-tela`; handoff `tarefas/handoffs/T-198-frontend.md`.
  8. **T-199 · segurança · Revisão do cancelamento, da pausa e do apagamento.** Quem pode, 2 etapas recentes para cancelar e trocar a forma de pagamento, apagamento sem cruzar empresas e com evento na plataforma. Junto com a T-189, se ainda aberta. **Estado (21 out 2026):** feita no PR #378 (sobre o #375); sem achado alto, os médios e baixos viram a T-345.
  9. **T-200 · design-system · Telas de referência pelas decisões** (complementa a T-188). `Compra-Planos-*` e `Plat-Planos-*` com o catálogo da `PLT-11` (sem NF-e, assinatura digital como extra, domínio próprio, portal do cliente, API; `Plat-Planos` sem o bloco de adicionais); `Admin-Assinatura-*` (cartão "Precisa de mais veículos ou filiais?"; sai "Você pode exportar todos os seus dados"); `Admin-Cancelar-*` (sem pausar em teste; "Exportar dados antes" diz o que se baixa e que o resto é pedido à equipe); `Compra-Checkout-*` com 22 out; `Filial-*` (preço do litro no bloco Operação; nome curto; horário por dia com até 2 intervalos; Telefone no celular; "O recebimento é da empresa; o preço pode ser da empresa ou da filial"; no limite, "mude de plano"); `Admin-Usuarios-*` (rótulos neutros, "da pessoa", "A pessoa sai do sistema na hora", redefinir 2 etapas, sessões, reativar e cancelar convite no painel, gaveta no celular); `Admin-Auditoria-*` (chip Suporte sem número); `Aprovacoes-*` (aba Meus pedidos, sem a frase das 4 horas); `Config-*` ("Baixe a auditoria em CSV"); assistente ("Corrigir aqui" dentro da lista; não pôr "Passo 7 de 8" e "6 de 10 passos" lado a lado).
  10. **T-201 · arquiteto · Contratos das telas resolvidas.** `filiais.md` com `nome_curto` (`FIL-01`); `aprovacoes.md` com os números da `APR-12` (indicadores e contagens por aba), o bloco `resumo` por tipo (células prontas: `APR-01` preço de tabela, com desconto, desconto e o limite de quem pediu; `APR-02` plano, dias restantes, multa e estimativa; `APR-03` fornecedor, veículo, valor, vencimento e forma; `APR-04` esperado, contado e diferença; `APR-05` motivo do bloqueio e situação das contas; `APR-06` km atual e km pedido) e "Meus pedidos"; `auditoria.md` com o evento "Mudou a tabela de preço" de 01 out no seed (10 eventos em "Últimos 7 dias", 1 em `?categoria=configuracoes`; o convite é segurança, CA-018-10) e o tom ou `destaque` por evento; o andamento dos passos do assistente (no `eu` ou numa rota do assistente); `configuracoes.md` com o nome curto no resumo de Filiais. CA-APR-01 a 10, CA-FIL-01 a 06. **Estado (15 out 2026):** contratos escritos, PR a abrir; handoff `tarefas/handoffs/T-201-arquiteto.md`.
  11. **T-202 · backend · Telas resolvidas** (depois da T-201). `nome_curto` da filial (`test_fil_01_nome_curto`); números e contagens da `APR-12` (`test_apr_12_*`) e o `resumo`; evento de 01 out no seed; andamento do assistente. **Estado (20 out 2026):** feita no PR #369; handoff `tarefas/handoffs/T-202-backend.md`.
  12. **T-203 · frontend · Telas resolvidas** (depois da T-202). Usuários ("Escolha as filiais da pessoa", "A pessoa sai do sistema na hora"); Filial (preço do litro no bloco Operação, só para o administrador; nome curto; horário por dia com até 2 intervalos); seletor e listas pelo nome curto, sem cortar "Filial "; Aprovações (indicadores, contagens das abas, células do `resumo`; "Ver proposta" some até a venda ter tela); Importar (passos feitos quando a API mandar). CA-FIL-01 a 05, CA-APR-01 a 10. **Estado (20 out 2026):** feita no PR #373; handoff `tarefas/handoffs/T-203-frontend.md`.
  13. **T-204 · qa · Seed e critérios das decisões.** Horas dos dois pedidos aprovados (caso "Números da tela Aprovações em 07 out"); evento de 01 out na auditoria (CA-018-09 passa a 10 eventos, 1 em configurações, a tabela de preço; o convite é segurança, CA-018-10; corrigido na T-229); testes de aceitação de `assinatura.md` com o relógio de referência, à medida que as tarefas de código fecharem. **Estado (15 out 2026):** parte que dá com a main feita no PR #244 (horas dos pedidos aprovados no seed, CA-018-09 com 10 eventos, `test_apr_12_seed_*`, cobertura de CA-ASS e CA-APR; handoff `tarefas/handoffs/T-204-qa.md`). O resto entra com T-202, T-185, T-186, T-195, T-196 e T-197; a T-215 segue o mesmo caminho.

### T-211 · Regras dos pontos em aberto de 14 out
- **Agente:** produto · **Depende de:** T-190, T-193 · **Regras:** PLT-04, PLT-06, PLT-15 · **Estado:** regras e critérios escritos, PR a abrir. O dono aprovou o padrão nos 5: downgrade agendado que deixa de caber não acontece, com e-mail (A); a pausa começa no fim do período pago (A); desfazer o cancelamento pela tela até o último dia de acesso (A); reativar a `cancelada` só depois de paga a fatura em atraso (A); endereço da NFS-e nasce do endereço da filial matriz do passo 6, editável nos dados fiscais (B). Critérios CA-ASS-40 a 48 em `docs/qa/criterios/assinatura.md`; dados de referência "Desfazer o cancelamento da Moto Rápida", "Reativação da Moto Rápida com fatura em atraso", "Downgrade agendado que deixa de caber" e "Dados fiscais da Moto Rápida".
- **Tarefas (numeradas pelo orquestrador em 14 out 2026):**
  1. **T-194 (acréscimo) · arquiteto · Cancelar e pausar pelas decisões** (entra na T-194, se ainda aberta). Rota de desfazer o cancelamento (só administrador, até o último dia de acesso; recusa depois, e na empresa que cancelou na hora), `acoes.desfazer_cancelamento`, fatura cancelada (ou não gerada) nascendo de novo com o mesmo valor, vencimento e período, cobrada pela forma como na emissão; pausa que cancela a fatura do período seguinte já emitida; auditoria. CA-ASS-42 a 45. **Estado (15 out 2026):** feito junto com a T-194 (`cancelamento.md`).
  2. **T-213 · arquiteto · Assinatura: endereço e downgrade** (`assinatura.md`, modelo de dados). `Empresa.endereco_*` copiado do endereço da matriz quando ela é criada (passo 6, `filiais.md`), uma vez, sem ligação depois; a nota que esperava o endereço é pedida quando ele existe; seed com o endereço da Filial Centro (o "Caso do seed" deixa de dizer `endereco` nulo); o downgrade conferido na geração da fatura, já no contrato, ganha CA-ASS-40 e 41; a reativação deixa de ser `[decisão]` (o 409 `fatura_em_atraso` fica, CA-ASS-46). Avisar T-184 (seed e cópia), T-185 e T-187 (dados fiscais). **Estado (15 out 2026):** contrato ajustado, PR a abrir; handoff `tarefas/handoffs/T-213-arquiteto.md`.
  3. **T-214 · design-system · Tela `Onboarding-Filial` (desktop e celular).** O campo Endereço deixa de dizer "Mesmo endereço do CNPJ · Rua Barão do Rio Branco, 1200, Centro, Fortaleza" (nada lê o endereço do CNPJ): CEP que preenche rua, bairro e cidade, número e complemento, com o exemplo do seed (Av. Bezerra de Menezes, 1200, São Gerardo, Fortaleza, CE, CEP 60325-000), e a nota "Este endereço também vai na nota fiscal da sua assinatura. Você muda só a nota em Administração › Assinatura." Junto: na `Admin-Assinatura`, o estado de cancelamento marcado ("Assinatura cancelada. Você tem acesso até 21 nov.") com "Desfazer cancelamento". Pode ir com a T-200, se ainda aberta.
  4. **T-215 · qa · Seed e testes da T-211.** Endereço dos dados fiscais no seed igual ao da Filial Centro; testes de aceitação CA-ASS-40 a 48 com o relógio de referência, à medida que T-184, T-185, T-186 e T-195 fecharem (junto com a T-204, se ainda aberta). **Estado (21 out 2026):** feita na branch `t-215-testes-assinatura`, PR a abrir; handoff `tarefas/handoffs/T-215-qa.md`.

### T-216 · Vencimento da fatura na reativação
- **Agente:** produto · **Depende de:** T-211 · **Regras:** PLT-06, PLT-01 · **Estado:** regra e critério escritos, PR a abrir. Decisão do produto, a pedido do dono, em 14 out 2026: na reativação da `cancelada` pela equipe, com o último período pago ainda correndo, a fatura nova vence no dia seguinte ao fim dele e o dia de vencimento não muda; senão, vence no dia da volta, como antes. Critério CA-ASS-49; dado de referência "Reativação da Moto Rápida no período pago".
- **Tarefa (numerada pelo orquestrador em 14 out 2026):** **T-217 · arquiteto · Contrato da reativação** (`assinatura.md`, "Mudança de ciclo e reativação pela equipe"; `plataforma.md`, ação `reativar`). `plataforma.services.reativar_empresa`: o vencimento da fatura nova é o dia seguinte ao fim do último período de fatura `mensalidade` `paga`, quando ele ainda não acabou, e `dia_vencimento` fica como está; senão, vence no dia da volta e `dia_vencimento` passa a esse dia. Avisar a T-184 e a T-186 e quem fizer a reativação no backend; teste `test_plt_06_reativar_no_periodo_pago` (CA-ASS-49). **Estado (15 out 2026):** contrato ajustado, PR a abrir depois da T-213 (branch empilhada); handoff `tarefas/handoffs/T-217-arquiteto.md`.

### T-229 · Regras de cancelar e pausar (casos da T-194)
- **Agente:** produto · **Depende de:** T-194 · **Regras:** PLT-06, PLT-04, AUD-08, PLT-12 · **Estado:** regras e critérios escritos, PR a abrir. O dono aprovou a opção A nos 6 casos (15 out 2026):
  - cancelar em teste com a 1ª fatura paga segue a `ativa`, sem estorno;
  - desistir da pausa pela tela antes de ela começar;
  - mudar de plano ou pausar com o cancelamento marcado é recusado;
  - a diferença de upgrade continua devida durante a pausa;
  - o que fica no público depois do apagamento;
  - a recusa do Essencial para quem só vende (T-223).

  Critérios CA-ASS-54 a 58. Dados de referência: caso (d) do "Cancelamento da Moto Rápida" e desistência na "Pausa da Moto Rápida".
- **Junto, os pontos do arquiteto na T-201 (PR #227):**
  - CA-APR-10 com "O limite de Bruna é 5%." (sem artigo);
  - em `?categoria=configuracoes` o seed dá **1** evento (a tabela de preço de 01 out; o convite é segurança, CA-018-10), como o contrato diz. O item da T-204 foi corrigido; o item da T-201, acima, ainda diz 2, e o orquestrador corrige ao fechar o #227;
  - fornecedor e forma no pedido de despesa ficaram como `[decisão]` com padrão em "Pontos em aberto" das regras: **A**, a tela perde as duas células, como o contrato já faz. Se o dono confirmar, a tela `Aprovacoes` muda (design-system, T-028 ou T-200).
- **Tarefa (numerada pelo orquestrador em 15 out 2026):** **T-231 · arquiteto · `cancelamento.md` pela T-229.** Tirar as marcas `[decisão]` dos 5 casos. A desistência da pausa vai até o último dia do período pago, e "Voltar da pausa" fica para a `pausada`. O downgrade agendado antes do cancelamento continua e só vale se for desfeito (o contrato já mantém `plano_proximo`). CA-ASS-54 a 58 para a T-195; o critério de cancelar em teste com a 1ª paga pede `test_plt_06_cancelar_no_teste_com_a_1a_paga`. **Estado (15 out 2026):** contrato ajustado, PR a abrir depois da T-229 (branch `t-231-cancelamento-decisoes`, empilhada sobre a `t-229-regras-cancelar-pausar`); handoff `tarefas/handoffs/T-231-arquiteto.md`.

### T-230 · Revisão do MEI e do empresário individual no apagamento
- **Agente:** segurança · **Depende de:** T-229 · **Regras:** AUD-08, PLT-06 · **Estado:** entregue em 15 out 2026 (`docs/seguranca/2026-10-15-t230-mei-apagamento.md`, handoff `tarefas/handoffs/T-230-seguranca.md`); a decisão abaixo fica com o produto.
- **O quê:** depois do apagamento (`AUD-08`), a linha da empresa fica no público com razão social, CNPJ e endereço. Para o MEI e o empresário individual, a razão social traz o nome da pessoa, e o endereço pode ser a casa dela: são dados pessoais que ficam depois do apagamento.
- **Pronto quando:** a segurança diz, com base na LGPD, se esses dados podem ficar (registro fiscal das faturas e notas do Giro) e por quanto tempo, ou se a linha deve ficar só com o CNPJ e as faturas. Se precisar mudar a `AUD-08`, avisa o produto com a opção A ou B.
- **Junto:** o prazo de guarda das faturas fica com o dono e o contador ("Pontos em aberto" das regras); a segurança não decide o prazo, só se o dado pode ficar.

### T-235 · Regras do apagamento pela T-230
- **Agente:** produto · **Depende de:** T-230 · **Regras:** AUD-08, PLT-14, PLT-16, PLT-06, APR-03 · **Estado:** regras e critérios escritos, PR a abrir. O dono aprovou em 15 out 2026:
  - opção B do apagamento, para toda empresa;
  - (a) para a fatura atrasada no 90º dia, que guarda o e-mail de cobrança;
  - compra de novo sem teste e esperando a fatura atrasada (`PLT-16`, regra nova);
  - fornecedor e forma fora do pedido de despesa (A).

  Critérios CA-ASS-58 (reescrito pela B), CA-ASS-59 a 62, CA-APR-11. Dado de referência "Volta da Moto Rápida depois do apagamento".
- **Tarefa (numerada pelo orquestrador em 15 out 2026):** **T-236 · arquiteto · Contratos pela T-235** (consequências técnicas da opção B):
  - `assinatura.md`: `FaturaAssinatura.tomador_*` gravados ao pedir a nota (ou na baixa, sem nota) e imutáveis depois; `emitir_nota_fatura` lê o tomador da fatura (M-01, `test_plt_14_fatura_guarda_tomador`).
  - `cancelamento.md`, "O que fica no `public`": limpar também `razao_social`, `nome_exibicao` e `endereco_*`, e manter cidade e UF; a fatura `atrasada` guarda o `email_cobranca` até a baixa; o pagador no Asaas perde e-mail e telefone (B-01); depois da última fatura, limpar o `cnpj` (`test_aud_08_linha_apagada_so_com_cnpj`, `test_aud_08_fatura_atrasada_guarda_email`).
  - `auditoria.md`: no `public`, os eventos `empresa.*` com razão social, endereço e contato guardam "alterado" (M-03, `test_aud_08_auditoria_publica_sem_endereco`).
  - `plataforma.md`: `cnpj` único só entre empresas não apagadas (B-02); a compra de novo da `PLT-16` (sem teste, empresa `ativa` com a 1ª fatura vencendo na compra, as duas recusas e o aviso na tela de compra; `test_plt_16_*`, CA-ASS-61 e 62).
  - `aprovacoes.md`: o `resumo` do `APR-03` com a descrição da despesa (CA-APR-11).

  Depois, a T-195 (backend) entra junto, se ainda aberta.
  **Estado (15 out 2026):** contratos ajustados, PR a abrir depois da T-235 (branch `t-236-contratos-apagamento`, empilhada sobre a `t-235-regras-apagamento`); handoff `tarefas/handoffs/T-236-arquiteto.md`. Para a T-184 (em andamento): campos `tomador_*` e `email_cobranca` na `FaturaAssinatura`, `gravar_tomador` na baixa e o teste no sandbox do `anonimizar_pagador`.
- **Tarefa (numerada pelo orquestrador em 15 out 2026):** **T-237 · design-system · Tela `Aprovacoes` sem fornecedor.** No pedido de despesa (desktop e celular), tirar "Fornecedor" e "15 out · boleto" e mostrar categoria, descrição, veículo, valor e vencimento, com os pneus do seed (Manutenção, "Pneus (2)", PMZ-3E17, R$ 1.200,00, 07 out). Pode ir com a T-028 ou a T-200, se ainda abertas. Junto: a `Compra-Checkout` ganha o aviso "Este CNPJ já usou o teste grátis. A 1ª fatura vence hoje." (`PLT-16`).

### Divergência que sobrou da T-275 (design-system)
- [divergência] (T-275, para o design-system) `Veiculo-Desktop` mostra a foto "Pneu" entre as seis da vistoria, mas as posições fixas da `VIS-01` são frente, traseira, lados e painel; e mostra o lado da avaria em campo próprio, que a avaria não tem (o lado vai na descrição). O selo "Alugada" da referência fica "Alugado", que é o rótulo do caso "Estado do QXA-4B21 em 07 out" das regras: a tela muda, não a API.

### T-338 · Cotação da FIPE licenciada
- **Agente:** arquiteto · **Depende de:** T-337 · **Regras:** VEI-08, VEN-01 · **Pronto quando:** há uma comparação de 2 a 4 fornecedores (a própria FIPE e APIs pagas de terceiros) com preço mensal, o que a licença deixa fazer com a lista (guardar no repositório público ou só em armazenamento privado), cobertura de motos e carros com o tipo, preço de referência para a `VEN-01`, frequência e formato da entrega, e uma recomendação para o dono assinar. Se a licença proibir publicar a lista, a ADR do CSV fora do git fica pronta para o backend. Escolha do dono em 20 out 2026: opção B da T-337.
- **Estado (20 out 2026, arquiteto):** comparação no handoff `tarefas/handoffs/T-338-arquiteto.md` e ADR 0030 (proposta) pronta para o caso de o contrato proibir publicar. Só a própria FIPE licencia: o site diz "todos os direitos reservados", sem download nem API. As APIs pagas (fipe.api.br por R$ 59/mês, Tabela Fipe API por R$ 46,99/mês, fipeapi.site por R$ 50 a 100/mês) revendem dado coletado do site, sem termos de licença publicados, e não dão licença limpa. O preço da FIPE só sai por contato.

### T-265 · Código da leitura do CRLV-e (`VEI-08`, ADR 0026)
- **Agente:** backend, depois frontend · **Depende de:** T-247 (revisão da segurança), T-257 · **Regras:** VEI-08, VEI-01, VEI-03 · **Contrato:** `docs/api/veiculos.md` (`POST /api/veiculos/leitura-crlv/`) · **Pronto quando:** o parser com pypdf no processo filho com os limites da ADR 0026, calibrado com CRLV-e reais; um semáforo de leituras simultâneas (pedido do devops na T-258); nada do conteúdo em log ou Sentry; CA-247-01 a 07; a tela de cadastro com "Preencher pelo CRLV-e". A CNH-e (`CLI-11`) fica para a fase 2 (decisão de 16 out).
- **Estado (19 out 2026, backend):** parte do backend pronta na branch `t-265-leitura-crlv` (empilhada sobre a T-257, PR #351), handoff `tarefas/handoffs/T-265-backend.md`. Falta: a tela com "Preencher pelo CRLV-e" (frontend) e a calibração com CRLV-e reais (equipe, sem o arquivo entrar no repositório).

### T-286 · Contrato das Movimentações
- **Contrato feito (16 out 2026):** PR #288 (ADR 0028, `docs/api/movimentacoes.md`; handoff `tarefas/handoffs/T-286-arquiteto.md`). O código vai na T-288 (backend) e na T-289 (frontend), pelo Pronto quando abaixo.
- **Agente:** arquiteto · **Depende de:** T-283 · **Regras:** MOV-01 a MOV-06, VEI-04, FIN-05, APR-03 · **Telas:** Movimentacoes-*, Movimentacao-Nova-*, Movimentacao-Chegada-Mobile · **Pronto quando:** contrato e modelo de dados das Movimentações pelo handoff da T-283 (modelo, estados, paradas e despesa, chegada com km, combustível e fotos, permissões, "Transferir" da ficha e `acoes.movimentar`), com a ADR se houver decisão técnica nova. Depois, o orquestrador numera backend e frontend.
- **Estado (16 out 2026):** contrato em `docs/api/movimentacoes.md`, ADR 0028 (app `movimentacoes` no nível 11), itens 26 e 27 em `modelo-de-dados.md`, reflexos em `veiculos.md`, `financeiro.md` e `contas.md`. Branch `t-286-contrato-movimentacoes`, empilhada sobre a `t-283-decisoes-16-out`, com a `t-275-ficha-veiculo-api` mesclada; handoff `tarefas/handoffs/T-286-arquiteto.md`.
- **Pronto quando (backend, a numerar):** app `movimentacoes` com os models, a máquina de estados, as rotas do contrato e o local de apoio; em `veiculos`, o status `em_movimentacao`, o `travar` público, `transferir` com a origem, os blocos `movimentacao_aberta` e `movimentacoes`, `acoes.movimentar` e `?em_movimentacao=true`; `locacoes.services.confirmar` travando o veículo; em `financeiro`, a origem `movimentacao`, `sem_nota` e a rota da nota; `pode.movimentacoes` e o item de menu; `AUT-06` tratando `em_movimentacao` como `alugado`; a rota `transferir` sai junto com o frontend. Testes `test_mov_01_*` a `test_mov_06_*` pelos CA-246-01 a 16 (a despesa do CA-246-02 em 3500 e as despesas de outubro em 710170) e o teste de concorrência (iniciar e confirmar a locação ao mesmo tempo). OpenAPI regenerado e `api:gerar`.
- **Pronto quando (frontend, a numerar, depois do backend):** `Movimentacoes` (quadro pelo `GET /api/movimentacoes/quadro/`), `Movimentacao-Nova` (com "Novo local" na parada), `Movimentacao-Chegada-Mobile` (fotos uma por vez, depois a confirmação), "Transferir" e "Movimentar" da ficha abrindo a Nova movimentação, a marca "sem nota" e "Anexar nota" em `Despesas`, tudo pelos `acoes` e textos da API.
- Leitura do arquiteto, **aceita pelo produto (T-290)** e registrada na `MOV-03`: o veículo `disponivel` com locação `aguardando_retirada` (início hoje) conta como "reservado" na `MOV-03` e não se movimenta (409 `MOV-03`), porque já tem dono para hoje.


### Textos da T-185 (parte 1) fora do contrato · respondidos na T-290
- **Cartão no anual (produto, 16 out 2026): fica "todo ano".** "Cartão Visa final 4242 · cobrança automática todo ano" no ciclo anual, "todo mês" no mensal (`PLT-13`). O arquiteto acrescenta a linha do anual na tabela da forma em `assinatura.md`.
- **409 `valor_mudou` (produto, 16 out 2026): troca o texto.** Fica "O valor da diferença mudou. Confira o novo valor antes de confirmar." (o texto do backend repetia "mudança mudou"). O `detalhes.diferenca_centavos` continua, para a tela mostrar o valor novo. O desfazer no dia da virada fica como está: "A mudança para o plano Essencial já vale desde 22 nov.". O arquiteto põe os dois no contrato, e o backend troca o texto do 409 na parte 2 ou num commit da parte 1.

### [decisão] Baixa de veículo com movimentação aberta (MOV-03, levantada na T-300, T-302)

### T-028 · Limpar dados de exemplo das telas
- **Agente:** design-system · **Depende de:** T-004 · **Pronto quando:** os números das telas batem com as regras e o seed. Já se sabe de: Patrícia (LOC-2812) aparece em Contas a receber com parcela de R$ 279,00 (plano Entregador, placa SAB-2K90), mas é mensal NMax SBC-0J44 nas outras telas; Marcos (LOC-2850) aparece com a placa SBC-0J44; ficha do veículo QXA-4B21 mostra "Plano padrão Semanal R$ 299,40" (Street agora é R$ 329,00); Juliana aparece "em dia" em Clientes e com parcela atrasada em Contas a receber; Financeiro mostra "3 clientes com 7+ dias R$ 1.299,40". Corrigir no canvas e em `docs/telas/html/`. Inclui `Despesas-Desktop` e `Despesas-Mobile`: aguardando aprovação é R$ 1.200,00 (não R$ 1.386,40) e o IPVA de R$ 186,40 nasce `a_pagar` (FIN-05), apontado pelo qa na T-040.
- **Estado do QXA-4B21 (T-112, decisão do dono em 09/10, opção A):** corrigir Frota, Veiculo, Main, Vistoriador e a OS-119 em Manutencao conforme o caso "Estado do QXA-4B21 em 07 out" dos dados de referência e as divergências levantadas pelo produto em T-112 (acima, em Pontos em aberto): Alugado no tom `solido` (não azul) e "Colocar à venda" só em veículo `disponivel`.
- **Da T-152 (12 out 2026):** `Financeiro` (desktop e celular) sem "Saldo em contas", "Fluxo de caixa previsto", "Conciliar", "Aprovar despesa", "Pagar OS-0193", "Cobrar 2 clientes" em Para hoje e o seletor de período; "Sai hoje" e o contador "Contas a pagar" pelo seed (0 em 07 out); `Receber` sem "Exportar"; no menu das telas, "Locações" é 51 no seed (42 da carteira e 9 reservas) e "Usuários" não tem número (nenhum convite pendente).
- **Da T-176 (13 out 2026):** `Despesas-Desktop` e `Despesas-Mobile` com "Vencimento" e "Já paguei em dinheiro, pelo caixa" no formulário, "Foto da nota" obrigatória, o diálogo do detalhe (pagar, aprovar, recusar com motivo) e "Despesa por veículo" R$ 82,17 (não R$ 82); "Exportar" e a busca ficam. Regras `FIN-05`, `FIN-06`, `FIN-16`.

## Dúvidas abertas da T-020 (frontend)

- Resolvido na T-047: **Menu por permissão.** `eu.pode` não traz uma chave por item de menu; o frontend mapeia item -> chave em `frontend/src/lib/menu.ts` (ex.: Comissões e Conciliação por `financeiro_pagar`, Relatórios por `painel`, Locações por `locacoes_criar || vistorias_fazer`). Proposta: a API devolver `menu` (lista de módulos liberados) para a tela não inferir. Dono: arquiteto + produto (USR-05).
- Resolvido na T-047: **Início por perfil.** Vistoriador tem `painel: "nao"`; a T-020 mostra um aviso no lugar da visão geral. Falta definir a rota inicial de vistoriador, vendedor, gerente e financeiro (telas de início por perfil).
- Resolvido na T-047: **Contadores do menu e tela Main** vêm de `relatorios` (agregados), sem contrato em `docs/api/`. Hoje são dados falsos. Dono: arquiteto.
- **Pedido ao design-system:** seletor de filial com lista (USR-07, "Todas as filiais" para administrador); diálogo/gaveta para o menu do celular; KPI com valor longo ("R$ 18,4 mil") quebra em 3 linhas a 390px.

- Resolvido na T-190: (T-169, Usuários) rótulos neutros e "a pessoa" nos textos ("Escolha as filiais da pessoa", "A pessoa sai do sistema na hora"); sem busca e filtros no MVP; painel com redefinir 2 etapas, sessões, reativar e cancelar convite e a gaveta no celular aprovados; textos de apoio revisados. Propostas 9 e 12 da T-190.

- Resolvido na T-190: (T-168, Filiais) nome curto entra (`FIL-01`); o preço do litro entra no bloco Operação, editado pelo administrador (`DEV-01`, D11); feriados só ao editar e "Ver painel da filial" aprovados; o horário precisa ser por dia com até 2 intervalos (`FIL-01`); Telefone no celular. Propostas 9, 10 e 12 da T-190.
- Resolvido na T-190: (T-172, Importar) o arquiteto expõe o andamento dos passos; Voltar, Salvar e sair e Continuar provisórios aprovados; `/implantacao/...` sem menu aprovado; "Corrigir aqui" dentro da lista; download da planilha com login a conferir no compose (devops). Propostas 9, 10 e 12 da T-190.
- Resolvido na T-190: (T-175, Aprovações) indicadores e contagens das abas entram com a `APR-12` (D12); o pedido ganha o bloco `resumo` por tipo; a frase das 4 horas sai (`APR-08`, fase 2); "Meus pedidos" aprovado; "Ver proposta" some até a venda ter tela. Propostas 9 a 12 da T-190.
- Resolvido na T-190: (T-183, Assinatura) [D-1] a [D-10] respondidas nas regras `PLT-01` a `PLT-06` e `PLT-11` a `PLT-15` (ver a seção da T-183). Cancelar e pausar (`PLT-06`) entram no MVP: propostas 3, 4 e 7 da T-190.
- Resolvido na T-223 (dono, 15 out 2026): **Mudar o ramo com algo aberto** (T-192): opção B, recusado como o downgrade; deixar de alugar conta as locações `aguardando_retirada`, `ativa` e `devolucao_atrasada`; deixar de vender, as vendas abertas e as comissões não pagas (`PLT-12`, CA-ASS-50). Muda o padrão da ADR 0024, que desligava sem conferir.
- Resolvido na T-223 (dono, 15 out 2026): **"Só vende" no Essencial** (T-192): opção A, a recomendação do arquiteto; o passo 7 do Essencial mostra "vende" com o aviso "Vendas faz parte do plano Profissional." e só deixa escolher "aluga" ou "aluga e vende"; vendas e comissões ligam sozinhas ao subir de plano. Daí decorre que o downgrade para o Essencial de quem só vende é recusado (`PLT-12`, etapa 7, CA-ASS-51 e 52).
- Resolvido na T-223 (dono, 15 out 2026): **Comissão de locação no Essencial** (T-192): opção A, como a ADR 0024; não é lançada, e depois do upgrade nasce só para as locações confirmadas a partir dele (`PLT-12`, `FIN-09`, CA-ASS-53).
- Resolvido na T-223: (T-192) CA-ASS-15 lista também o que está aberto no seed de 07 out: 1 despesa aguardando aprovação (pneus) e 2 a pagar (IPVA ROE2A88 e luz); o seed não tem OS, venda nem comissão aberta.
- Resolvido na T-224 (arquiteto, PR a abrir): ADR 0024 revista (itens 7, 9, 10 e 11) e contratos pelas decisões da T-223: `GET` e `PUT /api/ramo/` em `docs/api/empresas.md` (passo 7 e Configurações, `atividades_aceitas` e o aviso por plano, recusa 422 `PLT-12` com `detalhes.abertos` e o grupo novo `locacoes`); downgrade de quem só vende recusado com `detalhes.atividade` e o 422 do CA-ASS-15 com os `abertos` do seed em `docs/api/assinatura.md`; `recursos_para` e `atividades_aceitas` em `plataforma.md`; comissão de locação só com o módulo ligado na confirmação em `locacoes.md`.
- Pedido ao design-system (T-224): atendido na T-253 (telas `Admin-Ramo-*`, ver `tarefas/handoffs/T-253-design-system.md`).
- [divergência] Troca do ramo (T-253, para a T-196 e o frontend): (1) `GET /api/configuracoes/` precisa de um cartão `ramo` ("O que a empresa faz", "Locação, venda e tipos de veículo") para o hub `Config-*` mostrar o atalho; hoje a referência o traz fixo. (2) O CA-ASS-50 diz "1 comissão não paga" e a API devolve "1 comissão a pagar" (já com o produto, T-224); a tela mostra o `abertos_texto` da API. (3) No seed de 07 out a Moto Rápida tem 51 locações abertas (42 da carteira e 9 reservas, T-019), então "deixar de alugar" mostra "51 locações abertas"; o "1 locação aberta" do CA-ASS-50 é a fixture do teste. (4) O `Onboarding-Ramo` ainda mostra "Como você aluga", "CNH exigida" e nove módulos com nomes que a API não usa, e não mostra o aviso do Essencial nem as opções por `atividades_aceitas`; a tela do passo 7 precisa seguir `Admin-Ramo-*` (tarefa nova para o design-system, se o produto confirmar).
- Para o produto (T-224): (1) a recusa de "só vende" no `PUT /api/ramo/` do Essencial, que a tela não deixa acontecer, usa "O plano Essencial não inclui vendas. Escolha locação, ou locação e venda." (texto do arquiteto; trocar se quiser); (2) o CA-ASS-50 diz "1 comissão não paga" e a API devolve o texto do grupo `comissoes` já contratado, "1 comissão a pagar"; ajustar o critério ou pedir a troca do texto.

- Pedido ao design-system (T-224): a troca do ramo em Configurações (`PLT-12`) não tem tela de referência nem cartão em `GET /api/configuracoes/`. A rota já existe no contrato (`PUT /api/ramo/`, `empresas.md`); a tela pode reaproveitar o `Onboarding-Ramo` e mostrar a recusa com o `abertos_texto`.
- **Respondido (produto):** (1) na T-261, o texto do arquiteto fica: a tela não deixa chegar à recusa, e ele diz o que escolher; (2) na T-256, o CA-ASS-50 passou ao texto da API. Para o produto (T-224): (1) a recusa de "só vende" no `PUT /api/ramo/` do Essencial, que a tela não deixa acontecer, usa "O plano Essencial não inclui vendas. Escolha locação, ou locação e venda." (texto do arquiteto; trocar se quiser); (2) o CA-ASS-50 diz "1 comissão não paga" e a API devolve o texto do grupo `comissoes` já contratado, "1 comissão a pagar"; ajustar o critério ou pedir a troca do texto.
- Proposta do produto (T-223, para a T-196, backend, depois da T-224): somar `test_plt_12_troca_de_ramo_com_algo_aberto`, `test_plt_12_essencial_sem_so_vende`, `test_plt_12_downgrade_so_vende` e `test_plt_12_comissao_so_depois_do_upgrade`, e o `test_plt_04_downgrade_nao_cabe` conferindo os `abertos` do seed (despesas 1 aguardando aprovação e 2 a pagar). Critérios: CA-ASS-15 e CA-ASS-22 a 25, 50 a 53. O frontend do passo 7 (`Onboarding-Ramo`) e de Configurações mostra as opções e a recusa que a API devolve.
- Resolvido na T-235 (dono, 15 out 2026): opção A, a tela perde as duas células e mostra categoria, descrição, veículo, valor e vencimento (CA-APR-11). O `resumo` do contrato ganha a descrição.

- Resolvido na T-263 (arquiteto): `acoes.gerar_contrato` no detalhe da locação (`locacoes.md`); a tela deixa de deduzir. Tarefa abaixo.

## Fase 2 em diante

Vendas e aprovações (VEN, APR), despesas, comissões e conciliação (FIN-05 a FIN-13), manutenção (MAN), automações (AUT), implantação self-service (IMP), relatórios e DRE, exportação (AUD-06, AUD-07). A cobrança da assinatura, cancelar e pausar e a `AUD-08` entraram no MVP em 14 out 2026 (T-183, T-190); continuam aqui a `Plat-Cobranca` e os adicionais. Da exportação (`AUD-07`), o MVP tem só a auditoria em CSV (T-018); a fase 2 traz os outros itens (clientes, veículos, locações e contratos, financeiro, vistorias e fotos), a planilha (.xlsx, dependência nova registrada no PR), o backup completo em ZIP com as 2 etapas recentes, o backup mensal (`AUT-11`) com o cartão da tela, a exportação da plataforma (`/api/plataforma/exportacoes/`), o pedido do titular (`AUD-06`, à mão até lá) e o prazo após o cancelamento (`AUD-08`), decisão do dono de 12 out 2026 (T-151). O orquestrador quebra em tarefas quando a fase 1 fechar.

### T-430 · Contrato da compra pública (feita, aguardando merge)
- **Agente:** arquiteto · **Regras:** PLT-01, PLT-11, PLT-13, PLT-16, USR-01, IMP-06 · **Contrato:** `docs/api/compra.md` · Handoff: `tarefas/handoffs/T-430-arquiteto.md`. Liberada pelo dono em 03 nov 2026.
- **Decidido pelo dono em 03 nov 2026** ("Aprovo os padrões"): D-430-01 código no e-mail antes de criar; D-430-02 campo "Endereço de acesso" no checkout, sugerido e editável; D-430-03 sem consulta à Receita, a pessoa digita razão social, cidade e UF; D-430-04 a checagem do CNPJ responde, com 20 por hora por IP; D-430-06 o link do convite abre uma vez na `Compra-Pronto`; D-430-08 teto de 50 empresas por dia; D-430-09 sem captcha por agora; D-430-10 "Entrar" sai da `Compra-Planos`; D-430-11 "Tamanho da frota" sai do checkout.
- **[decisão] aberta** D-430-05: textos dos Termos de uso e do Acordo de tratamento de dados. Não bloqueia a T-432 nem a T-433, mas a compra não entra no ar sem eles.
- **[divergência]** D-430-07: a `Compra-Pronto` diz 48 horas; vale a `USR-01` (7 dias). O design-system corrige na T-434.

### T-431 · Revisão da segurança da compra pública
- **Mudou em 05 nov 2026:** o código já existe (T-435). A revisão lê o contrato e o código: `apps/plataforma/compra.py`, `apps/plataforma/api/compra.py`, `integracoes/cnpj` (ADR 0039).
- **Agente:** seguranca · **Depende de:** T-430 · **Regras:** PLT-16, USR-01, AUD (auditoria no `public`) · **Contrato:** `docs/api/compra.md`
- **Pronto quando:** relatório em `docs/seguranca/` sobre as rotas anônimas: limites por IP, e-mail e CNPJ, código do e-mail (tamanho, prazo, tentativas, comparação), enumeração de CNPJ e de subdomínio (D-430-04), link do convite na `Compra-Pronto` (D-430-06), teto diário (D-430-08), IP atrás do proxy (ADR 0033), dados pessoais do pedido não confirmado e o que vai para log e Sentry; achados com gravidade e o arquiteto ajusta o contrato antes da T-432.

### T-434 · Ajuste das telas da compra pública
- **Mudou em 05 nov 2026 (T-435, ADR 0039):** o checkout volta a mostrar a frase "Moto Rápida Locações Ltda · Fortaleza, CE · CNPJ ativo" com os dados da BrasilAPI, e razão social, nome, cidade e UF viram campos editáveis preenchidos pela consulta. O frontend já faz assim.
- **Agente:** design-system · **Depende de:** T-430 · **Regras:** PLT-11, PLT-16, USR-01 · **Telas:** Compra-Planos, Compra-Checkout, Compra-Pronto (desktop e celular) · **Contrato:** `docs/api/compra.md`, "Ajustes das telas"
- **Pronto quando:** `Compra-Planos` sem o Completo, com o texto da fase 1 do Profissional e sem o "Entrar" (D-430-10); `Compra-Checkout` com o campo "Endereço de acesso" (D-430-02), razão social, cidade e UF digitados no lugar da frase "CNPJ ativo" (D-430-03), sem "Tamanho da frota hoje" (D-430-11) e com o passo do código de 6 dígitos e "Reenviar código"; `Compra-Pronto` com "O link vale por 7 dias." (D-430-07); nota de mudança no `docs/telas/README.md`.

### Telas novas do painel da plataforma (T-409)
- **Origem:** 48 telas `Plat-*` vindas do canvas em 28 out 2026, listadas em `docs/telas/README.md`, "Painel da plataforma: telas da fase 2". Sem contrato nem tarefa.
- **Decidido pelo dono em 30 out 2026:** Financeiro, Despesas e Configurações da plataforma não têm regra em `docs/regras-de-negocio.md`, mas ficam na fase 2. O produto escreve as regras a partir das telas e leva as dúvidas ao dono.
- **Decidido pelo dono em 30 out 2026:** Novo adicional e Editar adicional dependem da `PLT-03` (adicionais fora do MVP) e ficam parados até o dono definir os adicionais e os preços. A `Plat-Planos` ganha o bloco de adicionais junto.
- **Para o design-system, quando a fase 2 abrir:** as telas `Plat-*` e `Plataforma` que já estavam no repositório têm o menu lateral antigo e não levam às telas novas. Passar o grupo "Finanças" e Configurações para elas, mantendo os ajustes já feitos (CNPJ do seed, 14 dias de teste, catálogo da `PLT-11`).
- **Notas fiscais:** dependem da T-197 (NFS-e da assinatura, `PLT-15`).

### T-427 · CI: testar só o que mudou no PR (feita, aguardando merge)
- **Agente:** devops · **Origem:** pedido do dono em 03 nov 2026 (menos minuto de Actions por PR). Handoff: `tarefas/handoffs/T-427-devops.md`.
- **Pronto quando:** PR para a `develop` roda pytest só nos apps tocados e Vitest só nos testes afetados; push na `develop` e PR para a `main` rodam a suíte inteira; o risco está em `infra/README.md`, "CI: o que cada gatilho roda".

### T-429 · Correções do CI da T-427 (feita, aguardando merge)
- **Agente:** devops · **Origem:** falhas do CI no PR #469 e na `develop` (a963feb0). Handoff: `tarefas/handoffs/T-429-devops.md`.
- **Pronto quando:** o Vitest `--changed` roda em PR de frontend e a criação dos papéis de teste não derruba worker do xdist.

### T-425 · Conferência automática da página com a tela de referência
- **Agentes:** qa, com o design-system · **Origem:** T-424 (`docs/agentes/telas-do-canvas.md`, "Conferência lado a lado"). Não começa até o dono liberar.
- **Pronto quando:** um teste do Playwright abre a tela de `docs/telas/html` e a página do app com o seed, a 1440 e 390 px, e grava as duas capturas lado a lado numa pasta do handoff; roda por rota (`make` ou script do `frontend/package.json`); serve para o frontend anexar no handoff e para a revisão do design-system. Sem comparação por pixel, porque os números e os componentes mudam de propósito.
- **Feita em 03 nov 2026** (branch `t-425-conferencia-lado-a-lado`, handoff `tarefas/handoffs/T-425-qa.md`): `npm run conferencia` com 23 telas a 1440 e 390 px, imagem lado a lado e `resumo.md`; uso em `docs/agentes/telas-do-canvas.md`. **Próximo:** design-system revisa a lista; frontend anexa a pasta no handoff das tarefas de página.

### Notas do dono de 29 out 2026 (abertura da fase 2)

A fase 2 foi aberta pelo dono em 29 out 2026, **sem atividade iniciada**: nenhuma tarefa abaixo começa até o dono liberar. As 11 notas vêm da aba Notas do painel "Progresso do Giro" (criadas em 29 out) e foram detalhadas com as respostas do dono no mesmo dia. A tela de Veículos (ficha e editar) está liberada para a fase 2, inclusive os botões parados da ficha (decisão de 20 out revista). Ordem sugerida: bugs, depois o que só pede tela, depois o que pede regra nova.

#### T-410 · Locação confirmada reserva o veículo e só cobra depois da retirada (Bug #1)
- **Agentes:** produto (regra), depois backend e frontend · **Regras:** `LOC-12`, `MOV-03`, tabela de estados do veículo, `FIN` das parcelas · **Origem:** nota "Bug #1 - veiculo disponivel sem estar".
- **O caso:** a Honda Biz 125 CDL-0B10 aparece "disponível", mas a movimentação recusa por estar na LOC-2866 (criada na mão, fora do seed). A locação nunca foi retirada (falta o 1º pagamento) e as parcelas já contam como atrasadas, com a devolução para 05 nov. Hoje o veículo só vira `reservado` com início futuro (`locacoes/services.py:540-547`); com início hoje ou passado, fica `disponivel` até a ativação.
- **Decisões do dono (29 out):** a moto não saiu da loja. Locação confirmada **reserva o veículo** na hora, mesmo com início hoje ou passado, e ele sai do "disponível". As parcelas **só começam a vencer na retirada**; antes dela, nada fica atrasado.
- **Pronto quando:** o produto ajusta a tabela de estados e a regra das parcelas (com nota de mudança); o backend reserva na confirmação para qualquer data de início e gera o calendário de parcelas a partir da ativação, com teste com o código da regra no nome; lista e ficha mostram "Reservado na LOC-x"; o seed ou um comando acerta locações já abertas nesse estado no ambiente de desenvolvimento.
- **Decidido pelo dono em 30 out 2026:** a locação confirmada que não é retirada em 3 dias, contados da data de início, é cancelada sozinha, e o veículo volta a `disponivel`. O gerente recebe aviso no dia anterior ao cancelamento. O produto registra na `LOC-12`.
- **Parte do produto feita em 03 nov 2026** (`tarefas/handoffs/T-410-produto.md`): tabela de transições do veículo, `LOC-05` ("Nada vence antes da retirada"), `LOC-12` (cancelamento automático e aviso), `FIN-03`, `AUT-17` nova, `MOV-03` e dois casos do seed (LOC-2856), com notas de mudança; critérios em `docs/qa/criterios/T-410.md` (CA-410-01 a 23). Três pontos em aberto para o dono, valendo o padrão A até a resposta: período contado da data de início, último dia para retirar no início + 3, sem aviso ao cliente. **Próximo:** arquiteto confere o contrato (`inicio_vencido`, o rótulo "Reservado na LOC-x", a notificação nova); depois backend (reserva na confirmação, contas sem atraso antes da retirada, `AUT-17`, acerto do ambiente de desenvolvimento) e frontend.
- **Parte do arquiteto feita em 03 nov 2026** (`tarefas/handoffs/T-410-arquiteto.md`, ADR 0035): contrato em `docs/api/locacoes.md` (reserva na confirmação com qualquer início, 409 `inicio_vencido` e o impedimento na simulação, `prazo_retirada` no detalhe, "Cancelamento automático" com a `AUT-17` às 00:10 e 08:00, evento `locacoes.locacao_cancelada`), `veiculos.md` ("Reservado na LOC-x" no `situacao.rotulo` e o bloco `reserva`), `financeiro.md` (`aguarda_retirada` e `liberada_em` na conta, `q_atrasada` e `q_vence_hoje` como únicas expressões do atraso, `FIN-03` com o dia da retirada) e o modelo de dados. **Próximo:** backend (tudo do handoff, numa branch), depois frontend (rótulo e impedimento pela API; pouco muda na tela).
- **Parte do frontend feita em 04 nov 2026** (PR #457, `tarefas/handoffs/T-410-frontend.md`): rótulo e link da reserva na ficha, falsos ajustados, teste. O seletor de veículo já só lista `disponivel` e a tela já mostra impedimento e mensagem do 409.
- **Fica para depois (push):** a `AUT-17` avisa no sino e por e-mail. O push que a regra pede não existe no código nem tem contrato (`PreferenciaNotificacao` só no modelo de dados); entra quando houver tarefa do canal de push, sem mudar a `AUT-17`. Orquestrador decide se abre a tarefa.
- **Parte do backend feita em 03 nov 2026** (branch `t-410-backend-reserva`, `tarefas/handoffs/T-410-backend.md`): conta com `aguarda_retirada` e `liberada_em` (migração `financeiro.0009`), `q_atrasada` e `q_vence_hoje` em todo atraso de conta a receber, `FIN-03` com o dia da retirada, reserva na confirmação com qualquer início, 409 `inicio_vencido`, `prazo_retirada`, `cancelamento.automatico`, `AUT-17` (00:10 e 08:00, sino e e-mail), evento `locacoes.locacao_cancelada` com a saída em rascunho descartada, bloco `reserva` e "Reservado na LOC-x" no veículo, comando `acertar_reservas_t410`. **Próximo:** frontend (rótulo e impedimento pela API, `npm run api:gerar`), depois QA.
- [decisão] (backend, T-410; para o produto e o arquiteto) **LOC-2856 no seed de conferência (CA-410-06).** No seed de desenvolvimento (`seed/carteira.py`, T-138), a LOC-2856 nasce `ativa`, com o SAK-1D39 `alugado` ("SAK1D39 fica alugado", `seed/frota.py`), e não `aguardando_retirada`. Passá-la para `aguardando_retirada` com o SAK-1D39 `reservado` muda números documentados: ou "Alugados 42" e "Reserv. 9" do `docs/api/painel.md` (vira 41 e 10), ou as "42 + 9" locações do seed (sobra um `alugado` sem locação). **Padrão no código:** o seed de conferência ficou como estava; nos testes de aceitação, a LOC-2856 já nasce pelos serviços e o SAK-1D39 fica `reservado` (CA-410-06 coberto ali). Pede escolher: (A) manter assim e ajustar o CA-410-06 para o cenário dos testes; (B) mudar o seed de conferência e os números do painel para 41 alugados e 10 reservados.

#### T-411 · Copiar o link nas ações que enviam ao cliente
- **Agentes:** arquiteto (contrato) e segurança (revisão), depois backend e frontend · **Regras:** `USR-01` (modelo do "Copiar link do convite"), contratos, `AUT-03`, `DEV`, `PLT-13`, `PLT-14`, `S-15` · **Origem:** nota "Função de copiar links".
- **Decisão do dono (29 out):** além de enviar, a tela mostra o link para copiar e mandar à mão em quatro ações: contrato para assinar, cobrança da parcela, recibo da devolução e fatura da assinatura.
- **Ponto técnico:** o link de assinatura do contrato guarda só o hash do token (`S-15`), então o link só pode ser mostrado na hora em que é gerado ou reenviado, como o `POST /api/usuarios/{id}/link-convite/` (resposta única, `no-store`). A cobrança já devolve `pix_copia_e_cola`, `linha_digitavel` e `boleto_url`.
- **Pronto quando:** contratos atualizados nas quatro rotas, revisão da Segurança sem achado alto, campo ou pop-up "Copiar link" nas quatro telas, com teste.
- **Revisão da Segurança do contrato feita em 03 nov 2026** (`tarefas/handoffs/T-411-seguranca.md`): nenhum achado alto. Antes do backend, o arquiteto acrescenta ao contrato M-01 (suporte sem `boleto_url` nem `copiar_cobranca`, e sem os links do boleto e da página da fatura; `AUD-09`) e M-02 (a assinatura pelo link copiado registra o canal e quem gerou; `LOC-15`). Baixos: B-01 (aviso ao administrador quando o cartão guardado muda), B-02 (o retry do envio não mata o link copiado) e B-03 (`/recibo` com `noindex`, `no-store`, escopos próprios e teste entre empresas).
- **Parte do arquiteto feita em 03 nov 2026** (`tarefas/handoffs/T-411-arquiteto.md`): visão geral em `docs/api/copiar-link.md`. Contrato e recibo ganham rota que gera o link na hora e o devolve uma vez (`POST /api/locacoes/{id}/contrato/link/`, `POST /api/devolucoes/{id}/recibo/link/`, mais a página pública `/recibo` com `POST /api/publico/recibos/consultar/` e o token do recibo na `Devolucao`); cobrança e fatura copiam o que a API já devolve (`acoes.copiar_cobranca`; o `cobranca` do "Pagar" da fatura). **Próximo:** Segurança revisa (pontos no handoff); depois backend e frontend.
- **Textos do produto feitos em 05 nov 2026** (`tarefas/handoffs/T-411-T-420-produto-textos.md`): aviso junto do link copiado, "Mande o link só ao cliente. Só ele pode assinar, e o contrato registra que você copiou o link." (passo 3 do fluxo da locação), e o e-mail do cartão guardado que muda, com assunto e texto (`PLT-13`, `assinatura.md`). Nas regras, nos contratos `copiar-link.md`, `locacoes.md` e `assinatura.md`.
- **T-436 (parte da tela) feita em 05 nov 2026** (PR #483, branch `t-431-tela-recibo-publico`, `tarefas/handoffs/T-436-design-system.md`): telas de referência da página pública do recibo (`/recibo#<token>`, `Recibo-Desktop.dc.html` e `Recibo-Mobile.dc.html`) na casca pública white label, dados do veículo, data, acerto de caução/cobranças (`DEV-01` a `DEV-03`), grade de fotos com visualizador lightbox integrado, estados de link vencido (410) e inválido (404).
- **Parte do backend feita em 05 nov 2026** (PR #482, branch `t-411-backend-copiar-link`, `tarefas/handoffs/T-411-backend.md`): rotas `contrato/link/`, `recibo/link/` e `publico/recibos/consultar/`, canal do token na prova da assinatura (M-02), fila sem matar o link copiado (B-02), recibo público com escopos próprios e `recibo_aberto` (B-03), suporte sem `boleto_url` e sem os links da fatura e `acoes.copiar_cobranca` (M-01), e-mail do cartão trocado com o texto do produto (B-01), tokens anulados na anonimização. A assinatura passou a aceitar o contrato `gerado` com PDF (link copiado antes do envio): conferido pelo arquiteto, cabe nas regras e no contrato; transições documentadas em 05 nov 2026 em `contratos.md` ("Estados e transições do contrato") e no item 15 do modelo de dados (PR #485, branch `t-411-contrato-transicoes`). **Próximo:** frontend (`npm run api:gerar`, `acoes` na devolução), depois segurança (revisão do código) e QA.
- **Parte do frontend feita em 05 nov 2026** (mesmo PR #482, `tarefas/handoffs/T-411-frontend.md`): Copiar link nas quatro telas por `acoes`, link só no estado da mutação, aviso do produto no contrato. **Falta:** a página pública `/recibo` no frontend (o link do recibo ainda não abre nada), a pedir ao Orquestrador.
- **Decisão do dono em 05 nov 2026:** enquanto a página `/recibo` não existe, o link do recibo fica desligado. O backend pôs a configuração `GIRO_RECIBO_PUBLICO`, desligada por padrão, no mesmo PR #482: `acoes.copiar_link_recibo` vem false, `recibo/link/` responde 409 `recibo_publico_desligado` e a consulta pública responde 404 (`copiar-link.md`). A página fica na T-436.

#### T-436 · Página pública do recibo (`/recibo`)
- **Agentes:** design-system (tela), depois frontend · **Regras:** `DEV-02`, `S-15`, `AUD-05` · **Origem:** T-411, decisão do dono de 05 nov 2026 (link do recibo desligado até a página existir).
- **O que é:** a página pública `/recibo` do cliente final, fora da casca da empresa, como a `/assinar`. Ela lê o token do fragmento, apaga-o da barra com `history.replaceState`, chama `POST /api/publico/recibos/consultar/` e mostra a marca da locadora, "Recibo da devolução da LOC-2836", o primeiro nome do cliente e o botão "Baixar recibo", que pede a URL do PDF de novo a cada clique. Rodapé "Tecnologia Giro". Com 404 ou 410: "Este link venceu ou não existe. Peça um novo à locadora." A resposta da página leva `Cache-Control: no-store` e `noindex`. Contrato em `docs/api/vistorias.md` ("POST /api/publico/recibos/consultar/") e `copiar-link.md`.
- **Pronto quando:** a tela desenhada (desktop e celular), a página com teste, e o devops ligando `GIRO_RECIBO_PUBLICO=1` em cada ambiente na entrega. Com a configuração ligada, o botão "Copiar link do recibo" aparece pela `acoes.copiar_link_recibo`, sem mudar a tela da devolução.
- **Parte do frontend feita em 05 nov 2026** (branch `t-436-pagina-recibo`, `tarefas/handoffs/T-436-frontend.md`): página `/recibo` com marca, código, primeiro nome, "Baixar recibo" (URL nova a cada clique), 404/410, `no-store` e `noindex`, teste. Mostra só o que a API devolve; veículo, acerto e fotos das telas dependem de o backend devolver esses dados. **Falta:** o devops ligar `GIRO_RECIBO_PUBLICO=1`.


#### T-414 · Fotos do veículo: galeria própria e fotos da vistoria para ver e baixar
- **Agentes:** produto (regra), arquiteto (modelo e contrato), design-system (tela), backend, frontend · **Regras:** `VEI` (nova), `AUD-05` · **Origem:** notas "Reformular o editar veiculo" (fotos) e "Melhorar interação as fotos".
- **Decisão do dono (29 out):** as duas coisas. Uma galeria própria do veículo (fotos de cadastro, para catálogo e anúncio), que se sobe, troca, apaga e com foto de capa; e, na ficha, as fotos da última vistoria para ampliar e baixar. Hoje não existe modelo de foto do veículo, só as da vistoria.
- **Pronto quando:** regra escrita (limite de fotos, tamanho, quem pode), contrato e modelo novos, galeria no editar veículo, visualizador com ampliar e baixar na ficha para as duas origens, teste.
- **Base para:** T-418 (catálogo).
- **Parte do produto feita em 03 nov 2026** (`tarefas/handoffs/T-414-produto.md`): `VEI-10` nova (galeria até 20 fotos JPG ou PNG de até 10 MB, sem localização; capa; enviar, trocar, apagar e capa para administrador e gerente, travada em vendido e baixado; ficha com galeria para todos e a última vistoria para quem faz vistoria; ampliar e baixar pelo link de 15 min); seed com 3 fotos no QXA-4B21; critérios CA-414-01 a 14. O código é `VEI-10` porque a `VEI-09` é da T-421. **Próximo:** arquiteto (modelo e contrato) e design-system (tela), depois backend e frontend.
- **Backend entregue em 10 nov 2026** (PR #499), revisado pela segurança (PR #502, achados M-01, M-02, B-01 e B-02 fechados). **Falta:** frontend (galeria no editar e visualizador na ficha), depois QA.
- **Parte do arquiteto feita em 03 nov 2026** (`tarefas/handoffs/T-414-arquiteto.md`, ADR 0036): `veiculos.FotoVeiculo` (item 9a do modelo de dados); rotas `GET` e `POST /api/veiculos/{id}/fotos/` (uma foto por requisição) e `trocar`, `capa` e `apagar`; blocos `galeria` e `vistoria_recente.fotos` (as 12) e `acoes.editar_fotos` na ficha; `url_download` com o nome pela placa (`Content-Disposition`); seed descrito para o backend. **Próximo:** backend (com o seed), depois frontend.

#### T-415 · CRLV-e: escolher a versão quando várias batem
- **Agentes:** backend, frontend · **Regras:** `VEI-08`, ADR 0031 · **Origem:** nota "Ajustar o preenchimento do CRLV-e".
- **O caso:** o CRLV-e do Chevrolet Cruze traz "CHEVROLET/CRUZE LT NB". A leitura vira "GM CHEVROLET CRUZE LT NB"; o catálogo só tem versões como "CRUZE LT 1.4 16V Turbo" e "CRUZE LT 1.8", sem "NB", e "CRUZE LT" bate com 3 versões, então nada é preenchido (comportamento da T-406, CA-247-05). Além disso, quem digita "Chevrolet" na marca não vê o Cruze, porque a lista não usa os apelidos do Detran.
- **Decisão do dono (29 out):** preencher a marca e mostrar as versões que batem para a pessoa escolher uma.
- **Pronto quando:** a leitura devolve os candidatos (ignorando sufixos que não existem na FIPE, como o "NB"), a tela mostra a escolha, a lista de modelos aceita os apelidos da marca, e teste com o CRLV-e do Cruze.
- **Backend feito em 03 nov 2026** (branch `t-415-crlv-versoes`, `tarefas/handoffs/T-415-backend.md`): falta a escolha na tela (frontend).

#### T-416 · Ver o comprovante da despesa paga
- **Agentes:** backend, frontend · **Regras:** `FIN-05`, `AUD-05` · **Origem:** nota "Visualizar comprovante de nota paga".
- **Hoje:** o pagamento já aceita o comprovante, mas `representacao_despesa` devolve só a nota, e a tela só tem o botão da nota. O reembolso já devolve o comprovante.
- **Pronto quando:** a API devolve o comprovante com URL assinada, a despesa paga mostra "Ver comprovante", teste.
- **Parte do backend feita em 03 nov 2026** (branch `t-416-comprovante-despesa`, handoff `tarefas/handoffs/T-416-backend.md`): a despesa devolve `comprovante` com URL de 15 minutos na lista, no detalhe e no pagamento; `null` para o suporte (`AUD-09`). Frontend feito em 04 nov 2026 na mesma branch (PR #456): botão "Ver comprovante" (handoff `tarefas/handoffs/T-416-frontend.md`).

#### T-418 · Veículos à venda: mostruário interno e controles da vitrine
- **Agentes:** produto (regra) → design-system (tela) → arquiteto → backend e frontend · **Regras:** `VEN-01` a `VEN-10`, `VEI-10` (fotos), `PLT-11`, `PLT-12` · **Origem:** nota "Catalogo de vendas dos veiculos"; replanejada com o dono em 30 nov 2026.
- **Já feito:** fotos do veículo (T-414 e T-437), "Colocar à venda" na ficha (T-518) e o módulo de vendas (T-501 a T-503). Nada mais bloqueia.
- **Decisão do dono (30 nov 2026): o catálogo interno e a configuração da vitrine viram uma tela só, "Veículos à venda", no menu Vendas.** Referência: o canvas "Mostruário de vendas" (https://claude.ai/artifact/VoBfJ6o991HxiWhBS4yZqy), prancheta "Veículos à venda · mostruário e vitrine".
  - **Mostruário, para todos os perfis de venda:** cartões dos veículos `a_venda` com foto de capa, placa, ano, km e preço; "Mostrar ao cliente" (fotos em tela cheia); "Enviar link" (a página do veículo na vitrine, `/vitrine/<veículo>`, só se o veículo está no site); "PDF" do veículo; escolher vários e mandar num link ou num PDF só.
  - **Só gerente e administrador:** "No site" (liga e desliga cada veículo na vitrine) e "Destacar" (o veículo que abre o site) em cada cartão; a faixa com o estado do site (publicado ou fora do ar, endereço, quantos aparecem, contatos dos últimos 7 dias) e a chave que liga e desliga; "Configurar vitrine" com os textos do destaque (etiqueta, título, texto de apoio, mostrar km e revisões), o WhatsApp da vitrine e a filial exibida.
  - **Sem o plano Completo:** o mostruário funciona só com "Mostrar ao cliente" e PDF, sem link, sem as colunas do site e sem a faixa (a vitrine é só do Completo, `PLT-11`).
  - **Fora:** simulador de parcelas, juros, garantia, bloco de troca e cor própria da vitrine (logo e cor vêm de Administração › Marca).
- **Pronto quando:** regras com código (o que aparece, quem vê o quê, link e PDF, sem o Completo); a tela levada do canvas para `docs/telas` (desktop e celular, cor da marca de exemplo sem verde-limão sobre branco); contrato; tela no sistema com link e PDF; testes.
- **Leva da T-420** (decisão do dono de 03 nov 2026, CA-420-12): se esta tarefa fizer a tela `Vendas`, a venda da quitação aparece nela com o rótulo "Quitação de locação" (`origem_rotulo`), e o funil, a conversão e a meta não a contam (`origem = "balcao"`, `vendas.md`). Se a tela `Vendas` ficar para outra tarefa, o critério vai junto.

#### T-419 · Vitrine pública de vendas
- **Juntada à T-483** (decisão do dono de 18 nov 2026). As decisões de 30 out e a dependência da T-418 passaram para lá.

#### T-420 · Locação com intenção de compra
- **Agentes:** produto (regras), arquiteto (modelo e contrato), backend, frontend, design-system · **Regras:** novas em `LOC` e `VEN` · **Origem:** nota "Novo tipo de Contrato de locação". Já citado em `docs/plano.md` ("Locação com opção de compra") e no toggle "Oferecer opção de compra no fim do contrato" da `Onboarding-Contrato`.
- **Decisão do dono (29 out):** prazo e parcelas fixos (por exemplo, 24 meses); ao quitar a última parcela, a moto é transferida ao cliente, sem valor extra.
- **Decidido pelo dono em 30 out 2026:**
  - atraso ou devolução antes do fim: o que foi pago fica como aluguel do período usado, sem crédito nem devolução; o atraso segue a régua normal (`CLI-05`, 15 dias) e pode encerrar o contrato;
  - IPVA, seguro e manutenção ficam com a locadora no período, como na locação comum; o veículo só passa ao cliente na quitação;
  - tem caução, como na locação comum, abatida na última parcela;
  - o veículo não se troca no meio; para trocar, encerra-se o contrato e abre-se outro;
  - ao quitar, nasce sozinha uma venda de R$ 0 no módulo de vendas, ligada à locação; o veículo vira vendido e o gerente recebe a tarefa de fazer a transferência no Detran.
- **Pronto quando:** regras escritas e aprovadas, modelo de contrato próprio, tipo de locação novo no fluxo, venda gerada ao quitar, teste com o código da regra no nome.
- **Parte do produto feita em 03 nov 2026** (`tarefas/handoffs/T-420-produto.md`): `LOC-16` nova (plano de compra, contrato próprio, caução abatida na última parcela, sem renovação nem troca, fim previsto sem devolução, encerramento sem crédito, quitação), `VEN-11` nova (venda de R$ 0,00 da quitação), transição `alugado` → `vendido`; critérios CA-420-01 a 17. Dois pontos em aberto, valendo o padrão A: plano de compra em `Precos` e encerramento sem multa. **Próximo:** arquiteto (ADR e contrato; o app `vendas` está vazio) e design-system, depois backend e frontend.
- **ADR do arquiteto feita em 03 nov 2026** (ADR 0037, `tarefas/handoffs/T-420-arquiteto.md`): `Locacao.tipo` e plano congelado, `PlanoCompra`, finalidade `locacao_compra`, quitação por evento para `vendas`, `Venda` inteira com `origem`, tarefa da transferência na venda. **Próximo:** arquiteto (contrato em `locacoes.md` e `vendas.md`, modelo de dados), depois backend e frontend.
- **Contrato do arquiteto feito em 03 nov 2026** (`tarefas/handoffs/T-420-arquiteto.md`): planos de compra, tipo na simulação e na confirmação, bloco `compra` com andamento, encerrar por atraso, quitação, `vendas.md` com a venda da quitação e `POST /api/locacoes/{id}/transferencia/`; modelo de dados (itens 12a, 13 e 17). **Próximo:** backend e frontend, quando o dono liberar; design-system nas telas.
- **Textos do produto feitos em 05 nov 2026** (`tarefas/handoffs/T-411-T-420-produto-textos.md`): andamento da compra (singular com uma parcela, "faltam as contas abaixo", quitada com a data e a transferência), recusas de renovar, trocar e encerrar por atraso (esta agora diz o caminho: "Para encerrar a pedido do cliente, use Cancelar locação."), e o encerramento por atraso só com parcela atrasada na `LOC-16`; textos da `VEN-11` confirmados. Critérios CA-420-06, 18 e 19.
- [divergência] O toggle "Oferecer opção de compra no fim do contrato · Parte das parcelas pagas vira entrada na compra da moto" da `Onboarding-Contrato` (desktop e celular) não bate com a `LOC-16`: na decisão do dono, nada vira entrada; ao quitar a última parcela, o veículo passa ao cliente sem valor extra. Até o design-system revisar, o toggle quer dizer "publicar também o modelo de locação com intenção de compra" (T-420).

#### T-421 · Mais campos no cadastro e na ficha do veículo, vindos do CRLV-e
- **Agentes:** produto (regra), arquiteto (modelo e contrato), backend, frontend · **Regras:** `VEI-01`, `VEI-08` · **Depende de:** T-413 e T-415 tocam o mesmo formulário e a mesma leitura; combinar a ordem · **Origem:** pedido do dono no chat em 29 out 2026.
- **Hoje:** o veículo guarda placa, chassi, renavam, marca, modelo, anos, cor, combustível, tanque, km, categoria e compra. A leitura do CRLV-e (`integracoes/leitura_documentos/crlv.py`, lista `CAMPOS`) já lê o combustível, mas o formulário não o mostra (vai escondido no corpo) e a ficha também não.
- **Decisões do dono (29 out):**
  - campos novos, lidos do CRLV-e e editáveis: potência e cilindrada; espécie e tipo, carroceria, lotação, peso bruto e número do motor; observações do veículo como vêm no documento;
  - combustível visível e editável no cadastro, no editar e na ficha;
  - além das observações do CRLV-e, uma anotação livre da locadora (por exemplo, "risco no tanque");
  - alienação fiduciária ou restrição nas observações é só informação na ficha, sem bloquear nada;
  - campo do rastreador (número ou IMEI e a empresa), fora do CRLV-e.
- **Pronto quando:** regra com os campos, os rótulos do CRLV-e e quais são opcionais; migração; a leitura preenche os campos novos (testes com os CRLV-e reais da T-406); formulário, editar e ficha mostram os campos, a 1440 e a 390; teste com o código da regra no nome.
- **Decidido pelo dono em 30 out 2026:** o número do motor e as observações do CRLV-e só aparecem para administrador e gerente. O rastreador fica no veículo, em campos simples, e a integração de rastreador lê dali quando existir.
- **Parte do arquiteto feita em 03 nov 2026** (`tarefas/handoffs/T-421-arquiteto.md`, regras do PR #459): contrato em `docs/api/veiculos.md` (blocos `documento`, `rastreador` e `anotacoes`; motor e observações ausentes para vendedor, vistoriador e financeiro; formatos; leitura com os 9 campos da `VEI-09`; `POST /api/veiculos/{id}/leitura-crlv/` no editar, padrão A, com 422 `crlv_outro_veiculo`) e 12 colunas no modelo de dados. Combinado com o Backend: a T-415 entra antes. **Próximo:** backend depois do merge da T-415, depois frontend e QA.
- **Parte do backend feita em 05 nov 2026** (`tarefas/handoffs/T-421-backend.md`, branch `t-421-backend-campos-crlv`): migração 0007 com as 12 colunas e os `CHECK`; blocos `documento`, `rastreador` e `anotacoes` na ficha e nas respostas do `POST` e do `PATCH`, motor e observações ausentes para vendedor, vistoriador e financeiro; formatos com a chave pontuada; a leitura lê os 9 campos do documento (16 com o `crlv-tbc5h21.pdf`); `POST /api/veiculos/{id}/leitura-crlv/` com 422 `crlv_outro_veiculo` e o comprovante no `PATCH`; seed do QXA-4B21. **Próximo:** frontend na mesma branch e no mesmo PR, depois QA.
- **Parte do produto feita em 03 nov 2026** (`tarefas/handoffs/T-421-produto.md`): `VEI-09` nova (13 campos com o rótulo do CRLV-e, formato, faixa e quem vê; todos opcionais), `VEI-01` com os obrigatórios do cadastro, `VEI-08` lendo até 18 campos, caso do seed "Dados do CRLV-e do QXA-4B21"; critérios em `docs/qa/criterios/T-421.md` (CA-421-01 a 14). Um ponto em aberto, valendo o padrão A: ler o CRLV-e também no editar. **Próximo:** arquiteto (contrato e modelo, combinando a ordem com a T-415), depois backend e frontend.
- **Parte do frontend feita em 05 nov 2026** (`tarefas/handoffs/T-421-frontend.md`, mesma branch e mesmo PR #488): combustível, dados do documento, rastreador e anotações no cadastro, no editar e na ficha; motor e observações só quando a API os manda; cadastro lê 16 campos; editar lê o CRLV-e pelo veículo; testes `test_vei_09_*` e `test_vei_08_*`. Não conferido no navegador (o compose roda a `develop`). **Próximo:** qa (E2E com os PDFs e conferência a 1440 e 390 px), depois o aval do dono.

#### T-422 · Referência de preço FIPE pela Parallelum, com rotina mensal
- **Agentes:** arquiteto (ADR e contrato), segurança (revisão), backend, frontend · **Regras:** `VEN-01` (referência FIPE ao lado do preço), `VEI-08` · **Depende de:** ADR nova que complementa a 0031 · **Origem:** decisão do dono no chat em 29 out 2026.
- **Decisão do dono (29 out):** usar a API aberta da Parallelum (`https://fipe.parallelum.com.br/api/v2`) no plano gratuito, **sem token** (500 pedidos por dia), com uma rotina mensal que atualiza o preço dos veículos. Mesmo risco de licença aceito na ADR 0031 (dados da Tabela FIPE sem licença), agora com preço e com o servidor chamando a API. Provisório até o contrato com a FIPE (T-338).
- **Hoje:** o campo `referencia_fipe_centavos` existe no veículo e a ficha mostra "Valor de venda (FIPE)" quando há valor; no cadastro, o campo "Referência FIPE" está desligado ("A consulta FIPE ainda não está disponível"); o catálogo não guarda o código FIPE.
- **Pronto quando:**
  - ADR com a chamada externa: tarefa do Celery Beat uma vez por mês, depois da virada da tabela, um pedido por segundo, parada no 429 e retomada no dia seguinte, sem dependência nova; o que acontece se a API sair do ar (o último valor fica, com o mês de referência);
  - o veículo guarda o código FIPE, o ano usado e o mês de referência do preço; o cadastro e o editar deixam escolher a versão FIPE (junto com a T-415) ou o código;
  - o preço é guardado em centavos, com o mês de referência, e a ficha mostra "Referência FIPE · <mês>";
  - a conta cabe no limite: com várias empresas, a rotina reparte os pedidos entre os dias e consulta uma vez cada código e ano repetido;
  - teste com a API simulada (sem chamada real no CI), com o código da regra no nome.
- **Decisões do dono (29 out, no chat):**
  - **Quais veículos:** todos os ativos (fora os vendidos e baixados), com um pedido só por código FIPE e ano repetido.
  - **Veículos já cadastrados:** a rotina casa marca, modelo e ano com a FIPE; se achar uma versão só, grava; se achar várias (como o Cruze), a ficha pede para escolher a versão, e o veículo fica sem referência até alguém escolher.
  - **Consulta por placa** (`GET /api/v2/plates/{placa}`, em Alpha, que traz marca, modelo, ano e os preços com o código FIPE): entra como recurso em teste, desligado por padrão e ligado por configuração, para estar pronto quando o dono passar para o plano Pro. Sem token, a cota é de 15 consultas por mês somando todas as empresas (30 com token gratuito), lida dos cabeçalhos `X-Plate-Quota-*`. Com a cota esgotada ou a rota fora do ar, o cadastro segue pelo CRLV-e e pela escolha da versão, sem erro para a pessoa. O token do Pro, quando houver, fica no cofre de segredos, nunca no repositório.
- **ADR do arquiteto feita em 05 nov 2026** (ADR 0038, `tarefas/handoffs/T-422-arquiteto.md`): cliente `integracoes/fipe` sem dependência nova; preço e anos no `public`, um pedido por código e ano no mês; campos FIPE no veículo; ids da Parallelum no catálogo; rotina diária às 04:30, um pedido por segundo, orçamento de 400, parada no 429; último valor fica se a API cair; placa desligada por padrão. **Próximo:** arquiteto (contrato em `veiculos.md` e modelo de dados), segurança (revisão da chamada externa e da placa), depois backend e frontend.
- **Contrato do arquiteto feito em 05 nov 2026** (`tarefas/handoffs/T-422-arquiteto.md`, PR empilhado no #477): bloco `referencia_fipe` na Frota e na ficha, bloco `fipe` no cadastro e no editar e `POST /api/veiculos/{id}/fipe/`, ids no catálogo, consulta por placa com `{disponivel: false}`; modelo de dados (item 9 e as tabelas do `public`). **Próximo:** segurança (revisão), depois backend e frontend quando o dono liberar.
- **Textos do produto feitos em 05 nov 2026** (`tarefas/handoffs/T-422-produto-textos.md`): na `VEN-01`, o rótulo com o mês e "informada à mão" confirmados; aviso novo para o valor parado há 2 meses ou mais; "chega na próxima atualização, feita de madrugada"; avisos de versão a escolher ou não encontrada com variante para quem não escolhe; "Digite o código FIPE no formato 811134-0."; texto informativo depois de "Buscar pela placa" sem resultado. **Próximo:** arquiteto passa os textos para `veiculos.md` no PR #479 (o `aviso` passa a depender do perfil e do mês).
- **Revisão de segurança feita em 05 nov 2026** (`tarefas/handoffs/T-422-seguranca.md`, sobre a ADR 0038 do PR #477): nenhum alto. **Antes do backend**, o contrato leva os médios M-01 (formato fechado do código FIPE, do ano e da placa antes da URL), M-02 (limite de 256 KB e validação da resposta), M-04 (cota da placa e trava da rotina no `public`, não por empresa) e o B-04 (situação e origem só pelo servidor). **No backend:** M-03 (placa fora dos breadcrumbs do Sentry e do log) e os baixos B-01 (sem redirecionamento), B-02 (teto da rotina e trava), B-03 (cabeçalhos de cota com limite) e B-06 (variação do preço). **Antes de ligar a placa:** B-05 (terceiro declarado, só os campos pedidos, perfil e limite antes da chamada), com o dono e o produto.

#### T-428 · Correções da conferência da fase 2 a 1440 e 390 px
- **Agente:** frontend · **Regras:** `PLT-02`, `PLT-06`, `VEI-03`, `AUD-05`, `FIN-05` · **Origem:** `tarefas/handoffs/conferencia-fase2-qa.md` (D1 a D5).
- **Pronto quando:** D1 faixa de assinatura compacta a 390 px; D2 e D3 um botão de histórico por tamanho na ficha do veículo; D4 campo, arquivo e botão do editar cabem no cartão; D5 "Ver comprovante" e "Ver a nota" com aparência de botão; testes do que mudou.
- **Feito em 04 nov 2026** (handoff `tarefas/handoffs/T-428-frontend.md`).

#### T-445 · Classes de espaço fora da escala viram zero (bug)
- **Agentes:** design-system (decide a escala), depois frontend ou fullstack (aplica) · **Origem:** T-440 (PR #503), achado do Fullstack em 10 nov 2026.
- **Causa:** `frontend/tailwind.config.ts` troca a escala de espaços do Tailwind pela de `src/design-system/tokens.ts` (`espacamento`: 1, 2, 3, 4, 5, 6, 8 e 10). Classe fora dela (`mt-1.5`, `gap-2.5`, `gap-1.5`, `gap-3.5`, `py-2.5`, `gap-0.5`, `px-3.5` e outras) não gera CSS, e o espaço fica zero sem erro. São cerca de 85 usos em dezenas de componentes (`admin/`, `contratos/`, `aprovacoes/` e outros).
- **Pronto quando:** o design-system decide entre acrescentar os meios-passos ao token ou trocar cada classe pelo passo mais próximo, e registra no guia; a troca aplicada em todo o `frontend/src`; uma checagem no lint (ou teste) recusa classe de espaço fora da escala; telas mais afetadas conferidas a 1440 e 390 px.

#### T-446 · Dialogo amplo e passo de 64 px na escala
- **Agente:** design-system · **Origem:** revisão do #505 (T-414) e T-445.
- **O caso:** o `Dialogo` só tem os tamanhos pequeno e médio (560 px), e o visualizador de fotos da ficha ficou pequeno (560 × 722 a 1440 px); a tela `Veiculo-Visualizador` pede até 1100 × 820 px. A escala de espaços não tem o passo 16 (64 px), e a miniatura da galeria usa `size-[64px]`.
- **Pronto quando:** `Dialogo` com tamanho amplo (no celular, tela cheia), com preview e teste; passo 16 na escala (`tokens.ts`, `tokens.json`, `wl-theme.css`, guia); o visualizador e a miniatura passam a usar os dois; conferido a 1440 e 390 px.

#### T-447 · Rotas de contratos e preços bloqueadas e 403 do vistoriador na ficha (bugs)
- **Agente: fullstack** · **Origem:** conferência do QA de 10 nov 2026 (`docs/qa/conferencia-10-nov.md`, D1 e D5).
- **D1:** os cartões "Modelos de contrato" e "Tabelas de preço" de Configurações levam a `/admin/contratos` e `/admin/precos`, e a administradora vê "Seu perfil não tem acesso a esta página.": `rotaPermitida` em `frontend/src/lib/menu.ts` não tem a exceção dessas rotas, como já tem para `/admin/ramo` e `/admin/suporte`.
- **D5:** a ficha do veículo, aberta pelo vistoriador, chama `GET /api/locacoes/?veiculo=` e recebe 403 (erro no console). A ficha só pede as locações para quem as lê (`pode` da API).
- **Pronto quando:** as duas rotas abrem para quem tem a permissão, sem abrir para outros perfis; a ficha do vistoriador sem chamada recusada; teste dos dois casos.

#### T-448 · Editar do veículo mais perto da tela de referência
- **Agentes:** design-system (tela), depois frontend · **Origem:** conferência do QA de 10 nov 2026 (D4).
- **O caso:** a referência `Veiculo-Editar` tem a galeria no topo com o cartão de Permissões ao lado, Identificação com placa e chassi travados, "Uso na frota" com Finalidade e Plano de manutenção, Documentos em cartões com "Substituir" e "Renovar", e as ações no cabeçalho. A página é uma coluna só, com a galeria depois de "Compra e valores", sem Finalidade e Plano de manutenção, e Documentos como formulários. O rótulo "Tipo" do CRLV e o "Tipo de veículo" (T-438) se confundem; a referência ainda não tem o tipo do veículo nem a trava.
- **Pronto quando:** o design-system atualiza `Veiculo-Editar` (desktop e celular) com o tipo do veículo, a trava, a galeria da T-414 e o nome que separa os dois "Tipo"; diz o que não tem regra (Finalidade e Plano de manutenção, se ainda não existirem no backend); o frontend leva a página à tela, com capturas lado a lado.

#### T-449 · Data do atraso diferente na ficha e na lista
- **Agentes:** produto (regra), depois frontend se precisar · **Regras:** `LOC-10`, `VEI-03` · **Origem:** conferência do QA de 10 nov 2026 (D6).
- **O caso:** na ficha do PNB-7C04 (`/veiculos/45`), o card "Agora" diz "Atrasado desde 30 set" (início do período) e a tabela Locações diz "Devolução atrasada 27 dias" (contados de 14 out, a devolução prevista).
- **Pronto quando:** o produto diz qual data vale para "atrasado desde" e para a contagem de dias, na regra; o texto da API e da tela segue a resposta, com teste.

#### T-450 · Foto acima de 10 MB termina em erro genérico (bug)
- **Agente: fullstack** · **Regras:** `VEI-10` · **Origem:** conferência do QA de 10 nov 2026 (D7).
- **Causa:** no desenvolvimento, o Next repassa `/api/` ao Django e corta o corpo em 10 MB, derrubando a conexão (500, `ECONNRESET`), e a foto de 11 MB fica 25 s em "Enviando" e termina em "Não foi possível concluir agora". Em homologação e produção, o proxy aceita até 12 MB e responde 413 acima (`infra/proxy`), e a tela não trata o 413.
- **Pronto quando:** limite do Next no desenvolvimento em 12 MB, como o proxy; a tela recusa na escolha a foto acima de 10 MB e mostra "Envie uma foto JPG ou PNG de até 10 MB." também no 413 e na queda de conexão do envio, no editar e no cadastro; teste.

#### Também liberado
- O botão "Mandar para oficina" da ficha depende do módulo de manutenção (`MAN`, `backend/apps/manutencao/` vazio) e entra quando ele for quebrado em tarefas.

### Notas do dono de 05 nov 2026

Vindas da aba Notas do painel de progresso, como as de 29 out. Nada começa sem o dono liberar.

#### T-437 · Fotos do veículo também no cadastro
- **Agentes:** produto (regra), design-system (tela), frontend, backend se precisar · **Regras:** `VEI-10` · **Depende de:** T-414 · **Origem:** nota "Adicionar fotos aos veiculos".
- **Pedido do dono:** subir fotos do veículo fora da vistoria, já no cadastro do veículo novo e também no editar.
- **Hoje:** a T-414 cobre a galeria no editar (`VEI-10`, ADR 0036), mas não o cadastro. O produto diz se o cadastro sobe as fotos junto com o veículo ou logo depois de salvar, e o design-system acrescenta o bloco em `Veiculo-Novo`.
- **Pronto quando:** `VEI-10` cobre o cadastro, a tela de referência tem o bloco, e a galeria funciona no cadastro e no editar, com teste.
- **Regra e tela entregues em 10 nov 2026** (PR #498, `VEI-10` "Galeria no cadastro", CA-437-01 a 13; PR #500, bloco em `Veiculo-Novo`, que também passou o campo Tipo para "Uso na frota", T-438). **Falta:** o código, depois do frontend da T-414, que faz o mesmo componente.

#### T-439 · Implantação logo depois da compra
- **Agentes:** produto (regra), arquiteto, frontend · **Regras:** `IMP-01`, `USR-01`, compra pública (`compra.md`) · **Origem:** nota "Ajustar Implantação".
- **Pedido do dono:** a implantação deve começar assim que a pessoa termina o cadastro e escolhe o plano, e não só depois.
- **Hoje:** o caminho é `Compra-Pronto` → convite → criar senha e 2 etapas (`USR-06`) → assistente.
- **Decidido pelo dono em 05 nov 2026:** a senha e as 2 etapas continuam antes do assistente (`USR-06` não muda). O que muda é só o caminho: depois delas, a pessoa cai direto no primeiro passo da implantação, sem passar por outra tela.
- **Pronto quando:** regra e contrato ajustados com a resposta do dono, o "Acessar meu sistema" leva direto ao primeiro passo da implantação, com teste e E2E.

### Notas do dono de 10 nov 2026

Vindas do teste do dono no fluxo de locação da Moto Rápida (LOC-0001 e LOC-0002). Os itens 4 e 6 travam a operação e vêm primeiro. Nada começa sem o dono liberar.

#### T-451 · Retirada da locação sem caminho na tela (bug, trava a operação)
- **Agentes:** produto (confirma a regra), depois fullstack · **Regras:** `LOC` (estados da locação e retirada), `VIS` (vistoria de saída) · **Origem:** nota 6 do dono.
- **O caso:** LOC-0001 e LOC-0002 ficam em "aguardando retirada" e não há na tela nenhuma ação para registrar a retirada do cliente; a lista de clientes mostra "LOC-0001 · CB 500F · aguardando retirada" sem saída.
- **Pronto quando:** o produto diz o que a retirada exige (vistoria de saída, caução paga, contrato assinado); a ficha da locação tem a ação "Registrar retirada" para quem tem a permissão, que muda o status pelo serviço de domínio com auditoria; o que falta para retirar aparece como motivo; teste com o código da regra.

#### T-452 · Caução sem onde pagar nem dar baixa (bug, trava a operação)
- **Agentes:** produto (regra), depois fullstack · **Regras:** `FIN` (caução e contas a receber), `LOC` · **Origem:** nota 4 do dono.
- **O caso:** a caução da locação não aparece em lugar nenhum para receber nem para dar baixa, e a retirada depende dela.
- **Pronto quando:** a caução existe como recebível da locação (em contas a receber e na seção de pagamentos da locação), com "Registrar pagamento" e baixa como as parcelas; teste com o código da regra.

#### T-453 · Registrar movimentação abre outra rota em vez do diálogo
- **Agente:** frontend · **Regras:** `FIN` (movimentações) · **Origem:** nota 1 do dono.
- **O caso:** "Registrar movimentação" navega para outra rota e a tela inteira recarrega.
- **Pronto quando:** o formulário abre num `Dialogo` sobre a tela de movimentações, sem trocar de rota nem recarregar a lista; ao salvar, só a lista se atualiza (invalidação do TanStack Query); a 390 px o diálogo ocupa a tela; teste.

#### T-454 · Registro de contas a receber sem dizer a que se refere
- **Agentes:** produto (texto), depois fullstack · **Regras:** `FIN` (contas a receber), `LOC` (parcelas) · **Origem:** nota 2 do dono.
- **O caso:** ao abrir um registro em contas a receber não se sabe se é caução, parcela ou outra cobrança, nem qual parcela é.
- **Pronto quando:** a API devolve o tipo do recebível e, na parcela, o número e o total sem contar a caução; o detalhe mostra o tipo e, na parcela, "1 de 128 parcelas" (exemplo de 128 semanais); a tela só exibe o que a API manda; teste.

#### T-455 · Da seção de pagamentos da locação para o registro em contas a receber
- **Agente:** frontend (backend se faltar o id) · **Regras:** `FIN`, `LOC` · **Depende de:** T-454 · **Origem:** nota 3 do dono.
- **Pronto quando:** cada linha da seção de pagamentos da locação leva a contas a receber já com aquele registro aberto (link com o id na URL, que abre o detalhe); voltar retorna à locação; teste.

#### T-456 · Situação do pagamento errada nas locações do cliente
- **Agente:** fullstack · **Regras:** `FIN`, `LOC`, `CLI` · **Origem:** nota 5 do dono.
- **O caso:** na seção Locações do cliente, a situação continua a mesma depois de paga a primeira parcela, e a caução não aparece.
- **Pronto quando:** a situação vem da API e muda com o pagamento; a seção mostra também a caução (valor e se foi paga); teste com a primeira parcela paga.

#### T-458 · Permissão de ler locações para a ficha do vistoriador
- **Agentes:** backend (contrato e `pode`), depois fullstack (a ficha usa a chave) · **Regras:** `USR-05`, `USR-09` · **Origem:** D5 da conferência do QA de 10 nov 2026 (`docs/qa/conferencia-10-nov.md`); ficou de fora da T-447 (PR #512).
- **O caso:** a ficha do veículo, aberta pelo vistoriador, chama `GET /api/locacoes/?veiculo=` e recebe 403 (erro no console; a ficha esconde Locações e não quebra). O `pode` de `/api/contas/eu/` não tem chave de leitura de locações, e a tela não deve decidir pelo perfil (escolha da T-278).
- **Pronto quando:** `pode.locacoes_ver` no `/api/contas/eu/`, calculado pelo servidor como a permissão de `GET /api/locacoes/` ("todos menos vistoriador", `docs/api/locacoes.md`), no contrato de contas, com teste por perfil; depois a ficha só pede as locações com a chave.
#### T-459 · Placa quebrada no hífen no título do visualizador de fotos
- **Agente:** frontend · **Regras:** `VEI-10` · **Origem:** conferência do QA de 11 nov 2026 (PR #524), aval do dono em 11 nov.
- **O caso:** a 390 px, o título do visualizador de fotos (`components/frota/VisualizadorDeFotos.tsx`) quebra a linha no hífen da placa: "QXA-" numa linha e "4B21" na outra.
- **Pronto quando:** a placa nunca se parte no hífen, em nenhum texto do visualizador (título, legenda e miniaturas), a 1440 e a 390 px; o texto em volta continua quebrando normalmente; teste.

#### T-460 · Eventos de foto do veículo sem código, sem detalhe e com resumo cru na auditoria
- **Agente:** fullstack (backend; frontend só se a tela não mostrar o que a API passar a devolver) · **Regras:** `VEI-10`, `AUD` · **Origem:** conferência do QA de 11 nov 2026 (PR #526, CA-437-13), aval do dono em 11 nov.
- **O caso:** o evento `veiculo.foto_enviar` é gravado, um por foto, mas na API de auditoria vem com `objeto.codigo` nulo (só o id; a linha não diz TBC-5H22), `detalhe` vazio (não dá para ver qual foto virou capa) e resumo cru "Veículo: foto enviar", enquanto os outros eventos têm texto em português. Conferir também os outros eventos de foto da `VEI-10` (trocar, capa, apagar). O evento nasce em `backend/apps/veiculos/services.py`.
- **Pronto quando:** os eventos de foto trazem a placa do veículo como código, o detalhe com o que mudou (arquivo, capa sim ou não) e um resumo em português como os demais; a tela de Auditoria mostra isso; teste com o código da regra no nome.
- **Feita em 11 nov 2026** (PR #531). Ficou de fora: os eventos de cadastrar e editar o veículo também saem sem código.

#### T-461 · Telas de conta: esqueci a senha, 2 etapas, meu perfil e notificações
- **Agente:** design-system (telas), depois frontend · **Regras:** `USR` · **Origem:** decisão do dono de 11 nov 2026 (artefato de decisões, "Telas que faltam desenhar": A).
- **Pronto quando:** as quatro telas desenhadas em desktop e celular em `docs/telas/`, com o índice, pelas regras de usuários; dúvidas de regra listadas para o produto. Depois, o frontend recria o que ainda não existe.

#### T-462 · Aviso ao sair da tela com fotos ainda enviando
- **Agentes:** produto (regra), depois frontend · **Regras:** `VEI-10` · **Origem:** conferência do QA de 11 nov 2026 (PR #526, CA-437-11), decisão do dono de 11 nov 2026 (A: avisar).
- **O caso:** quem sai da tela no meio do envio das fotos perde as que faltavam sem aviso; o veículo fica com as que subiram.
- **Pronto quando:** a regra diz o aviso; o navegador pergunta antes de sair enquanto há fotos enviando e a tela mostra quantas faltam; teste.

#### Decisões do dono de 11 nov 2026 (artefato de decisões)
- **T-451 (retirada):** a retirada acontece das duas formas, sozinha quando vistoria de saída, assinatura e 1º pagamento estão feitos, e por um botão "Registrar retirada". O produto escreve a regra e avisa o backend, que está com o PR #516.
- **WhatsApp ao cliente final:** opção C da ADR 0034, sem WhatsApp ao cliente final na fase 1; os avisos vão por e-mail. O produto ajusta as regras e o arquiteto registra na ADR.
- **Recibo público (T-436):** ligado em desenvolvimento e homologação; produção liga com o lote para a main. O recibo continua só com o essencial (código, primeiro nome, data e PDF).
- **Lote develop → main:** abrir agora, depois da suíte inteira verde na develop.
- **Regras com o padrão A:** período da locação retirada depois do início, contagem dos 3 dias, aviso só ao gerente, valor da intenção de compra pelos planos em Preços, sem multa no encerramento antecipado, CRLV-e no editar, preço do Profissional mantido e guarda de faturas por 5 anos.
- **Com o dono, fora do sistema:** registrar o domínio (pensa em "giroloc"), buscar a marca no INPI e abrir a conta no Asaas.
- **Mais três, no mesmo dia (pontos abertos pelo produto no PR #535):** o botão "Registrar retirada" é só do administrador e do gerente da filial; o texto do Profissional perde "e cobrança pelo WhatsApp" (a tela da compra, PR #522, acompanha); o convite de usuário vai só por e-mail.

#### T-463 · Avisos ao cliente final por e-mail na fase 1
- **Agente:** backend · **Regras:** `AUT-01`, `AUT-03`, `AUT-05`, `DEV-02`, `CLI-12`, `USR-01`, ADR 0034 · **Origem:** achado do arquiteto no PR #536 e decisão do dono de 11 nov 2026 (A: abrir agora).
- **O caso:** com a opção C da ADR 0034 (nada pelo WhatsApp ao cliente final na fase 1), o recibo do pagamento (`AUT-05`), o recibo da devolução (`DEV-02`), o reenvio do contrato assinado e o lembrete da devolução (`AUT-01`, quando há celular) só mandam WhatsApp, e o cliente fica sem aviso. O convite e a régua de cobrança mandam WhatsApp sem olhar o aceite.
- **Pronto quando:** esses avisos vão por e-mail, como as regras de 11 nov dizem; uma configuração (`GIRO_WHATSAPP_CLIENTE_FINAL`, desligada) impede qualquer WhatsApp ao cliente final, e só os modelos 12 e 13 da assinatura saem pelo WhatsApp; `docs/api/financeiro.md` sem WhatsApp ao cliente; testes no seed com o código das regras. Os pontos 1 a 7 da ADR 0034 são o roteiro.

#### T-464 · Placa nos eventos de cadastrar e editar o veículo na auditoria
- **Agente:** fullstack · **Regras:** `AUD`, `VEI-01` · **Origem:** sugestão do fullstack no PR #531 (T-460) e decisão do dono de 11 nov 2026 (A).
- **Pronto quando:** os eventos de cadastrar e editar o veículo trazem a placa como código, como os de foto da T-460, com resumo em português; teste.

### Notas do dono de 12 nov 2026

#### T-468 · Conferir as correções da segurança na quitação da compra
- **Agente:** seguranca · **Regras:** `LOC-16`, `VEN-11`, `FIN-18` · **Origem:** revisão da T-420 (PR #563, `docs/seguranca/2026-11-12-t420-locacao-com-compra.md`); o dono pediu deixar para depois, em 12 nov 2026.
- **O caso:** os médios M-01 (quitação sem conferir a caução paga, sobra de caução que não entrou) e M-02 (quitação contada pelo número da parcela, travada pela renegociação) e os baixos B-01 e B-02 foram corrigidos pelo Backend no PR #559, sem a segurança reler as correções; B-03 e B-04 no PR #565.
- **Pronto quando:** a segurança relê as correções do #559 e do #565, roda os testes que provaram M-01 e M-02 e acrescenta ao relatório se cada achado fechou; o que sobrar vira tarefa. Antes de ligar a locação com intenção de compra para alguma empresa.

#### T-469 · Motivo das ações desligadas vindo da API
- **Agente:** fullstack · **Regras:** `LOC-16`, `LOC-08` (renovar), troca de veículo · **Origem:** ajuste D3 da revisão de fidelidade da T-420 (PR #570); o dono pediu deixar para depois, em 12 nov 2026.
- **O caso:** na locação com intenção de compra, a ficha mostra Renovar e Trocar desligados com uma frase de apoio escrita no cliente, porque `acoes` só traz booleanos e o texto da recusa só existe no 409. O texto deveria vir da API (a API decide, a tela mostra).
- **Pronto quando:** as ações desligadas da locação trazem o motivo pronto (por exemplo `acoes.renovar = {disponivel, motivo}`, como o `para_retirar` da T-451), com os mesmos textos dos 409; a ficha mostra o motivo da API e o texto fixo sai do cliente; contrato, OpenAPI e teste.

#### T-470 · Contas nascem na data real com a data simulada
- **Agente:** backend · **Regras:** `FIN-03`, `FIN-01`, ADR 0021 (data simulada) · **Origem:** observação do Backend 2 no PR #578 (teste da T-410 que quebrou com a data real de 13 nov); o dono pediu deixar para depois, em 13 nov 2026.
- **O caso:** a `FIN-03` conta o atraso também do dia em que a conta nasceu, e esse dia é o `criado_em` (`auto_now_add`), que vem do relógio real. Com `GIRO_DATA_REFERENCIA` (desenvolvimento e homologação), a conta nasce com a data real e não com a simulada, e o atraso sai diferente do esperado nos testes à mão. Em produção não afeta.
- **Pronto quando:** as contas (e o que mais usar `criado_em` em cálculo de regra) nascem com a hora do relógio do sistema, que respeita a data simulada; teste com a data simulada no passado e no futuro; produção sem mudança.

### Notas do dono de 13 nov 2026 (comparação com um sistema de revenda)

Saíram da comparação com um sistema de gestão de revenda de motos, feita em 13 nov 2026. Fase 2: entram uma a uma, com o aval do dono. Cada uma começa pelo **produto** (regra com código e casos em `docs/regras/`), e as telas novas passam pelo **design-system** antes do código.

#### T-483 · Site de vendas da empresa (vitrine pública)
- **Agente:** produto → design-system → arquiteto → backend e frontend · **Regras:** `VEI` (finalidade venda, `a_venda`), `PLT` (plano Completo), white label · **Origem:** já planejada em `docs/plano.md` ("Site de vendas") e nas telas que faltam (`docs/regras/pontos-em-aberto.md`).
- **Depende de:** T-418 (a tela "Veículos à venda", onde a vitrine é ligada e cada veículo entra ou sai do site). **Substitui a T-419** (decisão do dono de 18 nov 2026).
- **O caso:** a revenda quer mostrar o estoque à venda num site público com a marca dela, sem cadastrar em outro lugar.
- **Decidido pelo dono em 30 out 2026 (vindo da T-419):** a vitrine entra só no plano Completo (`PLT-11`); fica pronta e liga quando o Completo for à venda (T-378). A locadora pode apontar um domínio próprio depois.
- **Decidido pelo dono em 30 nov 2026:**
  - **Endereço:** subdomínio da locadora no Giro, em `/vitrine` (troca o `/vendas` de 30 out).
  - **Desenho:** o site do canvas "Mostruário de vendas" (https://claude.ai/artifact/VoBfJ6o991HxiWhBS4yZqy), prancheta "Site de vendas · desktop": destaque, lista com filtro, contato. Sem simulador de parcelas, sem juros, sem garantia e sem bloco de troca; o preço aparece sozinho (as formas são as que já existem: à vista ou entrada e parcelas; financiamento só na fase 3, `VEN-18`).
  - **Contato, os dois:** botão de WhatsApp da vitrine e formulário. O formulário vira interessado em Vendas, com o veículo escolhido, e avisa vendedores, gerentes e administradores.
- **Pronto quando:** regras com código para o que aparece (só veículo `a_venda` marcado "No site", quais campos e fotos saem, preço), para o contato (WhatsApp e formulário, interessado e aviso) e para o endereço (`/vitrine` no subdomínio); telas do site, da página do veículo e do contato levadas do canvas para `docs/telas` (desktop e celular); ADR do arquiteto (página pública, cache, SEO, isolamento entre empresas, proteção do formulário); API pública só de leitura sem dado pessoal; testes. Revisão da segurança antes de ligar.

#### T-484 · Canal de origem da venda
- **Agente:** produto → fullstack · **Regras:** `VEN`, `CLI` · **Origem:** comparação de 13 nov 2026.
- **O caso:** a revenda quer saber de onde veio cada venda (Instagram, OLX, WhatsApp, indicação, loja, site) para decidir onde anunciar.
- **Pronto quando:** a empresa tem uma lista de canais (padrão e editável, com `ativo=False` em vez de apagar); a venda pede o canal; o relatório de vendas mostra quantidade, valor e conversão por canal; a venda que vier da vitrine (T-483) já nasce com o canal "Site"; regra com código e testes.

#### T-485 · Consignação de veículo
- **Agente:** produto → arquiteto → backend e frontend · **Regras:** `VEI` (origem compra, consignação ou troca, já citada em `docs/plano.md`), `VEN-06`, `FIN` · **Origem:** comparação de 13 nov 2026; hoje o ramo cita "consignados", mas nenhuma regra cobre.
- **O caso:** a revenda vende o veículo de um terceiro, que continua o dono, e fica com uma comissão ou com a diferença combinada.
- **Pronto quando:** existem regras para a entrada consignada (dono, valor combinado com o dono, prazo, termo de consignação), para a venda (o que vai para o dono em contas a pagar e o que fica como receita da revenda, fora do custo do estoque) e para a devolução ao dono sem venda; o veículo consignado aparece identificado no estoque; testes com os valores do seed.

#### T-486 · Dias em estoque e alerta de veículo parado
- **Agente:** produto → fullstack · **Regras:** `VEI`, `AUT` (alertas) · **Origem:** comparação de 13 nov 2026.
- **O caso:** veículo à venda parado há muito tempo prende dinheiro; a revenda quer ver isso sem fazer conta.
- **Pronto quando:** a API devolve os dias em estoque de cada veículo à venda (desde a entrada); a lista de veículos mostra e ordena por esse número; o início do gerente mostra os mais parados; passado o limite da empresa (padrão 30 dias, configurável), gera alerta; regra com código e testes.
- **Andamento (18 nov 2026):** regra feita (`VEI-18`, `VEI-19`, `AUT-18`, PR #615; decisões do dono no PR #620, opção A nas três). Falta: ajuste das telas Frota, ficha, Gerente e configurações da empresa no design-system, depois o código no fullstack. Seed na T-499.

#### T-487 · Capital imobilizado, margem potencial e ticket médio
- **Agente:** produto → fullstack · **Regras:** `VEI` (custos de aquisição e preparação), `VEN`, `FIN` · **Origem:** comparação de 13 nov 2026.
- **O caso:** o dono quer saber quanto dinheiro está parado no estoque e quanto pode ganhar com ele.
- **Pronto quando:** a API calcula, para os veículos à venda, o capital imobilizado (soma do custo: compra mais despesas), o custo médio por unidade e a margem potencial (preço de venda menos custo, em R$ e %), e, para as vendas do mês, o ticket médio e a comparação com o mês anterior; o início do administrador e do gerente mostram esses números; o vendedor não vê custo nem margem; tudo em centavos; regra com código e testes.
- **Andamento (18 nov 2026):** regra feita (`VEI-20`, `VEN-12`, PR #618; decisões do dono no PR #620, opção A nas três). O capital imobilizado, o custo médio e a margem (`VEI-20`) podem ir para o fullstack depois do ajuste das telas `Main`, `Dashboard-Mobile` e `Gerente`. O ticket médio (`VEN-12`) depende do fluxo de venda (T-502): até lá o bloco mostra "Sem vendas".

#### T-499 · Seed: estoque parado à venda para as T-486 e T-487
- **Agente:** qa · **Regras:** `VEI-13`, `VEI-18`, `VEI-19`, `VEI-20`, `APR-03` · **Origem:** casos de `dados-de-teste.md` das T-486 e T-487 (18 nov 2026).
- **Pronto quando:** PVE-1A07, PVF-2B18 e PVG-3C29 à venda desde 15 ago, 06 set e 07 set pelo serviço de domínio, com compra, venda e despesas, e a despesa recusada de R$ 600,00 em 15 set pela aprovação normal; frota com 86 e 12 à venda; números de `dados-de-teste.md` exatos; testes. As vendas concluídas de setembro e outubro ficam para a T-504.

### Preços por veículo (decisões do dono de 18 nov 2026)

Regras `VEI-12` a `VEI-17` e ajustes em `LOC-01`, `LOC-03`, `LOC-04`, `LOC-09`, `LOC-10`, `LOC-12`, `LOC-16` e `VEN-01` (PR #612); desenho na ADR 0041 (PR #613); telas `Veiculo-Precos-Desktop` e `Veiculo-Componente-PrecosDaMoto`. Na tela nova, implementar idêntico ao canvas; na ficha, só o componente "Preços desta moto", sem mexer no resto.

#### T-494 · Backend: preços do veículo
- **Agente:** backend · **Regras:** `VEI-12` a `VEI-17`, `LOC-15` · **ADR:** 0041.
- **Pronto quando:** os cinco models (com o preço agendado e a multa mínima) e as migrations 1 a 3 da ADR, com a cópia idempotente da categoria; `aviso_preco` na leitura do veículo; 409 `VEI-15` no "Colocar à venda"; rotina `consolidar_precos_agendados`; `precos.py` com os casos da Pop TBC-5H21 e da CG QXA-4B21 de `dados-de-teste.md`; `salvar_precos` com histórico, auditoria e confirmação acima de 1% ao mês; "sem preço" em `transicionar`; `GET`/`PUT` `veiculos/{id}/precos/`, `POST .../simular/` e o liga e desliga do plano; `docs/api/veiculos.md` e OpenAPI.

#### T-495 · Backend: a locação lê o plano do veículo
- **Agente:** backend · **Regras:** `LOC-01`, `LOC-04`, `LOC-09`, `LOC-10`, `LOC-12`, `LOC-15`, `LOC-16` · **ADR:** 0041 · **Depende de:** T-494.
- **Pronto quando:** migrations 4 e 5; rascunho, confirmação, renovação e troca leem o preço do dia e recusam veículo sem plano; multa mínima congelada; caução parcelada; compra pelo `PlanoCompraVeiculo`; 410 no cadastro antigo de `PlanoCompra` e `PlanoEspecial`; comando `alinhar_veiculos_sem_preco`; seed Moto Rápida atualizado; testes.

#### T-496 · Design system e frontend: tela de preços e componente na ficha
- **Agente:** design-system → frontend · **Regras:** `VEI-12` a `VEI-17` · **Pode começar:** pelo contrato da T-494.
- **Pronto quando:** `/veiculos/[id]/precos` idêntica ao canvas (com agendar preço e o modal de custos mensais); "Preços desta moto" na ficha, com liga e desliga confirmado; aviso de tabela não preenchida na Frota e na ficha; componentes que faltarem (controle segmentado, liga e desliga) no design system; o front só exibe o que a API calcula; testes e capturas.

#### T-497 · Frontend: Nova locação e cadastro pelos planos do veículo
- **Agente:** frontend · **Regras:** `LOC-01`, `VEI-01`, `VEI-15` · **Depende de:** T-495.
- **Pronto quando:** a Nova locação oferece os planos do veículo e mostra o aviso do veículo sem plano; "Tipo de veículo" no cadastro e na importação; a tela antiga de preços só pela Administração, com o aviso de que os preços ficam em cada veículo; testes.

#### T-498 · Desvinculação da tabela antiga e conferência
- **Agente:** fullstack → qa · **Regras:** `VEI-12` a `VEI-17`, `LOC-15` · **Depende de:** T-495 e T-497.
- **Pronto quando:** nenhuma leitura de `preco_vigente` da categoria na ficha, na Frota, na importação e no assistente; QA com os casos de `dados-de-teste.md`; lista dos veículos sem preço migrável, dos agendados não migrados e das empresas com plano Entregador, para avisar antes do deploy em giro.ceo.

### Fluxo de venda (decisão do dono de 18 nov 2026)

Hoje o backend só tem a venda da quitação (`VEN-11`), a transferência e o cancelamento (`backend/apps/vendas/services.py`). Falta o fluxo da `VEN-01` à `VEN-10`: interessado, proposta, negociação, aprovação do desconto, venda concluída, troca, parcelas, contrato, comissão, funil e meta. Sem ele, o ticket médio (`VEN-12`, T-487) e as vendas do seed ficam vazios, e o catálogo interno (T-418) não tem para onde levar o interessado. Telas já existem: `Vendas`, `Venda` e `Vendedor` (desktop e celular). Cada tarefa entra com o aval do dono.

#### T-501 · ADR do fluxo de venda
- **Agente:** produto → arquiteto · **Regras:** `VEN-01` a `VEN-12`, `APR-01`, `FIN-09`, `VEI-07`, `LOC-16`.
- **Pronto quando:** o produto confere se as regras cobrem o fluxo inteiro e as telas, e leva ao dono o que faltar (pontos em aberto com padrão); a ADR define a máquina de estados da `Venda` sobre o model que já existe, os serviços, as rotas, a troca (`VEN-05`), as parcelas em contas a receber (`VEN-03`, `VEN-04`), o contrato de compra e venda, a comissão (`FIN-09`), o funil e a meta, e quebra o resto em fases se for grande; diz o que fica de fora (financiamento pelo banco parceiro, se não couber).

#### T-502 · Backend: fluxo de venda
- **Agente:** backend · **Regras:** `VEN-01` a `VEN-10`, `VEN-12` · **Depende de:** T-501.
- **Pronto quando:** o fluxo da ADR com mudança de status só por serviço, auditoria, uma venda aberta por veículo (`VEN-10`), aprovação do desconto acima de 5% (`VEN-02`, `APR-01`), `vendida` com contrato, parcelas, comissão e veículo `vendido` (`VEN-06`), cancelamento com estornos (`VEN-07`), funil, meta e ticket médio (`VEN-08`, `VEN-09`, `VEN-12`); a venda da quitação continua como está; `docs/api/` e OpenAPI; testes com os casos de `dados-de-teste.md` (VEN-0177).

#### T-503 · Design system e frontend: telas de venda
- **Agente:** design-system → frontend · **Regras:** `VEN-01` a `VEN-12` · **Pode começar:** pelo contrato da T-501 · **Leva:** o critério da T-418 sobre a venda da quitação na tela `Vendas`.
- **Pronto quando:** `Vendas`, `Venda` e `Vendedor` ligadas na API, desktop e celular, com proposta, negociação, aprovação pelo celular, troca, cancelamento, funil e meta; o front só mostra o que a API calcula; testes e capturas.

#### T-504 · Seed: vendas de setembro e outubro e conferência
- **Agente:** qa · **Regras:** `VEN-06`, `VEN-12` · **Depende de:** T-502 e T-499.
- **Pronto quando:** as 4 vendas concluídas de setembro (R$ 55.000,00) e as 4 de outubro (R$ 31.200,00) de `dados-de-teste.md`, criadas pelos serviços de venda; ticket médio e variação conferidos; os casos `xfail` de venda da T-019 (VEN-0177) ligados; teste ponta a ponta do fluxo.

#### T-527 · Prazo para os dados pessoais dos pedidos que falharam
- **Origem:** achado da Segurança no parecer do contrato da leva 2 da T-525 (#813), de baixa prioridade e anterior à leva. Entrou no backlog com o aval do dono em 07 dez 2026; fica para depois da T-525.
- **Agente:** backend (com a Segurança na revisão) · **Regras:** `AUD-06`, `PLT-16` · **Depende de:** T-525.
- **O problema:** `expirar_pedidos_compra` só apaga os dados pessoais do pedido `expirado`. O pedido `falhou` (da compra pública, do Django Admin e do painel) guarda nome, e-mail e celular do administrador sem prazo.
- **Pronto quando:** o pedido `falhou` tem prazo para apagar nome, e-mail e celular, e o mesmo serviço faz a limpeza, com evento de auditoria e teste. O prazo vem do Produto; se a regra não cobrir, ele leva ao dono com as opções.

#### T-528 · Relógio simulado nas contas de tempo da compra pública
- **Origem:** achado do Backend no PR #818 (T-525, leva 2), em 07 dez 2026. Com `GIRO_DATA_REFERENCIA` ligada, `criado_em` (`auto_now`, relógio real) é comparado com o agora do `comum.relogio` (simulado). No #818 o mesmo descompasso foi corrigido no criar empresa pelo painel (`PedidoCompra.solicitado_em`). Entrou no backlog com o aval do dono em 07 dez 2026; fica para depois da T-525.
- **Agente:** backend · **Regras:** `PLT-01`, `PLT-16` · **Depende de:** T-525.
- **O problema:** o limite de 3 pedidos por dia da compra pública (`apps/plataforma/compra.py`, perto da linha 507, `criado_em__gte` com o agora simulado) conta todo pedido como recente quando a data simulada está no passado; o selector perto da linha 1395 de `apps/plataforma/selectors.py` (`criado_em__lt`) tem a mesma mistura. Só aparece no desenvolvimento, no QA e na homologação com data simulada.
- **Pronto quando:** as duas contas usam o mesmo relógio dos dois lados, com teste com data simulada e o código da regra no nome.

#### T-529 · Ajustes baixos da Segurança na cobrança do painel
- **Origem:** parecer da Segurança no #825 (T-525, leva 2, faturas e cobrança), em 07 dez 2026: aprovado sem alto nem médio, com três baixas. Entrou no backlog com o aval do dono em 07 dez 2026; fica para depois da T-525.
- **Agente:** backend (com a Segurança na revisão; o item 2 passa antes pelo Produto) · **Regras:** `PLT-09`, `PLT-19`, `AUD-02`, `AUD-09`.
- **O que fazer:**
  1. A tarefa do "Cobrar todas atrasadas" recebe pela fila o ator (nome, id e IP) e grava a auditoria em nome dele. Mandar só o id e conferir no banco quem pediu, como a tarefa da criação de empresa pelo painel.
  2. O `GET faturas/{id}/cobrar/` mostra os e-mails completos dos administradores da locadora. O Produto decide se mascara (e como); se a regra não cobrir, leva ao dono com as opções.
  3. Os `POST` de cobrar não têm limite por usuário, só a trava de 60 s por fatura. Definir o limite com a Segurança.
- **Pronto quando:** os três itens resolvidos (ou o 2 decidido como está), com teste com o código da regra no nome.

#### T-533 · Avaliar cifrar o CPF e a CNH guardados no contrato
- **Origem:** observação baixa B-1 da Segurança no hotfix #833 (T-531), em 07 dez 2026. Com o hotfix, o CPF (ou CNPJ) e a CNH saem inteiros no contrato, como o dono decidiu (ponto 1 da T-530, #832), e ficam em claro no `versao_texto_html` e no PDF, enquanto o resto do sistema guarda esses números cifrados (ADR 0014). Entrou no backlog com o aval do dono em 07 dez 2026; fase 2, sem urgência.
- **Agente:** seguranca (com o arquiteto) · **Regras:** `AUD-04`, `AUD-06`, `LOC-15` · **ADR:** 0014.
- **O que fazer:** avaliar se o texto do contrato e o PDF guardados devem ser cifrados no armazenamento, sem quebrar o hash do PDF assinado (a prova do contrato), e registrar a base legal da LGPD para guardar o documento com os números inteiros pelo prazo legal.
- **Pronto quando:** parecer da Segurança com a decisão (cifrar ou manter, e por quê) e, se cifrar, uma ADR e a tarefa de implementação.
