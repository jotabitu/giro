# Assinatura da empresa (Admin › Assinatura)

**Dono:** arquiteto · **Versão:** 03 nov 2026 (T-411, copiar link de pagamento no "Pagar"); 15 out 2026 (T-236, T-231, T-194, T-217, T-213; T-193; T-183) · **App:** `plataforma` (lê e grava no `public`, servido no host da empresa) · **Regras:** PLT-01, PLT-02, PLT-03, PLT-04, PLT-05, PLT-06, PLT-11, PLT-13, PLT-14, PLT-15, PLT-16, AUD-08, AUT-13, tabela de estados da empresa · **ADR:** 0007, 0014, 0023 · **Telas:** Admin-Assinatura (desktop e celular) · **Critérios:** `docs/qa/criterios/assinatura.md` (CA-ASS-01 a 21, 26 a 29, 40, 41, 46 a 49 e 59)

Decisão do dono em 14 out 2026: a tela `Admin-Assinatura` entra inteira no MVP, com a cobrança real. Este contrato completa o que `GET /api/assinatura/` (`plataforma.md`, "Do lado da empresa") ainda não entregava, levantado na T-170: mudar e comparar planos, forma de pagamento, faturas, dados da nota fiscal, o cartão do plano acima e a data da 1ª fatura. "Cancelar assinatura", pausar, desfazer o cancelamento e o apagamento (`PLT-06`, `AUD-08`, tela `Admin-Cancelar`) estão em `docs/api/cancelamento.md` (T-194); aqui só aparecem onde mexem nas faturas.

Convenções gerais em `docs/api/README.md`. Modelo em `docs/decisoes/modelo-de-dados.md` (itens 2 e 3 e apoio do `public`). Os módulos que cada plano liga (`PLT-12`) estão na ADR 0024 e em `plataforma.md`, "Módulos por plano".

> **O que mudou na T-193 (decisões do dono de 14 out 2026, regras na T-190).** Saíram as marcas [D-1] a [D-10]: as respostas estão nas regras e na tabela "Decisões de 14 out 2026". Mudou em relação ao que este contrato recomendava: (1) escolher a forma de pagamento **não** ativa a empresa; ela fica `em_teste` até o fim do teste, e só a 1ª fatura paga leva a `ativa` (U1); (2) a `oferta` vira o cartão "Precisa de mais veículos ou filiais?", com os itens prontos da `PLT-11`, sem domínio próprio nem API (U11). Entraram: uma tentativa só do cartão e "Pagar" por outro meio (U8), a NFS-e pelo parceiro depois de paga e o endereço nos dados fiscais (U9, `PLT-15`), os e-mails de cobrança, a mudança no teste com a 1ª fatura já paga (`PLT-04`), a mudança de ciclo e a reativação da cancelada pela equipe, e o vencimento depois da volta da pausa. Quem já começou a T-185, a T-186 ou a T-187 confere a seção "O que muda para as tarefas abertas", no fim.

> **O que mudou na T-213 (decisões do dono de 14 out 2026, regras na T-211).** (1) O endereço da nota (`PLT-15`, opção B) deixa de nascer nulo para sempre: é copiado uma vez do endereço da filial matriz, quando ela é criada no passo 6, e depois cada um muda por conta própria; o seed já nasce com o endereço da Filial Centro (CA-ASS-47 e 48). (2) O downgrade agendado é conferido na geração da fatura, 5 dias antes, e não acontece se deixou de caber; o plano muda no dia do vencimento (CA-ASS-40 e 41). (3) A reativação da `cancelada` com fatura em atraso deixa de ser `[decisão]`: a recusa 409 `fatura_em_atraso` fica (opção A, CA-ASS-46). Veja "O que muda para as tarefas abertas".

> **O que mudou na T-194 (cancelar e pausar, regras da T-190 e da T-211).** O contrato de cancelar, pausar, desfazer e apagar é `cancelamento.md`. Aqui: `acoes.cancelar` deixa de ser `false` fixo, entram `acoes.desfazer_cancelamento`, `pausar` e `voltar_pausa` e os blocos `cancelamento` e `pausa`; `proxima_fatura` vem `null` com cancelamento ou pausa marcados; a `gerar_faturas` pula os períodos depois do acesso e dentro da pausa; com cancelamento marcado, mudar de plano é recusado; na `cancelada`, a forma de pagamento é desfeita no parceiro.

> **O que mudou na T-217 (decisão do produto de 14 out 2026, regra na T-216).** A reativação da `cancelada` pela equipe não cobra duas vezes o período já pago: com o último período pago ainda correndo, a fatura nova vence no dia seguinte ao fim dele e `dia_vencimento` não muda; senão, vence no dia da volta, como antes (CA-ASS-49). Veja "Mudança de ciclo e reativação pela equipe".

> **O que mudou na T-236 (decisões do dono de 15 out 2026, regras na T-235, achado M-01 da T-230).** A fatura passa a guardar o tomador como foi na nota, ou na baixa quando a emissão da nota está desligada, e ele não muda depois (`PLT-14`, CA-ASS-59): campos `tomador_*` na `FaturaAssinatura` e o serviço `gravar_tomador`; `emitir_nota_fatura` lê o tomador da fatura, não da `Empresa`. A auditoria `empresa.dados_fiscais` no `public` guarda "alterado" no lugar da razão social, do endereço e do e-mail (`auditoria.md`). O apagamento (`cancelamento.md`) e a compra de quem já foi cliente (`PLT-16`, `plataforma.md`) usam o mesmo tomador. Veja "Tomador da fatura" e "O que muda para as tarefas abertas".

---

## Quem usa

- `GET /api/assinatura/` continua para **todos os perfis** (as telas de Filiais, Usuários e Veículos leem o `uso`). Os blocos novos do administrador (`forma_pagamento`, `dados_fiscais`, `oferta`, `acoes`) vêm **ausentes** para os outros perfis, como o bloco do vendedor em `veiculos.md`.
- Todas as outras rotas deste contrato são **só do administrador** (tabela de perfis: "Administração ... assinatura"; `PLT-04`, `PLT-13`). Outro perfil: 403 `{ "codigo": "permissao", "mensagem": "Só o administrador mexe na assinatura" }`.
- Suporte Giro dentro da empresa (`PLT-07`): só lê. Nenhuma escrita deste contrato aceita token de suporte, nem com "ver e editar" (dinheiro e dados fiscais da empresa são decisão do administrador): 403 `{ "codigo": "PLT-07", "mensagem": "O suporte não mexe na assinatura da empresa" }`. CA-ASS-19.

### Estado da empresa e o que cada rota aceita

`somente_leitura` (empresa `suspensa`, `pausada` ou `cancelada`) faz todo endpoint de escrita responder 403 `empresa_sem_operacao` (`plataforma.md`). **Exceção** (`PLT-13`, tabela de estados): a empresa `suspensa` precisa conseguir pagar para voltar a `ativa` na hora, então estas rotas continuam abertas para ela: `PUT forma-pagamento/`, `POST faturas/{codigo}/pagar/` e `PATCH dados-fiscais/`. A exceção fica numa lista explícita na permissão de `somente_leitura`, com teste (CA-ASS-27).

| Rota | `em_teste` | `ativa` | `inadimplente` | `suspensa` | `pausada`, `cancelada` |
| --- | --- | --- | --- | --- | --- |
| ler (`GET`) | sim | sim | sim | sim | sim (`cancelada` não entra no sistema, `AUD-08`) |
| mudar de plano e desfazer o downgrade | sim | sim | não (`PLT-04`) | não (`PLT-04`) | não |
| forma de pagamento | sim | sim | sim | sim | não |
| pagar fatura | sim | sim | sim | sim | não |
| dados fiscais | sim | sim | sim | sim | não |

Fora da tabela: 409 `{ "codigo": "transicao_empresa", "mensagem": "<texto do caso>" }`, com os textos de cada rota abaixo. Em `pausada` e `cancelada` a 403 `empresa_sem_operacao` vem antes.

---

## GET /api/assinatura/ (campos novos)

Os campos de hoje (`plano`, `status`, `teste`, `faixa_aviso`, `uso`, `somente_leitura`) não mudam. Entram:

```json
{
  "plano": { "id": 2, "nome": "Profissional", "preco_contratado_centavos": 16000, "ciclo": "mensal" },
  "status": "em_teste",
  "teste": { "inicio": "2026-10-07", "fim": "2026-10-21", "dias_restantes": 14 },
  "proxima_fatura": { "vencimento": "2026-10-22", "valor_centavos": 16000, "descricao": "Plano Profissional · 22 out a 21 nov" },
  "plano_proximo": null,
  "faixa_aviso": null,
  "uso": { "...": "como hoje" },
  "somente_leitura": false,

  "forma_pagamento": {
    "forma": null,
    "situacao": { "codigo": "sem_forma", "rotulo": "Nenhuma cadastrada. Escolha até 21 out para não perder o acesso.", "tom": "alerta" },
    "cartao": null,
    "prazo": "2026-10-21"
  },
  "dados_fiscais": {
    "razao_social": "Moto Rápida Locações Ltda",
    "cnpj": "12345678000195",
    "endereco": { "cep": "60325000", "logradouro": "Av. Bezerra de Menezes", "numero": "1200", "complemento": null, "bairro": "São Gerardo", "cidade": "Fortaleza", "uf": "CE" },
    "email_cobranca": "mariana@motorapida.com.br"
  },
  "oferta": {
    "titulo": "Precisa de mais veículos ou filiais?",
    "plano": { "id": 3, "nome": "Completo", "preco_mensal_centavos": 89900 },
    "itens": ["Veículos, filiais e usuários sem limite", "Implantação acompanhada por chamada", "Suporte prioritário"]
  },
  "acoes": { "mudar_plano": true, "desfazer_mudanca_plano": false, "escolher_forma_pagamento": true, "editar_dados_fiscais": true, "cancelar": false }
}
```

- `teste.inicio` é novo (a tabela de faturas mostra a linha do teste com essa data). `teste` é `null` fora de `em_teste`.
- **`status`** segue a tabela de estados: a empresa fica `em_teste` até `teste.fim`, **mesmo com a forma escolhida ou a 1ª fatura paga** (`PLT-01`, U1). Com isso continuam a faixa "Teste grátis até 21 out", os avisos da `IMP-06` e a troca livre de plano (CA-ASS-02, CA-ASS-03).
- **`proxima_fatura`** é o que a tela mostra em "R$ 160,00 por mês, a partir de …": a próxima fatura do período (`tipo = mensalidade`) ainda não paga, ou a que ainda vai nascer. A 1ª fatura vence **no dia seguinte ao fim do teste** (`PLT-01`): Moto Rápida, teste de 07 a 21 out, vence em **22 out** (a referência diz 21 out e erra; correção na T-188). Com a FAT-0001 já paga no teste, a próxima é a de 22 nov ("Plano Profissional · 22 nov a 21 dez"). Com um downgrade ou mudança de ciclo agendados, `valor_centavos` e `descricao` já são os do que vale na virada. `null` em `pausada` e `cancelada`, e também com cancelamento ou pausa marcados (`cancelamento.md`, blocos `cancelamento` e `pausa`).
- **`plano_proximo`**: `{ "id", "nome", "ciclo", "vale_em": "2026-11-22" }` quando há downgrade (`PLT-04`) ou mudança de ciclo pela equipe agendados; senão `null`. A tela mostra "Muda para Essencial em 22 nov" com `vale_em`.
- **`forma_pagamento`** (`PLT-13`):
  - `forma`: `cartao`, `pix_automatico`, `boleto` ou `null`.
  - `cartao`: `{ "bandeira": "visa", "final": "4242" }` quando já há cartão guardado no parceiro; senão `null`. O Giro nunca tem o número do cartão (ADR 0023).
  - `situacao.codigo`, na ordem (a primeira que valer):

    | `codigo` | Quando | `rotulo` | `tom` |
    | --- | --- | --- | --- |
    | `sem_forma` | `forma` nula | em teste: "Nenhuma cadastrada. Escolha até 21 out para não perder o acesso."; fora dele: "Nenhuma cadastrada." | `alerta` |
    | `aguardando_autorizacao` | Pix automático pedido e ainda não autorizado no banco | "Autorize o Pix automático no app do seu banco." | `alerta` |
    | `cartao_recusado` | a última cobrança no cartão foi recusada (`PLT-02`) | 1ª recusa: "O cartão foi recusado. Tentamos de novo amanhã."; 2ª: "O cartão foi recusado de novo. Pague a fatura por Pix ou boleto." | `perigo` |
    | `cartao_na_primeira_fatura` | `cartao` escolhido e ainda sem cartão guardado | "Você cadastra o cartão ao pagar a primeira fatura." | `info` |
    | `ativa` | resto | "Cartão Visa final 4242 · cobrança automática todo mês", "Pix automático autorizado", "Boleto enviado por e-mail 5 dias antes" | `sucesso` |
  - `prazo`: último dia para escolher a forma sem a empresa ir a `suspensa` no dia seguinte = `teste.fim`, só em `em_teste` com `forma` nula; senão `null`. Escolher a forma **não** muda o `status` (U1): ela só evita a suspensão no fim do teste e deixa a 1ª fatura seguir a régua.
- **`dados_fiscais`** (`PLT-15`): ver `PATCH /api/assinatura/dados-fiscais/`. CNPJ só com dígitos. `endereco` é `null` até a matriz ser criada no passo 6 (a compra não pede endereço; ver `PATCH /api/assinatura/dados-fiscais/`, "De onde vem o endereço").
- **`oferta`** é o cartão do plano acima (`PLT-11`): o primeiro plano ativo acima do atual pela `ordem`. `titulo` é sempre "Precisa de mais veículos ou filiais?"; `itens` são os textos prontos do que o plano acima inclui e o atual não, na ordem da tabela da `PLT-11`, montados pela API a partir do catálogo (a mesma fonte da `Compra-Planos` e da `Plat-Planos`). Nunca citam NF-e, domínio próprio, portal do cliente, API e integrações nem contrato digital como extra (CA-ASS-20, CA-ASS-21). `null` quando a empresa já está no Completo ou não há plano ativo acima. O frontend não monta texto de recurso: mostra `titulo`, `plano.nome`, o preço e os `itens`, e "Ver planos" abre a lista de `GET /api/assinatura/planos/`.

  | Plano atual | `oferta.plano` | `itens` |
  | --- | --- | --- |
  | Essencial | Profissional | "Vendas, manutenção e despesas", "Pix e boleto automáticos", "Comissão de vendedores e relatórios", "Até 150 veículos, 3 filiais e 10 usuários" |
  | Profissional | Completo | "Veículos, filiais e usuários sem limite", "Implantação acompanhada por chamada", "Suporte prioritário" |
  | Completo | — | `oferta: null` |

  Os textos de cada plano ficam num só lugar no backend (o catálogo da `PLT-11`, `plataforma/catalogo.py`, função pura), com teste que confere a tabela da regra. Quando o produto mudar a `PLT-11`, muda só esse arquivo.
- **`acoes`** já cruza perfil, estado da empresa e a tabela acima; o frontend mostra só o que vier `true`. `desfazer_mudanca_plano` vem `true` com downgrade agendado pelo administrador. `cancelar`, `desfazer_cancelamento`, `pausar` e `voltar_pausa` estão em `cancelamento.md`; com cancelamento marcado, `mudar_plano` e `desfazer_mudanca_plano` vêm `false`.

Caso do seed: Moto Rápida em 07 out → `status` `em_teste`, `proxima_fatura` 22 out, 16000, `forma` nula com `sem_forma` e prazo 21 out, `endereco` igual ao da Filial Centro (Av. Bezerra de Menezes, 1200, São Gerardo, Fortaleza, CE, CEP 60325-000), `email_cobranca` igual ao e-mail da Mariana, `oferta` Completo com os 3 itens, `acoes` todas `true` menos `desfazer_mudanca_plano`, `desfazer_cancelamento`, `pausar` (em teste não pausa), `voltar_pausa` e `desistir_pausa`; `cancelamento` e `pausa` `null`.

---

## GET /api/assinatura/planos/

Administrador. "Mudar de plano" e "Comparar planos" abrem a mesma lista. Sem paginação.

```json
{ "ciclo_atual": "mensal",
  "resultados": [
    { "id": 1, "nome": "Essencial", "ordem": 1, "atual": false,
      "preco_mensal_centavos": 13000, "preco_anual_centavos": 130000,
      "limite_veiculos": 30, "limite_filiais": 1, "limite_usuarios": 3,
      "itens": ["Locação, vistoria e contas a receber", "Contrato digital, assinado pelo cliente no celular", "Sua marca e seu endereço de acesso"],
      "mudanca": "downgrade",
      "cabe": false,
      "excede": { "veiculos": { "usado": 86, "limite": 30 }, "usuarios": { "usado": 5, "limite": 3 },
                  "abertos": [
                    { "grupo": "despesas_aguardando_aprovacao", "quantidade": 1, "texto": "1 despesa aguardando aprovação" },
                    { "grupo": "despesas_a_pagar", "quantidade": 2, "texto": "2 despesas a pagar" } ],
                  "abertos_texto": "1 despesa aguardando aprovação e 2 despesas a pagar" } },
    { "id": 2, "nome": "Profissional", "ordem": 2, "atual": true, "...": "...", "mudanca": null, "cabe": true, "excede": {} },
    { "id": 3, "nome": "Completo", "ordem": 3, "atual": false,
      "preco_mensal_centavos": 89900, "preco_anual_centavos": 899000,
      "limite_veiculos": null, "limite_filiais": null, "limite_usuarios": null,
      "itens": ["Tudo do Profissional", "Veículos, filiais e usuários sem limite", "Implantação acompanhada por chamada", "Suporte prioritário"],
      "mudanca": "upgrade", "cabe": true, "excede": {} }
  ] }
```

- Só planos `ativo=true`, mais o plano atual mesmo se desativado (`PLT-05`: quem já assina continua).
- Preço mostrado é o de **tabela**; o atual mostra também `preco_contratado_centavos` (pode ser diferente, `PLT-05`). A comparação é no ciclo atual (`PLT-04`, CA-ASS-18); `preco_anual_centavos` vem para a tela mostrar o anual como informação.
- `itens`: os textos da `PLT-11` ("O que inclui"), do mesmo catálogo da `oferta`, separados em itens. Substituem a lista de códigos de `recursos` nesta rota; o código do módulo que o plano liga fica no backend (`Plano.recursos`, ADR 0024).
- `mudanca`: `upgrade` se o plano tem `ordem` maior, `downgrade` se menor, `null` no atual. `cabe` e `excede` usam a mesma contagem do `uso` (`PLT-03`, `PLT-04`): Moto Rápida não cabe no Essencial (86 de 30 veículos, 5 de 3 usuários; 1 filial cabe). O que fica aberto nos módulos que saem (`PLT-12`) entra em `excede.abertos`, no mesmo formato de `detalhes.abertos` da 422 abaixo (ADR 0024, CA-ASS-24); um plano com `abertos` tem `cabe: false`. No seed de 07 out, o Essencial da Moto Rápida traz 1 despesa aguardando aprovação (os pneus, R$ 1.200,00) e 2 a pagar (IPVA ROE2A88 e conta de luz); o seed não tem OS, venda nem comissão aberta (CA-ASS-15, T-223). Quando a atividade de hoje não é aceita no plano (`PLT-12`: quem só vende, no Essencial), `excede.atividade` = `{ "atual": "vende", "aceitas": ["aluga", "ambos"] }` e `cabe: false` (ADR 0024, item 10, CA-ASS-52).

## POST /api/assinatura/mudanca-plano/simular/

Administrador. Não grava nada (ADR 0005). Corpo: `{ "plano_id": 3, "ciclo": "mensal" }`.

200:
```json
{ "tipo": "upgrade", "vale_em": "2026-10-10",
  "preco_novo_centavos": 89900,
  "diferenca_centavos": 0,
  "fatura_diferenca": null,
  "proxima_fatura": { "vencimento": "2026-10-22", "valor_centavos": 89900, "descricao": "Plano Completo · 22 out a 21 nov" },
  "mensagem": "O plano Completo vale agora. A primeira fatura, em 22 out, fica em R$ 899,00." }
```

O plano novo entra pelo preço de tabela dele no ciclo da empresa, que vira o `preco_contratado_centavos` (`PLT-04`, `PLT-05`).

- **No teste com a 1ª fatura em aberto** (`em_teste`, FAT-0001 não paga): troca livre e sem cobrança. Upgrade e downgrade valem na hora (o downgrade também só se couber); a 1ª fatura passa ao valor do plano novo (a cobrança dela, se já emitida no parceiro, é refeita com o valor novo); o teste não reinicia nem muda de data. CA-ASS-13: Moto Rápida para o Completo em 10 out → `tipo: "upgrade"`, `vale_em` 10 out, `diferenca_centavos: 0`, FAT-0001 a 89900.
- **Upgrade com período pago** (`ativa`, ou `em_teste` com a 1ª fatura já paga): vale na hora e cobra a diferença proporcional (`PLT-04`): `(preço novo − preço contratado) × dias que faltam no período ÷ dias do período`, contando o dia da mudança, com o preço do ciclo da empresa, em `Decimal`, `ROUND_HALF_UP` uma vez no centavo (ADR 0009). O período é o da fatura paga que está correndo (no teste com a 1ª já paga, o da 1ª fatura; antes de ele começar, "dias que faltam" é o período inteiro). A diferença vai numa **fatura avulsa** (`tipo = diferenca_plano`) que vence em 3 dias, cobrada pela forma cadastrada (no cartão guardado, cobrada na hora). `fatura_diferenca`: `{ "valor_centavos": 50061, "vencimento": "2026-11-04", "descricao": "Mudança para o plano Completo · 01 a 21 nov" }`.
  - CA-ASS-14: período de 22 out a 21 nov (31 dias), Profissional para Completo em 01 nov → 73900 × 21 ÷ 31 = 50061,29 → **50061** (R$ 500,61), vence 04 nov; a fatura de 22 nov já vem com 89900.
  - No teste com a FAT-0001 paga em 18 out e o upgrade em 19 out: 73900 × 31 ÷ 31 = **73900**, "Mudança para o plano Completo · 22 out a 21 nov", vence em 22 out; a empresa continua `em_teste` até 21 out.
- **Downgrade com período pago**: só se o uso couber (limites, módulos e ramo, `PLT-03`, `PLT-12`); não cabe → 422 (abaixo). Cabe → `tipo: "downgrade"`, `vale_em` = vencimento da próxima fatura, `diferenca_centavos: 0`, `mensagem` "O plano Essencial vale a partir de 22 nov. Até lá, você continua no Profissional." Nada é cobrado nem devolvido (CA-ASS-16).
- **Ciclo** diferente do atual (mensal ↔ anual): 422 `{ "codigo": "mudanca_ciclo", "mensagem": "Para mudar entre mensal e anual, fale com o suporte." }` (`PLT-04`, CA-ASS-18). A equipe muda pela plataforma (ver "Mudança de ciclo e reativação pela equipe").
- Mesmo plano e ciclo: 422 `{ "codigo": "mesmo_plano", "mensagem": "Este já é o seu plano." }`.
- Plano inativo (que não é o atual): 404.

## POST /api/assinatura/mudanca-plano/

Administrador. Mesmo corpo do simular, mais `"confirmar_valor_centavos"` = `diferenca_centavos` do simular (se o valor mudou entre simular e confirmar, 409 `{ "codigo": "valor_mudou", "detalhes": { "diferenca_centavos": ... } }` e nada é gravado).

`"confirmar_preco_centavos"` = `preco_novo_centavos` do simular (T-525, planos, ADR 0047): o preço de tabela do plano novo pode mudar entre o simular e o confirmar, mesmo com a diferença 0 (teste e downgrade). Se mudou, o mesmo 409 `valor_mudou`, com `detalhes.preco_novo_centavos`, e a tela simula de novo. Opcional até o PR do frontend que passa a mandá-lo. No downgrade, esse preço fica em `Empresa.preco_proximo_centavos` e vale na virada, mesmo se a tabela mudar depois (`PLT-05`).

200: o corpo de `GET /api/assinatura/` já atualizado.

Erros:
- 422 `PLT-04` quando o uso não cabe nos limites. Só limites: `{ "codigo": "PLT-04", "mensagem": "Seu uso não cabe no plano Essencial. Desative veículos ou usuários antes de mudar.", "detalhes": { "veiculos": { "usado": 86, "limite": 30 }, "usuarios": { "usado": 5, "limite": 3 } } }`. A Moto Rápida do seed tem também despesas abertas, então a recusa dela (CA-ASS-15) traz os dois:
  ```json
  { "codigo": "PLT-04",
    "mensagem": "Seu uso não cabe no plano Essencial. Desative veículos ou usuários e resolva o que está aberto antes de mudar: 1 despesa aguardando aprovação e 2 despesas a pagar.",
    "detalhes": {
      "veiculos": { "usado": 86, "limite": 30 },
      "usuarios": { "usado": 5, "limite": 3 },
      "abertos": [
        { "grupo": "despesas_aguardando_aprovacao", "quantidade": 1, "texto": "1 despesa aguardando aprovação" },
        { "grupo": "despesas_a_pagar", "quantidade": 2, "texto": "2 despesas a pagar" } ],
      "abertos_texto": "1 despesa aguardando aprovação e 2 despesas a pagar" } }
  ```
  A filial (1 de 1) cabe e não vem. Os pneus são a despesa aguardando aprovação; o IPVA ROE2A88 e a conta de luz, as a pagar; o óleo, o aluguel e os rastreadores já estão pagos (CA-ASS-15, T-223).
- 422 `PLT-04` também quando um módulo que sai tem algo aberto (`PLT-12`, ADR 0024), com todos os impedimentos de uma vez, como a `FIL-06`.
  - **Fase 1** (decisão do dono de 25 out 2026, T-356 e T-377; T-400): a recusa confere só `despesas_aguardando_aprovacao` e `despesas_a_pagar`. Na fase 1, Manutenções, Vendas e Comissões não têm telas, então não há OS, venda nem comissão aberta para conferir. A recusa da fase 1 é a do exemplo da Moto Rápida acima (CA-ASS-15), sem OS.
  - **Fase 2:** os grupos `ordens_servico`, `vendas` e `comissoes` entram na conferência junto com os módulos deles. O exemplo abaixo, com OS, vale a partir daí (CA-ASS-24):
  ```json
  { "codigo": "PLT-04",
    "mensagem": "Seu uso não cabe no plano Essencial. Resolva o que está aberto antes de mudar: 1 despesa a pagar e 1 OS aberta.",
    "detalhes": {
      "abertos": [
        { "grupo": "despesas_a_pagar", "quantidade": 1, "texto": "1 despesa a pagar" },
        { "grupo": "ordens_servico", "quantidade": 1, "texto": "1 OS aberta" }
      ],
      "abertos_texto": "1 despesa a pagar e 1 OS aberta" } }
  ```
  (CA-ASS-24). Grupos, na ordem: `despesas_aguardando_aprovacao` ("1 despesa aguardando aprovação", "{n} despesas aguardando aprovação"), `despesas_a_pagar` ("1 despesa a pagar", "{n} despesas a pagar"); só a partir da fase 2: `ordens_servico` ("1 OS aberta", "{n} OS abertas": OS fora de `concluida` e `cancelada`), `vendas` ("1 venda aberta", "{n} vendas abertas", `VEN-10`), `comissoes` ("1 comissão a pagar", "{n} comissões a pagar": ainda não `paga` nem `estornada`, `FIN-09`). Só vêm os grupos com quantidade maior que zero e dos módulos que saem (de Profissional ou Completo para Essencial: `manutencao_despesas` e `vendas_comissoes`; entre Profissional e Completo nenhum módulo sai). `abertos_texto` junta os `texto` com ", " e " e " antes do último. Com limite e módulo ao mesmo tempo, `detalhes` traz os dois (`veiculos`, `usuarios`, `filiais` e `abertos`) e a mensagem é "Seu uso não cabe no plano Essencial. Desative veículos ou usuários e resolva o que está aberto antes de mudar: {abertos_texto}." Quem conta é `plataforma.services.pendencias_dos_modulos` (ADR 0024, item 7). O grupo `locacoes` nunca vem aqui: nenhum plano tira `locacoes_vistoria` (ele é da troca de ramo, `empresas.md`).
- 422 `PLT-04` quando a atividade de hoje não é aceita no plano novo (`PLT-12`, ADR 0024, item 10, CA-ASS-52): empresa que só vende indo para o Essencial.
  ```json
  { "codigo": "PLT-04",
    "mensagem": "O plano Essencial não inclui vendas. Para mudar, sua empresa precisa alugar.",
    "detalhes": { "atividade": { "atual": "vende", "aceitas": ["aluga", "ambos"] } } }
  ```
  Com outros impedimentos ao mesmo tempo, `detalhes` traz todos (`atividade`, limites e `abertos`) e a mensagem é esta, porque o ramo se resolve primeiro: mudar para "aluga e vende" (`PUT /api/ramo/`) não tira módulo nenhum. A mesma conferência vale na virada de um downgrade agendado (`gerar_faturas`, "deixou de caber").
- 409 `{ "codigo": "transicao_empresa", "mensagem": "Pague a fatura em atraso antes de mudar de plano." }` em `inadimplente` e `suspensa` (`PLT-04`, CA-ASS-17).
- 409 `{ "codigo": "transicao_empresa", "mensagem": "Desfaça o cancelamento antes de mudar de plano." }` com cancelamento marcado (`cancelamento.md`); vale também para `DELETE mudanca-plano/`.
- 409 `{ "codigo": "transicao_empresa", "mensagem": "Já existe uma mudança agendada para 22 nov. Desfaça antes de escolher outra." }` com `plano_proximo` preenchido e outro downgrade pedido. Um upgrade com downgrade agendado desfaz o agendamento e segue como upgrade.
- 422 `mudanca_ciclo`, `mesmo_plano` como no simular.

Serviço único `plataforma.services.mudar_plano(empresa, plano, ciclo, por, motivo=None)`, o mesmo da ação `mudar-plano` do painel da plataforma (`plataforma.md`, "Ações sobre a empresa"). Trava a `Empresa` e o `UsoEmpresa` (`SELECT ... FOR UPDATE`) para a conta do uso e a mudança serem da mesma foto. Downgrade grava `plano_proximo`; a tarefa `gerar_faturas` confere se ainda cabe e gera a fatura, e o plano muda no dia do vencimento (ver "Downgrade agendado: conferência e virada"). Auditoria `empresa.mudar_plano` no `public` (categoria cobrança) e na auditoria da empresa (categoria configurações), com plano antigo, novo, ciclo e a diferença. Teste com o código: `test_plt_04_upgrade_em_teste`, `test_plt_04_upgrade_proporcional`, `test_plt_04_upgrade_no_teste_com_primeira_paga`, `test_plt_04_downgrade_nao_cabe` (com os `abertos` do seed, CA-ASS-15), `test_plt_04_downgrade_agendado_e_desfeito`, `test_plt_04_downgrade_agendado_deixa_de_caber` (CA-ASS-40), `test_plt_04_downgrade_cabia_na_geracao` (CA-ASS-41), `test_plt_12_downgrade_so_vende` (CA-ASS-52).

## DELETE /api/assinatura/mudanca-plano/

Administrador. Desfaz o downgrade agendado (`plano_proximo` → nulo) até a véspera de `vale_em` (`PLT-04`). 200 com o corpo de `GET /api/assinatura/`; a próxima fatura volta ao valor de antes (CA-ASS-16: desfeito em 10 nov, a de 22 nov volta a 89900). Desfeito depois de a fatura do período seguinte ter sido gerada pelo plano menor (entre 17 e 21 nov no exemplo), a fatura `aberta` volta ao valor do plano atual e a cobrança dela no parceiro é refeita, como na troca no teste. Sem downgrade agendado, ou com a mudança de ciclo feita pela equipe (só a equipe desfaz): 404. Auditoria `empresa.desfazer_mudanca_plano` nos dois lugares.

### Downgrade agendado: conferência e virada (`PLT-04`, CA-ASS-40 e 41)

Decisão do dono em 14 out 2026 (T-211, opção A).

- **Conferência na geração da fatura.** Quando `gerar_faturas` vai criar a fatura do período seguinte (5 dias antes do vencimento, `PLT-02`) e há downgrade agendado em `plano_proximo`, ela confere o uso de novo, com a mesma conta da 422 `PLT-04` (limites do `UsoEmpresa`, `pendencias_dos_modulos` no schema da empresa e a atividade aceita no plano novo, ADR 0024, item 10: a empresa que passou a só vender depois de agendar o Essencial também não desce), com a `Empresa` e o `UsoEmpresa` travados.
- **Não cabe** (CA-ASS-40): o downgrade não acontece. Limpa `plano_proximo` (a tela deixa de dizer "O plano Profissional vale a partir de 22 nov", e `acoes.desfazer_mudanca_plano` volta a `false`), gera a fatura pelo plano atual e pelo `preco_contratado_centavos` (R$ 899,00 no exemplo), e manda e-mail ao administrador e ao `email_cobranca` com o motivo, o mesmo `detalhes` da 422 (`excede`, `abertos`, `abertos_texto`: "11 de 10 usuários"). Auditoria `empresa.mudar_plano_recusado` no `public` e na empresa (ator `sistema`, regra `PLT-04`), com o plano agendado e o `detalhes`.
- **Cabe** (CA-ASS-41): a fatura sai pelo plano menor (R$ 160,00), com a descrição dele ("Plano Profissional · 22 nov a 21 dez"), e `plano_proximo` continua até o vencimento. Até lá, `Empresa.plano` ainda é o atual, então `exigir_limite` e os módulos seguem o plano atual (os 6 convites de 19 nov entram). O que entrar nesses 5 dias não desfaz a mudança.
- **Virada no dia do vencimento**: `plataforma.virar_estados` (00:05) chama `plataforma.services.aplicar_mudanca_agendada(empresa)` nas empresas com `plano_proximo` cujo `vale_em` é hoje e cuja fatura do período já foi gerada: grava `plano`, `ciclo` (com `ciclo_proximo`) e `preco_contratado_centavos` com o preço de tabela do plano novo, limpa `plano_proximo` e `ciclo_proximo`, e recalcula o `uso`. Não confere de novo: com 11 de 10 usuários, ninguém sai e novos convites ficam bloqueados até sobrar vaga (`PLT-03`); o que ficou aberto num módulo que sai fica guardado (`PLT-12`). Auditoria `empresa.mudar_plano` (ator `sistema`) nos dois lugares. A mudança de ciclo pela equipe vira pelo mesmo serviço.
- Não passam pela conferência: a troca no teste com a 1ª fatura aberta (vale na hora) e a mudança só de ciclo pela equipe, que não tem limite a conferir.

---

## PUT /api/assinatura/forma-pagamento/

Administrador (`PLT-13`). Corpo: `{ "forma": "cartao" | "pix_automatico" | "boleto" }`. Os dados do cartão **nunca** passam pelo Giro (ADR 0023); não há campo de cartão neste corpo.

200:
```json
{ "forma_pagamento": { "forma": "pix_automatico", "situacao": { "codigo": "aguardando_autorizacao", "...": "..." }, "cartao": null, "prazo": null },
  "proximo_passo": { "tipo": "autorizar_pix", "pix_copia_e_cola": "000201...", "expira_em": "2026-10-08T15:00:00Z" } }
```

`proximo_passo` por forma:

| Forma | O que o backend faz | `proximo_passo` |
| --- | --- | --- |
| `boleto` | grava a forma. O boleto (com Pix) de cada fatura é criado no parceiro 5 dias antes do vencimento e vai por e-mail nesse dia (`PLT-02`). | `null` |
| `pix_automatico` | cria a autorização recorrente na conta principal (`criar_autorizacao_recorrente`, frequência do ciclo, valor = `preco_contratado_centavos`). A forma fica `aguardando_autorizacao` até o webhook confirmar. | `{ "tipo": "autorizar_pix", "pix_copia_e_cola", "expira_em" }`; o frontend desenha o QR a partir do copia e cola (como na T-029). |
| `cartao` | grava a forma. O cartão é digitado **na página do parceiro** ao pagar a 1ª fatura (o link vai no lembrete do D-3 e no "Pagar"); o parceiro guarda o cartão, e as faturas seguintes são cobradas nele no dia do vencimento, sem passar pela tela (`PLT-13`). Se há fatura `aberta` com cobrança já emitida ou `atrasada` agora, devolve a página dela. | `{ "tipo": "pagina_parceiro", "url": "https://...", "fatura": "FAT-0001" }` ou `null` (a 1ª fatura ainda sem cobrança emitida) |

- **A forma não muda o estado da empresa** (`PLT-13`, tabela de estados): `em_teste` continua `em_teste`, `suspensa` continua `suspensa` até pagar. CA-ASS-02.
- **A troca vale para a próxima cobrança e para a fatura em aberto** (`PLT-13`, CA-ASS-26). Trocar de forma cancela a anterior no parceiro: autorização do Pix automático cancelada (`cancelar_autorizacao`) e token do cartão esquecido. Fatura `aberta` ou `atrasada` com cobrança já emitida em outra forma: a cobrança antiga é cancelada no parceiro e a nova sai pela forma nova (na emissão, ou no "Pagar"). Se o parceiro disser que a antiga já foi paga, nada é cancelado e a baixa segue pelo webhook.
- Parceiro fora do ar: 503 `{ "codigo": "parceiro_indisponivel", "mensagem": "Não conseguimos falar com o parceiro de pagamento. Tente de novo em alguns minutos." }` (o mesmo da T-029), nada gravado. Parceiro recusou: 422 `parceiro_recusou` com o motivo.
- Auditoria `assinatura.forma_pagamento` (forma antiga e nova; nunca token nem dado do cartão), nos dois lugares.

---

## GET /api/assinatura/faturas/

Administrador. Lista da tabela "Faturas" (`PLT-14`), da mais nova para a mais antiga, 25 por página. `?status=aberta|paga|atrasada|cancelada`.

```json
{ "resultados": [
    { "tipo": "fatura", "codigo": "FAT-0001", "vencimento": "2026-10-22",
      "descricao": "Plano Profissional · 22 out a 21 nov", "periodo": { "inicio": "2026-10-22", "fim": "2026-11-21" },
      "valor_centavos": 16000, "status": "aberta", "forma": null, "pago_em": null,
      "situacao": { "codigo": "sem_forma", "rotulo": "Sem forma de pagamento", "tom": "alerta" },
      "acoes": { "pagar": false, "recibo": false, "nota_fiscal": false } },
    { "tipo": "teste", "codigo": null, "vencimento": "2026-10-07",
      "descricao": "Teste grátis de 14 dias", "periodo": { "inicio": "2026-10-07", "fim": "2026-10-21" },
      "valor_centavos": 0, "status": null, "forma": null, "pago_em": null,
      "situacao": { "codigo": "teste_ativo", "rotulo": "Ativo", "tom": "info" },
      "acoes": { "pagar": false, "recibo": false, "nota_fiscal": false } }
  ],
  "proximo": null, "anterior": null }
```

- A linha do teste não é uma `FaturaAssinatura`: a API a acrescenta no fim da lista (última página) com os dados do teste, `tipo: "teste"`. Depois do teste, `situacao` `teste_concluido` "Concluído", `neutro`. Empresa que não passou por teste não tem a linha.
- A 1ª fatura existe desde a criação da empresa (`criar_empresa`, `aberta`, vencimento `teste_fim + 1`, valor do plano, `PLT-01`, `PLT-14`), e `faturas_recentes` do painel da plataforma lê as mesmas faturas. Estender o teste (`plataforma.md`) move o vencimento e o período dela, e o dia de vencimento das seguintes.
- `situacao`, na ordem:

  | `codigo` | Quando | `rotulo` | `tom` |
  | --- | --- | --- | --- |
  | `paga` | `paga` | "Paga em 22 out" | `sucesso` |
  | `cancelada` | `cancelada` | "Cancelada" | `neutro` |
  | `cartao_recusado` | aberta ou atrasada com a última tentativa no cartão recusada | 1ª recusa: "Cartão recusado · nova tentativa amanhã"; 2ª: "Cartão recusado · pague por Pix ou boleto" | `perigo` |
  | `atrasada` | `atrasada` | "12 dias atrasada" | `perigo` |
  | `sem_forma` | aberta e a empresa sem forma | "Sem forma de pagamento" | `alerta` |
  | `aguardando` | aberta com forma | "Vence em 22 out" (ou "Vence hoje") | `info` |

- `descricao` (`PLT-14`): "Plano Profissional · 22 out a 21 nov" (mensal), "Plano Profissional anual · out 2026 a out 2027" (anual), "Mudança para o plano Completo · 01 a 21 nov" (diferença do upgrade). Mês com o mesmo dia, como "22 out a 21 nov"; meses diferentes dentro do texto não levam o ano, salvo no anual.
- `acoes.pagar`: `aberta` ou `atrasada` e o estado permite (tabela do início). Sem forma cadastrada, `pagar` vem `false` na `aberta` que ainda não venceu e `true` na `atrasada` e em qualquer fatura da `suspensa` (o corpo de `pagar/` escolhe o meio). `acoes.recibo`: `paga`. `acoes.nota_fiscal`: `paga` com a nota `emitida` (`PLT-15`).
- `forma`: o meio pelo qual foi paga (`cartao`, `pix`, `boleto`); `null` em aberto.

## GET /api/assinatura/faturas/{codigo}/

Administrador. Uma linha do formato acima, mais:
- `cobranca`: `{ "forma": "boleto", "linha_digitavel": "...", "url_boleto": "https://...", "pix_copia_e_cola": "...", "url_pagina": null, "vencimento": "2026-10-22" }` quando há cobrança emitida no parceiro; senão `null`.
- `recibo_url`: comprovante do parceiro quando `paga`; senão `null`. É link do parceiro com validade dele; o Giro não gera PDF de recibo no MVP.
- `nota_fiscal` (`PLT-15`): `{ "situacao": "emitida" | "processando" | "erro", "numero": "2026/118", "url": "https://..." }` quando a emissão foi pedida ao parceiro; `null` antes disso e enquanto a emissão estiver desligada (ver "Nota fiscal da assinatura"). `erro` não mostra o motivo do parceiro ao administrador ("A nota está com a equipe Giro."); a equipe vê pelo Django Admin.

`codigo` de outra empresa: 404.

## POST /api/assinatura/faturas/{codigo}/pagar/

Administrador. Para pagar agora uma fatura `aberta` ou `atrasada` (o botão aparece com `acoes.pagar`). Corpo opcional: `{ "meio": "cartao" | "pix" | "boleto" }`.

- Sem `meio`, usa a forma cadastrada: `cartao` → página do parceiro; `pix_automatico` → Pix avulso da fatura (a autorização recorrente só cobra no vencimento), salvo a fatura já emitida em boleto por falta da autorização, que devolve o boleto vivo com o Pix dele ("Emissão no parceiro", T-298); `boleto` → boleto com Pix.
- Com `meio`, paga por outro meio **sem trocar a forma cadastrada**: é o caminho da `PLT-02` depois da 2ª recusa do cartão (CA-ASS-12) e o da `suspensa` sem forma (CA-ASS-27). Para mudar a forma das próximas, `PUT forma-pagamento/`.

200: o `cobranca` do detalhe, já emitido. Para `cartao`, `url_pagina` é a página do parceiro onde o cartão é digitado (e fica guardado para as próximas, ADR 0023). Se já existe cobrança válida no parceiro no mesmo meio, devolve a mesma; não cria duas (como a T-029 faz nas contas a receber). Em outro meio, cancela a antiga no parceiro antes de criar a nova (uma cobrança viva por fatura).

Erros: 409 `{ "codigo": "fatura_nao_pagavel", "mensagem": "Esta fatura já foi paga ou cancelada." }`; 422 `{ "codigo": "sem_forma_pagamento", "mensagem": "Escolha a forma de pagamento antes." }` (sem forma e sem `meio`); 503 `parceiro_indisponivel`; 422 `parceiro_recusou`.

**Copiar link de pagamento** (T-411, `copiar-link.md`). O administrador pode mandar a 2ª via a quem paga (o financeiro ou o contador da locadora). Nenhuma rota nova: o pop-up "Pagar" mostra cada campo do `cobranca` desta resposta (ou do detalhe, quando já há cobrança) com um botão "Copiar": `pix_copia_e_cola`, `linha_digitavel`, `url_boleto` e `url_pagina`. Campo `null` não ganha botão. O botão "Copiar link de pagamento" da linha aparece por `acoes.pagar`: a tela lê o detalhe e, com `cobranca` `null`, chama esta rota, que emite a cobrança (ou devolve a que já existe).
- No cartão, o pop-up avisa, junto do `url_pagina`: "Quem abrir este link digita o cartão, e ele fica guardado para as próximas faturas." (ADR 0023: o cartão digitado na página do parceiro passa a ser a forma da empresa.)
- Copiar não gera evento: a cobrança já é auditada quando é emitida.
- **Suporte** (`AUD-09`, M-01 da revisão de segurança da T-411): com o token de suporte, o `cobranca` do detalhe vem sempre com `url_boleto` e `url_pagina` `null`, de qualquer empresa. Na empresa MEI o pagador é a pessoa, e o boleto mostra o CPF completo; anular sempre é mais simples que olhar o tipo da empresa, e o suporte não tem por que abrir o boleto. `linha_digitavel` e `pix_copia_e_cola` continuam. Teste: `test_aud_09_suporte_nao_recebe_link_da_fatura`.
- **Cartão guardado que muda** (B-01 da mesma revisão): quando o pagamento pela página do parceiro troca o cartão guardado da empresa (`_guardar_cartao`, ADR 0023) por outro, os administradores recebem um e-mail com o remetente Giro, com o texto fixado pelo produto em 05 nov 2026 (`PLT-13`):
  - assunto: "O cartão da assinatura mudou";
  - texto: "O cartão das próximas faturas da empresa Moto Rápida mudou para Visa final 4242, no nome de Carla Mendes, no pagamento da FAT-0002 em 22/11/2026. Se ninguém da empresa fez essa troca, troque a forma de pagamento em Assinatura: {endereço da página `Admin-Assinatura`}." (bandeira com o nome de sempre do parceiro, data no fuso de `America/Sao_Paulo`; sem o nome do titular, quando o parceiro não o devolve, a frase sai sem "no nome de …").
  O primeiro cartão guardado não avisa (foi a própria escolha da forma). O evento `assinatura.cartao_guardado` passa a levar a bandeira, o final e o nome do titular que o parceiro devolve, e aparece no histórico da assinatura. Mudança de texto passa pelo produto. Teste: `test_plt_13_cartao_novo_avisa_o_administrador`.

A baixa **nunca** vem desta rota: vem do webhook (`financeiro.md`, "Webhooks", "O mesmo fluxo vale para a `FaturaAssinatura`"), que consulta a cobrança no parceiro antes de baixar. Fatura paga → `paga`, `pago_em`, `forma`, e daí não se edita (`PLT-14`). Efeito no estado da empresa (tabela de estados):
- `em_teste`, 1ª fatura paga antes do fim do teste: continua `em_teste`; vira `ativa` no dia seguinte ao fim do teste (tarefa `virar_estados`, abaixo). Nenhuma mensagem da régua sai depois do pagamento (CA-ASS-03).
- `em_teste` no dia do vencimento, `inadimplente` ou `suspensa`, sem outra fatura atrasada: `ativa` na hora (CA-ASS-04 a 06, CA-ASS-27).
- Auditoria `fatura_assinatura.pagar` (ator `sistema`, regra `PLT-14`), e o pedido da NFS-e (abaixo).

---

## PATCH /api/assinatura/dados-fiscais/

Administrador (`PLT-15`). Corpo (parcial):
```json
{ "razao_social": "Moto Rápida Locações Ltda",
  "endereco": { "cep": "60115170", "logradouro": "Av. Dom Luís", "numero": "500", "complemento": "Sala 3", "bairro": "Meireles", "cidade": "Fortaleza", "uf": "CE" },
  "email_cobranca": "financeiro@motorapida.com.br" }
```

200: `{ "dados_fiscais": { "razao_social", "cnpj", "endereco", "email_cobranca" } }`.

- `email_cobranca` (`Empresa.email_cobranca`) nasce igual ao e-mail do administrador da compra (`responsavel_email`). Recebe as faturas, o boleto, a régua da assinatura (`PLT-02`, `AUT-13`), o comprovante e a NFS-e. A troca vale a partir da próxima mensagem (CA-ASS-29).
- `razao_social`: até 150 caracteres. É a mesma `Empresa.razao_social` do painel da plataforma e do bloco "Dados da empresa" da `Admin-Marca`: uma só origem, no `public`.
- `endereco`: o endereço da nota (`Empresa.endereco_*`), no formato do endereço da filial (`filiais.md`): CEP com 8 dígitos, UF da lista; `complemento` opcional, o resto obrigatório quando o bloco vem. Quando o bloco vem, vem inteiro; `endereco: null` é recusado (400 `validacao`), para a nota não voltar a esperar. Editar aqui não muda nenhuma filial (CA-ASS-48).
- Mudar a razão social ou o endereço atualiza o pagador na conta principal (`criar_ou_atualizar_pagador`) antes da próxima cobrança e vale para as próximas notas. Fatura com o tomador já gravado não muda (`PLT-14`, "Tomador da fatura"); a que ainda não tem tomador (aberta, atrasada, ou paga com a nota pendente) sai com os dados novos (CA-ASS-59: a FAT-0002 de 22 nov sai com a Dom Luís).
- **CNPJ não muda por aqui**: o campo não é aceito (400 `{ "codigo": "validacao", "campos": { "cnpj": "O CNPJ não muda por aqui. Fale com o suporte." } }`). Trocar o CNPJ é trocar quem contrata, e fica com a equipe Giro (`PLT-15`).
- Auditoria `empresa.dados_fiscais` nos dois lugares. No schema da empresa, com antes e depois completos. No `public`, a razão social, o endereço e o e-mail de cobrança vão como `{ "alterado": true }`, sem o valor (`AUD-08`, achado M-03 da T-230; `auditoria.md`, "Dados da empresa no `public`"). O mesmo vale para o evento da cópia do endereço da matriz, abaixo.

**De onde vem o endereço** (`PLT-15`, decisão do dono em 14 out 2026, T-211, opção B; CA-ASS-47 e 48):

- A compra (`Compra-Checkout`) não pede endereço, e a empresa nasce com `endereco_*` nulos. Antes do passo 6, os dados fiscais mostram o endereço vazio.
- **Cópia única da matriz.** `filiais.services.criar_filial`, quando a filial nasce matriz, chama na mesma transação `plataforma.services.copiar_endereco_da_matriz(endereco)` (interface de `plataforma` para `filiais`, como `registrar_passo_implantacao`). O serviço trava a `Empresa` no `public` e só grava se ela ainda não tem endereço (`endereco_cep` nulo); senão, não faz nada. Na prática, copia uma vez, da primeira filial, seja ela criada pelo assistente (`Onboarding-Filial`), pela tela de Filiais ou pela importação. Auditoria `empresa.dados_fiscais` nos dois lugares (ator `sistema`, regra `PLT-15`, com a filial de origem): o endereço completo só no schema da empresa; no `public`, `{ "alterado": true }` (T-236; antes, só no `public`, com o valor).
- **Sem ligação depois.** `editar_filial`, `tornar_matriz` e a criação de outra matriz não mudam o endereço da nota; o `PATCH` acima não muda filial nenhuma. `filiais` não lê o endereço da empresa.
- **Nota que esperava.** Quando a empresa passa a ter endereço (pela cópia ou pelo `PATCH`), `transaction.on_commit` agenda `plataforma.pedir_notas_pendentes(empresa_id)`, que pede as notas das faturas pagas marcadas "nota pendente" (só com `GIRO_NFSE_ASSINATURA_ATIVA=true`; desligada, nada é pedido, e o critério só confere o endereço).
- **Seed Moto Rápida.** A `Empresa` nasce com o endereço da Filial Centro (Av. Bezerra de Menezes, 1200, São Gerardo, Fortaleza, CE, CEP 60325-000), pelo mesmo serviço quando o seed cria a matriz. Testes `test_plt_15_endereco_nasce_da_matriz` (CA-ASS-47) e `test_plt_15_endereco_da_nota_e_da_filial_separados` (CA-ASS-48).

---

## Faturas, cobrança e régua (sem rota; para o backend)

O que precisa existir no `public` para a tela mostrar dados reais. As faturas de todas as empresas, do lado da equipe Giro, ficam no Django Admin até a `Plat-Cobranca` (fase 2; `plataforma.md`, "Faturas de todas as empresas", `PLT-14`).

- **Conta principal** do Giro no parceiro (ADR 0007): `ContaPagamentoRef` sem subconta, chave do ambiente (`GIRO_ASAAS_CHAVE_API`), como a T-029 já deixou preparado (CA-029-18). O webhook da conta principal tem token próprio, guardado só como hash em configuração (`GIRO_WEBHOOK_PRINCIPAL_TOKEN_HASH`), e a view do webhook procura primeiro a `ContaPagamento` e, se o token for o da conta principal, trata como fatura da assinatura no `public`.
- **Pagador**: cada empresa vira um cliente na conta principal (`cliente_externo_id` em `FormaPagamentoAssinatura`), com razão social, CNPJ, endereço e `email_cobranca`, criado na primeira cobrança, com as notificações do parceiro desligadas (as mensagens são do Giro).
- **Dia de vencimento** (`PLT-01`): `Empresa.dia_vencimento` (1 a 31) nasce com o dia de `teste_fim + 1` e muda só quando a empresa volta da pausa ou é reativada pela equipe depois de acabar o período pago (o dia da volta, `PLT-06`) ou quando a equipe estende o teste. Em mês sem esse dia, vence no último dia do mês, e no mês seguinte volta ao `dia_vencimento` (CA-ASS-08: 31 jan, 28 fev, 31 mar). Cada fatura paga do vencimento até a véspera do vencimento seguinte; anual, do vencimento até a véspera do mesmo dia no ano seguinte, com 10 mensalidades (CA-ASS-09). `competencia` = mês do início do período. Função pura `plataforma.calendario.proximo_periodo(dia_vencimento, ciclo, inicio)`, com teste dos casos da `PLT-01`.
- **Geração das faturas** (tarefa diária `plataforma.gerar_faturas`, 06:00): 5 dias antes do vencimento seguinte, cria a fatura do período seguinte com o `preco_contratado_centavos`, pelo plano e pelo preço do que estiver agendado em `plano_proximo` (downgrade, ou ciclo pela equipe), depois da conferência do downgrade ("Downgrade agendado: conferência e virada"); a troca do plano em si é no dia do vencimento. Única por `(empresa, competencia)` para `tipo = mensalidade`. Não gera para `pausada` nem `cancelada`, nem o período que começa depois de `acesso_ate` (cancelamento marcado) ou em `pausa_inicio` e depois (pausa agendada); emite também as faturas `aberta` sem cobrança com vencimento em até 5 dias, como as que nascem do desfazer (`cancelamento.md`).
- **Emissão no parceiro** (`PLT-02`, `PLT-13`), na mesma tarefa (`emitir_cobranca_da_fatura`): as faturas `aberta` sem cobrança que vencem em até 5 dias (a do período, a 1ª e a diferença do upgrade) saem pela forma como ela está **no dia da emissão**:

  | Forma no dia da emissão | O que sai | `cobranca_tipo` |
  | --- | --- | --- |
  | `boleto` | o boleto com Pix (`criar_cobranca`, tipo `boleto`) e o e-mail nesse dia (CA-ASS-10) | `boleto` |
  | `pix_automatico`, autorização `ativa` | a cobrança pela autorização (`cobrar_com_autorizacao`; o parceiro pede de 2 a 10 dias úteis antes, ver T-029) | `pix_auto` |
  | `pix_automatico`, autorização ainda não ativa (`aguardando_autorizacao`) | como no `boleto`: o boleto com Pix e o e-mail nesse dia, com a linha "Seu Pix automático ainda não foi autorizado. Esta fatura vai por boleto com Pix." (CA-ASS-63) | `boleto` |
  | `cartao` sem cartão guardado | a cobrança com a página do parceiro, cujo link vai no D-3 e no "Pagar" (CA-ASS-11) | `cartao_link` |
  | `cartao` com cartão guardado | nada na emissão: cobrado no dia do vencimento pelo token, às 06:00 (`cobrar_cartao_salvo`, só por `integracoes.pagamentos.cobrar_cartao_guardado`) | `cartao` |
  | sem forma | nada; a empresa paga pelo "Pagar" com `meio` (CA-ASS-27) | (vazio) |

  **A fatura emitida em boleto por falta da autorização fica no boleto até o fim** (`PLT-13`, T-296). A forma continua `pix_automatico` / `aguardando_autorizacao` (o `GET` não muda), e o e-mail vai para o `email_cobranca` e os administradores, como o do boleto. Quando a autorização fica ativa depois (aviso abaixo), a forma vira `ativa`, mas isso não é troca de forma: o boleto já emitido não é cancelado, nem ganha cobrança pela autorização, no vencimento ou depois; a fatura seguinte é que sai pela autorização. Moto Rápida: FAT-0001 em boleto em 17 out; autorizada em 20 out; FAT-0002 pela autorização em 17 nov. No detalhe da fatura, `cobranca.forma` é `boleto`. No "Pagar" sem `meio`, a fatura com o boleto vivo devolve esse boleto, que já traz o `pix_copia_e_cola`. Não sai Pix avulso por cima, para não cancelar o boleto que foi por e-mail. Com `meio`, vale o de sempre (`cartao` cancela o boleto e abre a página do parceiro). A troca de forma pelo administrador segue a regra de troca abaixo, como em qualquer fatura em aberto.
- **Aviso da autorização do Pix automático** (`PLT-13`, S-14): o parceiro avisa a mudança da autorização pelo mesmo webhook da conta principal, sem cobrança (`EventoWebhook.autorizacao_id` preenchido, `cobranca_id` vazio). O processamento não confia no corpo: acha a `FormaPagamentoAssinatura` pelo `autorizacao_externa_id` (travada) e consulta a autorização no parceiro (`consultar_autorizacao`). `ativa`: a forma `pix_automatico` sai de `aguardando_autorizacao` para `ativa` pelo serviço de estados (auditoria `assinatura.forma_ativa`, ator `sistema`), e a situação da forma passa a "Pix automático autorizado". `recusada`, `expirada` ou `cancelada`: a forma não muda e o resultado fica no `WebhookRecebido` para a equipe (`autorizacao_recusada` e os demais). Autorização que não é a da forma atual (forma já trocada, ou outra conta): `autorizacao_desconhecida`, nada muda. Aviso repetido: `ja_autorizada`. Status que o Giro não conhece: `status_desconhecido`, nada muda.
- **Cartão recusado** (`PLT-02`, U8): a tarefa grava `cartao_recusado_em` e soma `tentativas_cartao`; com 1 tentativa, cobra de novo uma vez no dia seguinte; com 2, não há outra tentativa automática, e a régua segue (CA-ASS-12). A empresa paga por outro meio com `pagar/` e `meio`. O teto de 2 fica numa constante com o código da regra, com teste `test_plt_02_cartao_uma_tentativa_a_mais`.
- **Régua `AUT-13`** às 09:00, pela `PLT-02`: D-3 lembrete por e-mail; D0 e-mail + WhatsApp; D+3 e-mail + WhatsApp; D+7 aviso de suspensão (e-mail e tarefa de ligação para a equipe, a tela é fase 2); D+15 suspensão. Os e-mails vão para o `email_cobranca` e para os administradores ativos da empresa; o WhatsApp, para o `responsavel_telefone`. Fatura paga, cancelada, ou empresa `cancelada`: a régua para (`PLT-06`).
- **Transições da empresa** (tarefa `plataforma.virar_estados`, 00:05, e o webhook), pelo serviço de estados, com auditoria no `public` e na empresa, e a `faixa_aviso` já existente passando a ter dados reais:

  | De | Quando | Para |
  | --- | --- | --- |
  | `em_teste` | dia seguinte ao fim do teste, com a 1ª fatura paga | `ativa` |
  | `em_teste` | 1ª fatura paga a partir do dia seguinte ao fim do teste | `ativa` na hora |
  | `em_teste` | dia seguinte ao fim do teste, sem forma de pagamento | `suspensa` (CA-ASS-06) |
  | `em_teste` | dia seguinte ao vencimento da 1ª fatura (D+1), com forma e sem pagamento | `inadimplente` (CA-ASS-05, CA-ASS-11) |
  | `ativa` | D+1 de uma fatura sem pagamento | `inadimplente` |
  | `inadimplente` | D+15 | `suspensa` |
  | `inadimplente`, `suspensa` | fatura paga, sem outra atrasada | `ativa` na hora |

  Com a FAT-0001 vencendo em 22 out: com forma e sem pagamento, `inadimplente` em 23 out e `suspensa` em 06 nov; sem forma, `suspensa` já em 22 out (CA-ASS-05, CA-ASS-06). A `suspensa` sem forma que paga depois volta a `ativa`, e a próxima fatura continua no `dia_vencimento` (22 nov).
- **Faturas e cancelamento ou pausa** (`PLT-06`, `cancelamento.md`): o cancelamento e a pausa cancelam a fatura do período seguinte já gerada e não paga (a 1ª, no teste), que nasce de novo no desfazer; na `cancelada`, a régua para inteira. As transições de cancelar, pausar e voltar entram em `virar_estados` antes das da tabela acima. Volta da pausa: `ativa` com uma fatura nova vencendo no dia da volta, e `dia_vencimento` passa a esse dia (CA-ASS-35, CA-ASS-36).

### Nota fiscal da assinatura (`PLT-15`)

- Depois da baixa de cada fatura, a tarefa `plataforma.emitir_nota_fatura` (Celery, depois do commit) grava o tomador da fatura (`gravar_tomador`, abaixo, se ainda não estiver gravado) e pede a NFS-e ao parceiro pela conta principal (Asaas), com o tomador **da fatura** (`tomador_razao_social`, `tomador_cnpj`, `tomador_endereco`; nunca lido da `Empresa` depois de gravado), o e-mail de cobrança (o da `Empresa`; na empresa apagada, o da fatura, `cancelamento.md`) e o serviço do Giro (código do serviço, alíquota e cadastro municipal na configuração, `GIRO_NFSE_*`, nunca no código). O retorno vem por webhook da conta principal (ou consulta, se o parceiro não avisar), e a nota vai por e-mail para o `email_cobranca` com o link do PDF. Situações: `processando`, `emitida` (número e link), `erro` (fica para a equipe no Django Admin, que pede de novo).
- **Ligada só com `GIRO_NFSE_ASSINATURA_ATIVA=true`.** Enquanto o cadastro municipal do Giro não estiver pronto (a validar com o contador), a configuração fica desligada: nada é pedido, `nota_fiscal` vem `null` e o bloco só guarda e mostra os dados (CA-ASS-29 em `xfail`). A tarefa de código é a T-197, `[bloqueada]`.
- Sem endereço na empresa (antes do passo 6), a nota não é pedida e a fatura fica marcada para a equipe (Django Admin, filtro "nota pendente"); quando o endereço passa a existir (cópia da matriz ou dados fiscais), `pedir_notas_pendentes` pede as notas das faturas pagas (ver "De onde vem o endereço").
- A interface de pagamentos (ADR 0007) ganha `emitir_nota_servico(conta, pedido)` e `situacao_nota(conta, id_externo)`; o fake de pagamentos devolve `emitida` com número fixo, para os testes.
- Fatura paga que for estornada no parceiro: o cancelamento da nota fica com a equipe (fase 2, `Plat-Cobranca`).

### Tomador da fatura (`PLT-14`, T-236)

A fatura guarda para quem a nota saiu, como foi, e esse dado não muda depois: mudar os dados fiscais não muda fatura já emitida, e o apagamento da empresa (`AUD-08`) não depende da linha da `Empresa` para manter o registro fiscal (decisão do dono de 15 out 2026, T-235; achado M-01 da T-230; CA-ASS-59).

- **Campos** (`FaturaAssinatura`, `modelo-de-dados.md`): `tomador_razao_social` (texto 150), `tomador_cnpj` (texto 14, só dígitos), `tomador_endereco` (JSON no formato do endereço da filial: `cep`, `logradouro`, `numero`, `complemento`, `bairro`, `cidade`, `uf`; `null` quando a empresa ainda não tinha endereço), `tomador_gravado_em` (momento). Todos nulos até a gravação.
- **Serviço único:** `plataforma.services.gravar_tomador(fatura)`, com a fatura travada (`SELECT ... FOR UPDATE`). Se `tomador_gravado_em` já está preenchido, não faz nada. Senão, copia `razao_social`, `cnpj` e `endereco_*` da `Empresa` naquele momento e grava `tomador_gravado_em`. Nenhum outro código escreve nos `tomador_*`; o Django Admin mostra os campos só para leitura.
- **Quando grava** (a primeira que acontecer):
  1. ao pedir a nota (`emitir_nota_fatura` e `pedir_notas_pendentes`), logo antes do pedido ao parceiro: o tomador é o que foi na nota;
  2. na baixa, quando a emissão está desligada (`GIRO_NFSE_ASSINATURA_ATIVA=false`, o caso do MVP até a T-197): o tomador é o que estava na `Empresa`, que é o que foi para o pagador da cobrança (o `PATCH dados-fiscais/` atualiza o pagador na hora);
  3. no apagamento da empresa, para as faturas não canceladas que ainda não têm tomador (`cancelamento.md`, "O que fica no `public`").

  Com a emissão ligada e a nota esperando o endereço (antes do passo 6), a baixa não grava: o tomador fica para quando a nota for pedida, já com o endereço.
- **Fatura cancelada** não grava tomador (não teve nota nem pagamento).
- **Na tela da empresa** nada muda: o detalhe da fatura não mostra o tomador (a nota emitida já mostra). Do lado da equipe, o Django Admin mostra o tomador na lista e no detalhe da fatura (`plataforma.md`, "Faturas de todas as empresas").
- **Auditoria:** gravar o tomador não gera evento próprio (é cópia, sem decisão de ninguém); os eventos da fatura no `public` (baixa, nota) não levam os valores do tomador (`auditoria.md`).
- Teste com o código: `test_plt_14_fatura_guarda_tomador` (CA-ASS-59): FAT-0001 paga em 22 out com a nota pedida na Bezerra de Menezes; a Mariana muda o endereço para a Dom Luís em 05 nov; a FAT-0001 continua na Bezerra de Menezes, e a FAT-0002 de 22 nov sai com a Dom Luís. Com a emissão desligada, o mesmo caso pela gravação na baixa.

### Mudança de ciclo e reativação pela equipe

Do lado da equipe Giro; não há rota da empresa. No MVP, a equipe usa o Django Admin, que chama o mesmo serviço das ações da plataforma (fase 2, `plataforma.md`, "Ações sobre a empresa").

- **Mensal ↔ anual** (`PLT-04`, U4): `plataforma.services.mudar_plano(empresa, plano, ciclo, por, motivo)` com o ciclo novo grava `plano_proximo` e `ciclo_proximo` e vale na próxima fatura, com o preço de tabela do plano no ciclo novo, que vira o preço contratado. A tela da empresa mostra a mudança em `plano_proximo` (sem `desfazer_mudanca_plano`). Auditoria `empresa.mudar_ciclo` nos dois lugares, com o motivo. "Próxima fatura" é a próxima mensalidade ainda não gerada: no teste, com a FAT-0001 de 22 out em aberto, o ciclo vale a partir de 22 nov, e `plano_proximo.vale_em` diz 22 nov.
  - **Desfazer o ciclo agendado** (T-525 leva 0): só a equipe, pelo "Mudar plano ou ciclo" do Admin (`mudar_plano_pela_equipe`), até a fatura de `vale_em` sair no ciclo agendado (5 dias antes). Pedir o plano e o ciclo de hoje desfaz (`desfazer_ciclo`, motivo obrigatório; auditoria `empresa.desfazer_ciclo` nos dois lugares, com antes `{plano, ciclo, vale_em, preco_centavos}` e depois `{plano, ciclo, preco_contratado_centavos}`); pedir de novo o ciclo agendado é recusado com 409 ("O ciclo anual já está agendado a partir de 22 nov."); depois de a fatura sair, 409 ("A fatura de 22 nov já saiu no ciclo anual. A mudança não se desfaz mais."). Nenhuma fatura muda. Sem rota na API da empresa.
- **Reativar a `cancelada`** (`PLT-06`, `AUD-08`): só dentro dos 90 dias (`apagar_em` no futuro), por `plataforma.services.reativar_empresa(empresa, por, motivo)`: volta a `ativa` na hora e limpa `cancelada_em`, `acesso_ate` e `apagar_em`. A fatura nova (`tipo = mensalidade`, `preco_contratado_centavos`, plano e ciclo atuais) depende do último período pago (`PLT-06`, decisão de 14 out 2026, T-216):
  - **Período pago ainda correndo** (a fatura `mensalidade` `paga` de fim mais tarde tem `periodo_fim >= hoje`): a fatura nova vence em `periodo_fim + 1` e cobre o período seguinte, pelo `dia_vencimento`, que **não muda**. Nada vence no dia da volta. CA-ASS-49: Moto Rápida no Completo, FAT-0001 (22 out a 21 nov) paga, cancelada na hora em 10 nov, diferença do upgrade paga e reativada em 15 nov → `ativa` em 15 nov, fatura de R$ 899,00 vencendo em 22 nov, "Plano Completo · 22 nov a 21 dez", e as seguintes todo dia 22. Só a empresa que virou `cancelada` na hora (inadimplente ou suspensa) chega aqui; a fatura de diferença do upgrade não conta como período pago.
  - **Período pago já acabou** (ou nenhuma fatura do período paga): a fatura nova vence no dia da volta e `dia_vencimento` passa a esse dia, como na volta da pausa. CA-ASS-46: reativada em 01 dez → FAT-0002 de R$ 160,00 vencendo em 01 dez, "Plano Profissional · 01 dez a 31 dez", e as seguintes todo dia 1.
  - Se já existe fatura `mensalidade` não cancelada para esse período (gerada antes do cancelamento), ela é a fatura nova: não nasce outra (a restrição de `(empresa, competencia)` também impede). A emissão no parceiro segue a `PLT-02`: com vencimento até 5 dias à frente, na hora (boleto por e-mail no dia); mais longe, pela `gerar_faturas`, 5 dias antes, como a 1ª fatura (no CA-ASS-49, em 17 nov). A régua volta a valer para ela.
  - A conta do vencimento fica numa função pura, `plataforma.calendario.vencimento_da_reativacao(hoje, ultimo_periodo_pago_fim, dia_vencimento)`, que devolve o vencimento e o `dia_vencimento`, com teste dos dois casos. Teste com o código: `test_plt_06_reativar_no_periodo_pago` (CA-ASS-49). Depois dos 90 dias (dados apagados): 409 `transicao_empresa`. Com fatura `atrasada` de antes do cancelamento, a reativação é recusada com 409 `{ "codigo": "fatura_em_atraso", "mensagem": "Receba a fatura em atraso antes de reativar." }` e nada muda; a equipe recebe a fatura (2ª via, baixa pelo webhook) e reativa depois (decisão do dono em 14 out 2026, T-211, opção A; CA-ASS-46, `test_plt_06_reativar_so_com_atrasada_paga`). A forma de pagamento foi desfeita na virada para `cancelada` (`cancelamento.md`), então a fatura nova nasce sem forma, e o administrador escolhe ao entrar (`PLT-13`). Auditoria `empresa.reativar` nos dois lugares, com o motivo.

---

## Erros deste contrato

| HTTP | `codigo` | Quando |
| --- | --- | --- |
| 400 | `validacao` | campo inválido; CNPJ enviado em `dados-fiscais/` |
| 403 | `permissao` | perfil que não é administrador |
| 403 | `PLT-07` | escrita com token de suporte |
| 403 | `empresa_sem_operacao` | `pausada`, `cancelada` (a `suspensa` paga, ver o início) |
| 409 | `transicao_empresa` | mudar de plano fora de `em_teste` e `ativa`; outra mudança já agendada; cancelamento marcado |
| 409 | `valor_mudou` | diferença do upgrade mudou entre simular e confirmar |
| 409 | `fatura_nao_pagavel` | fatura paga ou cancelada |
| 409 | `fatura_em_atraso` | reativar a `cancelada` com fatura atrasada (equipe, `PLT-06`) |
| 422 | `PLT-04` | downgrade com uso que não cabe (limites, algo aberto nos módulos que saem ou ramo não aceito no plano) |
| 422 | `mudanca_ciclo`, `mesmo_plano` | ver mudança de plano |
| 422 | `sem_forma_pagamento` | pagar sem forma cadastrada e sem `meio` |
| 422 | `parceiro_recusou` | o parceiro recusou (mensagem dele, sem o nome do parceiro) |
| 503 | `parceiro_indisponivel` | o parceiro não respondeu |

---

## O que muda para as tarefas abertas

- **T-184 (faturas e conta principal):** `Empresa.dia_vencimento`, `ciclo_proximo` e `endereco_*`; na `FaturaAssinatura`, os campos da nota (`nota_situacao`, `nota_numero`, `nota_externa_id`, `nota_url`, `nota_pedida_em`); a 1ª fatura e o seed não mudam (FAT-0001, 22 out, 16000); o pagador leva o endereço. Modelo em `modelo-de-dados.md`.
- **T-185 (rotas):** `oferta` com `titulo` e `itens` (sai `recursos_a_mais` e `sem_limite`); `itens` no lugar de `recursos` em `planos/`; `acoes.desfazer_mudanca_plano`; upgrade no teste com a 1ª fatura paga; 409 da segunda mudança agendada; `meio` no `pagar/`; `endereco` nos dados fiscais; `acoes.nota_fiscal` e `nota_fiscal` no detalhe; `prazo` só com `forma` nula. Os testes de `PLT-04` seguem a conta da regra (R$ 500,61). `excede.abertos` e a 422 com `detalhes.abertos` usam `pendencias_dos_modulos`, que a T-196 entrega; se a T-185 fechar antes, os grupos valem 0 (`test_plt_12_downgrade_recusado_com_modulo_aberto` fica com a T-196).
- **T-186 (régua e estados):** a forma **não** ativa a empresa; a tabela de transições acima (vira `ativa` no dia seguinte ao teste com a 1ª paga); `inadimplente` em D+1; emissão 5 dias antes; teto de 2 tentativas do cartão; e-mails para o `email_cobranca` e os administradores; downgrade que deixou de caber (limites e, pela ADR 0024, `pendencias_dos_modulos` no schema da empresa; o e-mail leva o `abertos_texto`); `dia_vencimento` com o mês sem o dia. Testes `test_plt_01_*`, `test_plt_02_*` com o relógio de referência e os casos CA-ASS-01 a 12.
- **T-187 (tela):** cartão da `oferta` só com o que vier (título e itens da API); comparação com `itens`; "Pagar" depois da 2ª recusa oferece Pix ou boleto (`meio`); endereço no bloco de dados fiscais; botão da nota na fatura paga com `acoes.nota_fiscal`; "Desfazer" do downgrade com `acoes.desfazer_mudanca_plano`.
- **T-188 (telas de referência):** sem mudança além do que a T-200 já pede (título "Precisa de mais veículos ou filiais?").
- **T-189 (segurança):** o `meio` do `pagar/` não troca a forma (sem novo token); dados da nota sem dado pessoal além dos da empresa.
- **T-197 (NFS-e, bloqueada):** a seção "Nota fiscal da assinatura".

**Da T-213 (endereço e downgrade, regras da T-211):**

- **T-184 (faturas e seed):** `plataforma.services.copiar_endereco_da_matriz` e a chamada em `filiais.services.criar_filial` (só quando a filial nasce matriz; o serviço não grava se já houver endereço); o seed passa a ter o endereço da Filial Centro nos dados fiscais (o "Caso do seed" deixou de dizer `endereco` nulo); `pedir_notas_pendentes` depois do commit quando o endereço passa a existir. Testes `test_plt_15_endereco_nasce_da_matriz` e `test_plt_15_endereco_da_nota_e_da_filial_separados`.
- **T-185 (rotas):** `PATCH dados-fiscais/` recusa `endereco: null`; `DELETE mudanca-plano/` depois da fatura gerada pelo plano menor devolve a fatura `aberta` ao valor do plano atual; `GET` do seed com o endereço preenchido.
- **T-186 (régua e estados):** conferência do downgrade na geração da fatura e `aplicar_mudanca_agendada` no dia do vencimento, em `virar_estados`. Testes `test_plt_04_downgrade_agendado_deixa_de_caber` e `test_plt_04_downgrade_cabia_na_geracao` (CA-ASS-40 e 41).
- **T-187 (tela):** o bloco de dados fiscais já vem com o endereço no seed; o endereço não se apaga pela tela (o formulário troca o bloco inteiro).
- **Reativação pela equipe** (quem fizer `reativar_empresa`): o 409 `fatura_em_atraso` deixou de ser provisório. O vencimento da fatura nova muda na T-217 (`PLT-06`, T-216).

**Da T-217 (reativação no período pago, regra da T-216):**

- **T-184 (faturas):** `FaturaAssinatura.periodo_fim` é o que decide; a fatura nova da reativação usa `proximo_periodo` a partir de `periodo_fim + 1` sem mexer em `dia_vencimento`.
- **T-186 (estados e régua):** a fatura da reativação com vencimento a mais de 5 dias é emitida pela `gerar_faturas` como a 1ª; a régua volta a valer para ela.
- **Quem fizer `reativar_empresa`** (backend, ainda sem número; Django Admin no MVP): os dois casos acima, `vencimento_da_reativacao` e os testes `test_plt_06_reativar_no_periodo_pago` (CA-ASS-49) e `test_plt_06_reativar_so_com_atrasada_paga` (CA-ASS-46).

**Da T-194 (cancelar e pausar, `cancelamento.md`):**

- **T-185 (rotas):** `acoes.cancelar`, `desfazer_cancelamento`, `pausar`, `voltar_pausa` e os blocos `cancelamento` e `pausa` no `GET`; `proxima_fatura` `null` com cancelamento ou pausa marcados; 409 da mudança de plano com cancelamento marcado. As rotas de cancelar e pausar são da T-195.
- **T-186 (régua e estados):** `gerar_faturas` pula os períodos depois de `acesso_ate` e a partir de `pausa_inicio`, e emite as faturas `aberta` sem cobrança com vencimento em até 5 dias; a régua para na `cancelada`. As transições novas de `virar_estados` são da T-195.
- **Quem fizer `reativar_empresa`:** a fatura nova nasce sem forma de pagamento.

**Da T-231 (decisões da T-229 em `cancelamento.md`):**

- **T-185 (rotas):** entra `acoes.desistir_pausa` (pausa agendada); `voltar_pausa` passa a ser só da `pausada`. O 409 da mudança de plano com cancelamento marcado deixou de ser provisório (CA-ASS-56).
- **T-186 (régua e estados):** a régua segue para a fatura de diferença da `pausada`, e as transições de `assinatura.md` pulam a `pausada`; na volta com a diferença atrasada, a empresa volta `inadimplente` (CA-ASS-57).

**Da T-236 (tomador na fatura e apagamento, regras da T-235):**

- **T-184 (faturas e conta principal):** os campos `tomador_razao_social`, `tomador_cnpj`, `tomador_endereco`, `tomador_gravado_em` e `email_cobranca` na `FaturaAssinatura` (na migração da fatura, se ainda não mesclada; senão, migração nova); `gravar_tomador` e a chamada na baixa pelo webhook (a emissão está desligada no MVP, então a baixa é onde o tomador nasce hoje); o Django Admin com os campos só para leitura. Teste `test_plt_14_fatura_guarda_tomador` pela baixa (a parte da nota fica `xfail` com o CA-ASS-29 até a T-197). A 1ª fatura e o seed não mudam: a FAT-0001 do seed não está paga, então nasce sem tomador. No sandbox, conferir a atualização do cliente sem e-mail e telefones (`anonimizar_pagador`, `cancelamento.md`).
- **T-185 (rotas):** nenhuma rota muda. A auditoria do `PATCH dados-fiscais/` no `public` sai sem os valores (`auditoria.md`); o teste de rota que conferia o antes e depois no `public` passa a conferir no schema da empresa.
- **T-197 (NFS-e, bloqueada):** `emitir_nota_fatura` e `pedir_notas_pendentes` chamam `gravar_tomador` antes do pedido e mandam o tomador da fatura.
- **T-195 (apagamento):** `gravar_tomador` no passo (c) e o `email_cobranca` da fatura atrasada (`cancelamento.md`).
- **Quem fizer a compra da `PLT-16`** (`plataforma.md`): a recusa olha as faturas `atrasada` das empresas apagadas com o mesmo CNPJ.

**Da T-298 (Pix automático pendente na emissão, regra da T-296):**

- **T-297 (backend):** a linha `pix_automatico` sem autorização ativa da tabela "Emissão no parceiro" (boleto com Pix, e-mail com a linha da `PLT-13`, `cobranca_tipo = boleto`, a forma intacta) e o "Pagar" sem `meio` devolvendo o boleto vivo, sem Pix avulso por cima. Testes `test_plt_13_pix_automatico_sem_autorizacao_sai_boleto` e `test_plt_13_autorizado_depois_vale_na_fatura_seguinte` (CA-ASS-63). O texto da linha do e-mail fica com a parte 3 da T-186, se ela já estiver em curso.
- **T-187 (tela):** nada muda na API. A forma continua "Autorize o Pix automático no app do seu banco." enquanto a fatura já emitida aparece com o boleto no detalhe.
- **QA (T-204, T-215):** CA-ASS-63 com o relógio de referência (17 out, 20 out, 17 nov).
