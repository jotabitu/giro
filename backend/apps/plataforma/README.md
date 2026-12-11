# app `plataforma`

**Schema:** public
**Escopo:** Planos, empresas (tenants), faturas da assinatura, usuários da plataforma, acesso de suporte, implantações e chamados.
**Regras:** PLT, IMP (ver `docs/regras-de-negocio.md`)
**Telas:** Plat-*, Plataforma, Compra-*, Admin-Assinatura, Admin-Cancelar (ver `docs/telas/README.md`)

## Estrutura esperada

```
plataforma/
├── models.py       dados
├── services.py     regras e mudanças de status (único lugar que muda status)
├── selectors.py    consultas
├── api/            serializers.py, views.py, urls.py (finos)
├── tasks.py        tarefas Celery deste domínio
├── admin.py
└── tests/          test_<regra>_*.py
```

Contrato da API: `docs/api/plataforma.md` (escrito pelo arquiteto antes da implementação).

## Implementado (T-010, fase 1)

- `models.py`: `Plano` (os três do seed na migração 0005), `Empresa` (máquina de estados, `transicao_empresa`), `Dominio`, `UsoEmpresa` (resumo no public).
- `services.py`: `criar_empresa` em três passos (ADR 0040): `reservar_empresa` (empresa com `schema_pronto_em` nulo e domínio), `banco.criar_schema` (pelo alias `migracao`, no worker-banco) e `concluir_empresa` (uso, forma, auditoria, 1ª fatura, o evento abaixo e `schema_pronto_em`); a falha desfaz a reserva (`banco.desfazer_schema`). Só a tarefa da fila `banco` chama com pedido (`compra.executar_pedido_compra`, compra pública e Django Admin, que só grava o pedido por `compra.solicitar_criacao_pelo_admin`); sem pedido, o seed e os testes de um papel só rodam os três passos numa transação. Reserva é inalcançável: consultas por `Empresa.objects.prontas()`; `middleware.EmpresaProntaMiddleware` resolve o host; `privilegios` e os comandos `conceder_privilegios` e `conferir_privilegios` (deploy). `validar_criacao`, `exigir_limite`, `atualizar_uso`, `registrar_contador`, `recalcular_uso`, `registrar_passo_implantacao`, `registrar_acesso`.
- `selectors.py`: `empresa_atual`, `uso_do_plano`, `assinatura`, `com_situacao` (a ordem da tabela de situação em uma anotação SQL), `filtrar_empresas`, `contagens_das_empresas`, `detalhe_empresa`.
- `permissoes.py`: tabela do PLT-09, `pode(funcao)` e `exige_permissao(...)` (403 `PLT-09`).
- `tasks.py`: `plataforma_avisar_limite_90` (e-mail aos administradores, uma vez por item e por mês) e `plataforma_recalcular_uso` (Beat, 03:30).
- `api/`: `GET /api/plataforma/planos/`, `/empresas/`, `/empresas/{id}/` (host admin) e `GET /api/assinatura/` (host da empresa). Método de fase 2 responde 404.

## Implementado (T-070: modo suporte, PLT-07)

- `AcessoSuporte` (máquina `ativo` → `encerrado` ou `revogado`; `fim - inicio` de 15, 30 ou 60 min). Tudo do acesso roda em `schema_context(public)`, porque do host da empresa o `search_path` acharia a tabela de usuários da empresa.
- `services.py`: `abrir_acesso_suporte` (422 `PLT-07` com o suporte bloqueado; e-mail aos administradores depois do commit), `conferir_acesso_suporte` (registrada em `comum.autenticacao` no `ready()`), `sair_do_suporte`, `revogar_acesso_suporte`, `definir_bloqueio_do_suporte` (bloquear revoga os ativos na hora) e `encerrar_acessos_vencidos` (AUT-15). Cada fato vai para as duas auditorias; na da empresa, a entrada e a saída têm o ator `suporte` com o `acesso_suporte_id` (AUD-03).
- `api/suporte.py`: `POST /api/plataforma/empresas/{id}/acessos-suporte/` (função com `entrar_como_suporte`; a URL de entrada leva no fragmento o código de uso único, ver abaixo) e, no host da empresa, `GET /api/suporte/`, `POST /api/suporte/bloquear/`, `liberar/` e `acessos/{id}/revogar/` (administrador; o suporte nunca usa).
- Tarefas: `plataforma_avisar_entrada_do_suporte` e `aut_15_encerrar_acessos_de_suporte_vencidos` (Beat, a cada minuto).
- **Link de uso único** (T-525, ADR 0013, adendo de 06 dez 2026): `abrir_acesso_suporte` devolve `(acesso, codigo)` e grava só `codigo_entrada_hash`; `trocar_codigo_do_suporte` (rota `POST /api/auth/suporte/entrar/`, em `contas`) faz um `UPDATE` condicional que grava `entrada_usada_em` e `token_jti`, com eventos `suporte.link_usado` e `suporte.link_reusado` (410) nas duas auditorias. `conferir_acesso_suporte` confere o `jti` do token. Apoio dos testes: `tests/suporte.py`.

## Implementado (T-184: faturas da assinatura e conta principal)

Contrato: `docs/api/assinatura.md` ("Faturas, cobrança e régua", "De onde vem o endereço", "Tomador da fatura"); ADR 0023.

- `models.py`: `Empresa.email_cobranca`, `endereco_*`, `ciclo_proximo`, `dia_vencimento`; `FaturaAssinatura` (máquina `aberta` → `paga`, `atrasada`, `cancelada`; código `FAT-0001` por empresa, sequência `FAT-<empresa_id>` no public; uma mensalidade viva por competência; campos da nota, do tomador e do cancelamento); `FormaPagamentoAssinatura` (1:1, token do cartão cifrado, nunca na API nem na auditoria).
- `calendario.py`: `proximo_periodo`, `vencimento_seguinte` (mês sem o dia vence no último) e `descricao_da_fatura` (PLT-01, PLT-14), funções puras.
- `services.py`: `criar_empresa` cria a FAT-0001 (vence `teste_fim + 1`) e a forma vazia; `criar_fatura` (única porta), `criar_primeira_fatura`, `preco_no_ciclo`; `copiar_endereco_da_matriz` (chamado por `filiais.criar_filial`); `atualizar_pagador` (pagador na conta principal); `registrar_webhook_principal` e `processar_webhook_fatura` (baixa idempotente, consulta o parceiro, guarda o cartão só com a forma `cartao`); `gravar_tomador` (na baixa enquanto a NFS-e está desligada).
- `tasks.py`: `plataforma_processar_webhook_fatura` (tenta de novo com o parceiro fora) e `plataforma_pedir_notas_pendentes` (só conta enquanto a T-197 não existe).
- `admin.py`: faturas de todas as empresas só para leitura, com o filtro "nota pendente".
- O webhook (`financeiro/api/views.py`) procura a `ContaPagamento` pelo token; sem ela, confere o hash da conta principal (`GIRO_WEBHOOK_PRINCIPAL_TOKEN_HASH`) e grava o aviso no public.

## Implementado (T-185, parte 1: rotas da assinatura)

Contrato: `docs/api/assinatura.md`. A parte 2 (forma de pagamento e faturas) vem na branch `t-185b-forma-faturas`.

- `catalogo.py`: os textos da `PLT-11` num lugar só (`inclui` para Comparar planos, `a_mais` para o cartão do plano acima). Mudou a regra, muda só ele.
- `services.py`: `mudar_plano` (serviço único da tela e da ação da plataforma; `por=POR_EQUIPE` também muda o ciclo, valendo na próxima fatura), `mudar_plano_pela_equipe` e `desfazer_ciclo` (o "Mudar plano ou ciclo" do Admin, que desfaz o ciclo agendado até a fatura dele sair; `ciclo_agendado` diz qual e desde quando), `simular_mudanca_plano`, `desfazer_mudanca_plano`, `proxima_mensalidade`, `excede_no_plano`, `atualizar_dados_fiscais`. `pendencias_dos_modulos` devolve vazio até a T-196. Os fatos da empresa vão para as duas auditorias (`_registrar_nos_dois`), a cópia do endereço da matriz também.
- `selectors.py`: `assinatura(empresa, usuario)` com `proxima_fatura`, `plano_proximo` e, só para o administrador, `forma_pagamento`, `dados_fiscais`, `oferta` e `acoes`; `planos_da_assinatura`.
- `api/assinatura.py`: `GET assinatura/planos/`, `POST assinatura/mudanca-plano/simular/`, `POST` e `DELETE assinatura/mudanca-plano/`, `PATCH assinatura/dados-fiscais/`. Só o administrador (403 `permissao`); o suporte lê e nunca escreve (403 `PLT-07`, "O suporte não mexe na assinatura da empresa").
- `tasks.py`: `plataforma_atualizar_pagador` (dados fiscais mudados, pagador na conta principal).
- Em `comum`: `EmpresaOperando` aceita `escreve_na_suspensa` (lista explícita, conferida em teste) e `recusa_na_suspensa` (o 409 da regra no lugar do 403); `suporte_proibido` usa a `mensagem_suporte_proibido` da view; a classificação da auditoria ganhou `omitir_no_public` (dados que o apagamento limpa, `AUD-08`).

## Implementado (T-185, parte 2: forma de pagamento e faturas)

- `models.py`: na `FaturaAssinatura`, a cobrança viva (`cobranca_tipo`, Pix, linha digitável, boleto, página do cartão) e o `recibo_url` da baixa (migração `0010`); fora da auditoria.
- `services.py`: `escolher_forma_pagamento` (Pix automático pela autorização recorrente, cartão pela página do parceiro, boleto; a troca cancela a autorização, esquece o token e cancela a cobrança viva de outra forma) e `pagar_fatura` (pela forma ou por outro `meio`, sem trocar a forma; uma cobrança viva por fatura; com Pix automático e o boleto vivo emitido sem a autorização, devolve o boleto, T-298).
- `selectors.py`: `faturas_da_empresa` (sempre da empresa da requisição), `item_da_fatura`, `linha_do_teste`, `detalhe_da_fatura`.
- `api/assinatura.py`: `PUT assinatura/forma-pagamento/`, `GET assinatura/faturas/`, `GET assinatura/faturas/{codigo}/`, `POST assinatura/faturas/{codigo}/pagar/`. Com as três rotas de pagar, a lista `escreve_na_suspensa` fica completa (CA-ASS-27).
- Interface de pagamentos: `SituacaoCobranca.recibo_url` (Asaas: `transactionReceiptUrl`).

## Implementado (T-186, parte 1: estados e virada)

Contrato: `docs/api/assinatura.md` ("Transições da empresa" e "Downgrade agendado: conferência e virada"). As partes 2 (geração e emissão das faturas, cartão guardado, Pix automático autorizado) e 3 (mensagens da régua `AUT-13`) vêm nas branches `t-186b` e `t-186c`.

- `services.py`: `virar_estados` (faturas vencidas em `atrasada` em D+1, `aplicar_mudanca_agendada` e `estado_do_dia` por empresa, cada uma na sua transação, idempotente; `virar_estado_da_empresa` repete `estado_do_dia` até parar, então a virada que não rodou no D+15 leva a `ativa` ou a `em_teste` até `suspensa` numa rodada só, com um evento por passo); `transicionar_empresa` (o estado no public e o mesmo fato na empresa); `voltar_a_ativa_ao_pagar`, chamada na baixa (`_processar_fatura`): `inadimplente` ou `suspensa` sem outra atrasada, ou `em_teste` com a 1ª paga depois do fim do teste, vira `ativa` na hora. `DIAS_ATE_SUSPENDER = 15` conta do vencimento da atrasada mais antiga.
- `models.py`: `Empresa.TRANSICOES` ganhou `em_teste` → `inadimplente` (com forma e sem pagar, em D+1).
- `tasks.py`: `plataforma_virar_estados`, no Beat às 00:05.
- `comum.estados`: `refresh_from_db` passa a atualizar o status salvo, para a cópia relida salvar outros campos.

## Implementado (T-186, parte 2: geração, emissão e cartão guardado)

- `services.py`: `gerar_faturas` (Beat, 06:00), em três passos, cada fatura ou empresa na sua transação e idempotente:
  1. `gerar_fatura_do_periodo`: 5 dias antes do vencimento seguinte (`DIAS_DE_ANTECEDENCIA`), a mensalidade do período seguinte para `em_teste`, `ativa`, `inadimplente` e `suspensa`, nunca depois do `acesso_ate`. Com downgrade agendado, confere o uso de novo (`excede_no_plano`, `Empresa` e `UsoEmpresa` travados): não cabe, o agendamento cai, a fatura sai pelo plano atual, auditoria `empresa.mudar_plano_recusado` nos dois lugares e e-mail com o motivo (CA-ASS-40); cabe, a fatura sai pelo plano agendado (CA-ASS-41).
  2. `emitir_cobranca_da_fatura`: a fatura `aberta` sem cobrança que vence em até 5 dias sai pela forma: boleto (e o e-mail no dia), Pix automático pela autorização ativa (`cobranca_tipo = pix_auto`), página do parceiro para o cartão ainda não digitado. Cartão guardado espera o vencimento; sem forma, nada sai. Pix automático com a autorização pendente sai em boleto com Pix, com a linha da `PLT-13` no e-mail, e fica no boleto até o fim, mesmo autorizado depois (T-297, CA-ASS-63).
  3. `cobrar_cartao_da_fatura`: o cartão guardado no vencimento (a diferença do upgrade, na hora), pelo token decifrado só em `integracoes.pagamentos.cobrar_cartao_guardado` (ADR 0023). Recusado: `cartao_recusado_em` e mais uma tentativa; a 2ª é no dia seguinte, e com `TENTATIVAS_DO_CARTAO` (2) não há outra (CA-ASS-12).
- Diferença do upgrade com cartão guardado: `mudar_plano` agenda `plataforma_cobrar_cartao` depois do commit (tenta de novo com o parceiro fora). Nas outras formas, a diferença sai no passo 2.
- Aviso do Pix automático autorizado: o webhook da conta principal lê o aviso da autorização (`EventoWebhook.autorizacao_id`), consulta a autorização no parceiro (`consultar_autorizacao`, novo na interface) e, ativa, leva a forma a `ativa` (`assinatura.forma_ativa`). Outra situação não muda a forma e fica no resultado do aviso.
- `tasks.py`: `plataforma_gerar_faturas`, `plataforma_cobrar_cartao`, `plataforma_enviar_boleto` e `plataforma_avisar_downgrade_recusado`. Os e-mails vão para o `email_cobranca` e os administradores ativos (`destinatarios_da_cobranca`), com a marca Giro.

## Implementado (T-186, parte 3: régua da assinatura)

- `services.py`: `regua_da_assinatura` (`aut_13_regua_assinatura`, Beat 09:00, `PLT-02`): no dia exato de cada marco (`MARCOS_DA_REGUA`), `avisar_pela_regua` manda o D-3 por e-mail, o D0 e o D+3 por e-mail e WhatsApp (`responsavel_telefone`) e o D+7 por e-mail, com a tarefa de ligação (`_pedir_ligacao`: e-mail ao Dono e ao Financeiro da plataforma e o evento `fatura_assinatura.pedir_ligacao`, até a `Plat-Cobranca` da fase 2). Uma vez por marco: o evento `fatura_assinatura.regua` (`depois.marco`) é a marca. Fatura paga ou cancelada e empresa `cancelada` ficam fora (`PLT-06`).
- `mensagem_da_regua`: os textos de cada marco, com o caminho de pagar da fatura (boleto, página do cartão, cartão guardado, Pix automático, cartão recusado como na tela).

## Implementado (T-195: cancelar, pausar e apagar, `docs/api/cancelamento.md`)

- `models.py`: `MotivoCancelamento` (enum do motivo); `Empresa.pausa_inicio`, `cancelamento_pedido_em`, `aviso_apagamento_enviado_em`, `apagada_em`; transições de `pausada` e `cancelada` em `TRANSICOES`. Migração `0012_cancelar_e_pausar`.
- `calendario.py`: `datas_do_cancelamento` (acesso até o fim do teste ou do período pago; `inadimplente`, `suspensa` e `pausada` na hora; apagamento em +90 dias) e `periodo_da_pausa` (1 a 3 meses, regra do mês sem o dia), funções puras.
- `services.py`: `cancelar_assinatura`, `desfazer_cancelamento`, `pausar_assinatura`, `desistir_da_pausa` e `voltar_da_pausa`, todos com a `Empresa` travada e auditoria nos dois lugares; a fatura cancelada pelo cancelamento ou pela pausa nasce de novo no desfazer e na desistência (`_renascer`, `substituida_por`). Na virada (`virar_estados`), antes das transições da assinatura: `virar_cancelada`, `iniciar_pausa` e a volta automática. `gerar_fatura_do_periodo` não gera o período da pausa. `encerrar_forma_pagamento` (ADR 0023) quando a empresa vira `cancelada`.
- AUD-08 (ADR 0025): `avisar_apagamentos` (`aud_08_avisar_apagamento`, Beat 09:00) e `apagar_empresas` (`aud_08_apagar_empresas`, Beat 03:30), que chama `apagar_empresa`: arquivos do prefixo `<schema>/` (`comum.arquivos.apagar_arquivos_da_empresa`), o schema (`banco.apagar_schema`, o único `DROP SCHEMA`, pela `DATABASE_URL_MIGRACAO` quando existe) e o `public` (tomador nas faturas, e-mail na `atrasada`, `anonimizar_pagador` no parceiro, linhas de apoio, linha da `Empresa` só com o CNPJ). A baixa da fatura de empresa apagada só grava no `public`.
- `api/assinatura.py`: `GET`, `POST` e `DELETE /api/assinatura/cancelamento/` e `POST` e `DELETE /api/assinatura/pausa/`; `GET /api/assinatura/` com `cancelamento`, `pausa` e as ações `cancelar`, `desfazer_cancelamento`, `pausar`, `voltar_pausa` e `desistir_pausa`. Exceções do somente leitura: `escreve_na_suspensa` (cancelar) e `escreve_na_pausada` (cancelar e voltar da pausa).
- `comum.middleware.EmpresaCanceladaMiddleware`: a `cancelada` recebe 403 `empresa_cancelada` em todo pedido.

## Eventos publicados

| Evento | Quando | Dados |
| --- | --- | --- |
| `plataforma.empresa_criada` | `criar_empresa`, já no schema da empresa nova | `empresa_id`, `administrador` (`nome`, `email`, `celular`) |

## Para os outros apps

Ao criar, desativar ou reativar filial, veículo ou usuário: `exigir_limite(item)` e `atualizar_uso(item, ±1)` na mesma transação. No `ready()`, registre a contagem real com `registrar_contador(item, funcao)` (contas já registra `usuarios`).

## Implementado (T-525, planos, PR 1: o preço pela fotografia)

Contrato: `docs/api/plataforma.md` ("Preço que muda no meio do caminho"), `compra.md`, `assinatura.md`; ADR 0047, itens 1 e 2; M-1, M-2 e B-3 da Segurança no #836.

- `models.py`: `Empresa.preco_proximo_centavos` (o preço do downgrade ou do ciclo agendados, com a `CheckConstraint` `empresa_preco_proximo_com_plano_proximo`) e `PedidoCompra.preco_centavos` (migrações `0024`, com a foto das mudanças já agendadas, e `0025`, a restrição).
- `services.py`: `plano_travado` e `conferir_preco_mostrado` (lê o preço uma vez, confere com o da tela, 409 `preco_mudou`, e devolve a leitura que se grava). `mudar_plano` trava o plano, confere `confirmar_preco_centavos` (409 `valor_mudou` com `preco_novo_centavos`) e grava `preco_proximo_centavos` no agendamento, em todas as portas. A fatura da virada, o `ciclo_agendado` e `aplicar_mudanca_agendada` usam o preço agendado; a virada não aplica se a fatura divergir (`empresa.mudar_plano_divergente`). Todo lugar que limpa `plano_proximo` limpa o preço.
- `compra.py`: o pedido da compra, do painel e do Django Admin grava o preço lido com o plano travado; `executar_pedido_compra` cria a empresa com ele (pedido antigo, sem preço: o de tabela).
- `api/`: `preco_centavos` em `POST compra/pedidos/` e `POST empresas/`, `confirmar_preco_centavos` nos dois mudar plano, opcionais e inteiros estritos (`api/campos.py`, `CentavosEstritoField`). O catálogo da compra com `max-age=60`.

## Implementado (T-525, planos, PR 2: planos pelo painel)

Contrato: `docs/api/plataforma.md` ("Planos"); ADR 0047, itens 3 e 4; `PLT-21`; B-1 e B-2 da Segurança no #836.

- `models.py`: `Plano.descricao`, `inclui`, `a_mais` e `destaque`, com a restrição `plano_um_so_destaque` (migrações `0026`, que copia os textos do antigo `CATALOGO` e liga o selo no Profissional, e `0027`). `validar_texto_publico` e `limpar_texto_publico` (sem controles C0 e C1, `U+2028`, `U+2029` e bidi; NFC e sem espaços nas pontas); `validar_nome_sem_quebra` passa a chamá-lo.
- `catalogo.py`: só o `TITULO_DA_OFERTA` e `textos(plano)`, que lê os campos do plano.
- `planos.py`: `empresas_nos_planos` (o `{N}` das travas, com o plano agendado e os pedidos de compra em andamento), `travas`, `mensagem_do_preco`, `criar_plano` e `editar_plano` (trava só linhas de `Plano`, por `id`; confere o `atualizado_em` até o segundo, as travas, o último à venda e o selo; auditoria `plano.criar`, `plano.duplicar` e `plano.editar` no `public`, com `canal: "painel"`).
- `api/planos.py`: `GET planos/` (com os campos novos e `rotulos_recursos`), `POST planos/`, `GET` e `PATCH planos/{id}/`. Só o Dono escreve, com 2 etapas recentes.
- `navegacao.py`: o item `planos` ("Planos e preços", grupo "Configurar"), com `planos_e_precos` e a chave em `GIRO_TELAS_PLATAFORMA`.
- `selectors.primeiro_plano_com` olha só os planos à venda.

## Implementado (T-539: sino e avisos do painel, PLT-22 e PLT-23)

Contrato: `docs/api/plataforma.md`, "Meu perfil e sino do painel".

- `models.py`: `GrupoAvisoEquipe` (os 10 avisos da `PLT-23`, na ordem da tabela), `AvisoEquipe` (o aviso do sino, no `public`, com `chave` de idempotência por pessoa) e `PreferenciaAvisoEquipe` (só a linha da chave que a pessoa mudou; sem linha, ligada). Migração `0028`. Os avisos da equipe não usam o `notificacoes`, que é só das empresas e fica abaixo da `plataforma` (ADR 0011); a forma da API é a mesma do sino da locadora, e a regra do link interno mora em `comum.links`.
- `avisos.py`: `QUEM_RECEBE` (a coluna "Quem recebe"), `URGENTES` (compra que espera a equipe, ligar para a empresa e acesso bloqueado, que ignoram a chave), `avisar_equipe` (só a equipe `ativo` da função, menos `exceto` e quem desligou a chave), `quem_fez_no_painel` (o ator da requisição com `Ator.equipe`; o `id` de um usuário da empresa nunca conta) e um serviço por aviso, chamado de:
  - `concluir_empresa` (empresa nova; quem pediu pelo painel ou pelo Django Admin fica de fora);
  - `compra.confirmar_pedido_compra` (acima do teto) e `compra._falhar` (falha que avisa a caixa da equipe);
  - `marcar_faturas_atrasadas` (fatura atrasada, uma vez por fatura; a do teste sem forma de pagamento vira o aviso da suspensão);
  - `cobrar_cartao_da_fatura` (só na 2ª recusa);
  - `_pedir_ligacao` (D+7; o e-mail continua);
  - `transicionar_empresa` (toda entrada em `suspensa`; quem suspendeu pelo painel fica de fora);
  - `cancelar_assinatura` e `desfazer_cancelamento`;
  - `definir_bloqueio_do_suporte` (só ao bloquear);
  - `contas.dois_fatores._avisar_o_dono` (bloqueio da `PLT-08`, no painel e no Django Admin; o e-mail continua).
- `avisar_testes_acabando` e a tarefa `plataforma_avisar_teste_acabando` (Beat, 09:00): a empresa `em_teste` sem forma de pagamento e sem cancelamento cujo teste acaba nos próximos 3 dias, uma vez por empresa.
- `api/avisos.py`: `GET` e `PATCH auth/eu/avisos/`, `GET notificacoes/`, `POST notificacoes/{id}/ler/` e `POST notificacoes/ler-todas/`, para as quatro funções. Nenhum aviso manda e-mail.
- `textos.py`: as frases curtas da atividade recente do painel (`FRASES_CURTAS`), sem valor em R$.
