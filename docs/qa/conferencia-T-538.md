# Conferência de QA da T-538 (Meu perfil e sino da locadora) e da rodada de planos da T-525

Critérios: `docs/qa/criterios/T-538.md` (CA-538-01 a 29) e `docs/qa/criterios/T-525.md`, rodada de planos (CA-525-28 a 35). Stack local da cópia principal na `develop` `aec9f413` (produção v0.4.1), 14 dez 2026. Locadora Moto Rápida (`motorapida.localhost:3000`) e painel (`admin.localhost:3000`). Relógio simulado em 07 out; no fim, o Orquestrador trocou para 08 out e rodou as tarefas diárias. **Conferência de leitura e de escrita: o banco ficou alterado** (lista no fim). Quem for rodar de novo recria o seed.

**Como foi feito.** A maior parte pela API (`frontend/e2e/t538qa/*.mjs`: login com código de 2 etapas gravado pelo Orquestrador em arquivo, uma sessão por pessoa, renovação com gravação do estado). Os e-mails foram lidos no log do worker (backend de console). A tela foi conferida com Playwright no Edge, em 1440 px e 390 px (`ui.spec.ts`, `sino.spec.ts`, `planos-ui.spec.ts`). Capturas em `tarefas/handoffs/anexos/T-538/` (as do Frontend, `perfil-claro-*`, `sino-claro-*` e as escuras, ficam como estão). Não alterei código de produto.

## Resumo

| Situação | O que |
| --- | --- |
| **Defeito** | CA-538-28: o agrupamento acima de 5 parcelas **não existe no código** (achado 1) |
| **Defeitos baixos** | horas e tempos relativos do Meu perfil e do sino fora da data simulada (2); linha do cartão com "Centro" em vez de "Filial Centro" (3); seed sem celular e sem o evento de convite (4); texto do evento de auditoria (5) |
| **Dúvidas para o Produto (respondidas)** | resumo do dia: assunto "todas as filiais" e "Recebido hoje" R$ 811,90: os dois estão certos, sem defeito (6) |
| **De acordo** | e-mail (pedido, confirmação, link vencido, substituído, cancelamentos, limite), senha, 2 etapas (ligar, trocar o aparelho, obrigatório), aparelhos, foto, tema, chaves por perfil, atividade, sino (lista, ler, 404 de outra pessoa), forma de tratamento, validações; planos e preços: **todos os CA-525-28 a 35 conferidos pela API passam** |
| **Não conferido** | modo suporte (CA-538-03, 27), cidade da DB-IP com cidade (29), aviso de documento vencendo e de desconto (19, 20), vendedora de 2 filiais (02), "obrigatória na empresa" (12), 403 das outras funções nos planos |

## Achados

**1. O agrupamento de avisos de parcela atrasada acima de 5 não está implementado (CA-538-28, `AUT-21`, T-538 · 6). Defeito.** Em 08 out, a tarefa `aut_21_parcelas_atrasadas` devolveu 18: são 6 parcelas da Filial Centro que venceram em 07 out (LOC-2818, 2817, 2816, 2815, 2801 e 2841) e seguem em aberto, avisadas **uma a uma** a cada uma das 3 pessoas (Mariana, Rodrigo, Lúcia; Bruna e João, nenhum). Pelo CA-538-28 (b), com 6 parcelas cada pessoa recebe **um aviso só**, "6 parcelas atrasadas hoje", que abre Contas a receber na aba "Em atraso" e conta 1 no número de não lidas. O sino do Rodrigo mostra as 6 linhas separadas (`sino-rodrigo-08out-desktop.png`) e o número vai de 9 para 15. O texto "parcelas atrasadas hoje" não existe em `backend/` (a `develop` só tem a regra e os critérios, #870; o código do agrupamento está em aberto, como diz `docs/agentes/retomada.md`). Passos: relógio em 08 out, rodar `financeiro.avisar_parcelas_atrasadas` no schema `motorapida`, abrir o sino do Rodrigo. O caso (a), até 5, ficou sem ser conferido porque o seed tem 6 parcelas no dia. **Dono: Fullstack.** Os casos (c) e (d) do CA-538-28 dependem disso e ficam sem conferir.

**2. O Meu perfil e o sino formatam datas e horas com o relógio do navegador, não com a data simulada. Defeito baixo (só aparece com o relógio simulado, mas atrapalha toda conferência de QA).** Com o relógio em 07 out e o navegador em 14 dez: Senha da Mariana "trocada há **4 meses** · 07 ago" (esperado "há 2 meses · 07 ago"); Senha do Rodrigo, trocada em 07 out, "trocada há 2 meses · 07 out" (esperado "trocada hoje · 07 out"); Aparelhos: "Edge no Windows · **07 out, 20:02** · Este aparelho" (esperado "agora"; o outro, "Chrome no Windows", deveria ser "agora" também, por menos de 5 minutos); Atividade recente: "**07 out** · entrou pelo Edge" (esperado "Hoje, 09:12 · entrou pelo Chrome"). O resto do sistema usa a data simulada (ex.: "Devolução atrasada 25 dias", "Data simulada: 07/10/2026" na faixa). No sino, os avisos novos ficam com `criado_em` do relógio real (`2026-12-14T23:06:09Z`) e os "lidos" com a data simulada (`2026-10-08T23:07:05Z`): "há 4 min", "11 DEZ". Passos: `make seed`, relógio em 07 out, abrir `/perfil` como Mariana (`ui.spec.ts`, `perfil-mariana-desktop.png`). **Dono: Frontend** (formatação) e **Backend** (`criado_em` dos avisos). Em produção não aparece.

**3. A linha do cartão do pé do menu usa o nome curto da filial. Defeito baixo (texto).** Rodrigo: "Gerente · **Centro**" (pé do menu, `perfil-rodrigo-desktop.png`; API `cartao.linha`). O CA-538-02 e `docs/api/perfil.md` mandam "Gerente · **Filial Centro**" (uma filial, o nome dela). Bruna e João saem "Vendedora · Centro" e "Vistoriador · Centro". Lúcia, "Financeiro · todas as filiais", e Mariana, só "Administradora", estão certas. **Dono: Backend** (`rotulo_filiais` usa o nome curto, e o cartão deveria usar o nome).

**4. O seed não bate com `dados-de-teste.md` ("Meu perfil da Mariana em 07 out"). Baixo.** A Mariana vem **sem celular** (esperado "(85) 99812-4410", CA-538-04); todos os usuários têm `celular` vazio. A atividade dela não traz "Ontem, hh:mm · convidou João Silva" (convite de 06 out): o evento mais antigo é `veiculo.precos_salvar` de 07 out 10:30, que aparece como "fez uma alteração na operação" (a frase genérica funciona). **Dono: QA/Backend** (`seed_moto_rapida`).

**5. O texto do evento `usuario.editar_meus_dados` diz "primeiro nome ou apelido, celular" e "forma de tratamento", em minúsculas.** O CA-538-06 e o CA-538-25 mandam "Como prefere ser chamada, Celular" e "Forma de tratamento". Sem valores, como pede. Baixo.

**6. Resumo do dia (`AUT-20`): dúvidas respondidas, sem defeito.** O Produto respondeu pela regra (PR 898, 14 dez): (a) o assunto "todas as filiais" está certo, porque a `AUT-20` usa o escopo da pessoa (`USR-07`), e o CA-538-21 foi corrigido; (b) R$ 811,90 está certo, porque o recebido do resumo é o de contas a receber, sem a caução de R$ 300,00 da LOC-2856 (`FIN-15`, `FIN-18`). Abaixo, o que foi visto e a pergunta original. O e-mail de 07 out saiu para a Mariana, só para ela (a do Rodrigo estava desligada): assunto "Resumo do dia 07/10 · **todas as filiais**", corpo "Locações abertas hoje: 0; Devoluções concluídas hoje: 0; Devoluções atrasadas: 1; **Recebido hoje: R$ 811,90**; Parcelas em atraso: 2 (R$ 1.646,40); Aprovações esperando: 2" (texto passado pelo Orquestrador, que o capturou em memória). (a) O CA-538-21 fala "resumo da Filial Centro"; a Mariana é administradora com todas as filiais (1), então o assunto pode estar certo. (b) O caixa de 07 out do seed soma **R$ 1.111,90** recebido, e o e-mail diz R$ 811,90: a diferença de R$ 300,00 parece a caução, que não é recebimento de conta. Preciso saber qual é o certo. Em 08 out, sem locação aberta, devolução nem recebido, o e-mail **não saiu** (retorno 0), como manda o critério, mesmo com 2 parcelas em atraso.

## Resultado por critério

| Critério | Resultado | Como foi visto |
| --- | --- | --- |
| CA-538-01 | de acordo | Pé do menu: avatar MC, "Mariana Costa", "Administradora"; o nome abre `/perfil` com `aria-current="page"`; rótulo "Meu perfil: Mariana Costa"; "Sair da conta" (João) encerra só a sessão (204) |
| CA-538-02 | em parte | Lúcia, Mariana, iniciais LF e rótulo certos; Rodrigo, Bruna e João com "Centro" (achado 3). Bruna com 2 filiais: não conferido |
| CA-538-03 | em parte | `/mais` no celular traz o cartão "Mariana Costa · Administradora"; modo suporte não conferido (exige o Dono entrar em suporte) |
| CA-538-04 | de acordo, menos o celular | Cabeçalho "Administradora · Todas as filiais · 2FA ativa", "Trocar foto", Dados pessoais, "Muda em Usuários", Filiais "Todas (1)", no computador e no celular (390). Celular vazio no seed (achado 4) |
| CA-538-05 | de acordo | Rodrigo: "Quem muda é o administrador."; `PATCH` de `perfil`, `filiais` e `email`: 400 "Este campo não muda em Meu perfil." |
| CA-538-06 | de acordo | "Mari" e "(85) 98888-0000" salvos; evento sem valores (achado 5); apelido vazio volta a "Mariana" |
| CA-538-07 | de acordo | "Informe o nome.", "Informe o celular com DDD.", apelido de 31 recusado ("Use até 30 caracteres."), nada gravado |
| CA-538-08 | de acordo | Mensagem exata; link no e-mail novo, aviso ao antigo com "Se não foi você, troque sua senha: isso cancela a troca." (e-mail mascarado `a***@p***.example`); o login com o e-mail novo falha até confirmar; senha errada: 400 |
| CA-538-09 | de acordo | Confirmar sem sessão: 200 "Pronto. Seu e-mail de acesso mudou."; a sessão do iPhone caiu e a do computador seguiu; o antigo recebeu "Seu e-mail de acesso mudou. Agora você entra com m***@m***.com.br."; auditoria `pedir_troca_email` e `trocar_email` sem endereços. Voltei o e-mail ao do seed |
| CA-538-10 | em parte | Outra pessoa da empresa: 409 com a frase; e-mail de outra empresa aceito; link substituído, 410; 4º pedido da hora: 429. Não conferi o link de 61 minutos nem "passou a ser de outra pessoa entre pedido e confirmação": o `PATCH` de Usuários não muda o e-mail, e não criei convite para provocar |
| CA-538-11 | de acordo | Senha errada: nada muda; senha certa: 204, as outras sessões caem, `senha_trocada_em` passa a hoje. A frase "trocada hoje" não saiu na tela por causa do achado 2 |
| CA-538-12 | de acordo | Mariana e Lúcia: desligar recusado (422 `USR-02`). Rodrigo liga (8 códigos de recuperação), reconfirma e desliga; auditoria `usuario.ativar_2fa` e `usuario.desativar_2fa`. "Obrigatória na empresa": não conferi |
| CA-538-13 | de acordo | Lista com a atual primeiro, "Safari no iPhone" com `sistema` `ios`, sem IP legível (máscara); na tela, "Este aparelho" sem "Desconectar" e "Sair de todos os outros aparelhos". Horas fora do esperado (achado 2) |
| CA-538-14 | de acordo | Desconectar encerra na hora (204), o iPhone volta ao login (401), `sessao.encerrar` na segurança; sessão de outra pessoa: 404; "Sair de todos os outros" deixa só a atual |
| CA-538-15 | em parte | JPG 1200 × 800 com GPS aceito, aparece em Usuários, `usuario.trocar_foto` sem imagem, "Remover foto" volta às iniciais, `usuario.remover_foto`. Não medi os 256 px nem a falta de EXIF no arquivo gravado |
| CA-538-16 | de acordo | PDF, GIF, JPG de 6 MB e PDF com nome `.jpg`: 400 "Envie uma foto JPG, PNG ou WebP de até 5 MB."; WebP aceito |
| CA-538-17 | de acordo | Escuro vale na hora e na sessão do celular, "Do sistema" aceito, tema do Rodrigo não mudou; na tela, `data-theme` vira `dark`; texto "Vale só para você. As cores da marca vêm de Empresa e marca." sem link no Rodrigo. Login, contrato e vitrine claros: não conferi |
| CA-538-18 | em parte | Mariana e Rodrigo: 3 chaves + resumo desligado, sem "Manutenção chegando" (400 ao tentar); Lúcia: "Parcela atrasada" e "Resumo" (sem aprovação); Bruna e João: lista vazia, bloco ausente; 400 para grupo que o perfil não recebe. "Aprovação pedida" com permissão extra: não conferi |
| CA-538-19 | em parte | Em 07 e 08 out a Carlos (30 set) e a LOC-2790 (12 set) não geraram aviso novo. A chave desligada e o CRLV da CDL-0B10: o seed não tem data de documento; cobertos só pelos testes do Backend |
| CA-538-20 | não conferido | Pede o fluxo de desconto da Bruna; coberto por `test_usr_17_aviso_de_aprovacao` |
| CA-538-21 | de acordo | E-mail de 07 out só para a Mariana, sem e-mail para o Rodrigo; em 08 out, sem movimento, não saiu (achado 6) |
| CA-538-22 | em parte | Frases: "entrou pelo Chrome", "entrou pelo Safari", "fez uma alteração na operação", "pediu para trocar o e-mail de acesso", sem valor em R$; suporte e Sistema não entram; "Ver tudo na auditoria" só na Mariana (`ver_tudo`). "Hoje, hh:mm" e "Ontem": achados 2 e 4 |
| CA-538-23 | de acordo | Cada um cancelou o pedido e o link deu 410 "Este link venceu...": desconectar a sessão do pedido (Rodrigo), trocar a senha (Bruna) e "Sair da conta" (João). Desativar a pessoa e desligar as 2 etapas: não conferi |
| CA-538-24 | de acordo (com o Rodrigo) | Sem 2 etapas recentes, 403 `2fa_recente`; o antigo entra até confirmar o novo; ao confirmar, 8 códigos novos, códigos antigos recusados, outras sessões caem (6 → 1), o antigo deixa de valer, `usuario.trocar_autenticador` "Trocou o aparelho das 2 etapas". Não troquei o da Mariana, para não perder o aparelho do seed |
| CA-538-25 | de acordo | Feminino: "Administradora"; masculino e sem escolha: "Administrador"; Usuários continua "administrador"; a Mariana não muda a forma da Bruna (400 "Só a própria pessoa muda"); evento cita "forma de tratamento" sem o valor |
| CA-538-26 | de acordo | Sino com "9+" (aria "14 não lidas") no computador e no celular, "Todas", "Não lidas", "Marcar todas como lidas", "Escolher avisos em Meu perfil"; tocar no aviso abriu `/financeiro/receber?conta=122` e o marcou como lido (confirmado pela API); "Marcar todas" zerou o número. O número do botão só caiu na releitura seguinte (logo depois do clique ainda dizia 14): conferir se o CA pede a queda na hora |
| CA-538-27 | em parte | Ler aviso de outra pessoa: 404. Token de suporte: não conferido |
| CA-538-28 | **falha** | Achado 1 |
| CA-538-29 | em parte | Sem cidade (base ausente), `atribuicao_cidade` é `null` nas duas rotas e o rodapé não aparece. Com cidade: não conferi |
| CA-525-28 | de acordo | Três cartões na ordem certa, 2/3/0 empresas, R$ 130,00 / 160,00 / 899,00, 30/1/3, 150/3/10 e "Sem limite", "Mais escolhido" só no Profissional, "Fora da venda" no Completo, "anual com 2 meses grátis"; no celular "5 planos · 5 empresas" (com os 2 que criei); nenhum cartão cita vendas, manutenção, comissões, relatórios ou WhatsApp |
| CA-525-29 | de acordo | R$ 160,00 para R$ 180,00: mensagem "As 3 empresas que já assinam continuam...", anual R$ 1.800,00, lista de empresas igual, `plano.editar` com 16000 e 18000; simulações: Pedalada R$ 16,67 em 10 out e fatura de 17 out de R$ 180,00, Vento Sul 1ª fatura R$ 180,00, Moto Rápida anual R$ 1.800,00 em 22 nov. Voltei o preço. Criar empresa e conferir faturas: não conferi |
| CA-525-30 | não conferido | Compra com preço velho, pedido aceito e agendamentos: cobertos só pelos testes do Backend |
| CA-525-31 | de acordo | 11 meses: R$ 1.760,00; 12: R$ 1.920,00; 0 e 13: "Use de 1 a 12 meses." |
| CA-525-32 | de acordo | Essencial (2 empresas): filiais de 1 para 2 e Manutenção e despesas valem na hora; baixar veículos e tirar módulo: 409 com a frase exata; nome travado ("O nome não muda com empresas no plano."); módulos fixos com "Todo plano tem."; Completo muda nome e de "sem limite" para número. "Perto do limite do plano" e o pedido aberto: não conferi |
| CA-525-33 | de acordo | Essencial fora da venda: some da compra, a Pedalada segue nele ("Plano atual" no Mudar plano); tirar também o Profissional: 409 "Deixe pelo menos um plano na página de compra."; Completo à venda sem textos: recusado; selo fora da venda: recusado; selo no Completo tira o do Profissional. A compra pública mostra Essencial e Profissional, com "Mais escolhido" |
| CA-525-34 | de acordo | "Frota grande" criado ("Plano Frota grande criado."), por último, fora da venda, `plano.criar`; "profissional" repetido: "Já existe um plano com esse nome."; nome de 41 letras recusado |
| CA-525-35 | de acordo | "Começar de" traz a cópia com os valores do Profissional; criado sem empresas, fora da venda e sem selo, `plano.duplicar`; salvar com a tela velha: 409 `plano_mudou` com a frase. (Gravar sem mudar nada não muda o `atualizado_em`: com a tela velha e sem mudança o salvar passa; só mudança real dá o 409) |

## 2ª rodada (15 dez 2026): correções dos PRs 899, 900, 901, 902 e 904

Stack local na `develop` `39fb4a65`, base recriada com o seed novo e depois atualizada para o PR 907 sem mudar o que foi conferido. Relógio em 07 out e em 08 out (com `aut_21_parcelas_atrasadas` rodada pelo Orquestrador). Roteiros: `rodada2.spec.ts`, `r2-agrupado.mjs`, `r2-evento.mjs` e `r2-evento-leitura.mjs`, em 1440 px e 390 px. Capturas `r2-*` em `tarefas/handoffs/anexos/T-538/`. **Resultado: os 5 pontos de acordo, sem defeito novo.**

| Ponto | Resultado | Como foi visto |
| --- | --- | --- |
| 1. Agrupamento acima de 5 (CA-538-28 b, PR 900) | de acordo | Em 08 out, Rodrigo e Mariana têm **um aviso só**, "6 parcelas atrasadas hoje", no lugar das 6 linhas. Tocar nele abre `/financeiro/receber?aba=atrasadas` com "Em atraso" marcada e o marca como lido (de 9 para 8 não lidas, Rodrigo). `r2-receber-em-atraso-desktop.png`, `r2-sino-*-08out-desktop.png` |
| 2. Cartão "Gerente · Filial Centro" (PR 901) | de acordo | Pé do menu do Rodrigo. O cabeçalho do Meu perfil mostra "Gerente" e "Centro" (nome curto), que o CA-538-04 não fixa. `r2-perfil-rodrigo-desktop.png` |
| 3. Texto do evento `usuario.editar_meus_dados` (PR 901) | de acordo | Na auditoria da Mariana: "Editou os próprios dados" com detalhe "Como prefere ser chamada, Celular", sem valores. Na atividade do Rodrigo: "editou os próprios dados". Para gerar o evento, o Rodrigo editou apelido e celular e voltou ao original (celular vazio de novo) |
| 4. Mariana: celular e atividade (PRs 901, 902, 904) | de acordo | Celular "(85) 99812-4410". Atividade em 07 out, 3 linhas na ordem do `dados-de-teste.md`: "Hoje, 08:55 · entrou pelo Edge", "Ontem, 16:20 · definiu as filiais de João Silva", "Ontem, 16:20 · convidou João Silva" (mesma hora, a das filiais em cima). `r2-perfil-mariana-desktop.png` e `-celular.png` |
| 5. Datas pela data simulada (PR 899) | de acordo | Mariana: senha "trocada há 2 meses · 07 ago" (celular, "trocada em 07 ago"). Rodrigo: "trocada hoje · 07 out"; aparelho "agora". Sino em 07 out: "agora", "05 out", "02 out", "15 set"; em 08 out, "ontem, 09:00" e "ontem, 07:00". O aviso novo diz "há 56 min" (hora real do relógio). Some o "há 4 meses" e o "11 DEZ" da 1ª rodada |

**Sem conferir:** os casos (a), (c) e (d) do CA-538-28 (5 parcelas, segunda filial, execução perdida): o seed não tem esses dados, e ficam com `test_aut_21_agrupa_ate_5`, `test_aut_21_agrupa_por_pessoa` e `test_aut_21_agrupa_execucao_perdida`. Os achados 1 a 5 da 1ª rodada passam a corrigidos, exceto o caso (a), (c) e (d) acima.

**Duas observações, sem defeito:** (1) em 08 out o sino do Rodrigo traz também a parcela individual da LOC-2841 (30/09), do aviso de 07 out, e ela entra nas não lidas; (2) a atividade da Mariana em 08 out começa com duas linhas "mudou as configurações" de hoje, do preparo do ambiente. A Mariana em 08 out entra no topo como "Hoje, 10:17 · entrou pelo Edge".

**Banco depois da 2ª rodada:** relógio em 08 out; Rodrigo com os dados originais.

## O que não foi conferido, e por quê

- **Modo suporte** (CA-538-03, 27): exige o Dono entrar em suporte pelo painel; não montei.
- **Aviso de documento vencendo, de desconto e a chave de "Aprovação pedida" da Bruna** (CA-538-19, 20): o seed não tem datas de documento e o fluxo de desconto pede dados novos; os testes do Backend cobrem (`test_usr_17_aviso_de_aprovacao`, `test_usr_17_preferencia_desligada_nao_grava_no_sino_nem_manda_email`).
- **Cidade com a DB-IP** (CA-538-13, 29): sem a base local, não há cidade para ver.
- **Planos**: 403 das outras funções (só o Dono tem código neste ambiente), compra pública com preço velho, Criar empresa pelo preço novo e a trava por pedido aberto.
- **Telas de planos, só em desktop**: li o texto e olhei as capturas do Planos e preços, do Novo plano ("Cópia do Profissional") e do Editar (Essencial e Profissional); o celular só teve captura, sem leitura de cada frase.

## Banco e ambiente depois da conferência

- Relógio em **08 out** (o Orquestrador pode voltar para 07 out).
- Planos: **Essencial com 2 filiais e Manutenção e despesas ligada** (não dá para desfazer pela tela: baixar com empresas é recusado), e dois planos novos, "Frota grande" e "Profissional (cópia)". Preço, selo, venda e textos do Profissional e do Completo voltaram ao seed.
- Meu perfil: tudo restaurado (apelido, celular, forma, tema, senhas, e-mails, 2 etapas do Rodrigo desligadas). Avisos: "Resumo do dia" ligado para a Mariana. Os avisos do Rodrigo, em 08 out, estão todos lidos.
- Perdi duas sessões da Mariana por reaproveitar um refresh antigo (o sistema encerra a sessão, como deve): foi erro do meu roteiro, já corrigido; não é defeito do produto.

## Scripts

`frontend/e2e/t538qa/` (`lib.mjs`, `util.mjs`, `codigo.mjs`, `rodada1.mjs`, `rodada1b.mjs`, `rodada2a.mjs`, `rodada2m.mjs`, `rodada3.mjs`, `planos1.mjs` a `planos3.mjs`, `ui.spec.ts`, `sino.spec.ts`, `planos-ui.spec.ts`) e `frontend/playwright.t538qa.config.ts`. Exigem `QA_SP` (pasta de trabalho com os arquivos `codigo-<pessoa>.txt`) e a stack local; o leitor de código ignora o que foi gravado antes de começar a esperar.
