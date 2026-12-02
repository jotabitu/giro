# Revisão de segurança: T-483 "Site público da vitrine", backend (01 dez 2026)

Item 5 da divisão da ADR 0045, primeira passada. Escopo: o backend do #731, já na `develop` (a1c8645d): `apps/vendas/vitrine_publica.py`, `apps/vendas/api/vitrine_publica.py`, o bloco do site em `vendas/services.py` e `vendas/selectors.py`, `veiculos/fotos.py`, `comum/limites.py`, `comum/arquivos.py`. Regras `VEN-24` a `VEN-28`, `PLT-07`, `PLT-12`, `USR-07`, `USR-08`, `AUD-01`, `AUD-05`, `AUD-06`. As páginas do Next (escape no HTML e nas `meta`, `X-Robots-Tag`, conferência do host, repasse do IP) ficam para a segunda passada, depois do PR do Frontend.

Sondas reais na pilha local (`docker compose -p giro`, Moto Rápida no Completo, `pedalada` como segunda empresa), descritas em "Como foi sondado". Nenhum código foi mudado.

## Achados

| # | Severidade | Achado | Para |
| --- | --- | --- | --- |
| S1 | Média | O dado do visitante não tem caminho de exclusão (`AUD-06`), e o aviso do formulário promete a exclusão | Produto e Backend |
| S2 | Baixa | Caractere NUL no código ou no nome responde 500, fora do 404 único | Backend |
| S3 | Baixa | O nome do formulário aceita qualquer texto e vai igual ao aviso do sino de toda a equipe | Backend |
| S4 | Baixa | O envio verdadeiro demora o dobro do repetido e do robô (oráculo de tempo) | Backend |
| S5 | Baixa | `cabecalho/` mostra razão social e CNPJ de qualquer empresa, mesmo sem site | Backend |
| S6 | Baixa (regra) | O vendedor marca como perdida a venda do site sem assumir | Produto |
| I1 a I6 | Info | Requisitos para a segunda passada e para ligar em produção | Frontend, DevOps, Backend |

Nenhum achado alto. Os nove pontos da T-418 estão atendidos no backend (seção "Conferido sem achado").

### S1 (média): o dado do visitante não tem caminho de exclusão

O formulário diz ao visitante "Para pedir a correção ou a exclusão, fale com a loja pelo telefone ..." (`formulario.aviso`, `vitrine_publica.py:375`). Mas a loja não tem como apagar o que o formulário grava:

- **Visitante sem cadastro** (caso 1 da ADR): o nome e o celular ficam em `Venda.interessado_nome` e `interessado_celular`. A anonimização do titular (`clientes/titular.py:215`, `AUD-06`) é por `Cliente`, e não existe ação que limpe esses campos numa venda. Venda perdida continua com eles para sempre ("nada é apagado sozinho por tempo", `VEN-28`).
- **Visitante que já é cliente:** a anonimização troca o nome do cliente, mas não toca `Venda.nome_no_site` (o nome digitado).
- **Aviso no sino:** o título leva o nome digitado e o celular formatado ("Novo contato pelo site: Carla Souza quer o Honda Biz 125 (PVE-1A07). WhatsApp (85) 98888-1234.", `services.py`, `_avisar_contato`), um por destinatário. Nenhuma anonimização alcança `notificacoes.Notificacao`.

O cuidado da ADR (item 9, "o evento não copia o nome nem o celular") foi seguido, e a sonda confirma: o evento `venda.criar_pelo_site` não tem nem um nem outro. O problema é o resto. A lacuna do interessado rápido do balcão (`VEN-14`) já existia, mas agora vem da internet, de qualquer pessoa, com a promessa de exclusão escrita na tela.

- **Reprodução:** envie o formulário com um celular sem cadastro. Depois procure, como administrador, um jeito de apagar ou anonimizar o nome e o celular da venda criada e do aviso. Não há.
- **Sugestão:** o Produto decide o desenho (pode ser uma "anonimizar o interessado" na venda, para o administrador, com motivo, como a `AUD-06`). O Backend estende a anonimização do titular a `Venda.nome_no_site` das vendas do cliente e, nas duas ações, reescreve o título dos avisos com a chave `contato-site-<id>` (por exemplo, "Novo contato pelo site: Honda Biz 125 (PVE-1A07)."). Se o Produto preferir não mexer nos avisos, outra saída é tirar o nome e o celular do título e deixar só o link da venda, o que pede mudança na `VEN-28`. **Resolver antes de ligar o site em produção**, porque o texto da tela promete a exclusão.

### S2 (baixa): NUL no código ou no nome responde 500

O PostgreSQL não aceita o caractere NUL num texto, e o psycopg levanta `ValueError` antes da consulta. Nenhuma rota pública trata isso:

| Pedido | Resposta |
| --- | --- |
| `GET /api/publico/vitrine/veiculos/ab%00cd/` | 500 (`vitrine_publica.py:421`) |
| `GET /api/publico/vitrine/selecoes/ab%00/` | 500 (`vitrine_publica.py:442`) |
| `GET /api/publico/vitrine/veiculos/ab%00/fotos/1/cartao/` | 500 (mesmo resolvedor) |
| `POST /contatos/` com `"veiculo": "r3t8\u0000"` | 500 (`vitrine_publica.py:678`) |
| `POST /contatos/` com `"nome": "Carla\u0000"` | 500 no `venda.save()` (`criar_interessado_do_site`), depois de o nonce já ter sido gravado (`vitrine_publica.py:701`) |

Não vaza dado (em produção o 500 é genérico), mas quebra o "404 único" da ADR (item 4: "formato inválido vai à API como qualquer outro e volta 'não encontrada'"), gera um evento no Sentry a cada pedido (até 120 por minuto por IP) e, no contato, queima a marca de quem enviou.

- **Sugestão:** no resolvedor, troque o código que não for do alfabeto dos códigos públicos (`[a-z0-9]`, até 20) por um valor que nunca existe (string vazia) e siga com as mesmas consultas, para não criar ramo que sai mais cedo nem consulta a menos. Em `validar` (`vitrine_publica.py:617`), recuse o nome com caractere de controle (S3) e trate `veiculo` do mesmo jeito do resolvedor. Teste com `\x00` nas quatro rotas, conferindo o mesmo corpo e cabeçalhos do 404.

### S3 (baixa): nome livre no aviso do sino

`validar` só confere o nome vazio e o tamanho (80). A sonda gravou `"Carla‮\nLigue (11) 90000-0000"` (com o caractere que inverte a direção do texto e uma quebra de linha): 201, a venda nasceu com esse `nome_no_site` e quatro avisos saíram com ele no título, para o gerente, a vendedora e os dois administradores. Qualquer pessoa na internet escreve, então, uma frase de até 80 caracteres no sino de toda a equipe, com aparência de instrução ("Ligue ...", um link, um número trocado). Com os limites, são até 100 por hora por empresa.

- **Sugestão:** em `validar`, normalize para NFC, recuse caracteres das categorias `Cc`, `Cf`, `Zl` e `Zp` com "Digite seu nome.", junte espaços repetidos e, se o Produto concordar, aceite só letras, espaço, apóstrofo, hífen e ponto. Na segunda passada confiro que o sino e a venda mostram o nome como texto (sem `dangerouslySetInnerHTML`).

### S4 (baixa): o tempo conta quem já é interessado

A ADR (item 9) pede que o sucesso falso tenha "o mesmo corpo, status e tempo da verdadeira", e a `VEN-27` diz que o repetido responde igual "para o site não contar quem já é cliente". Corpo e status são iguais. O tempo não é, porque só o envio verdadeiro grava a venda, o evento e agenda o aviso. Medida na pilha local, 4 rodadas de cada, com a marca válida e os limites zerados:

| Caso | Tempo |
| --- | --- |
| verdadeiro (cria a venda) | 58 a 70 ms |
| repetido (mesmo celular e veículo) | 30 a 44 ms |
| robô (isca preenchida) | 29 a 36 ms |

Com isso, quem manda o formulário com o celular de outra pessoa e um veículo descobre se ela já negocia aquele veículo, e o robô descobre que foi pego. O alcance é pequeno: o limite por número (3 por dia) e por IP (5 por hora) segura a repetição, e a sondagem de um número que não é repetido cria uma venda de verdade e avisa a equipe.

- **Sugestão:** na view (`api/vitrine_publica.py:299`), um piso de tempo para todo 201 (por exemplo, responder só depois de 150 ms desde o início do pedido, com `time.sleep` do que faltar), ou passar a criação da venda, o evento e o aviso para uma tarefa Celery depois das conferências, devolvendo o 201 sem esperar. O piso é mais simples e não muda nada do contrato.

### S5 (baixa): razão social e CNPJ de qualquer empresa

`GET /api/publico/vitrine/cabecalho/` não passa pelo resolvedor e responde 200 em toda empresa que não está cancelada, com `empresa.rodape` = razão social e CNPJ. Na sonda, a `pedalada` (sem site) respondeu `{"aberta": false, "empresa": {..., "rodape": "Pedalada Motos Ltda · CNPJ 30.001.111/0001-83"}}`. Até aqui, a única rota pública por subdomínio (`/api/marca/`) dava só o nome de exibição, o logo e as cores. Agora dá para listar subdomínios e montar a relação de clientes do Giro com o CNPJ de cada um.

- **Sugestão:** em `cabecalho()` (`vitrine_publica.py:465`), mandar `rodape` só com `aberta`, e `null` fechada. A "não encontrada" da `VEN-24` leva só o logo e o nome. O Frontend trata o `null`.

### S6 (baixa, regra): perder a venda do site sem assumir

`pode_mexer` (`services.py:326`) e `_exigir_mexer` agora deixam o vendedor agir em qualquer venda do site sem vendedor da filial dele. Editar, enviar a proposta, registrar a resposta e pedir desconto gravam quem agiu como vendedor (`_assumir_ao_agir`), mas `perder` (`services.py:1075`, e `pode_perder` na linha 1063) não grava. Então qualquer vendedor da filial marca como perdida, com um motivo qualquer, um contato que ainda não é de ninguém, e a venda fica perdida sem vendedor. A auditoria grava quem foi, mas a regra diz que "o vendedor perde as próprias vendas" (`VEN-13`, decisão do dono de 18 nov 2026). A ADR (item 12) fala de "a primeira ação que edita a venda (salvar proposta, pedir aprovação)" e não cita o perder.

- **Pergunta ao Produto:** o vendedor pode perder uma venda do site que não assumiu? Se não, `pode_perder` pede `venda.vendedor_id == usuario.pk` para o vendedor (gerente e administrador seguem perdendo as da filial). Se sim, `perder` chama `_assumir_ao_agir` como as outras quatro.

### Info, para a segunda passada e para ligar em produção

- **I1 (Frontend, segunda passada): o IP do visitante nas páginas.** Em produção todos os contêineres estão na rede `172.30.0.0/24`, que é o `GIRO_REDES_PROXY`; o Next é, portanto, proxy confiável. O middleware do Next (`frontend/src/middleware.ts:13`) só apaga o `X-Forwarded-For` em `/api/`, então nas páginas `/vitrine` o servidor lê o que o nginx gravou (`$remote_addr`). Se `src/lib/vitrine/servidor.ts` não repassar esse cabeçalho, o Django recebe `REMOTE_ADDR` = o contêiner do Next com o `X-Forwarded-For` vazio, `ip_do_cliente` devolve o IP do Next (`comum/rede.py:47`), e todos os visitantes de todas as empresas dividem o mesmo limite de 120 páginas por minuto: o site cai com pouco movimento. Na segunda passada confiro o repasse (só o `X-Forwarded-For` e o `X-Forwarded-Host`, nada de cookie nem `Authorization`), a conferência do host antes da chamada e um teste que prove que dois IPs não dividem o limite.
- **I2 (DevOps):** a zona `giro_vitrine` e as `location /vitrine` e `/api/publico/vitrine/` do item 9 ainda não estão em `infra/proxy/`. Hoje `/api/publico/vitrine/` cai no `location /api/` genérico, sem limite na borda.
- **I3 (Backend, antes de ligar):** o p95 com 100 veículos ficou pendente por decisão do dono. Sem a medida, a única defesa contra uma vitrine pesada é o limite por IP. O número de consultas é fixo (teste do #731, e a sonda não viu diferença de tempo entre os casos de 404), mas a página do veículo monta `formulario` com todos os veículos do site (`_montar(_no_site())`, `vitrine_publica.py:525`), então ela também cresce com a frota. Medir antes de ligar em produção.
- **I4 (Backend e DevOps): o teto da empresa.** Com IPs trocando, o limite de 100 envios por hora por empresa deixa passar até 2.400 vendas falsas por dia, cada uma com aviso para a equipe, e também deixa um robô calar o formulário da locadora por uma hora. Os números foram combinados e estão na ADR. Sugiro um aviso no Sentry quando o limite da empresa estourar e rever as taxas com os dados dos primeiros meses.
- **I5 (Backend):** a chave do limite por número é `sha256(schema:número)` sem segredo (`comum/limites.py`, `VitrineContatoPorWhatsappDia`). Com 11 dígitos, quem lê o Redis acha o número pela força bruta em pouco tempo. Um HMAC com a `SECRET_KEY` resolve; o mesmo vale para o `_PorEmail`, que já existia.
- **I6 (Backend):** o texto da autorização gravado no evento é montado de novo no envio (`autorizacao(_contexto(configuracao))`, `vitrine_publica.py:710`), e não é o que estava na tela. Se o nome de exibição mudar entre abrir a página e enviar, o evento grava o texto novo. Para gravar o exato, o hash do texto mostrado pode ir dentro da marca assinada.

## Conferido sem achado

**Os nove pontos da T-418 (ADR 0045, item 14):**

1. **Limite por IP nas páginas:** `VitrinePaginaPorIP` (120/min) nas cinco rotas de leitura e `VitrineFotoPorIP` (600/min) na foto, por `chave_do_ip` (IPv6 pelo /64). Na sonda, o `X-Forwarded-For` de quem não é proxy confiável foi ignorado. A borda no nginx está no I2 e o repasse do Next no I1.
2. **404 único:** código inexistente, de 1 caractere, de 300 caracteres, com acento e emoji, posição 0 e 99 da foto, tamanho inválido e veículo com "No site" desligado responderam o mesmo `404 {"codigo":"nao_encontrada","aberta":true}`, com os mesmos cabeçalhos (`Cache-Control: no-store`, `Vary: Accept`, `Allow`, `nosniff`, `X-Frame-Options`), byte a byte. Tempo (25 pedidos por caso): inexistente 60,3 ms, formato inválido 60,2 ms, fora do site 63,8 ms, inexistente de novo 63,8 ms de mediana, dentro do ruído. A exceção é o NUL (S2).
3. **Só o código identifica:** as rotas recebem só o código; o prefixo não chega ao Django. Placa e `pk` não entram no caminho.
4. **Lista fechada:** serializers próprios, sem herança de outros. A resposta do veículo não tem `id`, placa inteira, chassi, Renavam, compra, custo, margem, FIPE, dias em estoque nem filial do veículo; a placa sai só com os 4 últimos. As revisões saem só como texto.
5. **Fotos:** `_imagem_limpa` testada com um JPEG de 3000 × 2000 com EXIF (orientação, fabricante, software, GPS), XMP, ICC e comentário: as duas variantes saem sem nenhum deles, com a rotação aplicada (427 × 640). Um PNG com `tEXt` e alfa sai RGB e sem o texto. O limite de pixels é conferido antes de decodificar. A rota de foto responde 302 para a variante (nunca o original), com a URL assinada valendo 119 s no momento da sonda, e o objeto é servido com `nosniff`. A posição é a pública (1 = capa), não o `pk`. Só a galeria ativa entra (`fotos_da_galeria`).
6. **Textos livres como texto:** a API devolve etiqueta, título e texto de apoio como texto puro, sem HTML. O escape no HTML e nas `meta` fica para a segunda passada.
7. **Sem cache:** `Cache-Control: no-store` em todo 200, 302, 404 e 429 das rotas públicas; a API não usa o Redis para os dados da vitrine. Desligar o "No site" tirou o veículo do ar no pedido seguinte.
8. **Seleção:** `metadados.indexar = false` e `canonico = null` na seleção. O `X-Robots-Tag` é do Next (segunda passada).
9. **Formulário de contato:** abaixo.

**Contato (`VEN-27`, `VEN-28`, ADR 0045, item 9):**

- **Ordem:** com a vitrine fechada, `VitrineAbertaOu404` responde o 404 antes dos limites (sonda na `pedalada`). Depois: limites por IP e por número (DRF), campos, marca e isca, limite da empresa (só quem passou no anti-robô), trava do veículo, "aberta", repetido, cliente pelo celular, venda e aviso, como a ADR pede.
- **Marca:** assinada com o sal `vitrine-contato:<schema>`. Uma marca assinada com o sal da `pedalada` foi recusada na Moto Rápida com 400 no campo `marca`. O nonce é gravado com `cache.add` (SET NX no Redis, que é compartilhado entre os workers) e vale 24 h; a mesma marca usada de novo virou robô (201, nada gravado). Dois envios simultâneos com o mesmo nonce: o segundo cai no `cache.add` depois da trava do veículo e não cria nada.
- **Robô:** menos de 3 s, isca preenchida e nonce repetido responderam o 201 com a mensagem de sempre e não gravaram venda, evento nem aviso. O limite da empresa não conta o robô.
- **Limites:** o 6º envio na hora pelo mesmo IP e o 4º no dia com o mesmo número responderam 429 com o texto da regra; a chave do número é a mesma para "85 97777-0200" e "85977770200" (só dígitos), e o número nunca fica em claro no Redis (ver I5).
- **Repetido:** mesmo celular e veículo com venda em andamento, de qualquer origem: 201 sem venda, sem evento, sem aviso (fora o tempo, S4). A trava do veículo impede duas vendas por envios simultâneos.
- **Autorização e auditoria:** `autorizo` tem que ser `true` em JSON (texto `"true"` é recusado). O evento `venda.criar_pelo_site` saiu em nome do Sistema, com o IP e o aparelho do pedido, a origem "Formulário do site", o texto da autorização e o sha256 dele, a referência ao cliente e o veículo, **sem o nome e sem o celular**. `nome_no_site` está entre os campos mascarados da auditoria (`Venda.CAMPOS_AUDITORIA["mascarar"]`).
- **Aviso no sino:** no `on_commit`, em `tenant_context`, para os vendedores e gerentes ativos da filial do veículo e os administradores ativos, sem repetir (na sonda, 4 avisos: gerente, vendedora e dois administradores), com a chave `contato-site-<id>`. O texto é o da `VEN-28` (ver S1 e S3).
- **Isolamento:** o código do veículo da Moto Rápida no host da `pedalada` dá o 404 único, e o `POST` de contato lá dá 404 antes de ler o corpo. Assinatura, nonce, limites e consultas são todos do schema do host. A tarefa `gerar_variantes_da_foto` é por empresa (`tarefa_de_empresa`).
- **CSRF e CORS:** a rota não tem autenticação, então não há sessão a forjar; o `POST` que outro site mandaria sem preflight (formulário) chega como `form-urlencoded` e é recusado na validação.

**Assumir, agir sem assumir e trocar vendedor (`VEN-28`, ADR 0045, item 12):**

- A vendedora vê as vendas do site sem vendedor da filial dela, com `acoes.assumir.permitido`. O vistoriador recebe 403 no assumir.
- A vendedora assumiu (200, evento `venda.assumir` com o vendedor antes vazio e depois "Bruna Alves", com IP). O gerente, em seguida, recebeu 409 `VEN-28` "Esta venda já foi assumida por Bruna Alves." A trava é `select_for_update` na venda.
- Agir sem assumir com uma ação recusada (resposta numa venda em `interessado`, 409 de transição): a transação voltou inteira e a venda seguiu sem vendedor.
- Trocar vendedor: a vendedora recebe 403; o gerente recebe 400 para id inexistente, para a financeira (não vende) e para `true` no lugar do id. Só entra pessoa ativa da filial que vende (`pessoas_da_filial`).
- **Suporte (`PLT-07`):** `AssumirView` tem `suporte_proibido` com a mensagem "No modo suporte você não assume a venda.", e o agir sem assumir recusa o suporte com o mesmo 403 (`_assumir_ao_agir`). Conferido no código e no `test_ven_28_suporte_nao_assume`; não sondei ao vivo, porque o acesso de suporte pede as duas etapas da plataforma. Com "ver e editar", o suporte troca o vendedor por uma pessoa da filial (o `AtorSuporte` tem perfil de administrador), o que segue a `PLT-07` (o suporte edita, e a auditoria grava o suporte como autor).

**Os dois pontos que o Backend 2 pediu:**

- **(a) Plano dentro de `vitrine_aberta()`:** correto e necessário. O `ModuloDoPlanoOu404` levanta `Http404` na permissão, antes do resolvedor, com o corpo padrão do Django e menos consultas: seria o oráculo que a ADR proíbe. Com o plano no resolvedor, a `pedalada` (fechada) respondeu o mesmo corpo e cabeçalhos do 404 de código inexistente, só com `aberta: false`, que é público. O `recurso_do_plano` segue declarado para o `test_plt_12_rotas_por_recurso`. Nenhum middleware ou permissão padrão cobra o recurso antes (as views trocam `permission_classes` por `AllowAny`).
- **(b) p95 pendente:** sem objeção a deixar para depois, mas tem que ser medido antes de ligar em produção (I3).

## Como foi sondado

Pilha local `docker compose -p giro` com a cópia principal em a1c8645d. As migrações `veiculos.0016` e `vendas.0005` ainda não estavam aplicadas no banco de desenvolvimento (as rotas davam 500); rodei `migrate_schemas --shared` e `migrar_empresas` (o `make migrate`), `seed_moto_rapida` e `gerar_variantes_das_fotos motorapida` (54 fotos). Scripts fora do repositório, com `requests`:

- tempo da "não encontrada" entre os casos, desligando e religando o "No site" do PVF-2B18 pelo gerente;
- contato: robô (menos de 3 s, isca, nonce repetido), marca de outra empresa, verdadeiro, repetido, NUL, nome com controle, `form-urlencoded`, limites por IP e por número, zerando as chaves `throttle_vitrine_contato*` do Redis entre os passos;
- tempo do contato verdadeiro, repetido e robô, 4 rodadas;
- assumir, agir sem assumir, trocar vendedor e isolamento na `pedalada`;
- variantes de foto pelo `manage.py shell` (JPEG com EXIF, GPS, XMP, ICC e comentário; PNG com `tEXt`) e a URL assinada real.

**O que ficou no banco de desenvolvimento da Moto Rápida:** as vendas VEN-0005 a VEN-0010 (nascidas do formulário, nomes "Teste Sonda", "Sonda Tempo" e o do S3), com os avisos no sino; a VEN-0005 assumida pela Bruna. O "No site" do PVF-2B18 voltou ligado. As chaves de limite do contato foram zeradas no fim.

Este PR não muda código nem teste.
