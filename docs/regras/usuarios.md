# Usuários, perfis e permissões

> Parte das regras de negócio do Giro. Convenções e índice: [`docs/regras-de-negocio.md`](../regras-de-negocio.md). O histórico de mudanças desta seção fica em [`historico.md`](historico.md).

Cada usuário tem 1 perfil e uma lista de filiais. O perfil define o menu e as ações; a filial define quais dados ele vê. Telas: `Admin-Usuarios`, `Convite`, `Login`, e as iniciais de cada perfil (`Gerente`, `Vendedor`, `Vistoriador`, `Financeiro`, `Main`/`Pos-Dashboard`).

| Ação | Administrador | Gerente | Vendedor | Vistoriador | Financeiro |
| --- | --- | --- | --- | --- | --- |
| Ver painel e relatórios | todas as filiais | sua filial | só os seus números | — | todas as filiais |
| Consultar veículos (Frota e ficha, só leitura) | sim | sim | sim | sim (Consultar veículo) | sim |
| Cadastrar e editar veículo | sim | sim | — | atualizar km e avarias | — |
| Ver rendimento e custo de manutenção do veículo (`VEI-05`) | sim | sim | — | — | sim |
| Excluir veículo sem histórico (`VEI-22`) | sim | sim (sua filial) | — | — | — |
| Cadastrar cliente | sim | sim | sim | — | — |
| Excluir cliente sem histórico (`CLI-13`) | sim | sim | — | — | — |
| Desativar, reativar e excluir filial nunca usada (`FIL-06`, `FIL-07`) | sim | — | — | — | — |
| Criar locação | sim | sim | sim | — | — |
| Fazer vistoria (saída e devolução) | sim | sim | sim | sim | — |
| Cancelar locação | sim | sim, e aprova os pedidos | pede | — | — |
| Desconto acima de 5% | sim | sim, e aprova os pedidos | pede | — | — |
| Registrar retirada à mão, antes da assinatura ou do pagamento (`LOC-17`) | sim | sim (sua filial) | — | — | — |
| Criar venda / proposta | sim | sim | sim | — | — |
| Receber pagamento no caixa | sim | sim | sim | — | sim |
| Abrir e fechar caixa, sangria | sim | sim | sim (sua filial) | — | sim |
| Lançar despesa | sim | sim | sim | sim (manutenção e peças) | sim |
| Aprovar despesa acima de R$ 500 | sim | aprova | — | — | — |
| Lançamento avulso em contas a receber (multa, avaria, outro), cancelar, renegociar, estornar | sim | sim | — | — | sim |
| Pagar contas, conciliação, comissões | sim | — | — | — | sim |
| Abrir ordem de serviço | sim | sim | — | sim | — |
| Criar e iniciar movimentação de veículo, cadastrar local de apoio (`MOV-02`; quem leva registra as chegadas) | sim | sim (sua filial) | — | — | — |
| Exportar as despesas em CSV (tela `Despesas`, `FIN-16`) | sim | — | — | — | sim |
| Administração (marca, filiais, usuários, preços, contratos, integrações, assinatura, auditoria, exportar) | sim | — | — | — | — |

**Regras**

- `USR-01` Convite por e-mail, com link válido por 7 dias. Na fase 1, o convite não vai pelo WhatsApp (decisão do dono de 11 nov 2026, ADR 0034: o WhatsApp fica só na régua da assinatura); a caixa "A pessoa aceita receber o convite pelo WhatsApp" continua como está e não muda o envio (seção Automações). O e-mail é obrigatório em todo usuário, porque é o login (`USR-06`); o celular é opcional. A pessoa cria a senha e entra já com perfil e filiais definidos. Convite pendente conta no limite de usuários do plano.
  - **Sem convite não há acesso.** O administrador não cria usuário com senha: o acesso sempre nasce por convite, e a senha só a própria pessoa cria.
  - **Copiar link do convite.** No painel da pessoa com convite pendente (`convite_pendente`, vencido ou não), o administrador tem "Copiar link do convite", para mandar o link por outro canal. Copiar gera um link novo de 7 dias e invalida o anterior, como o reenvio, porque o sistema guarda só o hash do link e não tem como mostrar o antigo. Quem abre um link substituído vê o mesmo aviso do convite vencido: "Este convite venceu. Peça um novo ao administrador.". O link novo aparece uma vez, para copiar, e não sai por e-mail nem por WhatsApp; a tela avisa "O link anterior deixa de valer.". Cada cópia grava evento de auditoria (`seguranca`, sem o link). Só o administrador copia; o suporte Giro não (`PLT-07`). Copiar não muda o status nem a contagem do plano.
- `USR-02` Verificação em 2 etapas obrigatória para administrador e financeiro; opcional para os demais (o administrador pode tornar obrigatória para todos).
  - Quem é obrigado liga as 2 etapas no primeiro acesso. Os demais ligam e desligam em Meu perfil (`USR-13`), a menos que o administrador tenha tornado obrigatório para todos. A senha se troca em Meu perfil, com a senha atual, ou pelo "Esqueci a senha".
  - A tela Minha conta tinha ido para a fase 2 (decisão de 25 out 2026, T-356). O dono a trouxe de volta como **Meu perfil** em 08 dez 2026 (T-538), antes da leva 3 (`USR-10` a `USR-17`).
- `USR-03` Permissões extras por pessoa (marcar em `Admin-Usuarios`): aprovar descontos acima de 5%, cancelar contratos, ver relatórios de todas as filiais. Elas somam ao perfil, nunca tiram.
- `USR-04` Desativar usuário encerra a sessão na hora. O histórico do que ele fez continua. Usuário desativado não conta no limite do plano. Reativar depende de a pessoa já ter chegado a `ativo`: quem já foi `ativo` volta `ativo`; quem nunca chegou a `ativo` (convite cancelado, mesmo que já tenha criado a senha) volta para `convite_pendente`, com convite novo de 7 dias pelos mesmos canais (`USR-01`). Nos dois casos, reativar respeita o limite do plano (`PLT-03`).
- `USR-05` Menu. Cada perfil tem o seu menu (o da tela inicial dele), que vale no início e nas telas próprias do perfil: as telas que os itens desse menu abrem, com as telas de dentro delas. As demais telas usam o menu completo do perfil, que traz só os itens que a tabela de perfis permite a ele. O item do início leva o nome do início do perfil: "Visão geral" do administrador, "Visão da filial" do gerente, "Início" do vendedor e do financeiro. Itens sem permissão nunca aparecem desabilitados, simplesmente não aparecem.
  - **Vistoriador:** um menu só, em todas as telas: Vistorias de hoje (agenda), Consultar veículo e Avarias abertas. A tabela de perfis dá a ele só vistorias e veículos, então o menu completo dele é o próprio menu do perfil: sem Visão geral (ele não vê painel) e sem Locações (a lista de locações não é dele; ele chega à vistoria e à devolução pela agenda, `VIS-05`).
  - **Gerente:** telas próprias são o início, Aprovações, Veículos, Locações, Vendas, Clientes, Manutenções, Caixa da filial e Relatórios. Contas a receber e Despesas usam o menu completo.
  - **Vendedor:** telas próprias são o início, Locações, Veículos e Clientes, nessa ordem; na fase 2, também Vendas, Vitrine e Minhas comissões. Veículos é só leitura: a Frota e a ficha, sem as ações de cadastro e de status, e sem o rendimento e o custo (`USR-09`). Caixa do dia, Contas a receber e Despesas usam o menu completo.
  - **Financeiro:** telas próprias são o início, Contas a receber, Contas a pagar (Despesas), Caixa e bancos (Caixa do dia), Veículos e Comissões, nessa ordem. Veículos é só leitura, como no vendedor, mas com o rendimento e o custo (`VEI-05`, `USR-09`). Clientes, Conciliação e Relatórios usam o menu completo.
  - **Administrador:** não tem menu próprio; usa o menu completo em todas as telas, inclusive no início. O menu completo dele traz, em Operação, Vistorias de hoje (a agenda, `VIS-05`) e Avarias abertas, logo depois de Locações (decisão do dono de 09 nov 2026, T-442). Com todas as filiais escolhidas, a agenda junta as filiais em ordem de horário e mostra a filial de cada item. O gerente e o vendedor continuam chegando à vistoria pela ficha da locação.
  - **Movimentações para quem leva:** o vendedor e o vistoriador ganham o item Movimentações, no menu do perfil e no completo, só enquanto houver uma movimentação não concluída que eles levam (`MOV-02`); a tela mostra só as deles. Administrador e gerente têm o item sempre.
- `USR-06` Login com e-mail e senha; 5 tentativas erradas bloqueiam por 15 minutos e avisam o administrador. Sessão expira após 12 h sem uso no desktop e 30 dias no celular. Não existe opção "manter conectado".
- `USR-07` Escopo de filial: o seletor de filial no topo do menu mostra só as filiais da pessoa. Administrador e financeiro veem todas as filiais ativas, sem depender das filiais ligadas a eles, e podem escolher "Todas as filiais" (tabela de perfis e `USR-08`). Quem tem a permissão extra de ver relatórios de todas as filiais (`USR-03`) escolhe "Todas as filiais" só no painel e nos relatórios. "Todas as filiais" inclui os dados das filiais desativadas que ainda têm contas ou histórico (`FIL-06`). A lista de Clientes não segue o seletor: o cliente é da empresa, e a lista tem filtro de filial próprio (`CLI-10`).
- `USR-08` Tela inicial por perfil. Todos entram pela mesma rota de início, e o sistema mostra a variante do perfil:
  - **Administrador:** `Pos-Dashboard` (o que falta da implantação) até a `IMP-01` concluir; depois, o painel geral de todas as filiais.
  - **Gerente** (`Gerente`, só a sua filial): aprovações pendentes da filial, sem os pedidos que ele mesmo fez (`APR-09`); ocupação; receita da semana; devoluções atrasadas; manutenções; frota da filial por estado; e a equipe da filial hoje, com "online" quando a pessoa usou o sistema nos últimos 5 minutos.
  - **Vendedor**, só os próprios números: na fase 1, as locações que ele criou e estão abertas, as que devolvem hoje, as parcelas atrasadas dessas locações e o atalho Nova locação; o funil, a meta e as comissões de `Vendedor` entram com vendas (fase 2).
  - **Vistoriador:** `Vistoriador`, com a agenda do dia (`VIS-05`).
  - **Financeiro** (`Financeiro`, todas as filiais): entra hoje, em atraso, caixas do dia por filial e "Para hoje" (reembolsos a fazer e despesas a pagar vencendo; o financeiro não aprova pedidos, conforme a tabela de perfis); saldo em contas, fluxo previsto e conciliação entram na fase 2.
  
  O início e as telas próprias do perfil usam o menu do perfil, e as demais telas usam o menu completo do perfil, sem os itens sem permissão (`USR-05`). Cada bloco que depende de um módulo que ainda não existe vem vazio, e não com número de exemplo. Um número aparece assim que a fonte dele existe, mesmo antes da tela do módulo: a receita da semana do gerente e a do administrador saem das contas a receber pagas (`FIN-15`), que nascem com a locação, e por isso aparecem antes do módulo financeiro completo. No início do financeiro, enquanto o caixa e as despesas não existem, "caixas do dia" fica vazio e "Para hoje" traz só os reembolsos a fazer; entra hoje e em atraso já aparecem.
- `USR-09` O que cada perfil vê nas fichas de locação, de cliente e de veículo, além da tabela de perfis. Rota que o perfil não pode abrir mostra "Seu perfil não tem acesso", e a API responde 403; ação sem permissão não aparece (`USR-05`), e a API recusa.
  - **Financeiro, ficha da locação:** vê a ficha inteira, só para leitura: cliente, veículo, período, parcelas, pagamentos, caução, contrato e histórico. Das ações, só as do dinheiro que a tabela de perfis dá a ele: receber pagamento e marcar reembolso como feito (`DEV-02`). Não faz vistoria, devolução, renovação, troca, cancelamento nem pedido de encerramento antecipado.
  - **Financeiro, ficha do cliente:** vê nome, situação (com o motivo do bloqueio), CPF ou CNPJ mascarado, celular e e-mail, as locações do cliente (abrindo a ficha da locação como acima) e o financeiro do cliente: total pago, valor em aberto, parcelas atrasadas com os dias de atraso e os pagamentos feitos. A ação é Cobrar (`CLI-07`). Não vê documentos e fotos, endereço nem a análise do cadastro (`CLI-04`); não edita, não bloqueia, não desbloqueia e não inativa.
  - **Vistoriador:** não abre a lista nem a ficha do cliente. Na vistoria, vê do cliente só o que a vistoria usa: nome, celular e se a retirada está liberada (cadastro completo, `CLI-03`; CNH na categoria e na validade, `CLI-02`), vindos com a própria vistoria. Nenhum valor em dinheiro aparece para ele.
  - **Administrador, gerente e vendedor:** ficha inteira, com as ações da tabela de perfis.
  - **Ficha do veículo:** "Rendeu no ano" e "Custo de manutenção" (`VEI-05`) só para administrador, gerente e financeiro. Para o vendedor e o vistoriador, a API não manda os dois números (o bloco vem ausente, e não zerado) e a ficha não mostra os dois cartões, sem deixar espaço vazio. O valor e a data de compra são só de administrador e gerente. O resto da ficha (situação, ocupação, km, documentos, preços de tabela) não muda. Vendedor e financeiro abrem a Frota e a ficha só para leitura: nenhuma ação de cadastro, documento, km, status ou transferência aparece para eles.

## Meu perfil (`USR-10` a `USR-17`)

Pedido do dono de 08 dez 2026 (T-538), antes da leva 3. Telas: `Perfil-Desktop` (abre pelo perfil no pé do menu), `Perfil-Mobile` (abre pelo cartão no topo de Mais) e `Componente-Perfil` (o perfil no pé do menu), da referência do dono (#858). A tela segue a referência; onde ela e a regra discordam, vale a regra, e o texto que muda está em `docs/qa/criterios/T-538.md`. Vale no sistema da locadora; o painel da plataforma não tem Meu perfil nesta tarefa.

| O que muda em Meu perfil | Quem muda | Como |
| --- | --- | --- |
| Foto, nome, primeiro nome ou apelido, celular, tema, avisos | a própria pessoa, em qualquer perfil | salva na hora (tema e avisos) ou em "Salvar alterações" (dados pessoais) |
| E-mail de acesso | a própria pessoa | com a senha atual e o código das 2 etapas, se ela usa, e confirmação no e-mail novo (`USR-12`) |
| Senha | a própria pessoa | com a senha atual (`USR-13`); ou "Esqueci a senha" |
| 2 etapas | a própria pessoa | liga sempre; desliga só quem não é obrigado (`USR-02`, `USR-13`) |
| Aparelhos conectados | a própria pessoa | desconecta um ou todos os outros (`USR-14`) |
| Perfil de acesso e filiais | só o administrador, em Usuários | em Meu perfil são só leitura (`USR-11`) |

Ninguém muda o Meu perfil de outra pessoa: a API de Meu perfil só age sobre quem está logado. O suporte Giro (`PLT-07`) não abre Meu perfil, nem com "ver e editar": a rota mostra "Seu perfil não tem acesso" e a API responde 403.

- `USR-10` **Perfil no pé do menu.** Em todas as telas do sistema da locadora, para todos os perfis, o pé da barra lateral mostra quem está logado: avatar de 40 px, nome e, embaixo, o perfil de acesso. Tocar no nome abre Meu perfil; o ícone ao lado ("Sair da conta") encerra só esta sessão, sem confirmação, e volta ao login. Em Meu perfil, o bloco fica marcado como página atual. Nome longo corta com reticências, e o nome inteiro fica no rótulo de acessibilidade ("Meu perfil: {nome}"). No celular, o mesmo cartão fica no topo de Mais. Trocar de filial continua no seletor do topo.
  - **Linha de baixo:** o perfil e as filiais da pessoa, separados por " · ": uma filial, o nome dela ("Gerente · Filial Centro"); mais de uma, a quantidade ("Vendedor · 2 filiais"); o financeiro, "todas as filiais" (`USR-07`). O administrador mostra só o perfil, porque sempre vê todas, como na referência. O nome do perfil sai na forma de tratamento da pessoa (`USR-11`): "Administradora", "Vendedora · Filial Centro".
  - **Avatar:** a foto, quando houver (`USR-15`); sem foto, as iniciais na cor da marca da locadora (`--brand`, texto em `--on-brand`): a primeira letra da primeira palavra do nome e a da última, em maiúsculas ("Mariana Costa", MC; "Lúcia Fernanda de Freitas", LF). Nome de uma palavra só: uma letra.
  - **Modo suporte:** o pé mostra "Suporte Giro" e a permissão ("só ver" ou "ver e editar"), sem abrir Meu perfil e sem o ícone de sair; o acesso termina pela faixa "Modo suporte" (`PLT-07`).
- `USR-11` **Cabeçalho e dados pessoais.** O cabeçalho mostra o avatar grande (88 px), o nome, o perfil, as filiais (no celular, sem as filiais) e "2FA ativa" quando a pessoa usa as 2 etapas, com "Trocar foto" (`USR-15`).
  - **Nome:** obrigatório, até 120 caracteres, sem espaço nas pontas ("Informe o nome."). É o nome do menu, das listas e da auditoria.
  - **Forma de tratamento** (campo novo, opcional; decisão do dono de 08 dez 2026, T-538 · 2, opção B): a própria pessoa escolhe "feminino" ou "masculino", ou deixa sem escolha. O sistema nunca deduz pelo nome, e ninguém muda pela pessoa, nem o administrador. A forma muda:
    - o nome do perfil no pé do menu, no cartão de Mais, no cabeçalho e no campo Perfil de acesso: feminino "Administradora", "Gerente", "Vendedora", "Vistoriadora", "Financeiro"; masculino e sem escolha, o nome do perfil no cadastro ("Administrador", "Gerente", "Vendedor", "Vistoriador", "Financeiro");
    - o rótulo do apelido: feminino "Como prefere ser chamada"; masculino "Como prefere ser chamado"; sem escolha "Primeiro nome ou apelido".

    Em Usuários, nas listas e na auditoria, o perfil continua com o nome do cadastro. A escolha é dado pessoal da própria pessoa e não aparece para mais ninguém fora desses textos. O Design System põe o campo em Dados pessoais, perto do apelido, com as duas opções escritas na forma do perfil da pessoa ("Administradora" ou "Administrador").
  - **Como prefere ser chamada** (apelido, campo novo, opcional, até 30 caracteres; rótulo pela forma de tratamento): aparece no "Bom dia" do início (`USR-08`), com "Bom dia", "Boa tarde" ou "Boa noite" pela hora da filial, como hoje. Vazio, vale a primeira palavra do nome.
  - **E-mail de acesso:** muda pela `USR-12`, nunca direto no salvar.
  - **Celular:** opcional, com DDD, 10 ou 11 dígitos ("Informe o celular com DDD."), como hoje. É dado de contato da pessoa com a empresa. Na fase 1 não recebe código nem aviso por WhatsApp (ADR 0034; as 2 etapas são por aplicativo autenticador), e a dica da tela é "Para a equipe falar com você." (decisão do dono de 08 dez 2026, T-538 · 1, opção A).
  - **Perfil de acesso e Filiais:** só leitura, com fundo afundado. Embaixo do perfil, para o administrador, "Muda em Usuários", com o link; para os outros perfis, "Quem muda é o administrador.", sem link (`USR-05`). Filiais: "Todas ({n})" para administrador e financeiro, com n as filiais ativas; para os outros, os nomes das filiais da pessoa, separados por vírgula.
  - **Salvar alterações** grava nome, forma de tratamento, apelido e celular de uma vez e grava `usuario.editar_meus_dados` (os campos que mudaram, sem o valor, `AUD-01`). "Cancelar" descarta e volta ao início. Sem nada mudado, "Salvar alterações" fica travado.
- `USR-12` **Trocar o e-mail de acesso.** O e-mail é o login e a porta do "Esqueci a senha", então a troca é confirmada no e-mail novo:
  1. A pessoa digita o e-mail novo e a senha atual; quem usa as 2 etapas confirma também o código (ADR 0032).
  2. O e-mail não pode ser de outra pessoa da mesma empresa, inclusive desativada ou com convite pendente ("Este e-mail já é usado por outra pessoa desta empresa."). A mesma pessoa pode ter o mesmo e-mail em outra locadora, porque cada empresa tem os seus usuários (ADR 0008).
  3. O sistema manda ao e-mail novo um link válido por 1 hora, que abre a página pública de confirmação, sem precisar estar logado; e avisa o e-mail antigo que uma troca foi pedida. A tela diz "Enviamos um link para {e-mail novo}. O e-mail só muda quando você confirmar." Até confirmar, o login continua com o e-mail antigo.
  O aviso ao e-mail antigo diz "Se não foi você, troque sua senha: isso cancela a troca."
  4. Ao confirmar, o e-mail muda, todas as sessões da pessoa, menos a que fez o pedido, são encerradas, e o e-mail antigo recebe "Seu e-mail de acesso mudou". A checagem do item 2 roda de novo na confirmação.
  5. Pedido novo cancela o anterior. O pedido também é cancelado quando:
     - a pessoa troca ou redefine a senha;
     - a pessoa é desativada (`USR-04`);
     - as 2 etapas são desligadas, ou o aparelho delas é trocado;
     - a sessão que fez o pedido é encerrada, por qualquer motivo.
     No máximo 3 pedidos por hora. Link vencido, usado ou substituído mostra "Este link venceu. Peça a troca de novo em Meu perfil."
  6. A troca grava `usuario.trocar_email` (categoria segurança), sem os endereços. O e-mail do responsável pela assinatura (`PLT-02`) não muda junto.
- `USR-13` **Segurança: senha e 2 etapas.**
  - **Senha:** "Trocar senha" pede a senha atual e a nova, com as mesmas exigências do convite, e encerra as outras sessões (`usuario.trocar_senha`, que já existe). A linha mostra "trocada há {tempo} · {dd mmm}" no computador e "trocada em {dd mmm}" no celular; o tempo é "hoje", "ontem", "há {n} dias" até 30 dias, "há {n} meses" (meses completos) e "há {n} anos". A data é a última troca ou redefinição; para quem nunca trocou, a criação da senha no aceite do convite; sem nenhuma das duas, a linha fica sem data.
  - **2 etapas:** "Verificação em duas etapas", "aplicativo autenticador", com "Ativa" ou "Desligada". Para administrador e financeiro, ou quando o administrador tornou obrigatório para todos, a linha diz "obrigatória para administradores" (administrador), "obrigatória para o financeiro" (financeiro) ou "obrigatória na empresa" (quando o administrador tornou obrigatório para todos), e não há como desligar. "Gerenciar" abre a tela das 2 etapas: ligar, desligar (quando pode), trocar o aparelho e gerar novos códigos de recuperação (`usuario.ativar_2fa`, `usuario.desativar_2fa`, `usuario.novos_codigos_recuperacao`).
  - **Trocar o aparelho das 2 etapas:** pede o código de agora, do aparelho antigo. O aparelho antigo continua valendo até a pessoa confirmar um código do novo. Ao confirmar, a pessoa recebe códigos de recuperação novos (os antigos deixam de valer) e as outras sessões dela são encerradas. Grava `usuario.trocar_autenticador`, "Trocou o aparelho das 2 etapas" (segurança).
- `USR-14` **Aparelhos conectados.** As sessões ativas da pessoa (ADR 0014), da mais recente para a mais antiga.
  - Cada uma mostra "{navegador} no {sistema}" ("Chrome no Windows", "Safari no iPhone"), vindo do aparelho que entrou; sem reconhecer, "Navegador desconhecido". Embaixo, a cidade aproximada ("Fortaleza, CE"), por uma base local de IP no servidor, calculada uma vez na entrada, sem mandar o IP a terceiros (decisão do dono de 08 dez 2026, T-538 · 4, opção A; ADR 0048) e o último uso: "agora" (menos de 5 minutos), "hoje, 09:12", "ontem, 21:14" ou "07 out, 21:14". Sem cidade, só o último uso. Nada de IP na tela. A cidade das sessões entra no aviso de privacidade dos funcionários da locadora.
  - A sessão deste aparelho vem primeiro, com "Este aparelho" (no celular, "Este iPhone", "Este Android" ou "Este computador"), sem "Desconectar": para sair dela, "Sair da conta".
  - "Desconectar" encerra aquela sessão na hora, sem confirmação. "Sair de todos os outros aparelhos" encerra todas menos esta, sem confirmação, e só aparece quando há outra sessão. As duas gravam evento de segurança.
- `USR-15` **Foto.** "Trocar foto" aceita JPG, PNG ou WebP de até 5 MB, conferidos pelo conteúdo do arquivo ("Envie uma foto JPG, PNG ou WebP de até 5 MB."). O sistema recorta o quadrado do centro, reduz para 256 px e grava sem os dados do arquivo (local, aparelho, data). Uma foto por pessoa: trocar apaga a anterior, e "Remover foto" volta às iniciais. A foto fica em armazenamento privado, com link temporário a cada visualização (como a `AUD-05`), e aparece só dentro do sistema da empresa: no pé do menu, em Meu perfil, em Usuários e na equipe da filial do início do gerente. Nunca vai para o cliente final, contratos ou e-mails. Trocar e remover gravam `usuario.trocar_foto` e `usuario.remover_foto` (segurança), sem a imagem.
- `USR-16` **Aparência.** Claro, Escuro ou Do sistema (no celular, "Sistema"). Vale só para a pessoa, em todos os aparelhos dela, e muda na hora, sem "Salvar". Padrão: Claro. As cores da marca vêm de Empresa e marca; no escuro, as mesmas cores da marca, com o contraste do design system (`--on-brand` calculado). Telas públicas (login, contrato para assinar, vitrine) não seguem o tema da pessoa. Texto: "Vale só para você. As cores da marca vêm de Empresa e marca." (o link só para o administrador; para os outros, sem link).
- `USR-17` **Avisos para mim e atividade recente.**
  - **Avisos para mim:** uma chave por aviso, por pessoa, que liga e desliga o aviso no sino do sistema (computador e celular) e o e-mail que o acompanha. Muda na hora. Cada perfil vê só as chaves dos avisos que ele pode receber (tabela abaixo); aviso urgente (tarefa urgente da `AUT-06`) chega sempre, e os avisos fora destes cinco seguem sempre ligados. Padrão: as quatro primeiras ligadas e o resumo do dia desligado. O sino entra junto, na T-538 (decisão do dono de 08 dez 2026, T-538 · 3, opção B; `AUT-22`); "no celular" é o sino da versão celular do próprio sistema, e o push fica para uma ADR própria.

    | Aviso | Texto da linha | Quem recebe | Quando |
    | --- | --- | --- | --- |
    | Parcela atrasada | quando um cliente passa do vencimento | administrador, financeiro, gerente da filial da conta | uma vez por parcela, às 09:00 do dia seguinte ao vencimento (`AUT-21`) |
    | Aprovação pedida | desconto, cancelamento ou estorno | quem pode aprovar o pedido (`APR`, `USR-03`), menos quem pediu (`APR-09`) | quando o pedido é feito, inclusive despesa acima de R$ 500 |
    | Manutenção chegando | óleo e revisão pelos km | administrador e gerente da filial do veículo | quando a preventiva entra no alerta (`MAN-03`, `AUT-07`), uma vez por preventiva. Enquanto o módulo de manutenção não tiver as preventivas, este aviso não existe e a chave não aparece |
    | Documento vencendo | CRLV, seguro e IPVA | administrador e gerente da filial do veículo | 30 dias antes (`AUT-06`) |
    | Resumo do dia por e-mail | todo dia às 19h | administrador, gerente e financeiro | 19:00 (`AUT-20`); conteúdo na `AUT-20` |

  - **Atividade recente:** os 3 eventos de auditoria mais recentes em que a própria pessoa fez a ação (eventos do Sistema e do suporte não contam), com a data à esquerda ("Hoje, 09:12", "Ontem, 18:10" ou "06 out") e a frase curta à direita: verbo no passado, minúsculo, sem o nome da pessoa ("entrou pelo Chrome", "convidou João Silva", "aprovou desconto da LOC-2856"). A API monta a frase. O evento sem frase curta própria usa uma frase genérica pela categoria, e nunca o resumo da auditoria, que pode trazer valores em R$: "fez uma alteração no financeiro", "fez uma alteração na operação", "mudou as configurações" ou "fez uma ação de segurança". Valem as mesmas omissões da auditoria (`AUD-04`, nada de CPF ou CNH). "Ver tudo na auditoria" só aparece para o administrador; para os outros perfis, o bloco fica sem o link. Sem nenhum evento: "Nada por aqui ainda."
