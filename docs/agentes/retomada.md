# Retomar o time em outra máquina

Tudo o que o time precisa está no GitHub: código, regras, contratos, quadro e handoffs. Só três coisas viviam na máquina antiga e estão descritas aqui: os papéis no Maestri, os worktrees de cada agente e as lições de funcionamento.

## 1. Preparar a máquina

- Git, GitHub CLI (`gh auth login` com a conta que acessa `jotabitu/giro`), Docker Desktop, Node 22, Python 3.12.
- Claude Code e Maestri instalados.
- No Windows, use Git Bash ou WSL para o `make`.

```
git clone https://github.com/jotabitu/giro.git
cd giro
cp .env.example .env
docker compose up        # sobe db, redis, backend, worker, beat e frontend
```

Para ver só o frontend: `cd frontend && npm ci && npm run dev` e abrir http://localhost:3000. Rode `npm ci` de novo sempre que um PR mudar `package.json`.

Contas de desenvolvimento (T-127): o login é real, e o `make seed` (comando `seed_moto_rapida`, idempotente) cria a empresa Moto Rápida. Entre em http://motorapida.localhost:3000/entrar. Senha de todas: `giro-dev-2026`.

| E-mail | Perfil | 2 etapas |
| --- | --- | --- |
| `mariana@motorapida.com.br` | administradora | exige o código |
| `rodrigo@motorapida.com.br` | gerente | não pede |
| `bruna@motorapida.com.br` | vendedora | não pede |
| `joao@motorapida.com.br` | vistoriador | não pede |
| `lucia@motorapida.com.br` | financeiro | exige o código |

Chaves no `.env`: no desenvolvimento não precisa preencher `JWT_SIGNING_KEY`, `GIRO_CHAVE_DADOS_PESSOAIS`, `GIRO_CHAVE_SEGREDOS` nem `GIRO_PEPPER_HMAC`. Ausente ou vazia (`JWT_SIGNING_KEY=`), cada uma cai no padrão de desenvolvimento (a dos tokens usa `DJANGO_SECRET_KEY`; as outras, os valores de exemplo do `.env.example`), e o login funciona. Se o login responder 500 com `HMAC key must not be empty`, o backend está com código anterior à T-133: atualize a branch e reinicie o `backend`. Homologação e produção seguem exigindo as quatro, próprias e preenchidas.

Painel da plataforma Giro (T-138): `dono@giro.example`, função Dono, senha `giro-dev-2026`, exige o código (`seed_moto_rapida --codigo dono@giro.example`). Entre pelo endereço da plataforma (`SUBDOMINIO_PLATAFORMA`.`DOMINIO_BASE`). Quatro empresas fictícias, cada uma com administrador (`admin@<subdomínio>.example`, mesma senha, 2 etapas) e uma filial: `pedalada` (ativa), `rodavida` (inadimplente), `ventosul` (pausada, hoje em teste) e `estradafacil` (cancelada, hoje em teste). Pausada e cancelada ficam em teste porque `Empresa.TRANSICOES` ainda não tem serviço de pausar nem de cancelar (fase 2).

O código de 2 etapas de agora sai de `docker compose exec backend python manage.py seed_moto_rapida --codigo mariana@motorapida.com.br` (a semente do autenticador é fixa, só para desenvolvimento). O seed não roda com as configurações de produção. O que depende do financeiro da T-017 (contas a pagar, caixa, baixas, vendas e comissões) fica para a T-019. O seed congela o relógio em 07 out 2026 só enquanto roda. Depois disso, o dia do sistema vem de `GIRO_DATA_REFERENCIA` no `.env` (ADR 0021): com `2026-10-07`, "vence hoje", "atrasada" e a agenda seguem 07 out, com a hora real, e as telas mostram a faixa "Data simulada". Para mudar a data, edite `GIRO_DATA_REFERENCIA` no `.env` (ex.: `2026-10-14` para a devolução da LOC-2836) e rode `make relogio` (recria backend, worker e beat). Para voltar ao dia real, deixe a variável vazia (`GIRO_DATA_REFERENCIA=`) e rode `make relogio`. Só vale no desenvolvimento: produção não sobe com ela.

## 2. Um worktree por agente

A cópia principal (`giro/`) é do orquestrador. Cada agente trabalha num worktree irmão, numa branch por tarefa. Crie as pastas a partir da `develop` e deixe cada agente criar a branch da tarefa dele (fluxo em `tarefas/README.md`, "Fluxo de branches"):

```
git worktree add ../giro-backend   -b espera-backend   origin/develop
git worktree add ../giro-frontend  -b espera-frontend  origin/develop
git worktree add ../giro-fullstack -b espera-fullstack origin/develop
git worktree add ../giro-design    -b espera-design    origin/develop
git worktree add ../giro-arquiteto -b espera-arquiteto origin/develop
git worktree add ../giro-produto   -b espera-produto   origin/develop
git worktree add ../giro-qa        -b espera-qa        origin/develop
git worktree add ../giro-devops    -b espera-devops    origin/develop
git worktree add ../giro-seguranca -b espera-seguranca origin/develop
git worktree add ../giro-integracao -b espera-integracao origin/develop   # do orquestrador, para juntar branches
```

Para retomar uma tarefa que já tem branch no remoto: `git -C ../giro-backend checkout -B t-034-auditoria-celery origin/t-034-auditoria-celery`.

## 3. Papéis e terminais no Maestri

O papel de cada terminal é o arquivo `.claude/agents/<funcao>.md` mais o rodapé abaixo. O orquestrador cria os papéis e recruta um terminal por agente, com o nome da função (o protocolo endereça os agentes por esse nome):

```
maestri role create "Backend" "<conteúdo de .claude/agents/backend.md + rodapé>"
maestri recruit "Backend" --preset "Claude Code" --role "Backend"
```

Modelo por agente: Opus para Orquestrador, Produto, Arquiteto, Backend, Fullstack e Seguranca; Sonnet para Frontend, Design System, QA e DevOps. Para trocar o modelo de um terminal sem perder as conexões:

```
maestri recruit --command "claude --model claude-sonnet-5-5" --replace "Frontend"
```

Conexões entre agentes (além de todos com o orquestrador): Produto com Arquiteto, Backend, Frontend, QA e Design System; Arquiteto com Backend, Frontend, DevOps e Seguranca; Backend com Frontend, QA, DevOps e Seguranca; Frontend com Design System, QA e DevOps; QA com DevOps e Seguranca; Fullstack com Produto, Design System e QA. Use `maestri connect "A" "B"`.

Portais para ver o frontend: `maestri portal create http://localhost:3000/entrar "Giro Web"` e `maestri portal create http://localhost:3000/entrar "Giro Celular" --size 390x844`.

Rodapé do papel (troque `<funcao>` e `<worktree>`):

```
## No Maestri

Você é o agente **<funcao>** do projeto Giro, num terminal do canvas Maestri.
Trabalhe SOMENTE no seu worktree (<worktree>). Nunca rode git, npm, pip nem docker na cópia principal giro/.
Ao iniciar: leia CLAUDE.md, .claude/agents/<funcao>.md, tarefas/README.md, tarefas/backlog.md e docs/agentes/protocolo.md. Das regras, só o arquivo de docs/regras/ do módulo da tarefa.
Rode `maestri list` para ver os colegas. Fale com eles por `maestri ask "Nome" "[T-NNN] <funcao> → destino ..."`.
Dúvida de regra vai para Produto; técnica entre apps, para Arquiteto; prioridade ou bloqueio, para Orquestrador.
Só pegue tarefa que está no quadro. Pedido direto de outro agente que vire trabalho novo: avise o Orquestrador antes.
A branch da tarefa sai da origin/develop. Antes de continuar uma branch, faça git fetch e git merge origin/develop (origin/main só numa correção urgente, t-<numero>-hotfix-<slug>).
Ao pegar a tarefa: PR rascunho para a develop. Ao terminar: commit no formato do CLAUDE.md, push (confira a saída do git push), descrição do PR pelo modelo (é o handoff), gh pr ready e avise o Orquestrador com o link. Não edite tarefas/.
```

## 4. Lições de funcionamento

- **Nunca npm ou git na cópia principal.** Um `npm install` lá apagou dependências do `package-lock.json` e o frontend passou a mostrar só HTML sem estilo.
- **Conferir o push.** Um push recusado (a branch remota tinha commits novos) foi dado como enviado. Sempre `git status -sb` depois do push.
- **Check completo antes de entregar.** Backend: `ruff check`, `ruff format --check`, `mypy`, `pytest` (o `make backend-check`). Frontend: lint, typecheck, testes e build. O CI roda os mesmos passos em todo PR.
- **Conflito no quadro (`tarefas/*.md`): linha a linha.** Escolher um lado inteiro já apagou registros de outro agente. Desde a T-441 o PR de tarefa não toca no quadro, e esse conflito deixa de acontecer.
- **Merge de PR com commit de merge, não squash**, porque há PRs empilhados. Só com o aval do dono do produto.
- **Limpar o contexto de um agente:** `MSYS_NO_PATHCONV=1 maestri ask "Nome" "/clear"` (sem a variável, o Git Bash troca `/clear` por um caminho do Windows). Depois mande um resumo de retomada: tarefa, worktree, branch, último commit e estas regras.
- **Contexto em 50%.** O orquestrador confere a barra de contexto de cada agente (rodapé do terminal, lido com `maestri check "Nome"`) a cada entrega e antes de mandar tarefa nova. Chegou a 50%: entre tarefas, `/clear` e resumo de retomada, porque tudo o que importa está no repositório; no meio de uma tarefa, `/compact` com foco na tarefa, para não perder o raciocínio em curso. Pedido do dono do produto em 08/10.
- **Validar celular** no portal "Giro Celular" ou com Playwright em 390 px. O Edge headless não abre janela menor que 492 px.
- **Terminal aberto no worktree.** Recrute cada agente com `--dir` no worktree dele, por exemplo `maestri recruit "Backend" --command "claude --model claude-opus-5-5" --role "Backend" --dir 'C:\Users\Jota\Documents\giro-backend' --replace "Backend"`. Aberto na cópia principal, o Claude Code pede permissão a cada leitura fora do diretório e o agente trava.
- **`.env` e Postgres.** Se as permissões negarem acesso a `.env`, o dono do produto cria o arquivo (`cp ../giro-integracao/.env.example ../giro-integracao/.env`). O compose sobe uma vez só, a partir de `giro-integracao` (`docker compose -p giro up -d --build`); os agentes não sobem outro. Para o pytest antes disso, o backend usa um Postgres descartável na porta 55432, com `infra/postgres` montado, e o remove no fim (comando no handoff da T-010).
- **Maestri reiniciou (atualização) e o `maestri` diz "no daemon pipe found":** ache o pipe novo com `[System.IO.Directory]::GetFiles("\\.\pipe\") | ? { $_ -like "*maestri*" }` e chame pelo PowerShell com `$env:MAESTRI_PIPE='\\.\pipe\maestri-<novo>'`. O Git Bash estraga o caminho do pipe. Mensagem longa: ler de arquivo UTF-8 e mandar sem aspas duplas no texto (o PowerShell corta a mensagem nelas).
- **Código de 2 etapas para o QA ou o Frontend:** o agente diz o arquivo do scratchpad e o horário em que o roteiro começou a esperar; o orquestrador grava os 6 dígitos de `seed_moto_rapida --codigo <email>` **depois** desse horário (um código novo a cada pedido; o da 2ª etapa, de outra janela de 30 s). Roteiro que recarrega a página perde a 2ª etapa recente: navegar só por clique.
- **Deploy com migração:** antes de subir, o DevOps roda `infra/scripts/testar-migracao-na-copia.sh` na VPS, contra uma cópia do banco de produção em rede interna (T-535). A v0.3.0 caiu na `vendas.0006` por dado real que os testes não tinham (T-534).
- **Limite de uso dos agentes:** quando um terminal mostra "Usage limit reached" ou "send a prompt to continue", mande uma mensagem curta de retomada com a tarefa e a branch.

## 5. Onde paramos

Retomada de 08 dez 2026, noite. O estado de cada tarefa está nos PRs (`gh pr list`, abertos e mesclados).

**Produção (giro.ceo):** v0.3.2 no ar (lote #845, hotfix #846 da `vendas.0006`, hotfix #851 da filial no novo veículo). A `main` voltou para a develop (#848, #853). O dono criou a conta de dono da plataforma (`criar_dono_da_plataforma`); o sócio entra por `convidar_equipe_plataforma`. `GIRO_PROPOSTA_PUBLICA` segue desligado até o dono mandar. Rollback: imagens v0.2.0, v0.3.0 e v0.3.1 na VPS.

**Na develop, ainda fora da produção (vão no próximo deploy):** planos e preços no painel (backend #844 e #847; tela #840 ainda em rascunho), exclusão de filial (T-537, #857), contrato de compra e venda e o layout novo da locação (T-532, #838), e o que entrar da T-538. O próximo deploy precisa do teste da cópia (há migrações) e de rodar `infra/deploy/atualizar-geoip.sh` uma vez na VPS e recriar backend e worker (cidade do aparelho, T-538).

**Em andamento (atualizado em 08 dez, 19h):**

- **T-538, Meu perfil:** todo o backend está na develop (#866 perfil, #871 troca de e-mail com a atribuição da DB-IP nas sessões, #865 avisos, #868 sino, #863 cidade). Abertos: #864 (tela do Meu perfil e sino, rascunho) e, do Design System, #877 (fecha o `@layer components` no fim do `componentes.css`) e #878 (CaixaDeMarcar). O Design System revisou as capturas e pediu ajustes no celular para ficar idêntico à referência; o Frontend já corrigiu e estava refazendo as capturas na stack local. Depois: nova passada do Design System, merge do #877, #878 e #864 com o aval do dono, e a conferência do QA. Falta também o agrupamento da AUT-21 acima de 5 parcelas (T-538 · 6, opção B, Fullstack).
- **Planos (T-525):** backend na develop (#844, #847); tela no #840 (rascunho), ajustada pela revisão do Design System (Editar e Novo em gaveta, caixas de marcar dos módulos com o #878). Mesmo caminho do #864: capturas, passada do Design System, aval do dono.
- **Leva 2 do painel (T-525):** conferência do QA PAUSADA a pedido do dono (rascunho #873). A leitura bate com os critérios; dos achados, o "Celular" foi corrigido no critério (#874), o "Ciclo atual" no Mudar plano no #875 e as abas da Cobrança não eram defeito. Faltam os casos que mudam dados: o QA retoma com o banco recriado do seed.
- **Stack local:** estava montada (só neste computador) com a develop + #840 + #864 + #877 + #878, banco do seed de 07 out com um plano "Profissional Plus" criado no teste. Na máquina nova, monte de novo com `git merge` das branches abertas e recrie o banco com o seed (seção 1).
- **Depois:** leva 3 do painel (Equipe e Implantações) e leva 4. Backlog: T-527, T-528, T-529 e T-533.

**Pendências do dono:** nenhuma decisão aberta. O erro de `pg_stat_statements` no log do banco vem do painel-vps (repositório à parte); só se o dono pedir.

**Memória do orquestrador:** as notas de sessão do Claude Code ficam só no computador de antes, em `C:\Users\Jota\.claude\projects\C--Users-Jota-Documents-giro\memory\`. Para levar, copie essa pasta para o mesmo caminho (com o usuário do computador novo).
