# T-525 · leva 0 · conferência do QA (06 dez 2026, base local em 07 out 2026)

Django Admin local, conta `dono@giro.example`, empresa Moto Rápida (`em_teste`). Develop em 41dd079f (#766 e #771).

## CA-525-01 · Entrar como suporte (PLT-07): PASSA
- Ação "Entrar como suporte" com motivo "Chamado 1042", 30 minutos, "Só ver": a página de resposta mostra o link uma vez, com "Abrir" e o fim do acesso (`ca01-2`). O link abre o sistema em "Modo suporte" com o motivo e o fim (`ca01-3`).
- E-mail: 1 e-mail para mariana@motorapida.com.br ("o suporte entrou no sistema", com o motivo), no log do worker.
- Auditoria da empresa: 2 linhas "Entrou como suporte" (1042 e 1043), vistas pela Mariana (`ca01-4`). Auditoria da plataforma: eventos `suporte.entrar` 63 e 64, com o Dono e o motivo.
- Mensagens do Admin sem link (lista de empresas sem mensagem).
- Com o suporte bloqueado pela Mariana (`ca01-5`), o formulário recusa com "O administrador da empresa bloqueou o acesso do suporte" e nenhum acesso nem evento é criado (`ca01-6`). Suporte liberado de volta no fim.

## CA-525-02 · Mudar plano ou ciclo (PLT-04): PASSA, com ressalva de estado
- Sem motivo: recusado no formulário, "Informe o motivo para mudar o plano ou o ciclo." (`ca02-2`; o navegador também barra pelo `required`).
- Com motivo: "O plano Profissional anual vale a partir de 22 out." Auditoria da plataforma: `empresa.mudar_ciclo`, Dono, motivo "Pedido do cliente por e-mail", antes mensal R$ 160,00, depois anual R$ 1.600,00 (evento 65).
- Ressalva: a base está `em_teste`, não `ativa` com a FAT-0001 paga; a fatura de 22 nov anual (R$ 1.600,00) não foi gerada aqui, só o agendamento. Esse caminho fica com o teste de aceitação `test_plt_04_admin_muda_o_ciclo_pelo_servico`.

## B-01 · reenvio (#771): PASSA
- Reenvio do mesmo POST de "Entrar como suporte" e de "Mudar plano ou ciclo": volta o formulário com "Este formulário já foi usado. Confira os dados e envie de novo." Nenhum segundo acesso, nenhum segundo e-mail (1 tarefa de e-mail por acesso), nenhuma segunda mudança.

## Só o dono vê as ações: não conferido na tela
Só havia código de 2 etapas do Dono e da Mariana. A regra (`_so_o_dono`) tem o teste `test_plt_07_plt_04_so_o_dono_ve_as_acoes`; sem conferência no navegador com outra função.

## Achados
1. **Ciclo pendente não se desfaz pelo Admin.** Depois de agendar "anual", voltar para "Mensal" é recusado com "Este já é o seu plano." (o formulário compara com o ciclo atual e ignora o agendado), e o formulário abre com "Mensal", sem mostrar que há "anual" agendado. Passos: Empresas > Moto Rápida > Mudar plano ou ciclo > Anual + motivo > repetir com Mensal. Dono do conserto: Backend; decisão de regra (poder desfazer o agendado de ciclo) com o Produto.
2. **Estado da base alterada:** a Moto Rápida ficou com o ciclo anual agendado desde 22 out (evento 65) e com a decisão do achado 1 em aberto. A base não foi recriada.
3. O link de entrada do suporte, depois de aberto, abriu de novo em outro navegador (a página só o mostra uma vez; ele vale até o fim do acesso). Confirmar com o Produto/Segurança se é o desejado.
4. Em modo suporte, a tela de Auditoria da empresa mostra "O suporte não pode usar esta ação" (provavelmente intencional).
