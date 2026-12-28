# Vendas

**Dono:** backend (a partir da T-502, ADR 0042, item 14) · **Versão:** 26 dez 2026 (T-545, arquiteto: preço final digitado no lugar do desconto, em qualquer forma, e o preço acima da tabela que sobe o valor de venda do veículo, seção própria); 22 dez 2026 (T-544, arquiteto: entrada + parcelas da venda normal com as condições da `VEN-30`, seção própria); 17 dez 2026 (T-543, arquiteto: modalidade gravada na venda, condições da `VEN-30`, simulação, "Gerar locação" e preço de tabela digitado, na seção "Locação com compra na negociação da venda"); 06 dez 2026 (T-503: `texto` e `email_enviado` no `POST /api/vendas/` com `enviar`, `envio_texto` no detalhe, `comissao_prevista` no resumo e `status` e `forma_texto` nas propostas para retornar); 05 dez 2026 (T-503: `?busca=` da lista, `vendido.comissao_centavos` e `em_negociacao.aguardando_texto` no resumo); 03 dez 2026 (T-523: a locação com intenção de compra é uma venda, `VEN-29`, e a seção "Modalidade" da Nova venda; antes, 30 nov 2026, T-418: mostruário e controles da vitrine, ADR 0044; antes, 24 nov 2026, T-502, fase 1c: envio da proposta, link público, metas e resumo; a 1b, do mesmo dia, trouxe a assinatura e `vendida`, com as lacunas das telas do #655; a 1a, de 22 nov, estados, proposta e aprovação) · **App:** `vendas` (schema da empresa) · **Regras:** VEN-01 a VEN-19, VEN-29, LOC-18, APR-01, AUT-19, FIN-09, IMP-04, CLI-03, CLI-05, DEV-02, LOC-16, FIL-02, PLT-07, PLT-12, VEN-20 a VEN-23 · **ADRs:** 0011, 0015, 0019, 0024, 0037, 0042, 0044 · **Telas:** Vendas, Vitrine, Venda (Negócio → Documentos → Assinatura), Vendedor, Gerente, Locacao-Detalhe, Veiculo · **Critérios:** `docs/qa/criterios/T-420.md` (CA-420-11, 12, 16), `docs/qa/criterios/T-523.md`, `docs/qa/criterios/T-545.md`

Convenções gerais em `docs/api/README.md`. Modelo: item 17 (`Venda`) em `docs/decisoes/modelo-de-dados.md` e item 3 da ADR 0042.

Duas origens de venda: a **de balcão** (o fluxo da `VEN-01` à `VEN-19`) e a **da locação com intenção de compra** (`VEN-29`, T-523, abaixo; antes era a venda de R$ 0,00 da quitação, `VEN-11`). As rotas marcadas **a seguir** estão no desenho (ADR 0042) e entram na fase 2 da T-502; até lá não existem.

| Fase | O que entra |
| --- | --- |
| 1a | estados, simular, criar, editar, enviar (só o estado e a data), resposta, pedir aprovação, decisão do desconto, perder, vencimento (`AUT-19`), comissão pendente, trava do estoque (`VEN-10`) |
| 1b | assinatura (contrato e conta da entrada), conclusão em `vendida`, perder com a entrada paga, o contrato assinado da venda perdida (item 6a), transferência da venda de balcão (`VEN-17`), a volta da aprovação que recomeça o prazo |
| **1c (esta)** | PDF e e-mail da proposta, link público, metas e resumo (funil, conversão, meta, ticket médio), propostas para retornar |
| 2 | troca e cancelamento |

## Quem pode

| Ação | Administrador | Gerente | Vendedor | Vistoriador | Financeiro |
| --- | --- | --- | --- | --- | --- |
| Ver a lista e o detalhe | sim | sim (filiais dele) | só as dele (`USR-08`) | — | sim |
| Simular, criar, editar, enviar, registrar resposta, pedir aprovação | sim | sim (filiais dele) | só as dele | — | — |
| Preparar e cancelar a assinatura, copiar o link e reenviar o contrato | sim | sim (filiais dele) | só as dele | — | — |
| Marcar como perdida | sim | sim (filiais dele) | só as dele (decisão do dono de 18 nov 2026); com a entrada paga, não (`VEN-19`); a venda do site sem vendedor, só depois de assumir (`VEN-28`) | — | — |
| Apagar dados do interessado (`VEN-28`, `AUD-06`) | sim | — | — | — | — |
| Trocar o vendedor (`VEN-28`) | sim | sim (filiais dele) | — | — | — |
| Ver o PDF do contrato | sim | sim (filiais dele) | só as dele | — | sim |
| Decidir o desconto (`APR-01`, rotas de `aprovacoes`) | sim | sim (filiais dele) | — | — | — |
| Registrar a transferência no Detran | sim | sim (filiais dele) | — | — | — |

- As rotas `/api/vendas/...` só abrem com o recurso `vendas_comissoes` (403 `PLT-12`). A venda da quitação nasce em qualquer plano; sem o recurso, ela aparece pela locação e pelo veículo, e a transferência se registra pela rota da locação.
- Vistoriador: 403 em todas. Financeiro: só leitura (403 nas ações).
- Suporte Giro (`PLT-07`): em "ver e editar", edita, envia, registra resposta e marca perdida (a auditoria grava o suporte); **não cria venda nem pede desconto** (403 `PLT-07` "No modo suporte você não cria venda nem pede desconto."), porque a venda tem o vendedor da comissão e o pedido tem quem pede ao gerente. Também não copia o link do contrato para o cliente (403 `PLT-07` "No modo suporte você não gera link para o cliente.", como na locação). O interessado sem cadastro aparece mascarado para o suporte (`AUD-09`).

## A venda de balcão

### Estados (`VEN-13`, ADR 0042, item 2)

| De | Para | Rota (serviço) |
| --- | --- | --- |
| (nova) | `interessado`, `proposta` ou `aguardando_aprovacao` | `POST /api/vendas/` com `acao` = `interessado`, `enviar` ou `pedir_aprovacao` (`criar`) |
| `interessado` | `proposta` | `POST /enviar/` (`enviar_proposta`) |
| `interessado`, `proposta`, `negociacao` | `aguardando_aprovacao` | `POST /pedir-aprovacao/` (`pedir_desconto`) |
| `proposta` | `negociacao` | `POST /resposta/` (`registrar_resposta`) |
| `aguardando_aprovacao` | o estado de antes (o `interessado` aprovado vira `proposta` e é enviado) | decisão em `/api/aprovacoes/{id}/aprovar/` ou `/recusar/`, ou quem pediu cancela o pedido (`aplicar_decisao_desconto`, assinante de `aprovacoes.pedido_decidido`) |
| `interessado`, `proposta`, `negociacao`, `aguardando_aprovacao` | `perdida` | `POST /perder/` (`perder`), a rotina `AUT-19` ("proposta vencida") e o veículo vendido (`VEN-10`, "veículo vendido") |
| `proposta`, `negociacao` | `vendida` | `concluir_se_pronto`, com o contrato assinado e a entrada paga, em qualquer ordem (assinantes de `contratos.contrato_assinado` e `financeiro.parcela_paga`) |
| `vendida` | `cancelada` | **a seguir (2)** |

- Reenviar a proposta em `proposta` ou `negociacao` não muda o estado: só `proposta_enviada_em` (o vencimento conta dele).
- **A volta da aprovação recomeça o prazo** (decisão do dono de 23 nov 2026, `VEN-13`): a venda que volta de `aguardando_aprovacao` para `proposta`, aprovada ou recusada, grava a data da volta em `proposta_enviada_em`, sem reenviar nada ao cliente. Enviada em 01 out, aprovação pedida em 02 out e aprovada em 06 out: vence em 13 out. A que vinha de `negociacao` volta para ela e não vence. O pedido cancelado por quem pediu não mexe na data.
- A etapa "Assinatura" não é estado: a venda continua em `proposta` ou `negociacao`, com `situacao_texto` "Aguardando assinatura" ou "Aguardando entrada". A `AUT-19` vale também nela (ADR 0042, item 6a, opção A): a `proposta` assinada e sem a entrada vence no 7º dia depois do envio; a `negociacao` não vence.
- Erro de passagem: 409 `transicao_venda` (`{ "de", "para", "permitidos" }` em `detalhes`).
- Toda mudança de estado grava auditoria com a regra e atualiza `ultimo_contato_em` (`VEN-16`), como toda edição e todo envio.

### Contas (`VEN-02`, `VEN-04`, `FIN-09`, ADR 0042, item 4)

A API calcula; a tela só mostra. `Decimal` nas contas intermediárias, `ROUND_HALF_UP` no centavo.

- `desconto_centavos = preco_tabela × desconto_pct ÷ 100`; `preco_final = preco_tabela − desconto`. O preço de tabela é copiado do valor de venda do veículo na criação (`VEN-01`) e não muda depois.
- **Desde a T-545**, o desconto também vem do preço final digitado (`desconto_por = preco_final`): o preço é o gravado, o desconto em reais é a diferença e o percentual é só exibição; acima da tabela, ele sobe o preço de tabela da venda e o valor de venda do veículo. Ver a seção "Preço final digitado".
- **Desde a T-544**, a `entrada_parcelas` segue a seção "Entrada + parcelas da venda normal" (periodicidade, 2 a 1000 parcelas, entrada desde zero, juros da proposta começando em 0%); os dois itens abaixo valem para as vendas de antes.
- Formas (`VEN-03`, `VEN-18`): `a_vista` (a entrada é o preço final) e `entrada_parcelas` (2 a 24 parcelas). `financiamento` é recusado no campo `forma`: "O financiamento ainda não está disponível.". Não há cartão.
- Parcelas: sem juros, `saldo // n`, e a última leva a diferença; com juros (`ConfiguracaoEmpresa.juros_venda_mes_pct`, começa em 0%, copiado na criação e a cada edição), a parcela da tabela Price (`veiculos.precos.pmt`, a mesma conta da `VEI-16`), igual nas `n`.
- Comissão (`FIN-09`): `preco_final × ConfiguracaoEmpresa.comissao_venda_pct ÷ 100` (padrão 3%).
- Limite do desconto (`VEN-02`): 5% fixo (`vendas.calculo.LIMITE_DESCONTO_PCT`); até o maior desconto já aprovado da venda não se pede de novo.

VEN-0177: tabela R$ 22.900,00, 8% → desconto R$ 1.832,00, final R$ 21.068,00; entrada R$ 5.000,00, 12 × R$ 1.339,00; comissão R$ 632,04.

### Item da lista

```json
{
  "id": 177, "codigo": "VEN-0177", "status": "aguardando_aprovacao", "origem": "balcao",
  "origem_rotulo": "Balcão", "tipo_contrato": "venda", "tipo_contrato_rotulo": "Venda",
  "motivo_cancelamento": null, "descricao": "",
  "cliente": { "id": 1312, "nome": "Diego Martins" },
  "interessado": null,
  "comprador_nome": "Diego Martins",
  "comprador_celular": "85983332211",
  "veiculo": { "id": 702, "placa": "RTA2C55", "modelo": "Honda CB 300F" },
  "filial": { "id": 1, "nome": "Filial Centro" },
  "vendedor": { "id": 3, "nome": "Bruna Alves" },
  "locacao": null,
  "valor": 2106800, "preco_final_centavos": 2106800,
  "forma": "entrada_parcelas", "forma_texto": "entrada + 12×",
  "situacao_texto": "Aguardando gerente",
  "motivo_perda": null,
  "proposta_enviada_em": null, "proposta_vence_em": null,
  "ultimo_contato_em": "2026-10-07T12:00:00Z",
  "perdida_em": null, "vendida_em": null,
  "comissao_centavos": 63204,
  "transferencia": { "feita_em": null, "registrada_por": null, "pendente": false },
  "contrato_pdf_disponivel": false,
  "acoes": {
    "editar": false, "enviar": false, "registrar_resposta": false, "pedir_aprovacao": false,
    "perder": true, "cancelar": false, "registrar_transferencia": false,
    "preparar_assinatura": false, "cancelar_assinatura": false,
    "copiar_link_contrato": false, "reenviar_contrato": false
  }
}
```

- `cliente` é nulo no interessado sem cadastro (`VEN-14`); aí vem `interessado: { "nome", "celular" }` (celular só dígitos). `comprador_nome` é um ou outro, para a lista.
- `comprador_celular` (fase 1c, `VEN-16`): o celular do "Chamar no WhatsApp", só dígitos, do cliente com cadastro ou do interessado; vazio sem celular. O suporte vê mascarado (`AUD-09`).
- `forma_texto`: "Pix à vista", "entrada + 12×" ou vazio. `situacao_texto` (`VEN-19`): "Interessado", "Proposta enviada", "Em negociação", "Aguardando gerente", "Aguardando assinatura" e "Aguardando entrada" (na etapa "Assinatura"), "Vendida 06 out", "Perdida · proposta vencida" (com o motivo da perda); na venda da locação cancelada, "Cancelada · locação encerrada antes da quitação". Na venda da locação, `forma_texto` é o resumo do plano: "entrada + 104× semanais" (sem entrada, "104× semanais"; "diárias", "semanais", "quinzenais", "mensais").
- `tipo_contrato` e `tipo_contrato_rotulo` (`VEN-29`): a etiqueta da lista, `venda` "Venda" (a venda de balcão, também a do site) ou `locacao_compra` "Locação com compra". Outra coisa que a origem (balcão ou site, `origem_site`). `motivo_cancelamento`: o motivo da `cancelada`, ou nulo.
- `proposta_vence_em`: na `proposta`, a data em que ela vence sem resposta (último envio + 7 dias corridos, no fuso da filial, `VEN-13`); nos outros estados, nula.
- `comissao_centavos`: a comissão viva da venda (não estornada), ou nula.
- `contrato_pdf_disponivel` (`VEN-15`): o contrato da venda tem PDF (o assinado ou o gerado), o mesmo `contrato.pdf_disponivel` do detalhe. Na lista, o botão "Contrato" da vendida aparece só com ele; sem contrato, `false`.
- `acoes`: o que a pessoa pode fazer agora. `editar`, `enviar` e `pedir_aprovacao` só em `interessado`, `proposta` e `negociacao`, sem contrato; `registrar_resposta` só em `proposta`; `perder` nos estados em andamento (com a entrada paga, só gerente e administrador); `preparar_assinatura` em `proposta` e `negociacao` sem contrato; `cancelar_assinatura` com o contrato não assinado e a entrada não paga; `copiar_link_contrato` com o contrato enviado (ou gerado com o PDF pronto) e não assinado; `reenviar_contrato` com contrato; `registrar_transferencia` na `vendida` sem transferência, para administrador e gerente. Na venda do site sem vendedor, `perder` é `false` para o vendedor até ele assumir (`VEN-28`, ponto T-483 seg · 4). `assumir: {"permitido", "motivo"}` (`VEN-28`). `apagar_dados_interessado: {"permitido", "motivo", "janela"}` (`VEN-28`, `AUD-06`): `permitido` só para o administrador (o suporte, não), na venda sem cadastro que ainda tem o celular; `janela` só no detalhe e com `permitido` (na lista, `null`), ver "POST /api/vendas/{id}/apagar-dados-interessado/". `trocar_vendedor: {"permitido", "motivo", "janela"}` (`VEN-28`, "Trocar o vendedor"): `permitido` só para o gerente e o administrador da filial (o suporte, não), na venda de balcão em andamento que já tem vendedor; `motivo` sempre `null` (sem `permitido`, o botão não aparece); `janela` só no detalhe e com `permitido` (na lista, `null`), ver "PATCH /api/vendas/{id}/vendedor/".

### Detalhe

O item da lista mais:

```json
{
  "calculo": {
    "preco_tabela_centavos": 2290000, "desconto_pct": "8.00", "desconto_centavos": 183200,
    "preco_final_centavos": 2106800, "forma": "entrada_parcelas", "entrada_centavos": 500000,
    "saldo_centavos": 1606800, "num_parcelas": 12, "juros_pct": "0.00",
    "parcela_centavos": 133900, "ultima_parcela_centavos": 133900,
    "total_parcelas_centavos": 1606800, "comissao_centavos": 63204, "comissao_pct": "3.00",
    "precisa_aprovacao": true, "limite_desconto_pct": "5.00"
  },
  "aprovacao": {
    "situacao": "pendente", "pedido_id": 41, "desconto_pedido_pct": "8.00",
    "desconto_aprovado_pct": null, "motivo_recusa": null,
    "texto": "Pedido de 8% enviado para Rodrigo Pinheiro. Você não edita a proposta até ele decidir."
  },
  "contrato": {
    "id": 88, "status": "enviado", "modelo": "Compra e venda", "versao": 1,
    "enviado_em": "2026-10-07T13:05:00Z", "assinado_em": null, "pdf_disponivel": true,
    "situacao_texto": "Aguardando assinatura. O cliente assina pelo celular.",
    "enviado_para": "diego.martins@exemplo.com.br",
    "enviado_texto": "Contrato enviado · 07 out, 10:05 · diego.martins@exemplo.com.br"
  },
  "conta_entrada": {
    "id": 5120, "status": "aberta", "valor_centavos": 500000, "vencimento": "2026-10-07",
    "rotulo": "Entrada de R$ 5.000,00", "texto": "Aguardando pagamento · vence hoje",
    "pago_em": null, "forma_texto": null
  },
  "documentos": null,
  "perder_texto": "A venda sai das abertas e o veículo fica livre para outra proposta.",
  "conclusao_texto": null,
  "envio_texto": null
}
```

- `calculo` é nulo na venda da quitação. `comissao_pct` (fase 1c, `FIN-09`): o percentual da comissão da empresa, para "Comissão Bruna (3%)"; vem também no `simular`.
- `aprovacao` é nula sem pedido; `situacao`: `pendente`, `aprovado`, `recusado` ou `cancelado` (o último pedido). `texto` (`VEN-19`): pendente, "Pedido de 8% enviado para Rodrigo Pinheiro. Você não edita a proposta até ele decidir." (com mais de um gerente na filial, "para o gerente"); recusado, "Desconto de 8% recusado por Rodrigo Pinheiro: margem baixa neste mês. Dê até 5% ou peça uma nova aprovação."; nos outros, nulo.
- `contrato` (`VEN-15`): o contrato ligado à venda, com o resumo de `contratos` e a `situacao_texto`: "Contrato gerado", "Aguardando assinatura. O cliente assina pelo celular.", "Contrato assinado", "Contrato cancelado" e, na venda perdida, "Cancelado · venda perdida". Nulo antes de preparar a assinatura e depois de cancelá-la.
  - `enviado_para`: o e-mail do cliente para onde o link foi (o envio sai por e-mail quando o cliente tem e-mail, ADR 0034). Nulo antes do envio e sem e-mail no cadastro; o suporte vê mascarado (`AUD-09`).
  - `enviado_texto` (`VEN-19`): "Contrato enviado · 07 out, 10:20 · diego.martins@exemplo.com.br", no fuso da filial; sem e-mail, "Contrato enviado · 07 out, 10:20". Nulo antes do envio.
- `conta_entrada` (`VEN-15`): a entrada (ou o total à vista) em Contas a receber. `texto`: "Aguardando pagamento · vence hoje", "Aguardando pagamento · venceu em 07/10/2026", "Paga em 07 out, 11:02 · Pix" (no fuso da filial; sem a forma, "Paga em 07 out, 11:02") ou "Cobrança cancelada". `pago_em` e `forma_texto` ("Pix", "Dinheiro", "Cartão de débito"...) só na paga; nulos nos outros. Nula sem assinatura.
- `documentos` (etapa "Documentos", `VEN-14`, `VEN-19`): só em `proposta` ou `negociacao` com cliente e sem contrato. `pendencias`: os códigos de `clientes` (`CLI-03`, os mesmos do cadastro: `cnh_frente`, `consentimento`, `endereco`…); `gravidade` `alerta` ou `critica`; `texto`: "Falta completar o cadastro de Diego Martins para preparar a assinatura."; bloqueado, "Diego Martins está bloqueado e não pode comprar. A assinatura fica liberada depois do desbloqueio." (mais "Peça o desbloqueio ao gerente." para o vendedor); inativo, "Diego Martins está inativo e não pode comprar. O gerente ou o administrador reativa o cadastro."; `pode_preparar` falso em todos esses.
- `perder_texto` (`VEN-19`): o texto do diálogo "Marcar como perdida": "A venda sai das abertas e o veículo fica livre para outra proposta."; com a entrada paga, "A entrada de R$ 5.000,00 já foi paga. O valor vira um reembolso a fazer para o cliente." (gerente e administrador) ou "Só o gerente ou o administrador marca como perdida uma venda com a entrada paga." (vendedor). Nulo nos outros casos em que a pessoa não marca, inclusive o vendedor na venda do site que ninguém assumiu (`VEN-28`).
- `envio_texto` (`VEN-19`, T-503): o texto do estado "Proposta enviada", o mesmo do `POST /enviar/`, para não sumir ao recarregar. Em `proposta`, "Proposta enviada para diego@exemplo.com em 07 out. Sem resposta do cliente, ela vence em 14 out."; em `negociacao` a proposta não vence e fica só a primeira frase; sem e-mail no cadastro, "A proposta foi salva, mas este cliente não tem e-mail cadastrado. Copie o link e envie para ele.". Nulo nos outros estados. O suporte vê o e-mail mascarado (`AUD-09`).
- `conclusao_texto` (`VEN-19`), na venda de balcão `vendida`: "Venda concluída. As 12 parcelas estão em Contas a receber, a comissão de R$ 632,04 foi lançada e o veículo saiu da frota de locação." (sem parcelas na venda à vista; sem a comissão sem o recurso `vendas_comissoes`).

### GET /api/vendas/ · GET /api/vendas/{id}/

Lista paginada (cursor) das vendas das filiais da pessoa, filtrada pela filial do `X-Filial` (`USR-07`), mais nova primeiro (com `?ordem=ultimo_contato`, da mais antiga para a mais recente pelo último contato, só as de balcão: as "Propostas para retornar" da `VEN-16`, fase 1c). Query: `?status=`, `?aba=abertas|minhas|aguardando|vendidas` (abertas = `interessado`, `proposta`, `negociacao` e `aguardando_aprovacao`), `?mes=AAAA-MM` (nas vendidas, pelo mês da venda; nas outras, pelo da criação, no fuso `America/Sao_Paulo`), `?filial=<id>`, `?origem=`, `?transferencia_pendente=true`, `?veiculo=<id>`, `?cliente=<id>`, `?busca=` (T-503). Detalhe de outra filial ou de outro vendedor (para o vendedor): 404.
- `?busca=` (T-503, a busca "Cliente, veículo ou número" da tela `Vendas`): o texto, sem diferença de maiúsculas, em qualquer parte do nome do cliente ou do interessado sem cadastro (`VEN-14`), da marca e do modelo do veículo ("Honda CB 300F", "pop 110"), da placa (com ou sem hífen: "RTA-2C55" ou "rta2c55") ou do número da venda ("VEN-0177" ou "177"). Combina com os outros filtros e com o escopo de quem pede (o vendedor busca só nas dele). Vazio ou só espaços não filtra. O suporte Giro vê o nome do interessado mascarado (`AUD-09`) e por isso não busca por ele; o nome do cliente com cadastro, sim.

### POST /api/vendas/simular/

A tela chama a cada mudança (ADR 0005); não grava.
Corpo: `{ "veiculo_id" | "venda_id", "forma", "desconto_pct", "entrada_centavos", "num_parcelas" }`. Com `venda_id`, parte da venda (preço de tabela copiado, desconto já aprovado).
200: o `calculo` acima mais `erros` (`{ "campo": ["mensagem"] }`, vazio quando tudo fecha). 409 `VEN-01` com o veículo fora de `a_venda` ou sem valor de venda.

### POST /api/vendas/

A Nova venda.
```json
{
  "veiculo_id": 702,
  "cliente_id": 1312,
  "interessado": { "nome": "Carla Mendes", "celular": "85988771100" },
  "forma": "entrada_parcelas", "desconto_pct": "8.00",
  "entrada_centavos": 500000, "num_parcelas": 12,
  "acao": "interessado | enviar | pedir_aprovacao",
  "motivo": "Cliente fiel"
}
```
- `cliente_id` ou `interessado` (um dos dois). Só a ação `interessado` aceita o interessado sem cadastro (`VEN-14`).
- `interessado`: forma e desconto opcionais; desconto acima de 5% recusado.
- `enviar`: cliente com CPF (400 em `cliente_id`, "Cadastre o cliente com o CPF para enviar a proposta." ou "Complete o CPF do cliente para enviar a proposta."), forma completa, desconto até o limite (400 em `desconto_pct`, "Acima de 5% precisa do gerente. Use Pedir aprovação."). Nasce em `proposta`, e o PDF e o e-mail saem como no `POST /enviar/`.
- `pedir_aprovacao`: como `enviar`, com o desconto acima do limite (400 se não passar: "Até 5% você dá sem o gerente. Use Salvar proposta."); nasce em `aguardando_aprovacao` com o estado de antes `interessado`, abre o pedido `APR-01` e lança a comissão `pendente` (`FIN-09`). `motivo` vai para o pedido.
- O vendedor é quem cria (`FIN-09`); a filial é a do veículo.
- 201: o detalhe, mais `email_enviado` e `texto` (T-503, `VEN-15`, `VEN-19`): com `enviar`, os mesmos do `POST /enviar/` (`true` e "Proposta enviada para ... Sem resposta do cliente, ela vence em 14 out."; sem e-mail no cadastro, `false` e "A proposta foi salva, mas este cliente não tem e-mail cadastrado. Copie o link e envie para ele."); nas outras ações, os dois nulos. 409 `VEN-01` (veículo fora de `a_venda` ou sem valor de venda); 409 `VEN-10` "Este veículo tem uma venda em andamento (VEN-0177)." (com `detalhes.venda_id` da venda aberta) quando a ação abre a venda (`proposta` ou `aguardando_aprovacao`) e já há outra aberta; o `interessado` não conta.

### PATCH /api/vendas/{id}/

Campos da proposta: `cliente_id`, `interessado` (só sem cliente), `forma`, `desconto_pct`, `entrada_centavos`, `num_parcelas`. Os juros são copiados da empresa de novo; a comissão pendente acompanha o preço (`FIN-09`); o motivo da recusa sai. O link público e o PDF da proposta de antes deixam de valer (S-15, revisão da Segurança no #650): o token é anulado e a venda deixa de apontar para o PDF (o arquivo fica guardado, ADR 0009); o próximo "Enviar" ou "Copiar link" grava o PDF de agora.
- 400 em `desconto_pct` acima do limite (até o desconto aprovado, passa). Em `proposta` e `negociacao`, o cliente com CPF e a forma completa continuam obrigatórios.
- 409 `APR-01` "A venda está esperando o gerente. Espere a decisão ou cancele o pedido." em `aguardando_aprovacao`; 409 `VEN-06` "Cancele a assinatura para mudar a proposta." com contrato; 409 `transicao_venda` "Esta venda não se edita mais." em `vendida`, `perdida` e `cancelada`.

### POST /api/vendas/{id}/enviar/

Sem corpo. `interessado` → `proposta` (pede o cliente com CPF, a forma e o desconto até o limite; 409 `VEN-10` se o veículo já tem venda aberta), ou reenvio em `proposta`/`negociacao` sem mudar o estado. Grava `proposta_enviada_em` (e `entrou_proposta_em` na primeira vez).
200: `{ "email_enviado": true, "texto": "Proposta enviada para diego@exemplo.com em 07 out. Sem resposta do cliente, ela vence em 14 out.", "venda": { ...detalhe } }`. 409 `APR-01` em `aguardando_aprovacao`.

**PDF e e-mail (fase 1c, `VEN-15`, ADR 0042, item 8).** Depois do commit, a tarefa `vendas_enviar_proposta` grava o PDF da proposta (texto fixo do sistema, com a marca da locadora: veículo, preço de tabela, desconto, preço final, forma, entrada, parcelas, até quando vale e quem atende; a troca entra na fase 2) no armazenamento privado e o manda por e-mail ao cliente, anexo (`proposta-VEN-0177.pdf`; assunto "Moto Rápida: proposta da VEN-0177"). Nada vai pelo WhatsApp do sistema. Cada envio grava o PDF de novo (o arquivo antigo fica guardado); a tarefa de um envio mais antigo não manda nada.
- `email_enviado`: `true` quando o cliente tem e-mail no cadastro. Sem e-mail, a venda muda de estado do mesmo jeito (conta como enviada, e o vencimento corre dali), o PDF é gravado e `email_enviado` vem `false`.
- `texto` (`VEN-19`), pronto para a tela: com e-mail, "Proposta enviada para diego@exemplo.com em 07 out. Sem resposta do cliente, ela vence em 14 out." (em `negociacao`, só a primeira frase, porque a proposta não vence); sem e-mail, "A proposta foi salva, mas este cliente não tem e-mail cadastrado. Copie o link e envie para ele."
- A volta da aprovação (`VEN-13`, 23 nov 2026) não manda o e-mail sozinha: o envio é o do botão.

### POST /api/vendas/{id}/resposta/

`{ "nota": "Quer pensar até sexta" }` (até 300, opcional; vai só para a auditoria). `proposta` → `negociacao`. 200: o detalhe. Fora de `proposta`: 409 `transicao_venda`.

### POST /api/vendas/{id}/pedir-aprovacao/

`{ "desconto_pct": "8.00", "motivo": "Cliente fiel" }`. De `interessado`, `proposta` ou `negociacao` para `aguardando_aprovacao`, guardando o estado de antes; abre o pedido `APR-01` (`valor_centavos` = o desconto em reais, que os "Descontos aprovados" da `APR-12` somam; o `resumo` traz veículo, tabela, com desconto, desconto e forma) e lança ou recalcula a comissão `pendente`.
- 400 em `desconto_pct` até o limite (ou até o já aprovado); 400 sem cliente com CPF ou sem forma.
- 409 `pedido_pendente` se já há pedido pendente; 409 `VEN-10` vindo de `interessado` com outra venda aberta do veículo.

**A decisão** sai nas rotas de `aprovacoes` (`APR-07`, `APR-09`) e volta pelo evento `aprovacoes.pedido_decidido`:
- aprovado: `aprovacao = aprovado`, `desconto_aprovado_pct` = o pedido, volta ao estado de antes; a que vinha de `interessado` vira `proposta` e é enviada sozinha na aprovação (`VEN-13`, decisão do dono de 18 nov 2026, #665): a tarefa `vendas_enviar_proposta` grava o PDF e manda o e-mail depois do commit, como no "Enviar", e a data da aprovação é a do envio; sem e-mail no cadastro, vale o "Cliente sem e-mail" da `VEN-19` (só o PDF, para o "Copiar link"). A que vinha de `proposta` ou `negociacao` não é reenviada: o vendedor usa "Enviar". A que volta para `proposta` recomeça o prazo (`proposta_enviada_em` = agora);
- recusado: desconto 0, preço e comissão pendente refeitos, `motivo_recusa` gravado, volta ao estado de antes (a `proposta` recomeça o prazo) e o vendedor é avisado no sino ("Desconto da VEN-0177 recusado: Margem baixa", `tipo = "desconto_recusado"`, link `/vendas/{id}`);
- cancelado (quem pediu desistiu): como recusado, sem motivo nem aviso.

### POST /api/vendas/{id}/perder/

`{ "motivo": "Comprou em outra loja" }` (obrigatório, até 200; 400 "Informe o motivo."). De qualquer estado em andamento para `perdida`; cancela o pedido de desconto pendente (o pedido vai para `cancelado`) e estorna a comissão pendente (`FIN-09`). O vendedor perde as próprias vendas; gerente e administrador, as da filial. 200: o detalhe. Fora dos estados em andamento: 409 `transicao_venda`.

A venda do site sem vendedor (`VEN-28`, ponto T-483 seg · 4): o vendedor recebe 403 `{"codigo": "VEN-28", "mensagem": "Assuma a venda antes de marcar como perdida."}`, e a venda não muda; depois de assumir, perde como nas dele. O gerente e o administrador perdem sem assumir, e a venda fica perdida sem vendedor (o evento grava quem marcou).

### POST /api/vendas/{id}/apagar-dados-interessado/

"Apagar dados do interessado" (`VEN-28`, "Correção e exclusão a pedido do visitante"; `AUD-06`; pontos T-483 seg · 1 e 2). Só o administrador; outros perfis, 403; suporte, 403 `PLT-07` "No modo suporte você não apaga dados do interessado.".

A janela vem do detalhe, em `acoes.apagar_dados_interessado.janela` (a tela só mostra):

```json
{
  "permitido": true,
  "motivo": null,
  "janela": {
    "titulo": "Apagar dados do interessado",
    "texto": "O nome e o celular de Carla Souza saem destas vendas, sem volta:",
    "vendas": [
      {"id": 5, "codigo": "VEN-0005", "veiculo": "Honda Biz 125"},
      {"id": 6, "codigo": "VEN-0006", "veiculo": "Honda CG 160 Fan"}
    ],
    "em_andamento": "A venda em andamento vai para perdida.",
    "aviso": "Use só quando a pessoa pedir."
  }
}
```

- `vendas`: todas as vendas sem cadastro da empresa com o celular da venda aberta, de todas as filiais, do site ou do balcão, em qualquer estado, na ordem do código. `em_andamento` é `null` quando nenhuma está em andamento. Os botões são "Apagar dados" e "Cancelar".
- Pedido: `{ "motivo": "Pedido por telefone em 08 out" }` (obrigatório; 400 `motivo` "Informe o motivo.").
- 200: `{"mensagem": "Dados do interessado apagados em 3 vendas.", "venda": <detalhe>}` (com 1, "em 1 venda").
- Todas aquelas vendas ficam com o nome "Interessado anonimizado", sem celular e sem o nome digitado no site. A em andamento vai para `perdida` com o motivo "Dados apagados a pedido do titular" (o pedido de aprovação pendente vai para `cancelado`, `VEN-13`), com o evento `venda.perder`; a perdida continua com o motivo de antes. Veículo, datas, origem, filial e vendedor ficam.
- Auditoria: um `venda.anonimizar_interessado` por venda, com o administrador, o IP, o motivo e a regra `AUD-06`, `depois: {"nome": {"alterado": true}, "celular": {"alterado": true}}`, sem o valor de antes.
- A venda que já não tem o celular (outro administrador apagou antes): 409 `{"codigo": "VEN-28", "mensagem": "Os dados deste interessado já foram apagados."}`. O mesmo 409 vale para a venda com cadastro (que segue a anonimização do cliente, `AUD-06`, e não mostra o botão).
- A anonimização do cliente (`AUD-06`, `clientes.titular.anonimizar`) apaga também o `nome_no_site` das vendas dele.

### PATCH /api/vendas/{id}/vendedor/

"Trocar vendedor" (`VEN-28`, "Trocar o vendedor"; pontos T-483 qa · 2, 3 e 4, padrão A; tela `Venda`, painel "Veículo e cliente"). Gerente e administrador, nas vendas das filiais deles; o vendedor não troca nem vê a ação. Vale para toda venda de balcão em andamento (`interessado`, `proposta`, `negociacao`, `aguardando_aprovacao`), do site ou não, que já tem vendedor.

A janela vem do detalhe, em `acoes.trocar_vendedor.janela` (a tela só mostra; nenhum texto é montado na tela):

```json
{
  "permitido": true,
  "motivo": null,
  "janela": {
    "titulo": "Trocar vendedor",
    "texto": "Quem você escolher passa a ser o vendedor desta venda e recebe a comissão dela.",
    "pessoas": [
      {"id": 3, "nome": "Bruna Alves", "texto": "Bruna Alves passa a ser o vendedor desta venda e recebe a comissão dela.", "atual": true},
      {"id": 1, "nome": "Mariana Costa", "texto": "Mariana Costa passa a ser o vendedor desta venda e recebe a comissão dela.", "atual": false},
      {"id": 2, "nome": "Rodrigo Pinheiro", "texto": "Rodrigo Pinheiro passa a ser o vendedor desta venda e recebe a comissão dela.", "atual": false}
    ],
    "botao": "Trocar vendedor"
  }
}
```

- `pessoas`: quem pode ser vendedor da venda, por nome: pessoa ativa da filial da venda com o perfil vendedor, gerente ou administrador (o administrador vale em todas as filiais, `USR-07`). Inativa ou com convite pendente não entra. A janela abre na pessoa com `atual: true` (o vendedor de agora), com o `texto` da janela; escolhida outra pessoa, a frase passa a ser o `texto` dela. Com a `atual` escolhida, o botão "Trocar vendedor" da janela fica desligado.
- Pedido: `{"vendedor_id": 1}`.
- 200: `{"mensagem": "Vendedor trocado para Mariana Costa.", "venda": <detalhe>}`. A tela mostra a mensagem e recarrega a venda. Escolher o vendedor atual não muda nada (200, sem evento).
- Muda o vendedor, com o evento `venda.trocar_vendedor` (`antes: {"vendedor": "Bruna Alves"}`, `depois: {"vendedor": "Mariana Costa"}`, regra `VEN-28`). A comissão `pendente` do pedido de desconto passa ao vendedor novo (estornada a do anterior, lançada a do novo, `FIN-09`); a da venda concluída é de quem for o vendedor quando ela virar `vendida`.
- Recusas (a tela só mostra a `mensagem`):

| Caso | Resposta |
| --- | --- |
| Pessoa fora da lista (inativa, outra filial, outro perfil, id que não existe) | 400 `{"campos": {"vendedor_id": ["Escolha uma pessoa ativa que vende nesta filial."]}}` |
| Venda fora de andamento (`vendida`, `perdida`, `cancelada`) | 409 `{"codigo": "transicao_venda", "mensagem": "Esta venda não troca mais de vendedor."}` |
| Venda da locação com intenção de compra | 409 `{"codigo": "VEN-29", "mensagem": "Esta venda segue a locação LOC-2910. Mude pela locação."}` |
| Venda do site ainda sem vendedor | 409 `{"codigo": "VEN-28", "mensagem": "Esta venda ainda não tem vendedor. Toque em Assumir."}` |
| Filial de fora | 403 `{"codigo": "USR-07", "mensagem": "Você não tem acesso a esta filial"}` |
| Outro perfil (vendedor, financeiro, vistoriador) | 403 `{"mensagem": "Seu perfil não tem acesso a esta ação."}` |
| Modo suporte (mesmo com "ver e editar") | 403 `{"codigo": "PLT-07", "mensagem": "No modo suporte você não troca o vendedor."}` |

Na etapa "Assinatura" (ADR 0042, item 6a, padrão A), a perda (marcada, vencida pela `AUT-19` ou pela `VEN-10`) também:
- cancela o contrato: o não assinado e o **assinado** (`contratos.services.cancelar_assinado`; o PDF assinado e a prova da assinatura ficam guardados), com o motivo "Venda perdida: <motivo>". O contrato continua ligado à venda e aparece como "Cancelado · venda perdida";
- cancela a conta da entrada em aberto (sem reembolso). Se o cliente pagar depois um Pix ou boleto já gerado, o pagamento vira a pendência "sem conta" do financeiro;
- com a entrada **paga**: só gerente ou administrador (403 `VEN-19` "Só o gerente ou o administrador marca como perdida uma venda com a entrada paga." para o vendedor), e o valor vira um `Reembolso` "a fazer" por Pix, com o motivo "Venda perdida com a entrada paga" (`DEV-02`; aviso aos gerentes da filial pelo financeiro).

### POST /api/vendas/{id}/assinatura/ (preparar)

Sem corpo. "Preparar assinatura", da etapa "Documentos" para a "Assinatura" (`VEN-15`; ADR 0042, item 6). A venda continua em `proposta` ou `negociacao`. Na mesma transação:
1. o contrato com o modelo publicado de compra e venda (finalidade `venda`), com os marcadores `venda.*`; o PDF e o envio do link saem depois do commit, como na retirada (`contratos`);
2. a conta da entrada (tipo `entrada`; observação "Pagamento à vista" na forma à vista), valor = `entrada_centavos`, vencimento hoje no fuso da filial, com `aguarda_retirada = true`: não fica `vence_hoje` nem `atrasada`, não entra na régua (`AUT-03`) nem no bloqueio (`CLI-05`) e não tem multa nem juros. Paga-se por Pix ou boleto do parceiro ou no caixa, pelas rotas do financeiro.

200: o detalhe, com `contrato` e `conta_entrada`. Erros:
- 409 `APR-01` em `aguardando_aprovacao`; 409 `transicao_venda` "A assinatura sai de uma proposta enviada." fora de `proposta` e `negociacao`; 409 `VEN-06` "A assinatura desta venda já foi preparada.";
- 409 `VEN-02` com o desconto acima do limite e não aprovado; 400 sem cliente com CPF ou sem forma;
- 409 `CLI-05` "O cliente está bloqueado e não pode comprar." ou "O cliente está inativo e não pode comprar."; 422 `CLI-03` "Complete o cadastro do cliente antes da assinatura." (com `detalhes.pendencias`);
- 409 `VEN-01` "Este veículo não está mais à venda.";
- 422 `IMP-04` "Publique um modelo de contrato de compra e venda antes de concluir a venda." com `detalhes.link = "/admin/contratos"`.

### DELETE /api/vendas/{id}/assinatura/ (cancelar)

"Cancelar a assinatura" (`VEN-19`): o contrato não assinado vai para `cancelado` e a conta da entrada em aberto para `cancelada`; nada se apaga, a venda fica no estado em que estava e volta a se editar. 200: o detalhe (com `contrato` e `conta_entrada` nulos).
- 409 `VEN-06` "A entrada já foi paga. Para desfazer, marque a venda como perdida.";
- 409 `VEN-06` "O cliente já assinou o contrato. Para mudar a proposta, marque esta venda como perdida e faça uma nova." (ADR 0042, item 6a);
- 409 `transicao_venda` "Esta venda não tem assinatura para cancelar.".

### O contrato da venda

| Rota | O que faz |
| --- | --- |
| `POST /api/vendas/{id}/contrato/link/` | "Copiar link para assinar" (T-411, S-15): token novo agora, o anterior deixa de valer. 200 `{ link, expira_em, aviso, contrato }` com `Cache-Control: no-store`; o limite de chamadas é o da locação. 409 `sem_contrato`, `contrato_em_preparo`, `contrato_assinado`; 403 `PLT-07` para o suporte |
| `POST /api/vendas/{id}/contrato/reenviar/` | novo link e novo envio (o anterior deixa de valer). 202 `{ contrato_id, status }`; 409 `sem_contrato` |
| `GET /api/vendas/{id}/contrato/pdf/` | URL de 15 minutos do PDF (o assinado, se houver; AUD-05). Também na venda `vendida` (o "Recibo" vira "Contrato", `VEN-15`) e no cancelado da perdida. 404 sem PDF |

A assinatura é a da locação (`/api/publico/assinaturas/...`): o nome confere com o cadastro, grava IP, data e hora e aparelho, e publica `contratos.contrato_assinado`.

### Conclusão: `vendida` (`VEN-06`, `VEN-15`; ADR 0042, item 7)

Com o contrato assinado e a entrada paga (ou sem conta de entrada), em qualquer ordem, na transação do evento que completou a segunda condição (assinantes de `contratos.contrato_assinado` e `financeiro.parcela_paga` com `tipo = "entrada"`). Ator Sistema; idempotente.
1. `vendida_em` = agora; `proposta`/`negociacao` → `vendida` (auditoria `venda.concluir`, `VEN-06`);
2. o veículo `a_venda` → `vendido` (origem na venda) e os outros `interessado` dele → `perdida` "veículo vendido" (`VEN-10`);
3. forma `entrada_parcelas`: as parcelas em Contas a receber (tipo `parcela`, 1..n), a 1ª um mês depois do dia da venda e as outras no mesmo dia dos meses seguintes (no mês sem o dia, o último), a diferença de centavos na última; nascem normais (régua, multa e juros da `FIN-03`, pela cláusula do contrato). VEN-0177 vendida em 07 out: 12 × R$ 1.339,00, de 07/11/2026 a 07/10/2027;
4. a comissão pendente é recalculada sobre o preço final e confirmada (paga no dia 5 do mês seguinte); sem pendente, nasce e é confirmada (`FIN-09`). VEN-0177: R$ 632,04;
5. a transferência no Detran vira tarefa (`VEN-17`, abaixo).

Se o veículo não estiver mais `a_venda` (a trava da `VEN-10` impede), a venda não conclui, a baixa e a assinatura gravam, o erro vai para o Sentry e os gerentes e administradores recebem o aviso `venda_nao_concluida`.

### POST /api/vendas/{id}/transferencia/

Perfis: administrador e gerente da filial (recurso `vendas_comissoes`). `{ "feita_em": "2026-10-15" }` (não depois de hoje, não antes da venda). Para as duas origens; a da quitação também continua pela rota da locação.
- 200: o detalhe, com `transferencia.pendente = false`.
- 409 `VEN-17` (`VEN-11` na venda da locação) "A transferência desta venda já foi registrada."; 409 "A transferência sai depois de a venda ser concluída." fora de `vendida`; na venda da locação antes da quitação, 409 `VEN-29` "A transferência sai depois da quitação da LOC-2910."; 400 em `feita_em`; 403 para os outros perfis.

### Rotas a seguir

| Rota | Fase | O que faz |
| --- | --- | --- |
| `POST /api/vendas/{id}/cancelar/` | 2 | cancelamento (`VEN-07`); até lá não há rota, e `vendas.services.cancelar` responde 409 `VEN-07` "O cancelamento de venda ainda não está disponível." |

### POST /api/vendas/{id}/proposta/link/ (fase 1c)

"Copiar link" (`VEN-15`, `VEN-19`), como o link do recibo da devolução (T-411, S-15). Quem mexe na venda (o vendedor nas dele, gerente e administrador nas da filial); o suporte não gera link (403 `PLT-07` "No modo suporte você não gera link para o cliente."). Sem corpo.
- Só com a proposta enviada e aberta (`proposta` ou `negociacao`); fora disso, 409 `transicao_venda` "O link existe só para a proposta enviada e ainda aberta.". Cliente anonimizado: 409 `titular_anonimizado`.
- Anonimização do titular (`AUD-06`, padrão A do dono, #665): `clientes.titular` apaga o PDF da proposta de todas as vendas do cliente (a pasta `<schema>/vendas/venda/<id>/`, com as versões antigas) e anula o link; a venda continua, com o cliente anonimizado.
- Grava o PDF de novo a cada link (o do link é sempre o da proposta de agora); cria um token de 32 bytes (`secrets.token_urlsafe`), guarda só o hash SHA-256 e o vencimento (7 dias); o token anterior deixa de valer (um vivo por venda). Não envia nada e não muda o estado nem o vencimento da proposta.
- 200, com `Cache-Control: no-store`: `{ "link": "https://motorapida.giro.ceo/proposta#<token>", "expira_em": "2026-10-14T13:00:00Z", "aviso": "O link anterior deixa de valer." }`. O token vai no fragmento do link: não chega a log de servidor nem ao `Referer`, e aparece só nesta resposta.
- Limites: 5 por hora por venda e 20 por hora por pessoa (429).
- Auditoria `venda.copiar_link_proposta` (segurança, regra `S-15`), com o vencimento e sem o token.
- Desligado por `GIRO_PROPOSTA_PUBLICA` (padrão: desligado, até a revisão da Segurança e a página `/proposta` do frontend): 409 `proposta_publica_desligada` "O link da proposta ainda não está disponível. Use Enviar para mandar a proposta.", sem gerar nada.

### POST /api/publico/propostas/consultar/ (fase 1c)

A página pública `/proposta` lê o token do fragmento e o manda no corpo: `{ "token": "<token>" }`. Sem login, no host da empresa (o schema vem do host), com o recurso `vendas_comissoes`. **Diferença do desenho:** a ADR 0042 (item 14) escreveu `GET /api/publico/propostas/{token}/`; a rota segue o padrão do recibo e da assinatura (S-15), com o token no corpo de um POST e não na URL, para não ir a log de servidor, de proxy nem ao histórico do navegador.
- 200, com `Cache-Control: no-store` e `X-Robots-Tag: noindex`:
```json
{
  "empresa": { "nome_exibicao": "Moto Rápida", "logo_url": null, "cor_marca": null },
  "proposta": {
    "codigo": "VEN-0177", "cliente_primeiro_nome": "Diego", "veiculo": "Honda CB 300F",
    "vence_em": "2026-10-14", "pdf_url": "https://...", "pdf_url_expira_em": "2026-10-07T13:15:00Z"
  }
}
```
  Só o primeiro nome do cliente e o veículo sem a placa; o resto está no PDF, por URL assinada de 15 minutos (`AUD-05`).
- 404 para token desconhecido ou anulado (sem dizer qual: o link novo, a edição da proposta e a anonimização do titular anulam), com o link desligado e com o cliente anonimizado; 410 `link_expirado` depois dos 7 dias ou com a venda fora de `proposta`/`negociacao` (vendida, perdida). Não é de uso único.
- Limites: 10 por minuto por IP e 20 por minuto por token (429).
- Cada abertura grava `venda.proposta_aberta` (segurança, ator Sistema, regra `VEN-15`, IP truncado na rede e aparelho), no máximo uma por token por dia.

### GET /api/vendas/resumo/?filial=&mes= (fase 1c)

Os números da tela `Vendas` e do início do vendedor (`VEN-08`, `VEN-09`, `VEN-12`, `VEN-16`, `VEN-19`; ADR 0042, item 13). Administrador, gerente, vendedor (só os números dele, `USR-08`) e financeiro. Filiais do `X-Filial` (`USR-07`); `?filial=` escolhe uma delas; `?mes=AAAA-MM` (padrão: o mês de hoje; fora do formato, 400 em `mes`). A venda de balcão e a da locação com intenção de compra (`VEN-29`: no mês da retirada, em Interessados, vendido, meta e ticket; ponto T-523 · 6, opção A: outubro do exemplo fica 13, 6, 3, 5 e conversão 5 ÷ 13 = 38%), com as datas em `America/Sao_Paulo`.
```json
{
  "mes": "2026-10-01", "subtitulo": "Vendas de outubro · Filial Centro",
  "funil": { "interessados": 12, "proposta": 6, "negociacao": 3, "vendido": 4 },
  "conversao": { "vendidas": 4, "criadas": 12, "pct": 33 },
  "vendido": {
    "quantidade": 4, "soma_centavos": 3120000, "ticket_centavos": 780000,
    "comissao_centavos": 93600, "vazio": null,
    "mes_anterior": { "quantidade": 4, "soma_centavos": 5500000, "ticket_centavos": 1375000 }
  },
  "em_negociacao": {
    "quantidade": 3, "soma_centavos": 5606800, "aguardando_aprovacao": 1,
    "aguardando_texto": "desconto acima de 5%"
  },
  "a_venda": 9,
  "meta": {
    "valor_centavos": 5000000, "vendido_centavos": 3120000, "pct": 62, "faltam_dias": 24,
    "texto": "62% de R$ 50.000,00 · faltam 24 dias"
  },
  "transferencias_pendentes": 1,
  "propostas_para_retornar": [
    { "venda_id": 177, "codigo": "VEN-0177", "comprador_nome": "Diego Martins", "celular": "85983332211",
      "veiculo": "Honda CB 300F · RTA-2C55", "valor_centavos": 2106800,
      "status": "aguardando_aprovacao", "forma_texto": "entrada + 12×",
      "situacao_texto": "Aguardando gerente", "ultimo_contato_em": "2026-10-07T12:00:00Z" }
  ],
  "propostas_vazio": null,
  "comissao_prevista": { "valor_centavos": 96800, "paga_em": "2026-11-05", "texto": "paga em 05 nov" }
}
```
- `funil` (`VEN-08`): interessados = criadas no mês (também as que nasceram em `proposta`); proposta = primeira entrada em `proposta` no mês; negociação = primeira entrada em `negociacao` ou `aguardando_aprovacao` no mês; vendido = `vendida` no mês e ainda `vendida`.
- `conversao`: vendidas ÷ criadas nos últimos 30 dias, inteiro para baixo; `pct` nulo sem venda criada.
- `vendido` (`VEN-12`): número, soma dos preços finais e ticket médio (`ROUND_HALF_UP`) das vendas que viraram `vendida` no mês e continuam `vendida`; `vazio`: "Sem vendas em outubro.". É a mesma leitura do bloco "Ticket médio do mês" do início (`painel.md`, T-487), que agora conta as vendas concluídas das duas origens.
- `vendido.comissao_centavos` (`FIN-09`, T-503): o "comissão R$ 936,00" de "Vendidas em outubro", que é a soma da comissão não estornada (`pendente`, `confirmada` ou `paga`) das mesmas vendas de `quantidade` e `soma_centavos`. Outubro: 3% de R$ 31.200,00 = R$ 936,00 (`FIN-10`). A venda da locação com intenção de compra não tem comissão de venda (`VEN-29`) e não muda o total, que continua R$ 936,00 com ela dentro (CA-523-05). A comissão estornada (venda cancelada pela `VEN-07`) sai do total, e o mês sem venda dá 0. Quem vê: o mesmo escopo do resumo e da lista, que já mostra a comissão de cada venda. O vendedor vê só a soma das vendas dele (`USR-08`); o administrador, o gerente e o financeiro veem a das filiais do escopo. A `FIN-09` não diz quem vê esse total, e por isso o escopo seguiu o que a lista já faz.
- `em_negociacao`: soma do preço final e número das vendas `proposta`, `negociacao` e `aguardando_aprovacao` (`VEN-19`: R$ 56.068,00 em 3 propostas abertas). `aguardando_texto` (`VEN-02`, T-503) é a linha do cartão "Aguardando aprovação", pronta: "desconto acima de 5%". O limite da venda é fixo em 5% (decisão do dono de 18 nov 2026); o "desconto sem aprovação" da empresa (`ConfiguracaoEmpresa.desconto_sem_aprovacao_pct`) e o do veículo (`VEI-14`) valem só para a locação e não mudam esse texto.
- `meta` (`VEN-09`): a do vendedor (a dele nas filiais) ou a das filiais (a soma das metas dos vendedores); `pct` inteiro para baixo; `faltam_dias` = dias corridos até o fim do mês, só no mês corrente (nulo nos outros); sem meta, `valor_centavos` e `pct` nulos e `texto` "Sem meta em outubro.".
- `transferencias_pendentes`: vendidas sem a transferência no Detran registrada (as duas origens).
- `propostas_para_retornar` (`VEN-16`): as abertas (`interessado`, `proposta`, `negociacao`, `aguardando_aprovacao`), da mais antiga para a mais recente pelo último contato, até 10; `celular` mascarado para o suporte. `status` e `forma_texto` (T-503) são os mesmos do item da lista ("Pix à vista", "entrada + 12×" ou vazio sem forma).
- `comissao_prevista` (`FIN-09`, `FIN-10`, T-503): a "Comissão prevista R$ 968 · paga em 05 nov" de "Minhas comissões" (tela `Vendedor`). `valor_centavos`: as comissões do vendedor confirmadas no mês pedido (de vendas e de locações) e ainda não pagas, as que saem no dia 5 do mês seguinte; a `pendente` (a venda esperando o gerente) fica fora. Outubro da Bruna: R$ 936,00 das 4 vendas + R$ 32,00 das 2 locações = R$ 968,00, sem os R$ 632,04 pendentes da CB 300F. `paga_em`: o dia 5 do mês seguinte; `texto`: "paga em 05 nov". Só para o vendedor (`USR-08`); nulo para os outros perfis. É outro número que `vendido.comissao_centavos`, que soma só as vendas do mês para o cartão "Vendidas em outubro" (R$ 936,00). `propostas_vazio`: para o vendedor sem abertas, "Você não tem propostas abertas."; nulo nos outros casos.
- O início do vendedor (`GET /api/painel/inicio/`, variante `vendedor`) traz `meta`, `funil` (com `conversao`) e `propostas` (`{ "abertas", "para_retornar", "vazio" }`) deste resumo; sem o módulo de vendas (`PLT-12`), nulos. O contador `propostas` do menu é o número de abertas.

### GET /api/vendas/metas/?filial=&mes= · PUT /api/vendas/metas/ (fase 1c)

Metas por vendedor, filial e mês (`VEN-09`). Administrador e gerente das filiais dele (403 para os outros perfis). A filial vem de `?filial=` (no `PUT`, de `filial_id`) ou da filial única do `X-Filial`; com "Todas as filiais" e sem filial escolhida, 400 em `filial` "Escolha a filial.".
- `GET` 200:
```json
{
  "filial": { "id": 1, "nome": "Filial Centro" }, "mes": "2026-10-01",
  "vendedores": [ { "vendedor": { "id": 3, "nome": "Bruna Alves" }, "valor_centavos": 5000000 } ],
  "soma_centavos": 5000000,
  "texto": "Defina a meta de cada vendedor da Filial Centro. Deixe em branco para ficar sem meta.",
  "ajuda": "A meta da filial é a soma das metas dos vendedores e se atualiza ao salvar."
}
```
  `vendedores`: os vendedores ativos ligados à filial, pelo nome, com `valor_centavos` nulo sem meta; `soma_centavos` nulo sem nenhuma meta.
- `PUT` `{ "filial_id": 1, "mes": "2026-10", "metas": [ { "vendedor_id": 3, "valor_centavos": 5000000 } ] }`: grava ou muda a meta de cada vendedor; `valor_centavos: null` tira a meta (a linha sai; é a única exclusão física aceita, porque meta não é registro de negócio com efeito). Responde o quadro do `GET`. Quem não é vendedor ativo da filial: 400 em `metas` "Escolha vendedores ativos desta filial."; valor menor que 1: 400.
- Auditoria `meta_venda.definir` (configurações, regra `VEN-09`, antes e depois) e `meta_venda.tirar` (com o valor de antes).

### Vencimento da proposta (`AUT-19`)

Tarefa `aut_19_vencer_propostas` (o Beat chama `aut_19_vencer_propostas_de_todas` às 02:40), por empresa com o recurso `vendas_comissoes`. A venda `proposta` cuja data local do último envio + 7 dias ≤ hoje vai para `perdida` com o motivo "proposta vencida" (enviada em 07 out, perdida na rodada de 14 out). `interessado`, `negociacao` e `aguardando_aprovacao` não vencem. Ator Sistema, regra `AUT-19`; idempotente.

### Trava do estoque (`VEN-10`)

Com venda aberta (`proposta`, `negociacao`, `aguardando_aprovacao`), "Voltar para a frota" e "Baixar" o veículo respondem 409 `{ "codigo": "VEN-10", "mensagem": "Este veículo tem uma venda em andamento (VEN-0177).", "detalhes": { "venda_id": 177 } }` (trava registrada por `vendas` em `veiculos.services.registrar_trava_do_estoque`).

## A venda da locação com intenção de compra (`VEN-29`, T-523)

```json
{
  "id": 179, "codigo": "VEN-0179", "status": "vendida", "origem": "locacao_compra",
  "origem_rotulo": "Locação com compra",
  "tipo_contrato": "locacao_compra", "tipo_contrato_rotulo": "Locação com compra",
  "motivo_cancelamento": null,
  "descricao": "Locação com compra da LOC-2910",
  "cliente": { "id": 1310, "nome": "Lucas Ferreira" },
  "veiculo": { "id": 655, "placa": "TBC5H21", "modelo": "Honda Pop 110i" },
  "filial": { "id": 1, "nome": "Filial Centro" },
  "vendedor": { "id": 3, "nome": "Bruna Alves" },
  "locacao": { "id": 2910, "codigo": "LOC-2910" },
  "valor": 1590000, "preco_final_centavos": 1590000,
  "forma": "", "forma_texto": "entrada + 104× semanais",
  "situacao_texto": "Vendida 07 out",
  "vendida_em": "2026-10-07T13:00:00Z",
  "comissao_centavos": null,
  "transferencia": { "feita_em": null, "registrada_por": null, "pendente": false }
}
```

Com os outros campos do item da lista: `calculo` nulo e todas as `acoes` `false` (`trocar_vendedor.permitido` também); `registrar_transferencia` só na ficha da locação, depois da quitação.

- **Nasce na retirada.** `locacoes` publica `locacoes.compra_retirada` na retirada (`LOC-17`) da locação com intenção de compra, e o assinante cria a venda na mesma transação (`vendas.services.criar_venda_da_locacao`, idempotente pela `locacao` única): já `vendida`, `vendida_em` = a retirada, o valor de venda gravado na locação na confirmação (`compra_valor_venda_centavos`; na locação de antes do plano do veículo, o valor de venda do veículo), cliente, veículo, filial e vendedor da locação. Sem contas a receber, sem contrato de compra e venda e sem comissão de venda (`FIN-09`: fica a da locação). O veículo continua `alugado`. Auditoria `venda.criar_da_locacao`, ator Sistema, regra `VEN-29`. Antes da retirada não há venda; a cancelada antes da retirada (`LOC-12`) nunca tem.
- **Conta como venda** no mês da retirada: o vendido do funil, a meta, o ticket médio e "Vendidas em <mês>" (`?aba=vendidas&mes=`), e também Interessados, pela data da retirada (ponto T-523 · 6, opção A; `vendas.resumo.q_criadas`). Nunca está em "Propostas abertas" nem em "Em negociação".
- **A venda segue a locação.** Editar, enviar, pedir desconto, preparar ou cancelar a assinatura, copiar o link, reenviar o contrato, marcar como perdida, cancelar (`VEN-07`), assumir e trocar o vendedor: 409 `{ "codigo": "VEN-29", "mensagem": "Esta venda segue a locação LOC-2910. Mude pela locação." }`.
- **Quitação.** O assinante de `locacoes.locacao_quitada` (`registrar_quitacao_da_locacao`) não cria outra venda: grava `locacao_quitada_em` na venda (auditoria `venda.quitacao_da_locacao`), passa o veículo de `alugado` para `vendido` (motivo "Quitação da LOC-2910", `VEN-06`), leva os interessados do veículo a `perdida` (`VEN-10`) e manda o aviso da transferência. Só a partir daí a transferência fica pendente. A locação que chegar à quitação sem venda (retirada antes da regra e não migrada) ganha a dela ali, com a data da retirada do evento.
- **Encerrada antes do fim** (`APR-02` aprovado ou encerramento por atraso): `locacoes` publica `locacoes.compra_encerrada_antes_do_fim` na aprovação do encerramento, e a venda vai para `cancelada` com `motivo_cancelamento` "Locação LOC-2910 encerrada antes da quitação" (auditoria `venda.cancelar_da_locacao`, Sistema), sem os efeitos da `VEN-07`. Sai do mês dela.
- **As que já existiam** (migration `vendas` 0006): a venda de R$ 0,00 da `VEN-11` passa a `locacao_compra`, com o valor, `vendida_em` = a retirada e `locacao_quitada_em` = a quitação; a locação retirada sem venda ganha a dela (`vendida`, ou `cancelada` se o encerramento antes do fim já foi aprovado). Sem evento de auditoria (migração não chama serviço). Idempotente.

### GET /api/vendas/modalidades/

A seção "Modalidade" da Nova venda e da venda em andamento (`VEN-29`, pontos T-523 · 4 e 5; desde a T-543, a modalidade fica gravada na venda, abaixo). Perfis: administrador, gerente e vendedor (recurso `vendas_comissoes`). Só leitura.

```json
{
  "mostrar": true,
  "titulo": "Modalidade",
  "padrao": "venda",
  "opcoes": [
    { "valor": "venda", "rotulo": "Venda normal", "ajuda": "Proposta, assinatura e pagamento da venda." },
    { "valor": "locacao_compra", "rotulo": "Locação com intenção de compra", "ajuda": "O cliente paga as parcelas e fica com o veículo ao quitar. A proposta leva as parcelas, e a locação sai daqui." }
  ]
}
```

- **Sai o `destino`** (T-543): a opção não abre mais a Nova locação; a escolha fica na própria venda (`modalidade`, abaixo). O cliente gerado (`npm run api:gerar`) perde o campo.
- `mostrar: false` e `opcoes: []` com a chave desligada (`LOC-18`) ou sem o recurso de locação no plano (o Essencial não tem a chave, CA-543-42): a seção não aparece na Nova venda. A venda já salva com `modalidade = locacao_compra` mostra a seção pelo `acoes.mudar_modalidade` do detalhe, e não por aqui (CA-543-41: ela pode voltar para "Venda normal").

## Locação com compra na negociação da venda (`VEN-29`, `VEN-30`, T-543)

**Versão:** 17 dez 2026 (arquiteto, pedido do Backend no PR 2 da T-543). Critérios: `docs/qa/criterios/T-543.md` (CA-543-28 a 43). Desde a T-543, a locação com intenção de compra nasce na venda: a venda passa pelo funil (interessado, proposta, negociação, aprovação, vencimento) com as condições da `VEN-30` no lugar do pagamento, e o "Gerar locação" cria a locação em `aguardando_retirada`. A venda vira `vendida` na retirada, como antes. As vendas que nasceram na retirada (seção anterior) continuam como estão.

### Modelo (`vendas.Venda`, migration nova)

Campos próprios na `Venda`, com o prefixo `compra_`, como os `compra_*` da `Locacao`, e não um modelo 1:1. Motivo: "mudar limpa as condições" vira gravar nulo nos campos (o evento `venda.editar` grava o antes e o depois), sem apagar linha; a lista e o detalhe leem uma tabela só; e a restrição de banco amarra as condições à modalidade.

| Campo | Tipo | Regra |
| --- | --- | --- |
| `modalidade` | `venda` \| `locacao_compra`, padrão `venda` | `VEN-29` |
| `compra_periodicidade` | `diaria`, `semanal`, `quinzenal`, `mensal` (`veiculos.Periodicidade`), nulo | `VEN-30` |
| `compra_parcelas` | inteiro de 2 a 1000, nulo | `VEN-30` (`n`) |
| `compra_entrada_centavos` | centavos ≥ 0, nulo | `VEN-30` |
| `compra_modo` | `calcular` \| `digitar` (`veiculos.ModoParcela`), nulo | `VEN-30` |
| `compra_juros_mes_pct` | percentual com 2 casas ≥ 0, nulo; no `digitar`, os achados pela bisseção | `VEN-30` |
| `compra_parcela_moto_centavos` | centavos > 0, nulo; no `calcular`, a do PMT arredondada | `VEN-30` |
| `compra_adicional_centavos` | centavos ≥ 0, **por parcela**, nulo | `VEN-30` |
| `compra_caucao_centavos` | centavos ≥ 0, nulo | `VEN-30`, `LOC-16` |
| `compra_juros_confirmados_pct`, `compra_juros_confirmados_por` (FK usuário), `compra_juros_confirmados_em` | a confirmação dos juros acima de 1% | `VEN-30` |
| `preco_tabela_digitado_por` (FK usuário), nulo | quem digitou o preço de tabela; nulo quando veio do veículo | `VEN-01` |

- Restrições: `modalidade = venda` ⇒ todos os `compra_*` nulos; `modalidade = locacao_compra` ⇒ `forma` vazia, `entrada_centavos` e `num_parcelas` nulos e sem troca. `compra_parcelas` entre 2 e 1000 e juros ≥ 0, como o `PlanoCompraVeiculo`.
- Migração de dados: `modalidade = locacao_compra` nas vendas com `origem = locacao_compra` (as da seção anterior), para `tipo_contrato` sair só da modalidade. Idempotente, sem evento.
- `tipo_contrato` e `tipo_contrato_rotulo` da lista passam a vir de `modalidade` (mesmos valores e rótulos). `origem` não muda: a venda nova da locação com compra é `balcao` (ou do site, `VEN-28`), e `origem = locacao_compra` fica só para as que nasceram na retirada.
- O adicional é gravado **por parcela**, como no `PlanoCompraVeiculo` e no campo "Adicional por parcela" da tela. Os "R$ 129,00 por mês" do exemplo são R$ 29,77 por semana (`compra_adicional_centavos = 2977` no seed).

### Corpo do criar e do editar

`POST /api/vendas/` e `PATCH /api/vendas/{id}/` aceitam, além dos campos de hoje:

```json
{
  "modalidade": "locacao_compra",
  "preco_tabela_centavos": 1590000,
  "condicoes_compra": {
    "periodicidade": "semanal", "parcelas": 104, "entrada_centavos": 100000,
    "modo": "calcular", "juros_mes_pct": "1.00", "parcela_moto_centavos": null,
    "adicional_centavos": 2977, "caucao_centavos": 30000
  },
  "confirmar_juros": false
}
```

- `modalidade` (padrão `venda`). Com `locacao_compra`, `forma`, `entrada_centavos` e `num_parcelas` não são aceitos (400 no campo: "Na locação com intenção de compra, use as condições da locação."), e `condicoes_compra` toma o lugar deles. Com `venda`, `condicoes_compra` é recusado do mesmo jeito ("Na venda normal, use o pagamento.").
- `condicoes_compra`: no modo `calcular`, `juros_mes_pct` é obrigatório e `parcela_moto_centavos` é ignorado (a API grava a do PMT); no `digitar`, `parcela_moto_centavos` é obrigatório e `juros_mes_pct` é ignorado (a API grava os da bisseção). `entrada_centavos`, `adicional_centavos` e `caucao_centavos` ausentes valem 0.
- **Completude.** Em `interessado` (ação `interessado`), as condições podem ficar parciais ou nulas. Para enviar, pedir aprovação, e em `proposta` e `negociacao`, as condições completas são obrigatórias, com 400 em `condicoes_compra.<campo>`. Mensagens: as das validações do plano de compra do veículo (`veiculos.api.serializers`, `VEI-16`), com "preço final" no lugar de "valor de venda": entrada maior ou igual ao preço final, "A entrada tem que ser menor que o preço final."; parcela digitada menor que financiado ÷ `n`, "A parcela não cobre o preço final." (`VEN-30`).
- **Mudar a modalidade** (`PATCH` com `modalidade` diferente da gravada): só em `interessado`, `proposta` e `negociacao`, sem locação gerada e sem contrato (as recusas de edição de hoje valem: 409 `APR-01`, 409 `VEN-06`, 409 `transicao_venda`). Limpa as condições da modalidade de antes (`forma`, `entrada_centavos`, `num_parcelas` e os juros copiados, ou todos os `compra_*` e a confirmação dos juros); ficam o veículo, o cliente, o preço de tabela (com quem o digitou) e o desconto (com a aprovação dele). Em `proposta` e `negociacao`, a modalidade nova chega com as condições completas no mesmo `PATCH` (a proposta enviada não fica sem pagamento). O estado não muda; o link público e o PDF de antes deixam de valer, como em toda edição.
- **Chave desligada** (`LOC-18`, CA-543-41): criar com `locacao_compra`, mudar para ela ou editar a venda que continua nela responde 409 `{ "codigo": "LOC-18", "mensagem": "A locação com intenção de compra está desligada em Configurações › Regras de negócio." }`. Mudar para `venda` passa. O `GET` e o `simular` respondem.
- **Comissão** (`VEN-29`, `FIN-09`): a venda com `locacao_compra` não tem comissão de venda. O pedido de desconto não lança a comissão `pendente`, e mudar de `venda` para `locacao_compra` estorna a `pendente` que houver.

### Preço de tabela digitado (`VEN-01`)

Confirmado o que o Backend propôs, com dois ajustes (o detalhe ganha o texto pronto e a regra da primeira gravação):

- `preco_tabela_centavos` no corpo do criar, do editar e do `simular`, só quando a venda **não** tem o preço vindo do veículo. Com o veículo com valor de venda, mandado igual é ignorado, e diferente recebe 400 no campo: "O preço de tabela vem do valor de venda do veículo. Use o desconto.". Sem o valor do veículo e sem o campo, o interessado se registra, e enviar recebe 400 no campo: "Informe o preço de tabela." (maior que zero).
- **A primeira gravação grava o veículo** (`VEN-01`, conferido em 17 dez 2026): na mesma transação do criar ou editar, com o veículo travado (`select_for_update`), se ele ainda não tem valor de venda, `veiculos.services.gravar_valor_venda_pela_venda(veiculo, valor_centavos, usuario, venda_codigo)` grava o `valor_venda_centavos` dele, com o evento de edição do veículo ("Valor de venda: de vazio para R$ 12.480,00", com quem digitou e a venda de origem, `AUD-01`) e a linha no histórico de preços (`VEI-17`, origem nova `venda`). Se o veículo já ganhou valor de venda nesse meio tempo (outra venda gravou antes), o preço desta venda fica o digitado, e o veículo não muda.
- Mudar o preço digitado depois, na mesma venda e enquanto ela se edita, muda só o preço de tabela dela, com o evento `venda.editar` (antes e depois); o veículo não muda mais.
- Resposta (lista e detalhe): `preco_tabela_travado` (`true` quando o preço veio do veículo, e a tela trava o campo) e `preco_tabela_digitado_por` (`{ "id", "nome" }`, ou `null` quando veio do veículo). No detalhe, `preco_tabela_digitado_texto`: "Preço de tabela digitado por Bruna Alves" (ou `null`); o mesmo texto entra no `resumo` do pedido de desconto (`APR-01`).
- **Ainda sem venda** (Nova venda, antes de salvar), a tela sabe se o campo abre pelo `simular` com `veiculo_id`: o `calculo` traz `preco_tabela_travado` e, sem o valor do veículo, `preco_tabela_centavos: null` com o aviso `"aviso_preco": "Este veículo não tem valor de venda. Informe o preço de tabela na proposta."`.

### Na resposta da venda

Lista e detalhe ganham `modalidade` e, na `locacao_compra`:

```json
{
  "modalidade": "locacao_compra",
  "tipo_contrato": "locacao_compra", "tipo_contrato_rotulo": "Locação com compra",
  "forma": "", "forma_texto": "entrada + 104× semanais",
  "locacao": null,
  "situacao_texto": "Proposta enviada",
  "preco_tabela_travado": true, "preco_tabela_digitado_por": null,
  "condicoes_compra": {
    "periodicidade": "semanal", "parcelas": 104, "entrada_centavos": 100000,
    "modo": "calcular", "juros_mes_pct": "1.00", "parcela_moto_centavos": 16124,
    "adicional_centavos": 2977, "caucao_centavos": 30000,
    "juros_confirmados": null
  }
}
```

- `condicoes_compra` é `null` na `venda`. `juros_confirmados`: `{ "juros_mes_pct": "1.46", "por": { "id", "nome" }, "em" }` quando houve a confirmação dos juros atuais; senão `null`.
- `forma_texto` (lista): "entrada + 104× semanais" (sem entrada, "104× semanais"), como na venda da seção anterior. No detalhe, também `condicoes_texto`: "entrada + 104× semanais de R$ 191,01" (o cartão "Condições" no lugar de "Pagamento", `VEN-30`).
- `calculo` do detalhe: os campos de preço e desconto de sempre (`preco_tabela_centavos`, `desconto_pct`, `desconto_centavos`, `preco_final_centavos`, `precisa_aprovacao`, `limite_desconto_pct`), os da venda normal nulos (`forma`, `entrada_centavos`, `saldo_centavos`, `num_parcelas`, `juros_pct`, `parcela_centavos`, `ultima_parcela_centavos`, `total_parcelas_centavos`, `comissao_centavos`, `comissao_pct`) e `calculo.compra` (o bloco da simulação, abaixo). Na `venda`, `calculo.compra` é `null`.
- `situacao_texto` com a locação gerada: "Aguardando retirada · LOC-2910" (`VEN-29`).
- `acoes` ganha `gerar_locacao` (`locacao_compra`, `proposta` ou `negociacao`, sem locação, quem edita a venda) e `mudar_modalidade` (`interessado`, `proposta` ou `negociacao`, sem locação e sem contrato, quem edita a venda; com a chave desligada, só na venda que já é `locacao_compra`, para voltar a `venda`). Na `locacao_compra`, `preparar_assinatura`, `cancelar_assinatura`, `copiar_link_contrato` e `reenviar_contrato` são sempre `false`. Com a locação gerada: `editar`, `enviar`, `pedir_aprovacao`, `registrar_resposta`, `perder`, `mudar_modalidade`, `gerar_locacao` e `trocar_vendedor.permitido` `false`.

### POST /api/vendas/simular/ (estendido)

Mesma rota, sem rota nova. A tela chama a cada mudança; nada é gravado (ADR 0005). Corpo, além do de hoje:

```json
{ "veiculo_id": 655, "modalidade": "locacao_compra", "desconto_pct": "0.00",
  "preco_tabela_centavos": null,
  "condicoes_compra": { "periodicidade": "semanal", "parcelas": 104, "entrada_centavos": 100000,
    "modo": "calcular", "juros_mes_pct": "1.00", "adicional_centavos": 2977, "caucao_centavos": 30000 } }
```

200: o `calculo` do detalhe (acima) mais `erros`. `calculo.compra`, com o exemplo da TBC-5H21 (CA-543-29), para a Mariana (vê custo):

```json
{
  "financiado_centavos": 1490000, "meses_do_prazo": "24.00", "taxa_periodo_pct": "0.23",
  "juros_mes_pct": "1.00", "modo": "calcular",
  "parcela_moto_centavos": 16124, "adicional_centavos": 2977, "parcela_cliente_centavos": 19101,
  "entrada_centavos": 100000, "caucao_centavos": 30000,
  "recebe_pela_moto_centavos": 1776896, "juros_no_prazo_centavos": 186896,
  "nas_periodicidades": [
    { "periodicidade": "diaria", "parcelas": 730, "parcela_cliente_centavos": 2719 },
    { "periodicidade": "semanal", "parcelas": 104, "parcela_cliente_centavos": 19101 },
    { "periodicidade": "quinzenal", "parcelas": 52, "parcela_cliente_centavos": 38239 },
    { "periodicidade": "mensal", "parcelas": 24, "parcela_cliente_centavos": 83039 }
  ],
  "pede_confirmacao_juros": false,
  "confirmacao_juros_texto": null,
  "pago_na_moto_centavos": 1380000, "lucro_centavos": 396896, "margem_sobre_pago_pct": "28.76",
  "pago_sobre_recebe_pct": "77.66", "lucro_sobre_recebe_pct": "22.34",
  "sem_custo_compra": false, "venda_abaixo_do_pago": false,
  "alerta": null
}
```

- **Reaproveita a conta da `VEI-16`**: `veiculos.precos.simular_compra(valor_venda=<preço final>, ...)`, sem copiar a fórmula. `vendas` monta o bloco e troca as mensagens de "valor de venda" por "preço final" (`ParcelaNaoCobre` vira "A parcela não cobre o preço final." em `erros["condicoes_compra.parcela_moto_centavos"]`; o `ALERTA_VENDA_ABAIXO` vira "Preço final abaixo do que foi pago: o lucro vem só dos juros."). As constantes de `precos` não mudam, porque a tela de preços do veículo ainda as usa nos testes antigos.
- **Custo só para quem vê** (`USR-09`): `pago_na_moto_centavos`, `lucro_centavos`, `margem_sobre_pago_pct`, `pago_sobre_recebe_pct`, `lucro_sobre_recebe_pct`, `sem_custo_compra`, `venda_abaixo_do_pago` e `alerta` só para administrador, gerente e financeiro; para o vendedor, as chaves não vêm (serializer com lista fechada, como o `_compra` de `veiculos.selectors`). A margem vem com 2 casas ("28.76"); a tela mostra com 1 ("28,8%"), como na tela de preços.
- `alerta`: "Preço final abaixo do que foi pago: o lucro vem só dos juros." quando `venda_abaixo_do_pago`; não impede enviar.
- `pede_confirmacao_juros`: juros acima de 1% (`veiculos.precos.JUROS_SEM_CONFIRMACAO_PCT`), também os achados no `digitar`. Com ele, `confirmacao_juros_texto`: "Entendo e confirmo os juros de 1,46% ao mês" (o texto da caixa), e o aviso fixo da `VEN-30` vem em `aviso_juros`: "Locadora não é financeira: juros acima de 1% ao mês (12% ao ano) pedem confirmação. Valide o contrato com seu advogado.".
- Condições parciais: `calculo.compra` é `null` e `erros` diz o que falta, sem 400 (a simulação é a cada tecla). O LOC-18 desligado não recusa a simulação.

### Juros acima de 1%: `confirmar_juros`

- Vale em toda ação que envia a proposta ao cliente ou cria a locação: `POST /api/vendas/` com `acao` = `enviar` ou `pedir_aprovacao` (o `interessado` aprovado é enviado sozinho na aprovação, `VEN-13`, e por isso a confirmação vem no pedido), `POST /enviar/`, `POST /pedir-aprovacao/` e `POST /locacao/` (abaixo). Corpo: `"confirmar_juros": true`.
- Sem a confirmação dos juros **atuais**: 409 `{ "codigo": "VEN-30", "mensagem": "Locadora não é financeira: juros acima de 1% ao mês (12% ao ano) pedem confirmação. Valide o contrato com seu advogado.", "detalhes": { "juros_mes_pct": "1.46", "confirmar": "Entendo e confirmo os juros de 1,46% ao mês" } }`. Nada muda na venda.
- Com ela, grava `compra_juros_confirmados_*` e o evento `venda.confirmar_juros` (regra `VEN-30`, quem, quando e os juros). A confirmação vale enquanto os juros gravados forem os mesmos: o reenvio com os mesmos juros não pede de novo; a edição que muda os juros (ou a parcela digitada, ou o prazo, no `digitar`) limpa a confirmação.

### Proposta enviada (`VEN-15`, `VEN-30`)

O PDF e o e-mail da proposta da `locacao_compra` trazem o veículo, o preço de tabela, o desconto, o preço final, a entrada, a periodicidade, o número de parcelas, a parcela do cliente e a caução, com a frase "Ao quitar a última parcela, o veículo passa para o seu nome." (CA-543-33). Sem troca. O vencimento (`AUT-19`) é o de sempre: vence em 7 dias em `proposta` sem ir para negociação **nem gerar a locação**.

### POST /api/vendas/{id}/locacao/ (Gerar locação)

"Gerar locação", do passo "Locação" (`VEN-29`, CA-543-34). Quem edita a venda (o vendedor nas dele, gerente e administrador nas da filial). Suporte Giro: 403 `PLT-07` "No modo suporte você não gera a locação." (texto aprovado pelo Produto; mesmo motivo de o suporte não criar venda: a locação leva o vendedor da comissão). Corpo: `{ "confirmar_juros": true }` (opcional; só pesa com juros acima de 1%).

Na mesma transação, com a venda e o veículo travados:
1. as conferências abaixo, nesta ordem;
2. `locacoes.services.criar_locacao_da_venda(...)` (interface abaixo) cria a locação `intencao_compra` já em `aguardando_retirada`, pelo mesmo caminho da confirmação (`LOC-17`): reserva do veículo ("Reservado na LOC-2910"), contas com `aguarda_retirada` (entrada, parcelas com a última menos a caução, caução), comissão de locação (`FIN-09`), condições congeladas (`LOC-15`);
3. `venda.locacao` = a locação; a venda fica no estado em que estava (`proposta` ou `negociacao`); evento `venda.gerar_locacao` (regra `VEN-29`, "Gerou a locação LOC-2910 da VEN-0179").

201:
```json
{ "venda": { "...": "o detalhe, com locacao = { id, codigo } e situacao_texto 'Aguardando retirada · LOC-2910'" },
  "locacao": { "id": 2910, "codigo": "LOC-2910", "link": "/locacoes/2910" } }
```

Recusas, na ordem em que são conferidas (a tela mostra a `mensagem`):

| Caso | Resposta |
| --- | --- |
| Venda normal (`modalidade = venda`) | 409 `{ "codigo": "VEN-29", "mensagem": "Esta venda é uma venda normal e não gera locação." }` |
| Locação já gerada | 409 `{ "codigo": "VEN-29", "mensagem": "A locação desta venda já foi gerada." }` |
| `aguardando_aprovacao` | 409 `APR-01` "A venda está esperando o gerente. Espere a decisão ou cancele o pedido." |
| Fora de `proposta` e `negociacao` | 409 `transicao_venda` "A locação só sai de uma proposta enviada." |
| Chave desligada | 409 `LOC-18` "A locação com intenção de compra está desligada em Configurações › Regras de negócio." |
| Modelo do contrato da compra não publicado | 422 `{ "codigo": "LOC-16", "mensagem": "Publique o modelo de contrato da locação com intenção de compra antes de gerar a locação.", "detalhes": { "link": "/admin/contratos" } }` ("Publicar modelo" usa o `link`) |
| Desconto acima do limite não aprovado | 409 `VEN-02` (o mesmo da assinatura) |
| Condições incompletas | 400 em `condicoes_compra.<campo>` |
| Juros acima de 1% sem confirmação | 409 `VEN-30` (acima) |
| Cliente bloqueado ou inativo | 409 `CLI-05` "O cliente está bloqueado e não pode comprar." ou "O cliente está inativo e não pode comprar." |
| Cadastro com pendência | 422 `CLI-03` "Complete o cadastro do cliente antes da assinatura.", com `detalhes.pendencias` (o texto é o da etapa "Documentos" de hoje; a venda com compra usa o mesmo passo) |
| Veículo que não pode ser vendido agora | 409 `VEN-01` com os textos da `VEN-19` ("Este veículo está reservado na LOC-2856.", "... reservado na VEN-0178.", "... alugado na LOC-2856.", "... na oficina. Prepare a assinatura depois da OS.", "... em movimentação. Prepare a assinatura depois da chegada.", "Este veículo não pode mais ser vendido.") |

- A ordem põe o modelo do contrato antes das condições e do cliente, como a confirmação da locação (CA-420-03): quem não pode gerar por configuração sabe antes de mexer na proposta.
- O vendedor da locação é o da venda. Na venda do site ainda sem vendedor (`VEN-28`), "Gerar locação" assume a venda antes (`assumir`, evento `venda.assumir`), e quem gerou vira o vendedor da venda e da locação (Produto, 17 dez 2026, #930).
- `inicio` da locação = o momento de gerar: o prazo de 3 dias para retirar (`LOC-12`, `AUT-17`) e o calendário das parcelas (`LOC-05`) contam dele. `forma_pagamento` da locação: `pix` (ponto T-543 · 15, padrão A, até a decisão do dono).

### Depois de gerada

- **A proposta não se edita**: editar, enviar, pedir desconto, registrar resposta, mudar a modalidade, marcar como perdida e trocar o vendedor respondem 409 `{ "codigo": "VEN-29", "mensagem": "A locação LOC-2910 já foi gerada. Cancele a locação para mudar a proposta." }`. Marcar como perdida também: a venda perde pelo cancelamento da locação (abaixo), que solta o veículo junto.
- **Não vence**: a `AUT-19` pula a venda com `locacao` preenchida (a locação gerada está `aguardando_retirada` ou já seguiu; nos dois casos a proposta não vence mais).
- **Cancelada antes da retirada** (pedida ou pela `AUT-17`, `LOC-12`): `locacoes` publica, **na transação** do cancelamento, o evento novo `locacoes.compra_cancelada_antes_da_retirada` (`locacao_id`, `codigo`, `automatico`); o assinante `vendas.eventos.compra_cancelada_antes_da_retirada` chama `vendas.services.perder_venda_da_locacao(locacao_id, codigo, usuario)`: a venda vai para `perdida` com o motivo "Locação LOC-2910 cancelada antes da retirada" (evento `venda.perder`, regra `VEN-29`; ator quem cancelou, ou Sistema na `AUT-17`); `situacao_texto` "Perdida · Locação LOC-2910 cancelada antes da retirada". O veículo volta pelo cancelamento da locação (`LOC-12`), e não por `vendas`. Idempotente. Não se usa o `locacoes.locacao_cancelada` de hoje porque ele sai depois do commit, e a venda tem que perder junto com o cancelamento.
- **Retirada** (`LOC-17`): o assinante de `locacoes.compra_retirada` passa a ser `vendas.services.registrar_retirada_da_locacao`: com a venda ligada à locação (`Venda.locacao`), ela vai de `proposta` ou `negociacao` para `vendida` (`vendida_em` = `retirada_em`; valor = o preço final já gravado, `VEN-29` ponto 13; evento `venda.concluir_da_locacao`, regra `VEN-29`, ator Sistema), sem contrato de compra e venda, contas a receber nem comissão de venda. Sem venda ligada (a locação confirmada pela Nova locação antes da T-543), cria a venda como hoje (`criar_venda_da_locacao`). Idempotente pela `locacao` única. O resto (quitação, encerramento antes do fim, transferência) segue a seção anterior.
- `valor_venda_centavos` do evento passa a ser o `compra_valor_venda_centavos` da locação, que na gerada pela venda é o preço final (`VEN-29`, CA-543-39: R$ 14.628,00 com o desconto de 8%).

### Pontos levados ao Produto (respondidos em 17 dez 2026, #929 e #930)

1. `forma_pagamento` da locação gerada: ponto T-543 · 15, aberto com o dono; padrão A = `pix`, o que vale até a decisão.
2. Vendedor da venda do site sem vendedor: a `VEN-28` cobre (enviar assume a venda). Se o caso aparecer, "Gerar locação" assume a venda (`vendas.services.assumir`, evento `venda.assumir`) e quem gerou vira o vendedor da venda e da locação.
3. Textos aprovados pelo Produto, com dois trocados: "Esta venda é uma venda normal e não gera locação." e "A locação só sai de uma proposta enviada.".

## Entrada + parcelas da venda normal (`VEN-03`, `VEN-04`, T-544)

**Versão:** 22 dez 2026 (arquiteto; regras do #937, pontos T-544 · 1 a 10: 1B, 2A, 3B, 4A, 5B, 6A a 10A). A forma `entrada_parcelas` da venda normal passa a ter as condições da `VEN-30`, sem adicional e sem caução, com a mesma conta, a mesma simulação e a mesma confirmação dos juros. A forma `a_vista` não muda. Esta seção substitui, para as vendas novas, o que a seção "Contas" diz das parcelas (2 a 24 mensais, juros da empresa).

### Modelo (`vendas.Venda` e `empresas.ConfiguracaoEmpresa`)

Reaproveita os campos que a venda normal já tem (`entrada_centavos`, `num_parcelas`, `juros_pct`, `parcela_centavos`) e acrescenta só o que falta. Os `compra_*` do #929 continuam só da `locacao_compra`: misturar as duas modalidades nos mesmos campos quebraria a restrição `venda_compra_so_na_modalidade` e a leitura da venda da locação.

| Campo | Mudança | Regra |
| --- | --- | --- |
| `periodicidade` | novo: `diaria`, `semanal`, `quinzenal`, `mensal` (`veiculos.Periodicidade`), nulo | `VEN-04` |
| `parcela_modo` | novo: `calcular` \| `digitar` (`veiculos.ModoParcela`), nulo | `VEN-04` (ponto 4A) |
| `num_parcelas` | restrição `venda_parcelas_2_a_24` vira `venda_parcelas_2_a_1000` | ponto 1B |
| `entrada_centavos` | passa a aceitar 0 na `entrada_parcelas` | ponto 5B |
| `juros_pct` | deixa de ser copiado da empresa: nasce 0,00 e é o que a proposta grava (no `digitar`, os da bisseção) | ponto 3B |
| `parcela_centavos` | no `calcular`, a do PMT (com juros 0, `financiado // n`); no `digitar`, a digitada | `VEN-04` |
| `compra_juros_confirmados_pct`, `_por`, `_em` | **renomeados** para `juros_confirmados_pct`, `juros_confirmados_por`, `juros_confirmados_em` (`RenameField`, sem perda), e valem nas duas modalidades | `VEN-04`, `VEN-30` |

- Restrições novas: `forma = entrada_parcelas` ⇒ `periodicidade` e `parcela_modo` não nulos (fora de `interessado`, onde a proposta pode estar parcial: a condição fica `status = interessado OR ...`); `forma <> entrada_parcelas` ⇒ `periodicidade` e `parcela_modo` nulos; `modalidade = locacao_compra` ⇒ os dois nulos.
- Migração de dados (idempotente, sem evento): as vendas com `forma = entrada_parcelas` ganham `periodicidade = mensal` e `parcela_modo = calcular`, com os juros e as parcelas que gravaram ("Vendas de antes" da `VEN-04`). A restrição nova entra depois desse passo, na mesma migração.
- **`ConfiguracaoEmpresa.juros_venda_mes_pct` sai** (ponto 3B): `RemoveField` em `empresas`, com a restrição `juros_venda_mes_pct >= 0`. Não tinha tela; `vendas.services` deixa de lê-lo. A ADR 0042, item 4 e "Configuração da empresa", fica com a nota da T-544. É uma configuração, não registro de negócio: tirar a coluna não apaga venda nenhuma, porque cada venda já gravou os juros dela.

### Corpo do criar, do editar e do simular

```json
{
  "forma": "entrada_parcelas",
  "parcelamento": {
    "periodicidade": "semanal", "parcelas": 52, "entrada_centavos": 500000,
    "modo": "calcular", "juros_mes_pct": "1.00", "parcela_centavos": null
  },
  "confirmar_juros": false
}
```

- `parcelamento` tem as chaves de `condicoes_compra` (`VEN-30`) sem `adicional_centavos` e `caucao_centavos`, e com `parcela_centavos` no lugar de `parcela_moto_centavos`, para a tela usar o mesmo componente. Só com `forma = entrada_parcelas` e `modalidade = venda`; com `a_vista` ou na `locacao_compra`, 400 no campo: "Use o parcelamento só na entrada + parcelas.".
- **Saem do corpo** os campos soltos `entrada_centavos` e `num_parcelas` da venda normal: mandados, 400 "Use o parcelamento.". O frontend roda `npm run api:gerar`; a resposta continua com eles (abaixo).
- `modo = calcular`: `juros_mes_pct` obrigatório (padrão de tela 0,00), `parcela_centavos` ignorado. `modo = digitar`: `parcela_centavos` obrigatório, `juros_mes_pct` ignorado (a API grava os da bisseção). `entrada_centavos` ausente vale 0.
- Completude e mensagens como na `VEN-30` (400 em `parcelamento.<campo>`): "A entrada tem que ser menor que o preço final."; "A parcela não cobre o preço final." (parcela digitada menor que financiado ÷ `n`); `parcelas` fora de 2 a 1000, "Use de 2 a 1000 parcelas.". Com troca (`VEN-05`, fase 2), "A entrada não pode ser menor que a troca.".
- Em `interessado`, o `parcelamento` pode vir parcial; para enviar, pedir aprovação e em `proposta` e `negociacao`, completo.
- Mudar a `forma` (de `entrada_parcelas` para `a_vista` ou o contrário) limpa o parcelamento e a confirmação dos juros.

### Conta (`vendas.calculo`)

Financiado = preço final − entrada (a troca está dentro da entrada). A conta é `veiculos.precos.simular_compra(valor_venda=<preço final>, entrada, parcelas, periodicidade, modo, juros_mes_pct, parcela_digitada, adicional=0, pago_na_moto)`, a mesma da `VEN-30`, com uma exceção da `VEN-04`: **com juros 0 no `calcular`**, a parcela é `financiado // n` (para baixo no centavo) e a última leva a diferença, como hoje; `vendas.calculo` sobrepõe esse caso (e a parcela de cada periodicidade em `nas_periodicidades`, para a comparação mostrar o mesmo valor). Total a prazo = entrada + soma das parcelas (o `recebe_pela_moto` da `VEN-30`); juros no prazo = total a prazo − preço final.

- Juros ao ano (`VEN-15`, CDC art. 52): `(1 + juros ao mês) ^ 12 − 1`, `Decimal`, 2 casas, `ROUND_HALF_UP` (1,00% → 12,68%).
- Exemplos para os testes (`dados-de-teste.md`): VEN-0177, financiado R$ 16.068,00: sem juros, 52 × R$ 309,00 ou 12 × R$ 1.339,00; 1,00%, `calcular`: 12 × R$ 1.427,62 (total R$ 22.131,44, juros R$ 1.063,44) e 52 × R$ 328,19 (total R$ 22.065,88, juros R$ 997,88). Sem entrada, 52 semanais, `digitar`: R$ 400,00 recusada (mínimo R$ 405,16); R$ 450,00 = 1,76% ao mês, pede a confirmação (total R$ 23.400,00, juros R$ 2.332,00).

### Na resposta

O `calculo` do detalhe e do `simular` mantém os campos de hoje (`entrada_centavos`, `saldo_centavos`, `num_parcelas`, `juros_pct`, `parcela_centavos`, `ultima_parcela_centavos`, `total_parcelas_centavos`, `comissao_centavos`, `comissao_pct`) e ganha `calculo.parcelamento` na `entrada_parcelas` (nulo nas outras formas):

```json
{
  "periodicidade": "semanal", "parcelas": 52, "modo": "calcular",
  "entrada_centavos": 500000, "financiado_centavos": 1606800,
  "juros_mes_pct": "1.00", "juros_ano_pct": "12.68", "meses_do_prazo": "12.00", "taxa_periodo_pct": "0.23",
  "parcela_centavos": 32819, "ultima_parcela_centavos": 32819,
  "total_a_prazo_centavos": 2206588, "juros_no_prazo_centavos": 99788,
  "primeiro_vencimento_texto": "7 dias depois da conclusão da venda",
  "nas_periodicidades": [ { "periodicidade": "semanal", "parcelas": 52, "parcela_centavos": 32819 }, "... as 4" ],
  "pede_confirmacao_juros": false, "confirmacao_juros_texto": null, "aviso_juros": null,
  "pago_na_moto_centavos": 1900000, "lucro_centavos": 306588, "margem_sobre_pago_pct": "16.14",
  "pago_sobre_recebe_pct": "86.11", "lucro_sobre_recebe_pct": "13.89",
  "sem_custo_compra": false, "venda_abaixo_do_pago": false, "alerta": null
}
```

(Os números de custo, lucro e margem do exemplo são ilustrativos; os de teste são os da `dados-de-teste.md`.)

- Os mesmos campos e regras de `calculo.compra` (`VEN-30`), com `parcela_centavos` no lugar de `parcela_moto_centavos`/`parcela_cliente_centavos`, `total_a_prazo_centavos` no lugar de `recebe_pela_moto_centavos`, sem adicional e sem caução, mais `juros_ano_pct` e `primeiro_vencimento_texto` ("no dia seguinte à conclusão da venda", "7 dias depois...", "14 dias depois...", "um mês depois..."). Custo, lucro, margem e `alerta` só para administrador, gerente e financeiro (`USR-09`, ponto 7A); para o vendedor, as chaves não vêm.
- Lista e detalhe: `parcelamento` (o gravado, como `condicoes_compra`, mais `juros_confirmados`), nulo fora da `entrada_parcelas`. `forma_texto` (`VEN-03`): "entrada + 52× semanais de R$ 328,19" (sem entrada, "52× semanais de R$ 328,19"); à vista, "Pix à vista", como hoje. As vendas de antes: "entrada + 12× mensais de R$ 1.339,00".
- `juros_confirmados` passa a vir das colunas renomeadas nas duas modalidades (o formato de `condicoes_compra.juros_confirmados` não muda).

### Juros acima de 1% (`confirmar_juros`)

As mesmas regras, o mesmo 409 `VEN-30` e o mesmo evento `venda.confirmar_juros` da seção da `VEN-30` (ponto 9A: mesmo texto), na venda normal com `entrada_parcelas`: no criar com `enviar` ou `pedir_aprovacao`, no `/enviar/`, no `/pedir-aprovacao/` e também no `POST /assinatura/` (preparar), porque a proposta em `negociacao` pode ter os juros mudados depois do envio. A confirmação vale enquanto os juros gravados forem os mesmos; editar a periodicidade, o número, a entrada, a parcela digitada ou os juros de um jeito que mude os juros limpa a confirmação.

### Assinatura e conclusão (`VEN-15`, ponto 5B)

- `POST /assinatura/` cria a conta da entrada só com valor em dinheiro maior que zero (entrada − troca). Com a entrada zero (ou só a troca), não há conta: `conta_entrada` vem `null`, os passos da etapa não mostram "Entrada" (a tela lê `conta_entrada`), e a venda conclui só com a assinatura: `concluir_se_pronto` trata "sem conta de entrada" como pago (o texto da seção "Conclusão" já previa "ou sem conta de entrada").
- Na conclusão, as parcelas nascem com `vendas.calculo.vencimentos(dia, n, periodicidade)` (ponto 2A): diária, a 1ª no dia seguinte e as outras a cada dia; semanal, a cada 7 dias; quinzenal, a cada 14 (`VEN-30`); mensal, como hoje (mesmo dia, ou o último dia do mês). O dia é a data local de `vendida_em` no fuso da filial. `total_parcelas = n`, e o rótulo é o da `FIN-19` ("Parcela 3 de 52"). Com juros 0, a última leva a diferença; com juros, as `n` iguais.
- Régua, aviso de atraso, multa e juros por atraso (`AUT-03`, `AUT-21`, `FIN-03`) valem em qualquer periodicidade, sem nada novo: as parcelas são contas a receber comuns da origem `venda` (ponto 6A).
- Comissão sobre o preço final, sem os juros (ponto 8A, `FIN-09`); com a entrada zero, confirmada na assinatura, quando a venda vira `vendida`. O valor da venda (`VEN-12`) também é o preço final.
- `conclusao_texto`: "Venda concluída. As 52 parcelas estão em Contas a receber, ..." como hoje, com o número da venda.

### Proposta, PDF e contrato (`VEN-15`, CDC art. 52)

- O PDF e o e-mail da proposta com `entrada_parcelas` trazem a periodicidade, o número, o valor e a data da 1ª ("7 dias depois da conclusão da venda"), os juros ao mês e ao ano, o total a prazo e o preço à vista (o preço final).
- Marcadores do contrato (`vendas.contrato`): `venda.forma_pagamento` passa a ser a frase inteira da `VEN-15` ("entrada de R$ 5.000,00 e 52 parcelas semanais de R$ 328,19, a primeira 7 dias depois da conclusão da venda, com juros de 1,00% ao mês (12,68% ao ano), total a prazo de R$ 22.065,88"; sem juros, sem a parte dos juros; sem entrada, sem a parte da entrada); novos `venda.periodicidade` ("semanais"), `venda.juros_ano` e `venda.total_a_prazo`. Os de hoje (`venda.entrada`, `venda.parcelas`, `venda.juros_mes`, `venda.primeiro_vencimento`) continuam, para os modelos já publicados.

### Na auditoria e na interface interna

- `venda.editar` grava o antes e o depois do `parcelamento`; `venda.confirmar_juros` (`VEN-30`) vale para as duas modalidades, com a regra `VEN-04` na venda normal.
- `vendas.calculo.vencimentos(dia, n, periodicidade="mensal")`, `vendas.calculo.parcelamento(...)` (o bloco acima, por cima de `veiculos.precos.simular_compra`) e `vendas.calculo.juros_ao_ano(juros_mes_pct)`.
- `vendas.services` deixa de ler `empresas.selectors.configuracao().juros_venda_mes_pct`.

## Preço final digitado (`VEN-02`, T-545)

**Versão:** 26 dez 2026 (arquiteto; regras do #943, pontos T-545 · 1 a 5: 1A, 2A, 3A, 4B, 5A). Critérios: `docs/qa/criterios/T-545.md` (CA-545-01 a 19). Quem edita a venda (`VEN-13`) digita o desconto em percentual, como hoje, ou o preço final, em qualquer forma e nas duas modalidades. A API calcula o outro; a tela mostra os dois lado a lado e manda só o último digitado. Esta seção muda o que a seção "Contas" diz do desconto quando ele vem do preço final; o desconto em percentual segue como está.

### Modelo (`vendas.Venda`, migration nova)

| Campo | Mudança | Regra |
| --- | --- | --- |
| `desconto_por` | novo: `percentual` \| `preco_final`, padrão `percentual`: qual dos dois foi digitado por último | `VEN-02` (ponto 1A) |
| `preco_final_centavos` | no `preco_final`, é o digitado, exato, e é a fonte: `desconto_centavos = preco_tabela − preco_final` | ponto 1A |
| `desconto_pct` | no `preco_final`, só exibição: `desconto ÷ tabela × 100` com 2 casas **para cima** (`ROUND_UP`) | ponto 2A |
| `desconto_aprovado_centavos` | novo, centavos, nulo: o desconto em reais aprovado pelo gerente, ao lado do `desconto_aprovado_pct` | `APR-01` |
| `preco_tabela_aumentado_por` | novo, FK usuário, nulo: quem subiu o preço de tabela pelo preço final acima dele | `VEN-02` (ponto 4B), `VEN-01` |
| `desconto_pedido_por` | novo (backend, na implementação): `percentual` \| `preco_final` \| vazio, o `desconto_por` do último pedido, ao lado do `desconto_pedido_pct`. Os textos do pedido e da recusa saem dele ("8,30%" com 2 casas no `preco_final`), porque a recusa volta a venda a `percentual` e o texto não leria mais `aprovacoes` (ADR 0019) | `APR-01`, `VEN-19` |

- Restrição: `desconto_por <> 'preco_final' OR preco_final_centavos > 0`.
- Migração de dados (idempotente, sem evento): `desconto_aprovado_centavos = arredondar(preco_tabela × desconto_aprovado_pct ÷ 100)` nas vendas com `desconto_aprovado_pct`. As outras ficam `percentual`, sem mudar nada.
- Não há campo "preço digitado" separado: no `preco_final`, `preco_final_centavos` já é o digitado, e mudar a forma, a modalidade ou o parcelamento não o recalcula (`VEN-29`, CA-545-15).

### Corpo do criar, do editar, do simular e do pedir aprovação

`POST /api/vendas/`, `PATCH /api/vendas/{id}/`, `POST /api/vendas/simular/` e `POST /api/vendas/{id}/pedir-aprovacao/` aceitam `preco_final_centavos` no lugar de `desconto_pct`:

```json
{ "forma": "a_vista", "preco_final_centavos": 2100000 }
```

- **Um ou outro** (ponto 3A): a tela manda só o último digitado. Com `preco_final_centavos`, a venda passa a `desconto_por = preco_final`; com `desconto_pct`, a `percentual`. Os dois no mesmo corpo: 400 em `preco_final_centavos`, "Mande o desconto ou o preço final, não os dois.". Sem nenhum dos dois (o `PATCH` que muda só a forma, o cliente ou o parcelamento), fica o que está gravado: no `preco_final`, o preço; no `percentual`, o percentual.
- `preco_final_centavos` menor ou igual a zero: 400 no campo, "Informe o preço final." (CA-545-08).
- Com troca (`VEN-05`, fase 2), preço final menor que a avaliação: 400 no campo, "A troca não pode passar do preço da venda.".
- As recusas do desconto acima do limite (`interessado`, `enviar`, `PATCH`, `pedir_aprovacao`) são as de hoje, com o mesmo texto, no campo `preco_final_centavos` quando ele foi o digitado.
- No parcelamento e na locação com compra, a entrada continua menor que o preço final ("A entrada tem que ser menor que o preço final.", CA-545-08); o financiado e as parcelas saem dele (ponto 5A).

### Conta (`vendas.calculo`)

`calculo.Entrada` ganha `desconto_por` e `preco_final_digitado_centavos`. Com `preco_final`:

1. `final = preco_final_digitado`. Se `final > tabela`, ou a venda não tem preço de tabela: **sobe o preço de tabela** (abaixo), com `tabela = final`, desconto 0 e `desconto_pct = 0.00`.
2. Senão, `desconto = tabela − final` e `desconto_pct = (desconto × 100 ÷ tabela)` com 2 casas, `ROUND_UP`. VEN-0177 (tabela R$ 22.900,00): R$ 21.000,00 → 8,30% (8,2969%); R$ 21.800,00 → 4,81% (4,8035%); R$ 21.755,00 → 5,00%; R$ 21.754,99 → 5,01% (5,00004%).
3. **Alçada pela conta exata** (ponto 2A): acima do limite quando `desconto × 100 > tabela × 5`, em inteiros, sem arredondar. R$ 1.145,00 sobre R$ 22.900,00 passa; R$ 1.145,01 não.

Com `percentual`, tudo como hoje (`desconto = arredondar(tabela × pct ÷ 100)`, alçada `pct > 5`), para não mudar venda nenhuma de antes.

- **Já aprovado** (as duas formas): `precisa_aprovacao = acima_do_limite and desconto_centavos > (desconto_aprovado_centavos or 0)`. O aprovado passa a ser comparado em reais, porque o percentual do preço final é arredondado: o gerente aprovou R$ 1.900,00, e 8,30% digitado depois dá R$ 1.900,70 e pede de novo. `limite_efetivo` deixa de ser usado na decisão (fica só no texto).
- Comissão, ticket médio e valor da venda: sobre o `preco_final_centavos` gravado, como hoje (`FIN-09`, `VEN-12`). R$ 21.000,00 → comissão R$ 630,00; R$ 23.000,00 → R$ 690,00.
- Na entrada + parcelas e na locação com compra, `simular_compra(valor_venda=<preço final>)`, como hoje. CA-545-14: financiado R$ 16.000,00; sem juros, 11 × R$ 1.333,33 e a última R$ 1.333,37; 1,00% no `calcular`, 12 × R$ 1.421,58 (total a prazo R$ 22.058,96).

### Preço final acima do preço de tabela (ponto 4B)

**No `simular`** (ao vivo), só a conta. O `calculo` vem com a tabela nova e mais:

```json
{
  "preco_tabela_centavos": 2300000, "desconto_pct": "0.00", "desconto_centavos": 0,
  "preco_final_centavos": 2300000, "desconto_por": "preco_final", "precisa_aprovacao": false,
  "preco_tabela_sobe": { "de_centavos": 2290000, "para_centavos": 2300000, "veiculo_sobe": true },
  "aviso_preco_tabela": "O preço de tabela passa a R$ 23.000,00, e o valor de venda do veículo também."
}
```

- `preco_tabela_sobe` é `null` quando o preço final não passa da tabela. `de_centavos` é `null` sem preço de tabela (CA-545-13).
- `veiculo_sobe`: o veículo não tem valor de venda, ou tem um menor que o novo. Quando ele já tem um igual ou maior (outra venda já subiu, ou o administrador mudou), o aviso perde o fim: "O preço de tabela passa a R$ 23.000,00." (leitura do arquiteto, abaixo).
- Nada se grava, e não há evento (CA-545-09).

**Ao salvar** (criar ou `PATCH`), na mesma transação, com a venda e o veículo travados (`select_for_update`):

1. A venda grava `preco_tabela_centavos = final`, `desconto_centavos = 0`, `desconto_pct = 0`, `desconto_por = preco_final`. Com preço de tabela antes, grava `preco_tabela_aumentado_por` = quem salvou. Sem preço de tabela antes, o caso é o da T-543: grava `preco_tabela_digitado_por`, e não o aumentado.
2. `veiculos.services.subir_valor_venda_pela_venda(veiculo, valor_centavos, usuario, venda_codigo)` grava o `valor_venda_centavos` do veículo **se ele está vazio ou é menor**, com o histórico de preços (origem `venda`, `VEI-17`) e o evento `veiculo.precos_salvar` ("Valor de venda: de R$ 22.900,00 para R$ 23.000,00", com quem e `{"venda": "VEN-0177"}`, `AUD-01`). Igual ou maior: nada muda no veículo, e a função devolve `false`. Ela não desce o valor nunca: só o administrador o desce, em Planos e preços (`VEI-12`). A `gravar_valor_venda_pela_venda` da T-543 passa a chamá-la (o caso "vazio" é o mesmo).
3. Evento `venda.editar` com o antes e o depois do preço de tabela, do desconto e do preço final.

Vale para a vendedora, sem acesso a Planos e preços: a permissão é a de editar a venda (`VEN-13`). Vale com o campo do preço de tabela travado: é a exceção da `VEI-13`.

- Depois de subir: um preço final menor na mesma venda dá desconto sobre a tabela nova, e o veículo não muda (CA-545-11). As outras vendas abertas mantêm o preço de tabela delas (`VEN-01`). O mostruário, a vitrine e o site leem o valor do veículo e mostram o novo sem nada a mais (`VEN-20`, `VEN-25`). Perder ou cancelar a venda não desfaz nada (CA-545-12).
- **Mudar o preço de tabela digitado** (veículo sem valor de venda, campo aberto) com o `preco_final` gravado: o preço final fica, e o desconto se refaz sobre a tabela nova. Se o preço final passar da tabela nova, vale o 4B acima (leitura do arquiteto, abaixo).

### Na resposta

- `calculo` (detalhe e `simular`) ganha `desconto_por`, `preco_tabela_sobe` e `aviso_preco_tabela` (os dois nulos fora do 4B ao vivo).
- Detalhe: `preco_tabela_aumentado_por` (`{ "id", "nome" }` ou `null`) e `preco_tabela_aumentado_texto`: "Preço de tabela aumentado por Bruna Alves na VEN-0177" (ou `null`), ao lado do `preco_tabela_digitado_texto` da T-543. O mesmo texto entra no `resumo` do pedido de desconto (`APR-01`).
- `aprovacao.texto` (`VEN-19`) com o preço final digitado: "Pedido de 8,30% (preço final de R$ 21.000,00) enviado para Rodrigo Pinheiro. Você não edita a proposta até ele decidir." e "Desconto de 8,30% recusado por Rodrigo Pinheiro: margem baixa neste mês. Dê até 5% ou peça uma nova aprovação." (CA-545-07). No `preco_final`, o percentual vem com 2 casas sempre ("8,30%"); no `percentual`, como hoje ("8%"). O preço do texto do pendente é o `preco_final_centavos` da venda, que não se edita enquanto espera.
- `aprovacao` ganha `desconto_aprovado_centavos`.

### Pedido, decisão e recusa (`APR-01`)

- `POST /pedir-aprovacao/` com `preco_final_centavos` grava o preço como no `PATCH` e abre o pedido como hoje: `valor_centavos` = desconto em reais, `pct` = o percentual mostrado, `dados` com `desconto_por` e `preco_final_centavos`, `detalhe` "VEN-0177 · Diego Martins · desconto de 8,30% · preço final R$ 21.000,00". O `resumo` não muda ("Com desconto" já é o preço final).
- Aprovado: grava `desconto_aprovado_pct` e `desconto_aprovado_centavos`; a venda volta com o preço final exato (CA-545-07).
- Recusado ou cancelado: desconto zero, `desconto_por = percentual`, preço final = preço de tabela, como hoje.

### PDF, contrato e auditoria

- PDF e e-mail da proposta (`VEN-15`): a linha do desconto com 2 casas e o valor, "Desconto de 8,30% (R$ 1.900,00)" (CA-545-17), nos dois modos ("Desconto de 8,00% (R$ 1.832,00)"). O preço de tabela é o da venda.
- Contrato: os marcadores não mudam (`venda.preco_final` é o gravado).
- `venda.editar` grava `desconto_por` no antes e depois. Nenhum evento novo em `vendas`.
- Permissões: as de editar a venda (`VEN-13`): outro vendedor recebe a mesma recusa do desconto, que é 404 (a venda de outro vendedor nem aparece para ele, `USR-08`, como em todas as rotas da venda); `aguardando_aprovacao` recebe 409 `APR-01` (CA-545-19).

### Interface interna

- `veiculos.services.subir_valor_venda_pela_venda(veiculo, valor_centavos, usuario, venda_codigo) -> bool` (nova; `vendas` chama pela camada de serviço, como na T-543).
- `vendas.calculo.pct_para_cima(desconto_centavos, tabela_centavos) -> Decimal` e `vendas.calculo.acima_do_limite(desconto_centavos, tabela_centavos) -> bool`.

### Leituras do arquiteto (para o Produto conferir)

1. O 4B não desce o valor de venda do veículo também quando ele já está acima do preço desta venda (outra venda subiu antes): o veículo fica com o maior, e o aviso ao vivo perde "e o valor de venda do veículo também".
2. Com o preço de tabela digitado na venda (campo aberto) e o preço final gravado, mudar o preço de tabela mantém o preço final, e o desconto se refaz.
3. Os dois campos no mesmo corpo são recusados, em vez de valer um deles, porque a tela manda só o último digitado.

## A tarefa da transferência

Não há entidade de tarefa: a pendência é a venda `vendida` com `transferencia.feita_em` nula (ADR 0037, item 6), das duas origens: a da locação com intenção de compra depois da quitação (`VEN-29`, `locacao_quitada_em` preenchida) e a de balcão concluída (`VEN-17`, desde a 1b). `?transferencia_pendente=true` e `transferencia.pendente` seguem a mesma regra.

**Aviso da venda de balcão** (`VEN-17`; texto proposto pelo arquiteto, ADR 0042, item 7, para o Produto confirmar). Na conclusão, depois do commit, aos mesmos destinatários da quitação, no sino e por e-mail:
```
tipo: "transferencia_venda"
titulo: "Fazer a transferência no Detran: RTA-2C55 para Diego Martins. VEN-0177 vendida em 07/10/2026."
link: "/vendas/177"
urgente: false
chave: "venda-transferencia-{venda_id}"
```

**Aviso da quitação.** Na quitação da locação (`VEN-29`), depois do commit, os gerentes ativos da filial (`FIL-02`) e os administradores ativos da empresa, sem repetir pessoa (`vendas.services.destinatarios_da_transferencia`; decisão do dono em 12 nov 2026), recebem no sino e por e-mail:
```
tipo: "transferencia_quitacao"
titulo: "Fazer a transferência no Detran: RTA-2C55 para Lucas Ferreira. LOC-2901 quitada em 10/10/2028."
link: "/locacoes/2901"
urgente: false
chave: "quitacao-transferencia-{venda_id}"
```

**Pendência no painel.** `vendas.selectors.transferencias_pendentes(filiais)`, a mais antiga primeiro:
- quitação: `{ "tipo": "transferencia_quitacao", "locacao_id": 2901, "venda_id": 18, "destino": { "chave": "locacoes", "id": 2901 }, "rotulo": "Transferência no Detran · RTA-2C55", "detalhe": "Lucas Ferreira · LOC-2901 quitada em 10/10/2028", "link": "/locacoes/2901" }`;
- balcão: `{ "tipo": "transferencia_venda", "locacao_id": null, "venda_id": 177, "destino": { "chave": "vendas", "id": 177 }, "rotulo": "Transferência no Detran · RTA-2C55", "detalhe": "Diego Martins · VEN-0177 vendida em 07/10/2026", "link": "/vendas/177" }`.

O painel (`relatorios`) usa o `destino` de cada item.

### POST /api/locacoes/{id}/transferencia/

Perfis: administrador e gerente da filial. Sob a locação, para abrir em qualquer plano (recurso `locacoes_vistoria`).
Corpo: `{ "feita_em": "2028-10-15" }` (não depois de hoje, não antes de `quitada_em`).
- 200: o detalhe da locação, com `compra.venda.transferencia = { "feita_em", "registrada_por": { "id", "nome" }, "pendente": false }`.
- Auditoria `venda.registrar_transferencia` e uma linha no histórico do veículo.
- 409 `VEN-11` "A transferência desta venda já foi registrada."; 409 `VEN-29` antes da quitação; 404 se a locação não tem venda; 400 em `feita_em`; 403 para os outros perfis e para o suporte em "só ver".

## Veículos à venda: mostruário e vitrine (T-418, ADR 0044)

Tela "Veículos à venda", no menu "Vitrine" (`(empresa)/vendas/vitrine`, `Vitrine-Desktop` e `-Mobile`), regras `VEN-20` a `VEN-23`, critérios `docs/qa/criterios/T-418.md` (CA-418-01 a 24). Modelo: itens 17a a 17c do modelo de dados. O site público (`/vitrine`) é da T-483.

### Quem pode

| Ação | Administrador | Gerente | Vendedor | Vistoriador | Financeiro | Plano |
| --- | --- | --- | --- | --- | --- | --- |
| Ver o mostruário, mostrar ao cliente, PDF de um e de vários | sim | sim (filiais dele) | sim (filiais dele) | — | — | `vendas_comissoes` |
| Enviar link de um e de vários | sim | sim (filiais dele) | sim (filiais dele) | — | — | `vitrine` |
| "No site" e "Destacar" | sim | só veículo das filiais dele (403 nos outros) | — | — | — | `vitrine` |
| Faixa, chave "Site publicado", "Configurar vitrine" | sim | sim (da empresa, qualquer filial) | — | — | — | `vitrine` |

- Sem o recurso: 403 `PLT-12` (`ModuloDoPlano`). O recurso `vitrine` é só do Completo (ADR 0044, item 2); até a T-378, nenhuma empresa o tem.
- Vistoriador e financeiro: 403 em todas. Vendedor: 403 em `/api/vendas/vitrine/...`, e o `GET` não manda os campos de controle.
- Suporte Giro (`PLT-07`): com "ver e editar", faz tudo menos copiar link (403 `PLT-07` "No modo suporte você não gera link para o cliente."); com "só ver", só lê, e o PDF de um e de vários conta como leitura mesmo sendo `POST` (não grava nada; leitura do produto de 01 dez 2026). O link segue com 403 `PLT-07` nos dois modos.
- Veículo fora do escopo de filial em PDF e seleção, ou que não está `a_venda`: 404.
- "No site" e "Destacar" de veículo de outra filial: 403 `VEN-22` "Este veículo é de outra filial." (o mesmo texto vai em `acoes.no_site.motivo` e `acoes.destacar.motivo`). Suporte em "só ver": `permitido: false` com "No modo só ver você não pode fazer isto" e `vitrine.acoes.publicar`/`configurar` falsos.

### GET /api/vendas/mostruario/?filial=

Filtra por `X-Filial` e `?filial=` (`USR-07`, como `vendas/resumo/`). Ordem `em_estoque` da lista da Frota (`VEI-18`). Exemplo para a Mariana no Completo (seed, caso "Veículos à venda em 07 out"):

```json
{
  "texto_topo": "Entram aqui os veículos com status à venda. Mostre ao cliente, mande o link ou o PDF.",
  "vazio": null,
  "veiculos": [
    {
      "id": 41,
      "marca_modelo": "Honda Biz 125",
      "placa": "PVE-1A07",
      "ano_modelo": 2023,
      "km_atual": 9120,
      "km_texto": "9.120 km",
      "valor_venda_centavos": 1290000,
      "capa": { "url": "https://...assinada-15-min", "largura": null, "altura": null },
      "vitrine": { "no_site": true, "destaque": false },
      "acoes": {
        "mostrar_ao_cliente": true,
        "pdf": true,
        "enviar_link": { "permitido": true, "motivo": null,
                         "link": "https://motorapida.girolocadoras.com.br/vitrine/honda-biz-125-2023-k7q2mx4p" },
        "no_site": { "permitido": true, "motivo": null },
        "destacar": { "permitido": true, "motivo": null }
      }
    }
  ],
  "vitrine": {
    "publicada": true,
    "titulo_faixa": "Vitrine publicada",
    "endereco": "motorapida.girolocadoras.com.br/vitrine",
    "url": "https://motorapida.girolocadoras.com.br/vitrine",
    "aparecem": 2,
    "total": 12,
    "contatos_7_dias": 0,
    "texto": "2 de 12 veículos do mostruário aparecem no site · 0 contatos nos últimos 7 dias",
    "acoes": { "publicar": true, "configurar": true }
  },
  "pdf_de_varios": { "maximo": 24, "motivo_acima": "Escolha até 24 veículos para o PDF." }
}
```

- `capa`: `null` sem foto (a tela mostra "Sem foto"). As fotos de "Mostrar ao cliente" vêm de `GET /api/veiculos/{id}/fotos/` (ADR 0036), capa primeiro; sem foto, a tela mostra "Este veículo ainda não tem fotos.".
- `vazio`: `null` com veículos; sem nenhum, "Nenhum veículo à venda agora. Coloque um veículo à venda pela ficha dele." (administrador e gerente) ou "Nenhum veículo à venda agora." (vendedor).
- **Sem o recurso `vitrine`:** saem `vitrine` (o bloco da faixa e o de cada cartão), `acoes.enviar_link`, `acoes.no_site` e `acoes.destacar`.
- **Vendedor com o recurso:** sai `vitrine` da faixa, `acoes.no_site` e `acoes.destacar`; cada cartão traz `vitrine: {"no_site": bool}` (sem `destaque`), para a barra dos escolhidos travar o link.
- `acoes.enviar_link`: com a vitrine fora do ar, `permitido: false`, "A vitrine está fora do ar.", sem `link`; com o veículo fora do site, "Este veículo não está no site."; no suporte, "No modo suporte você não gera link para o cliente.". `link` só com `permitido: true`.
- `acoes.no_site` e `acoes.destacar`: `permitido: false` para veículo de outra filial (gerente), e o `destacar` também sem foto ("Envie uma foto do veículo antes de colocá-lo no site."). A marca "Fora do site", "Destaque" e "Em destaque" saem de `vitrine.no_site` e `vitrine.destaque`.
- `pdf_de_varios` (sempre, em qualquer plano e perfil): o teto do PDF de vários (`VEN-21`). Com mais de `maximo` escolhidos, a tela trava "Baixar PDF" e mostra `motivo_acima`; o "Enviar link" não tem teto.
- Nunca: valor de compra, custo, margem, FIPE (`VEN-20`). Serializer próprio, com lista fechada.

### POST /api/vendas/mostruario/pdf/

`{"veiculos": [41, 42, 43]}`, na ordem do mostruário (a tela manda na ordem em que mostra). 200 `application/pdf`, `Content-Disposition: attachment`, `Cache-Control: no-store`, e o cabeçalho `Giro-Mensagem` com a mensagem codificada (`quote`): "PDF de Honda Biz 125 (PVE-1A07) baixado." (um) ou "PDF com 3 veículos baixado." (vários). Uma página por veículo com o conteúdo da `VEN-21` (ADR 0044, item 8). Nada é gravado.

- 400 `{"veiculos": ["Escolha ao menos um veículo."]}` com a lista vazia.
- 400 `VEN-21` com mais de 24 veículos (contados sem repetir), antes de procurar qualquer um e sem gerar o PDF: `{"codigo": "VEN-21", "mensagem": "Escolha até 24 veículos para o PDF.", "detalhes": {"maximo": 24}}`. Vale também para o suporte.
- 404 quando algum veículo está fora do escopo ou saiu de `a_venda` (a tela recarrega o mostruário).
- Suporte em "só ver": 200, como leitura (`suporte_metodos_de_leitura`).
- Limite: 10 por minuto por pessoa (429; revisão da Segurança da T-418).
- Medição (T-418, máquina de desenvolvimento): 24 veículos com 4 fotos de 4000×3000 cada, de 13 a 15 s e de 4,7 a 10,6 MB; com fotos de 1600×1200 que quase não comprimem (pior caso de tamanho), 3,3 s e 80,5 MB.

### POST /api/vendas/mostruario/selecao/

`{"veiculos": [41, 42, 43]}`. Cria a `SelecaoVitrine` com os que estão no site, na ordem enviada. 201:

```json
{ "link": "https://motorapida.girolocadoras.com.br/vitrine/selecao/r8kq2m4tz7wd",
  "levados": 2, "fora": 1,
  "mensagem": "Link copiado com 2 veículos. 1 escolhido não está no site e ficou fora." }
```

- Mensagens: "Link copiado com 3 veículos." sem nenhum fora; "2 escolhidos não estão no site e ficaram fora." no plural (`VEN-21`). Com um só levado: "Link copiado com 1 veículo.".
- Limite: 60 por hora por pessoa (429; revisão da Segurança da T-418).
- 409 `VEN-21` "Nenhum dos escolhidos está no site."; 409 `VEN-21` "A vitrine está fora do ar."; 400 com a lista vazia; 404 como no PDF; 403 `PLT-07` no suporte. Sem o teto de 24 do PDF (o limite técnico da lista é 100).
- Sem evento de auditoria; a seleção guarda `criada_por` e `criada_em`.

### POST /api/vendas/vitrine/veiculos/{id}/no-site/

`{"no_site": true}`. 200 com o cartão (mesmo formato do mostruário). Ligar sem foto: 409 `VEN-22` "Envie uma foto do veículo antes de colocá-lo no site.". Desligar o destacado tira o destaque junto. Pedir o estado que já está: 200 sem evento. Gerente com veículo de outra filial: 403.

### POST /api/vendas/vitrine/veiculos/{id}/destacar/

Sem corpo. 200 com o mostruário inteiro (o destaque anterior e o novo mudam, e a faixa pode mudar). Liga o "No site" do veículo se estava desligado. Sem foto: 409 `VEN-22` com o mesmo texto. O destaque anterior pode ser de outra filial (decisão de 30 nov 2026, CA-418-23). Já em destaque: 200 sem evento. Não há rota para tirar o destaque: ele sai ao destacar outro, ao desligar o "No site" do destacado ou quando o veículo sai de `a_venda`.

### GET /api/vendas/vitrine/ · PATCH /api/vendas/vitrine/

```json
{ "etiqueta": "Seminovas revisadas da nossa frota",
  "titulo": "Moto revisada, com histórico de cada quilômetro",
  "texto_apoio": "Todas passaram pela nossa oficina e têm manutenções registradas.",
  "mostrar_km_revisoes": true,
  "whatsapp": "85999990000",
  "whatsapp_texto": "(85) 99999-0000",
  "filial_exibida": { "id": 1, "nome": "Filial Centro" },
  "filiais": [ { "id": 1, "nome": "Filial Centro" } ],
  "publicada": true }
```

- `filial_exibida`: a gravada se ativa; senão a matriz (inativa ou nula). `filiais`: só as ativas.
- `PATCH` aceita `etiqueta`, `titulo`, `texto_apoio`, `mostrar_km_revisoes`, `whatsapp` (com ou sem máscara; a API guarda os dígitos) e `filial_exibida` (id). 200 com o mesmo formato. Erros no campo: "Use até 40 caracteres." (etiqueta), "Use até 80 caracteres." (título), "Use até 200 caracteres." (texto de apoio), "Informe o WhatsApp com DDD e 9 dígitos.", "Escolha uma filial ativa.". Apagar o título ou o WhatsApp com a vitrine publicada: 409 `VEN-22` "Preencha o título e o WhatsApp da vitrine antes de publicar.".
- `publicada` não muda pelo `PATCH`.

### POST /api/vendas/vitrine/publicacao/

`{"publicada": true}`. 200 com o bloco `vitrine` da faixa. Ligar sem título ou WhatsApp: 409 `VEN-22` "Preencha o título e o WhatsApp da vitrine antes de publicar.". Desligar mantém os "No site" e o destaque. O mesmo estado: 200 sem evento.

### Saída de `a_venda` e mudança de plano

- `veiculos.services.transicionar` publica `veiculos.saiu_da_venda(veiculo_id, para)`; `vendas.eventos.saiu_da_venda` desliga "No site" e destaque em nome do Sistema (`vitrine.saiu_do_site`). Na volta a `a_venda`, o veículo chega desligado.
- Sem o Completo, nada é gravado: a vitrine fica fora do ar porque o recurso saiu, e tudo volta como estava com o Completo (`VEN-23`, CA-418-19).

## Na auditoria

| Ação | Regra | `resumo` | `detalhe` |
| --- | --- | --- | --- |
| `venda.criar` | VEN-13 | Criou a venda VEN-0177 | o estado inicial ("Aguardando gerente") |
| `venda.editar` | VEN-02 | Editou a proposta da VEN-0177 | |
| `venda.enviar_proposta` | VEN-13 | Enviou a proposta da VEN-0177 | |
| `venda.reenviar_proposta` | VEN-15 | Reenviou a proposta da VEN-0177 | |
| `venda.registrar_resposta` | VEN-13 | Registrou a resposta do cliente da VEN-0177 | a nota |
| `venda.pedir_desconto` | APR-01 | Pediu desconto de 8,00% na VEN-0177 | o motivo |
| `venda.aprovar_desconto`, `venda.recusar_desconto`, `venda.cancelar_desconto` | APR-01 | Desconto da VEN-0177 aprovado (ou recusado); Pedido de desconto da VEN-0177 cancelado | o motivo |
| `venda.perder` | VEN-13 | Marcou como perdida a venda VEN-0177 | o motivo |
| `venda.vencer_proposta` | AUT-19 | Proposta da VEN-0177 vencida | 7 dias sem resposta do cliente |
| `venda.perdida` | VEN-10 | Venda VEN-0177 perdida | veículo vendido |
| `venda.preparar_assinatura` | VEN-15 | Preparou a assinatura da VEN-0177 | Contrato gerado e entrada em Contas a receber |
| `venda.cancelar_assinatura` | VEN-19 | Cancelou a assinatura da VEN-0177 | Contrato e cobrança da entrada cancelados |
| `venda.registrar_assinatura` | VEN-15 | Cliente assinou o contrato da VEN-0177 | |
| `venda.registrar_entrada` | VEN-15 | Entrada da VEN-0177 paga | |
| `venda.concluir` | VEN-06 | Venda VEN-0177 concluída | Contrato assinado e entrada paga |
| `contrato.cancelar_assinado` | — | Cancelou o contrato VEN-0177 | Venda perdida: <motivo> |
| `reembolso.criar` | DEV-02 | texto do financeiro | Venda perdida com a entrada paga |
| `comissao.lancar`, `comissao.recalcular`, `comissao.estornar` | FIN-09 | texto genérico | |
| `venda.copiar_link_proposta` | S-15 | Copiou o link da proposta da VEN-0177 | o vencimento do link (fase 1c) |
| `venda.proposta_aberta` | VEN-15 | Proposta da VEN-0177 aberta pelo link | ator Sistema, IP truncado (fase 1c) |
| `meta_venda.definir`, `meta_venda.tirar` | VEN-09 | texto genérico | o valor de antes e o de depois (fase 1c) |
| `venda.criar_da_quitacao` | VEN-11 | Criou a venda VEN-0001 da quitação | Quitação da LOC-2856 (só os eventos de antes da T-523) |
| `venda.criar_da_locacao` | VEN-29 | Criou a venda VEN-0179 da locação com compra | Locação com compra da LOC-2910 |
| `venda.quitacao_da_locacao` | VEN-29 | Registrou a quitação na VEN-0179 | Locação com compra da LOC-2910 |
| `venda.cancelar_da_locacao` | VEN-29 | Cancelou a VEN-0179 | Locação LOC-2910 encerrada antes da quitação |
| `venda.confirmar_juros` | VEN-30 | Confirmou juros de 1,46% ao mês na VEN-0179 | quem, quando e os juros (T-543) |
| `venda.gerar_locacao` | VEN-29 | Gerou a locação LOC-2910 da VEN-0179 | (T-543) |
| `venda.concluir_da_locacao` | VEN-29 | Venda VEN-0179 concluída na retirada da LOC-2910 | ator Sistema (T-543) |
| `venda.registrar_transferencia` | VEN-11 | Registrou a transferência no Detran da VEN-0001 | Feita em 13/11/2026 |
| `vitrine.ligar`, `vitrine.desligar` | VEN-22 | Ligou a vitrine; Desligou a vitrine | (T-418) |
| `vitrine.colocar_no_site`, `vitrine.tirar_do_site` | VEN-22 | Colocou PVE-1A07 no site; Tirou PVE-1A07 do site | "e tirou o destaque", quando era o destacado |
| `vitrine.destacar` | VEN-22 | Destacou PVF-2B18 no lugar de PVE-1A07 (ou Destacou PVF-2B18) | "e colocou no site", quando ligou junto |
| `vitrine.configurar` | VEN-22 | Mudou a configuração da vitrine | cada campo, antes e depois |
| `vitrine.saiu_do_site` | VEN-22 | PVF-2B18 saiu do site | ator Sistema; o status novo do veículo |

`interessado_nome` e `interessado_celular` vão mascarados (`CAMPOS_AUDITORIA`).

Testes: `tests/aceitacao/test_t502_fluxo_de_venda.py`, `tests/aceitacao/test_t502b_assinatura_e_vendida.py`, `tests/aceitacao/test_t502_fase_1c.py`, `tests/aceitacao/test_t502c_resumo_com_venda_concluida.py`, `apps/vendas/tests/test_calculo.py` e `tests/aceitacao/test_t420_venda_da_quitacao.py` e `tests/aceitacao/test_t523_venda_da_locacao.py` e `tests/aceitacao/test_t503_busca_e_comissao.py`.

## Interface interna

| Item | Uso |
| --- | --- |
| `vendas.eventos.compra_retirada` | assinante de `locacoes.compra_retirada` (`VEN-29`): desde a T-543, `registrar_retirada_da_locacao` (a venda ligada vira `vendida`; sem venda ligada, `criar_venda_da_locacao`). |
| `vendas.eventos.compra_cancelada_antes_da_retirada` | T-543: assinante de `locacoes.compra_cancelada_antes_da_retirada`: `perder_venda_da_locacao` (`VEN-29`). |
| `locacoes.services.criar_locacao_da_venda(...)` | T-543: chamado por `vendas.services.gerar_locacao` (`vendas` já depende de `locacoes`; `locacoes` não importa `vendas`). Ver `locacoes.md`. |
| `veiculos.precos.simular_compra(...)` | T-543: a conta da `VEN-30`, com `valor_venda` = o preço final; `vendas` troca os textos. |
| `veiculos.services.gravar_valor_venda_pela_venda(veiculo, valor_centavos, usuario, venda_codigo)` | T-543 (`VEN-01`): o primeiro preço digitado grava o valor de venda do veículo; não faz nada se ele já tem. |
| `veiculos.services.subir_valor_venda_pela_venda(veiculo, valor_centavos, usuario, venda_codigo) -> bool` | T-545 (`VEN-02`, ponto 4B): o preço final acima da tabela grava o valor de venda do veículo se ele está vazio ou é menor; nunca desce. |
| `vendas.eventos.locacao_quitada` | assinante de `locacoes.locacao_quitada`: `registrar_quitacao_da_locacao` (`VEN-29`). |
| `vendas.eventos.compra_encerrada_antes_do_fim` | assinante de `locacoes.compra_encerrada_antes_do_fim`: `cancelar_venda_da_locacao` (`VEN-29`). |
| `vendas.eventos.decisao_do_pedido` | assinante de `aprovacoes.pedido_decidido` (`APR-01`, origem `venda`): `aplicar_decisao_desconto`. |
| `vendas.eventos.contrato_assinado` | assinante de `contratos.contrato_assinado` (origem `venda`, `tipo = contrato`): `registrar_contrato_assinado` e `concluir_se_pronto`. |
| `vendas.eventos.entrada_paga` | assinante de `financeiro.parcela_paga` (origem `venda`, `tipo = entrada`): `registrar_entrada_paga` e `concluir_se_pronto`. |
| `vendas.contrato` | os valores dos marcadores da venda; registra o montador em `contratos.origens` no `ready()` (a prévia do modelo com `venda_id`). |
| `vendas.services.trava_do_estoque(veiculo)` | registrada em `veiculos.services.registrar_trava_do_estoque` no `ready()` (`VEN-10`). |
| `vendas.calculo` | módulo puro: `calcular(Entrada)`, `vencimentos(dia, n)`, `LIMITE_DESCONTO_PCT`. |
| `vendas.services.criar_venda_da_locacao(...)`, `registrar_quitacao_da_locacao(...)`, `cancelar_venda_da_locacao(locacao_id, codigo)` | `VEN-29`; idempotentes pela `locacao` única. |
| `vendas.services.registrar_transferencia(venda, feita_em, usuario)` | a rota da locação. |
| `vendas.selectors.venda_da_locacao(locacao_id)` | bloco `compra.venda` do detalhe da locação (ADR 0015). |
| `vendas.selectors.transferencias_pendentes(filiais)` | painel (`relatorios`). |
| `vendas.selectors.vendas_do_veiculo(veiculo_id)` | histórico do veículo (ADR 0015); o interessado sem cadastro não entra. |
| `vendas.selectors.vendidas_entre(filiais, inicio, fim, vendedor_id=None)` | `VEN-12`: número e soma das vendas concluídas (as duas origens, `VEN-29`); lida pelo ticket médio do início (`relatorios`) e pelo resumo. |
| `vendas.selectors.comissao_das_vendidas_entre(filiais, inicio, fim, vendedor_id=None)` | `FIN-09` (T-503): a comissão não estornada das mesmas vendas; lida pelo resumo. |
| `vendas.selectors.buscar(qs, busca, usuario)` | T-503: o `?busca=` da lista. |
| `vendas.resumo` | fase 1c: `resumo(usuario, filiais, mes, onde)`, `vendidas_do_mes`, `comissao_do_mes`, `aguardando_texto`, `funil`, `conversao`, `em_negociacao`, `meta`, `para_retornar`, `ticket`; lido pelo início do vendedor e pelo contador `propostas` (`relatorios`). |
| `vendas.envio` | fase 1c: o PDF (`pdf_da_proposta`, `gravar_pdf`), o e-mail depois do commit (`agendar_envio`, tarefa `vendas_enviar_proposta`), o texto do envio e o link público (`gerar_link`, `consultar`). |
| `vendas.metas` | fase 1c: `definir_metas(filial, mes, pedidas, por)`, `quadro(filial, mes)`, `soma(filiais, mes, vendedor_id)`. |
| `vendas.eventos.saiu_da_venda` | assinante de `veiculos.saiu_da_venda` (T-418): `vitrine.tirar_da_vitrine_ao_sair`, em nome do Sistema. |
| `vendas.vitrine` | T-418 (ADR 0044): `ligar_no_site`, `destacar`, `publicar`, `configurar`, `criar_selecao`, `link_do_veiculo`, `link_da_selecao`. |
| `vendas.folheto` | T-418: o PDF de um ou de vários veículos à venda (`contratos.pdf.gerar`). |
| `vendas.selectors.configuracao_vitrine()`, `filial_exibida()`, `veiculos_no_site()`, `contatos_da_vitrine(desde)` | T-418; lidos também pela T-483. |
| `vendas.selectors.vitrine_aberta(configuracao=None)` | T-483 (ADR 0045, item 3): o recurso `vitrine`, a empresa num estado que opera e "Site publicado"; `vitrine_no_ar` passa a ser o mesmo. `contatos_da_vitrine` conta as vendas com `contato_site_em`. |
| `vendas.vitrine_publica` | T-483: o site público (`docs/api/vitrine.md`): resolvedores com consultas fixas, montagem das páginas, `url_da_foto`, `receber_contato` e `recusar_apagar_ultima_foto` (assinante de `veiculos.foto_apagada`, 409 `VEN-25`). |
| `vendas.services.criar_interessado_do_site`, `assumir`, `trocar_vendedor`, `pode_assumir` | T-483 (`VEN-28`): a venda do formulário, "Assumir" (409 `VEN-28` "Esta venda já foi assumida por <nome>."), a troca do vendedor e o "agir sem assumir" nas ações que editam. |

T-483 (ADR 0045, itens 9 a 12): a venda ganha `contato_site_em` e `nome_no_site` (migration `vendas` 0005); a lista e o detalhe, `origem_site` (`{"texto": "Contato pelo site em 07 out, 10:15"}` ou nulo), `nome_no_site` (só quando difere do cadastro) e `acoes.assumir` (`{permitido, motivo}`). O vendedor vê também as vendas do site sem vendedor da filial dele. Rotas novas: `POST /api/vendas/{id}/assumir/` (administrador, gerente, vendedor; o suporte recebe 403 `PLT-07` "No modo suporte você não assume a venda.") e `PATCH /api/vendas/{id}/vendedor/` com `{"vendedor_id"}` (gerente e administrador; pessoa ativa que vende na filial, senão 400 no campo; a comissão `pendente` passa ao vendedor novo). Depois, na conferência do QA (pontos T-483 qa · 2, 3 e 4, padrão A): `acoes.trocar_vendedor` com a `janela` e a resposta `{"mensagem", "venda"}` (ver "PATCH /api/vendas/{id}/vendedor/"); a venda do site sem vendedor recusa a troca (409 `VEN-28`) e o suporte também (403 `PLT-07`). Na auditoria: `venda.criar_pelo_site` (Sistema), `venda.assumir` e `venda.trocar_vendedor`.

`financeiro` ganha `lancar_comissao(..., base_centavos=, pct=)`, `recalcular_comissao(origem, base_centavos=, valor_centavos=)` (só a `pendente`) e o tipo de conta `entrada`. `empresas.ConfiguracaoEmpresa` ganha `comissao_venda_pct` (3,00) e `juros_venda_mes_pct` (0,00).

`contratos` (fase 1b): a finalidade `venda` passa a "Compra e venda" (migration `contratos` 0005, só o rótulo); o modelo pronto `compra_venda` (rascunho do backend, para o dono revisar com o advogado); os marcadores `venda.codigo`, `venda.preco_tabela`, `venda.desconto`, `venda.preco_final`, `venda.forma`, `venda.entrada`, `venda.parcelas`, `venda.juros_mes` e `venda.primeiro_vencimento`, só na finalidade `venda`; o `IMP-04` com o texto da venda (`sem_modelo_publicado(finalidade)`); `cancelar_assinado(contrato, motivo)`, só com `origem_tipo = venda` (o `cancelar` comum recusa o assinado com 409 `contrato_assinado`); e a prévia do modelo aceita `venda_id`.
