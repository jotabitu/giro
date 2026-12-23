# app `veiculos`

**Schema:** empresa
**Escopo:** Categorias e tabela de preços, veículos, documentos, leitura de km, histórico de status.
**Regras:** VEI (ver `docs/regras-de-negocio.md`)
**Telas:** Frota, Veiculo, Precos (ver `docs/telas/README.md`)

## Estrutura esperada

```
veiculos/
├── models.py       dados
├── services.py     regras e mudanças de status (único lugar que muda status)
├── selectors.py    consultas
├── api/            serializers.py, views.py, urls.py (finos)
├── tasks.py        tarefas Celery deste domínio
├── admin.py
└── tests/          test_<regra>_*.py
```

Contrato da API: `docs/api/veiculos.md` (escrito pelo arquiteto antes da implementação).

## Implementado (T-013)

- `models.py`:
  - `Categoria`, com nome único por filial sem diferenciar maiúsculas; `filial` nula vale para a empresa toda;
  - `PrecoCategoria`, com uma vigência por data (`LOC-15`);
  - `Extra` (`LOC-02`);
  - `Veiculo`, uma máquina de estados (`TRANSICOES_VEICULO`, `REGRA_TRANSICAO = "transicao_veiculo"`). Placa e chassi são únicos em qualquer estado, e o banco tem um `CHECK` de 17 caracteres no chassi;
  - os apoios `HistoricoStatusVeiculo`, `LeituraKm` e `TransferenciaVeiculo`, com a origem genérica (`origem_tipo`, `origem_id`, `origem_codigo`).
- `services.py`:
  - `transicionar`, o único caminho para mudar o status. Ela grava o histórico e a auditoria, e devolve ou ocupa a vaga do plano ao entrar em `vendido` ou `baixado` ou sair deles;
  - as ações `bloquear`, `desbloquear`, `colocar_a_venda`, `voltar_para_frota` e `baixar`;
  - `cadastrar` (`VEI-01`, `PLT-03`), `editar` e `corrigir_identificacao`;
  - `receber_na_troca` (`VEI-07`) e `transferir` (`VEI-04`);
  - `atualizar_km`, `corrigir_km` e `pedir_correcao_km`, que abre o pedido `APR-06` pela porta `comum.aprovacoes` (ADR 0019);
  - extras. Os serviços e as rotas de categoria e de preço da categoria saíram na T-522 (ADR 0043); `Categoria` e `PrecoCategoria` ficam guardados para as locações de antes.
- `selectors.py`:
  - `preco_vigente(categoria, data)`;
  - a representação, com `acoes` e `situacao`, e a lista com as contagens das abas;
  - `ocupacao` do veículo e `ocupacao_da_frota` da filial (`VEI-06`);
  - `extras_ativos()` (cartão "Extras" de Configurações, T-522).
- `api/`: as rotas de `docs/api/veiculos.md`, menos documentos e exportação.

## Implementado (T-079)

- `DocumentoVeiculo` (`VEI-03`): um ativo por tipo; renovar deixa o anterior `ativo=False`. O `arquivo` fica no armazenamento privado de `comum.arquivos` (`AUD-05`).
- `services.enviar_documento`, `situacao_do_documento` (no dia da validade já é `vencido`) e a recusa 422 `VEI-03` do `desbloquear` com CRLV ou seguro ativo vencido.
- `services.aplicar_vencimento_de_documentos` e a tarefa `aut_06_vencimento_de_documentos` (Beat às 07:00, uma por empresa):
  - 30 dias antes, alerta no sino dos gerentes da filial (`FIL-02`), uma vez por documento, e o evento `veiculos.documento_vencendo`;
  - no dia, CRLV ou seguro: `disponivel` vai para `indisponivel` ("Seguro vencido"), com a origem `documento`; `alugado`, `reservado` e `em_manutencao` não mudam, e os gerentes recebem uma tarefa urgente (T-085).
- `selectors.resumos_de_documentos` (o `documentos_resumo` da ficha e da lista) e `representacao_documento`, com a URL assinada nova a cada leitura.
- `selectors.ve_valores` e `sem_valores` (D-25, `USR-09`): o vistoriador recebe frota, ficha e categorias sem `_centavos` nem blocos de preço, aplicado depois do serializer; preços e extras respondem 403 a ele.
- Rotas: `GET` e `POST /api/veiculos/{id}/documentos/` (multipart) e `GET .../documentos/historico/`.

## Implementado (T-083)

- `transferir` pede `categoria_id` quando a categoria atual é só da filial de origem (`VEI-04`, `FIL-04`): uma categoria ativa, do mesmo tipo, da empresa ou do destino. Categoria da empresa passa direto. A `TransferenciaVeiculo` guarda `categoria_origem` e `categoria_destino`.

## Para os outros apps

- Para mudar o status: `services.transicionar(veiculo, "alugado", origem=services.OrigemDaMudanca("locacao", id, "LOC-2856"))`. Transição fora da tabela: 409 `transicao_veiculo`, com `detalhes = {de, para}`.
- Vistoria e OS gravam o km por `services.atualizar_km(veiculo, km, origem=...)`. Km menor responde 422 `VEI-01`.
- Para o preço numa data, use `selectors.preco_vigente(categoria, data)`. A locação copia o preço na assinatura (`LOC-15`).
- Blocos da representação (ADR 0015), no alvo `"veiculos.Veiculo"`: `locacao_atual`, `manutencao` e `indicadores_financeiros`. O `documentos_resumo` vem do próprio app (T-079). Cada bloco pode ter `alerta: {codigo?, rotulo, tom}`, e o de maior gravidade vira a `situacao`. O `indicadores_financeiros` só sai na ficha para administrador, gerente e financeiro (`VEEM_CUSTO`); para os demais a chave fica ausente (`USR-09`, T-156).

## Fornecido a outros apps

- Para o plano (`PLT-03`): `registrar_contador("veiculos", ...)`, que conta os veículos fora de `vendido` e `baixado`.
- Para as filiais: o contador `veiculos` da operação que impede desativar (`FIL-06`) e os `indicadores` `veiculos` e `ocupacao_pct`.

## Eventos publicados

| Evento | Dados |
| --- | --- |
| `veiculos.km_atualizado` | `veiculo_id`, `km` (cada leitura e correção, para `MAN-03`) |
| `veiculos.documento_vencendo` | `documento_id`, `veiculo_id`, `tipo`, `validade` (alerta de 30 dias, `AUT-06`) |

Assina `aprovacoes.pedido_decidido` em `eventos.py` (T-081): `APR-06` aprovado chama `services.aplicar_correcao_aprovada`, que corrige o km como o gerente faria, com a aprovação como origem da leitura. Se o km mudou depois do pedido, responde 409 `km_mudou` e a aprovação volta.

## Catálogo de marcas e modelos (T-257)

- `catalogo.py`: lê `dados/catalogo_modelos.csv` uma vez por processo (`modelos()`, com `cache`); `listar` para `GET /api/veiculos/modelos/` e `achar_modelo` para a leitura do CRLV-e (`VEI-08`, ADR 0026, item 7). Sem tabela nem migração.
- `management/commands/atualizar_catalogo_modelos.py`: regrava o CSV a partir da tabela FIPE baixada pela equipe, sem duplicata e em ordem, mantendo os ids da Parallelum (T-422). O comando não consulta a internet.

## Referência FIPE automática (T-422, VEN-01, VEI-08, ADR 0038)

- O CSV do catálogo tem 5 colunas: `marca,modelo,tipo,marca_id,modelo_id`. Os ids são os `code` da Parallelum. Quando a linha da lista própria vence uma duplicata da Parallelum, ela herda os ids. `catalogo.pelos_ids` e `catalogo.versoes_fipe` usam esses ids.
- Campos `fipe_*` no `Veiculo` e `referencia_fipe_mes`/`referencia_fipe_origem` (migração 0021). A referência digitada antes da T-422 fica com origem `manual` ("informada à mão"). Situação e origem só mudam pelo servidor.
- `fipe.py` concentra a máquina de estados. `casar_fipe` casa a versão. `escolher_versao_fipe` atende o `POST /api/veiculos/{id}/fipe/` (409 no vendido e no baixado). `aplicar_referencias_fipe` grava o evento de lote `veiculo.referencia_fipe_rotina` e `bloco_referencia_fipe` monta o bloco `referencia_fipe` do detalhe.
- `rotina_fipe.py` tem a rodada diária, a task `fipe_rodada_do_dia` às 04:30 no Beat:
  - Faz um pedido por (código, ano) por mês e respeita o orçamento de `GIRO_FIPE_PEDIDOS_POR_DIA`.
  - Para no 429, em 3 erros seguidos ou com menos de 20 pedidos restantes, e mantém a trava de 70 min.
  - Uma variação acima de 50% não é aplicada e vira aviso no Sentry.
  - Se a API cair, o último valor fica.
  - O cache de preços, anos e rodada vive no `public` (`apps/plataforma/fipe.py`).
- `placa_fipe.py` atende o `GET/POST /api/veiculos/consulta-placa/`. Fica desligado sem `GIRO_FIPE_PLACA_ATIVA`; o limite é 3 por dia por empresa, com uma cota única no `public`. A placa nunca vai para o log nem para o Sentry (`comum/sentry.py`).
- O cliente fica em `integracoes/fipe/` (`Parallelum` e `FipeFalsa`), escolhido por `GIRO_PROVEDOR_FIPE`.

## Leitura do CRLV-e (T-265, VEI-08, ADR 0026)

- `leitura.py`: `POST /api/veiculos/leitura-crlv/`; confere o arquivo (400 para o que não é PDF nem pela extensão nem pelos bytes, 422 `VEI-08` para o resto), roda o filho de `integracoes.leitura_documentos`, acha marca e modelo no catálogo e devolve até 18 campos (9 desde a T-265, mais os 9 do documento da T-421) com o comprovante (`comum.comprovante_leitura`). Log só com tipo, resultado, motivo, quantidade, ms, schema e usuário.
- `services.cadastrar_com_crlv`: o `POST /api/veiculos/` em multipart com `crlv_arquivo`, `crlv_validade`, `crlv_exercicio` e `leitura`; veículo e `DocumentoVeiculo` `crlv` numa transação, o arquivo apagado se ela falhar.
- `Veiculo.combustivel` e `DocumentoVeiculo.exercicio` (migração 0006).

## Dados do documento, rastreador e anotações (T-421, VEI-09)

- 12 colunas opcionais no `Veiculo` (migração 0007, com os `CHECK` de faixa); `models.CAMPOS_DA_VEI_09` liga a chave da API (`documento.lotacao`, `rastreador.numero`, `anotacoes`) ao campo do model (`tipo_documento` é o "tipo" do CRLV-e; `observacoes_crlv`, as observações). Texto vazio é `""` no banco e `null` na API.
- `services._validar_vei_09`: formato e mensagens da tabela do contrato, erro com a chave pontuada; no `editar`, cada chave enviada substitui, ausente não muda. O `veiculo.editar` é gravado à mão (não pelo `auditar`) para levar as chaves pontuadas e o `preenchido_pelo_documento` da leitura no editar.
- `selectors.dados_do_documento`: os blocos no detalhe e nas respostas do `POST` e do `PATCH`; `numero_motor` e `observacoes` ausentes para vendedor, vistoriador e financeiro.
- A leitura lê os 9 campos do documento (`crlv.py`: `potencia_cilindrada`, `especie_tipo`, `carroceria`, `lotacao`, `peso_bruto_kg`, `numero_motor` e o bloco das observações em várias linhas; `crlv.VAZIO` para o campo que o documento traz vazio). `POST /api/veiculos/{id}/leitura-crlv/` é a leitura no editar: confere placa e chassi (422 `crlv_outro_veiculo`), tira os dois da resposta e emite o comprovante com o `id` do veículo (`comprovante_leitura.conferir_do_veiculo`).

## Falta

- O e-mail ao gerente da `AUT-06` entra com o contrato de notificações; hoje o aviso é só no sino.
- A exportação (`AUD-07`) e a recusa `VEN-10` do `voltar-para-frota` entram com os apps delas.

## Excluir sem histórico (T-515, VEI-22)

- `Veiculo.excluido_em` e `excluido_por`. `Veiculo.objects` (manager da `MaquinaDeEstados`) tira o excluído de tudo; `Veiculo.todos` vê também os excluídos. Placa e chassi únicos só fora do excluído (`veiculo_placa_unica`, `veiculo_chassi_unico`).
- `exclusao.py`: `historico(veiculo)` lê os contadores `historico_<tipo>` do alvo `veiculos.Veiculo` (ADR 0015; `locacoes`, `vendas`, `vistorias`, `financeiro`, `movimentacoes` e a transferência, daqui), os textos e `acao()`, o `acoes.excluir` da ficha.
- `services.excluir(veiculo)`: com o veículo travado, 409 `VEI-22` com `historico`; desliga planos, documentos e fotos, desconta o uso do plano (`PLT-03`) e grava `veiculo.excluir`. Testes: `tests/aceitacao/test_t515_excluir.py`.

## Implementado (T-486, T-487)

- `VEI-18`: `selectors.anotar_entrada_no_estoque` (a última passagem para `a_venda` que não veio de `vendido`), `dados_do_estoque` e os campos `a_venda_desde`, `dias_em_estoque` e `parado` na lista e na ficha (ausentes para o vistoriador). `?ordem=em_estoque`, padrão com `?status=a_venda`.
- `VEI-19`: o limite vem de `empresas.selectors.limite_dias_parado()`; a ficha traz `limite_dias_parado`.
- `AUT-18`: `services.avisar_veiculos_parados(hoje)` e a tarefa `aut_18_veiculos_parados` (Beat às 07:00). A entrada já avisada fica em `Veiculo.estoque_aviso_entrada_em`.
- `VEI-20`: `selectors.estoque_a_venda(filiais)` e `parados_a_venda(filiais, limite, hoje)`, lidos pelo painel (`relatorios`).
