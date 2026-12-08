# Auditoria, LGPD e exportação

> Parte das regras de negócio do Giro. Convenções e índice: [`docs/regras-de-negocio.md`](../regras-de-negocio.md). O histórico de mudanças desta seção fica em [`historico.md`](historico.md).

Toda ação que muda dado de negócio grava um evento de auditoria que ninguém consegue editar ou apagar, nem o dono do produto. Telas: `Admin-Auditoria` (da empresa), `Plat-Auditoria` (da plataforma), `Admin-Exportar`, `Admin-Cancelar`.

- `AUD-01` O evento guarda: quem (usuário ou "Sistema" ou "Suporte Giro"), quando, ação, objeto (tipo e código), valores antes e depois dos campos mudados, IP e aparelho.
- `AUD-02` Categorias para filtro: financeiro, operação, configurações, segurança, suporte. Guardado por 5 anos.
- `AUD-03` Entradas do suporte da plataforma aparecem na auditoria da empresa com destaque e com o motivo (`PLT-07`).
- `AUD-04` Dados pessoais de clientes (CPF, CNH, endereço, fotos de documento) só aparecem completos para quem tem permissão de cadastro; nas listas, o CPF aparece mascarado (`***.218.330-**`).
- `AUD-05` Fotos de documentos e vistorias ficam em armazenamento privado, com link temporário (15 minutos) a cada visualização.
- `AUD-06` Pedido do titular (LGPD): o administrador exporta os dados de um cliente ou anonimiza o cadastro. Contratos e registros financeiros ficam guardados pelo prazo legal, anonimizados.
- `AUD-07` Exportação (`Admin-Exportar`): escolhe o que (clientes, veículos, locações e contratos, financeiro, vistorias e fotos, auditoria), formato (planilha, CSV, backup completo em ZIP) e período. O arquivo fica pronto em segundo plano e o link vale 7 dias.
- `AUD-08` Após o cancelamento da assinatura, os dados ficam guardados por 90 dias a partir do dia em que a empresa vira `cancelada` e são apagados de vez no 90º dia, com aviso por e-mail ao administrador 7 dias antes (`PLT-06`). No MVP, nesses 90 dias, os dados são pedidos à equipe Giro (a empresa `cancelada` não entra no sistema). A tarefa que apaga tem de existir antes do 90º dia do primeiro cancelamento real.
  - **O que fica depois do apagamento**, só no painel da plataforma, igual para toda empresa (MEI, empresário individual ou não):
    - a linha da empresa, `cancelada` e marcada como apagada, só com o CNPJ, sem razão social, nome de exibição, endereço e dados de contato (nome, e-mail e telefone do responsável e o e-mail de cobrança). Ficam também o plano, as datas e a cidade e o UF, que não identificam mais que o CNPJ. O painel mostra "Dados apagados" com o CNPJ;
    - as faturas da assinatura (`PLT-14`), cada uma com o tomador como foi na nota, registro de cobrança e fiscal do próprio Giro. O tomador sai com a fatura, no prazo de guarda: **5 anos** (decisão do dono de 11 nov 2026), contados de 1º de janeiro do ano seguinte ao da fatura, como o prazo fiscal (leitura do produto, a confirmar com o contador). Ex.: a FAT-0001 da Moto Rápida, de out 2026, sai em 01 jan 2032. A nota fiscal da fatura (`PLT-15`) segue o mesmo prazo. A tarefa que tira as faturas só precisa existir antes de 2032. A fatura ainda devida (`atrasada`, `PLT-06`) guarda também o e-mail de cobrança, para a equipe Giro continuar cobrando à mão, até ser paga ou acabar o prazo de guarda;
    - a auditoria da plataforma (`AUD-02`, 5 anos), que guarda quais dados da empresa mudaram, sem o valor: razão social, endereço e contato aparecem como "alterado". O valor completo fica só na auditoria da empresa, que sai com ela.

    Quando a última fatura sai pelo prazo de guarda, o CNPJ também sai da linha, e ficam reservados só o subdomínio e o schema, para nenhuma outra locadora usar o endereço antigo. Todo o resto da empresa sai no 90º dia: o schema, os arquivos, os usuários, os clientes. No parceiro de pagamento, o cadastro da empresa como pagadora perde o e-mail e o telefone. Quem volta a comprar depois do apagamento segue a `PLT-16`.
- `AUD-09` O suporte Giro, dentro de uma empresa (`PLT-07`), vê CPF e CNH sempre mascarados, como nas listas (`AUD-04`), em qualquer tela e com qualquer permissão de acesso ("só ver" ou "ver e editar"). Nunca vê os dados completos.

- **Exportação no MVP (`AUD-07`):** no MVP, a tela `Admin-Exportar` exporta só a auditoria, em CSV, por período, com o link de 7 dias; os outros itens, formatos e o cartão do backup automático não aparecem (nem desabilitados). Vão para a fase 2: clientes, veículos, locações e contratos, financeiro, vistorias e fotos; a planilha; o backup completo em ZIP; o backup mensal (`AUT-11`); a exportação da plataforma; a `AUD-06` e a `AUD-08`. Antes, a regra não dizia o que do `AUD-07` era MVP. O que fica de fora segue o quadro (fase 2) e os critérios de pronto do MVP, que pedem só a auditoria ativa.
- **Pedido do titular até a fase 2 (`AUD-06`):** sem a exportação de um cliente e a anonimização no sistema, o pedido do titular é atendido à mão: o administrador da locadora pede à equipe Giro, que gera os dados ou anonimiza o cadastro. Vale até a `AUD-06` existir. A anonimização do cadastro apaga também o "Nome no site" das vendas do cliente (`VEN-28`). Quem nunca virou cliente e deixou o nome e o celular numa venda sem cadastro (formulário do site ou interessado rápido do balcão) não depende da equipe Giro: o administrador apaga na própria venda, com "Apagar dados do interessado", o nome e o celular de todas as vendas sem cadastro com aquele celular ("Correção e exclusão a pedido do visitante", `VEN-28`; pontos T-483 seg · 1 e 2, decididos pelo dono em 01 dez 2026).
- **CPF e CNH no evento (`AUD-04`, `AUD-09`):** a máscara de CPF e CNH é das telas, listas e exportações de cadastro. No evento de auditoria, CPF e CNH ficam omitidos ("alterado", sem nenhum dígito), porque o evento é guardado por 5 anos e a anonimização da `AUD-06` não o alcança. É o que o código da T-018 faz; ADR 0014, nota de 12 out 2026.

## Textos dos eventos (`AUD-01`, `AUD-02`)

Cada evento aparece na tela em duas linhas: o **resumo** (o que aconteceu) e o **detalhe** (os dados do evento). A API monta as duas (`docs/api/auditoria.md`); a tela só mostra. Vale para a `Plat-Auditoria` e a `Admin-Auditoria`, e para os eventos que saem nas duas (`usuario.*`), com o mesmo texto nas duas.

**Como escrever:**

- **Resumo:** verbo no passado, curto, sem nome técnico de objeto nem de estado ("Mudou o plano", "Errou a senha"). Quando quem fez foi o Sistema, a frase diz o que aconteceu ("Fatura ficou em atraso"). Não repete a empresa: ela já está na coluna "Onde".
- **Detalhe:** os dados que o evento tem, nesta ordem, separados por " · ": o código legível (`FAT-2209`), o valor, a mudança "antes → depois", datas ("vence 10 nov", "a partir de 01 nov") e, por último, o motivo digitado como "motivo: …". É o que a tela já mostra: "FAT-2209 · WhatsApp", "Essencial → Profissional", "+7 dias · motivo: implantação parada". Evento sem nenhum desses dados fica com o detalhe vazio.
- **Nunca no detalhe:** os dados da empresa que a auditoria da plataforma não guarda (`AUD-08`: razão social, nome, endereço, contatos), CPF e CNH (`AUD-04`), o número do cartão e o token. Do cartão aparecem só a bandeira e o final ("Visa final 4242"). Do IP, só o começo ("IP 177.84.x.x").
- **Pedido de compra:** antes de a empresa existir, a coluna "Onde" fica vazia; o detalhe começa pelo subdomínio pedido, que a auditoria guarda (`AUD-08`).
- **Datas** como nas telas: "10 nov", com o ano só se for de outro ano. **Valores** em reais ("R$ 199,00"). **Formas de pagamento** com as palavras da tela: Pix, boleto, cartão.

### Empresa

| Ação | Resumo | Detalhe |
| --- | --- | --- |
| `empresa.solicitar_criacao` | Pediu a criação da empresa | subdomínio · "pelo Admin" |
| `empresa.dados_fiscais` | Mudou os dados fiscais | os campos que mudaram, pelo nome da tela ("razão social, endereço"), sem o valor · motivo |
| `empresa.mudar_plano` | Mudou o plano | "Essencial → Profissional" · "a partir de 01 nov" · motivo |
| `empresa.mudar_plano_recusado` | Não mudou o plano: a empresa passa do limite | o plano pedido · o que passa do limite, como gravado |
| `empresa.desfazer_mudanca_plano` | Desfez a mudança de plano | o plano que estava agendado |
| `empresa.mudar_ciclo` | Mudou o ciclo de cobrança | "Mensal → Anual" · "a partir de 01 nov" · motivo |
| `empresa.desfazer_ciclo` | Desfez a mudança de ciclo | o ciclo que estava agendado |
| `empresa.pausar` | Pausou a assinatura | o período da pausa ("de 01 dez a 28 fev") · motivo |
| `empresa.desistir_pausa` | Desistiu da pausa | as faturas novas (`FAT-…`) |
| `empresa.voltar_pausa` | Voltou da pausa | a fatura gerada (`FAT-…`) |
| `empresa.desfazer_cancelamento` | Desfez o cancelamento | as faturas novas (`FAT-…`) |
| `empresa.virar_cancelada` | Cancelamento entrou em vigor | "dados guardados até 05 mar" (`AUD-08`) |
| `empresa.avisar_apagamento` | Avisou que os dados serão apagados | "apaga em 05 mar" |
| `empresa.apagar` | Apagou os dados da empresa | vazio |
| `empresa.em_teste` | Começou o teste | motivo, se houver |
| `empresa.ativa` | Ficou ativa | a fatura paga que ativou (`FAT-…`), se o evento a tiver · motivo |
| `empresa.inadimplente` | Ficou inadimplente | a fatura em atraso (`FAT-…`), se o evento a tiver · motivo |
| `empresa.suspensa` | Ficou suspensa | a fatura em atraso (`FAT-…`), se o evento a tiver · motivo |
| `empresa.pausada` | Ficou pausada | motivo, se houver |
| `empresa.cancelada` | Ficou cancelada | motivo, se houver |

Continuam com o texto que já têm: `empresa.criar` ("Criou a empresa"), `empresa.cancelar` ("Cancelou a empresa"), `empresa.reativar` ("Reativou a empresa").

### Fatura da assinatura

O código da fatura vai sempre no começo do detalhe. Na fatura, o valor é o da fatura depois da mudança.

| Ação | Resumo | Detalhe |
| --- | --- | --- |
| `fatura_assinatura.criar` | Gerou a fatura | "FAT-2209 · R$ 199,00 · vence 10 nov" |
| `fatura_assinatura.pagar` | Registrou o pagamento da fatura | "FAT-2209 · R$ 199,00" · forma (Pix, boleto, cartão), se o evento a tiver |
| `fatura_assinatura.cancelar` | Cancelou a fatura | "FAT-2209 · R$ 199,00" · motivo |
| `fatura_assinatura.substituir` | Substituiu a fatura | "FAT-2209 → FAT-2215", se o evento tiver a nova; senão o código e o valor · motivo |
| `fatura_assinatura.atrasar` | Fatura ficou em atraso | "FAT-2209 · R$ 199,00 · venceu 10 nov" |
| `fatura_assinatura.emitir_cobranca` | Emitiu a cobrança | "FAT-2209" · forma (Pix, boleto) |
| `fatura_assinatura.cancelar_cobranca` | Cancelou a cobrança | "FAT-2209" · motivo |
| `fatura_assinatura.cobrar_cartao` | Cobrou no cartão | "FAT-2209 · R$ 199,00 · Visa final 4242" |
| `fatura_assinatura.cartao_recusado` | Cartão recusado | "FAT-2209 · R$ 199,00 · Visa final 4242" · o motivo do parceiro, se houver |
| `fatura_assinatura.mudar_valor` | Mudou o valor da fatura | "FAT-2209 · R$ 199,00 → R$ 149,00" · motivo |
| `fatura_assinatura.pedir_ligacao` | Pediu ligação de cobrança | "FAT-2209 · 7 dias de atraso" |
| `fatura_assinatura.regua` | Enviou lembrete de cobrança | "FAT-2209" · o marco ("3 dias antes do vencimento", "no dia do vencimento", "7 dias de atraso") · "e-mail" ou "e-mail e WhatsApp" |

### Forma de pagamento da assinatura (`PLT-13`)

| Ação | Resumo | Detalhe |
| --- | --- | --- |
| `assinatura.forma_pagamento` | Mudou a forma de pagamento | "Boleto → Cartão" |
| `assinatura.forma_ativa` | Forma de pagamento ficou ativa | a forma ("Cartão Visa final 4242", "Pix") |
| `assinatura.forma_situacao` | pelo estado novo: `pendente` "Forma de pagamento aguardando autorização", `recusada` "Forma de pagamento recusada", `ativa` "Forma de pagamento ficou ativa" | a forma · motivo, se houver |
| `assinatura.forma_encerrada` | Encerrou a forma de pagamento | a forma · motivo, se houver |
| `assinatura.cartao_guardado` | Guardou o cartão para as próximas faturas | "Visa final 4242" · a fatura paga (`FAT-…`), se o evento a tiver |

### Conta de recebimento (`FIN-04`)

| Ação | Resumo | Detalhe |
| --- | --- | --- |
| `conta_pagamento.criar` | Criou a conta de recebimento | vazio |

### Pedido de compra pelo site (`PLT-01`, `PLT-16`)

| Ação | Resumo | Detalhe |
| --- | --- | --- |
| `compra.pedido` | Recebeu um pedido de compra pelo site | subdomínio · plano · ciclo, se o evento os tiver |
| `compra.confirmar` | Pedido de compra confirmado pelo e-mail | subdomínio |
| `compra.liberar` | Liberou o pedido de compra | subdomínio · motivo |
| `compra.criar_empresa` | pelo estado novo: `criando` "Começou a criar a empresa do pedido", `pronto` "Criou a empresa pelo site" | subdomínio · "cliente que voltou" quando a regra é `PLT-16` |
| `compra.falhou` | A criação da empresa falhou | subdomínio · a mensagem da falha |
| `compra.expirar` | Pedido de compra expirou | subdomínio |
| `compra.substituir` | Pedido de compra trocado por um novo | subdomínio |

### Usuário e acesso (nas duas auditorias)

| Ação | Resumo | Detalhe |
| --- | --- | --- |
| `usuario.entrar` | Entrou | o canal ("Painel" ou "Admin"), só na plataforma |
| `usuario.entrar_falhou` | pelo motivo gravado: senha "Errou a senha"; código "Errou o código das 2 etapas"; "e-mail" "Tentou entrar com um e-mail que não existe"; "desativado" "Tentou entrar com o acesso desativado"; "convite pendente" e "sem senha" "Tentou entrar sem ter aceitado o convite"; "convite vencido" "Tentou entrar com o convite vencido"; outro "Não conseguiu entrar" | o canal, só na plataforma · "IP 177.84.x.x" |
| `usuario.destravar` | Destravou o login | o e-mail da conta, como no "Login bloqueado" |
| `usuario.criar_dono` | Criou a conta de dono da plataforma | o e-mail da conta |
| `usuario.ativar_2fa` | Ativou as 2 etapas | vazio |
| `usuario.desativar_2fa` | Desativou as 2 etapas | motivo, se houver |
| `usuario.redefinir_2fa` | Redefiniu as 2 etapas | motivo, se houver |
| `usuario.usar_codigo_recuperacao` | Entrou com um código de recuperação | vazio |
| `usuario.novos_codigos_recuperacao` | Gerou novos códigos de recuperação | vazio |
| `usuario.trocar_senha` | Trocou a senha | vazio |
| `usuario.pedir_redefinicao_senha` | Pediu para redefinir a senha | vazio |
| `usuario.redefinir_senha` | Redefiniu a senha | vazio |
| `usuario.editar_meus_dados` | Editou os próprios dados | os campos que mudaram, pelo nome da tela, sem o valor |
| `usuario.pedir_troca_email` | Pediu para trocar o e-mail de acesso | vazio, sem os endereços (`USR-12`) |
| `usuario.trocar_email` | Trocou o e-mail de acesso | vazio, sem os endereços (`USR-12`) |
| `usuario.trocar_foto` | Trocou a foto | vazio (`USR-15`) |
| `usuario.remover_foto` | Removeu a foto | vazio (`USR-15`) |
| `usuario.trocar_autenticador` | Trocou o aparelho das 2 etapas | vazio (`USR-13`) |
| `usuario.reenviar_convite` | Reenviou o convite | o nome de quem foi convidado, como no "Convidou" |
| `usuario.cancelar_convite` | Cancelou o convite | o nome de quem foi convidado |
| `usuario.reativar_convite` | Reativou o convite | o nome de quem foi convidado |

Continuam com o texto que já têm: `usuario.aceitar_convite`, `usuario.ativar`, `usuario.desativar`, `usuario.reativar`, `usuario.alterar_perfil`, `usuario.alterar_permissoes`, `usuario.bloqueado`, `usuario.convidar`, `usuario.copiar_link_convite`, `usuario.reconfirmar_2fa` e `usuario.reconfirmar_2fa_falhou`, `sessao.encerrar`, `implantacao.concluir` e os `suporte.*`.

Ação nova que não estiver nesta lista nem tiver texto próprio sai pelo texto genérico ("Criou a locação LOC-2856"). Se o genérico ficar com nome técnico ("o fatura assinatura"), o app registra o texto e pede ao produto a linha desta lista.
