# Modelo de dados

**Dono:** arquiteto · **Atualizado em:** 07 out 2026 (T-006), Cliente em 09 out 2026 (T-088), troca de veículo em 10 out 2026 (T-122), assinatura em 14 out 2026 (T-183), fatura e forma de pagamento da assinatura em 16 out 2026 (T-294, pela T-185), locação com intenção de compra e venda da quitação em 03 nov 2026 (T-420, ADR 0037), referência FIPE em 05 nov 2026 (T-422, ADR 0038) · **Base:** seção "Entidades e relações" de `docs/regras-de-negocio.md` e ADRs 0001 a 0012.
**Dono:** arquiteto · **Atualizado em:** 07 out 2026 (T-006), Cliente em 09 out 2026 (T-088), troca de veículo em 10 out 2026 (T-122), assinatura em 14 out 2026 (T-183), fatura e forma de pagamento da assinatura em 16 out 2026 (T-294, pela T-185), foto do veículo em 03 nov 2026 (T-414, ADR 0036), preços por veículo em 18 nov 2026 (T-492, ADR 0041) · **Base:** seção "Entidades e relações" de `docs/regras-de-negocio.md` e ADRs 0001 a 0012.

Este documento diz, para cada uma das 25 entidades das regras, o app dono, o schema, os campos, os índices e as restrições. As entidades de apoio (que não estão na lista das regras mas são necessárias) vêm no fim de cada app. Mudança aqui passa pelo arquiteto; o backend implementa a partir daqui e do contrato do módulo em `docs/api/`.

## Convenções deste documento

- Todo model herda de `comum.ModeloBase` (`id` bigint, `criado_em`, `atualizado_em`, ADR 0009). Esses campos não são repetidos nas tabelas.
- **Tipos:** `texto(n)` = `CharField(max_length=n)`; `texto` = `TextField`; `centavos` = `CentavosField` (≥ 0); `centavos±` = `CentavosComSinalField`; `pct` = `PercentualField` (`Decimal(5,2)`); `data` = `DateField`; `momento` = `DateTimeField` em UTC; `enum` = `TextChoices` com os valores das regras; `json` = `JSONField`; `arquivo` = `FileField` no storage privado (`AUD-05`); `FK →` = `ForeignKey(..., on_delete=PROTECT)` salvo indicação.
- **Ativável** = herda `ModeloAtivavel` (`ativo`). **Código** = herda `ModeloComCodigo` (`numero`, `codigo` único). **Máquina** = herda `MaquinaDeEstados`; as transições permitidas são as das regras.
- **Origem genérica** = `origem_tipo` (enum), `origem_id` (bigint), `origem_codigo` (texto(20)), com índice `(origem_tipo, origem_id)` (ADR 0011).
- Os nomes de tabela são os padrão do Django (`<app>_<model>`).
- Os status das entidades sem seção própria nas regras seguem a tabela "Estados das entidades sem seção própria" de `docs/regras-de-negocio.md` (T-031).

## Visão geral

| # | Entidade (regras) | Model | App | Schema |
| --- | --- | --- | --- | --- |
| 1 | Plano | `Plano` | `plataforma` | public |
| 2 | Empresa (tenant) | `Empresa` | `plataforma` | public |
| 3 | Fatura da assinatura | `FaturaAssinatura` | `plataforma` | public |
| 4 | Usuário da plataforma | `Usuario` (linhas do `public`) | `contas` | public |
| 5 | Acesso de suporte | `AcessoSuporte` | `plataforma` | public |
| 6 | Filial | `Filial` | `filiais` | empresa |
| 7 | Usuário | `Usuario` (linhas da empresa) | `contas` | empresa |
| 8 | Categoria de veículo | `Categoria` | `veiculos` | empresa |
| 9 | Veículo | `Veiculo` | `veiculos` | empresa |
| 10 | Documento do veículo | `DocumentoVeiculo` | `veiculos` | empresa |
| 11 | Cliente | `Cliente` | `clientes` | empresa |
| 12 | Plano de locação especial | `PlanoEspecial` | `locacoes` | empresa |
| 13 | Locação | `Locacao` | `locacoes` | empresa |
| 14 | Vistoria | `Vistoria` | `vistorias` | empresa |
| 15 | Contrato | `Contrato` | `contratos` | empresa |
| 16 | Modelo de contrato | `ModeloContrato` | `contratos` | empresa |
| 17 | Venda | `Venda` | `vendas` | empresa |
| 18 | Conta a receber (parcela) | `ContaReceber` | `financeiro` | empresa |
| 19 | Despesa (conta a pagar) | `Despesa` | `financeiro` | empresa |
| 20 | Ordem de serviço | `OrdemServico` | `manutencao` | empresa |
| 21 | Caixa do dia | `Caixa` | `financeiro` | empresa |
| 22 | Movimento de caixa | `MovimentoCaixa` | `financeiro` | empresa |
| 23 | Lançamento bancário | `LancamentoBancario` | `financeiro` | empresa |
| 24 | Comissão | `Comissao` | `financeiro` | empresa |
| 25 | Evento de auditoria | `EventoAuditoria` | `auditoria` | public **e** empresa |
| 26 | Movimentação | `Movimentacao` | `movimentacoes` | empresa |
| 27 | Local de apoio | `LocalApoio` | `movimentacoes` | empresa |

Apoio em `comum` (os dois schemas): `Sequencia` (contadores dos códigos, ADR 0009) e `WebhookRecebido` (`provedor`, `evento_id` único, `recebido_em`, `corpo` json, `processado_em`, `resultado`; S-14).

---

## Schema public

### 1. Plano · `plataforma.Plano` · ativável

| Campo | Tipo | Observação |
| --- | --- | --- |
| `nome` | texto(40), único | Essencial, Profissional, Completo |
| `preco_mensal_centavos` | centavos | 19900, 44900, 89900 |
| `meses_cobrados_no_anual` | int | 10 (anual = 10 mensalidades) |
| `limite_veiculos` | int, nulo | nulo = sem limite (Completo) |
| `limite_filiais` | int, nulo | |
| `limite_usuarios` | int, nulo | |
| `recursos` | json (lista de enum `Recurso`) | módulos que o plano liga (`PLT-12`, ADR 0024): `locacoes_vistoria`, `contas_receber`, `contrato_digital`, `vendas_comissoes`, `manutencao_despesas`, `conciliacao`, `relatorios`, `recebimento_parceiro`, `cobranca_whatsapp`, `suporte_prioritario`. Os da empresa = estes menos o que o ramo (`ConfiguracaoEmpresa.atividade`) não pede; calculados, não guardados |
| `ordem` | int | ordem na tela `Compra-Planos` |
| `a_venda` | bool, padrão `true` | `PLT-11`: fora da venda, ninguém novo entra no plano, nem pela equipe (T-378; decisão do Produto em 08 dez 2026) |
| `descricao` | texto(120) | frase curta da `Compra-Planos` (`PLT-11`; T-525 planos, ADR 0047; antes, `catalogo.py`) |
| `inclui`, `a_mais` | json (lista de até 8 textos de até 120) | "O que inclui" e o cartão do plano acima (`PLT-11`; ADR 0047) |
| `destaque` | bool, padrão `false` | selo "Mais escolhido"; no máximo um `true` (restrição única parcial; ADR 0047) |

- `PLT-05`: preço novo vale só para assinaturas novas. Por isso a `Empresa` guarda o preço contratado; o `Plano` guarda o preço de tabela. Sem versões do plano: quem promete um preço guarda o valor (ADR 0047), e o histórico do preço é a auditoria `plano.editar`.
- Apoio: `PrecoAdicional` (`codigo` enum `filial`, `pacote_10_veiculos`, `assinatura_digital`; `preco_centavos`). Fase 2.

### 2. Empresa · `plataforma.Empresa(TenantMixin)` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `schema_name` | texto(63), único | do django-tenants; igual ao subdomínio com `_` no lugar de `-` |
| `razao_social` | texto(150) | vazio depois do apagamento (`AUD-08`, T-236) |
| `nome_exibicao` | texto(80) | cópia do nome para o painel da plataforma; vazio depois do apagamento |
| `cidade`, `uf` | texto(80), texto(2) | lista de empresas; ficam depois do apagamento |
| `responsavel_nome`, `responsavel_email`, `responsavel_telefone` | texto | contato do administrador na compra; vazios depois do apagamento |
| `email_cobranca` | texto(254) | faturas, boleto, régua da assinatura e NFS-e (`PLT-02`, `PLT-15`); nasce igual a `responsavel_email` (T-183, `docs/api/assinatura.md`); vazio depois do apagamento |
| `endereco_cep`, `endereco_logradouro`, `endereco_numero`, `endereco_complemento`, `endereco_bairro`, `endereco_cidade`, `endereco_uf` | texto, nulos | endereço da nota fiscal da assinatura (`PLT-15`, T-193); a compra não pede; copiado uma vez do endereço da filial matriz quando ela é criada (`copiar_endereco_da_matriz`, T-213), depois independente da filial; não volta a nulo, salvo no apagamento (`AUD-08`) |
| `cnpj` | texto(14), nulo, único entre as não apagadas | só dígitos, validado (`CLI-01` vale para CNPJ); restrição parcial com `apagada_em` nulo (B-02, T-236); sai (nulo) quando a última fatura da empresa apagada sai pelo prazo de guarda |
| `empresa_anterior` | FK → `Empresa`, nulo, `PROTECT` | a empresa apagada com o mesmo CNPJ, na compra de quem já foi cliente (`PLT-16`, T-236) |
| `subdominio` | texto(63), único | `motorapida` |
| `plano` | FK → `Plano` | |
| `ciclo` | enum `mensal`, `anual` | |
| `preco_contratado_centavos` | centavos | `PLT-05` |
| `plano_proximo` | FK → `Plano`, nulo | downgrade ou mudança de ciclo agendados (`PLT-04`); o downgrade é conferido na geração da fatura e aplicado no vencimento (`aplicar_mudanca_agendada`, T-213) |
| `preco_proximo_centavos` | centavos, nulo | o preço do downgrade ou do ciclo agendados, da simulação confirmada; vale na fatura da virada e vira `preco_contratado_centavos` (`PLT-05`, ADR 0047). Nulo junto com `plano_proximo` e `ciclo_proximo` |
| `ciclo_proximo` | enum `mensal`, `anual`, nulo | mudança de ciclo pela equipe, na próxima fatura (`PLT-04`, T-193) |
| `dia_vencimento` | int 1 a 31 | `PLT-01`: dia de `teste_fim + 1` (sem teste, `PLT-16`: dia da compra); muda na volta da pausa e na reativação depois do fim do período pago; na reativação com o período pago correndo, não muda (`PLT-06`, T-217) |
| `status` | enum `em_teste`, `ativa`, `inadimplente`, `suspensa`, `pausada`, `cancelada` | transições da seção "Plataforma e assinatura" |
| `teste_inicio`, `teste_fim` | data, nulos | `PLT-01` (Moto Rápida: 07 a 21 out); nulos na empresa sem teste (`PLT-16`) |
| `pausa_inicio` | data, nulo | pausa marcada: dia seguinte ao fim do período pago (`PLT-06`, T-194); agendada enquanto `ativa` |
| `pausada_ate` | data, nulo | último dia da pausa: `pausa_inicio` + 1 a 3 meses − 1 dia |
| `cancelamento_pedido_em` | momento, nulo | quando o administrador cancelou (`PLT-06`, T-194); limpo no desfazer |
| `motivo_cancelamento` | enum `preco_alto`, `faltou_funcao`, `outro_sistema`, `fechar_ou_pausar`, `outro`, nulo | `PLT-06`; não muda nada no cancelamento |
| `acesso_ate` | data, nulo | último dia de acesso com cancelamento marcado (fim do teste ou do período pago); nulo no cancelamento na hora. Cancelamento marcado = preenchido e `status` ≠ `cancelada` |
| `cancelada_em` | momento, nulo | quando o `status` virou `cancelada` |
| `apagar_em` | data, nulo | dia de `cancelada_em` + 90 dias (`AUD-08`) |
| `aviso_apagamento_enviado_em` | momento, nulo | aviso de 7 dias antes, uma vez só (`AUD-08`, T-194) |
| `apagada_em` | momento, nulo | fim do apagamento (ADR 0025); a linha fica só com o CNPJ, plano, datas, cidade e UF (`AUD-08`, opção B, T-236; `docs/api/cancelamento.md`) |
| `suporte_bloqueado` | bool | administrador bloqueou o suporte (`PLT-07`) |
| `suspensao_motivo` | enum `atraso`, `teste_vencido`, `inadimplencia`, `uso_indevido`; vazio fora da `suspensa` | por que está `suspensa` (`PLT-17`, T-525 leva 2); com `uso_indevido`, pagar não reativa (`docs/api/plataforma.md`) |
| `suspensa_em` | momento, nulo | quando virou `suspensa` (T-525 leva 2) |
| `aceita_whatsapp` | bool, padrão `false` | aceite do responsável para o WhatsApp da régua e do Cobrar (`PLT-02`, `PLT-19`, T-387; T-525 leva 2). Vem do `PedidoCompra`; a migração copia o do pedido que criou a empresa; o apagamento (`AUD-08`) volta a `false` |
| `etapa_implantacao` | enum `conta`, `marca`, `filial`, `precos`, `dados`, `primeira_locacao`, `concluida` | funil `IMP-05` |
| `etapa_implantacao_desde` | momento | "precisam de ajuda" com 3 dias |

- `auto_create_schema = True`; criação só por `plataforma.services.criar_empresa` (`Compra-Pronto`, ou Django Admin no MVP).
- Índices: `status`; `(etapa_implantacao, etapa_implantacao_desde)`; `cnpj` (comum, para achar as apagadas, `PLT-16`).
- `CAMPOS_AUDITORIA` com `omitir_no_public`: razão social, nome de exibição, endereço, e-mail de cobrança e contato do responsável vão como `{"alterado": true}` na auditoria do `public` e com o valor no schema da empresa (`AUD-08`, T-236, `docs/api/auditoria.md`). A chave `omitir_no_public` existe em `comum.classificacao` desde a T-185, que também tirou o endereço do `omitir` (antes ele não ia a nenhum dos dois schemas).
- O tenant `public` também é uma linha de `Empresa` (exigência do django-tenants); o `id` entra na claim `empresa_id` dos tokens (ADR 0013).
- Apoio: `UsoEmpresa` (1:1 com `Empresa`): `veiculos`, `filiais`, `usuarios` (int), `locacoes_total` (int), `ultimo_acesso_em` (momento, nulo), `passos_implantacao` (json `{passo: data}`), `aviso_90_enviado` (json `{item: mes}`). Resumo no `public` para a lista da plataforma e para `PLT-03`, mantido por `plataforma.services.atualizar_uso` e corrigido por tarefa noturna (contrato da plataforma).
- Apoio: `FotoMensalPlataforma` (ADR 0046, item 4; T-525 leva 1): `mes` (data, dia 1, única), `empresas_pagantes` (int), `receita_recorrente_centavos` (int), `tirada_em` (momento). Uma linha por mês, criada pela tarefa diária `plataforma.fotografar_mes` e nunca reescrita; base da taxa de cancelamento da `PLT-10`.
- Apoio: `Dominio(DomainMixin)`: `domain` único (`motorapida.girolocadoras.com.br`), `tenant` FK, `is_primary`. O tenant `public` tem `admin.girolocadoras.com.br` e `girolocadoras.com.br`.

### 3. Fatura da assinatura · `plataforma.FaturaAssinatura` · código `FAT` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `empresa` | FK → `Empresa` | |
| `tipo` | enum `mensalidade`, `diferenca_plano` | `diferenca_plano` = upgrade no meio do período (`PLT-04`, T-183) |
| `competencia` | data (dia 1 do mês) | mês do início do período |
| `periodo_inicio`, `periodo_fim` | data | período coberto (`PLT-01`) |
| `plano` | FK → `Plano` | plano cobrado (o da descrição) |
| `ciclo` | enum `mensal`, `anual` | ciclo cobrado; a descrição do anual é outra (`PLT-14`) |
| `valor_centavos` | centavos | |
| `vencimento` | data | |
| `status` | enum `aberta`, `paga`, `atrasada`, `cancelada` | regras, "Estados das entidades sem seção própria" |
| `forma` | enum `pix`, `boleto`, `cartao`, nulo | como foi paga |
| `cobranca_emitida_em` | momento, nulo | quando a cobrança foi criada no parceiro (5 dias antes, `PLT-02`) |
| `pago_em` | momento, nulo | |
| `cobranca_externa_id` | texto(60), nulo, único | id da cobrança no Asaas (conta principal) |
| `cobranca_tipo` | enum `pix`, `boleto`, `cartao_link`, vazio | a cobrança viva no parceiro, uma por fatura: o "Pagar" e o detalhe (`GET /api/assinatura/faturas/{codigo}/`, bloco `cobranca`; T-185, migração `plataforma.0010`) |
| `cobranca_pix_copia_e_cola` | texto, vazio | Pix da cobrança viva |
| `cobranca_linha_digitavel` | texto(60), vazio | boleto da cobrança viva |
| `cobranca_boleto_url` | texto(500), vazio | PDF do boleto no parceiro |
| `cobranca_url_pagina` | texto(500), vazio | página de pagamento do parceiro (cartão, ADR 0023) |
| `recibo_url` | texto(500), vazio | comprovante do parceiro, gravado na baixa pelo webhook (`PLT-14`; Asaas `transactionReceiptUrl`); o Giro não gera recibo em PDF no MVP |
| `tentativas_cartao` | int, até 2 | `PLT-02` (uma tentativa a mais, no dia seguinte) |
| `cartao_recusado_em` | momento, nulo | última recusa; alimenta a `situacao` da tela |
| `nota_situacao` | enum `processando`, `emitida`, `erro`, nulo | NFS-e da assinatura (`PLT-15`, T-193) |
| `nota_numero`, `nota_externa_id`, `nota_url` | texto, nulos | número, id no Asaas e link do PDF |
| `nota_pedida_em` | momento, nulo | |
| `motivo_cancelamento` | enum `cancelamento_assinatura`, `pausa`, nulo | por que a fatura foi cancelada (`PLT-06`, T-194) |
| `cancelada_em` | momento, nulo | |
| `substituida_por` | FK → `FaturaAssinatura`, nulo | a fatura que nasceu de novo no desfazer do cancelamento ou na desistência da pausa |
| `tomador_razao_social`, `tomador_cnpj` | texto(150), texto(14), nulos | tomador como foi na nota, ou na baixa sem nota; gravado uma vez por `gravar_tomador` e imutável (`PLT-14`, T-236) |
| `tomador_endereco` | json, nulo | endereço do tomador no formato do endereço da filial |
| `tomador_gravado_em` | momento, nulo | |
| `email_cobranca` | texto(254), vazio | só na fatura `atrasada` de empresa apagada, até a baixa (`AUD-08`, T-236) |

- Restrição: única por `(empresa, competencia)` quando `tipo = mensalidade` e `status <> cancelada`.
- A 1ª fatura nasce em `criar_empresa` (`aberta`, vencimento `teste_fim + 1`, `PLT-01`); estender o teste move o vencimento e o período.
- Cancelar e pausar (`docs/api/cancelamento.md`) cancelam a fatura `mensalidade` do período seguinte ainda não paga; desfazer cria outra igual, `aberta`, com código novo, e a cancelada aponta para ela.
- Índices: `(status, vencimento)` para a régua `AUT-13`.
- Cobrança viva (T-185): pagar pelo mesmo meio reaproveita a cobrança; por outro meio, a antiga é cancelada no parceiro antes, e os campos `cobranca_*` passam à nova. A emissão 5 dias antes (`PLT-02`, T-186) grava pelos mesmos campos.
- `CAMPOS_AUDITORIA`: `omitir` o tomador, o `email_cobranca`, os `cobranca_*` e o `recibo_url` (dados para pagar só na resposta ao administrador, item 8 da segurança na T-189); `inteiro` o `codigo`. `REGRA_TRANSICAO` = `PLT-14`, categoria financeiro.

### 4. Usuário da plataforma · `contas.Usuario` no schema public

O mesmo model do item 7 (ADR 0008). No `public`: `funcao_plataforma` enum `dono`, `suporte`, `financeiro`, `sucesso` (`PLT-09`) obrigatório, `perfil` nulo, 2FA sempre obrigatório (`PLT-08`).

### 5. Acesso de suporte · `plataforma.AcessoSuporte` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `usuario` | FK → `contas.Usuario` (public) | quem entrou |
| `empresa` | FK → `Empresa` | |
| `motivo` | texto | obrigatório |
| `chamado` | FK → `Chamado`, nulo | |
| `permissao` | enum `ver`, `ver_editar` | |
| `inicio`, `fim` | momento | `fim - inicio` ∈ {15 min, 30 min, 1 h} |
| `encerrado_em` | momento, nulo | |
| `status` | enum `ativo`, `encerrado`, `revogado` | `encerrado` = prazo acabou ou o suporte saiu; `revogado` = administrador bloqueou |
| `codigo_entrada_hash` | texto (SHA-256), nulo | hash do código de uso único do link de entrada; nulo nos acessos de antes de 06 dez 2026 (ADR 0013, adendo) |
| `entrada_usada_em` | momento, nulo | quando o link virou sessão; preenchido uma vez só |
| `token_jti` | texto, nulo | `jti` do único token de suporte válido do acesso |

- Restrição: `CHECK (fim > inicio)`; `codigo_entrada_hash` único onde não é nulo. Índices: `(status, fim)` para `AUT-15` (a cada minuto); `(empresa, inicio DESC)`.

### Apoio do public

| Model | App | Campos principais |
| --- | --- | --- |
| `ContaPagamento` | plataforma | `empresa` (1:1), `provedor` enum `asaas`, `conta_externa_id` único, `id_cifra` (UUID, ADR 0014), `chave_api_cifrada` (`CampoCifrado` com `GIRO_CHAVE_SEGREDOS`, decifrada só em `integracoes/pagamentos/`, ADR 0014), `webhook_token_hash` único, `status` enum `pendente`, `aprovada`, `recusada`. O webhook chega no `public`, acha a empresa pelo token e só então entra no schema dela (ADR 0007). |
| `FormaPagamentoAssinatura` | plataforma | `empresa` (1:1), `forma` enum `cartao`, `pix_automatico`, `boleto`, nulo; `status` enum `pendente`, `ativa`, `recusada`; `cliente_externo_id` (pagador na conta principal), `autorizacao_externa_id` (Pix automático), `id_cifra` (UUID), `cartao_token_cifrado` (`CampoCifrado`, ADR 0014 e 0023, nunca sai na API nem na auditoria), `cartao_bandeira`, `cartao_final` (4 dígitos). Trocar de forma cancela a autorização do Pix, apaga o token, a bandeira e o final na linha travada e cancela no parceiro a cobrança viva de outra forma (T-183, T-185). Transições do `status` (`PLT-13`): `pendente` → `ativa` ou `recusada`; `ativa` → `pendente` ou `recusada`; `recusada` → `pendente` ou `ativa`. Auditoria omite `cartao_token_cifrado`, `cliente_externo_id` e `autorizacao_externa_id`; o evento `assinatura.forma_pagamento` leva só a forma antiga e a nova. |
| `PrecoFipe` | plataforma | T-422, ADR 0038: `tipo` enum `moto`, `carro`; `codigo_fipe` texto(10); `ano_codigo` texto(10); `referencia_codigo` texto(6) ("339"); `referencia_mes` data (dia 1); `valor_centavos` centavos, nulo (a FIPE não tem preço no mês, 404); `modelo_nome` texto(120); `ano_nome` texto(30); `marca_id`, `modelo_id` int nulos (preço pedido pelo modelo); `consultado_em`. Único `(tipo, codigo_fipe, ano_codigo, referencia_codigo)`. Dado público da FIPE, sem nada de empresa; só `plataforma.services` escreve. |
| `AnosFipe` | plataforma | T-422: `tipo`; `chave` texto(30) (o código FIPE ou `marca_id/modelo_id`); `anos` json `[{code, name}]`; `consultado_em`. Único `(tipo, chave)`; renovado a cada 6 meses. |
| `RodadaFipe` | plataforma | T-422: `referencia_codigo` texto(6) único; `referencia_mes` data; `aberta_em`, `concluida_em` nulo; `pedidos` int; `dia_dos_pedidos` data nula e `pedidos_no_dia` int (o orçamento do dia); `avisado_em` data nula (aviso do dia 15); `parada_ate` momento nulo (o 429); `ultimo_erro` texto(200), sem placa nem dado de empresa. |
| `Chamado` | plataforma | `numero` (#1042), `empresa` FK, `assunto`, `status`, `responsavel` FK usuário. Fase 2. |
| `Convite` | contas | ver item 7 (serve aos dois schemas). |

---

## Schema da empresa

### 6. Filial · `filiais.Filial` · ativável

| Campo | Tipo | Observação |
| --- | --- | --- |
| `nome` | texto(80), único | Filial Centro |
| `nome_curto` | texto(30), vazio | `FIL-01`: no seletor, nas listas curtas e no resumo de Configurações; vazio = vale o nome. Seed Filial Centro = "Centro" (T-201) |
| `cnpj` | texto(14), nulo | |
| `inscricao_estadual`, `inscricao_municipal` | texto(20), nulo | |
| `telefone`, `whatsapp`, `email` | texto(13), texto(13), email; nulos | contato da filial |
| `preco_litro_centavos` | centavos, nulo | preço da bomba usado no acerto (`DEV-01`); seed Filial Centro = 550 |
| `endereco` | campos `cep`, `logradouro`, `numero`, `complemento`, `bairro`, `cidade`, `uf` | |
| `matriz` | bool | |
| `horario` | json: `{seg..dom: [{abre, fecha}]}`, até 2 intervalos por dia | `LOC-11`; formato em `docs/api/filiais.md` |
| `fuso` | texto, fixo `America/Sao_Paulo` | |
| `excluido_em`, `excluido_por` | data e hora, nulo; FK → `contas.Usuario`, nulo, `PROTECT` | `FIL-07` (T-537): a filial inativa e nunca usada, excluída pelo administrador; fica guardada e some de tudo para a locadora |

- `nome` único com `Lower(nome)`, só entre as não excluídas (`condition=Q(excluido_em__isnull=True)`, `FIL-07`: o nome fica livre).
- Managers (T-537): `objects` (padrão) sem as excluídas, `ativos` sem elas, `todas` com elas; o `_base_manager` sem filtro. `CHECK (excluido_em IS NULL OR (NOT ativo AND NOT matriz))`. O uso que impede excluir vem dos contadores `uso_<tipo>` no alvo `filiais.Filial` (ADR 0015), um por FK de outro app (`docs/api/filiais.md`, "O que conta como uso"). Sem status de rascunho, sem gerente como campo, vagas, centro de custo, tabela de preço ou conta de recebimento (`FIL-01`, `FIL-02`, `FIL-04`).
- Restrições: no máximo uma matriz (`UniqueConstraint(fields=["matriz"], condition=Q(matriz=True))`); a última filial ativa não pode ser desativada (serviço). `PLT-03` checado no serviço de criação.
- Apoio: `FeriadoFilial` (ativável): `filial` FK, `data`, `nome` texto(80), `origem` enum `nacional`, `local`. Único `(filial, data)` quando ativo (`FIL-03`, `LOC-11`).
- Apoio: `UsuarioFilial` (`usuario` FK → `contas.Usuario` CASCADE, `filial` FK) único por `(usuario, filial)` (`USR-07`, ADR 0008).

### 7. Usuário · `contas.Usuario(AbstractBaseUser)` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `nome` | texto(120) | |
| `email` | email, único no schema (`Lower(email)`) | login (`USERNAME_FIELD`) |
| `celular` | texto(13), nulo | |
| `perfil` | enum `administrador`, `gerente`, `vendedor`, `vistoriador`, `financeiro`, nulo | só no schema da empresa |
| `funcao_plataforma` | enum `dono`, `suporte`, `financeiro`, `sucesso`, nulo | só no `public` |
| `permissoes_extras` | `ArrayField(enum)` `aprovar_desconto`, `cancelar_contrato`, `relatorios_todas_filiais` | `USR-03` |
| `status` | enum `convite_pendente`, `ativo`, `desativado` | `USR-01`, `USR-04`; convite vencido continua `convite_pendente` e conta no limite |
| `is_active` | propriedade = `status == ativo` | |
| `is_staff` | bool | acesso ao Django Admin |
| `exige_2fa` | **propriedade**, não é coluna | derivada do schema, do perfil, de `exige_2fa_todos` e de dispositivo ativo (ADR 0013) |
| `tentativas_erradas`, `bloqueado_ate` | int, momento nulo | `USR-06`, `PLT-08` |
| `ultimo_acesso` | momento, nulo | |
| `apelido` | texto(30), vazio | "Primeiro nome ou apelido" (T-538, `docs/api/perfil.md`) |
| `forma_de_tratamento` | enum `feminino`, `masculino`, vazio | escolhida pela pessoa; ajusta o nome do perfil no menu (T-538 · 2, B) |
| `foto` | arquivo privado, vazio | 256 × 256 JPG, link assinado de 15 min (T-538) |
| `tema` | enum `claro`, `escuro`, `sistema`; padrão `claro` | aparência por pessoa (T-538) |
| `senha_trocada_em` | momento, nulo | troca, redefinição e aceite do convite (T-538) |

- `CHECK ((perfil IS NULL) <> (funcao_plataforma IS NULL))`.
- 2FA: dispositivos do `django_otp` (TOTP e códigos de recuperação).
- Contam no limite do plano: `status IN (convite_pendente, ativo)` (`USR-01`, `USR-04`).
- Apoio `Sessao` (ADR 0014): `usuario` FK, `tipo` enum `desktop`, `celular`, `aparelho`, `ip`, `ultimo_uso`, `expira_em`, `revogada_em` nulo, `revogada_por` FK nulo, `motivo_revogacao`, `cidade` texto(80) vazio (ADR 0048, T-538). Índice `(usuario, revogada_em)`. Claim `sid` nos tokens.
- Apoio `TrocaEmail` (T-538, `docs/api/perfil.md`): `usuario` FK CASCADE, `email_novo`, `token_hash` único, `sessao` FK nulo SET_NULL, `expira_em` (+1 hora), `confirmada_em` e `cancelada_em` nulos; um pedido em aberto por usuário (único parcial).
- `notificacoes.PreferenciaAviso` (T-538): `usuario` FK CASCADE, `grupo` enum `parcela_atrasada`, `aprovacao_pedida`, `manutencao_chegando`, `documento_vencendo`, `resumo_do_dia`, `ligado` bool; único `(usuario, grupo)`; sem linha vale o padrão.
- Apoio `Convite`: `usuario` FK CASCADE, `token_hash` único, `enviado_whatsapp` bool (sempre sai por e-mail; WhatsApp quando há celular), `expira_em` (+7 dias), `aceito_em` nulo, `enviado_por` FK.

### 8. Categoria de veículo · `veiculos.Categoria` · ativável

> **Desde a ADR 0043 (26 nov 2026):** guardada sem uso. Nenhuma tela, API ou regra nova lê ou grava a categoria, o `PrecoCategoria`, o `PlanoCompra` nem o `PlanoEspecial`; só as locações de antes da ADR 0041 os leem. O moto ou carro é do veículo (`Veiculo.tipo_veiculo`). Nada se apaga.
>
> **Desde a ADR 0041 (18 nov 2026):** a categoria é o "Tipo de veículo" (nome e moto ou carro). Nenhuma locação, ficha ou Frota lê preço dela. `PrecoCategoria` fica, sem ser apagado, só como modelo de preço do cadastro, da importação e do assistente; a `filial` deixa de ter efeito no preço. O preço é do veículo (9b).

| Campo | Tipo | Observação |
| --- | --- | --- |
| `nome` | texto(60) | Urbana 110–125 |
| `tipo_veiculo` | enum `moto`, `carro` | define a CNH exigida (`CLI-02`) |
| `filial` | FK → `Filial`, nulo | nulo = vale para a empresa toda; preenchido = preço da filial |

- Único: `(nome, filial)` (com `nulls_distinct=False`).
- Preço com histórico (`LOC-15`), apoio **`PrecoCategoria`**: `categoria` FK, `vigente_desde` data, `diaria_centavos`, `semanal_centavos`, `mensal_centavos`, `caucao_centavos`, `alterado_por` FK. Único `(categoria, vigente_desde)`. O preço vigente numa data é o de maior `vigente_desde <= data` (Moto Rápida: Street semanal 29940 até 30 set, 32900 a partir de 01 out).
- Apoio `Extra`: `nome` (capacete extra, baú), `valor_centavos`, `cobranca` enum `por_periodo`, `unica`, ativável (`LOC-02`).

### 9. Veículo · `veiculos.Veiculo` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `placa` | texto(7), único | maiúscula, sem hífen; `VEI-01` |
| `chassi` | texto(17), único | `CHECK (char_length(chassi) = 17)`; único em qualquer estado (`VEI-01`) |
| `renavam` | texto(11), nulo | |
| `marca`, `modelo` | texto(40), texto(60) | Honda, CG 160 Fan |
| `ano_fabricacao`, `ano_modelo` | int | |
| `cor` | texto(30) | |
| `combustivel` | enum `gasolina`, `etanol`, `flex`, `diesel`, `eletrico`, `hibrido`, nulo | `VEI-08` (T-247); nulo nos veículos de antes |
| `km_atual` | int ≥ 0 | só sobe (`VEI-01`); muda por serviço |
| `capacidade_tanque_litros` | `Decimal(5,1)`, nulo | base do combustível no acerto (`DEV-01`); seed PNB7C04 = 16.0 |
| `tipo_veiculo` | enum `moto`, `carro`, sem default | rótulo "Veículo"; decide a CNH (`CLI-02`), a vistoria (`VIS-01`) e os filtros (ADR 0043) |
| `categoria` | FK → `Categoria`, nulo, `PROTECT` | dado antigo (ADR 0043): nulo nos veículos novos, fora da API; lido só pela troca das locações antigas com plano especial |
| `filial` | FK → `Filial` | |
| `status` | enum `disponivel`, `reservado`, `alugado`, `em_manutencao`, `indisponivel`, `a_venda`, `vendido`, `baixado`, `em_movimentacao` | transições da seção "Veículos" (`REGRA_TRANSICAO` = `VEI`); `em_movimentacao` pela T-286 (`MOV-03`) |
| `motivo_status` | texto, nulo | bloqueio, baixa |
| `valor_compra_centavos` | centavos, nulo | valor contábil (`FIN-13`) |
| `data_compra` | data, nulo | ficha do veículo |
| `valor_venda_centavos` | centavos, nulo | `VEN-01` |
| `referencia_fipe_centavos` | centavos, nulo | só exibição |
| `entrou_na_frota_em` | data | base de `VEI-06` |
| `km_ultima_manutencao`, `data_ultima_manutencao` | int, data, nulo | `MAN-05` |
| `potencia_cv` | smallint, nulo, `CHECK 1..999` | `VEI-09` (T-421); 0 do documento fica nulo |
| `cilindrada_cc` | smallint, nulo, `CHECK 1..9999` | `VEI-09` |
| `especie` | enum `passageiro`, `carga`, `misto`, `competicao`, `tracao`, `especial`, `colecao`, nulo | `VEI-09` (CTB, art. 96) |
| `tipo_documento` | texto(30), vazio | `VEI-09`, o "tipo" do CRLV-e ("Motocicleta"); o nome evita colidir com `tipo_veiculo` (moto ou carro) |
| `carroceria` | texto(30), vazio | `VEI-09`; "NÃO APLICAVEL" fica vazio |
| `lotacao` | smallint, nulo, `CHECK 1..99` | `VEI-09`, pessoas com o motorista |
| `peso_bruto_kg` | int, nulo, `CHECK > 0` | `VEI-09`; o documento traz toneladas |
| `numero_motor` | texto(21), vazio | `VEI-09`; só administrador e gerente veem |
| `observacoes_crlv` | texto(500), vazio | `VEI-09`; só administrador e gerente veem; alienação é só informação |
| `rastreador_numero` | texto(20), vazio | `VEI-09`, fora do documento |
| `rastreador_empresa` | texto(60), vazio | `VEI-09` |
| `anotacoes` | texto(500), vazio | `VEI-09`, da locadora; a leitura nunca preenche nem apaga |
| `fipe_codigo` | texto(10), vazio | T-422, ADR 0038: "811134-0" |
| `fipe_ano_codigo` | texto(10), vazio | "2017-5", resolvido pelo ano do modelo e o combustível |
| `fipe_marca_id`, `fipe_modelo_id` | int, nulo | ids da Parallelum, da linha do catálogo escolhida ou casada |
| `fipe_versao` | texto(120), vazio | nome da versão na FIPE |
| `fipe_ano_nome` | texto(30), vazio | "2017 Flex" (ADR 0038, revisão de 21 dez 2026) |
| `fipe_situacao` | enum `sem_versao`, `escolher_versao`, `aguardando`, `ok`, `nao_encontrado`, padrão `sem_versao` | |
| `fipe_versoes` | json, `[]` | até 5 candidatas `{marca_id, modelo_id, versao}` |
| `referencia_fipe_mes` | data, nula | dia 1 do mês do preço |
| `referencia_fipe_origem` | enum `fipe`, `manual`, nulo | dono do `referencia_fipe_centavos` |

- Índices: `(filial, status)`, `(filial, tipo_veiculo)` (ADR 0043), `categoria`.
- `CHECK veiculo_tipo_valido`: `tipo_veiculo IN ('moto', 'carro')`.
- Campos FIPE (T-422, ADR 0038): uma migração, todos opcionais; os veículos antigos nascem `sem_versao`. Só `veiculos.services` escreve (cadastro, editar, `POST .../fipe/` e `aplicar_referencias_fipe`). Índice parcial `(fipe_situacao)` com `fipe_situacao <> 'ok'` (filtro da Frota e pendências da rotina). `CHECK (fipe_codigo = '' OR fipe_codigo ~ '^[0-9]{6}-[0-9]$')`. `CAMPOS_AUDITORIA`: os campos FIPE entram como `inteiro`, menos os que a rotina grava (valor, mês, origem e situação vindos dela não geram evento).
- Campos da `VEI-09` (T-421): todos opcionais, uma migração só, sem dado novo nos veículos antigos (texto vazio ou nulo); só o QXA-4B21 do seed os preenche. Nenhum entra em índice nem muda status. `CAMPOS_AUDITORIA`: `inteiro` para todos, inclusive `numero_motor` e `observacoes_crlv` (a auditoria da empresa é lida só por administrador, `AUD-01`).
- Transições extras de T-031: `vendido` → `a_venda` (venda cancelada, `VEN-07`) e `vendido` → `indisponivel` (recompra numa troca: o serviço acha o veículo pelo chassi e reaproveita o cadastro, `VEI-07`).
- Apoio `HistoricoStatusVeiculo`: `veiculo` FK, `de`, `para`, `em` momento, `origem` genérica, `por` FK nulo. Base de `VEI-06` (ocupação). Índice `(veiculo, em)`.
- Apoio `LeituraKm`: `veiculo`, `km`, `lido_em`, `origem` genérica (vistoria, OS, correção), `motivo` (correção para baixo, `APR-06`).
- Apoio `TransferenciaVeiculo`: `veiculo`, `filial_origem`, `filial_destino`, `em`, `por` (`VEI-04`), origem genérica nula (`movimentacao` na transferência pela chegada, `MOV-06`, T-286).

### 9b. Preços do veículo · `veiculos.PlanoVeiculo`, `RegrasVeiculo`, `CustosVeiculo`, `PlanoCompraVeiculo`, `HistoricoPrecoVeiculo`

T-492, `VEI-12` a `VEI-17`, ADR 0041 (campos, `CHECK`, únicos e enums completos estão lá, item 1).

- `PlanoVeiculo` (ativável): `veiculo` FK, `tipo` enum `diaria`, `semanal`, `mensal`, `entregador`, `outro`, `nome` texto(40), `periodo` enum `dia`, `semana`, `mes`, `ligado`, `valor_centavos`, `como_paga` enum, `formas_aceitas` array de `pix`, `boleto`, `cartao`, `dinheiro`, `caucao_centavos` nulo, `caucao_parcelas` 1..12, `franquia_km` nulo (livre), `prazo_minimo_periodos` nulo. Preço agendado: `valor_agendado_centavos`, `caucao_agendada_centavos`, `agendado_para` (lido por data; consolidado pelo Beat às 00:05). Únicos parciais `(veiculo, tipo)` fora do `outro` e `(veiculo, lower(nome))` no `outro`, com `ativo`.
- `RegrasVeiculo` (1:1): `km_excedente_centavos`, `dia_atraso_centavos`, `multa_minima_centavos` (`LOC-12`), `desconto_sem_aprovacao_pct` (5.00), `prazo_devolucao_caucao_dias` nulo.
- `CustosVeiculo` (1:1): manutenção, seguro e rastreador por mês, `ipva_ano_centavos`, `revenda_estimada_centavos` nulo, `ocupacao_esperada_pct` nulo. Valor de venda = `Veiculo.valor_venda_centavos`; pago na moto = compra + despesas (calculado).
- `PlanoCompraVeiculo` (1:1): `ligado`, `periodicidade` enum `diaria`, `semanal`, `quinzenal`, `mensal`, `parcelas` 2..1000, `entrada_centavos`, `juros_mes_pct`, `modo` enum `calcular`, `digitar`, `parcela_moto_centavos`, `adicional_centavos`, `caucao_centavos`.
- `HistoricoPrecoVeiculo` (imutável): `veiculo`, `em`, `por` nulo, `origem`, `alvo`, `alvo_id`, `alvo_nome`, `campo`, `de`, `para` json, `lote` UUID. Índice `(veiculo, em)`.
- Sem plano ligado: aviso `aviso_preco` em qualquer status (recusa Nova locação, troca e colocar à venda, 409 `VEI-15`) e, se estava `disponivel`, com `motivo_status` "Sem preço · ligue um plano", pelo serviço (`VEI-15`).

### 9a. Foto do veículo · `veiculos.FotoVeiculo` · ativável

T-414, `VEI-10`, ADR 0036. A galeria do veículo (fotos de cadastro, para a ficha e o catálogo). Não se mistura com `vistorias.FotoVistoria`.

| Campo | Tipo | Observação |
| --- | --- | --- |
| `veiculo` | FK → `Veiculo`, `related_name="fotos"` | |
| `arquivo` | arquivo, `max_length=200` | JPG ou PNG reprocessado sem metadados (`comum.arquivos.sem_metadados`); grave a linha antes do arquivo (o caminho leva o id) |
| `formato` | enum `jpg`, `png` | do conteúdo, para a extensão do nome baixado |
| `ordem` | smallint ≥ 1 | ordem de envio, sequencial por veículo (maior `ordem` entre ativas e inativas + 1); a troca herda a da antiga |
| `capa` | bool, padrão `false` | uma por veículo entre as ativas |
| `enviada_por` | FK → `Usuario`, nulo | nulo só em dado sem pessoa |
| `enviada_em` | momento | `relogio.agora()` no envio |
| `substituida_por` | FK → `FotoVeiculo`, nulo, `related_name="+"` | na foto antiga de uma troca |
| `apagada_por` | FK → `Usuario`, nulo | quem apagou (o quando é o `atualizado_em`; o evento de auditoria guarda os dois) |
| `variante_cartao`, `variante_grande` | arquivo, nulo | T-483, ADR 0045, item 8: JPEG recodificado do zero (640 e 1600 px no lado maior), sem metadados, gerado por tarefa Celery; o original não muda |
| `variantes_em` | momento, nulo | quando as variantes foram geradas |

- Restrições: único parcial `(veiculo)` com `ativo AND capa` (`foto_veiculo_uma_capa`); único parcial `(veiculo, ordem)` com `ativo` (`foto_veiculo_ordem_ativa`). O limite de 20 ativas é do serviço, com `select_for_update` no veículo.
- Índice `(veiculo, ativo, ordem)`. Exibição: `ORDER BY capa DESC, ordem`.
- `ativo = False` em dois casos: apagada (`apagada_por` preenchido) e substituída (`substituida_por` preenchido). O arquivo nunca sai (`ArmazenamentoPrivado.delete` recusa), salvo no apagamento da empresa pelo prefixo (`AUD-08`).
- Só `veiculos.services` escreve (enviar, trocar, apagar, usar como capa). Outros apps leem por `veiculos.selectors.galeria(veiculo)` (catálogo, T-418).

### 10. Documento do veículo · `veiculos.DocumentoVeiculo` · ativável

| Campo | Tipo | Observação |
| --- | --- | --- |
| `veiculo` | FK → `Veiculo` | |
| `tipo` | enum `crlv`, `ipva`, `seguro`, `rastreador` | |
| `validade` | data | |
| `arquivo` | arquivo, nulo | |
| `alerta_enviado_em` | momento, nulo | idempotência de `AUT-06` |
| `exercicio` | int, nulo | ano do licenciamento, só no `crlv` (lido do CRLV-e, `VEI-08`, T-247) |

- Índice `(validade)` filtrado por `ativo`. Renovar = novo documento e o antigo `ativo=False`. Único `(veiculo, tipo)` quando `ativo`.

### 11. Cliente · `clientes.Cliente` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `tipo` | enum `pf`, `pj` | |
| `nome` | texto(150) | nome ou razão social |
| `documento` | `CampoCifrado` | CPF ou CNPJ, só dígitos (ADR 0014) |
| `documento_hash` | `CampoHashBusca`, **único** | HMAC do documento normalizado; unicidade e busca exata (`CLI-01`) |
| `id_cifra` | UUID, único, imutável | entra no dado associado da cifra (ADR 0014) |
| `nascimento` | data, nulo | PF |
| `celular`, `email` | texto(13), email | |
| `profissao` | texto(80), nulo | |
| `cnh_numero` (`CampoCifrado`) + `cnh_hash` (índice), `cnh_categoria`, `cnh_validade`, `cnh_primeira_habilitacao` | cifrado, hash, texto(3), data, data | do PF ou do condutor responsável na PJ (`CLI-02`) |
| `responsavel_nome`, `responsavel_cpf` (`CampoCifrado`) + `responsavel_cpf_hash` (índice), `responsavel_celular` | texto, cifrado, hash, texto(13); nulos | PJ |
| endereço | `cep`, `logradouro`, `numero`, `complemento`, `bairro`, `cidade`, `uf` | |
| `referencia_nome`, `referencia_parentesco`, `referencia_telefone` | texto | |
| `status` | enum `incompleto`, `ativo`, `bloqueado`, `inativo` | |
| `bloqueio_motivo` | enum `atraso`, `manual`, nulo | `CLI-05`: só `atraso` desbloqueia sozinho |
| `bloqueio_desde`, `bloqueio_descricao` | momento, texto; nulos | `bloqueio.desde` e `bloqueio.descricao` do contrato |
| `consentimento_em` | momento, nulo | LGPD |
| `anonimizado_em` | momento, nulo | `AUD-06` |
| `cliente_desde` | data | `CLI-06` |

- Índices: `status`; `Lower(nome)` para a busca por nome (`icontains`; trigram só com ADR de infraestrutura, T-088); `cnh_validade`. Busca por CPF/CNPJ é exata, pelo hash.
- `CAMPOS_AUDITORIA`: cifrados omitidos; nome, nascimento, contatos, endereço e referência mascarados (ADR 0014).
- `total_pago` e `valor_em_aberto` (`CLI-06`) são calculados por selector a partir do financeiro, não guardados.
- Apoio `DocumentoCliente`: `cliente`, `tipo` enum `cnh_frente`, `cnh_verso`, `selfie_documento`, `comprovante_residencia`, `cnh_digital` (PDF da CNH-e lido, `CLI-11`, T-247; na fase dela), `arquivo`, ativável. O cliente sai de `incompleto` quando tem os 4 ativos (`CLI-03`); com a opção A do ponto em aberto da T-247, o `cnh_digital` ativo vale pela frente e pelo verso.

### 12. Plano de locação especial · `locacoes.PlanoEspecial` · ativável

> **Desde a ADR 0041:** fora da Nova locação (o Entregador é tipo de plano do veículo); fica para as locações antigas, cadastro novo responde 410.

| Campo | Tipo | Observação |
| --- | --- | --- |
| `nome` | texto(60), único | Entregador, Mensal fidelidade |
| `periodicidade` | enum `diaria`, `semanal`, `mensal` | |
| `regra` | enum `preco_fixo`, `desconto` | `LOC-01` |
| `preco_centavos` | centavos, nulo | Entregador 27900 |
| `desconto_pct` | pct, nulo | Fidelidade 10.00 |
| `a_partir_do_periodo` | int | Fidelidade: 3 |
| `categorias` | M2M → `Categoria` | vazio = todas |
| `condicoes` | texto | km livre, troca de óleo inclusa |

- `CHECK` de que só o campo da `regra` escolhida está preenchido.

### 12a. Plano de compra · `locacoes.PlanoCompra` · ativável

> **Desde a ADR 0041:** substituído pelo `veiculos.PlanoCompraVeiculo` (9b); fica para as locações antigas, cadastro novo responde 410. `Locacao` ganha `plano_compra_veiculo`, `quinzenal` e os campos congelados do item 5 da ADR 0041.

T-420, `LOC-16`, ADR 0037 (padrão A do ponto em aberto 1). Cadastro do administrador na tela `Precos`.

| Campo | Tipo | Observação |
| --- | --- | --- |
| `nome` | texto(60), único | Compra Street 24 meses |
| `categoria` | FK → `veiculos.Categoria` | uma só |
| `periodicidade` | enum `semanal`, `mensal` | |
| `parcelas` | smallint, `CHECK 2..260` | 24 |
| `valor_parcela_centavos` | centavos, `CHECK > 0` | 119000 |
| `condicoes` | texto, vazio | |

- Mudar ou desativar não muda locação confirmada (campos congelados na `Locacao`, item 13).

### 13. Locação · `locacoes.Locacao` · código `LOC` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `filial` | FK → `Filial` | |
| `cliente` | FK → `Cliente` | |
| `veiculo` | FK → `Veiculo` | veículo atual (ver `TrechoLocacao`) |
| `periodicidade` | enum `diaria`, `semanal`, `mensal` | |
| `plano_especial` | FK → `PlanoEspecial`, nulo | |
| `inicio` | momento | |
| `fim_previsto` | momento | |
| `devolvida_em` | momento, nulo | |
| `valor_periodo_centavos` | centavos | preço congelado na assinatura (`LOC-15`) |
| `diaria_centavos` | centavos | diária da categoria congelada; base de `LOC-10` e da multa `LOC-12` |
| `caucao_centavos` | centavos | `LOC-04` |
| `desconto_pct` | pct | `LOC-03` |
| `forma_pagamento` | enum `pix`, `pix_automatico`, `cartao`, `boleto`, `dinheiro` | |
| `parcelamento_mensal` | enum `a_vista`, `quatro_semanais`, nulo | `LOC-14` |
| `status` | enum `rascunho`, `aguardando_retirada`, `ativa`, `devolucao_atrasada`, `encerrada`, `cancelada` | |
| `vistoria_saida_ok_em`, `contrato_assinado_em`, `primeiro_pagamento_em` | momento, nulo | as 3 condições para `ativa`, em qualquer ordem; depois da retirada à mão, a assinatura e o pagamento ainda se gravam e tiram a pendência (`LOC-17`) |
| `retirada_em` | momento, nulo | quando a locação virou `ativa`, nas duas formas (`LOC-17`, T-451) |
| `retirada_a_mao` | bool | retirada pelo "Registrar retirada", antes da assinatura ou do 1º pagamento |
| `retirada_motivo` | texto(200) | o motivo informado na retirada à mão |
| `aviso_assinatura_retirada_em` | momento, nulo | a tarefa aos gerentes do contrato não assinado 7 dias depois da retirada à mão, uma vez |
| `vendedor` | FK → `contas.Usuario` | comissão `FIN-09` |
| `renovacoes` | int | `LOC-08` |
| `cancelada_em`, `motivo_cancelamento` | momento nulo, texto nulo | |
| `aprovacao_desconto` | FK → `aprovacoes.PedidoAprovacao`, nulo | |
| `km_saida` | int, nulo | gravado na vistoria de saída |
| `encerramento_antecipado_aprovado_em` | momento, nulo | `LOC-12`: segue para a devolução e termina `cancelada` |
| `multa_encerramento_centavos` | centavos, nulo | `LOC-12`, congelada na aprovação |
| `credito_encerramento_centavos` | centavos±, nulo | `LOC-12`, `LOC-13`: crédito das semanas (ou diárias) não usadas, congelado na aprovação junto com a multa; no mensal em 4 semanais, menos as parcelas que o encerramento cancela, e pode ser negativo (saldo, ADR 0009; T-111) |
| `atraso_anterior_dias`, `atraso_anterior_centavos` | int, centavos | `LOC-08`: o atraso até uma renovação feita depois do prazo, cobrado no acerto (T-111) |
| `tipo` | enum `comum`, `intencao_compra`, padrão `comum` | `LOC-16` (T-420, ADR 0037); muda só no rascunho |
| `plano_compra` | FK → `PlanoCompra`, nulo | só no `intencao_compra` |
| `compra_parcelas` | smallint, nulo | congelado na confirmação (`LOC-15`); igual a `periodos` |
| `compra_valor_parcela_centavos` | centavos, nulo | congelado na confirmação |
| `quitada_em` | momento, nulo | a quitação (`LOC-16`); com ela, `status = encerrada` |
| `encerrada_por_atraso` | bool, padrão `false` | `LOC-16`: encerramento pela locadora por atraso, sem `APR-02` |

- **Uma locação ativa por veículo:** `UniqueConstraint(fields=["veiculo"], condition=Q(status__in=["aguardando_retirada", "ativa", "devolucao_atrasada"]), name="uma_locacao_aberta_por_veiculo")`. Violação vira `Conflito` com código `LOC-03`.
- `CHECK (fim_previsto > inicio)`.
- `CHECK` do tipo (`locacao_tipo_campos`): `tipo = 'comum'` com `plano_compra`, `compra_parcelas`, `compra_valor_parcela_centavos` e `quitada_em` nulos e `encerrada_por_atraso = false`; `tipo = 'intencao_compra'` com `plano_compra` preenchido e `desconto_pct = 0`, e, fora do `rascunho`, `compra_parcelas` e `compra_valor_parcela_centavos` preenchidos. `plano_especial`, extras e `parcelamento_mensal` são recusados no serviço. `quitada_em` só com `status = encerrada`.
- Nenhum índice novo: a `AUT-02` tira o tipo `intencao_compra` na própria consulta, atendida pelo `(status, fim_previsto)`.
- Índices: `(filial, status)`, `(status, fim_previsto)` para `AUT-01`/`AUT-02`, `(cliente, filial)` (o filtro de filial da lista de Clientes, `CLI-10`, T-249; também atende a busca só por `cliente`), `veiculo`.
- Sinais `pagamento_atrasado`, `devolve_hoje`, `cancelamento_pendente` são calculados no selector (anotação), não guardados.
- `rascunho` com mais de 24 h sem uso é cancelado pela tarefa diária (sem auditoria de negócio além do evento de cancelamento).
- `aguardando_retirada` (T-410, ADR 0035): o veículo fica `reservado` desde a confirmação, com qualquer início. `ultimo_dia_retirada` (data local do `inicio` + 3) é calculado por `locacoes.selectors.ultimo_dia_retirada`, não guardado; passado esse dia, a `AUT-17` cancela a locação (`LOC-12`). O índice `(status, fim_previsto)` atende a seleção da tarefa pelo status; nenhum índice novo.
- Apoio `TrechoLocacao` (`LOC-09`): `locacao`, `veiculo`, `inicio`, `fim` nulo, `valor_periodo_centavos`, `diaria_centavos`. Único `(locacao)` com `fim IS NULL`.
- Apoio `ExtraLocacao`: `locacao`, `extra`, `quantidade`, `valor_centavos` congelado.
- Apoio `TrocaVeiculo` (`LOC-09`; `docs/api/locacoes.md`): `locacao`, `veiculo_antigo`, `veiculo_novo`, `motivo`, `status` enum `pendente`, `concluida`, `cancelada` (máquina, `transicao_troca`), `pedida_por` FK nulo. Único `(locacao)` com `status = pendente`.
  - Vistorias e conta sem FK, porque `vistorias` e `financeiro` não são referenciados por `locacoes` com FK (`vistorias` está abaixo; a conta tem origem genérica, ADR 0011): `vistoria_devolucao_id`, `vistoria_saida_id`, `conta_caucao_id` (bigint nulo).
  - Preço guardado no pedido (T-122): `valor_periodo_centavos` (sem descontos, como na locação), `diaria_centavos`, `caucao_centavos` (centavos) e `preco_do_dia` (data local da filial). A migração preenche as trocas que já existem com o preço vigente no dia em que foram pedidas.
  - Guardado na conclusão: `concluida_em`, `periodo_inicio`, `periodo_fim` (datas, nulas sem período em curso), `dias_do_periodo`, `dias_restantes` (int), `periodo_antigo_centavos`, `periodo_novo_centavos` (com os descontos do período), `ja_refeito_centavos` (int com sinal) e `diferenca_centavos` (int com sinal: positivo é cobrança, negativo é crédito).
  - Guardado no cancelamento: `cancelada_em`, `cancelada_por` FK nulo, `motivo_cancelamento`.

### 14. Vistoria · `vistorias.Vistoria` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `locacao` | FK → `Locacao` | |
| `veiculo` | FK → `Veiculo` | pode diferir do atual após troca (`LOC-09`) |
| `tipo` | enum `saida`, `devolucao` | |
| `status` | enum `rascunho`, `concluida`, `descartada` | `DEV-05`, `VIS-04`; `descartada` só pelo cancelamento da troca (`LOC-09`, T-122) |
| `km` | int | `VEI-01` |
| `combustivel` | enum `reserva`, `um_quarto`, `meio`, `tres_quartos`, `cheio` | `VIS-03` |
| `itens` | json `[{item, ok, observacao}]` | `VIS-02` |
| `responsavel` | FK → `contas.Usuario` | |
| `concluida_em` | momento, nulo | |
| `substitui` | FK → `Vistoria`, nulo | correção (`VIS-04`) |
| `motivo_correcao` | texto, nulo | |
| `descartada_em` | momento, nulo | `LOC-09` |
| `motivo_descarte` | texto, nulo | o motivo do cancelamento da troca |

- Concluída não se edita (o serviço recusa). Único: uma vistoria `concluida` vigente por `(locacao, veiculo, tipo)` que não tenha sido substituída.
- Apoio `FotoVistoria`: `vistoria`, `posicao` enum `frente`, `traseira`, `lado_esquerdo`, `lado_direito`, `painel`, `avaria`, `arquivo`. Conclusão exige as 5 posições fixas (`VIS-01`).
- Apoio `Avaria`: `vistoria`, `veiculo`, `descricao`, `preexistente` bool, `valor_centavos` nulo, `vai_para_oficina` bool (`DEV-04`), `foto` FK, `ordem_servico` FK nulo, `resolvida_em` momento nulo (fecha quando a OS ligada é concluída). Índice `(veiculo, resolvida_em)` para "avarias abertas".
- Apoio `Devolucao` (`DEV-01`, `DEV-02`; `docs/api/vistorias.md`; um acerto só por locação, criado na primeira troca de veículo ou na devolução): `locacao` (1:1), `vistoria` FK nulo (chegada; nula só depois de uma troca cancelada com a chegada descartada, até o veículo voltar), `status` enum `rascunho`, `concluida`, `caucao_centavos`, `saldo_centavos` (centavos±), `forma_devolucao` enum `pix`, `dinheiro`, `estorno_cartao`, nulo (só a escolha da pessoa; a sugestão do encerramento antecipado é calculada, T-122), `concluida_em`, `recibo` (arquivo, nulo), `recibo_enviado_em` (momento, nulo), `token_recibo_hash` (texto(64), único, nulo; link do recibo copiado, T-411, S-15), `token_recibo_expira_em` (momento, nulo; 7 dias, anulado com o titular anonimizado). `CAMPOS_AUDITORIA` omite `token_recibo_hash`. Filho `ItemAcerto`: `tipo` enum `combustivel`, `avaria`, `atraso`, `km_excedente`, `parcela_aberta`, `multa_transito`, `multa_encerramento`, `semanas_nao_usadas` (crédito, ou cobrança no mensal em 4 semanais quando as parcelas canceladas passam do crédito, `LOC-13`), `dias_nao_usados` (crédito, `LOC-12`), `diferenca_troca` (cobrança ou crédito, `LOC-09`), `natureza` enum `cobranca`, `credito`, `modo` enum `informado`, `calculado`, `valor_centavos`, `descricao`, `avaria` FK nulo, `conta_id` nulo (a parcela), `veiculo` FK nulo (o combustível de cada veículo na troca, T-092), `troca` FK → `locacoes.TrocaVeiculo` nulo (a `diferenca_troca`, T-122). Saldo = caução + créditos − cobranças. Exemplo LOC-2836: 3200 + 8500 = 11700; saldo 30000 − 11700 = 18300.

### 15. Contrato · `contratos.Contrato` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| origem genérica | `locacao` ou `venda` | |
| `modelo` | FK → `ModeloContrato` | |
| `versao_modelo` | int | cópia, para auditoria |
| `tipo` | enum `contrato`, `aditivo` | aditivo da renovação (`LOC-08`) |
| `pdf` | arquivo, nulo | WeasyPrint, com a marca da locadora |
| `hash_pdf` | texto(64) | SHA-256 do PDF assinado |
| `status` | enum `gerado`, `enviado`, `assinado`, `cancelado` | fluxo da retirada, passo 3; transições abaixo |
| `assinado_em` | momento, nulo | |
| `assinado_ip` | IP, nulo | |
| `assinatura_aparelho` | texto, nulo | |
| `token_assinatura_hash` | texto(64), único, nulo | link enviado ao cliente final (S-15) |
| `token_assinatura_expira_em` | momento, nulo | 7 dias; uso único: anulado ao assinar ou reenviar (S-15) |
| `token_assinatura_canal` | enum `whatsapp_email`, `copiado`, nulo | como o token vivo chegou ao cliente (T-411, `LOC-15`); não é anulado ao assinar, vai para a prova |
| `token_assinatura_gerado_por` | FK → usuário, nulo | quem copiou o link (`copiado`) |
| `token_assinatura_gerado_ip` | IP, nulo | IP de quem copiou, para marcar `mesmo_ip_de_quem_copiou` na assinatura; `CAMPOS_AUDITORIA` omite |
| `versao_texto_html` | texto | HTML final com os marcadores trocados, guardado para auditoria |
| `clausula_juros` | bool | `FIN-03`: verdadeiro quando o modelo usa `{{cobranca.multa_atraso_pct}}` e `{{cobranca.juros_mes_pct}}` |

- Índice origem genérica; `status`.
- Transições (`TRANSICOES`, T-411): `gerado` → `enviado`, `assinado` ou `cancelado`; `enviado` → `assinado` ou `cancelado`; `assinado` e `cancelado` são finais. `gerado` → `assinado` é a assinatura por um link copiado, com o PDF pronto e nada enviado, porque copiar não muda o status. O link só abre no `enviado` ou no `gerado` com `pdf`. "Reenviar" leva o `gerado` a `enviado` e invalida o link copiado (o banco guarda um hash só). Detalhes em `docs/api/contratos.md`, "Estados e transições do contrato".

### 16. Modelo de contrato · `contratos.ModeloContrato`

| Campo | Tipo | Observação |
| --- | --- | --- |
| `nome` | texto(80) | |
| `finalidade` | enum `locacao`, `venda` | aditivo usa texto padrão do sistema |
| `arquivado` | bool | fora de uso, não apagado |
| `versao` | int | |
| `texto` | texto | com campos `{{cliente.nome}}` etc. |
| `publicado` | bool | |
| `publicado_em` | momento, nulo | |
| `grupo` | uuid | identifica as versões do mesmo modelo |

- Versionado: editar um modelo publicado cria nova linha com `versao + 1`; a anterior não muda. Único `(grupo, versao)`. Um publicado vigente por `(grupo)`.
- `IMP-04`: sem modelo publicado de `locacao`, o serviço recusa concluir a locação.
- Segurança (S-09, relatório T-032): o `texto` aceita só marcadores de uma lista fechada (`{{cliente.nome}}`, `{{locacao.codigo}}` etc.), trocados por texto já escapado, sem motor de template sobre o texto do usuário; marcador fora da lista é recusado ao publicar. O HTML é sanitizado para poucas tags (sem `img` externa, `style`, `link`, `script`, `iframe`). O PDF sai numa task Celery com tempo limite, e o `url_fetcher` do WeasyPrint só aceita o logo da própria empresa no storage do schema atual. A lista de marcadores está em `docs/api/contratos.md`.

### 17. Venda · `vendas.Venda` · código `VEN` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `filial` | FK → `Filial` | |
| `cliente` | FK → `Cliente` | |
| `veiculo` | FK → `Veiculo` | só `a_venda`; na quitação (`VEN-11`), o `alugado` da locação |
| `vendedor` | FK → `contas.Usuario` | |
| `preco_tabela_centavos` | centavos | `VEN-01` |
| `desconto_pct` | pct | no `preco_final`, só exibição, 2 casas para cima (T-545, `VEN-02`) |
| `desconto_por` | enum `percentual`, `preco_final`, padrão `percentual` | T-545 (`VEN-02`, ponto 1A): qual dos dois foi digitado |
| `preco_final_centavos` | centavos | 2290000 × 0,92 = 2106800; no `preco_final`, o digitado, exato, e o desconto em reais é a diferença |
| `desconto_aprovado_centavos` | centavos, nulo | T-545 (`APR-01`): o desconto em reais aprovado; "já aprovado" compara em reais |
| `preco_tabela_digitado_por`, `preco_tabela_aumentado_por` | FK → `contas.Usuario`, nulos | T-543 (`VEN-01`) e T-545 (`VEN-02`, ponto 4B): quem digitou o preço de tabela e quem o subiu pelo preço final acima dele |
| `forma` | enum `a_vista`, `entrada_parcelas`, `financiamento` | `VEN-03` |
| `entrada_centavos` | centavos | |
| `num_parcelas` | int | 2 a 24 mensais até a T-544; desde ela, 2 a 1000 (`VEN-04`) |
| `periodicidade`, `parcela_modo` | enum, nulos | T-544 (`VEN-04`): só na `entrada_parcelas`; as de antes, `mensal` e `calcular` |
| `juros_pct` | pct | padrão 0 (`VEN-04`); desde a T-544, o da proposta, sem cópia da empresa |
| `juros_confirmados_pct`, `juros_confirmados_por`, `juros_confirmados_em` | pct, FK, momento, nulos | T-544: os `compra_juros_confirmados_*` da T-543 renomeados, nas duas modalidades (`VEN-04`, `VEN-30`) |
| `troca_veiculo` | FK → `Veiculo`, nulo | `VEN-05` |
| `troca_valor_centavos` | centavos, nulo | |
| `status` | enum `interessado`, `proposta`, `negociacao`, `aguardando_aprovacao`, `vendida`, `perdida`, `cancelada` | `cancelada` só a partir de `vendida`, por gerente ou administrador, com motivo (`VEN-07`) |
| `cancelada_em`, `motivo_cancelamento`, `cancelada_por` | momento, texto, FK; nulos | `VEN-07` |
| `motivo_perda` | texto, nulo | ex.: "veículo vendido" (`VEN-10`) |
| `proposta_enviada_em`, `vendida_em` | momento, nulo | `perdida` com 7 dias sem resposta |
| `origem` | enum `balcao`, `quitacao_locacao`, padrão `balcao` | `VEN-11` (T-420, ADR 0037) |
| `locacao` | FK → `locacoes.Locacao`, nulo, único | só na quitação |
| `descricao` | texto(120), vazio | "Quitação da LOC-x" |
| `transferencia_feita_em` | data, nula | tarefa da transferência no Detran (`LOC-16`) |
| `transferencia_registrada_por` | FK → `contas.Usuario`, nulo | |

- **T-420 (ADR 0037):** a tabela nasce inteira agora, com o `numero`/`codigo` `VEN` (`ModeloComCodigo`). Para caber a venda da quitação, `forma`, `preco_tabela_centavos`, `desconto_pct`, `entrada_centavos`, `num_parcelas` e `juros_pct` ficam nulos ou com padrão 0; `CHECK (origem <> 'quitacao_locacao' OR (locacao_id IS NOT NULL AND preco_final_centavos = 0 AND status = 'vendida'))` e `CHECK (origem <> 'balcao' OR locacao_id IS NULL)`. Índice parcial `(filial)` com `origem = 'quitacao_locacao' AND transferencia_feita_em IS NULL` (pendências do painel). Funil, meta e comissão filtram `origem = 'balcao'`.
- **Uma venda aberta por veículo (`VEN-10`):** `UniqueConstraint(fields=["veiculo"], condition=Q(status__in=["proposta", "negociacao", "aguardando_aprovacao"]), name="uma_venda_aberta_por_veiculo")`. Vários `interessado` podem existir para o mesmo veículo; quando ele vira `vendido`, o serviço passa os outros `interessado` dele para `perdida` com `motivo_perda` "veículo vendido".
- `VEN-07`: o cancelamento cancela as parcelas em aberto, estorna as pagas, estorna a comissão e devolve o veículo para `a_venda`, tudo na mesma transação.
- **T-501 (ADR 0042):** o fluxo de balcão ganha `cliente` nulo com `interessado_nome` e `interessado_celular` (`VEN-14`), `desconto_centavos`, `parcela_centavos`, `status_antes_aprovacao`, `aprovacao`, `pedido_aprovacao_id`, `desconto_aprovado_pct`, `motivo_recusa`, `entrou_proposta_em`, `entrou_negociacao_em`, `perdida_em`, `ultimo_contato_em` (`VEN-16`), `contrato` (FK → `contratos.Contrato`), `contrato_assinado_em`, `conta_entrada` (FK → `financeiro.ContaReceber`), `entrada_paga_em` e, na fase 2, `troca_dados`. O índice da transferência passa a `status = 'vendida' AND transferencia_feita_em IS NULL` (as duas origens, `VEN-17`). Transições, restrições e serviços na ADR 0042; o cancelamento devolve por reembolso (`VEN-07`, fase 2).
- **T-483 (ADR 0045, item 9):** `contato_site_em` (momento, nulo; só o formulário da vitrine preenche; é a origem "Site" na tela e a conta de `contatos_da_vitrine`) e `nome_no_site` (texto(80), vazio; mascarado na auditoria). Índice parcial `(contato_site_em)` com `contato_site_em IS NOT NULL`. A venda do site é `origem = 'balcao'`, para contar no funil, na meta e no ticket (`VEN-28`), e nasce sem `vendedor` até alguém assumir.
- **T-545 (`VEN-02`, contrato em `docs/api/vendas.md`, "Preço final digitado"):** `desconto_por`, `desconto_aprovado_centavos` e `preco_tabela_aumentado_por`; `CHECK (desconto_por <> 'preco_final' OR preco_final_centavos > 0)`. Migração de dados: `desconto_aprovado_centavos` das vendas com `desconto_aprovado_pct`. O preço final acima da tabela grava o valor de venda do veículo pela `veiculos.services.subir_valor_venda_pela_venda`, que só sobe, nunca desce (`VEI-13`).
- Apoio `MetaVenda` (ADR 0042, item 3): `vendedor`, `filial`, `mes` (data dia 1), `valor_centavos`, `definida_por`; único `(vendedor, filial, mes)` (`VEN-09`). Meta da filial = soma.

### 17a. Configuração da vitrine · `vendas.ConfiguracaoVitrine` · uma por empresa

T-418, ADR 0044, item 3 (`VEN-22`). `pk` fixo 1 (`CHECK (id = 1)`), criada vazia na primeira leitura.

| Campo | Tipo | Observação |
| --- | --- | --- |
| `publicada` | bool, padrão `False` | chave "Site publicado"; efetiva só com o recurso `vitrine` |
| `etiqueta` | texto(40), vazio | |
| `titulo` | texto(80), vazio | pedido para publicar |
| `texto_apoio` | texto(200), vazio | |
| `mostrar_km_revisoes` | bool, padrão `False` | |
| `whatsapp` | texto(11), vazio | dígitos, DDD + 9; pedido para publicar |
| `filial_exibida` | FK → `Filial`, nulo, `PROTECT` | nula ou inativa = a matriz |
| `alterada_em`, `alterada_por` | momento, FK → `contas.Usuario`; nulos | |

- `CHECK (NOT publicada OR (titulo <> '' AND whatsapp <> ''))` (`vitrine_publicada_completa`) e o formato do WhatsApp (`whatsapp = '' OR whatsapp ~ '^[1-9][0-9]9[0-9]{8}$'`).

### 17b. Veículo na vitrine · `vendas.VeiculoNaVitrine`

T-418, ADR 0044, item 3 (`VEN-21`, `VEN-22`). Sem linha = fora do site e sem destaque; nasce no primeiro "No site" ou "Destacar" e nunca é apagada.

| Campo | Tipo | Observação |
| --- | --- | --- |
| `veiculo` | OneToOne → `Veiculo`, `PROTECT` | |
| `codigo` | texto(8), único | código público do endereço `/vitrine/<prefixo>-<codigo>`; nunca muda |
| `no_site` | bool, padrão `False` | |
| `destaque` | bool, padrão `False` | |
| `alterado_em`, `alterado_por` | momento, FK nula | `null` quando foi o Sistema |

- Único parcial `(destaque) WHERE destaque` (`vitrine_um_destaque`) e `CHECK (NOT destaque OR no_site)` (`vitrine_destaque_no_site`).
- Saída de `a_venda`: desliga os dois pelo evento `veiculos.saiu_da_venda`.

### 17c. Seleção da vitrine · `vendas.SelecaoVitrine`

T-418, ADR 0044, item 3 (`VEN-21`). A página `/vitrine/selecao/<codigo>` da T-483; sem prazo.

| Campo | Tipo | Observação |
| --- | --- | --- |
| `codigo` | texto(12), único | aleatório |
| `veiculos` | M2M → `VeiculoNaVitrine` pela `SelecaoVitrineItem` (`selecao`, `veiculo`, `ordem`) | único `(selecao, veiculo)` |
| `criada_por`, `criada_em` | FK → `contas.Usuario`, momento | |

### 18. Conta a receber · `financeiro.ContaReceber` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `filial` | FK → `Filial` | |
| `cliente` | FK → `Cliente` | |
| origem genérica | `locacao`, `venda`, `devolucao` (saldo negativo `DEV-02`), `cliente` (multa avulsa) | |
| `tipo` | enum `parcela`, `caucao`, `multa`, `avaria`, `acerto`, `outro` | caução não é receita (`LOC-04`, `FIN-13`) |
| `total_parcelas` | int, nulo | "2 de 5" |
| `numero_parcela` | int, nulo | "2 de 4" |
| `vencimento` | data | |
| `valor_centavos` | centavos | |
| `multa_centavos`, `juros_centavos` | centavos | calculados no pagamento (`FIN-03`) |
| `status` | enum `aberta`, `paga`, `cancelada`, `renegociada` guardados; `vence_hoje` e `atrasada` calculados | ver nota |
| `forma` | enum `pix`, `boleto`, `cartao_debito`, `cartao_credito`, `dinheiro`, `pix_automatico`, `caucao`, nulo | `caucao` = paga com a caução no acerto (`DEV-02`) |
| `pago_em` | momento, nulo | |
| `movimento_caixa` | FK → `MovimentoCaixa`, nulo | baixa no caixa |
| `renegociada_em` | FK → `Renegociacao`, nulo, PROTECT (`originais`) | na original que foi para `renegociada` |
| `nasceu_de` | FK → `Renegociacao`, nulo, PROTECT (`novas`) | na conta nova que a substitui (T-114) |
| `estorno_de` | FK → `ContaReceber`, nulo | conta reaberta por estorno aponta para a original |
| `estornada_em` | momento, nulo | na original estornada (continua `paga`) |
| `aguarda_retirada` | bool, padrão `false` | T-410, ADR 0035: conta da locação `aguardando_retirada`; nunca fica `vence_hoje` nem `atrasada`, e multa e juros são 0 (`LOC-05`, `FIN-03`). Ligado e desligado só por `locacoes`, pelos serviços do `financeiro` |
| `liberada_em` | data, nula | T-410: dia local da retirada; o atraso conta do dia seguinte ao mais tarde entre o vencimento, o dia em que a conta nasceu e este dia (`FIN-03`) |

- **Nota sobre status:** `vence_hoje` e `atrasada` dependem só da data. Para não precisar de uma tarefa que reescreve status à meia-noite, o banco guarda `aberta` e o selector devolve `vence_hoje` (`vencimento = hoje`) ou `atrasada` (`vencimento < hoje`) no campo `status` da API. Os seis valores de `FIN-01` aparecem iguais para quem consome a API. Filtros usam a mesma expressão. Desde a T-410, a expressão também exige `aguarda_retirada = false` e mora em `financeiro.selectors.q_vence_hoje` e `q_atrasada`, as únicas (ADR 0035).
- Paga não se edita: correção é estorno (`estorno_de`, `docs/api/financeiro.md`).
- Apoio `CobrancaExterna`: `conta_receber` FK, `tipo` enum `pix`, `boleto`, `cartao_link`, `recorrente`, `externo_id` texto(60) **único**, `valor_centavos` (valor esperado do dia, comparado na baixa, S-14), `vence_em` data, `pix_copia_e_cola`, `linha_digitavel`, `url`, `caixa` FK nulo (gerada no caixa), `status` enum `aguardando`, `paga`, `cancelada`, `vencida`, `divergente`. Uma `aguardando` por conta.
- Apoio `AutorizacaoRecorrente` (`AUT-04`): `locacao` (origem genérica), `tipo` enum `pix_automatico`, `cartao`, `externo_id` único, `status` enum `pendente`, `ativa`, `cancelada`.
- Apoio `Renegociacao` (`FIN-01`, `DEV-02`, T-114): `motivo` texto(200), origem genérica (`devolucao` no acerto, `cliente` no renegociar avulso), `por` FK → `Usuario`, nulo (o sistema, no acerto), `em` momento. N originais (`renegociada_em`) viram M novas (`nasceu_de`); são duas FKs porque uma conta nova pode ser renegociada de novo. Índice: origem genérica.
- Apoio `Reembolso` (devolução de dinheiro ao cliente: caução, `LOC-12`, `LOC-13`): `cliente` FK, origem genérica, `valor_centavos`, `forma` enum `pix`, `dinheiro`, `estorno_cartao`, `status` enum `a_fazer`, `feito`, `feito_em`, `feito_por` FK, `comprovante` arquivo, `movimento_caixa` FK nulo.
- Apoio `PendenciaPagamento` (S-14): `cobranca` FK → `CobrancaExterna`, `motivo` enum `valor_diferente`, `estornada_no_parceiro`, `sem_conta`, `valor_pago_centavos`, `status` enum `aberta`, `resolvida`, `resolucao` texto.
- Índices: `(status, vencimento)`, `(cliente, status)`, `(filial, vencimento)`, origem genérica.

### 19. Despesa · `financeiro.Despesa` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `filial` | FK → `Filial` | |
| `data` | data | data da despesa (lista e competência) |
| `descricao` | texto(150) | |
| `descricao_busca` | texto(150) | descrição em minúsculas e sem acento, gravada pelo serviço; base da `?busca=` (`FIN-16`, T-177) |
| `categoria` | enum `fixas`, `manutencao`, `rastreamento`, `impostos`, `pessoal`, `outros` | `FIN-06` |
| `valor_centavos` | centavos | |
| `vencimento` | data | |
| `veiculo` | FK → `Veiculo`, nulo | custo do veículo (`VEI-05`) |
| origem genérica | `ordem_servico`, `movimentacao`, nulo | `MAN-05`; `MOV-04` (T-286, ADR 0028) |
| `nota` | arquivo, nulo | foto da nota; nula só na despesa que nasce por serviço (OS, parada de movimentação), e aí a representação diz `sem_nota` |
| `status` | enum `aguardando_aprovacao`, `a_pagar`, `paga`, `recusada` | `FIN-05` |
| `pago_em` | momento, nulo | |
| `forma` | enum `pix`, `boleto`, `cartao`, `transferencia`, `dinheiro`, nulo | |
| `movimento_caixa` | FK → `MovimentoCaixa`, nulo | paga no caixa |
| `lancada_por` | FK → `contas.Usuario` | |

- Índices: `(status, vencimento)`, `(veiculo)`, `(filial, vencimento)`.

### 20. Ordem de serviço · `manutencao.OrdemServico` · código `OS` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `veiculo` | FK → `Veiculo` | |
| `filial` | FK → `Filial` | filial do veículo na abertura |
| `servico` | texto(150) | |
| `tipo` | enum `corretiva`, `preventiva` | |
| `oficina` | FK → `Oficina`, nulo | |
| `previsao` | data, nulo | obrigatória para `na_oficina` (`MAN-01`) |
| `orcamento_centavos`, `custo_final_centavos` | centavos, nulo | |
| `status` | enum `agendada`, `aguardando`, `na_oficina`, `concluida`, `cancelada` | `atrasada` é sinal calculado (`MAN-04`) |
| `km_abertura` | int | |
| origem genérica | `devolucao` (`DEV-04`), `veiculo` (preventiva), nulo | |
| `status_veiculo_anterior` | enum de veículo, nulo | volta ao cancelar |

- Índices: `(status, previsao)`, `veiculo`.
- Apoio `Oficina` (ativável): nome, CNPJ, telefone, endereço.
- Apoio `RegraPreventiva` (ativável): `servico`, `a_cada_km` nulo, `a_cada_dias` nulo, `aviso_km` (500) (`MAN-03`).

### 21. Caixa do dia · `financeiro.Caixa` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `filial` | FK → `Filial` | |
| `data` | data | dia em `America/Sao_Paulo` |
| `aberto_por` | FK → `contas.Usuario` | |
| `troco_centavos` | centavos | |
| `contado_centavos` | centavos, nulo | contagem no fechamento |
| `esperado_centavos` | centavos, nulo | troco + entradas em dinheiro − saídas em dinheiro (`FIN-07`) |
| `diferenca_centavos` | centavos±, nulo | |
| `motivo_diferenca` | texto, nulo | |
| `status` | enum `aberto`, `aguardando_aprovacao`, `fechado`, `fechado_sem_conferencia` | `FIN-07`, `FIN-08`, `APR-04` |
| `fechado_por`, `fechado_em` | FK nulo, momento nulo | |

- **Único `(filial, data)`** (`FIN-07`). Índice `(status, data)` para `AUT-08`.

### 22. Movimento de caixa · `financeiro.MovimentoCaixa`

| Campo | Tipo | Observação |
| --- | --- | --- |
| `caixa` | FK → `Caixa` | só em caixa `aberto` |
| `tipo` | enum `entrada`, `saida`, `sangria` | |
| `forma` | enum `dinheiro`, `pix`, `cartao_debito`, `cartao_credito` | |
| `valor_centavos` | centavos | |
| origem genérica | conta a receber, despesa, devolução de caução | |
| `descricao` | texto(150) | |
| `registrado_por` | FK → `contas.Usuario` | |
| `estorno_de` | FK → `MovimentoCaixa`, nulo | |

- Imutável depois de gravado (correção por estorno). Índice `(caixa, tipo, forma)`.

### 23. Lançamento bancário · `financeiro.LancamentoBancario`

| Campo | Tipo | Observação |
| --- | --- | --- |
| `conta` | texto(40) | conta bancária de origem |
| `data` | data | |
| `descricao` | texto(200) | do extrato |
| `valor_centavos` | centavos± | crédito positivo, débito negativo |
| `identificador_externo` | texto(100) | FITID do OFX ou id da integração |
| `pagador` | texto(150), nulo | |
| `status` | enum `pendente`, `conciliado`, `ignorado` | `FIN-11` |
| `conciliado_com` | origem genérica, nulo | conta a receber, despesa ou movimento |
| `sugestoes` | json | pares sugeridos (valor, data ±3 dias, nome) |

- Único `(conta, identificador_externo)` (importar duas vezes não duplica, `AUT-12`). Índice `(status, data)`.

### 24. Comissão · `financeiro.Comissao` · máquina

| Campo | Tipo | Observação |
| --- | --- | --- |
| `usuario` | FK → `contas.Usuario` | |
| origem genérica | `venda`, `locacao` | |
| `base_centavos` | centavos | preço final da venda |
| `regra` | enum `percentual_venda`, `fixo_locacao` | |
| `pct` | pct, nulo | 3.00 |
| `valor_centavos` | centavos | 632,04 = 63204 |
| `status` | enum `pendente`, `confirmada`, `paga`, `estornada` | `FIN-09` |
| `mes_pagamento` | data (dia 1), nulo | pago no dia 5 do mês seguinte |

- Único `(origem_tipo, origem_id, usuario)` quando `status <> estornada` (uma comissão por venda ou locação nova). Índice `(usuario, mes_pagamento, status)`.
- Regras configuráveis ficam em `ConfiguracaoEmpresa` (abaixo).

### 26. Movimentação · `movimentacoes.Movimentacao` · código `MOV` · máquina

App `movimentacoes` (ADR 0028), schema da empresa. Regras `MOV-01` a `MOV-06` (T-286).

| Campo | Tipo | Observação |
| --- | --- | --- |
| `veiculo` | FK → `Veiculo` | |
| `filial_saida` | FK → `Filial` | a do veículo na criação (`MOV-01`) |
| `destino` | FK → `Filial` | sempre uma filial (`MOV-01`); diferente da saída = transferência (`MOV-06`) |
| `categoria_destino` | FK → `Categoria`, nulo | só na transferência (`VEI-04`) |
| `levado_por` | FK → `contas.Usuario` | usuário ativo da filial de saída (`MOV-02`) |
| `criada_por` | FK → `contas.Usuario` | |
| `agendada_para` | momento, nulo | nulo em "Sair agora" |
| `iniciada_em`, `concluida_em`, `cancelada_em` | momento, nulo | |
| `motivo_cancelamento` | texto(200), nulo | |
| `vistoria_rapida` | bool | `true` sempre na transferência (`MOV-05`) |
| `km_saida`, `km_chegada` | int, nulo | |
| `combustivel_chegada` | enum `reserva`, `um_quarto`, `meio`, `tres_quartos`, `cheio`, nulo | o mesmo da vistoria |
| `recebido_por` | FK → `contas.Usuario`, nulo | usuário da filial de destino, na transferência |
| `status` | enum `agendada`, `em_transito`, `no_local`, `concluida`, `cancelada` | transições da seção "Movimentações de veículos" |

- Índice único parcial em `veiculo` com `status IN ('agendada', 'em_transito', 'no_local')`: uma movimentação aberta por veículo (`MOV-03`).
- `CHECK (destino_id = filial_saida_id OR vistoria_rapida)`; `CHECK (destino_id <> filial_saida_id OR categoria_destino_id IS NULL)`.
- Índices: `(filial_saida, status)`, `(destino, status)`, `(levado_por, status)`.
- Apoio `ParadaMovimentacao`: `movimentacao` FK, `ordem` int (único com a movimentação), `local` FK → `LocalApoio`, `servico` texto(80), `categoria` enum da `Despesa` (padrão `outros`; `manutencao` para oficina, `MOV-04`), `valor_previsto_centavos` centavos, `chegou_em` e `saiu_em` momento nulo, `valor_pago_centavos` centavos nulo, `despesa` FK → `financeiro.Despesa` nulo. Na fase 2, `ordem_servico` FK nulo (`MAN-05`).
- Apoio `FotoChegadaMovimentacao`: `movimentacao` FK, `posicao` enum `frente`, `traseira`, `lado_esquerdo`, `lado_direito`, `arquivo` (armazenamento privado, `AUD-05`). Único `(movimentacao, posicao)`.

### 27. Local de apoio · `movimentacoes.LocalApoio` · ativável

| Campo | Tipo | Observação |
| --- | --- | --- |
| `nome` | texto(80) | |
| `nome_busca` | texto(80), único | nome em minúsculas, sem acento e com espaços normalizados, gravado pelo serviço: o nome único da `MOV-01` |
| `tipo` | enum `lava_jato`, `oficina`, `despachante`, `outro` | |

- Da empresa, vale para todas as filiais (`MOV-01`). Inativado pelo administrador, nunca apagado.

### 25. Evento de auditoria · `auditoria.EventoAuditoria`

Campos, índices e imutabilidade na ADR 0010. Existe nos dois schemas. Apoio `Exportacao` (`AUD-07`): `solicitada_por`, `itens` (lista enum), `formato` enum `planilha`, `csv`, `zip`, `periodo_inicio`, `periodo_fim`, `status` enum `na_fila`, `pronta`, `expirada`, `falhou`, `arquivo`, `expira_em` (+7 dias), `parametros` json (padrão `{}`; nas despesas, `mes`, `filial_id` e `filial_nome`, T-177). `itens` aceita também `despesas` (`FIN-16`).

### Apoio do schema da empresa (outros apps)

| Model | App | Campos principais |
| --- | --- | --- |
| `ConfiguracaoEmpresa` (uma linha só) | empresas | marca: `nome_exibicao` (vazio = nome da compra, `Empresa.nome_exibicao`), `logo` (arquivo limpo pela ADR 0022, SVG ou PNG; com `logo_largura` e `logo_altura`), `cor_marca` (hex `#RRGGBB`, vazio = padrão do design system); cor sobre a marca e cores suaves calculadas na leitura, não guardadas (ADR 0004, `docs/api/empresas.md`, T-128); ramo: `trabalha_com` (motos/carros/ambos), `atividade` (aluga/vende/ambos); regras configuráveis: `tolerancia_atraso_minutos` (60), `taxa_combustivel_centavos` (1000), `desconto_sem_aprovacao_pct` (5.00), `limite_aprovacao_despesa_centavos` (50000), `multa_atraso_pct` (2.00, teto 2), `juros_mes_pct` (1.00, teto 1), `comissao_venda_pct` (3.00), `comissao_locacao_centavos` (1600), `exige_2fa_todos` (bool), `meta_ocupacao_pct` (80.00, exibida no início e no login); `etapas_implantacao_concluidas` (lista). Os tetos de `FIN-03` são `CHECK` no banco. |
| `PedidoAprovacao` | aprovacoes | `tipo` enum `APR-01` a `APR-06`, origem genérica, `filial` FK (escopo do gerente que decide), `solicitante` FK, `aprovador` FK nulo, `motivo_pedido` texto nulo, `titulo` e `detalhe` (textos prontos montados pela origem, ADR 0019), `valor_centavos` ou `pct` nulos, `dados` json, `resumo` json (células prontas montadas pela origem no pedido, congeladas; `{}` nos pedidos de antes da T-201; `docs/api/aprovacoes.md`, "Resumo por tipo"), `status` enum `pendente`, `aprovado`, `recusado`, `cancelado` (quem pediu desistiu ou a origem deixou de existir), `motivo_recusa`, `decidido_em`, `lembrete_enviado_em` (`APR-08`). `decidido_pelo_solicitante` bool (padrão `false`; o administrador decidiu o próprio pedido, `APR-09`, T-249). `CHECK (aprovador_id IS NULL OR aprovador_id <> solicitante_id OR decidido_pelo_solicitante)` e `CHECK (NOT decidido_pelo_solicitante OR aprovador_id = solicitante_id)` (`APR-09`; o perfil é conferido no serviço). Um `pendente` por `(tipo, origem_tipo, origem_id)`. Índice `(filial, status, decidido_em)` para os números da `APR-12`. |
| `Notificacao` | notificacoes | `destinatario` FK usuário, `tipo`, `titulo`, `link`, `lida_em`. Índice `(destinatario, lida_em)`. |
| `PreferenciaNotificacao` | notificacoes | `usuario`, `tipo`, `canais` (lista enum `sino`, `push`, `email`, `whatsapp`). Único `(usuario, tipo)`. |
| `MensagemEnviada` | notificacoes | `canal`, `destino` (mascarado), `modelo`, origem genérica, `status` enum `na_fila`, `enviada`, `falhou`, `externo_id`. Idempotência das réguas. |
| `ExecucaoAutomacao` | automacoes | `codigo` (`AUT-02`), `referencia` (data ou objeto), `executada_em`. Único `(codigo, referencia)` (ADR 0012). |

| `Importacao` | importacao (ADR 0017) | `tipo` enum `veiculos`, `clientes`, `arquivo` (storage privado), `nome_arquivo`, `filial_padrao` FK nulo, `status` enum `validando`, `validada`, `importando`, `concluida`, `falhou`, `cancelada`, contagens (`linhas`, `prontas`, `com_erro`, `importadas`, `acima_do_limite`), `aviso` json, `enviada_por` FK, `concluida_em`, `apagar_em` (+30 dias). Uma `validando` ou `importando` por tipo. |
| `LinhaImportacao` | importacao | `importacao` FK CASCADE, `numero`, `dados` json (cifrado com `CampoCifrado` para clientes, ADR 0014), `erros` json, `status` enum `pronta`, `com_erro`, `importada`, `acima_do_limite`, `ignorada`, `objeto_id` nulo. Único `(importacao, numero)`. Dado temporário: apagado com a importação em 30 dias. |

`relatorios` não tem tabela: lê dos outros apps por selector.

## Restrições de integridade (resumo)

| Restrição | Onde | Regra |
| --- | --- | --- |
| Placa e chassi únicos por empresa, em qualquer estado | `Veiculo.placa` e `Veiculo.chassi` únicos no schema | `VEI-01` |
| Chassi com 17 caracteres | `CHECK` em `Veiculo.chassi` | `VEI-01` |
| Km nunca diminui | serviço `veiculos.services.atualizar_km` (correção só com `APR-06`) | `VEI-01` |
| CPF/CNPJ único por empresa | `Cliente.documento_hash` único no schema | `CLI-01` |
| Uma locação aberta por veículo | índice único parcial em `Locacao.veiculo` | regras, "Entidades" |
| Uma venda aberta por veículo | índice único parcial em `Venda.veiculo` | `VEN-10` |
| Uma venda por locação quitada | `Venda.locacao` único | `VEN-11` |
| Campos do tipo da locação coerentes | `CHECK locacao_tipo_campos` | `LOC-16` |
| Uma movimentação aberta por veículo | índice único parcial em `Movimentacao.veiculo` | `MOV-03` |
| Local de apoio com nome único na empresa | `LocalApoio.nome_busca` único | `MOV-01` |
| Um caixa por filial por dia | único `(filial, data)` | `FIN-07` |
| Uma matriz por empresa | único parcial em `Filial.matriz` | — |
| Quem pede não aprova, salvo o administrador (marcado) | dois `CHECK` em `PedidoAprovacao` com `decidido_pelo_solicitante`; perfil conferido no serviço | `APR-09` |
| Multa ≤ 2%, juros ≤ 1% ao mês | `CHECK` em `ConfiguracaoEmpresa` | `FIN-03` |
| Uma fatura por empresa por competência | único parcial em `FaturaAssinatura` | — |
| CNPJ único entre empresas não apagadas | único parcial em `Empresa.cnpj` com `apagada_em` nulo | `PLT-16`, `AUD-08` |
| Webhook não processa duas vezes | único `WebhookRecebido.evento_id` e `CobrancaExterna.externo_id`; baixa só após consultar o parceiro e conferir o valor | `FIN-04`, S-14 |
| Extrato não duplica | único `(conta, identificador_externo)` | `AUT-12` |
| Auditoria imutável | triggers de linha e de `TRUNCATE`, papel `giro_app` só com `SELECT, INSERT` (ADR 0016) | `AUD-01` |
| Nada é apagado | `PROTECT` em toda FK de negócio; sem `delete()` nos serviços | convenções |

## Ordem de implementação sugerida (fase 1)

`comum` + `auditoria` + `contas` (T-001) → `plataforma` (T-010) → `filiais` (T-012) → `veiculos` (T-013) → `clientes` (T-014) → `contratos` + `locacoes` (T-015) → `vistorias` (T-016) → `financeiro` (contas a receber e caixa, T-017). O contrato de API de cada módulo (`docs/api/<modulo>.md`) sai antes da tarefa do backend.
