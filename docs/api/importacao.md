# Importação por planilha

**Dono:** arquiteto · **Versão:** 15 dez 2026 (T-542: colunas reconhecidas e "Ajustar", quem já é cliente, CNH vencida com aviso, "O que vai acontecer", desfazer por 24 horas e importações anteriores, `IMP-09` a `IMP-16`; antes T-522 B2, T-440, T-164 e T-044) · **App:** `importacao` (schema da empresa, ADR 0017) · **Regras:** IMP-02, IMP-03, IMP-05, IMP-07, IMP-08, IMP-09 a IMP-16, PLT-03, PLT-07, VEI-01, VEI-09, VEI-11, VEI-15, VEI-22, CLI-01, CLI-02, CLI-03, CLI-13, AUD-01, AUD-04, AUD-09 · **ADRs:** 0012, 0014, 0017, 0043 · **Telas:** Importar-Veiculos, Importar-Clientes, Onboarding-Importar, Onboarding-Importar-Clientes · **Critérios:** `docs/qa/criterios/T-542.md`

Convenções gerais em `docs/api/README.md`. Base: `/api/importacoes/`.

## Quem pode

Só o administrador (`IMP-09`, ponto T-542 · 4), nos três caminhos de veículos (Frota, cadastro do veículo, assistente) e nos dois de clientes (Clientes, assistente). Os demais perfis: 403 em todas as rotas, e a tela não mostra os botões "Importar veículos", "Importar clientes" e "Importar planilha".
O suporte Giro com "ver e editar" importa, corrige e desfaz; com "só ver", lê e recebe 403 `PLT-07` no resto. Para ele, as linhas de clientes seguem a representação resumida de `clientes.md` (`AUD-09`): só `nome`, `tipo`, documento mascarado e `celular`; sem endereço, nascimento, CNH, observações e referência. Ele pode corrigir pelo `PATCH`, e a resposta volta resumida.

## Fluxo

```
enviar ──► validando ──► validada ──importar──► importando ──► concluida ──desfazer──► desfazendo ──► desfeita
              ▲            │  ▲                                  │   ▲                  (até 24 h do
   ajustar ───┘            │  └── corrigir / ignorar ◄───────────┘   │                   1º importar)
   colunas (antes          │                                          │
   de importar)            └── cancelar ──► cancelada                 └── importar de novo as corrigidas
```

1. O administrador envia o arquivo; a API responde na hora e uma task liga as colunas aos campos (`IMP-10`) e confere linha por linha (`IMP-02`, `IMP-11`), sem gravar nada nos cadastros.
2. A tela mostra as ligações ("NOME → Nome", "9 de 10 colunas reconhecidas") e os filtros ("Todas · 58", "Prontas · 53", "Com erro · 2", "Já cadastrados · 3"). "Ajustar" muda as ligações e refaz a conferência.
3. As linhas com erro se corrigem na célula; a API confere a linha na hora.
4. Em veículos, a pessoa escolhe o Veículo (Moto ou Carro) de cada modelo (`IMP-08`). Em clientes, escolhe "Completar o cadastro" ou "Pular essas linhas" para quem já é cliente (`IMP-12`).
5. "Importar" grava as prontas (veículos até o limite do plano, `IMP-03`) e, com "Completar", completa os já cadastrados.
6. As com erro ficam de fora, para corrigir e importar depois na mesma importação.
7. Por 24 horas a partir do primeiro "Importar", "Desfazer" tira o que a importação criou e ainda não tem histórico (`IMP-15`).

Uma importação em andamento por tipo de cada vez: enviar outra planilha do mesmo tipo com uma importação `validando`, `importando` ou `desfazendo` → 409 `{ "codigo": "importacao_em_andamento" }`.

## Planilha

- `.xlsx` ou `.csv` (UTF-8, separador `;` ou `,`), até 5 MB e 5.000 linhas, primeira linha com os nomes das colunas (`IMP-09`).
- Célula com mais de 1.000 caracteres numa coluna ligada a um campo: a linha fica com erro ("Célula com mais de 1.000 caracteres"), no `.xlsx` e no `.csv`. A célula é guardada com os primeiros 1.000 caracteres, para a correção. Em coluna "Não importar" não há erro.
- No `.csv`, célula com mais de 1.000 caracteres **e** quebra de linha dentro é aspas sem fechar: o arquivo é recusado com "A linha N tem aspas sem fechar. Confira o arquivo e envie de novo.". Quebra de linha em célula de até 1.000 caracteres é aceita.
- Valores em reais aceitam `13900`, `13.900,00` ou `13900.00`; datas, `dd/mm/aaaa` ou `aaaa-mm-dd`.

### Campos de cada planilha (`IMP-09`)

`campo` é a chave da API (em `dados` da linha, em `erros[].campo` e nas ligações). O modelo para baixar traz só as colunas marcadas "modelo", nesta ordem. As de "planilha antiga" continuam reconhecidas e preenchem os mesmos campos do cadastro.

**Veículos** (obrigatórias em negrito, as mesmas do cadastro, `VEI-01`):

| campo | rótulo | onde |
| --- | --- | --- |
| **`placa`** | Placa | modelo |
| **`chassi`** | Chassi | modelo |
| `renavam` | Renavam | modelo |
| **`marca`** | Marca | modelo |
| **`modelo`** | Modelo | modelo |
| **`ano_fabricacao`** | Ano de fabricação | modelo |
| **`ano_modelo`** | Ano do modelo | modelo |
| **`km_atual`** | Km atual | modelo |
| **`cor`** | Cor | modelo |
| `valor_compra` | Valor de compra | modelo |
| `data_compra` | Data da compra | modelo |
| `imei_rastreador` | Rastreador · número ou IMEI (`VEI-09`) | modelo |
| `ano_fabricacao_modelo` | Ano de fabricação / modelo | só por reconhecimento ("ANO", "ANO FAB/MOD") |
| `capacidade_tanque_litros` | Capacidade do tanque | planilha antiga |

Sem filial, finalidade, modelo de preço e Veículo (pontos T-542 · 1 e 2, `IMP-08`): a filial é a do envio, o Veículo é escolhido por modelo na tela, e o veículo entra sem preço (`VEI-12`, `VEI-15`). As colunas `filial`, `finalidade`, `modelo_de_preco`, `categoria`, "LOJA" e "TABELA" ficam de fora, sem erro, como qualquer coluna não reconhecida de veículos.

**Ano numa coluna só** (`IMP-10`): `ano_fabricacao_modelo` aceita "2023/2024" (fabricação/modelo, também com `-` ou espaço) e "2026" (vale para os dois). Ela preenche `ano_fabricacao` e `ano_modelo` da linha, que é o que aparece em `dados` e se corrige na célula. Com as duas colunas separadas ligadas, valem as separadas. A obrigatoriedade de `ano_fabricacao` e `ano_modelo` é cumprida por ela.

**Clientes** (obrigatórias em negrito):

| campo | rótulo | onde |
| --- | --- | --- |
| **`nome`** | Nome | modelo |
| **`cpf_cnpj`** | CPF ou CNPJ | modelo |
| **`celular`** | Celular | modelo |
| `email` | E-mail | modelo |
| `data_nascimento` | Data de nascimento | modelo |
| `cnh_numero` | CNH · número | modelo |
| `cnh_categoria` | CNH · categoria | modelo |
| `cnh_validade` | CNH · validade | modelo |
| `cep` | CEP | modelo |
| `endereco` | Endereço | modelo |
| `numero` | Número | modelo |
| `bairro` | Bairro | modelo |
| `cidade` | Cidade | modelo |
| `uf` | UF | modelo |
| `observacoes` | Observações | modelo |
| `tipo` | Tipo (`pf`/`pj`; vazio = pelo documento) | planilha antiga |
| `profissao` | Profissão | planilha antiga |
| `complemento` | Complemento | planilha antiga |
| `cnh_primeira_habilitacao` | CNH · primeira habilitação | planilha antiga |
| `referencia_nome`, `referencia_parentesco`, `referencia_telefone` | Referência · nome, parentesco, telefone | planilha antiga |
| `responsavel_nome`, `responsavel_cpf` | Responsável · nome, CPF | planilha antiga |

CPF ou CNPJ decide pessoa física ou jurídica (11 ou 14 dígitos); na jurídica, o nome é a razão social. `observacoes` vai para o campo "Observações" do cliente (até 500 caracteres, `clientes.md`).

**Chaves que mudaram** (T-542): `km` → `km_atual`, `documento` → `cpf_cnpj`, `nascimento` → `data_nascimento`, `logradouro` → `endereco`. Os nomes antigos continuam reconhecidos no cabeçalho; nas respostas, `dados` e `erros[].campo` usam só os novos, inclusive nas importações enviadas antes da T-542.

### GET /api/importacoes/modelo/?tipo=veiculos|clientes
200 `text/csv; charset=utf-8`, `Content-Disposition: attachment; filename="modelo-veiculos.csv"` (ou `modelo-clientes.csv`): separado por ponto e vírgula, com o cabeçalho das colunas "modelo" e uma linha de exemplo, igual a `docs/telas/html/exports/modelo-*.csv` (`IMP-09`):

```
placa;chassi;renavam;marca;modelo;ano_fabricacao;ano_modelo;km_atual;cor;valor_compra;data_compra;imei_rastreador
ABC-1D23;9C2KC2210PR009999;01289934410;Honda;CG 160 Fan;2023;2023;18950;Vermelha;13900,00;15/03/2023;862104059871111
```
```
nome;cpf_cnpj;celular;email;data_nascimento;cnh_numero;cnh_categoria;cnh_validade;cep;endereco;numero;bairro;cidade;uf;observacoes
Maria Exemplo;123.456.789-09;(85) 99876-1234;maria@exemplo.com;12/05/1991;04512345678;A;20/08/2029;60115-000;Rua Exemplo;100;Aldeota;Fortaleza;CE;
```
Saiu o `.xlsx` com a aba "Instruções": as obrigatórias vêm em `colunas.opcoes` da importação e a tela as lista. Outro `tipo`: 400.

## Colunas reconhecidas e "Ajustar" (`IMP-10`)

Cada coluna da planilha se liga a um campo pelo nome do cabeçalho, sem diferenciar maiúsculas, acentos, espaços e pontuação, e por uma lista de nomes comuns mantida pelo backend (`importacao/colunas.py`). Exemplos: "WHATSAPP", "TELEFONE", "CELULAR" → `celular`; "CPF", "CNPJ", "DOCUMENTO" → `cpf_cnpj`; "Nº CHASSI" → `chassi`; "VENC CNH", "VALIDADE" → `cnh_validade`; "VALOR NF" → `valor_compra`; "ANO", "ANO FAB/MOD" → `ano_fabricacao_modelo`; "KM" → `km_atual`. Duas colunas com o mesmo campo: a primeira fica com ele, a segunda vai para "Não importar".

**Coluna não reconhecida** (ponto T-542 · 6): em clientes, vai para Observações com o nome da coluna antes do valor ("INDICOU: Maria Souza"), juntando-se ao que a coluna `observacoes` trouxer, separado por "; ". Se a soma passar de 500 caracteres, a linha fica com erro em `observacoes` ("Observações com mais de 500 caracteres"). Em veículos, fica de fora.

**Coluna que parece documento** (revisão da Segurança no #907; AUD-04 e minimização da LGPD): a coluna de clientes não reconhecida cujo cabeçalho tem `cpf`, `cnpj`, `documento`, `senha`, `cartao`, `pix`, `renda`, `salario` ou `passaporte`, ou as palavras `RG`, `CNH`, `conta`, `agência`, `banco` ("CPF do responsável", "RG", "Chave PIX", "Renda"), nasce em "Não importar", e não em Observações, e vem em `colunas.parecem_documento`. O "Ajustar" pode mandá-la para Observações. Em qualquer caso, o CPF ou CNPJ válido que chega a Observações entra mascarado ("CPF CÔNJUGE: ***.218.330-**").

**Planilha sem cabeçalho:** cabeçalho com e-mail, CPF ou CNPJ válido ou telefone é a primeira linha de dados no lugar do cabeçalho; `colunas.problemas` começa com "A primeira linha parece ser de dados. Inclua o cabeçalho e envie de novo." e o importar fica travado.

Na representação da importação:

```json
"colunas": {
  "ligacoes": [
    { "indice": 0, "cabecalho": "NOME", "campo": "nome", "rotulo": "Nome", "reconhecida": true },
    { "indice": 2, "cabecalho": "WHATSAPP", "campo": "celular", "rotulo": "Celular", "reconhecida": true },
    { "indice": 9, "cabecalho": "INDICOU", "campo": "observacoes", "rotulo": "Observações", "reconhecida": false }
  ],
  "reconhecidas": 9, "total": 10,
  "para_observacoes": ["INDICOU"],
  "parecem_documento": [],
  "problemas": [],
  "opcoes": [ { "campo": "nome", "rotulo": "Nome", "obrigatoria": true }, "..." ],
  "pode_ajustar": true
}
```
- `ligacoes`: uma por coluna com cabeçalho, na ordem da planilha. `campo: null` é "Não importar".
- `reconhecida`: a coluna está ligada a um campo e não é uma sobra mandada para Observações. Coluna de clientes ligada a `observacoes` cujo cabeçalho não é de observações ("INDICOU") é sobra: `reconhecida: false`, entra em `para_observacoes` e o valor vai com o nome da coluna antes. `reconhecidas` conta as `reconhecida: true`; `total`, as colunas com cabeçalho. Ligar "INDICOU" a "Não importar" deixa "9 de 10" e tira o nome de `para_observacoes`.
- `parecem_documento`: as colunas de clientes não reconhecidas que parecem documento e ficaram em "Não importar" (acima). A tela pode dizer "“RG” parece documento e não vai para Observações".
- **Para o suporte, em clientes** (`AUD-09`): `cabecalho`, `para_observacoes` e `parecem_documento` trazem o rótulo do campo ou "Coluna N" no lugar do texto da planilha, e `arquivo` vem como "planilha de clientes.csv".
- `problemas`: as frases que impedem importar: "Falta a coluna Celular." (obrigatória sem ligação). Com `problemas`, as linhas são conferidas assim mesmo (a coluna que falta dá "sem celular" em todas), e `importar` responde 422 `ajustar_colunas`.
- `opcoes`: os campos que a tela oferece no "Ajustar", na ordem das tabelas acima (os "planilha antiga" no fim), com `obrigatoria`. Em clientes, `observacoes` é a opção "Observações". "Não importar" é `null`, e não vem na lista.
- `pode_ajustar`: `true` em `validada` antes do primeiro "Importar"; `false` depois (as linhas já gravadas vieram das ligações de então) e nas importações anteriores à T-542, que não guardaram as células.
- Importação enviada antes da T-542: `colunas: null`.

### POST /api/importacoes/{id}/colunas/
"Ajustar". Corpo: `{ "ligacoes": [ { "indice": 9, "campo": null }, { "indice": 2, "campo": "celular" } ] }` (só as colunas que mudam; `campo` é um de `opcoes` ou `null`).
202: a importação em `validando`; a task refaz a conferência de todas as linhas a partir das células enviadas, com as ligações novas (`IMP-10`). As correções e as linhas ignoradas antes do ajuste voltam ao que veio na planilha, e o Veículo de cada modelo volta a Moto.
- Duas colunas no mesmo campo (fora `observacoes`, que junta): 400 `{ "campos": { "ligacoes": ["Duas colunas vão para Celular. Escolha uma."] } }`.
- Obrigatória sem ligação: 400 `{ "campos": { "ligacoes": ["Falta a coluna Celular."] } }`.
- `indice` que não existe ou `campo` fora de `opcoes`: 400 `{ "campos": { "ligacoes": ["Escolha um campo da lista."] } }`.
- Fora de `validada`, depois do primeiro "Importar" ou sem as células (importação anterior à T-542): 409 `{ "codigo": "colunas_fixas", "mensagem": "As colunas desta importação não mudam mais." }`.

## Representação

```json
{
  "id": 12, "tipo": "clientes", "arquivo": "clientes-indicacoes.csv",
  "status": "validada", "origem": "tela",
  "filial_padrao": null,
  "colunas": { "...": "acima" },
  "contagens": { "linhas": 58, "prontas": 53, "com_erro": 2, "ja_cadastrados": 3, "com_aviso": 1,
                 "para_ver": 5, "importadas": 0, "acima_do_limite": 0, "ignoradas": 0, "desfeitas": 0 },
  "ja_cadastrados": "completar",
  "resumo": { "a_importar": 56, "novos": 53, "ja_cadastrados": 3, "cnh_vencida": 1, "com_erro": 2,
              "frota_antes": null, "frota_depois": null, "limite": null, "acima_do_limite": 0 },
  "plano": null,
  "tipos": null,
  "aviso": null,
  "desfazer": { "pode": false, "ate": null, "motivo": null },
  "desfeita": null,
  "enviada_por": "Mariana Costa", "enviada_em": "2026-10-07T13:00:00Z",
  "importada_em": null, "concluida_em": null,
  "apagar_em": "2026-11-06"
}
```

`status`: `validando`, `validada`, `importando`, `concluida` (importou o que estava pronto; pode haver linhas com erro esperando correção), `desfazendo`, `desfeita`, `falhou` (arquivo ilegível), `cancelada`.

- **`origem`**: `tela` ou `implantacao` (veio do assistente; a lista mostra "na implantação", `IMP-15`). Vem do envio.
- **`contagens`** (`IMP-11`, `IMP-16`): os filtros da tela. "Todas" = `linhas`, sem as linhas excluídas da importação (`ignoradas`, que ficam só em `ignoradas`; CA-542-09d); "Prontas" = `prontas` (a linha com aviso conta aqui); "Com erro" = `com_erro`; "Já cadastrados" = `ja_cadastrados` (só clientes). `com_aviso`: prontas com aviso (CNH vencida). `para_ver` = `com_erro` + `ja_cadastrados` (o "14 para ver" do assistente). `desfeitas`: o que saiu no desfazer.
- **`ja_cadastrados`** (`IMP-12`): `completar` (como abre) ou `pular`; `null` em veículos. Muda pelo `PATCH`.
- **`resumo`** (`IMP-14`, "O que vai acontecer"): os números da tela antes de "Importar", calculados pela API.
  - `a_importar`: o número do botão ("Importar 22 veículos", "Importar 56 clientes"). Veículos: `prontas` + `acima_do_limite`. Clientes: os novos e, com `completar`, os já cadastrados (com `pular`, "Importar 53 clientes").
  - `novos`: veículos ou clientes novos (as prontas). `ja_cadastrados` e `cnh_vencida` (os novos com a CNH vencida, `IMP-13`): só clientes; `0` em veículos. `com_erro`: as linhas que ficam de fora.
  - Veículos (`IMP-03`): `frota_antes` (veículos que contam no plano hoje), `frota_depois` (`frota_antes` + os que cabem), `limite` (do plano; `null` sem limite) e `acima_do_limite` (os que não cabem). "Frota passa de 86 para 108 de 150 veículos do plano". Em clientes, os quatro `null`/`0`: clientes não têm limite (`IMP-13`, `PLT-03`).
  - A frase "Ninguém recebe mensagem agora" é fixa: a importação não manda e-mail nem WhatsApp a ninguém, nem aviso de privacidade (ponto T-542 · 5).
- **`plano`** e **`tipos`**: como antes (só veículos; `IMP-03`, `IMP-08`).
- **`desfazer`** (`IMP-15`): `pode` (a tela mostra "Desfazer"), `ate` (24 horas depois de `importada_em`; `null` antes do primeiro "Importar") e `motivo` quando não pode depois de importar: "Não dá mais para desfazer." (passou o prazo) ou `null`.
- **`desfeita`**: depois do desfazer, `{ "em": "...", "por": "Mariana Costa", "sairam": 21, "ficaram": 1, "completados_desfeitos": 0, "mensagem": "1 veículo ficou porque já tem locação." }` (`mensagem` `null` quando nada ficou). `frase`: o que a lista escreve depois de "Desfeita:", pronta: "21 veículos saíram. 1 veículo ficou porque já tem locação.", "3 cadastros voltaram ao que eram.", "50 clientes saíram e 3 cadastros voltaram ao que eram.", "Nenhum cliente saiu."
- **`importada_em`**: o primeiro "Importar" desta importação (o começo das 24 horas).

### Linha
```json
{ "numero": 6, "status": "com_erro", "situacao": "placa incompleta",
  "dados": { "placa": "TBF1C", "chassi": "9C2KC2210PR004417", "modelo": "Pop 110i ES", "...": "..." },
  "erros": [ { "campo": "placa", "codigo": "VEI-01", "mensagem": "Placa TBF1C está incompleta", "resumo": "placa incompleta" } ],
  "avisos": [],
  "objeto": null }
```
`status` da linha: `pronta`, `com_erro`, `ja_cadastrado` (clientes, `IMP-12`), `importada` (com `objeto: { "tipo": "veiculo" | "cliente", "id": 501 }`), `acima_do_limite`, `ignorada`, `desfeita` (saiu no desfazer).

- **`situacao`** (`IMP-11`): o que a tela escreve na linha. `pronto`; o `resumo` do primeiro erro ("placa incompleta", "chassi igual ao da linha 12", "chassi já é da QXA-4B21", "ano em branco", "CPF inválido", "sem celular", "CPF repetido na linha 12"); `já é cliente`; na pronta com aviso, a mensagem do aviso ("CNH vencida em 02/2026"); `importado`, `acima do limite`, `ignorada`, `desfeito`.
- **`erros`**: `campo` é a célula em vermelho; `mensagem` é a frase completa, `resumo` a curta. Em clientes, nenhuma das duas repete o valor da célula (os erros não são cifrados).
- **`avisos`** (`IMP-13`): `[ { "campo": "cnh_validade", "codigo": "IMP-13", "mensagem": "CNH vencida em 02/2026" } ]` na linha de cliente com a CNH vencida. Não é erro: a linha fica `pronta` e o cliente entra com a CNH como veio.
- **`objeto`**: em `importada` e em `ja_cadastrado` (o cliente que já existe), o cadastro ligado.
- Em veículos, a linha traz também `tipo_veiculo` e `tipo_proprio` (`IMP-08`, como antes). Em clientes, as duas chaves vêm ausentes.

---

### GET /api/importacoes/preparo/?filial_id=
Antes do envio de veículos (`IMP-08`). Sem mudança: `filiais`, `pede_filial`, `filial`, `pode_importar`, `motivo`.

## POST /api/importacoes/
`multipart/form-data`: `tipo` (`veiculos` | `clientes`), `arquivo`, `filial_id?` (veículos, `IMP-08`), `origem?` (`tela`, o padrão, ou `implantacao` quando vem do assistente, `IMP-15`).
- Veículos com mais de uma filial e sem `filial_id`: 400 `{ "campos": { "filial_id": ["Escolha a filial dos veículos."] } }`. Sem filial ativa: "Cadastre a filial antes de importar veículos.".
- 400 `validacao`: extensão, conteúdo, tamanho, arquivo vazio, sem nenhuma linha preenchida, mais de 5.000 linhas, aspas sem fechar no `.csv`. **Saiu** o 400 de coluna obrigatória faltando no cabeçalho (`colunas_faltando`): a falta vira `colunas.problemas` e se resolve no "Ajustar" (`IMP-10`).
202: a importação em `validando`. A task `importacao_validar(schema, id, ator)` lê o arquivo, guarda as células de cada linha (cifradas, abaixo), liga as colunas e confere cada linha.
- **Arquivo de clientes:** apagado do storage (todas as versões) assim que a validação grava as linhas; daí em diante só as linhas existem. O de veículos fica até `apagar_em`. O "Ajustar" trabalha sobre as células guardadas, sem reler o arquivo.

### Conferência de cada linha (`IMP-02`, `IMP-11`)

Cada linha passa pelas mesmas validações do cadastro pela tela, sem gravar:

| Tipo | Validações |
| --- | --- |
| Veículos | placa no formato antigo ou Mercosul e **única** na empresa e na planilha (`VEI-01`); chassi com 17 caracteres e **único** na empresa, em qualquer estado, e na planilha; obrigatórias; ano e km numéricos; IMEI do rastreador com letras e números, até 20 (`VEI-09`). Placa ou chassi já da frota é erro ("chassi já é da QXA-4B21"): veículo não se atualiza por planilha |
| Clientes | documento com dígito verificador válido (`CLI-01`) e único na planilha ("CPF repetido na linha 12"); nome e celular; formatos de e-mail, CEP, UF, datas e categoria de CNH; observações até 500 caracteres. O documento de um cliente da empresa (sem contar o excluído, `CLI-13`) não é erro: a linha fica `ja_cadastrado` (`IMP-12`), se não tiver erro em outra célula. CNH vencida não é erro: aviso (`IMP-13`) |

- Repetição dentro da planilha: a primeira ocorrência fica pronta e as seguintes com erro.
- A comparação com quem já é cliente é só pelo CPF ou CNPJ (pelo hash, ADR 0014); nome, celular e e-mail não identificam.

### GET /api/importacoes/?tipo=veiculos|clientes
"Importações anteriores" (`IMP-15`): `{ "resultados": [ ...representações... ] }`, primeiro a importação aberta do tipo (`validando`, `validada`, `importando` ou `desfazendo`), que sempre vem; depois, as 20 mais recentes do histórico, da mais nova para a mais velha. A `cancelada` e a `falhou` que não gravaram nada ficam de fora (cada "Trocar" cria uma cancelada, e elas tomavam as vagas). Sem `tipo`, as dos dois tipos. A tela mostra "07 out · frota-moto-rapida.xlsx · 83 veículos · Mariana · na implantação" com `enviada_em`, `arquivo`, `contagens.importadas`, `enviada_por`, `origem` e `desfazer`.
- **Guardadas depois dos 30 dias:** em `apagar_em`, a tarefa de limpeza apaga o arquivo e as linhas; a importação que gravou algum cadastro fica, sem as linhas, para a lista (contagens, quem e quando). Em clientes, o nome do arquivo vira "planilha de clientes.csv" e cada cabeçalho vira "Coluna N" (as ligações ficam): os dois podem trazer dado pessoal. A que não gravou nada sai inteira, como antes.

### GET /api/importacoes/{id}/
200: representação.

### PATCH /api/importacoes/{id}/
"Quem já é cliente" (`IMP-12`). Corpo: `{ "ja_cadastrados": "completar" | "pular" }`. 200: a representação, com `resumo.a_importar` refeito.
- Importação de veículos: 422 `so_clientes`. Fora de `validada` e `concluida`: 409 `importacao_fechada`.

### GET /api/importacoes/{id}/linhas/
Query: `?status=pronta|com_erro|ja_cadastrado|importada|acima_do_limite|ignorada|desfeita`. Paginação por cursor. 200: `{ "resultados": [ ...linhas... ] }`.

### PATCH /api/importacoes/{id}/linhas/{numero}/
"Corrigir na célula" (`IMP-11`). Corpo: `{ "dados": { "placa": "TBF1C11" }, "tipo_veiculo"?: "carro" }` (só os campos corrigidos, com as chaves de `campo`; ao menos um dos dois). Linhas `pronta`, `com_erro` e `ja_cadastrado`, em importação `validada` ou `concluida`.
200: a linha conferida na hora (`pronta`, `ja_cadastrado` ou ainda `com_erro`); as contagens e o `resumo` da importação são refeitos. As outras linhas com a placa, o chassi ou o CPF/CNPJ de antes ou de agora são conferidas de novo (`VEI-01`, `CLI-01`): a repetição vale entre todas as linhas que não estão ignoradas nem desfeitas, com outro erro também, e a primeira na planilha fica sem o erro "repetido" (a já importada vale sempre). A resposta traz só a linha corrigida; a tela busca as linhas de novo. Corrigir `ano_fabricacao` e `ano_modelo` é pelos dois campos, mesmo quando vieram de "ANO FAB/MOD".
- `tipo_veiculo` como antes (`IMP-08`).

### POST /api/importacoes/{id}/tipos/
"Veículo de cada modelo" (`IMP-08`). Sem mudança.

### POST /api/importacoes/{id}/linhas/{numero}/ignorar/
Tira a linha da importação (`ignorada`). Também a `ja_cadastrado`. As linhas repetidas dela são conferidas de novo. 200.

### POST /api/importacoes/{id}/importar/
Corpo vazio. Importação `validada` ou `concluida` com linhas a gravar (`pronta`, `acima_do_limite` e, com `completar`, `ja_cadastrado`).
202: `importando`; a task `importacao_importar(schema, id, ator)` grava, na ordem da planilha, cada linha no próprio savepoint, em nome de quem pediu (o administrador ou o "Suporte Giro", `AUD-03`):
- **Veículos:** pelo `veiculos.services.cadastrar`, na filial do envio, com o Veículo escolhido, `indisponivel` "sem preço" e os planos desligados (`VEI-12`, `VEI-15`), com o evento `veiculo.cadastrar`. Até o limite do plano (`IMP-03`), como antes, com o `aviso` `IMP-03`.
- **Clientes novos:** pelo `clientes.services.cadastrar`, `incompleto` (`IMP-13`, `CLI-03`), com observações e a CNH como veio (vencida também). Sem limite de plano. A linha `pronta` cujo CPF virou de um cliente no meio do caminho passa a `ja_cadastrado`.
- **Já cadastrados com `completar`** (`IMP-12`): `clientes.services.completar_cadastro` preenche só o campo vazio; a CNH (número, categoria, validade e primeira habilitação) e o endereço (CEP a UF) só entram em bloco, com o bloco inteiro vazio no cadastro; as observações só com as do cadastro vazias. A situação segue a `CLI-03`; bloqueado e inativo não mudam. O cliente completado ganha o evento `cliente.editar` com o antes e o depois e `motivo` "Importação de planilha" (regra `IMP-12`); sem nada a preencher, nenhum evento. A linha fica `importada`, com o cliente em `objeto`. A importação guarda, na linha cifrada, o que preencheu, para o desfazer.
- **Já cadastrados com `pular`:** as linhas ficam `ignorada`, e nenhum cadastro muda.
- Na primeira vez, grava `importada_em` (o começo das 24 horas do desfazer).
Ao terminar: `concluida`, evento `importacao.concluir` com as contagens, passo `importar` da implantação e etapa `dados` do funil (`IMP-05`, `IMP-07`), aviso no sino.
- 422 `nada_para_importar` sem linha a gravar. 422 `{ "codigo": "ajustar_colunas", "mensagem": "Falta a coluna Celular." }` com `colunas.problemas`.

### POST /api/importacoes/{id}/desfazer/
"Desfazer" (`IMP-15`, ponto T-542 · 3). Corpo vazio. Mesmos perfis de importar.
202: `desfazendo`; a task `importacao_desfazer(schema, id, ator)`, numa transação só:
- Cada veículo ou cliente que a importação criou sai como no "Excluir" (`veiculos.services.excluir`, `VEI-22`; `clientes.services.excluir`, `CLI-13`): guardado e marcado como excluído, dados pessoais do cliente apagados, placa, chassi e CPF livres, com o evento `veiculo.excluir` ou `cliente.excluir` de cada um. O veículo excluído deixa de contar no plano. A linha fica `desfeita`.
- O que tem histórico (pela `VEI-22` e pela `CLI-13`) ou o cliente bloqueado fica, e a linha continua `importada`.
- Os campos preenchidos por "Completar" voltam a vazio, se ainda têm o valor da planilha; o campo mudado depois fica. Evento `cliente.editar` com `motivo` "Importação desfeita" (regra `IMP-15`). A linha fica `desfeita`.
- O que já tinha sido excluído à mão fica como está.
- Quem sai e quem é só esvaziado vem de `LinhaImportacao.acao` (`criado` ou `completado`), gravado no importar; a exclusão também confere que o cadastro nasceu depois da importação. Linha sem `acao` não exclui nada (revisão da Segurança no #907).
- O passo Importar dados continua feito (`IMP-07`).
Ao terminar: `desfeita`, com `desfeita` preenchido e o evento `importacao.desfazer` (categoria `configuracoes`) com `sairam`, `ficaram` e `completados_desfeitos`, sem dado pessoal (`AUD-04`). A importação desfeita não aceita mais correção nem importar.
- **Textos da auditoria** (`resumo` e `detalhe` de `GET /api/auditoria/eventos/`): "Enviou uma planilha de veículos"; "Conferiu a planilha de clientes" ("53 prontas, 5 com erro"); "Ajustou as colunas da planilha de clientes"; "Começou a importar a planilha de veículos"; "Importou 22 veículos" (as gravadas naquele "Importar"; sem nenhuma, "Concluiu a importação de clientes, sem cadastro novo"); "Pediu para desfazer a importação de veículos"; "Desfez a importação de veículos" (com a `frase` do desfazer); "O desfazer da importação de veículos parou no meio" ("Nada foi desfeito."); "Não deu para ler a planilha de clientes"; "Descartou a planilha de veículos" ("Nada foi importado.").
- `mensagem` de quem ficou: "1 veículo ficou porque já tem locação.", "2 clientes ficaram porque já têm locação e conta.", com os tipos de histórico achados, na ordem e com os nomes da `VEI-22` e da `CLI-13`; o cliente bloqueado conta como "está bloqueado".
- Depois das 24 horas: 409 `{ "codigo": "IMP-15", "mensagem": "Passaram 24 horas do primeiro Importar: não dá mais para desfazer." }`. Fora de `concluida`: 409 `importacao_fechada`.

### POST /api/importacoes/{id}/cancelar/
Só `validada`. 200 `cancelada`; nada é gravado nos cadastros.

---

## Dados temporários e segurança

- O arquivo enviado fica no storage privado, sob o prefixo do schema, com **nome aleatório** (`AUD-05`); o nome original só aparece na tela, escapado. O de clientes é apagado logo depois da validação; o de veículos e as linhas, 30 dias depois do envio (`apagar_em`).
- `LinhaImportacao.celulas` (as células da planilha, para o "Ajustar") é cifrado nos dois tipos (`CampoCifrado`, ADR 0014). `LinhaImportacao.dados` de clientes, também (`dados_cifrados`), com o que o "Completar" preencheu. Nas respostas, CPF e CNH saem mascarados para o suporte (`AUD-09`) e completos só para o administrador.
- Os cabeçalhos ficam em `Importacao.colunas`, fora da auditoria (como o nome do arquivo).
- `erros`, `avisos` e `situacao` nunca levam valor de célula de cliente.
- Excluir ou anonimizar um cliente limpa a linha da planilha que o criou ou completou (T-517, B4) e as linhas com o mesmo CPF que não viraram cadastro, pelo hash do documento (Segurança no #907).
- **Fórmulas** (registro da Segurança no #907): as células entram só como texto (`=HYPERLINK(...)` vira o valor do campo, nada é calculado). Toda exportação futura de clientes ou veículos para planilha precisa neutralizar o início perigoso (`=`, `+`, `-`, `@`, tab), como a exportação da auditoria já faz (`INICIOS_PERIGOSOS`).
- O tipo é conferido pelo **conteúdo**, não pela extensão; `.xlsx` com limites de zip e `defusedxml`, `.csv` com `csv.field_size_limit` de 5 MB (T-044, T-164). A planilha nunca é executada.
- As tasks têm limite de tempo (validar: 5 min; importar e desfazer: 15 min). Passou do tempo, nada fica gravado e a importação volta para `validada` (importar) ou `concluida` (desfazer).
- A auditoria não guarda o conteúdo das linhas (ADR 0014).

## Interface interna

| Item | Uso |
| --- | --- |
| `veiculos.services.validar_novo` e `clientes.services.validar_novo` | as validações do cadastro, sem gravar. |
| `veiculos.services.cadastrar`, `clientes.services.cadastrar` | gravação de cada linha nova. |
| `clientes.services.completar_cadastro(cliente_id, dados)` e `clientes.services.esvaziar_completados(cliente_id, preenchidos)` | `IMP-12` e o desfazer do "Completar" (`IMP-15`). |
| `clientes.selectors.id_pelo_documento(digitos)` | quem já é cliente (`IMP-12`), sem o excluído. |
| `veiculos.services.excluir`, `clientes.services.excluir` | o desfazer (`IMP-15`). |
| `plataforma.services.vagas_no_plano` / `plataforma.selectors.uso_do_plano` | `IMP-03` e o `resumo`. |
| `plataforma.services.registrar_passo_implantacao("importar")` | `IMP-05`. |
| tarefas | `importacao_validar`, `importacao_importar`, `importacao_desfazer` (recebem o ator), `importacao_limpar` (diária). |

Testes da T-542: `tests/aceitacao/test_t542_importacao.py` (`test_imp_09_*` a `test_imp_16_*`, CA-542-01 a 29). Testes anteriores: `test_t027_importacao.py`, `test_t440_importacao_sem_filial.py` (`IMP-08`) e os de segurança da T-044 (`test_importacao_xlsx_com_entidades_recusado`, `test_importacao_zip_acima_de_50mb_recusado`, `test_aud_09_suporte_ve_linha_de_cliente_resumida`, `test_aud_03_importacao_pelo_suporte_audita_ator_suporte`, `test_importacao_arquivo_de_clientes_apagado_apos_validar`).
