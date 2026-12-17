# Memória do Giro

Histórico e contexto do projeto, consultado sob demanda. Regras fixas ficam no `CLAUDE.md`. Entradas mais recentes primeiro; nada aqui é apagado (ver "Manutenção da Memória" no `CLAUDE.md`).

## Decisões de Design

### [2026-12-16] Demandas do Giro no painel, ligadas ao GitHub (T-543, PLT-24 a PLT-28)
- Pedido do dono para gerenciar o trabalho da equipe, pelas telas `Plat-Demanda-Nova` e `Plat-Demanda-Detalhe`. Models `Demanda` (`DEM-001`), `ComentarioDaDemanda`, `CommitDaDemanda`, `VersaoDoApp` e `ConfiguracaoDasDemandas` no app `plataforma` (schema `public`); serviços em `apps/plataforma/demandas.py`, GitHub em `demandas_git.py` e `integracoes/github/` (urllib, só leitura, provedor `falso` nos testes); API em `/api/plataforma/demandas/`; telas em `components/plataforma/demandas/`. Ficou no app `plataforma`, e não num app novo, para não mexer na ordem da ADR 0011.
- **GitHub por leitura periódica, não por webhook:** o painel roda em máquina de desenvolvimento sem endereço público, e webhook pediria segredo e URL exposta. O Beat lê a cada 2 min (10 min sem token: o limite público é 60 consultas por hora por IP, e o repositório tem ~300 branches, 4 páginas por leitura). A leitura só move para a frente e nunca a cancelada; a "Entregue" é o merge que chega à `main` (o pedido original falava em concluir no commit; as telas pedem a entrega no merge). O movimento automático é auditado com o Sistema como autor e o motivo, e a linha do tempo do painel Git sai da auditoria.
- Substitui o "Quadro de tarefas" (`TAR-`, `/quadro`) do mesmo dia, que nunca saiu da branch.
- **Imagens de referência** (`ImagemDaDemanda`): pelo mesmo caminho das fotos de veículo (`arquivos.validar` com `formatos`, `sem_metadados`, `caminho_privado` em `public/plataforma/...`); WebP regravado como PNG porque `sem_metadados` só regrava JPG e PNG. A página relê a demanda a cada minuto e o link assinado muda a cada leitura: a tela guarda o primeiro link de cada imagem até faltar 1 minuto para vencer, para não baixar de novo.
- **Versão do app no lugar da sprint** (pedido do dono, mesmo dia): a equipe trabalha por versão (`0.5.1`), uma em desenvolvimento por vez. O número fica em texto e a ordem é calculada no Python (`VersaoDoApp.ordem`), porque são poucas linhas.
- **Ligação com o GitHub na tela, com o ambiente de reserva:** `ConfiguracaoDasDemandas` (uma linha, token em `CampoCifrado` de segredos com `empresa_id_da_cifra` 0, por não ser de empresa). Sem a linha, valem as `GIRO_GITHUB_*`; o token do ambiente vale quando a tela não tem. `integracoes.github.provedor(repositorio, token)` recebe os dois de quem chama, para a integração não ler model de app. Só o Dono muda (`configurar_github`).

### [2026-12-08] Filial excluída pelo manager, como veículo e cliente (T-537, FIL-07)
- `Filial` ganha `excluido_em`/`excluido_por`; `objects` e `ativos` tiram a excluída, `todas` vê; nome único só entre as não excluídas. O uso que impede vem de contadores `uso_<tipo>` no alvo `filiais.Filial`, sem `recurso=`, um por FK para `Filial` (teste de arquitetura cobra FK nova). A exclusão trava com `FOR UPDATE`; quem grava em filial inativa (edição, feriados, reativar, vitrine) relê por `travar_para_gravar` (`FOR NO KEY UPDATE`); a operação não trava a filial, porque só aceita filial ativa. Contrato em `docs/api/filiais.md`.

### [2026-12-07] Suíte do backend: schema de reserva e seed uma vez por worker (T-526)
- Nos testes, o schema que o `plataforma.banco.criar_schema` cria é uma das 6 reservas (`reserva_t526_N`, migradas de verdade uma vez por sessão no `backend/conftest.py`), renomeada com `ALTER SCHEMA ... RENAME` na transação do teste; o rollback devolve a reserva. O código de produção não muda e o `migrate_schemas` de verdade roda em seguida. Fora disso (alias `migracao`, `SET ROLE`, retomada, reservas esgotadas no teste), segue pelas migrações.
- **Não use o `clone_schema` do django-tenants (`TENANT_BASE_SCHEMA`):** no CI ele levou ~222 s por empresa, contra ~15 s da migração, e deixou a suíte em 2 h 34 min (#792, primeiro commit). O `SET search_path` de função é texto e não acompanha nem cópia nem rename: o conftest reescreve (senão o `auditoria_expurgar` apaga na reserva). Outro nome de schema gravado em texto por migração precisa do mesmo cuidado.
- **Autovacuum desligado nas tabelas confirmadas do banco de teste** (`_sem_autovacuum` no `backend/conftest.py`; a cópia semeada herda). Com as reservas confirmadas, o ANALYZE do autovacuum esperava a transação do teste na linha de `pg_class` (o `GRANT` das concessões) e o `DROP SCHEMA` do AUD-08 esperava o ANALYZE: deadlock intermitente no `test_aud_08_nao_apaga_outra_empresa` (CI da develop, run 47865552617). Tabela nova gravada fora da transação dos testes entra no mesmo desligamento.
- O seed roda uma vez por worker num banco cópia (`<banco>_seed`, `CREATE DATABASE ... TEMPLATE`, fixture `banco_semeado` em `tests/aceitacao/conftest.py`); cada módulo entra nele numa transação que volta. Use `semeado`/`seed` como antes; o `on_commit` do seed é descartado.

### [2026-11-30] Veículo de cada modelo começa em Moto pela API (T-522 B2, ADR 0043)
Na importação, o `tipos` de `GET /api/importacoes/{id}/` já vem com `tipo_veiculo: "moto"` no modelo sem escolha, e "Importar" não trava por isso (IMP-08: "começa em Moto"). A tela mostra o que a API devolve; ela não preenche Moto por conta própria. Migração em `plataforma` (schema público) usa `queryset.update()`, nunca `save()`: o `save()` do `TenantMixin` recusa atualizar a empresa fora do próprio schema. Tipos das rotas que saíram ficam em `frontend/src/lib/api/tipos-legado-precos.ts` até a F2 tirar as telas.

### [2026-11-28] Tipo no veículo e campo antigo fora da auditoria (T-522 B1, ADR 0043)
Moto ou carro é `Veiculo.tipo_veiculo` (sem default); nada lê `veiculo.categoria` fora das locações antigas. Campo de negócio que vira dado antigo sai do retrato da auditoria declarando `FORA_DO_RETRATO = ("campo",)` no model (`comum.auditoria.retrato`). Nos testes, a frota (`tests/aceitacao/frota.py`) não tem categoria: use o grupo da tabela (`criar_veiculo(n, "Urbana 110–125", filial)`, `com_planos_do_grupo`, `frota.grupos`).

### [2026-11-26] Remover arquivo de dado pessoal depois do commit (T-517)
O arquivo que o registro soltou (documento do cliente no excluir e na anonimização, PDF da proposta na troca de cliente) sai por `comum.tasks.apagar_depois_do_commit(caminhos, pastas)`. Ela agenda a tarefa `arquivos_apagar` no `on_commit`, com nova tentativa (12 vezes, de 60 s até 1 h), e a resposta não depende dela. Não chame `arquivos.provedor().apagar` direto depois do `atomic`: com o armazenamento fora do ar, isso dava 500 e deixava o arquivo órfão. Nos testes, envolva a chamada com `django_capture_on_commit_callbacks(execute=True)`.
Quem cria registro ligado ao cliente (locação, venda, conta) chama `clientes.services.travar_para_vincular(cliente_id)` dentro da transação (CLI-13, corrida com o excluir).

### [2026-11-18] Fluxo de venda (ADR 0042, T-501)
- A venda de balcão vira `vendida` sozinha, por evento, quando o contrato de compra e venda está assinado e a entrada paga (`VEN-15`), como a retirada da locação. A entrada nasce na etapa "Assinatura" como `TipoConta.ENTRADA` com `aguarda_retirada = True` (o campo quer dizer "a conta espera o fato que a libera": sem régua, sem multa).
- O funil lê `entrou_proposta_em`, `entrou_negociacao_em` e `vendida_em` (gravados uma vez); a meta é `MetaVenda` por vendedor, filial e mês. Fase 1 em três PRs do backend (1a, 1b, 1c); troca e cancelamento na fase 2; financiamento na fase 3, com outra ADR. A venda da quitação (`VEN-11`) não muda.

### [2026-11-12] Favicon do Giro em todas as abas (T-465)
Favicon: o ícone do Giro aparece em todas as abas do navegador, inclusive no sistema da locadora; é a única exceção ao white label (decisão do dono, 12 nov 2026, T-465).

### [2026-11-09] Menos burocracia no fluxo dos agentes (T-441)
- **Contexto:** cerca de 30% dos commits eram do quadro e do "número do PR"; 366 merges de sincronização vinham em boa parte de conflito no `feito.md`; as regras tinham 309 KB (38% de histórico) e eram leitura obrigatória de toda tarefa.
- **Decisão:** regras divididas por módulo em `docs/regras/` (índice em `docs/regras-de-negocio.md`), com o histórico em `docs/regras/historico.md` e as decisões por data em `docs/regras/decisoes.md`; PR de tarefa não toca em `tarefas/`; o handoff é a descrição do PR (`.github/pull_request_template.md`); `feito.md`, `em-andamento.md` e `handoffs/` congelados (em andamento = PR rascunho); só o orquestrador edita o backlog; dúvidas de regra em `docs/regras/pontos-em-aberto.md`; tarefa pequena feita por um agente só, o **fullstack** (`.claude/agents/fullstack.md`); o `MEMORY.md` guarda só o que vale, e o substituído vai para `docs/memoria-arquivo.md`.
- **Consequências:** os rodapés dos papéis no Maestri precisam ser copiados de novo de `docs/agentes/retomada.md`.

### [2026-10-29] Telas do canvas entram por importação
- **Contexto:** as telas são desenhadas no canvas do Claude Design e copiadas à mão para `docs/telas/html`. Os dois lados foram editados em separado: na T-409 as telas da locadora no canvas já eram mais antigas que as do repositório. Os agentes só leem o repositório, e nada conferia a página do app contra a tela.
- **Decisão (dono, T-424):** vale a tela do repositório na `develop`. Mudança no canvas entra por tarefa de importação, com carimbo `<!-- origem: canvas, <data>, T-NNN -->`; ajuste feito no repositório ganha `<!-- ajustada no repositório: <data>, T-NNN -->`, e tela do canvas mais antiga não o sobrescreve. A página segue textos, ordem, hierarquia, estados e componentes, não o pixel nem os números de exemplo. O frontend põe capturas lado a lado no handoff, e o design-system revisa antes do merge.
- **Alternativas descartadas:** o canvas como fonte da verdade (os ajustes por regra feitos no repositório se perderiam); comparação automática por pixel (números e componentes mudam de propósito).
- **Consequências:** `docs/agentes/telas-do-canvas.md`, `frontend.md`, `design-system.md` e `docs/telas/README.md`; conferência automática com o Playwright na T-425. O Claude Design avulso fecha em 14 dez 2026: importar o canvas inteiro antes disso.

### [2026-10-29] Fluxo com a branch develop
- **Contexto:** com a fase 1 fechada e a fase 2 por começar, o dono quis uma camada de integração antes da `main`. O CI só roda em pull request e só nas áreas tocadas, então o conjunto da `main` nunca passava inteiro pelo CI, e o E2E não roda no CI.
- **Decisão (dono):** a branch da tarefa sai da `origin/develop` e o PR vai para a `develop`. A `develop` vai para a `main` por lote, num PR com o aval do dono, depois de o QA conferir o lote na `develop`. Correção urgente do que já está na `main`: `t-<numero>-hotfix-<slug>` a partir da `main`, PR para a `main` e, depois, a `main` entra na `develop`. A `main` fica protegida no GitHub: só PR, com CI verde. A `develop` nasceu da `origin/main` em 7822c922 (PR #448).
- **Alternativas descartadas:** promover só no fim da fase (a `main` ficaria parada por semanas); promover toda semana (lote sem conferência); hotfix sempre pela `develop` (lento para o que já está no ar).
- **Consequências:** `CLAUDE.md`, `tarefas/README.md` ("Fluxo de branches") e `docs/agentes/retomada.md` atualizados na T-423; os rodapés dos papéis no Maestri e os worktrees dos agentes precisam passar para a `develop` antes da primeira tarefa da fase 2. Substitui "Sem branch develop" de 09 out.

### [2026-10-29] Preço FIPE pela Parallelum gratuita, sem token, com rotina mensal
- **Contexto:** o catálogo de modelos já vem da Parallelum (ADR 0031), mas sem preço; o campo `referencia_fipe_centavos` existe e nada o preenche. A FIPE licenciada (T-338) segue sem pedido de cotação. A Parallelum tem preço por marca, modelo e ano e por código FIPE: 500 pedidos por dia sem cadastro, 1.000 com token gratuito, e o plano Pro (R$ 59/mês para novos assinantes) sem limite.
- **Decisão (dono):** usar a Parallelum no gratuito, sem token, com uma rotina mensal no servidor. O risco de licença é o mesmo aceito na ADR 0031 e vale enquanto não houver contrato com a FIPE. Tarefa T-422, que pede ADR nova (o servidor passa a chamar a API, o que a 0031 evitava).
- **Detalhes decididos no mesmo dia:** a rotina atualiza todos os veículos ativos; o código FIPE dos já cadastrados vem pelo casamento automático, e a ficha pede para escolher a versão quando houver mais de uma; a consulta por placa (Alpha, 15 por mês sem token) entra como recurso em teste, desligado por padrão, pronto para o plano Pro.
- **Quando rever:** se o volume passar dos 500 pedidos por dia (token gratuito ou Pro) ou quando sair o contrato com a FIPE.

### [2026-10-29] Fase 2 aberta sem atividade iniciada
- **Contexto:** o dono escreveu 11 notas na aba Notas do painel "Progresso do Giro" (documentos `notas/*` do banco do artifact FqWd6) e pediu que virassem tarefas.
- **Decisão (dono):** a fase 2 está aberta, mas nenhuma tarefa começa até ele liberar. As notas viraram as tarefas T-410 a T-420 no backlog ("Notas do dono de 29 out 2026"), com as respostas dele: locação confirmada reserva o veículo e as parcelas só vencem depois da retirada; copiar link em contrato, cobrança, recibo da devolução e fatura; faixa fixa da suspensa em todas as telas, sem pop-up; galeria própria de fotos do veículo e fotos da vistoria para ver e baixar; escolher a versão no CRLV-e; categorias próprias de despesa do veículo; catálogo interno e depois vitrine pública; loca-compra com prazo fixo e transferência ao quitar.
- **Revisão de decisão:** a tela de Veículos (ficha e editar) está liberada para a fase 2, inclusive os botões parados da ficha. Revê a entrada de 20 out "Sem tarefas na tela de Veículos por enquanto".
- **Fonte das notas:** o painel guarda as notas na coleção `notas` (leitura e escrita só de quem edita o artifact); ler com `ArtifactData list` antes de abrir novas tarefas a partir delas.

### [2026-10-28] Fase 1 fechada no ambiente de desenvolvimento
- **Contexto:** o fechamento começou em 25 out ("Escopo de fechamento da fase 1") e seguiu com as decisões de 28 out ("O que já existe e é da fase 2 fica como está"). Entre 25 e 28 out entraram as tarefas T-356 a T-407, até o PR #445, com dois agentes de backend e a Segurança pegando tarefas de backend de segurança.
- **Decisão (dono):** a fase 1 está fechada com o código pronto e testado no ambiente de desenvolvimento. O E2E da T-375, parte 2 (`tarefas/handoffs/T-375-qa-e2e.md`), passou nos critérios de pronto do `plano.md`: implantação do zero com os cinco passos, locação, devolução, cobrança, caixa, 2 etapas, aceite do convite, modo suporte, controle do suporte, Reembolsos e Pendências do pagamento com dados, celular e os CRLV-e reais. Os agentes param até o dono abrir a fase 2.
- **O que fica para a fase 2:** a seção "Fechamento da fase 1" do backlog lista tudo. Em resumo: subida e contas de produção (T-373), Completo fora da venda e preço do Profissional (T-378), NFS-e (T-197), FIPE licenciada (T-338), remetente do WhatsApp, os botões da ficha do veículo e um ajuste visual da busca.
- **Lições do fechamento:**
  - o CI instala as dependências do zero (pytest 9.2, T-395);
  - a ordem dos merges importa quando um PR de backend muda uma enum que o frontend exige (o #437 só passou depois do #436);
  - o harness do `npm run e2e` apaga o banco `giro`, então o E2E roda numa stack isolada;
  - depois de um merge com pasta nova, o frontend do Compose precisa de `docker compose restart frontend`.

### [2026-10-28] O que já existe e é da fase 2 fica como está
- **Contexto:** a decisão D2 de 25 out ("Escopo de fechamento da fase 1") jogou a comissão de locação para a fase 2, e a T-377 começou a desligar a comissão que já existia no código. A T-378 tiraria o Completo da venda, com um campo novo no plano.
- **Decisão (dono):** funcionalidade que já está pronta e foi marcada como fase 2 fica como está, e na fase 2 só se continua dela. Desligar custa trabalho agora e de novo na volta. Como a fase 1 fecha no ambiente de desenvolvimento e ninguém compra plano antes da produção, a T-378 e o preço do Profissional também vão para a fase 2.
- **Alternativas descartadas:** desligar a comissão na fase 1 (a parte (a) da T-377) e tirar o Completo da venda já na fase 1.
- **Consequências:**
  - a comissão de locação continua sendo lançada; o downgrade da fase 1 continua recusado só por despesas abertas (`PLT-12`);
  - a T-377 fica só com os textos da T-391;
  - a T-378 está na seção "Fase 2 em diante" do backlog, junto com a resposta sobre o preço e os limites do Profissional;
  - nas próximas decisões de escopo, o que já existe é escondido da tela quando preciso, não removido do backend.

### [2026-10-28] CI e imagem local com versões diferentes do pytest
- **Contexto:** o CI do backend instala as dependências do zero a cada rodada e passou a pegar o pytest 9.2.0; a imagem local `giro-backend:latest` tinha o 9.1.1. O `monkeypatch.setattr(connection, "in_atomic_block", False)` de um teste da T-196 trocava o atributo no proxy `django.db.connection`. No 9.2, desfazer a troca apaga o atributo da conexão, e todos os testes seguintes do mesmo processo do xdist erraram (460 erros no CI do #418), com a conferência local verde.
- **Decisão:** o teste troca o atributo em `connections["default"]`, a conexão de verdade (T-395, PR #421).
- **Consequências:** quando o CI do backend falhar e a conferência local passar, compare as versões do "Successfully installed" no log do CI com o `pip list` da imagem, e reproduza com `pip install pytest==<versão do CI>` dentro do `docker run`. O `requirements-dev.txt` não fixa o teto do `pytest`.

### [2026-10-25] Contas de produção ficam para a fase 2
- **Contexto:** a ADR 0033 (opção B, uma VPS) e a ADR 0034 (WhatsApp real, proposta) listam o que o dono precisa contratar: domínio, VPS, bucket de backup, Asaas de produção, WhatsApp pela Meta, e-mail transacional e Sentry.
- **Decisão (dono):** as contratações e a subida de homologação e produção ficam para a fase 2. A fase 1 fecha com o código pronto e testado no ambiente de desenvolvimento.
- **Consequências:**
  - a T-373 entra só com o que não depende da conta (PR #399);
  - o E2E do fechamento (T-375) roda no ambiente de desenvolvimento;
  - a ADR 0034 continua proposta, e a escolha da opção e do remetente (T-387) espera a conta da Meta;
  - o provedor real do WhatsApp entra na fase 2, e na fase 1 os avisos usam o provedor falso e o e-mail.

### [2026-10-25] Escopo de fechamento da fase 1
- **Contexto:** os levantamentos da T-353 (produto), da T-354 (arquiteto) e da T-355 (segurança), sobre a `main` em 626d432, mostraram que o núcleo da fase 1 funciona. Pôr uma locadora real em uso ainda esbarra em quatro coisas: a implantação não fecha pela tela, os módulos por plano estão pela metade, o catálogo dos planos promete módulos da fase 2 e não há produção.
- **Decisão (dono, pelas recomendações do produto e do orquestrador):**
  - **D1:** na fase 1 se vendem só o Essencial e o Profissional. O texto do Profissional lista só o que existe, e o Completo não é vendido até ter o que o diferencia. O preço do Profissional fica com o dono.
  - **Para a fase 2:** a comissão de locação (`FIN-09`, `FIN-10`, `AUT-10`, D2), a tela Minha conta (D3), o expurgo de 5 anos (`AUT-16`, D4), o aviso de implantação parada (`AUT-14`, `IMP-06`, D6) e os Relatórios.
  - **D5:** a NFS-e da assinatura é emitida à mão no portal da prefeitura até a T-197 destravar.
  - **D7:** a hospedagem e as contas de produção se decidem já, pela ADR da T-357.
  - **Implantação:** os 5 passos do assistente que faltam (Primeira filial, Tabela de preços, Modelo de contrato, Recebimentos, Convidar equipe) entram na fase 1.
  - **Suporte Giro no MVP:** a equipe abre o acesso pelo Django Admin, que chama o mesmo serviço. O administrador bloqueia o suporte num cartão em Configurações, e a página de entrada e a faixa do modo suporte entram na fase 1.
- **Alternativas descartadas:** em D1, vender os três planos com o texto atual (contraria a `PLT-11`) ou trazer vendas para a fase 1. Para o suporte, adiá-lo inteiro para a fase 2.
- **Consequências:** as tarefas T-356 a T-375 (backlog, seção "Fechamento da fase 1"). As regras ganham as marcas de fase na T-356. `docs/qa/cobertura-de-regras.md` (de 07 out) está desatualizada e é refeita no fechamento, pelo QA.

### [2026-10-25] Janela das 2 etapas recentes fica em 5 minutos na prática
- **Contexto:** cancelar a assinatura (`PLT-06`) e o backup completo (`S-15`) pedem as 2 etapas recentes (`DOIS_FATORES_RECENTE` = 15 min, T-345). Como o `renovar` não leva o `auth_time`, a janela dura só o primeiro access do login, que vive 5 minutos (achado do Arquiteto na T-346). Depois disso, a tela pede o código de novo pela reconfirmação (ADR 0032, T-347 e T-348).
- **Decisão (Segurança na T-349, PR #386, mesclada com o aval do dono):** manter assim, sem ADR nova e sem mudança no backend. `DOIS_FATORES_RECENTE` = 15 min fica como teto, e a regra não passa a dizer 5 minutos (USR-02, PLT-06 e S-15 não fixam número).
- **Alternativas descartadas:** levar o `auth_time` pela rotação do refresh até completar os 15 minutos. Quem roubasse o refresh nos 15 minutos depois do login ganharia as 2 etapas recentes sem o autenticador, e o reuso (P-07) só derruba a sessão até 5 minutos depois, tempo suficiente para pedir o backup completo.
- **Consequências:** toda ação que pedir as 2 etapas recentes deve usar `useReconfirmar2fa` e `DialogoReconfirmar2fa` (T-348), inclusive o download do backup completo na fase 2. Os contratos dizem que a janela efetiva é de 5 minutos (T-351).

### [2026-10-21] Cancelar a ativa com o período pago já vencido: o acesso termina na hora
- **Contexto:** a `PLT-06` dá acesso até o fim do período pago, mas não dizia o que fazer quando a `ativa` cancela no dia do vencimento da fatura seguinte, ainda sem pagá-la (T-195, PR #375).
- **Decisão (dono, opção A, recomendação do Produto):** a empresa vira `cancelada` no mesmo dia, e a fatura do dia é cancelada no parceiro e não fica devida; a tela mostra "termina agora". Se o cartão já foi cobrado antes do cancelamento, vale o caso comum: acesso até o fim do período pago. Registro nas regras pela T-343.
- **Alternativas descartadas:** B, acesso até o fim do período se a fatura for paga, que cobraria um mês de quem está saindo e contraria o "sem cobrança futura" da `PLT-06`.
- **Consequências:** o caso segue a `inadimplente` e a pausa; na reativação, a fatura nova vence no dia da volta. Teste `test_plt_06_acesso_que_ja_acabou_termina_agora`.

### [2026-10-20] Fonte provisória do catálogo de veículos: API aberta da Parallelum
- **Contexto:** o cadastro de veículos precisa de um catálogo de marcas, modelos e versões (`VEI-08`). A fonte definitiva escolhida pelo dono, a FIPE licenciada (opção B), ainda não está contratada.
- **Decisão:** usar provisoriamente a API aberta da Parallelum (projeto `parallelum/fipe-go`), com o risco aceito pelo dono. ADR 0031 (aceita, provisória); a ADR 0030 (FIPE licenciada) segue proposta. A carga é a T-339: script fora do servidor, sem dependência nova, carro e moto, 1 pedido por segundo, com a lista própria juntada na carga.
- **Alternativas descartadas:** ficar sem catálogo até contratar a FIPE licenciada. As outras opções da T-337 além da B: [A CONFIRMAR].
- **Consequências:** é fonte de terceiro, sem garantia; a troca pela FIPE licenciada deve ser uma nova ADR que substitua a 0031. Observe o limite de pedidos e mudanças na API aberta.

### [2026-10-20] CRLV-e com um layout só para todos os estados
- **Contexto:** dúvida se a leitura do CRLV-e precisaria de variações por estado.
- **Decisão (dono):** o layout é o mesmo em todo o país. Só muda o cabeçalho com o nome e o logotipo do Detran do estado, que não interfere nos dados.
- **Alternativas descartadas:** um modelo por UF, desnecessário pela resposta do dono.
- **Consequências:** a leitura não precisa tratar variantes por estado. Tarefa de origem: [A CONFIRMAR].

### [2026-10-20] Parte do time de agentes no Gemini (Antigravity)
- **Contexto:** o limite semanal do Claude foi atingido em 20/10, e o dono quis dividir a carga entre provedores.
- **Decisão:** QA, Frontend e Design System rodam no Gemini 4 Argon (High) pelo Antigravity CLI (`agy --effort high --add-dir <worktree>`), recrutados pelo Maestri. Orquestrador, Backend, Arquiteto, Segurança e Produto ficam no Opus; DevOps no Sonnet. No agy, `toolPermission: "always-proceed"` (escolha do dono).
- **Alternativas descartadas:** trocar também o Backend (o dono quis manter no Opus).
- **Consequências:** o Gemini não lê `.claude/agents/` sozinho; a primeira mensagem deve mandar ler `CLAUDE.md`, `.claude/agents/<funcao>.md`, `tarefas/README.md` e `docs/agentes/retomada.md`. As entregas desses agentes passam pela mesma conferência das outras.

### [2026-10-14] Compra pública e painel da plataforma ficam para a fase 2
- **Contexto:** a fase 1 priorizou o sistema da locadora, incluindo assinatura, cancelamento e pausa (`PLT-01` a `PLT-15`, decisão do dono na T-190).
- **Decisão:** no MVP, a equipe Giro cria empresas pelo Django Admin, que chama o mesmo serviço `plataforma.services.criar_empresa` (`docs/api/plataforma.md`). As telas `Compra-*` e `Plat-*` não têm rota no frontend; `/plataforma` é um texto provisório.
- **Alternativas descartadas:** compra self-service já na fase 1 (exige a rota pública, proteção contra abuso e revisão da Segurança).
- **Consequências:** em 21/10 o backend já tinha login e 2 etapas da plataforma, planos (só lista), empresas (lista e detalhe), acessos de suporte e auditoria; faltam a rota pública de compra, cobrança, implantações, equipe interna e planos editáveis. Antecipar alguma parte é decisão pendente do dono.

### [2026-10-12] Repositório público por enquanto
- **Contexto:** a cota gratuita do GitHub Actions esgotou em 12/10 e só voltaria em 01/11. O CI já rodava só nas áreas alteradas (T-120).
- **Decisão (dono, opção D):** tornar `jotabitu/giro` público, com Actions ilimitado.
- **Alternativas descartadas:** orçamento pago e runner próprio (a máquina tem pouca memória).
- **Consequências:** nunca commitar segredo, `.env` nem dado pessoal real. Perguntar ao dono, perto de 01/11, se o repositório volta a ser privado.

### [2026-10-08] Contexto dos agentes limpo a partir de 50%
- **Contexto:** pedido do dono para controlar o custo e a qualidade dos agentes no Maestri.
- **Decisão:** com 50% de contexto, `/clear` entre tarefas (com o resumo de retomada depois) e `/compact` no meio de uma tarefa.
- **Alternativas descartadas:** compactar sempre, que é mais caro; limpar é seguro porque tudo fica no repositório (handoff, quadro, regras).
- **Consequências:** conferir a barra de contexto a cada entrega e antes de mandar tarefa nova.

### [2026-11-25] Registro excluído some pelo manager padrão (T-515, VEI-22, CLI-13)
- **Contexto:** o dono pediu "Excluir" no veículo e no cliente sem histórico, com o registro guardado (padrão A) e sumindo de tudo para a locadora.
- **Decisão:** `excluido_em` no model e o manager da `MaquinaDeEstados` (`comum.estados.ManagerDeEstados`) filtra `excluido_em__isnull=True` em todo model que tem o campo. `Model.todos` vê os excluídos; o `_base_manager` continua sem filtro (FK de outro registro e `auditar` abrem o excluído). Unicidade de placa e chassi por `UniqueConstraint` parcial; no cliente, o hash do CPF vira aleatório ao apagar os dados. O histórico que impede excluir vem por contadores `historico_<tipo>` (ADR 0015), sem `recurso=`.
- **Alternativas descartadas:** filtrar à mão em cada consulta (dezenas de lugares, fácil esquecer um seletor); um manager novo só nos dois models (o mypy perde o tipo de `objects` em todo o código).
- **Consequências:** consulta que parte de outro model (`PlanoVeiculo.objects.filter(...)`, tarefas) não passa pelo filtro: o excluir desliga planos, documentos e fotos, e quem varre por esses models deve juntar `veiculo__excluido_em__isnull=True` se precisar.

## Log de Bugs Resolvidos

### [2026-11-18] Migration de dados quebrava a criação de empresa nova (T-494, ADR 0040)
- **Sintoma:** `UndefinedTable veiculos_veiculo` no `RunPython` da `veiculos 0010`, só na criação de empresa pelos papéis separados (os 7 testes da T-477); local e o seed passavam.
- **Causa raiz:** o `criar_schema` migra a empresa nova pela conexão do papel de migração (`database=alias`). O `Modelo.objects` da migration usa a conexão `default`, que fica fora do schema novo.
- **Correção:** em todo `RunPython` que toca dado do schema da empresa, use `.using(schema_editor.connection.alias)` em consulta, `create`, `get_or_create` e `bulk_create`. Para conferir, rode `tests/aceitacao/test_t477_criar_empresa_papeis.py`.

### [2026-11-13] "Rendeu no ano" errado em qualquer veículo (VEI-05, achado A8 da T-420)
- **Sintoma:** o veículo vendido pela quitação mostrava "Rendeu no ano R$ 0"; na verdade o número saía errado para toda a frota.
- **Causa raiz:** em `apps/locacoes/leituras.py`, o subquery das locações ficava dentro do subquery das contas, e o `OuterRef("pk")` apontava para a conta (`veiculo_id = conta.id`), não para o veículo. Os testes antigos só comparavam diferenças, então não pegavam.
- **Correção:** `OuterRef(OuterRef("pk"))`. Em subquery dentro de subquery, cada `OuterRef` sobe um nível. Confira o SQL com `str(qs.query)`. Testes `test_vei_05_*` em `tests/aceitacao/test_t420_parcela_final_e_rendimento.py`.

### [2026-10-25] Seed em banco limpo com `config.settings.test` parava em `veiculos_veiculo does not exist` (T-281)
- **Sintoma:** `seed_moto_rapida` num banco novo, com as configurações de teste, falhava na 1ª rodada (a 2ª passava).
- **Causa raiz:** com `CELERY_TASK_ALWAYS_EAGER`, o convite agendado no commit roda na conexão do seed, e o sinal de limpeza de `comum/worker.py` (S-11, ADR 0012) devolvia a conexão ao public.
- **Correção:** a tarefa eager guarda o schema e o ator de quem chamou e os devolve no fim; o worker real limpa como antes. Teste `tests/test_seed_banco_limpo.py`.

### [2026-10-20] Contêineres de teste do backend que nunca saem
- **Sintoma:** vários contêineres de pé em `docker ps`, presos em "Aguardando o Postgres em db...", sem sair mesmo com `--rm`.
- **Causa raiz:** o entrypoint da imagem espera o host `db` do compose quando o contêiner avulso roda sem `-e POSTGRES_HOST`.
- **Correção:** rodar com `-e POSTGRES_HOST=giro-backend-pg` na rede `giro-backend-teste`; para ruff e mypy, `--entrypoint sh`; conferir `docker ps` depois de cada rodada. Dois órfãos (um do orquestrador, um do QA) foram removidos.
- **Pistas falsas:** parecia trabalho em andamento dos agentes.

### [2026-10-20] Cópia principal com 135 telas "modificadas"
- **Sintoma:** `docs/telas` aparecia com 135 arquivos alterados na cópia principal, sugerindo telas novas a commitar.
- **Causa raiz:** a cópia estava parada no PR #54. Das 135, 42 eram iguais à `main`, 83 eram versões antigas e 10 nunca entraram na `main` (8 mais antigas e as 2 do Gerente com números antigos do seed).
- **Correção:** nada foi commitado; stash, avanço da cópia para a `main` e descarte do stash com o aval do dono.
- **Pistas falsas:** a tela do Gerente parecia uma versão nova, mas era praticamente a mesma da `main`.

### [2026-10-20] Agentes no Gemini parando a cada comando
- **Sintoma:** o agy pedia aprovação em cada comando; `--model gemini-4-argon-high` era ignorado com aviso.
- **Causa raiz:** a permissão padrão do Antigravity pede aprovação; o modelo padrão já é o Gemini 4 Argon, e o nível sai do `--effort`.
- **Correção:** `"toolPermission": "always-proceed"` em `~/.gemini/antigravity-cli/settings.json` e `--effort high` no comando.
- **Pistas falsas:** o nome do modelo com `-high`.

### [2026-10-20] Textos cortados pelo PowerShell
- **Sintoma:** `gh pr create --body` e `maestri ask` chegavam com o texto cortado; `stash@{0}` dava erro.
- **Causa raiz:** o PowerShell interpreta aspas duplas e chaves dentro do argumento.
- **Correção:** `--body-file`, mensagens pelo Bash com `"$(cat arquivo)"` e `'stash@{0}'` entre aspas simples.
- **Pistas falsas:** nenhuma registrada.

### [2026-10-20] Comando do Maestri digitado e não enviado
- **Sintoma:** depois de `/clear` ou `/compact`, o texto ficava na caixa do agente (às vezes como `[Pasted text #N]`), e o agente ficava parado por horas (16/10 e 20/10).
- **Causa raiz:** o envio seguinte chega antes de o agente voltar a aceitar entrada. [A CONFIRMAR]
- **Correção:** conferir com `maestri check` depois de cada `/clear`; se ficou colado, mandar `--raw "\r"`; se ficou digitado, limpar com Esc e `\x15` e mandar de novo numa linha só. Conferir se a barra de contexto caiu.
- **Pistas falsas:** o `ask` volta sem erro, como se tivesse sido entregue.

### [2026-10-19] NotNullViolation nos testes de uma branch sem migração nova
- **Sintoma:** testes falhando com `NotNullViolation` numa coluna que a branch não conhece (coluna `atividade`, da T-262).
- **Causa raiz:** o banco de teste é reaproveitado entre branches e ficou com a migração de outra branch.
- **Correção:** rodar com `--create-db`.
- **Pistas falsas:** parecia defeito no código da branch.

### [2026-10-19] Script Python no Windows estragando arquivos
- **Sintoma:** byte NUL de verdade num `.py`, `replace` com acento falhando em silêncio e arquivo inteiro convertido para CRLF.
- **Causa raiz:** o Python do Windows lê o stdin e grava texto no código de página e no fim de linha do Windows, e o Bash mexe nos escapes do heredoc.
- **Correção:** usar a ferramenta de edição; para script, escrever o `.py` em arquivo, gravar com `newline="\n"` e conferir `s.count(velho) == 1` antes de cada troca.
- **Pistas falsas:** nenhuma registrada.

## Contexto de Negócio

### [2026-10-21] Django Admin do desenvolvimento sem usuário com acesso
- O seed cria `dono@giro.example` com 2 etapas, mas com `is_staff` desligado, e por isso ninguém entra em `http://localhost:8000/admin/`. Hoje o acesso se libera à mão no banco de desenvolvimento; ajustar o seed é uma tarefa possível, ainda não pedida.

### [2026-10-21] Assistente de implantação incompleto
- A casca do assistente (T-335) está pronta, e 3 dos 8 passos funcionam: Marca, Ramo e Importar. Primeira filial, Tabela de preços, Modelo de contrato, Recebimentos e Convidar equipe mostram "Esta etapa ainda não está disponível aqui." e não têm contrato nem tarefa. Se entram no MVP é decisão pendente do dono.

### [2026-10-20] Máquina de desenvolvimento com pouca memória
- O sistema chegou a matar jobs em segundo plano; só o `giro-frontend-1` usa cerca de 2,7 GB. Rodar conferências uma por vez.

### [2026-10-20] Time de agentes
- Oito agentes no Maestri, cada um no próprio worktree: backend, frontend, qa, design-system, arquiteto, produto, devops e seguranca, além do orquestrador na cópia principal. Fluxo de entrega: o agente entrega na branch, o orquestrador confere em ambiente próprio, abre o PR, acerta o quadro na branch e mescla com o aval do dono.

### [2026-11-05] Blocos aninhados com chave pontuada no DRF (T-421)
- Em `multipart/form-data`, o serializer aninhado do DRF já monta `documento.potencia_cv` sozinho (`html.parse_html_dict` pelo prefixo); não precisa converter o corpo. O erro do bloco vem aninhado (`{"documento": {"potencia_cv": [...]}}`): `ComBlocosDaVei09` em `apps/veiculos/api/serializers.py` achata para a chave pontuada do contrato.
- Para a leitura devolver chaves pontuadas, o serializer de saída declara os campos em `get_fields` e sobrescreve `to_representation`: com `field_name` pontuado, o DRF trataria o nome como caminho no dicionário.
- `django.utils.functional._StrPromise` só existe nos stubs (django-stubs): importar em tempo de execução quebra. Para `error_messages`, anote com `dict[str, Any]`.

### [2026-11-11] WhatsApp na fase 1 só na régua da assinatura (ADR 0034)
- Decisão do dono: nada vai ao cliente final pelo WhatsApp na fase 1; os pontos 1 a 7 da ADR 0034 saem por e-mail, com ou sem o aceite (`CLI-12`), e o convite também (`USR-01`). Só a régua da assinatura (Giro) usa o WhatsApp, pelo número do Giro.
- O "C" da decisão é o do ponto em aberto das regras (sem WhatsApp ao cliente), não a opção C (parceiro BSP) da ADR.
- O código de WhatsApp ao cliente fica, desligado pela chave `GIRO_WHATSAPP_CLIENTE_FINAL` (falsa). Recibo do pagamento, recibo da devolução, reenvio do contrato assinado e lembrete da devolução hoje só mandam WhatsApp e precisam ganhar o e-mail (tarefa de backend).

### [2026-11-24] Dinheiro ao digitar: um campo só (T-509)
- Todo campo de reais usa `CampoDeDinheiro` (ou `InputDeDinheiro` em input solto) de `design-system`: os dígitos entram pela direita como centavos e a pontuação aparece a cada tecla. A máscara roda no próprio evento, então serve a `register` e a campo controlado, e o texto continua sendo lido por `centavosDoTexto`/`centavosDoCampo` (a API segue recebendo centavos). `prefixo` põe "R$ " só onde a tela já mostrava. Não crie campo de dinheiro com `TextField` e `inputMode` à mão.

### [2026-11-30] Veículos à venda e vitrine no app `vendas` (T-418, ADR 0044)
- Recurso de plano `vitrine` (só Completo). Sem linha em `VeiculoNaVitrine` = fora do site; o código público do veículo nunca muda e só o sufixo do endereço identifica (o prefixo é livre para a T-483). Estado efetivo da vitrine = `publicada` e o recurso: nada é gravado no downgrade.
- `veiculos.services.transicionar` publica `veiculos.saiu_da_venda`; `vendas` desliga site e destaque em nome do Sistema. Não criar evento genérico de status.
- Implementação (#710): `plataforma.selectors.recursos_para` tira `vitrine` junto com `vendas_comissoes` (ramo só locação). O PDF (`vendas/folheto.py`) reduz as fotos com `Image.draft` antes de decodificar: 12 veículos × 4 fotos de 10 MB levaram 9 s. A foto do PDF precisa de altura fixa (`height` + `object-fit`), senão a página do veículo transborda para duas.

### [2026-12-01] Site público da vitrine (T-483, ADR 0045)
- Páginas no Next, grupo `(vitrine)`, renderizadas no servidor (prévia do WhatsApp e buscadores); o servidor do Next chama `/api/publico/vitrine/` com `X-Forwarded-Host` e o `X-Forwarded-For` do nginx. A rede do Next tem que estar em `GIRO_REDES_PROXY`, senão todo visitante vira o mesmo IP e os limites calam o site.
- Sem cache nenhum (`no-store`): "na hora" sem ganchos de invalidação. Cache só com ADR nova.
- Venda do site: `origem` continua `balcao` (funil, meta e ticket leem só `balcao`); o "Site" é `contato_site_em`. Sem cadastro, nome e celular ficam na venda (`VEN-14` como está). Consentimento vai no evento, sem nome nem telefone (`AUD-06`).
- Fotos públicas: variantes em `FotoVeiculo` geradas só por Celery; rota pública pela posição (nunca o `pk`), 302 para URL de 120 s.

### [2026-12-03] Data simulada não vale para `criado_em` (conferência da T-483)
- `criado_em` é `auto_now_add` (relógio real): com `GIRO_DATA_REFERENCIA`, o que se cria pela tela fica fora das contagens por mês de criação (o funil de outubro mostra 0 interessados). Só em desenvolvimento.

### [2026-12-07] Painel da plataforma sem o prefixo `/plataforma` (adendo à ADR 0046)
- No host admin, as telas ficam na raiz (`/`, `/entrar`, `/convite#token`, `/empresas`). As pastas continuam em `(plataforma)/plataforma/`: o middleware reescreve pelo host, e `/plataforma/...` dá 308 para a rota sem prefixo. Duas pastas não podem servir a mesma URL no App Router, então `/entrar` e `/convite` se resolvem pelo host, nunca por pasta.
- O `matcher` do middleware precisa rodar também no prefetch, senão o roteador guarda a tela errada. O painel se reconhece pelo host, não pelo caminho. A API `/api/plataforma/` não mudou.

### [2026-12-07] Painel da plataforma: textos da auditoria e `locacoes_total` (achados do QA, T-525)
- Textos dos eventos da plataforma ficam em `apps/plataforma/textos.py` e os de usuário em `apps/contas/textos.py`, registrados no `ready()`. Ação nova sem texto cai no genérico ("Criou o fatura assinatura"): peça a linha ao Produto (`auditoria-e-lgpd.md`, "Textos dos eventos").
- `UsoEmpresa.locacoes_total` não era mantido (ficava 0). Agora `contar_locacao` soma na confirmação e o contador `locacoes_total` entra no `recalcular_uso`; o seed recalcula depois das locações e grava `criado_em` das empresas pelo relógio do seed.

### [2026-12-07] Painel da plataforma, leva 2: criar empresa e aceite do WhatsApp (T-525)
- Criar empresa pelo painel não é síncrono: grava `PedidoCompra` com `origem=painel` e vai à fila `banco` (ADR 0040). A tarefa confere no banco que quem pediu ainda é dono ativo com autenticador (item 10); o painel não tem `is_staff`, então não reaproveita a checagem do Admin.
- A `Empresa` ganhou `aceita_whatsapp`. Antes o aceite ficava só no pedido e a régua mandava WhatsApp a qualquer `responsavel_telefone`. Só existe o provedor `falso`: em produção o Cobrar mostra o canal como "ainda não está ligado".

### [2026-12-07] Fatura no painel da plataforma pelo `id` (T-525)
- O `FAT-` é sequencial por empresa e se repete entre empresas (FAT-0001 em várias no seed). No painel (`public`), rotas, páginas e o lote do Cobrar usam o pk da `FaturaAssinatura`; o `codigo` vem só para mostrar. A API da empresa continua por `{codigo}`.

### [2026-12-08] Meu perfil: troca de e-mail e de autenticador (T-538, `docs/api/perfil.md`)
- O pedido de troca de e-mail morre com a reação da vítima: troca ou redefinição de senha, desativação, 2 etapas desligadas ou trocadas e qualquer revogação da sessão do pedido o cancelam; a confirmação dá 410 sem a sessão do pedido ativa (A-2 da Segurança, #859). E-mail é único por schema, não global.
- Trocar o aparelho das 2 etapas só com access de 2 etapas recentes, nunca com `token_pre_2fa` (que sai só com a senha); o antigo vale até o novo ser confirmado. A frase curta da atividade é lista fechada, sem cair no `resumo` (que traz R$). Cidade das sessões por base local de IP (ADR 0048).
