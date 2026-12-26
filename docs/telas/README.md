# Telas de referência

Todas as telas desenhadas no canvas, em HTML estático. Abra qualquer arquivo de `html/` direto no navegador: os estilos vêm de `../design-system/`. Os links entre telas funcionam.

**Como usar:** a tela é a referência visual e de conteúdo, não o código final. O frontend recria cada uma com os componentes do design system (`frontend/src/design-system`). Textos, rótulos, ordem dos campos, estados e números de exemplo devem ser seguidos; quando a tela e `docs/regras-de-negocio.md` divergirem, vale a regra e a divergência vira item em `tarefas/backlog.md`.

Cada tela tem versão `-Desktop` e `-Mobile` (exceto `Main`, que é a visão geral do administrador no desktop).

Canvas original: https://claude.ai/artifact/5BZCQjBRVfmKwvoDEjEFnb

**Do canvas para cá:** vale a tela deste repositório. Tela nova ou ajustada no canvas só vale depois da tarefa de importação, que carimba a origem no topo do HTML. O fluxo e o quanto a página do app precisa seguir a tela estão em [`docs/agentes/telas-do-canvas.md`](../agentes/telas-do-canvas.md).

**Último ajuste no repositório:** 26/12/2026, T-545 (preço final digitado na venda. `Venda`, desktop e celular: na seção "Pagamento", "Desconto (%)" e "Preço final" lado a lado e ligados, vale o último digitado; o percentual aparece arredondado para cima; estados novos: à vista acima do limite, o limite de 5% (4,81%, 5,00% e 5,01%), preço final acima do preço de tabela com o aviso "O preço de tabela passa a R$ 23.000,00, e o valor de venda do veículo também.", entrada + parcelas e locação com compra com o preço digitado, pedido e recusa, aprovação do gerente e recusas da API. `Aprovacoes`, desktop e celular: o pedido mostra o preço final e o percentual. `Proposta-Documento`: "Desconto de 8,00% (R$ 1.832,00)").

**Ajuste anterior:** 22/12/2026, T-544 ("Entrada + parcelas" da venda normal igual às condições da locação com compra. `Venda`, desktop e celular: seção "Pagamento" com periodicidade (diária, semanal, quinzenal, mensal), número de parcelas, entrada que pode ser zero, juros ao mês começando em 0,00%, modo calcular ou digitar a parcela, resumo com financiado, parcelas, juros, total a prazo e juros no prazo; estados novos: a parcela nas quatro periodicidades, semanal com juros (12,68% ao ano), sem entrada com a parcela digitada e a confirmação dos juros acima de 1%, recusas da API, lucro e margem só para quem vê o custo e o resumo do pagamento da proposta enviada; sem adicional e sem caução. `Vendas` e `Vendedor`: "entrada + 12× mensais de R$ 1.339,00". `Proposta-Documento`, nova: o PDF da proposta com os juros ao mês e ao ano, o total a prazo e o preço à vista (CDC art. 52). Nenhuma tela mostrava a configuração dos juros da venda parcelada, então nada saiu [VEN-03, VEN-04, VEN-15, VEN-30, FIN-19]).
**Ajuste antes desse:** 17/12/2026, T-543 (acaba o "Colocar à venda" e o estado `a_venda`; a locação com intenção de compra passa de Planos e preços para a proposta da venda. `Veiculo` e `Veiculo-Precos`, desktop e celular, e `Veiculo-Componente-PrecosDaMoto`: sem "Colocar à venda", "Voltar para a frota", "À venda desde", dias parado e a "Locação com compra"; valor de venda opcional com o aviso "Este veículo não tem valor de venda. Informe o preço de tabela na proposta."; referência FIPE só de leitura, com o mês ("Referência FIPE · outubro de 2026"), "informada à mão" para a digitada antes, e os textos da referência antiga, ainda não trazida e sem versão. `Venda`, desktop e celular: preço de tabela digitado na venda (grava o valor de venda do veículo; travado depois, com "Preço de tabela digitado por Bruna Alves"), a modalidade "Locação com intenção de compra" com as condições da proposta (periodicidade, parcelas, entrada, juros, modo da parcela, adicional, caução, a parcela nas 4 periodicidades, juros acima de 1% e parcela que não cobre o preço final), os passos "Negócio", "Documentos" e "Locação" com "Gerar locação", a locação gerada e as recusas; `Aprovacoes` (desktop) com o pedido de desconto de preço digitado. `Locacao`, desktop e celular: só o tipo Comum, e `Locacao-Compra` virou a tela do rascunho antigo, com o aviso "A locação com intenção de compra agora começa em Vendas. Mude para Comum ou descarte este rascunho." `Frota`, `Gerente`, `Main`, `Dashboard-Mobile` e `Admin-Marca`: sem o chip "À venda", a coluna "Em estoque", os dias e o aviso de parado, o "Estoque à venda" (capital imobilizado), "Parados à venda" e o limite de dias em estoque; fica o ticket médio; o que estava "À venda" aparece como "Indisponível". `Vendas`: sem "Veículos à venda". `Vitrine`: "Entram aqui os veículos livres com valor de venda." [VEN-01, VEN-20, VEN-29, VEN-30, VEI-13, VEI-15, VEI-16, VEI-18 a VEI-23, LOC-16, LOC-18]). **Ajuste anterior:** 16/12/2026, T-542 (IMP-11: "Excluir" em toda linha do Conferir ainda não importada e diálogo "Excluir a linha 19 da importação?", regra no PR #918). **Ajuste anterior:** 15/12/2026, T-542 (IMP-11, qualquer célula do Conferir se edita; texto novo "Edite qualquer célula direto na tabela. A linha é conferida de novo quando você para de digitar." em `Importar-Veiculos`, `Importar-Clientes`, `Onboarding-Importar` e `Onboarding-Importar-Clientes`, desktop e celular).
**Última importação do canvas:** 14/12/2026, T-542 (importação de veículos e de clientes: `Importar-Veiculos`, `Importar-Clientes` e `Onboarding-Importar-Clientes`, novas, desktop e celular; `Onboarding-Importar` virou a aba Veículos do passo de importar dados, com as abas Veículos e Clientes; `Frota` e `Clientes` com o botão "Importar veículos" e "Importar clientes"; `Veiculo-Novo` com "Importar planilha" levando para `Importar-Veiculos`; modelos de planilha em `html/exports/modelo-veiculos.csv` e `modelo-clientes.csv`. Decisões do dono de 14/12/2026 (`IMP-08` a `IMP-16`): sem coluna nem resumo de modelo de preço (todo veículo importado entra "sem preço"), filial escolhida na tela e uma por planilha ("Filial dos veículos", ou "Os veículos entram na Filial Centro." com uma filial só), "Veículo de cada modelo", botões de importar só para o administrador, sem a frase do aviso de privacidade e coluna desconhecida de clientes em Observações; resumos do cliente importado como cadastro incompleto e CNH vencida com aviso. As telas já existentes só ganharam o que é da importação, sem trocar pela versão do canvas, que está mais antiga que os ajustes do repositório [IMP-02, IMP-08]). Antes, 08/12/2026, T-538 (`Perfil-Desktop`, `Perfil-Mobile` e `Componente-Perfil`, da referência do dono: Meu perfil, que substitui a de T-461 inteira, e o perfil na barra lateral). Antes, 28/10/2026, T-409 (só as telas `Plat-*`; as telas da locadora do canvas eram mais antigas que as daqui). Telas sem carimbo são anteriores ao fluxo.
**Ajuste anterior:** 10/12/2026, T-539 (Meu perfil e sino no painel da plataforma, `PLT-22` e `PLT-23`: `Plat-Meu-perfil` e `Plat-Sino`, novas, feitas a partir de `Perfil-Desktop`, `Perfil-Mobile` e `Componente-Sino`, com a marca Giro).
**Ajuste anterior:** 08/12/2026, T-537 (excluir a filial nunca usada: `Filial`, desktop e celular, com "Excluir filial" na filial inativa, a janela de confirmação pelo nome e as recusas; `Filiais` com a filial inativa na lista e o aviso "Filial Messejana excluída." [FIL-07]).
**Ajuste anterior:** 08/12/2026, T-525, rodada de planos e preços (`docs/api/plataforma.md`, "Planos", `docs/qa/criterios/T-525.md`, CA-525-28 a 35. `Plat-Planos`, `Plat-Plano-Novo` e `Plat-Plano-Editar`, desktop e celular, com o menu novo do painel (sem "Suporte", `PLT-07`) e o seed de 07 out: Essencial "2 empresas" R$ 130,00 30/1/3, Profissional "3 empresas" R$ 160,00 150/3/10 com o selo "Mais escolhido" (no lugar de "Mais vendido"), Completo "Nenhuma empresa" R$ 899,00 sem limite e "Fora da venda", "O que inclui" com os textos da `PLT-11`, "3 planos · 5 empresas" no celular, bloco "Regras" sem o reajuste com aviso de 30 dias. Editar: nome travado com "O nome não muda com empresas no plano.", "Meses cobrados no anual" no lugar do "Preço anual", a frase das travas acima de Limites, "Sem limite" em cada limite, 11 módulos com os nomes da API (os 3 primeiros fixos, "Todo plano tem."), seção "Textos da página de compra", "Mostrar na página de compra", selo "Mais escolhido" e a frase do preço da API. Novo: "Começar de" com "Em branco" e "Cópia do {plano}", "Ex.: Frota grande", "Criar plano". Painel "Estados desta tela" com erros, recusas e 2 etapas. Os adicionais seguem parados [PLT-03, PLT-05, PLT-09, PLT-11, PLT-12, PLT-21]). Antes, 07/12/2026, T-525, L2-DS (leva 2 do painel da plataforma, `docs/api/plataforma.md`. Menu lateral novo, sem "Suporte" (`PLT-07`), em `Plat-Empresa-Nova`, `Plat-Mudar-Plano`, `Plat-Estender-Teste`, `Plat-Suspender`, `Plat-Cobranca`, `Plat-Fatura`, `Plat-Cobrar`, `Plat-Cobrar-Lote` e `Plat-Cancelamentos`; no celular, a barra sem "Suporte" em `Plat-Estender-Teste`, `Plat-Suspender`, `Plat-Empresa-Acoes`, `Plat-Cobranca`, `Plat-Cobrar` e `Plat-Cancelamentos`. Telas sobre o detalhe ou a lista da empresa, com o fundo da leva 1 (sem "Chamados" nem "Últimas atividades"; "Auditoria" só com "Ver auditoria", P6). `Plat-Empresa-Nova`, desktop e celular: "Razão social", cidade e UF separadas, "Celular" e a caixa "Aceita mensagens pelo WhatsApp", ciclo mensal ou anual, sem o Completo (`PLT-11`) e sem a chave "Começar com teste grátis", só a linha "Teste grátis de 14 dias, sem cartão. A 1ª fatura vence no dia seguinte ao fim do teste." [PLT-01, PLT-11, PLT-16]. `Plat-Mudar-Plano`: motivo em texto obrigatório ("Por que a mudança. Fica na auditoria."), ciclo Mensal e Anual, sem o Completo, sem "Avisar a administradora" (o e-mail vai sempre) e a regra de quando cada mudança vale [PLT-04, PLT-11]. `Plat-Estender-Teste`: e-mail aos administradores com o novo fim e a 1ª fatura, detalhe só na auditoria, e o campo "Detalhe" também no celular [PLT-18, P8]. `Plat-Suspender`: só os motivos que o estado permite (Moto Rápida em teste: "Uso indevido"), sem "Pedido do cliente" e sem a caixa de WhatsApp, e o texto de quando a empresa volta (pagando, por inadimplência; por "Reativar", por uso indevido) [PLT-17, P8, P10]. `Plat-Empresa-Acoes-Mobile`: sem "Chamados da empresa". `Plat-Cobranca` desktop e celular, com o seed de 07 out: recebido R$ 0,00 e "0 de 4 faturas", em aberto 3, atrasadas 1, cartão recusado 0; abas Todas 4, Atrasadas 1, Em aberto 3, Pagas 0; Roda Vida FAT-0003 "6 dias atrasada", Estrada Fácil FAT-0001, Vento Sul FAT-0001 e Moto Rápida FAT-0001; vencem no mês e as atrasadas de qualquer mês (P14); sem "Exportar" e sem "Editar régua" (a régua é só leitura) [PLT-14, PLT-02]. `Plat-Fatura`: a FAT-0002 da Pedalada, "Plano Essencial · 17 set a 16 out", paga em 17 set pelo boleto, sem "Desconto", sem "Taxa do Asaas" e sem o recibo enviado, que só entra com evento; o fundo continua a lista de outubro, e a FAT-0002 é de setembro [PLT-14]. `Plat-Cobrar` e `Plat-Cobrar-Lote`: a FAT-0003 da Roda Vida, com e-mail do administrador, WhatsApp "Não vai: sem o aceite de mensagens pelo WhatsApp.", mensagem fixa só para ler, sem as caixas de canal, sem "Incluir link" e sem "sem multa"; o lote com 1 fatura atrasada [PLT-19, P7]. `Plat-Cancelamentos`: estado vazio do seed (0,00%, "0 de 2 pagantes", R$ 0,00, "Nenhuma empresa com cancelamento marcado.", "Nenhum cancelamento nos últimos 12 meses."), sem "Ficaram após a oferta", "Oferta", "Média de 12 meses", "Ligar" e "Exportar", motivos pelos rótulos da `PLT-06`, e painel "Estados desta tela" [PLT-06, PLT-10, P12]). Antes, 06/12/2026, T-503 (tela nova da página pública da proposta, `Proposta` desktop e celular, `/proposta#<token>`, no molde do recibo: marca da empresa, título "Proposta VEN-0177", "Olá, Diego. Aqui está a proposta para o veículo Honda CB 300F.", "Esta proposta vale até 14 out." (some sem validade), "Baixar proposta", nota do PDF e rodapé "Tecnologia Giro"; "Link vencido" (aviso âmbar) e "Link não encontrado" (aviso neutro) com os textos da regra; painel "Estados desta tela" com válida, sem validade, vencida e não encontrada [VEN-19, VEN-15]). Antes, 03/12/2026, T-523 (locação com intenção de compra como venda e a chave em Configurações, `VEN-29` e `LOC-18`. `Venda`, desktop e celular: seção "Modalidade" no topo do passo 1, estado sem a seção e o detalhe da venda da locação com compra (etiqueta, "Ver locação", quitada, cancelada e ação recusada). `Vendas`: etiqueta "Venda" ou "Locação com compra" em toda venda, no lugar de "Origem: Quitação de locação", e o caso da VEN-0179 (Vendidas em outubro R$ 47.100,00). `Locacao-Detalhe-Compra` e `-Quitada`: "Venda VEN-x" com a etiqueta na ficha. `Config`: cartão "Regras de negócio". Tela nova `Admin-RegrasNegocio`. Depois das respostas do produto (#754): "Ver locação" e "entrada + 104× semanais" na linha da VEN-0179, as seis linhas do detalhe e a situação cancelada, a ajuda das opções da "Modalidade", e o subtítulo, os avisos e o 403 de `Admin-RegrasNegocio`.)
**Ajuste anterior:** 06/12/2026, T-525, L1-DS (leva 1 do painel da plataforma, `docs/api/plataforma.md`. Menu lateral novo da T-409, sem o item "Suporte" (`PLT-07`), em `Plataforma`, `Plat-Empresas`, `Plat-Empresa-Detalhe` e `Plat-Auditoria`; no celular, a barra de `Plataforma`, `Plat-Empresas` e `Plat-Empresa-Detalhe` sem "Suporte" e com "Financeiro". `Plataforma`, desktop e celular: números do caso da `PLT-10` e do caso "Visão geral da plataforma em 07 out" (R$ 290,00, 2 pagantes, 3 em teste e 1 com a 1ª locação, 1 inadimplente, 0 cancelamentos, 0,00%; funil 3 → 1 → 1 → 1 → 1; "Precisam de você" 2, 1 e 1; lista com as 5 empresas do seed; menu só com "Empresas 5"; `Plat-Empresas` com os mesmos números), sem o cartão "Chamados de suporte", linhas da lista só com "Abrir" (saem "Oferecer upgrade", "Ligar" e "Cobrar") e cartões que levam à lista de empresas. `Plat-Empresas`: sem "Exportar" e "Saindo" com "cancelamento marcado". `Plat-Empresa-Detalhe`: sem o cartão "Chamados", "Últimas atividades" no lugar de um bloco "Auditoria" só com "Ver auditoria" (ponto P6), painel "Estados desta tela" com o suporte bloqueado. `Plat-Suporte-Acesso`, desktop e celular: "Motivo" em texto, com a dica "Se houver, o número do chamado.", sem as opções prontas e sem "Detalhe", e o aviso aos administradores da empresa. `Plat-Auditoria`: sem "Exportar CSV", sem "todos com chamado" e sem o filtro "Pessoa" (também em `Plat-Auditoria-Filtros-Mobile`). `Plat-Login`, `Plat-Login-Recuperar`: sem "148 empresas, 23 em implantação, 5 chamados abertos"; "Não tem os códigos? Fale com o Dono da plataforma." [PLT-07, PLT-08, PLT-09, PLT-10]). Antes, 03/12/2026, T-483 (decisões do dono sobre os pontos da conferência. `Venda`, desktop e celular: "Trocar vendedor" abaixo da linha "Vendedor", só para o gerente e o administrador na venda em andamento; a janela com a frase da comissão, a lista de vendedor, gerente e administrador ativos da filial, "Vendedor trocado para Carlos Lima.", as recusas da `VEN-28`, a venda do site sem vendedor só com "Assumir", o modo suporte e o vendedor sem nada da troca. `Site-Selecao`: contagem "Moto Rápida · 2 motos", "Venha ver de perto" e sem o formulário. `Site-Vitrine`, `Site-Veiculo` e `Site-Selecao`: telefone da filial, (85) 3212-3344, no bloco e no aviso [VEN-25, VEN-27, VEN-28]). Antes, 03/12/2026, T-483 (`Venda`, desktop e celular: "Apagar dados do interessado", só para o administrador na venda sem cadastro com celular, a janela com as vendas afetadas, "Motivo" com "Informe o motivo.", "Apagar dados" e "Cancelar", o feito, o 409 e a recusa do modo suporte, a venda depois com "Interessado anonimizado" e sem celular, e a venda do site sem vendedor sem "Marcar como perdida" para o vendedor, com a recusa "Assuma a venda antes de marcar como perdida." [VEN-28, AUD-06]). Antes, 01/12/2026, T-483 (`Vendas` e `Venda`, desktop e celular: origem "Site" com "Contato pelo site em 07 out, 10:15", "Nome no site" quando diferente do cadastro e botão "Assumir" na venda do site sem vendedor, com os estados sem vendedor, já assumida e "Esta venda já foi assumida por Bruna Alves." [VEN-28]). Antes, 01/12/2026, T-483 (site público da vitrine, `Site-Vitrine`, `Site-Veiculo`, `Site-Selecao` e `Site-NaoEncontrada`, desktop e celular, levados da prancheta "Site de vendas · desktop" do canvas "Mostruário de vendas" com a marca da empresa e o rodapé "Tecnologia Giro": destaque, lista com filtro Todos/Motos/Carros, cartões, página do veículo com galeria, seleção de vários, formulário com a caixa de autorização e o aviso, e os estados enviado/repetido, recusas, veículo que saiu, limite e vitrine sem veículos; valem as regras e não o canvas: sem formas de pagamento, sem "Baixou o preço", só o final da placa [VEN-24, VEN-25, VEN-26, VEN-27]). Antes, 01/12/2026, T-418 (revisão do design system: a tela "Veículos à venda" passou a se chamar "Vitrine", rota `(empresa)/vendas/vitrine`, arquivos `Vitrine-Desktop` e `Vitrine-Mobile`, item "Vitrine" no menu logo depois de "Vendas" nas telas `Vendas` e `Vendedor`; o site público continua em `/vitrine`, T-483). Antes, 30/11/2026, T-418 (tela nova `Veiculos-A-Venda` desktop e celular, levada do canvas "Mostruário de vendas": mostruário com "Mostrar ao cliente", "Enviar link", "PDF" e escolher vários; faixa do site, "Configurar vitrine", "No site" e "Destacar" só para gerente e administrador com o plano Completo; estados do vendedor, sem o Completo, vitrine fora do ar, mostrar ao cliente, vários escolhidos, recusas e mostruário vazio; valem as regras e não o canvas: código próprio no endereço e `/vitrine/selecao/<código>`, "No site" só com foto de capa, filial pelo seletor, sem simulador, juros, garantia, troca nem cor própria; menus de `Vendas` e `Vendedor` ligados à tela [VEN-20, VEN-21, VEN-22, VEN-23]). Antes, 28/11/2026, T-522 (tipo de plano fora e "Veículo" no veículo: `Veiculo-Novo` e `Veiculo-Editar` desktop e celular com o campo "Veículo" e sem "Tipo de plano" nem a prévia "Preços da categoria"; `Veiculo` desktop com "Veículo" no lugar da categoria; `Onboarding-Importar` com "Veículo de cada modelo" (cada modelo começa em Moto, `IMP-08`), "Veículo desta linha" e o modelo que só aparece na correção, que entra como os outros, começando em Moto; `Onboarding-Precos` saiu e o assistente ficou com 7 passos (11 etapas, "Passo N de 7"); `Precos` virou `Extras`, só com os extras (saem os painéis Planos especiais, Planos de compra e Regras de cobrança, sem substituto; as regras de cobrança ficam em "Regras desta moto", na tela de preços de cada veículo, `VEI-14`), e o cartão de Configurações virou "Extras"; Nova movimentação já não pedia categoria [VEI-11, VEI-12, IMP-08, LOC-02, MOV-06]). Antes, 24/11/2026, T-508 (`Veiculo-Precos` desktop e celular: a seta de recolher e abrir também na "Locação com compra", igual à do aluguel, e o estado "Locação com compra recolhida" [VEI-12]). Antes, 24/11/2026, T-507 (`Veiculo-Precos` desktop e celular: botão Voltar, seta que recolhe o bloco de aluguel, liga e desliga do aluguel inteiro com o bloco desligado e os diálogos; `Veiculo-Componente-PrecosDaMoto`: estado com o aluguel desativado; `Frota` e `Veiculo` desktop e celular: selo "Aluguel desativado"; `Veiculo-Novo`, `Veiculo-Editar` e `Onboarding-Importar`: "Tipo de plano" no lugar de "Tipo de veículo" para a antiga categoria de preço). Antes, 23/11/2026, T-486 e T-487 (`Frota` desktop e celular: coluna e ordem "Em estoque", chip "À venda" no celular; `Veiculo` desktop e celular: estados "À venda desde 15 ago · 53 dias" com o destaque de parado; `Gerente` desktop e celular: blocos "Estoque à venda", "Parados à venda" e "Ticket médio do mês"; `Main` e `Dashboard-Mobile`: "Estoque à venda" e "Ticket médio do mês"; `Admin-Marca` desktop e celular: campo "Limite de dias em estoque"; todas com painel "Estados desta tela" [VEI-18, VEI-19, VEI-20, VEN-12]). Antes: 22/11/2026, T-505 (`Veiculo-Precos` desktop e celular: estados da moto sem valor de compra, com a marca "sem custo de compra", a margem neutra, a locação com compra sem lucro e margem, e a dica da revenda acima do pago [VEI-13, VEI-16]). Antes: 18/11/2026, T-503 (fluxo de venda, `Vendas`, `Venda` e `Vendedor`, desktop e celular: "Recibo" vira "Contrato", VEN-0170 "Pix à vista", sem "Financiamento" e sem a VEN-0176, troca marcada como fase 2, "Definir metas" e "Sem meta em outubro.", VEN-0177 com R$ 21.068,00, "Aguardando gerente", "há 1 h" e "faltam 24 dias" na `Vendedor`; painel "Estados desta tela" com interessado rápido, desconto recusado, proposta enviada e sem e-mail, resposta do cliente, perdida, etapa Assinatura e cancelar assinatura [VEN-02, VEN-06, VEN-09, VEN-13 a VEN-16, VEN-18]; componentes novos Escolha, Etapas e Valores). Antes: 18/11/2026, T-496 (ajustes pedidos pelo frontend: campo "Revenda estimada em 24 meses" em "Custo e venda" da `Veiculo-Precos` desktop e celular [VEI-13]; confirmações de ligar um plano e de ligar e desligar a locação com compra nas duas telas e na ficha [VEI-12]). Antes: 18/11/2026, T-496 (`Veiculo-Precos-Mobile` nova, com os mesmos estados da desktop, e o componente "Preços desta moto" ajustado para 390 px; antes, preços por veículo, `Veiculo-Precos-Desktop` e `Veiculo-Componente-PrecosDaMoto`: cabeçalho do repositório, `wl-toggle` e `wl-note` no lugar de `.tg` e `.note`, preço agendado e linha aberta do plano com formas aceitas, franquia e prazo mínimo, "Multa mínima da devolução antecipada" em "Regras desta moto", recebe pela moto pela parcela arredondada (R$ 17.768,96) [VEI-16], "Recebe pela moto" no cartão da ficha, e os estados do modal de custos, do liga e desliga confirmado, da tabela não preenchida na Frota e na ficha e da leitura sem edição [VEI-12, VEI-15]). Antes: 12/11/2026, T-420 (locação com intenção de compra: `Precos` com os planos de compra, `Locacao` com a escolha do tipo e `Locacao-Compra`, `Locacao-Detalhe-Compra` e `Locacao-Detalhe-Compra-Quitada` novas, `Vendas` com as transferências pendentes, toggle da `Onboarding-Contrato`, desktop e celular). Antes: 11/11/2026, T-434 (compra pública, `Compra-Planos`, `Compra-Checkout` e `Compra-Pronto`, desktop e celular: Planos sem o Completo, com o texto da fase 1 do Profissional e sem o "Entrar" [PLT-11, D-430-10]; Checkout com razão social, nome da empresa, cidade e UF editáveis e "Endereço de acesso" com o estado "em uso", sem "Tamanho da frota hoje", e o passo do código de 6 dígitos com "Reenviar código" e os erros [PLT-16, D-430-01, D-430-02, D-430-11]; Pronto com "O link vale por 7 dias." [USR-01, D-430-07]). Antes: 11/11/2026, T-448 (editar do veículo, `Veiculo-Editar` desktop e celular: "Tipo de veículo" em "Uso na frota" antes da categoria, travado com a dica da LOC-2841, e os estados livre, sem categoria escolhida e sem categoria do tipo [VEI-11]; galeria da T-414 como ficou no app, com "Apagar" em texto; painel "Dados do documento" com "Tipo no CRLV-e", separado do tipo do veículo [VEI-09]. Cadastro, `Veiculo-Novo`: depois de uma foto recusada as seguintes seguem, sem "Na fila", e o envio termina em "Fotos enviadas · 4 de 5" [VEI-10]). Antes: 10/11/2026, T-437 e T-438 (cadastro do veículo, `Veiculo-Novo`: o tipo saiu do cabeçalho e virou o campo "Tipo de veículo" em "Uso na frota", antes de "Categoria de preço" [VEI-11]; bloco "Fotos do veículo" no lugar dos espaços fixos de foto, com miniaturas, "Tirar", "Usar como capa", limite de 20, arquivo recusado, andamento "Enviando fotos · 2 de 5", foto recusada e falha de conexão com "Ir para o veículo" e "Tentar de novo", desktop e celular [VEI-10]). Antes: 09/11/2026, T-440 (assistente, passo 11 · importar dados: planilha de veículos sem as colunas filial e categoria, "Os veículos entram na Filial Centro." ou campo "Filial dos veículos", bloco "Categoria de cada modelo" com "Importar" travado até todos terem categoria, categoria da linha em "Corrigir aqui" e aviso sem categoria ativa, desktop e celular [IMP-02, IMP-08]). Antes: 05/11/2026, T-436 (página pública do recibo da devolução /recibo#<token>, dados do veículo, data, valores da caução e fotos com ampliar, estados de link vencido e inválido, desktop e celular [DEV-01, DEV-02, DEV-03, AUD-05, S-15]).

## Implantação

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| 1 · Escolha do plano | [desktop](html/Compra-Planos-Desktop.dc.html) · [celular](html/Compra-Planos-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT, IMP |
| 2 · Criar conta e pagar | [desktop](html/Compra-Checkout-Desktop.dc.html) · [celular](html/Compra-Checkout-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT (PLT-16: aviso de CNPJ que já usou o teste), IMP |
| 3 · Ambiente pronto | [desktop](html/Compra-Pronto-Desktop.dc.html) · [celular](html/Compra-Pronto-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT, IMP |
| 4 · Primeiro acesso | [desktop](html/Acesso-Senha-Desktop.dc.html) · [celular](html/Acesso-Senha-Mobile.dc.html) | `(publico)/entrar` | `contas` | USR |
| 5 · Empresa e marca | [desktop](html/Onboarding-Marca-Desktop.dc.html) · [celular](html/Onboarding-Marca-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT, IMP |
| 6 · Assistente: primeira filial | [desktop](html/Onboarding-Filial-Desktop.dc.html) · [celular](html/Onboarding-Filial-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT, IMP |
| 7 · Assistente: o que a empresa faz | [desktop](html/Onboarding-Ramo-Desktop.dc.html) · [celular](html/Onboarding-Ramo-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT, IMP |
| 8 · Assistente: modelo de contrato | [desktop](html/Onboarding-Contrato-Desktop.dc.html) · [celular](html/Onboarding-Contrato-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT, IMP |
| 9 · Assistente: recebimentos | [desktop](html/Onboarding-Recebimentos-Desktop.dc.html) · [celular](html/Onboarding-Recebimentos-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT, IMP |
| 10 · Assistente: importar dados, aba Veículos | [desktop](html/Onboarding-Importar-Desktop.dc.html) · [celular](html/Onboarding-Importar-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT, IMP |
| 10 · Assistente: importar dados, aba Clientes | [desktop](html/Onboarding-Importar-Clientes-Desktop.dc.html) · [celular](html/Onboarding-Importar-Clientes-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT, IMP |
| 11 · Assistente: convidar equipe | [desktop](html/Onboarding-Equipe-Desktop.dc.html) · [celular](html/Onboarding-Equipe-Mobile.dc.html) | `(publico)/compra, (empresa)/implantacao` | `plataforma, empresas` | PLT, IMP |

## Acessos e perfis

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| 1 · Dashboard com primeiros passos | [desktop](html/Pos-Dashboard-Desktop.dc.html) · [celular](html/Pos-Dashboard-Mobile.dc.html) | `(empresa)/inicio` | `relatorios (agregados)` | USR, AUT |
| 2 · Convite e aceite do funcionário | [desktop](html/Convite-Desktop.dc.html) · [celular](html/Convite-Mobile.dc.html) | `(publico)/entrar` | `contas` | USR |
| 3 · Início do vistoriador | [desktop](html/Vistoriador-Desktop.dc.html) · [celular](html/Vistoriador-Mobile.dc.html) | `(empresa)/inicio` | `relatorios (agregados)` | USR, AUT |
| 4 · Início do vendedor | [desktop](html/Vendedor-Desktop.dc.html) · [celular](html/Vendedor-Mobile.dc.html) | `(empresa)/inicio` | `relatorios (agregados)` | USR, AUT |
| 5 · Administração › Usuários | [desktop](html/Admin-Usuarios-Desktop.dc.html) · [celular](html/Admin-Usuarios-Mobile.dc.html) | `(empresa)/admin/usuarios` | `contas` | USR |
| 6 · Administração › Assinatura | [desktop](html/Admin-Assinatura-Desktop.dc.html) · [celular](html/Admin-Assinatura-Mobile.dc.html) | `(empresa)/admin/assinatura` | `plataforma` | PLT |
| 7 · Início do financeiro | [desktop](html/Financeiro-Desktop.dc.html) · [celular](html/Financeiro-Mobile.dc.html) | `(empresa)/inicio` | `relatorios (agregados)` | USR, AUT |
| 8 · Início do gerente | [desktop](html/Gerente-Desktop.dc.html) · [celular](html/Gerente-Mobile.dc.html) | `(empresa)/inicio` | `relatorios (agregados)` | USR, AUT, LOC-16, VEN-11 |
| Aprovações | [desktop](html/Aprovacoes-Desktop.dc.html) · [celular](html/Aprovacoes-Mobile.dc.html) | `(empresa)/aprovacoes` | `aprovacoes` | APR-01 a APR-11 |

## Operação essencial

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Caixa do dia | [desktop](html/Caixa-Desktop.dc.html) · [celular](html/Caixa-Mobile.dc.html) | `(empresa)/financeiro` | `financeiro` | FIN |
| Despesas | [desktop](html/Despesas-Desktop.dc.html) · [celular](html/Despesas-Mobile.dc.html) | `(empresa)/financeiro` | `financeiro` | FIN |
| Devolução | [desktop](html/Devolucao-Desktop.dc.html) · [celular](html/Devolucao-Mobile.dc.html) | `(empresa)/locacoes/[id]/vistoria|devolucao` | `vistorias` | VIS, DEV |
| Recibo da devolução | [desktop](html/Recibo-Desktop.dc.html) · [celular](html/Recibo-Mobile.dc.html) | `(publico)/recibo` | `vistorias` | DEV-01 a DEV-08, AUD-05, S-15 |
| Proposta (página pública) | [desktop](html/Proposta-Desktop.dc.html) · [celular](html/Proposta-Mobile.dc.html) | `(publico)/proposta` | `vendas` | VEN-13, VEN-15, VEN-19, AUD-05, S-15 |
| Proposta (PDF; folha A4 com o preço à vista, a entrada, as parcelas, os juros ao mês e ao ano e o total a prazo; T-544, 22/12/2026) | [documento](html/Proposta-Documento.dc.html) | `vendas` (PDF) | `vendas` | VEN-04, VEN-15 |
| Detalhe da locação | [desktop](html/Locacao-Detalhe-Desktop.dc.html) · [celular](html/Locacao-Detalhe-Mobile.dc.html) | `(empresa)/locacoes` | `locacoes` | LOC |
| Detalhe da locação com intenção de compra (andamento, recusas, encerrar por atraso) | [desktop](html/Locacao-Detalhe-Compra-Desktop.dc.html) · [celular](html/Locacao-Detalhe-Compra-Mobile.dc.html) | `(empresa)/locacoes` | `locacoes` | LOC-16 |
| Detalhe da locação quitada (transferência no Detran) | [desktop](html/Locacao-Detalhe-Compra-Quitada-Desktop.dc.html) · [celular](html/Locacao-Detalhe-Compra-Quitada-Mobile.dc.html) | `(empresa)/locacoes` | `locacoes, vendas` | LOC-16, VEN-11 |
| Locações | [desktop](html/Locacoes-Desktop.dc.html) · [celular](html/Locacoes-Mobile.dc.html) | `(empresa)/locacoes` | `locacoes` | LOC |
| Manutenções | [desktop](html/Manutencao-Desktop.dc.html) · [celular](html/Manutencao-Mobile.dc.html) | `(empresa)/manutencoes` | `manutencao` | MAN |
| Ficha do veículo | [desktop](html/Veiculo-Desktop.dc.html) · [celular](html/Veiculo-Mobile.dc.html) | `(empresa)/veiculos/[id]` | `veiculos` | VEI, VEI-10, VIS-01 |
| Planos e preços do veículo | [desktop](html/Veiculo-Precos-Desktop.dc.html) · [celular](html/Veiculo-Precos-Mobile.dc.html) | `(empresa)/veiculos/[id]/precos` | `veiculos` | VEI-12 a VEI-17, LOC-16 |
| Ficha do veículo · "Preços desta moto" (componente) | [desktop e celular](html/Veiculo-Componente-PrecosDaMoto.dc.html) | `(empresa)/veiculos/[id]` (seção da ficha) | `veiculos` | VEI-12 a VEI-17 |
| Nova venda | [desktop](html/Venda-Desktop.dc.html) · [celular](html/Venda-Mobile.dc.html) | `(empresa)/vendas` | `vendas` | VEN, APR |
| Menu Mais | [celular](html/Menu-Mobile.dc.html) | `(empresa)/inicio` | `relatorios (agregados)` | USR, AUT |
| Vendas | [desktop](html/Vendas-Desktop.dc.html) · [celular](html/Vendas-Mobile.dc.html) | `(empresa)/vendas` | `vendas` | VEN, APR |
| Vitrine | [desktop](html/Vitrine-Desktop.dc.html) · [celular](html/Vitrine-Mobile.dc.html) | `(empresa)/vendas/vitrine` | `vendas, veiculos` | VEN-20 a VEN-23, VEI-10, PLT-11 |
| Site da vitrine (público) | [desktop](html/Site-Vitrine-Desktop.dc.html) · [celular](html/Site-Vitrine-Mobile.dc.html) | `/vitrine` (subdomínio da empresa, sem login) | `vendas, veiculos` | VEN-24 a VEN-27, VEI-11 |
| Site da vitrine: página do veículo | [desktop](html/Site-Veiculo-Desktop.dc.html) · [celular](html/Site-Veiculo-Mobile.dc.html) | `/vitrine/<prefixo>-<código>` | `vendas, veiculos` | VEN-24 a VEN-26 |
| Site da vitrine: seleção de vários | [desktop](html/Site-Selecao-Desktop.dc.html) · [celular](html/Site-Selecao-Mobile.dc.html) | `/vitrine/selecao/<código>` | `vendas, veiculos` | VEN-21, VEN-24 a VEN-26 |
| Site da vitrine: não encontrada | [desktop](html/Site-NaoEncontrada-Desktop.dc.html) · [celular](html/Site-NaoEncontrada-Mobile.dc.html) | qualquer página do site que não abre (404) | `vendas` | VEN-24 |

## Clientes

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Novo cliente | [desktop](html/Cliente-Desktop.dc.html) · [celular](html/Cliente-Mobile.dc.html) | `(empresa)/clientes` | `clientes` | CLI |
| Clientes | [desktop](html/Clientes-Desktop.dc.html) · [celular](html/Clientes-Mobile.dc.html) | `(empresa)/clientes` | `clientes` | CLI |
| Importar clientes (botão "Importar clientes" da Clientes, só para o administrador; rota sugerida, o Produto confirma) | [desktop](html/Importar-Clientes-Desktop.dc.html) · [celular](html/Importar-Clientes-Mobile.dc.html) | `(empresa)/clientes/importar` | `clientes` | CLI, IMP |
| Detalhe do cliente | [desktop](html/Cliente-Detalhe-Desktop.dc.html) · [celular](html/Cliente-Detalhe-Mobile.dc.html) | `(empresa)/clientes/[id]` | `clientes` | CLI |

## Dashboard

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Dashboard | [celular](html/Dashboard-Mobile.dc.html) | `(empresa)/inicio` | `relatorios (agregados)` | USR, AUT |
| Dashboard | [desktop](html/Main.dc.html) | `(empresa)/inicio` | `relatorios (agregados)` | USR, AUT |

## Filiais

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Nova filial | [desktop](html/Filial-Desktop.dc.html) · [celular](html/Filial-Mobile.dc.html) | `(empresa)/admin/filiais` | `filiais` | PLT, USR |
| Filiais | [desktop](html/Filiais-Desktop.dc.html) · [celular](html/Filiais-Mobile.dc.html) | `(empresa)/admin/filiais` | `filiais` | PLT, USR |

## Frota

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Frota | [desktop](html/Frota-Desktop.dc.html) · [celular](html/Frota-Mobile.dc.html) | `(empresa)/veiculos` | `veiculos` | VEI |
| Cadastrar veículo | [desktop](html/Veiculo-Novo-Desktop.dc.html) · [celular](html/Veiculo-Novo-Mobile.dc.html) | `(empresa)/veiculos/novo` | `veiculos` | VEI |
| Importar veículos (botão "Importar veículos" da Frota e "Importar planilha" do Cadastrar veículo, só para o administrador; rota sugerida, o Produto confirma) | [desktop](html/Importar-Veiculos-Desktop.dc.html) · [celular](html/Importar-Veiculos-Mobile.dc.html) | `(empresa)/veiculos/importar` | `veiculos` | VEI, IMP |
| Editar veículo | [desktop](html/Veiculo-Editar-Desktop.dc.html) · [celular](html/Veiculo-Editar-Mobile.dc.html) | `(empresa)/veiculos/[id]/editar` | `veiculos` | VEI-01, VEI-10 |
| Ficha do veículo | [desktop](html/Veiculo-Desktop.dc.html) · [celular](html/Veiculo-Mobile.dc.html) | `(empresa)/veiculos/[id]` | `veiculos` | VEI, VEI-10, VIS-01 |
| Planos e preços do veículo | [desktop](html/Veiculo-Precos-Desktop.dc.html) · [celular](html/Veiculo-Precos-Mobile.dc.html) | `(empresa)/veiculos/[id]/precos` | `veiculos` | VEI-12 a VEI-17, LOC-16 |
| Ficha do veículo · "Preços desta moto" (componente) | [desktop e celular](html/Veiculo-Componente-PrecosDaMoto.dc.html) | `(empresa)/veiculos/[id]` (seção da ficha) | `veiculos` | VEI-12 a VEI-17 |
| Visualizador de fotos | [desktop](html/Veiculo-Visualizador-Desktop.dc.html) · [celular](html/Veiculo-Visualizador-Mobile.dc.html) | `(empresa)/veiculos/[id]` (modal) | `veiculos`, `vistorias` | VEI-10, AUD-05 |
| Movimentações | [desktop](html/Movimentacoes-Desktop.dc.html) · [celular](html/Movimentacoes-Mobile.dc.html) | `(empresa)/veiculos/movimentacoes` | `movimentacoes` | MOV-01 a MOV-06 |
| Nova movimentação | [desktop](html/Movimentacao-Nova-Desktop.dc.html) · [celular](html/Movimentacao-Nova-Mobile.dc.html) | `(empresa)/veiculos/movimentacoes/nova` | `movimentacoes` | MOV-01 a MOV-06 |
| Registrar chegada | [celular](html/Movimentacao-Chegada-Mobile.dc.html) | `(empresa)/veiculos/movimentacoes/[id]/chegada` | `movimentacoes` | MOV-04, MOV-05, MOV-06 |
| Chegada na parada | [celular](html/Movimentacao-Parada-Chegada-Mobile.dc.html) | `(empresa)/veiculos/movimentacoes/[id]/parada` | `movimentacoes` | MOV-02, MOV-03, MOV-04 |
| Saída da parada | [desktop](html/Movimentacao-Parada-Desktop.dc.html) · [celular](html/Movimentacao-Parada-Mobile.dc.html) | `(empresa)/veiculos/movimentacoes/[id]/parada` | `movimentacoes` | MOV-02, MOV-04 |

As telas de veículo foram ajustadas em 03 nov 2026 (T-414, `VEI-10`, critérios `docs/qa/criterios/T-414.md`): o Editar veículo traz a Galeria de fotos do veículo (até 20 fotos, envio JPG/PNG até 10 MB sem localização, foto de capa, trocar e apagar para administrador e gerente); a Ficha do veículo separa a galeria de cadastro das fotos da última vistoria (`VIS-01`), e ambas abrem o Visualizador de fotos com ampliar, anterior/próxima dentro da mesma origem e botão Baixar com nome padronizado (`QXA-4B21-galeria-1.jpg` e `QXA-4B21-vistoria-saida-frente.jpg`).

As telas de movimentação estão no MVP desde 16 out (seção "Movimentações de veículos" das regras, `MOV-01` a `MOV-06`, critérios `docs/qa/criterios/T-246.md`) e usam veículos e dados do seed de 07 out: SAK-1D39, PMZ-3E17 e a Filial Caucaia de exemplo. A parada (T-301) tem duas telas: "Chegada na parada" (só o botão Cheguei, `POST .../paradas/{id}/chegada/`) e "Saída da parada" (valor pago "confira com o recibo" e nota opcional, `POST .../paradas/{id}/saida/`, que gera a despesa). No desktop, a saída abre numa gaveta sobre o quadro, pelo botão Registrar saída do cartão em "No local de apoio"; o celular é a tela de quem leva. Os botões vêm de `acoes.chegar_parada` e `acoes.sair_parada`. A parada de oficina não cita OS no MVP: tem serviço, valor previsto e categoria, e gera a despesa como as outras. A Nova movimentação não mostra o código antes de criar: ele só existe depois do `201`.

## Nova locação

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Nova locação | [desktop](html/Locacao-Desktop.dc.html) · [celular](html/Locacao-Mobile.dc.html) | `(empresa)/locacoes` | `locacoes` | LOC |
| Nova locação com intenção de compra | [desktop](html/Locacao-Compra-Desktop.dc.html) · [celular](html/Locacao-Compra-Mobile.dc.html) | `(empresa)/locacoes` | `locacoes` | LOC-16 |

## Login

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Login | [desktop](html/Login-Desktop.dc.html) · [celular](html/Login-Mobile.dc.html) | `(publico)/entrar` | `contas` | USR |
| Esqueci a senha (pedir o link, e-mail enviado, nova senha, link vencido) | [desktop](html/Esqueci-Senha-Desktop.dc.html) · [celular](html/Esqueci-Senha-Mobile.dc.html) | `(publico)/entrar/esqueci, (publico)/entrar/redefinir` | `contas` | USR |
| Ativar verificação em 2 etapas (QR, código, códigos de recuperação) | [desktop](html/Ativar-2FA-Desktop.dc.html) · [celular](html/Ativar-2FA-Mobile.dc.html) | `(publico)/entrar/2fa, (empresa)/perfil/seguranca` | `contas` | USR-02, USR-06 |
| Entrar com o código da 2ª etapa (código do aplicativo, código de recuperação, acesso bloqueado). Desenhada na T-461 | [desktop](html/Entrar-2FA-Desktop.dc.html) · [celular](html/Entrar-2FA-Mobile.dc.html) | `(publico)/entrar/2fa` | `contas` | USR-02, USR-06 |
| Meu perfil (cartão com avatar, dados, segurança e Sair da conta). Abre pelo perfil no pé do menu (desktop) e pelo cartão em Mais (celular); menu "Sua conta": Meu perfil e Sair da conta. Referência do dono de 08/12/2026, T-538; a tela é da fase 2 (`USR-02`) | [desktop](html/Perfil-Desktop.dc.html) · [celular](html/Perfil-Mobile.dc.html) | `(empresa)/perfil` | `contas` | USR-02, USR-06 |
| Perfil na barra lateral (componente: perfil no pé do menu com o menu "Sua conta", Meu perfil e Sair da conta). T-538 | [desktop](html/Componente-Perfil.dc.html) | `(empresa)` (rodapé da barra lateral) | `contas` | USR-02 |
| Pop-up do sino (componente: avisos ao lado do sino, no topo da barra lateral). Escolhida pelo dono em 10/12/2026: a versão 3, agrupada por dia e com ícone do tipo; as versões 1 e 2 ficam no mesmo arquivo só como alternativas, não implementar. No celular continua a gaveta de baixo. T-538 | [desktop](html/Componente-Sino.dc.html) | `(empresa)` (topo da barra lateral) | `notificacoes` | AUT-22, USR-17 |
| Notificações (lista do sino e canais por aviso). Desenhada na T-461 | [desktop](html/Notificacoes-Desktop.dc.html) · [celular](html/Notificacoes-Mobile.dc.html) | `(empresa)/notificacoes` | `automacoes, contas` | AUT, USR |

## Painel da plataforma

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Auditoria de acessos | [desktop](html/Plat-Auditoria-Desktop.dc.html) · [celular](html/Plat-Auditoria-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Cobrança das assinaturas | [desktop](html/Plat-Cobranca-Desktop.dc.html) · [celular](html/Plat-Cobranca-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Detalhe da empresa | [desktop](html/Plat-Empresa-Detalhe-Desktop.dc.html) · [celular](html/Plat-Empresa-Detalhe-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Empresas | [desktop](html/Plat-Empresas-Desktop.dc.html) · [celular](html/Plat-Empresas-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Equipe interna | [desktop](html/Plat-Equipe-Desktop.dc.html) · [celular](html/Plat-Equipe-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Implantações | [desktop](html/Plat-Implantacoes-Desktop.dc.html) · [celular](html/Plat-Implantacoes-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Login da plataforma | [desktop](html/Plat-Login-Desktop.dc.html) · [celular](html/Plat-Login-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Planos e preços | [desktop](html/Plat-Planos-Desktop.dc.html) · [celular](html/Plat-Planos-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT-03, PLT-05, PLT-09, PLT-11, PLT-12, PLT-21 |
| Meu perfil do painel (Meu perfil da locadora com a marca Giro: sem filiais, sem apelido, função no lugar do perfil de acesso, 2 etapas sempre obrigatórias, 7 chaves de avisos, sem resumo do dia; claro e escuro pela propriedade `tema`). Abre pelo perfil no pé do menu e, no celular, pelo cartão no topo do menu. T-539 | [desktop](html/Plat-Meu-perfil-Desktop.dc.html) · [celular](html/Plat-Meu-perfil-Mobile.dc.html) | `(plataforma)/perfil` | `plataforma` | PLT-22, USR-10 a USR-17 |
| Sino do painel (pop-up da versão 3 no computador, gaveta de baixo no celular, os 10 avisos de exemplo, urgentes em vermelho, menu do celular com o cartão do perfil, e a tabela dos 10 avisos). T-539 | [computador e celular](html/Plat-Sino.dc.html) | `(plataforma)` (topo do menu) | `plataforma` | PLT-23, AUT-22 |
| Entrar como suporte | [desktop](html/Plat-Suporte-Acesso-Desktop.dc.html) · [celular](html/Plat-Suporte-Acesso-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Suporte | [desktop](html/Plat-Suporte-Desktop.dc.html) · [celular](html/Plat-Suporte-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Painel da plataforma | [desktop](html/Plataforma-Desktop.dc.html) · [celular](html/Plataforma-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |

### Painel da plataforma: telas da fase 2

Vindas do canvas em 28 out 2026 (T-409). São referência para a fase 2 e ainda não têm contrato nem tarefa. O menu lateral delas tem o grupo "Finanças" (Financeiro, Despesas, Notas fiscais, Cancelamentos) e Configurações; na tabela acima, `Plataforma`, `Plat-Empresas`, `Plat-Empresa-Detalhe` e `Plat-Auditoria` (L1-DS) e as telas da leva 2 e da rodada de planos (`Plat-Planos`, `Plat-Plano-Novo`, `Plat-Plano-Editar`, `Plat-Empresa-Nova`, `Plat-Mudar-Plano`, `Plat-Estender-Teste`, `Plat-Suspender`, `Plat-Cobranca`, `Plat-Fatura`, `Plat-Cobrar`, `Plat-Cobrar-Lote`, `Plat-Cancelamentos`, L2-DS) já têm o menu novo; as outras ainda têm o menu antigo. O item "Suporte" não existe (`PLT-07`): as telas das levas 1 e 2 já saem sem ele, e as telas `Plat-Suporte-*` e o menu das demais telas ficam como vieram, até a leva delas. Ao trazer do canvas, os CNPJs viraram fictícios (o da Moto Rápida é o do seed), o teste da Moto Rápida ficou com 14 dias e a FAT-0001 em 22 out, como no `Plat-Empresa-Detalhe`, e saíram o domínio próprio, a API e a assinatura digital avulsa (`PLT-11`) e o bloco de adicionais atrás de Novo plano e Editar plano (T-200). Os exemplos de arquivo que as telas baixam ficam em `html/exports/`.

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Criar empresa | [desktop](html/Plat-Empresa-Nova-Desktop.dc.html) · [celular](html/Plat-Empresa-Nova-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT, IMP |
| Ações da empresa | [celular](html/Plat-Empresa-Acoes-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Estender teste | [desktop](html/Plat-Estender-Teste-Desktop.dc.html) · [celular](html/Plat-Estender-Teste-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT-04 |
| Mudar plano | [desktop](html/Plat-Mudar-Plano-Desktop.dc.html) · [celular](html/Plat-Mudar-Plano-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT-04, PLT-11 |
| Suspender empresa | [desktop](html/Plat-Suspender-Desktop.dc.html) · [celular](html/Plat-Suspender-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Modo suporte | [desktop](html/Plat-Modo-Suporte-Desktop.dc.html) · [celular](html/Plat-Modo-Suporte-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Resolver chamado | [desktop](html/Plat-Chamado-Resolver-Desktop.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Mandar ajuda | [desktop](html/Plat-Mandar-Ajuda-Desktop.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Fatura | [desktop](html/Plat-Fatura-Desktop.dc.html) | `(plataforma)` | `plataforma` | PLT-14 |
| Cobrar fatura | [desktop](html/Plat-Cobrar-Desktop.dc.html) · [celular](html/Plat-Cobrar-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT-02 |
| Cobrar faturas atrasadas | [desktop](html/Plat-Cobrar-Lote-Desktop.dc.html) | `(plataforma)` | `plataforma` | PLT-02 |
| Cancelamentos | [desktop](html/Plat-Cancelamentos-Desktop.dc.html) · [celular](html/Plat-Cancelamentos-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT-06 |
| Financeiro da plataforma | [desktop](html/Plat-Financeiro-Desktop.dc.html) · [celular](html/Plat-Financeiro-Mobile.dc.html) | `(plataforma)` | `plataforma` | sem regra |
| Despesas da plataforma | [desktop](html/Plat-Despesas-Desktop.dc.html) · [celular](html/Plat-Despesas-Mobile.dc.html) | `(plataforma)` | `plataforma` | sem regra |
| Lançar despesa | [desktop](html/Plat-Despesa-Nova-Desktop.dc.html) · [celular](html/Plat-Despesa-Nova-Mobile.dc.html) | `(plataforma)` | `plataforma` | sem regra |
| Despesa | [desktop](html/Plat-Despesa-Detalhe-Desktop.dc.html) | `(plataforma)` | `plataforma` | sem regra |
| Marcar despesa como paga | [desktop](html/Plat-Despesa-Pagar-Desktop.dc.html) · [celular](html/Plat-Despesa-Pagar-Mobile.dc.html) | `(plataforma)` | `plataforma` | sem regra |
| Notas fiscais | [desktop](html/Plat-Notas-Desktop.dc.html) · [celular](html/Plat-Notas-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT-15 |
| Nota fiscal | [desktop](html/Plat-Nota-Desktop.dc.html) · [celular](html/Plat-Nota-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT-15 |
| Corrigir nota fiscal | [desktop](html/Plat-Nota-Corrigir-Desktop.dc.html) · [celular](html/Plat-Nota-Corrigir-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT-15 |
| Novo plano | [desktop](html/Plat-Plano-Novo-Desktop.dc.html) · [celular](html/Plat-Plano-Novo-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT-03, PLT-05, PLT-09, PLT-11, PLT-12, PLT-21 |
| Editar plano | [desktop](html/Plat-Plano-Editar-Desktop.dc.html) · [celular](html/Plat-Plano-Editar-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT-03, PLT-05, PLT-09, PLT-11, PLT-12, PLT-21 |
| Novo adicional | [desktop](html/Plat-Adicional-Novo-Desktop.dc.html) | `(plataforma)` | `plataforma` | PLT-03 (adicionais fora do MVP) |
| Editar adicional | [desktop](html/Plat-Adicional-Desktop.dc.html) | `(plataforma)` | `plataforma` | PLT-03 (adicionais fora do MVP) |
| Convidar pessoa da equipe | [desktop](html/Plat-Equipe-Convidar-Desktop.dc.html) · [celular](html/Plat-Equipe-Convidar-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Editar pessoa da equipe | [desktop](html/Plat-Equipe-Editar-Desktop.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Filtrar auditoria | [celular](html/Plat-Auditoria-Filtros-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Recuperar acesso | [desktop](html/Plat-Login-Recuperar-Desktop.dc.html) · [celular](html/Plat-Login-Recuperar-Mobile.dc.html) | `(plataforma)` | `plataforma` | PLT |
| Configurações da plataforma | [desktop](html/Plat-Configuracoes-Desktop.dc.html) · [celular](html/Plat-Configuracoes-Mobile.dc.html) | `(plataforma)` | `plataforma` | sem regra |

## Contas a receber

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Contas a receber | [desktop](html/Receber-Desktop.dc.html) · [celular](html/Receber-Mobile.dc.html) | `(empresa)/financeiro` | `financeiro` | FIN |
| Reembolsos | [desktop](html/Reembolsos-Desktop.dc.html) · [celular](html/Reembolsos-Mobile.dc.html) | `(empresa)/financeiro/reembolsos` | `financeiro` | DEV-02, LOC-12, LOC-13 |
| Pendências do pagamento | [desktop](html/Pendencias-Pagamento-Desktop.dc.html) · [celular](html/Pendencias-Pagamento-Mobile.dc.html) | `(empresa)/financeiro/pendencias-pagamento` | `financeiro` | AUT-05, FIN-04, S-14 |

## Vistoria

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Vistoria de check-out | [desktop](html/Vistoria-Desktop.dc.html) · [celular](html/Vistoria-Mobile.dc.html) | `(empresa)/locacoes/[id]/vistoria|devolucao` | `vistorias` | VIS, DEV |

## Administração e relatórios

| Tela | Arquivos | Rota no frontend | App no backend | Regras |
| --- | --- | --- | --- | --- |
| Relatórios | [desktop](html/Relatorios-Desktop.dc.html) · [celular](html/Relatorios-Mobile.dc.html) | `(empresa)/relatorios` | `relatorios` | FIN, LOC, VEN |
| Configurações | [desktop](html/Config-Desktop.dc.html) · [celular](html/Config-Mobile.dc.html) | `(empresa)/admin` | `empresas, locacoes` | IMP, LOC |
| Regras de negócio (liga e desliga a locação com intenção de compra) | [desktop](html/Admin-RegrasNegocio-Desktop.dc.html) · [celular](html/Admin-RegrasNegocio-Mobile.dc.html) | `(empresa)/admin/regras-de-negocio` | `empresas` | LOC-18, PLT-07, AUD-01 |
| O que a empresa faz (troca do ramo) | [desktop](html/Admin-Ramo-Desktop.dc.html) · [celular](html/Admin-Ramo-Mobile.dc.html) | `(empresa)/admin/ramo` (proposta) | `empresas` | PLT-12, IMP (passo 7) |
| Empresa e marca | [desktop](html/Admin-Marca-Desktop.dc.html) · [celular](html/Admin-Marca-Mobile.dc.html) | `(empresa)/admin` | `empresas, locacoes` | IMP, LOC |
| Extras | [desktop](html/Extras-Desktop.dc.html) · [celular](html/Extras-Mobile.dc.html) | `(empresa)/admin` | `veiculos` | LOC-02 |
| Modelos de contrato | [desktop](html/Contratos-Modelos-Desktop.dc.html) · [celular](html/Contratos-Modelos-Mobile.dc.html) | `(empresa)/admin` | `empresas, locacoes` | IMP, LOC |
| Contrato gerado (PDF e prévia; folha A4 com logo e código, blocos rebaixados, cláusulas numeradas, assinaturas e registro da assinatura; T-530, 07/12/2026. Desde a T-532, 08/12/2026, venda e locação seguem a referência de compra e venda do dono: cabeçalho com iniciais ou logo, CNPJ, telefone e endereço à esquerda e "Data do contrato" à direita, blocos VENDEDOR/COMPRADOR ou LOCADORA/LOCATÁRIO, tabela do preço sem caixa, faixa da garantia, assinaturas com testemunhas na venda e rodapé "EMPRESA, telefone, e-mail" e "Página N de M"; a referência do dono é um PDF com dados reais e não fica no repositório) | [A4](html/Contrato-Documento.dc.html) | `(empresa)/admin/contratos` (prévia) | `contratos` (`pdf.py`, `prontos.py`) | LOC-15, S-09 |
| Integrações | [desktop](html/Integracoes-Desktop.dc.html) · [celular](html/Integracoes-Mobile.dc.html) | `(empresa)/admin` | `empresas, locacoes` | IMP, LOC |
| Auditoria da empresa | [desktop](html/Admin-Auditoria-Desktop.dc.html) · [celular](html/Admin-Auditoria-Mobile.dc.html) | `(empresa)/admin/auditoria` | `auditoria` | AUD |
| Exportar dados | [desktop](html/Admin-Exportar-Desktop.dc.html) · [celular](html/Admin-Exportar-Mobile.dc.html) | `(empresa)/admin/auditoria` | `auditoria` | AUD |
| Cancelar assinatura | [desktop](html/Admin-Cancelar-Desktop.dc.html) · [celular](html/Admin-Cancelar-Mobile.dc.html) | `(empresa)/admin/assinatura` | `plataforma` | PLT |
| Controle do suporte | [desktop](html/Admin-Suporte-Desktop.dc.html) · [celular](html/Admin-Suporte-Mobile.dc.html) | `(empresa)/admin/suporte` | `plataforma, contas` | PLT-07 |
| Faixa do modo suporte | [desktop](html/Modo-Suporte-Desktop.dc.html) · [celular](html/Modo-Suporte-Mobile.dc.html) | `(empresa)/*` | `contas, plataforma` | PLT-07 |
| Comissões | [desktop](html/Comissoes-Desktop.dc.html) · [celular](html/Comissoes-Mobile.dc.html) | `(empresa)/financeiro` | `financeiro` | FIN |
| Conciliação | [desktop](html/Conciliacao-Desktop.dc.html) · [celular](html/Conciliacao-Mobile.dc.html) | `(empresa)/financeiro` | `financeiro` | FIN |

## Rotas do menu

Cada `chave` da navegação de `GET /api/auth/eu/` (`docs/api/contas.md`) abre uma rota fixa. O frontend liga chave → rota em `DESTINOS` de `frontend/src/lib/menu.ts`, e esta tabela é a referência. Conferida na T-055 (arquiteto), a partir das rotas que a T-048 deixou a confirmar. Chave nova no menu precisa de linha aqui antes de entrar no frontend.

| `chave` | Rota | Tela | Observação |
| --- | --- | --- | --- |
| `inicio` | `/inicio` | Main e inícios por perfil | variante pela API (`USR-08`) |
| `aprovacoes` | `/aprovacoes` | Aprovações | app `aprovacoes`; entra na fase 1 (T-175); os pedidos também aparecem no início do gerente |
| `veiculos` | `/veiculos` | Frota | |
| `locacoes` | `/locacoes` | Locações | nova locação em `/locacoes/nova`; vistoria e devolução em `/locacoes/[id]/vistoria` e `/locacoes/[id]/devolucao` |
| `vendas` | `/vendas` | Vendas | fase 2 |
| `clientes` | `/clientes` | Clientes | |
| `manutencoes` | `/manutencoes` | Manutenções | fase 2 |
| `caixa` | `/financeiro/caixa` | Caixa do dia | |
| `receber` | `/financeiro/receber` | Contas a receber | |
| `despesas` | `/financeiro/despesas` | Despesas | |
| `reembolsos` | `/financeiro/reembolsos` | Reembolsos | |
| `pendencias_pagamento` | `/financeiro/pendencias-pagamento` | Pendências do pagamento | |
| `comissoes` | `/financeiro/comissoes` | Comissões | fase 2 |
| `conciliacao` | `/financeiro/conciliacao` | Conciliação | fase 2 |
| `relatorios` | `/relatorios` | Relatórios | |
| `config` | `/admin/configuracoes` | Configurações | |
| `marca` | `/admin/marca` | Empresa e marca | |
| `filiais` | `/admin/filiais` | Filiais | |
| `usuarios` | `/admin/usuarios` | Administração › Usuários | |
| `assinatura` | `/admin/assinatura` | Administração › Assinatura | |
| `auditoria` | `/admin/auditoria` | Auditoria da empresa | |
| `agenda` | `/vistorias` | agenda do Vistoriador | confirmada: abas Hoje, Amanhã e Semana por `GET /api/vistorias/agenda/?dia=` |
| `avarias` | `/vistorias/avarias` | sem tela própria | **corrigida** (era `/avarias`): avaria é do app `vistorias` (`GET /api/vistorias/avarias/`) |
| `consultar_veiculo` | `/veiculos` | Frota | **corrigida** (era `/veiculos/consultar`): a tela `Vistoriador` liga para a Frota; o vistoriador vê só km e avarias (`pode.veiculos = km_e_avarias`) |
| `contas_a_pagar` | `/financeiro/despesas` | Despesas | **corrigida** (era `/financeiro/pagar`): contas a pagar são as despesas (`FIN-05`) |
| `caixa_e_bancos` | `/financeiro/caixa` | Caixa do dia | **corrigida** (era `/financeiro/bancos`): bancos são a conciliação, da fase 2 (`/financeiro/conciliacao`) |
| `propostas` | `/vendas?aba=propostas` | Vendas | **corrigida** (era `/propostas`); fase 2, o nome da aba se confirma no contrato de vendas |
| `minhas_vendas` | `/vendas` | Vendas | **corrigida** (era `/vendas/minhas`): para o vendedor a API já devolve só as dele (`USR-08`) |
| `veiculos_a_venda` | `/veiculos?status=a_venda` | Frota | **corrigida** (era `/vendas/veiculos`): veículo à venda é status do veículo (`VEI`) |
| `minhas_comissoes` | `/financeiro/comissoes` | Comissões | **corrigida** (era `/financeiro/minhas-comissoes`): para o vendedor a API devolve só as dele; fase 2 |

Itens com filtro na rota (`?aba=`, `?status=`) contam como ativos pelo caminho, sem a query.

## Rotas dos cartões de Configurações

A tela `Configurações` (`/admin/configuracoes`) lista cartões de `GET /api/configuracoes/` (`docs/api/configuracoes.md`, T-173). Cada `chave` abre uma rota fixa; cartão sem tela não vem da API.

| `chave` | Rota | Tela |
| --- | --- | --- |
| `marca` | `/admin/marca` | Empresa e marca |
| `ramo` | `/admin/ramo` | O que a empresa faz (`Admin-Ramo`, T-253; rota confirmada na T-259) |
| `regras_negocio` | `/admin/regras-de-negocio` | Regras de negócio (`Admin-RegrasNegocio`, T-523) |
| `filiais` | `/admin/filiais` | Filiais |
| `usuarios` | `/admin/usuarios` | Administração › Usuários |
| `precos` | `/admin/precos` | Extras (T-522: a antiga tela Tabelas de preço ficou só com os extras, sem Planos especiais, Planos de compra nem Regras de cobrança (estas ficam em "Regras desta moto", `VEI-14`); cartão "Extras" em Configurações) |
| `modelos_contrato` | `/admin/contratos` | Modelos de contrato |
| `integracoes` | `/admin/integracoes` | Integrações (fase 2) |
| `notificacoes` | `/admin/notificacoes` | sem tela |
| `assinatura` | `/admin/assinatura` | Administração › Assinatura |
| `auditoria` | `/admin/auditoria` | Auditoria da empresa |
| `exportar` | `/admin/exportar` | Exportar dados |
| `suporte` | `/admin/suporte` | Controle do suporte (`Admin-Suporte`, T-360) |
