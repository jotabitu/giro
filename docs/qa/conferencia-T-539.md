# Conferência de QA da T-539 · Meu perfil e sino do painel da plataforma

Critérios: `docs/qa/criterios/T-539.md` (CA-539-01 a 23). Stack local da cópia principal na `develop` `9c6d5da6` (com os PRs #885 e #886), 11 dez 2026, equipe Giro do seed (Dono, Diego, Paula, Caio). Conferência de leitura e de escrita: o banco ficou alterado e o relógio simulado foi até 23 out. Quem for rodar de novo recria o seed.

**Como foi feito.** A maior parte pela API do painel (`frontend/e2e/t539qa/*.mjs`, 4 logins com código de 2 etapas, depois uma sessão por troca de data), com o relógio em 07, 08, 11, 12, 13, 16, 18 e 23 out e as tarefas diárias rodadas pelo Orquestrador em cada data. A tela foi conferida com Playwright no Edge em 1440 px (Dono) e 390 px (sino e Meu perfil). Os e-mails não foram lidos. Capturas em `tarefas/handoffs/anexos/T-539/` (as do Frontend, `dono-*` e `diego-*`, ficam como estão).

## Resumo

| Situação | Critérios |
| --- | --- |
| Conferido e de acordo | 01, 02, 03, 04, 06, 09, 10, 11, 12 (isolamento), 13, 15, 17, 18, 19, 20, 21, 22, 23 |
| Conferido em parte | 05, 07, 08, 14, 16 |
| Não conferido (1ª rodada; a 2ª rodada, no fim, cobre quase todos) | cartão recusado (16), compra pública acima do teto e que falha (14), bloqueio pelo Django Admin (20), "Sair da conta" na tela (01), pessoa desativada e Larissa (12), e-mails de cada caso |

Nenhum defeito grave. Os achados estão abaixo; todos são baixos ou a confirmar.

## Resultado por critério

| Critério | Resultado | Como foi visto |
| --- | --- | --- |
| CA-539-01 | de acordo, menos o "Sair" | `cartao.linha` das 4 funções: "Dono", "Financeiro", "Sucesso do cliente", "Suporte", sem " · ". Na tela: avatar, nome e função sem filial; tocar no nome abre `/perfil` com o bloco destacado; ícone "Sair da conta" ao lado. Não conferi o clique de "Sair" (achado 7) nem o cartão no topo de Mais no celular |
| CA-539-02 | de acordo | Cabeçalho "Jota · Dono · 2FA ativa", sem Filiais; Nome, "Como devemos escrever", E-mail de acesso, Celular ("Para a equipe falar com você."); Função só leitura; sem "Quem muda é o Dono." para o Dono. `PATCH` de `email`, `funcao` e `apelido`: 400 "não muda em Meu perfil". Não vi a mensagem de Diego, Paula e Caio na tela |
| CA-539-03 | de acordo | Paula feminino: segue "Financeiro". Dono feminino: `rotulo_funcao` e cartão "Dona"; masculino e sem escolha: "Dono". Opções na tela: "Sem escolha (Dono)", "Feminino (Dona)", "Masculino (Dono)" |
| CA-539-04 | de acordo | "Informe o nome.", "Informe o celular com DDD."; Caio salva nome e celular juntos (cartão "Caio Ribeiro Lima"); evento `usuario.editar_meus_dados` com "nome, celular", sem valores; salvar de novo sem mudança não gera 2º evento; botão cinza sem mudança. (O roteiro marcou 2 falhas por contar eventos de outras pessoas: erro do teste, não do produto.) |
| CA-539-05 | em parte | Para paula@ e larissa@: 409 "Este e-mail já é usado por outra pessoa da equipe Giro."; para diego.santos@: 202; 4º pedido na hora: 429 (limite de 3 por hora). Não li o e-mail do link, o aviso ao e-mail antigo, o link de 1 hora nem o encerramento das outras sessões |
| CA-539-06 | de acordo | `dois_fatores` ativo, obrigatório, `obrigatorio_por` "plataforma" nas 4 funções; tela "Ativa · obrigatória para a equipe Giro · Gerenciar"; `POST 2fa/desativar/` não existe. Não troquei o aparelho nem conferi "Fale com o Dono da plataforma." |
| CA-539-07 | em parte | Lista só do painel, a atual primeiro, sem "Desconectar" nela; a outra com "Desconectar" e "Sair de todos os outros aparelhos". Rótulo da atual: "Este aparelho" (achado 3). Não conferi Safari no iPhone, cidade, o crédito DB-IP, o evento de segurança ao desconectar nem que o Django Admin não aparece |
| CA-539-08 | em parte | Aparência com "Vale só para você." e sem link. Foto não conferida |
| CA-539-09 | de acordo | Chaves das 4 funções exatamente como no critério, todas ligadas, sem "Resumo do dia" e sem chave urgente; Diego não mexe em `fatura_atrasada`, `compra_espera`, `acesso_bloqueado` nem `ligar_para_empresa` (400 "Este aviso não está disponível para a sua função."); mudar a chave da Paula valeu na hora |
| CA-539-10 | de acordo | Depois de Paula cobrar a FAT-0003, a atividade dela traz o evento com frase curta e sem R$; `ver_tudo` false para a Paula e true para o Dono; "Ver tudo na auditoria" só no Dono. Não conferi o estado vazio |
| CA-539-11 | de acordo | Sino com "9+", pop-up (1440) e gaveta (390) com "Marcar todas como lidas", abas Todas e Não lidas, "Escolher avisos em Meu perfil"; ler baixa o contador, "marcar todas" zera, `nao_lidas=true` só traz não lidos. Não conferi 20 por vez, atualização a cada minuto nem tocar no aviso pela tela |
| CA-539-12 | de acordo em parte | Diego não abre aviso do Caio (404); o sino da Mariana só tem `parcela_atrasada` e `aprovacao_pedida`, e nenhum aviso de locadora entrou no painel. Larissa e pessoa desativada: não conferi |
| CA-539-13 | de acordo | Dono cria a Motos Litoral: Caio recebe "Empresa nova" (abre o detalhe), o Dono não, Paula e Diego não. Compra pública: não conferi |
| CA-539-14 | não conferido | Só existe o aviso do seed ("Frota Norte passou do teto do dia", urgente, Dono). Não provoquei a compra acima do teto nem a que falha |
| CA-539-15 | de acordo | 11 out: Estrada Fácil, Caio e Dono; rodar de novo: 0; 12 out: 0; 13 out: Vento Sul; 18 out: Motos Litoral (sem forma). A Moto Rápida, com boleto cadastrado, não gerou aviso em 18 out. O caso positivo da Moto Rápida sem forma não foi feito, porque cadastrei o boleto antes para o CA-16 |
| CA-539-16 | em parte | 23 out: a Moto Rápida (com boleto) ficou `inadimplente`, e o Dono recebeu "Fatura atrasada" com link para a fatura; Caio e Diego não. Paula não foi conferida (chave desligada para o CA-22). "Cartão recusado": não conferido (precisa do parceiro de pagamento). A fatura é a FAT-0002, não a FAT-0001 do critério: foi o cancelamento e o desfazer da Mariana no CA-19, que cancela e recria a 1ª fatura (`PLT-06`), não um defeito |
| CA-539-17 | de acordo | 08 out: Dono e Paula receberam "Ligar para a empresa" (urgente, abre a FAT-0003); Caio e Diego não. Repetiu no D+7 da Estrada Fácil em 23 out. Não conferi com as chaves desligadas nem com a fatura paga antes, nem o e-mail |
| CA-539-18 | de acordo | 16 out, suspensão automática da Roda Vida: Dono, Paula, Caio e Diego. Pela Paula (na Pedalada, no lugar da Roda Vida, que ficou para o D+15): Dono, Caio e Diego receberam e a Paula não |
| CA-539-19 | de acordo | Mariana marca: Dono e Caio; desfaz: Dono e Caio de novo; Paula e Diego nunca |
| CA-539-20 | de acordo em parte | 5 senhas erradas: a 5ª dá 429 "PLT-08" e a 6ª, com a senha certa, segue bloqueada; o Dono recebeu o aviso urgente que abre `/plataforma/auditoria`; Paula, Caio e Diego não. O bloqueio pelo Django Admin e o e-mail não foram conferidos |
| CA-539-21 | de acordo | Mariana bloqueia o suporte: Diego, Caio e Dono recebem (abre `/plataforma/empresas/2`); Paula não |
| CA-539-22 | de acordo em parte | Com a chave "Fatura atrasada" da Paula desligada, a FAT-0003 da Pedalada (18 out) e a FAT-0002 da Moto Rápida (23 out) chegaram ao Dono e não à Paula. Os e-mails não foram conferidos |
| CA-539-23 | de acordo | Nenhum aviso nem chave fala em chamado, nas 4 pessoas |

## Achados

Todos baixos ou a confirmar; nenhum bloqueia o fechamento.

1. **Nome do Dono no ambiente.** Esperava "Dono Giro" (iniciais DG), como no critério e em `docs/regras/dados-de-teste.md`. Vi "Jota", com foto. É o usuário da base local de desenvolvimento, não o do seed; não é defeito do produto. Para o Orquestrador, se a captura tiver de mostrar o nome do critério.
2. **Mensagem para chave que não existe.** `PATCH avisos` com `resumo_do_dia` (Diego) devolve 400 `"resumo_do_dia" não é uma escolha válida.`; os outros grupos de fora devolvem "Este aviso não está disponível para a sua função.", como diz `docs/api/plataforma.md`. Esperava a frase do contrato também para esse grupo, ou o contrato dizer que o grupo desconhecido é "escolha inválida". Dono: Backend ou arquiteto (contrato).
3. **"Este computador" × "Este aparelho".** O CA-539-07 diz "Este computador"; a tela (`Perfil-Desktop`) e o código dizem "Este aparelho". É o critério que discorda da tela e do código; para o Produto acertar o texto do critério.
4. **Pé do menu sem `aria-current` em Meu perfil.** Esperava o bloco marcado como página atual (CA-539-01). Visualmente está destacado (captura `perfil-desktop.png`), mas o link "Jota · Dono" não leva `aria-current="page"` (os itens do menu levam). Para leitor de tela o bloco não é "página atual". Dono provável: Frontend.
5. **Limite de requisições do sino (a confirmar).** O contador do sino leva 429 (`muitas_requisicoes`) a partir da 31ª leitura no minuto (sonda com só o Dono: 30 passam, a 31ª trava por ~1 min). Na rodada 1, a leitura do sino do Caio levou 429 com muito menos chamadas dele, quando as 4 pessoas leram do mesmo IP (172.18.0.0/24, o do proxy): sugere contador por IP, o que faria uma equipe no mesmo escritório dividir o limite. A tela lê 1 vez por minuto, então não aparece na prática. A confirmar pelo Backend se o escopo é por usuário ou por IP.
6. **`plataforma_gerar_faturas` com erro em 18 out** (passado pelo Orquestrador): `duplicate key ... plataforma_faturaassinatura_cobranca_externa_id_key`. Suspeita: o provedor de pagamento falso guarda as cobranças na memória e recomeça a numeração a cada recriação do backend (que a troca de data faz). A confirmar pelo Backend; só afeta o ambiente com data simulada.
7. **"Sair da conta" não conferido na tela.** O roteiro clicou duas vezes sem ver a saída (a 1ª, antes de a página abrir; a 2ª ficou esperando o botão do pé do menu na página Meu perfil). Não afirmo defeito. Fica para quem conferir a captura do Frontend.
8. **Sessões não atravessam a troca de data simulada** (401 depois da troca de 13 para 16 e de 16 para 18 out). Só com data simulada; custa um código por troca. Sem ação.

## Estado do ambiente ao terminar

Relógio em 23 out. Mudanças feitas: FAT-0003 da Roda Vida cobrada pela Paula; Motos Litoral criada; Pedalada suspensa pela Paula; Roda Vida, Estrada Fácil, Vento Sul e Motos Litoral suspensas pelas tarefas; Moto Rápida `inadimplente`, com boleto escolhido, suporte liberado de novo e cancelamento desfeito; chave "Fatura atrasada" da Paula **desligada**; Paula bloqueada por 15 minutos. Antes de outra conferência: voltar o relógio e recriar o banco do seed.

## Para repetir

`frontend/e2e/t539qa/`: `lib.mjs` (cliente), `rodada1.mjs` e `rodada1b.mjs` (07 out), `dia.mjs <rótulo>` (lê os 4 sinos), `entrar.mjs`, `chave.mjs`, `mariana.mjs`, `bloqueio.mjs`, `ui.spec.ts`, `ui2.spec.ts` e `ui3.spec.ts` (tela), com `playwright.t539qa.config.ts`. O código de 2 etapas vem de `codigo-<pessoa>.txt` na pasta apontada por `QA_SP`.

---

## 2ª rodada: os casos que ficaram sem conferir (11 dez 2026)

Base local recriada do zero pelo Orquestrador (seed novo, relógio em 07 out, `develop` `9c6d5da6`). Uns foram vistos na tela ou no log do ambiente; outros, **por teste de aceitação e não na tela**, porque no desenvolvimento local o circuito não fecha (motivo em cada linha). Os testes novos estão no PR #891 (`t-539-qa-aceitacao`, se mescla); este PR segue só de conferência.

| Caso | Como foi conferido | Resultado |
| --- | --- | --- |
| **"Sair da conta"** (CA-539-01) | Na tela (Edge, 1440 px), Dono: tocar no ícone do pé do menu chama `POST /api/plataforma/auth/sair/` (204), sem confirmação, e volta ao login do painel; voltar a `/` sem login reabre o login. Captura `apos-sair-desktop.png` | de acordo |
| **Bloqueio pelo Django Admin** (CA-539-20) | 5 senhas erradas de `caio@giro.example` em `http://localhost:8000/admin/login/`: a 5ª bloqueia ("bloqueado por 15 minutos depois de 5 senhas erradas"). O Dono vê no sino "Acesso da equipe bloqueado · Caio Ribeiro, por tentativas erradas · Urgente"; tocar abre `/auditoria` (a auditoria da plataforma). Capturas `sino-bloqueio-admin-desktop.png` e `auditoria-apos-aviso-desktop.png` | de acordo |
| **E-mail do bloqueio** (CA-539-20, 22) | Log do worker: `Giro: acesso da equipe bloqueado por tentativas erradas`, para `dono@giro.example`, "Onde: Django Admin", IP mascarado (/24), "Bloqueado até" e como destravar. O e-mail continua saindo junto com o aviso | de acordo |
| **Compra acima do teto** (CA-539-14) | **Por teste**, `test_plt_23_qa_compra_acima_do_teto_pelo_fluxo` (#891), com a compra confirmada pela API e `GIRO_COMPRA_TETO_DIARIO=0`: o Dono recebe o urgente "Moto Rápida passou do teto do dia" com todas as chaves desligadas, abre `/plataforma/empresas`, mais ninguém recebe, e o e-mail à caixa da equipe sai. Não montado na tela: pede mudar a variável do ambiente e recriar o backend | de acordo |
| **Compra que falha ao criar a empresa** (CA-539-14) | **Por teste**, `test_plt_23_qa_compra_que_falha_ao_criar_pelo_fluxo` (#891): uma exceção no meio da criação desfaz a empresa, o Dono recebe "Moto Rápida: a compra falhou ao criar a empresa" (urgente, só ele) e o e-mail sai. Não montado na tela: só se provoca uma falha interna com código de teste | de acordo |
| **Cartão recusado, 2ª recusa** (CA-539-16) | **Por teste**, `test_plt_23_cartao_recusado_so_na_segunda` (já no Backend), rodado em contêiner avulso e verde: a 1ª recusa não avisa; a 2ª avisa Paula e o Dono ("Moto Rápida, pela 2ª vez"). Não montado na tela: o parceiro de pagamento falso guarda os cartões e as cobranças na memória de cada processo (web, worker e beat), e o circuito (escolher o cartão, pagar a 1ª fatura, ser cobrado de novo) passa pelos três, então só fecha num processo só, como no teste. Com o parceiro de verdade (Asaas, ambiente de homologação) dá para fazer na tela | de acordo, por teste |
| **Pessoa com convite pendente ou desativada** (CA-539-12) | **Por teste**, `test_plt_23_qa_pendente_e_desativada_nao_recebem` (#891, as duas situações): com a compra concluída, o Dono e o Caio recebem "Empresa nova" e uma pessoa do Sucesso e uma Dona, com convite pendente ou desativadas, não recebem nada. A troca de e-mail para `larissa@giro.example` recusada já tinha passado na 1ª rodada. Na tela não dá: quem tem convite pendente não entra, e o Dono não lê o sino dos outros | de acordo, por teste |
| **"Ligar para a empresa" e o e-mail** (CA-539-17) | `test_plt_23_ligar_para_a_empresa_e_urgente_e_o_email_continua` rodado e verde (a tela e o aviso já tinham sido vistos em 08 out na 1ª rodada) | de acordo |
| **E-mails que já existiam** (CA-539-22) | Vistos no log do worker: o do bloqueio (acima), o do convite da Moto Rápida e os do "limite do plano em 90%" saem como antes. O da compra à caixa da equipe e o da ligação do D+7 foram conferidos pelos testes (`mail.outbox`). Não li o e-mail da troca do e-mail de acesso nesta base | de acordo, em parte |

**O que continua sem conferir:** o e-mail da troca do e-mail de acesso (link de 1 hora e aviso ao e-mail antigo) e o cartão recusado na tela com o parceiro de verdade.

**Estado do ambiente ao terminar a 2ª rodada:** relógio em 07 out, base do seed; `caio@giro.example` bloqueado por 15 minutos pelo Admin (some sozinho ou por `destravar_login_plataforma`); nada mais mudou.
