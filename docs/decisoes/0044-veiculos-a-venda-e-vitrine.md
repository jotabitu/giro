# Veículos à venda: mostruário interno e controles da vitrine

**Status:** aceita · 30 nov 2026 · T-418 (regras: `VEN-20`, `VEN-21`, `VEN-22`, `VEN-23`, `VEI-10`, `VEI-18`, `PLT-07`, `PLT-11`, `PLT-12`, `USR-07`, `AUD-01`; decisões do dono de 30 nov 2026, nove pontos T-418 no padrão A; três casos de fora das regras combinados com o Produto, item 10) · detalha a 0011, a 0015, a 0024 e a 0036 · **fronteira com a T-483** (site público em `/vitrine`), que terá ADR própria

## Contexto

O dono juntou o catálogo interno de vendas e a configuração da vitrine numa tela só, "Veículos à venda", no menu Vendas (`(empresa)/vendas/veiculos`, telas `Veiculos-A-Venda-Desktop` e `-Mobile`). Ela tem duas camadas:

- **Mostruário**, para administrador, gerente e vendedor, em qualquer plano com o módulo de vendas: os veículos `a_venda` com foto de capa e preço, "Mostrar ao cliente", PDF de um ou de vários, e, só no Completo, "Enviar link" de um ou de vários (`VEN-20`, `VEN-21`).
- **Controles da vitrine**, só para administrador e gerente e só no Completo: "No site" e "Destacar" em cada cartão, a faixa com o estado do site, a chave "Site publicado" e "Configurar vitrine" (`VEN-22`, `VEN-23`).

O site público que esses controles alimentam (destaque, lista, página do veículo, página da seleção, WhatsApp e formulário) é da T-483. Esta tarefa precisa deixar prontos os dados que ela vai ler e os endereços que o vendedor já copia hoje.

O que já existe e se reaproveita:

- Galeria do veículo (`veiculos.FotoVeiculo`, ADR 0036, `VEI-10`): capa com único parcial, URL assinada de 15 minutos, `GET /api/veiculos/{id}/fotos/`, visível a todos os perfis na ficha.
- Status `a_venda`, "Colocar à venda" e "Voltar para a frota" (`veiculos.services`, T-518), ordem `em_estoque` da lista (`VEI-18`, o mais parado primeiro).
- PDF com a marca da empresa (`contratos.pdf.gerar`, `pdf.Marca`, imagens por endereço interno `giro-imagem:<id>`), logo da empresa (`empresas.selectors.logo()`).
- Módulos por plano (`Recurso`, `ModuloDoPlano`, ADR 0024), escopo de filial (`X-Filial`, `filtrar_por_filial`, `USR-07`), auditoria (`auditar`, `usar_ator(ATOR_SISTEMA)`).
- No frontend, `PainelDeAcoes` para as ações do cartão e os componentes de galeria da ficha (visualizador da T-437) para "Mostrar ao cliente".

É caro de desfazer porque cria um recurso de plano novo (migração nos planos do `public`), três tabelas no schema de cada empresa, um evento novo no núcleo de `veiculos` e endereços públicos (`/vitrine/<código>` e `/vitrine/selecao/<código>`) que vão circular em conversas de WhatsApp e não podem quebrar depois.

## Decisão

### 1. App dono: `vendas`

Tudo da tela fica no app `vendas` (nível 12 da ADR 0011). Ele já pode ler `veiculos` (6), `filiais` (5), `empresas` (4), `contratos` (7) e `plataforma` (3), que é tudo de que o mostruário, o PDF e a configuração precisam. Pôr as marcas da vitrine em `veiculos` obrigaria `veiculos` a saber da configuração da vitrine, dos contatos (interessados de `vendas`) e do plano, e a T-483 vai juntar o formulário ao funil de vendas (`VEN-14`).

`veiculos` não importa `vendas` (`test_limites_entre_apps`). A única ligação de baixo para cima é o evento do item 4.

### 2. Recurso de plano novo: `vitrine`

`plataforma.Recurso` ganha `VITRINE = "vitrine", "Vitrine de vendas"`. Migração de dados em `plataforma` acrescenta `vitrine` ao plano Completo (planos criados à mão não mudam). Hoje o Completo é o Profissional mais `suporte_prioritario`; sem um recurso próprio, nada distingue as rotas da vitrine das do mostruário. O catálogo de textos (`plataforma/catalogo.py`) só muda se o Produto mudar a `PLT-11`.

- Mostruário e PDF: `recurso_do_plano = vendas_comissoes` (como o resto de `/api/vendas/`). Sem ele (Essencial), 403 `PLT-12` para todos (`VEN-20`).
- Link de um, link de vários, "No site", "Destacar", chave do site e configuração: `recurso_do_plano = vitrine`. Sem ele, 403 `PLT-12` (`VEN-23`). A T-483 usa o mesmo recurso na página pública, com `ModuloDoPlanoOu404`.
- A leitura do mostruário consulta `tem_recurso("vitrine")` para mandar ou não os blocos da vitrine. A tela não sabe de plano: mostra o que veio.

### 3. Modelo (schema da empresa)

**`vendas.VeiculoNaVitrine`** (item 17b do modelo de dados). Uma linha por veículo que já foi tocado pela vitrine.

| Campo | Tipo | Observação |
| --- | --- | --- |
| `veiculo` | OneToOne → `veiculos.Veiculo`, `PROTECT` | |
| `codigo` | texto(8), único | código público do veículo; nasce com a linha e nunca muda |
| `no_site` | bool, padrão `False` | `VEN-22` |
| `destaque` | bool, padrão `False` | um por empresa |
| `alterado_em`, `alterado_por` | momento, FK → `contas.Usuario` nulo | o último a mexer; `null` quando foi o Sistema |

- `UniqueConstraint(fields=["destaque"], condition=Q(destaque=True), name="vitrine_um_destaque")`: um destaque por vez na empresa, garantido no banco.
- `CheckConstraint(check=Q(destaque=False) | Q(no_site=True), name="vitrine_destaque_no_site")`: o destacado está sempre no site.
- **Sem linha = fora do site e sem destaque.** A leitura do mostruário nunca grava. A linha nasce no primeiro "No site" ou "Destacar" do veículo (`get_or_create` dentro da trava da linha do veículo, `veiculos.services.travar`). Assim o veículo que entra em `a_venda` chega desligado sem nenhum gancho na entrada (`VEN-22`, "Como entra"), e o código fica estável para sempre: o veículo que sai e volta à venda mantém o mesmo endereço.

**Código público do veículo** (`VEN-21`, "Identificador no endereço"). 8 caracteres de `abcdefghjkmnpqrstuvwxyz23456789` (sem `0`, `o`, `1`, `i`, `l`) por `secrets.choice`, cerca de 39 bits, único no schema (nova tentativa na colisão). Não é segredo: o veículo no site é público. O endereço que a API monta é `https://<host da empresa>/vitrine/<marca>-<modelo>-<ano>-<código>`, com o prefixo em minúsculas, sem acento, hífen no lugar de espaço (ex.: `/vitrine/honda-biz-125-2023-k7q2mx4p`). **Só o código no fim identifica o veículo**; o prefixo é enfeite para quem lê o link e para os buscadores, e a T-483 resolve pelo sufixo, aceitando qualquer prefixo (e redirecionando para o atual). Por isso a T-483 pode mudar o formato do prefixo na ADR dela sem quebrar link já enviado. A placa e o número sequencial nunca entram.

**`vendas.SelecaoVitrine`** (item 17c). A página de vários (`/vitrine/selecao/<código>`).

| Campo | Tipo | Observação |
| --- | --- | --- |
| `codigo` | texto(12), único | mesmo alfabeto, cerca de 59 bits; sem prazo (`VEN-21`) |
| `veiculos` | M2M → `VeiculoNaVitrine` (tabela de ligação com `ordem`) | só os que estavam no site na hora, na ordem do mostruário |
| `criada_por`, `criada_em` | FK → `contas.Usuario`, momento | |

- Cada "Enviar link" de vários cria uma seleção nova; não se reaproveita nem se edita. Não grava evento de auditoria (`CA-418-17`); a própria linha guarda quem e quando.
- A página da T-483 lê os veículos da seleção e filtra na hora os que continuam `a_venda` e `no_site` com a vitrine publicada (`VEN-21`). A seleção não guarda preço nem dado do veículo: mostra sempre o atual.

**`vendas.ConfiguracaoVitrine`** (item 17a). Uma por empresa.

| Campo | Tipo | Observação |
| --- | --- | --- |
| `publicada` | bool, padrão `False` | a chave "Site publicado" |
| `etiqueta` | texto(40), vazio | opcional |
| `titulo` | texto(80), vazio | pedido para publicar |
| `texto_apoio` | texto(200), vazio | opcional |
| `mostrar_km_revisoes` | bool, padrão `False` | `VEN-22` |
| `whatsapp` | texto(11), vazio | só dígitos, DDD + 9 dígitos; pedido para publicar |
| `filial_exibida` | FK → `filiais.Filial`, nulo, `PROTECT` | nulo = a matriz atual |
| `alterada_em`, `alterada_por` | momento, FK nula | |

- Uma linha só: `pk` fixo `1` e `CheckConstraint(check=Q(pk=1), name="vitrine_uma_configuracao")`, lida por `selectors.configuracao_vitrine()` com `get_or_create` (como `empresas.ConfiguracaoEmpresa`). A migração não cria a linha; ela nasce vazia na primeira leitura de quem tem o recurso (`VEN-22`, "A configuração nasce vazia").
- `CheckConstraint`s de tamanho e do WhatsApp (`whatsapp = '' OR whatsapp ~ '^[1-9][0-9]9[0-9]{8}$'`). A validação do serializer dá a mensagem no campo.
- `CheckConstraint(check=Q(publicada=False) | (~Q(titulo="") & ~Q(whatsapp="")), name="vitrine_publicada_completa")`: publicada sempre com título e WhatsApp.
- **Filial exibida** (`selectors.filial_exibida()`): a gravada, se ativa; senão a matriz atual (item 10, caso 2). É ela que o PDF e a T-483 usam para endereço e telefone.

**Estado efetivo da vitrine** = `publicada` e `tem_recurso("vitrine")`. Nada é gravado na mudança de plano (item 7).

### 4. Saída de `a_venda`: evento novo em `veiculos`

`veiculos.services.transicionar` passa a publicar, dentro da mesma transação e depois de gravar o histórico, `veiculos.saiu_da_venda(veiculo_id, para)` sempre que `de == a_venda` e `novo_status != a_venda`. Cobre de uma vez "Voltar para a frota", a venda concluída (`vendido`), a baixa e qualquer transição futura, porque todas passam por `transicionar`.

`vendas/eventos.py` assina e chama `services.tirar_da_vitrine_ao_sair(veiculo_id)`: dentro de `usar_ator(ATOR_SISTEMA)`, se a linha existe e tem `no_site` ou `destaque`, desliga os dois e grava `vitrine.saiu_do_site` em nome do Sistema (`VEN-22`, "Auditoria"; `CA-418-15`). Sem linha, nada. Na volta a `a_venda` (também pela venda cancelada, `VEN-07`), a linha já está desligada: o veículo chega fora do site e sem destaque, como a regra pede.

O evento genérico de status não existe hoje e não é criado: um evento por fato (`<app>.<fato_no_passado>`, ADR 0011) e só quando há quem assine.

### 5. Serviços (`vendas/vitrine.py`, um módulo à parte de `services.py`)

Todo o que muda a vitrine passa por funções deste módulo, com `auditar` e a trava da linha do veículo:

- `ligar_no_site(veiculo, ligar: bool)`: confere `a_venda` (senão 404, o veículo não está no mostruário), confere a capa ao ligar (409 `VEN-22` "Envie uma foto do veículo antes de colocá-lo no site."), desligar o destacado tira o destaque junto, num evento só.
- `destacar(veiculo)`: mesma conferência de capa; trava a linha do destaque atual (`select_for_update` em `VeiculoNaVitrine.filter(destaque=True)`), tira o destaque dele e põe no novo, e liga o `no_site` do novo se estava desligado. Destacar o que já é destaque não faz nada (200 sem evento).
- `publicar(ligar: bool)`: ligar confere título e WhatsApp (409 `VEN-22` "Preencha o título e o WhatsApp da vitrine antes de publicar."). Desligar não mexe em `no_site` nem `destaque`.
- `configurar(dados)`: grava os campos, um evento com cada campo alterado (antes e depois). Não liga nem desliga a vitrine.
- `criar_selecao(veiculos)`: item 6.

A capa é lida por `veiculos.selectors` (a foto ativa com `capa=True`); `vendas` não toca `FotoVeiculo` direto.

### 6. Contrato da API interna

O contrato completo, com os payloads, fica em `docs/api/vendas.md`, seção "Veículos à venda". Resumo:

| Rota | Recurso | Perfis | O quê |
| --- | --- | --- | --- |
| `GET /api/vendas/mostruario/?filial=` | `vendas_comissoes` | adm, gerente, vendedor | cartões, textos, `vitrine` (faixa) e `acoes` por cartão |
| `POST /api/vendas/mostruario/pdf/` | `vendas_comissoes` | adm, gerente, vendedor | `{veiculos: [ids]}` → `application/pdf` |
| `POST /api/vendas/mostruario/selecao/` | `vitrine` | adm, gerente, vendedor | `{veiculos: [ids]}` → 201 com o link e a mensagem |
| `POST /api/vendas/vitrine/veiculos/{id}/no-site/` | `vitrine` | adm, gerente (filiais dele) | `{no_site: bool}` → o cartão |
| `POST /api/vendas/vitrine/veiculos/{id}/destacar/` | `vitrine` | adm, gerente (filiais dele) | → o mostruário inteiro (dois cartões mudam) |
| `GET /api/vendas/vitrine/` | `vitrine` | adm, gerente | a configuração e as filiais ativas para escolher |
| `PATCH /api/vendas/vitrine/` | `vitrine` | adm, gerente | os textos, o WhatsApp e a filial exibida |
| `POST /api/vendas/vitrine/publicacao/` | `vitrine` | adm, gerente | `{publicada: bool}` → a faixa |

- **Filial (`USR-07`):** o mostruário filtra por `X-Filial` e `?filial=` como o resumo de vendas (`_filiais` de `api/fase_1c.py`). PDF e seleção só aceitam veículos do escopo (fora dele, 404, como os outros detalhes). "No site" e "Destacar" de veículo de outra filial: 403 (`VEN-22`, "Filial dos controles"). Configuração e publicação são da empresa: sem filtro de filial.
- **Vendedor:** a API não manda `vitrine`, `no_site`, `destaque` nem as ações de controle; as rotas `/api/vendas/vitrine/...` dão 403. Financeiro e vistoriador: 403 em todas (`VEN-20`).
- **Link de um veículo:** não tem rota. O `GET` do mostruário traz, para quem tem o recurso, `acoes.enviar_link = {permitido, motivo, link}` em cada cartão: `link` só com a vitrine publicada e o veículo no site; senão `permitido: false` com "A vitrine está fora do ar." ou "Este veículo não está no site.". Nada é gravado (`VEN-21`). A tela copia `link` e mostra "Link copiado: <link>".
- **Link de vários:** a rota leva os escolhidos, fica com os que estão no site e devolve `link`, `levados`, `fora` e a `mensagem` pronta ("Link copiado com 3 veículos. 2 escolhidos não estão no site e ficaram fora."). Nenhum no site: 409 `VEN-21` "Nenhum dos escolhidos está no site."; vitrine fora do ar: 409 `VEN-21` "A vitrine está fora do ar.". O `GET` também manda, por cartão, `vitrine.no_site`, para a tela travar o botão antes de pedir (o 409 é a garantia).
- **Mostrar ao cliente:** não tem rota nova. A tela usa `GET /api/veiculos/{id}/fotos/` (ADR 0036, visível aos três perfis), capa primeiro, e os dados do cartão. Nada é gravado.
- **Os números da faixa** (`aparecem`, `total`, `contatos_7_dias`) e o texto dela vêm da API. `contatos_7_dias` sai de `vendas.selectors.contatos_da_vitrine(desde)`, que devolve 0 até a T-483 criar o interessado pela vitrine (`VEN-22`, ponto T-418 · 9).
- **O que nunca sai** nestas rotas, para nenhum perfil: valor de compra, custo, margem, referência FIPE (`VEN-20`, `VEI-13`, `VEI-20`). O serializer do cartão é próprio, com lista fechada de campos, e não herda o da Frota.

### 7. Sem o Completo e saindo dele (`VEN-23`)

- **Sem o recurso `vitrine`**, o `GET` do mostruário não manda `vitrine` nem `acoes.enviar_link`, `acoes.no_site`, `acoes.destacar`, e as rotas da vitrine dão 403 `PLT-12`. O mostruário e o PDF funcionam iguais. Como o Completo não é vendido na fase 1, é assim para todas as empresas até a T-378.
- **Saindo do Completo** (`PLT-04`): nada é apagado nem gravado. `ConfiguracaoVitrine`, `VeiculoNaVitrine` e `SelecaoVitrine` ficam como estão; o estado efetivo cai para "fora do ar" porque o recurso saiu, e a T-483 responde 404 na página pública. **Voltando ao Completo**, a faixa mostra o mesmo `publicada`, os mesmos "No site", o mesmo destaque e a mesma configuração (`CA-418-19`). Não precisa de pendência do downgrade (ADR 0024, item 6): não há nada para o cliente decidir antes de descer.
- O veículo que sai de `a_venda` enquanto a empresa está fora do Completo continua saindo do site e perdendo o destaque (o assinante do item 4 roda em qualquer plano): a regra do veículo vale sempre, e o que volta é só o que ainda estava à venda.

### 8. PDF de um ou de vários (`VEN-21`)

- `vendas/folheto.py` monta o HTML (uma página por veículo, na ordem pedida, que é a do mostruário) e chama `contratos.pdf.gerar`. Conteúdo fechado pela decisão do dono: logo e nome da empresa, capa e até 3 outras fotos da galeria (ordem da galeria), marca e modelo, ano do modelo, km, cor, "Placa final …1A07" (os 4 últimos caracteres), preço, endereço e telefone da filial exibida (item 3). Sem foto, a página sai sem foto. Nunca custo, compra, margem nem FIPE. O mesmo PDF com ou sem a vitrine.
- **Marca:** `pdf.Marca(nome, cor, logo)` a partir de `empresas.selectors.marca()` e `logo()`. Hoje `pdf.Marca` só aceita logo SVG; o backend estende para o PNG da marca entrar pelo mesmo `buscador` (endereço interno). É o primeiro PDF com o logo da locadora; os outros continuam como estão.
- **Fotos reduzidas na hora** (o ponto que a ADR 0036 deixou para a T-418 medir): cada foto vai ao PDF reduzida em memória pelo Pillow, no máximo 1600 px no lado maior, JPEG qualidade 80. Nada é gravado, a foto guardada não muda, e "Baixar" da ficha segue entregando o original. Miniatura persistida só se a medição do backend (12 veículos com 4 fotos de 10 MB) passar de 20 s; aí vira tarefa própria, num campo à parte, como a ADR 0036 já previa.
- **Síncrono, por `POST`.** O PDF volta na própria resposta (`Content-Disposition: attachment; filename="veiculos-a-venda.pdf"` ou `"<marca>-<modelo>-<placa final>.pdf"` para um só, `Cache-Control: no-store`), dentro dos 60 s do proxy para `POST`. Nada é gravado: não há arquivo no armazenamento, não há versão, não há evento (`CA-418-17`). A mensagem pronta ("PDF de Honda Biz 125 (PVE-1A07) baixado." ou "PDF com 3 veículos baixado.") vai no cabeçalho `Giro-Mensagem`, codificado por `urllib.parse.quote`; a tela decodifica e mostra.
- Lista vazia: 400 no campo `veiculos` ("Escolha ao menos um veículo."). Veículo fora do escopo ou que saiu de `a_venda`: 404 com o veículo, para a tela recarregar o mostruário.

### 9. Auditoria (`AUD-01`)

Ações em `vendas` (objeto `VeiculoNaVitrine` ou `ConfiguracaoVitrine`), com formatador registrado para o texto da regra:

| Ação | `resumo` | `detalhe` |
| --- | --- | --- |
| `vitrine.ligar` / `vitrine.desligar` | Ligou a vitrine / Desligou a vitrine | |
| `vitrine.colocar_no_site` / `vitrine.tirar_do_site` | Colocou PVE-1A07 no site / Tirou PVE-1A07 do site | com destaque: "e tirou o destaque" |
| `vitrine.destacar` | Destacou PVF-2B18 no lugar de PVE-1A07 (ou "Destacou PVF-2B18", sem destaque anterior) | "e colocou no site", quando ligou junto |
| `vitrine.configurar` | Mudou a configuração da vitrine | cada campo, antes e depois |
| `vitrine.saiu_do_site` | PVF-2B18 saiu do site (ator Sistema) | o status novo do veículo |

O suporte (`PLT-07`) aparece como ator do suporte, como nas outras ações. "Mostrar ao cliente", PDF e link não gravam evento.

### 10. Casos de fora das regras, combinados com o Produto (30 nov 2026)

Padrão A confirmado pelo Produto sem levar ao dono, escrito em `VEN-21` e `VEN-22` e nos critérios CA-418-21 a 23 (PR #708 do Produto).

1. **Suporte Giro** (`PLT-07`): com "ver e editar", muda "No site", "Destacar", a chave e a configuração (auditado como suporte), mostra ao cliente e baixa PDF; não copia link para o cliente: a seleção dá 403 `PLT-07` "No modo suporte você não gera link para o cliente.", e o `GET` manda `acoes.enviar_link.permitido = false` com o mesmo texto. Como na locação e na venda. Com "só ver", não muda nada (403 nas escritas, como hoje).
2. **Filial exibida desativada** (`FIL-06`): a vitrine não impede a desativação. Enquanto inativa, a vitrine e o PDF usam a matriz, e "Configurar vitrine" mostra a matriz escolhida. Nada é gravado sozinho: o campo segue com a filial, e ao reativá-la ela volta.
3. **Destaque com duas filiais:** o gerente da Filial A pode destacar um veículo da A quando o destaque atual é de outra filial; o destaque anterior sai, com o evento "Destacou X no lugar de Y". O destaque é da empresa.

### 11. Fronteira com a T-483 (site público)

O que esta ADR entrega pronto para a T-483:

- Os dados: `ConfiguracaoVitrine` (textos, WhatsApp, `mostrar_km_revisoes`, filial exibida), `VeiculoNaVitrine` (`no_site`, `destaque`, `codigo`), `SelecaoVitrine`, o recurso `vitrine` e o estado efetivo (item 3).
- Os endereços já copiados pelos vendedores: `/vitrine/<prefixo>-<código>` e `/vitrine/selecao/<código>`, montados por `vendas.vitrine.link_do_veiculo(v)` e `link_da_selecao(s)` com o host do domínio principal da empresa (`contratos.selectors.marca_e_host`). Até a T-483, esses endereços abrem a página de "não encontrada" do Next: é o esperado, porque nenhuma empresa tem o Completo na fase 1.
- `selectors.veiculos_no_site()` (os `a_venda` com `no_site`, com a vitrine efetivamente publicada) e `selectors.contatos_da_vitrine(desde)` (0 até lá).

O que fica para a ADR da T-483: a rota pública e o resolvedor do código (o prefixo é livre, item 3), o que o site mostra de cada veículo (inclusive a conta das revisões, `VEN-22`, ponto T-418 · 7), cache e invalidação quando "No site", destaque, configuração ou status mudam, SEO e `robots`, as fotos públicas (a galeria é privada, ADR 0036: a página pública precisa de URL assinada ou de cópia pública reduzida), o formulário de contato com limite e anti-robô, a criação do interessado e a origem dele em `Venda`, e a revisão da segurança. A T-483 não muda o modelo daqui sem ADR nova.

## Alternativas consideradas

- **Marcas da vitrine como colunas em `veiculos.Veiculo`.** Mais simples de ler na Frota, mas põe dado de vendas e de plano no model central, faria `veiculos` cuidar do destaque único e da configuração, e cada migração da vitrine mexeria na tabela mais lida do sistema. Recusada.
- **Linha de `VeiculoNaVitrine` criada na entrada em `a_venda`.** Precisaria de um evento de entrada e de criar linhas para veículos que nunca vão ao site. Recusada: sem linha já significa desligado.
- **Placa ou `id` no endereço.** Recusada pela decisão do dono (ponto T-418 · 2): a placa se expõe e o número revela o tamanho da frota.
- **Token com hash, como o recibo e a proposta (S-15).** O conteúdo é público e sem dado pessoal; o código só precisa ser imprevisível o bastante para não listar o estoque por varredura. O hash impediria a API de remontar o link de um veículo, que é copiado várias vezes.
- **PDF por tarefa Celery com aviso quando pronto.** Mais robusto para muitos veículos, mas o vendedor está com o cliente na frente; com as fotos reduzidas o síncrono cabe no tempo. Fica como saída se a medição do item 8 falhar.
- **Desligar `publicada` no downgrade.** Exigiria lembrar o valor anterior para voltar como estava (`VEN-23`). O estado efetivo calculado dispensa isso.

## Consequências

- `veiculos.services.transicionar` publica um evento a mais; os testes de `veiculos` isolados seguem passando (sem assinante, nada acontece).
- Três tabelas e um recurso de plano novos; a migração de `plataforma` precisa rodar antes da de `vendas` em qualquer ambiente (sem dependência entre elas, mas o recurso precisa existir para a vitrine abrir).
- O primeiro PDF com o logo da locadora estende `contratos.pdf.Marca`; quem usa só o nome não muda.
- O tempo do PDF de vários é o ponto a medir; o backend registra o número no PR.
- Endereços públicos passam a ser copiados antes de a página existir. Mudar o formato depois só é possível no prefixo (o código no fim é o que vale).

## Divisão em tarefas

| # | Agente | O quê | Depende de |
| --- | --- | --- | --- |
| 1 | Backend | Recurso `vitrine` e migração do Completo; modelos `ConfiguracaoVitrine`, `VeiculoNaVitrine`, `SelecaoVitrine` com as restrições; evento `veiculos.saiu_da_venda` e o assinante; `vendas/vitrine.py` (serviços, auditoria, formatadores); rotas do item 6 com perfis, filial, plano e suporte; seed do caso "Veículos à venda em 07 out" (galeria do PVE-1A07 e do PVF-2B18, configuração e marcas da vitrine); OpenAPI e `npm run api:gerar`; testes `test_ven_20_*` a `test_ven_23_*` | esta ADR |
| 2 | Backend | PDF (`vendas/folheto.py`): logo PNG em `pdf.Marca`, fotos reduzidas, cabeçalho `Giro-Mensagem`; medição de 12 veículos com 4 fotos no PR | 1 (pode ir no mesmo PR) |
| 3 | Frontend | Tela `(empresa)/vendas/veiculos` desktop e celular pelas telas de referência: cartões, "Mostrar ao cliente" com o visualizador da galeria, PDF de um e de vários, escolher vários, "Enviar link" de um e de vários, faixa, chave, "No site", "Destacar", "Configurar vitrine"; tudo pelo que a API manda; item no menu Vendas | 1 e 2 mesclados (o cliente tipado) |
| 4 | QA | CA-418-01 a 20 no seed (Profissional e Completo pelo caso "Mudança de plano" (a)), E2E do PDF e do link, conferência a 1440 e 390 px | 3 |
| 5 | Segurança | Revisão curta: códigos públicos, escopo de filial e perfil nas rotas, PDF sem custo nem placa inteira | 1 e 2 (em paralelo ao 3) |

Backend 1 e 2 cabem num PR só, se o Backend preferir. A T-483 começa depois do 1 mesclado.
