# Infraestrutura

Dono: agente **devops**. Leia `.claude/agents/devops.md`.

```
infra/
├── docker/        Dockerfiles de backend (também worker e beat) e frontend, entrypoint do backend
├── postgres/      SQL de inicialização do banco: papéis da ADR 0016 (01-papeis.sh)
├── scripts/       verificações de infra (check-env.sh)
├── deploy/        homologação e produção (uma VPS com tudo em Docker Compose, de preferência num provedor no Brasil: ADR 0033, opção B; ver "Produção" abaixo)
└── backup/        scripts de backup diário e teste de restauração
```

Na raiz ficam `docker-compose.yml`, `Makefile` e `.env.example` (tarefa T-003) e `.github/workflows/` (tarefa T-005).

Domínios: `admin.giro.ceo` (plataforma) e `<subdominio>.giro.ceo` (empresas). Domínio definido como `giro.ceo` em 13 nov 2026; homologação em `homolog.giro.ceo` (`admin.homolog.giro.ceo` e `<subdominio>.homolog.giro.ceo`). Mesmo assim, tudo configurável por variável de ambiente.

## Subir o ambiente

```
make up        # cria .env a partir de .env.example, constrói e sobe tudo
make seed      # empresa Moto Rápida
make check     # infra, backend e frontend
make down      # para (make down V=1 apaga os volumes, inclusive o banco)
```

Serviços do `docker-compose.yml`: `db` (Postgres 16), `redis`, `backend` (runserver; roda `migrate_schemas` ao iniciar), `worker` (Celery), `beat` (Celery Beat), `frontend` (Next.js em modo dev). Código por bind mount: editar no host recarrega no container.

Em dev, `admin.localhost:3000` e `<subdominio>.localhost:3000` resolvem para a máquina (navegadores modernos). O domínio vem de `DOMINIO_BASE`.

No Windows, `make` não vem instalado: use Git Bash ou WSL, ou rode os comandos de `docker compose` direto.

`make check` roda `infra-check` (todo `${VAR}` do Compose existe em `.env.example` e o Compose é válido), `backend-check` e `frontend-check`. Enquanto `backend/manage.py` e `frontend/package.json` não existirem, os dois últimos avisam e passam; o desvio sai do `Makefile` quando T-001 e T-002 entregarem.

## O que o backend precisa respeitar (T-001)

- `backend/manage.py`, pacote de configuração `config` (`config.settings.dev` é o padrão via `DJANGO_SETTINGS_MODULE`) e `config/celery.py` com o app Celery, para `celery -A config worker` e `celery -A config beat` funcionarem.
- `backend/requirements.txt` (produção) e `backend/requirements-dev.txt` (começa com `-r requirements.txt`; ruff, mypy, pytest). O Dockerfile instala só esses dois.
- Ler a configuração das variáveis de `.env.example`: `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DOMINIO_BASE`, `SUBDOMINIO_PLATAFORMA`, `SENTRY_DSN_BACKEND`. Variável nova entra em `.env.example` no mesmo PR.
- Banco com `django_tenants.postgresql_backend`. O entrypoint roda `migrate_schemas --shared` e `--tenant` quando `RODAR_MIGRACOES=1` (só o serviço `backend`).
- `ALLOWED_HOSTS` aceita `.localhost` e `backend` (nome do serviço na rede do Compose).
- Comando `python manage.py seed_moto_rapida` (alvo `make seed`; o agente qa mantém o seed).
- `make backend-check` executa `ruff check . && ruff format --check . && mypy . && pytest -q` em `backend/`. Se preferir outra ferramenta, avise o devops.
- `python manage.py spectacular --urlconf config.urls_openapi --file ... --validate` gera o OpenAPI das rotas da empresa e da plataforma (alvo `make api-schema`, grava em `docs/api/openapi.yaml`).
- WeasyPrint: a imagem já traz pango, harfbuzz e fontes. Dependência de sistema nova vai para `infra/docker/backend.Dockerfile`.

## O que o frontend precisa respeitar (T-002)

- `frontend/package.json` e `frontend/package-lock.json` versionado (o Dockerfile usa `npm ci`). Node 22.
- Scripts: `dev` (servidor Next; o Compose passa `--hostname 0.0.0.0 --port 3000`), `lint`, `typecheck`, `test` (Vitest), `build` e `api:gerar` (cliente tipado a partir de `docs/api/openapi.yaml`).
- `make frontend-check` executa `npm run lint && npm run typecheck && npm test -- --run && npm run build`.
- Chamadas do navegador usam URL relativa (`/api/`, mesma origem; `NEXT_PUBLIC_API_URL` fica vazia); chamadas do servidor Next usam `API_URL_INTERNA`. Nunca coloque segredo em variável `NEXT_PUBLIC_*`.
- `node_modules` e `.next` ficam em volumes nomeados, não no host. Dependência nova: rebuild com `docker compose build frontend`.

## Ainda não coberto por esta tarefa

CI (T-005), homologação e produção, certificado curinga, backup e Sentry no frontend ficam em tarefas próprias.

## Containers parados no dev (T-099)

Todos os serviços do `docker-compose.yml` têm `restart: unless-stopped`: voltam sozinhos se o processo cair ou o Docker reiniciar. **Não voltam** se alguém os parar de propósito (`docker compose stop`, `make down`, `docker stop`); é o que `unless-stopped` quer dizer.

**Caso de 08 e 09/10 (frontend com `npm error signal SIGTERM`).** Não foi falha do Next: `OOMKilled=false`, `ExitCode=0`, sem erro antes do SIGTERM no log. Em 09/10 os seis containers do projeto `giro` pararam entre 12:12:27Z e 12:12:31Z, na ordem inversa das dependências (frontend, beat, backend e worker, depois db e redis; db e redis saíram com 0, o worker com 137 por não encerrar a tempo). Essa sequência é a de um `docker compose stop` ou `down` no projeto, não a de uma queda. O Docker Desktop (iniciado em 08/10 10:57) e o Windows (boot de 08/10 10:49) não reiniciaram nesse intervalo. Quem emitiu o comando não dá para saber pelos containers.

**Causa provável (hipótese, não provada):** o Compose nomeia o projeto pela pasta. Um `make up`, `make down` ou `make check` rodado em qualquer pasta chamada `giro` (a cópia principal, ou o worktree que o orquestrador usa) mexe nos mesmos containers e volumes de quem está com o ambiente de pé. Os containers `backend`, `worker` e `beat` foram recriados em 09/10 08:24, sinal de outro `up` no mesmo projeto.

**Como evitar:**
- Agente que só precisa testar usa outro nome e outras portas, por exemplo `COMPOSE_PROJECT_NAME=giro-<agente> PORTA_BACKEND=18000 PORTA_FRONTEND=13000 PORTA_POSTGRES=15432 PORTA_REDIS=16379 make backend-check`. `make down` só no projeto que você mesmo subiu.
- Se o ambiente parou, `docker compose -p giro start` volta os containers existentes sem recriar.
- Para saber quem parou, na hora: `docker events --since 10m --filter container=<nome>` mostra o `kill`/`stop` e o ator do comando; `docker inspect <nome> --format '{{.State.FinishedAt}} {{.State.ExitCode}} {{.State.OOMKilled}}'` separa queda de parada.

## Papéis de banco (ADR 0016, T-043)

| Papel | Uso | Variável |
| --- | --- | --- |
| `giro_migracao` | dono dos schemas e tabelas; `migrate_schemas` e criação de schema de empresa | `DATABASE_URL_MIGRACAO` |
| `giro_app` | requisições Django e Celery; sem DDL; auditoria só `SELECT` e `INSERT` | `DATABASE_URL` |
| `giro_expurgo` | dono da função `auditoria_expurgar` (sem login) | nenhuma |

`infra/postgres/01-papeis.sh` cria os três, dá a `giro_migracao` o schema `public` e `CREATE` no banco, e deixa `giro_app` com `SELECT/INSERT/UPDATE/DELETE` por privilégio padrão no `public`. Roda só quando o volume do Postgres é criado (`make down V=1` para refazer). Testado num Postgres 16 limpo: `giro_app` não cria tabela nem schema e lê e escreve em tabela criada por `giro_migracao`.

**Onde a `DATABASE_URL_MIGRACAO` entra (T-352, achado B-01 da T-199):** só no `worker` do Celery, nunca no `backend` (web) nem no `beat`.
- **Por quê:** é credencial com DDL em todos os schemas. A única rotina de execução que a usa é a `plataforma.aud_08_apagar_empresas` (`DROP SCHEMA` da empresa cancelada, ADR 0025), que roda no worker. O web, que atende a internet, e o beat, que só agenda, não precisam dela; sem ela, um furo no web não ganha DDL. Sem a variável no worker, a tarefa só registra um log de erro e a empresa fica para o dia seguinte.
- **Desenvolvimento:** vem do `.env` (modelo em `.env.example`). O `docker-compose.yml` a zera (`DATABASE_URL_MIGRACAO: ""`) no `backend` e no `beat`; o `worker` a lê do `env_file` e consome as filas `celery` e `banco` (ADR 0040, antes `apagamento`: o backend manda a criação da empresa, `plataforma_executar_pedido_compra` e `plataforma.criar_empresa`, e a `aud_08_apagar_empresas` para a fila `banco`, `CELERY_TASK_ROUTES`).
- **Homologação:** `infra/deploy/docker-compose.homologacao.yml` a passa ao `worker-banco` (`DATABASE_URL_MIGRACAO: ${DATABASE_URL_MIGRACAO}`, do cofre, só a fila `banco`, com `GIRO_WORKER=banco`, que liga a lista fechada de tarefas da ADR 0040, item 10) e a zera no `worker` (só a fila `celery`), no `backend`, no `beat` e no `estaticos`. O `migrar` continua com ela para o `migrate_schemas`. Em produção vale o mesmo desenho; o cofre (`producao.env.example`) traz a variável com a do `giro_migracao`.
- **Por que zerar e não omitir:** o arquivo de variáveis do cofre é o mesmo para todos os serviços (`env_file`), então a variável chegaria a todos. `environment:` vence o `env_file`.
- **CI:** o job Infra roda `infra/scripts/check-migracao-so-no-worker.sh`, que falha se a variável chegar a outro serviço que não o worker da fila `banco` (`worker` no dev, `worker-banco` na homologação e na produção) e o `migrar`, se outro serviço ler essa fila, se o `worker-banco` não ler exatamente `-Q banco` ou rodar o beat, nos três compose (ADR 0040, item 9).

**Dev:** `DATABASE_URL` e `DATABASE_URL_MIGRACAO` apontam para o superusuário do container (ADR 0016, item 5); os valores com papéis separados estão comentados em `.env.example`.

**O que o backend precisa fazer (ainda não feito):**
- Ler `DATABASE_URL_MIGRACAO` e usá-la em `migrate_schemas` e em `plataforma.services.criar_empresa`; o entrypoint (`backend-entrypoint.sh`) deve migrar com ela.
- A rotina que cria o schema de empresa (`plataforma.banco.criar_schema`, ADR 0040) roda no `worker-banco` pelo `giro_migracao` (`CREATE SCHEMA ... AUTHORIZATION giro_migracao`) e aplica os `GRANT` do schema por `apps.auditoria.banco.aplicar_permissoes`, antes e depois das migrações (`USAGE`, DML, `ALTER DEFAULT PRIVILEGES FOR ROLE giro_migracao` para `giro_app`, `REVOKE UPDATE, DELETE, TRUNCATE` na auditoria por último) e passa `auditoria_expurgar` ao `giro_expurgo`.
- O `migrar` (com `CONFERIR_PRIVILEGIOS=1`) roda, depois do `migrate_schemas`, `conceder_privilegios --todos` e `conferir_privilegios`; este falha o deploy se faltar ou sobrar privilégio num schema de empresa. **Nenhuma concessão manual é mais necessária**, nem para empresa criada antes (a Moto Rápida, criada por contorno em 14 nov 2026: o deploy da T-477 regulariza e o conferir passa a vigiar).
- Os testes de imutabilidade sobem com `giro_app`.

**Ambientes (homologação e produção):** rodar o mesmo SQL no banco gerenciado, com senhas geradas e guardadas no cofre do ambiente, nunca as de dev. Credencial de `giro_migracao` só no job de deploy; `giro_app` no serviço em execução.

`giro_migracao` é membro de `giro_expurgo` (`GRANT giro_expurgo TO giro_migracao`, T-052): o `post_migrate` do backend roda como `giro_migracao` e faz `ALTER FUNCTION auditoria_expurgar ... OWNER TO giro_expurgo`, que exige ser membro do papel novo dono. Em banco gerenciado, aplicar o mesmo `GRANT`; o volume de dev já criado precisa de `make down V=1` ou do `GRANT` à mão.

**CI:** continua com um papel só. Passa a usar os papéis separados no mesmo PR em que o backend ler `DATABASE_URL_MIGRACAO` (job `backend` ganha o `01-papeis.sh` no service Postgres).

## CI: o que cada gatilho roda (T-427)

`.github/workflows/ci.yml`. A decisão de quanto testar fica em `infra/scripts/selecionar-testes.sh`, que lê a lista de arquivos do PR; `infra/scripts/check-selecao-testes.sh` confere a seleção com PRs de exemplo e roda no job de infra.

| Gatilho | Backend | Frontend |
| --- | --- | --- |
| PR para a `develop` | lint, tipos e OpenAPI sempre; pytest só nos apps tocados (ver abaixo) | lint, tipos e build sempre; Vitest só nos testes afetados (`--changed` contra a base) |
| Push na `develop` (merge de PR) | suíte inteira | suíte inteira |
| PR da `develop` para a `main` (e qualquer PR para a `main`) | suíte inteira | suíte inteira |

**Backend em PR para a `develop`.** Para cada app alterado em `backend/apps/<app>/`, o pytest roda `apps/<app>/tests` (quando existe), os testes de `tests/`, `comum/tests` e `integracoes` que citam o app pelo nome (import, URL ou texto) e os apps que importam o alterado, direta ou indiretamente, com os testes deles. Arquivo `test_*.py` alterado entra na lista. Rodam a suíte inteira: `backend/config`, `backend/comum`, `backend/integracoes`, `backend/seed`, `conftest.py` e apoio dos testes, `requirements*.txt`, `pyproject.toml`, migrações de app, `docs/api/openapi.yaml` e `.github/workflows`. Só texto (`*.md`) em `backend/` não roda pytest.

**Frontend em PR para a `develop`.** `vitest --changed HEAD^1` roda os testes que importam, direta ou indiretamente, um arquivo alterado. Rodam tudo: `package.json`, `package-lock.json`, `vitest.config.*`, `tsconfig.json`, `schema.d.ts`, `src/testes/` (as fixtures), `docs/api/openapi.yaml` e `.github/workflows`.

**Como ver a falha na `develop`.** Cada push na `develop` tem a sua rodada (sem cancelar a anterior). Se a suíte inteira falhar, o job "Backend (testes, OpenAPI)" ou "Frontend (lint, tipos, testes, build)" fica vermelho: aparece com o X vermelho ao lado do commit na `develop`, na aba Actions (workflow CI, branch `develop`) e no e-mail de falha do GitHub para quem fez o merge.

**Risco aceito.** O PR testa o que mudou, não o que depende do que mudou: um app que usa o alterado sem importá-lo nem citá-lo pelo nome, ou um teste do frontend que quebra por efeito indireto (tipos do OpenAPI, fixtures), passa no PR e só aparece depois do merge, no vermelho da `develop` (foi o caso dos PRs #437 e #436). A porta de segurança é a suíte inteira no push da `develop` e no PR da `develop` para a `main`: o lote só chega à `main` testado por inteiro. Corrija um vermelho na `develop` antes de abrir o PR de promoção.

## Produção (ADR 0033, opção B: uma VPS com tudo em Compose)

Preparado na T-373, **sem conta de provedor**: nada abaixo foi subido num servidor real. O que foi testado e o que só dá para fazer depois da conta está no handoff `tarefas/handoffs/T-373-devops.md`.

**O que sobe** (`infra/deploy/docker-compose.producao.yml`):

| Serviço | O que é | Observação |
| --- | --- | --- |
| `proxy` | nginx (`infra/proxy`), certificado curinga | **Único** que publica porta: 80 e 443 |
| `frontend` | Next standalone (`infra/docker/frontend.producao.Dockerfile`) | sem root, sem segredo |
| `backend`, `worker`, `beat` | imagem `producao` (ADR 0027) | usam `giro_app`; **sem** `DATABASE_URL_MIGRACAO` |
| `worker-banco` | mesma imagem, só a fila `banco` (criação e apagamento de schema, ADR 0040) | **único** com `giro_migracao` além do `migrar` (M-01 da T-355) |
| `migrar`, `estaticos` | rodam e saem | `migrate_schemas`, `conceder_privilegios` e `conferir_privilegios` com `giro_migracao` |
| `db` | PostgreSQL 16 + pgBackRest (`infra/docker/postgres.Dockerfile`) | sem porta; arquiva WAL; `init: true` obrigatório |
| `redis` | Redis 7 com senha e AOF | sem porta |
| perfil `certificado` | certbot, DNS-01 na Cloudflare | emissão e renovação |
| perfil `backup` | rclone e restic | backup dos arquivos |

`infra/scripts/check-producao.sh` (job Infra do CI) valida o compose e falha se alguém publicar outra porta, der a `DATABASE_URL_MIGRACAO` a outro serviço, der segredo de backup à aplicação, tirar a cifra ou os 30 dias do pgBackRest, ou tirar a senha do Redis.

### Perfis de memória (T-471)

Um compose só. Cada `mem_limit`, a concorrência do worker geral, o `shared_buffers` e o `effective_cache_size` do Postgres e o `maxmemory` do Redis vêm de variáveis com o valor de sempre como padrão. Sem variável, o compose é o mesmo de antes (perfil 8 GB).

| Serviço | Variável | 8 GB (padrão) | 4 GB (VPS pequena) |
| --- | --- | --- | --- |
| `backend` | `GIRO_MEM_BACKEND`, `GUNICORN_WORKERS`/`THREADS` | 3g, 3 × 4 | 1200m, 2 × 4 |
| `db` | `GIRO_MEM_DB`, `GIRO_PG_SHARED_BUFFERS`, `GIRO_PG_EFFECTIVE_CACHE_SIZE` | 2g, 512MB, 1536MB | 768m, 256MB, 512MB |
| `redis` | `GIRO_MEM_REDIS`, `GIRO_REDIS_MAXMEMORY` | 384m, 256mb | 192m, 128mb |
| `worker` | `GIRO_MEM_WORKER`, `GIRO_CELERY_CONCORRENCIA` | 768m, 2 | 384m, 1 |
| `worker-banco` | `GIRO_MEM_WORKER_BANCO` | 512m | 256m |
| `beat` | `GIRO_MEM_BEAT` | 256m | 128m |
| `frontend` | `GIRO_MEM_FRONTEND` | 512m | 384m |
| `proxy` | `GIRO_MEM_PROXY` | 128m | 64m |
| `rclone-arquivos`, `restic` (perfil `backup`) | `GIRO_MEM_RCLONE`, `GIRO_MEM_RESTIC` | 512m, 768m | 384m, 384m |

- **Conta do perfil 4 GB:** sempre ligados somam cerca de 3,3 GiB e deixam cerca de 0,6 GiB ao sistema. O backend fica em 1200m porque 2 workers de 250 a 300 MiB mais uma leitura de PDF (filho com teto de 512 MiB virtual, ver "Servidor da aplicação e leitura de PDF") cabem; duas leituras ao mesmo tempo podem passar do limite e o kernel mata o filho ou o worker. Por isso o semáforo de leituras pedido ao backend vale mais ainda aqui.
- **Swap obrigatória no perfil 4 GB**, de 2 a 4 GB: `sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile`, a linha `/swapfile none swap sw 0 0` no `/etc/fstab` e `vm.swappiness=10` em `/etc/sysctl.d/99-giro.conf`. Ela segura picos; não é memória para o dia a dia. O monitoramento avisa abaixo de 10% de memória livre.
- **Imagens construídas fora da VPS** no perfil 4 GB: o `next build` e a imagem do backend não cabem ao lado do sistema ligado. Construa na máquina da equipe ou no CI, envie a um registro (ou `docker save | ssh ... docker load`) e na VPS rode `up -d` sem `--build`.
- **Backups de madrugada, um de cada vez:** os timers de `infra/backup/systemd/instalar.sh` rodam o do banco às 02:00 e o dos arquivos às 04:30 (a conferência do restic no domingo às 06:00), com folga para não se sobrepor; `rclone-arquivos` e `restic` só existem enquanto o backup roda. Não rode backup manual em horário de uso no perfil 4 GB.
- **Trocar de perfil:** edite as variáveis no cofre (`prd`; o bloco "Perfil 4 GB" de `infra/deploy/producao.env.example`), rode `sh infra/deploy/baixar-segredos.sh` e `docker compose -f infra/deploy/docker-compose.producao.yml --env-file /etc/giro/producao.env --env-file /etc/giro/producao-infra.env up -d`. O compose recria só os serviços cujo limite mudou. Subir de VPS é só apagar o bloco (ou trocar os números) e repetir.

### O que o dono precisa contratar

| Item | Para quê | Observação |
| --- | --- | --- |
| VPS de 4 vCPU e 8 GB (Magalu Cloud, de preferência) | roda tudo | Ubuntu 24.04 LTS, disco de 160 GB ou mais. Firewall do provedor com **só 80 e 443** abertos para o mundo e 22 só para os IPs da equipe (ou Tailscale). Snapshot do disco do provedor não conta como backup |
| Object storage compatível com S3 do mesmo provedor | arquivos (fotos, documentos, logos) | Bucket privado. Duas chaves: uma de leitura e escrita para a aplicação e uma **só de leitura** para o backup |
| Bucket de backup em **outro provedor** (Backblaze B2 ou Cloudflare R2) | destino cifrado de pgBackRest e restic | Dois buckets ou dois prefixos (`giro` para o banco e `arquivos` para o restic), com Object Lock quando o provedor oferecer; credencial própria, que a aplicação não tem |
| Domínio `giro.ceo` e DNS na Cloudflare | endereços e certificado curinga | Zona na Cloudflare (plano gratuito) e um token de API só com Zone > DNS > Edit |
| E-mail transacional (SMTP) | convites, senhas, faturas | SPF, DKIM e DMARC no domínio. Outra conta SMTP, ou a mesma com outra credencial, para os alertas |
| Asaas de produção, Sentry | pagamentos e erros | Chaves só no cofre |
| Cofre: Doppler ou Bitwarden Secrets Manager | segredos | Plano gratuito. Dois projetos ou configs: `prd` (aplicação) e `prd_infra` (infraestrutura). Token de leitura para a VPS |
| Healthchecks.io (opcional) | avisa se a VPS morrer | Plano gratuito; a URL vai em `BATIMENTO_URL` |

**Segredos do cofre.** Aplicação (`prd`, modelo `infra/deploy/producao.env.example`): `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `GIRO_CHAVE_DADOS_PESSOAIS`, `GIRO_CHAVE_SEGREDOS`, `GIRO_PEPPER_HMAC`, `DATABASE_URL` (`giro_app`), `DATABASE_URL_MIGRACAO` (`giro_migracao`), `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `EMAIL_*`, `S3_*`, `GIRO_ASAAS_CHAVE_API`, `SENTRY_DSN_BACKEND`, e também as configurações fixas do modelo (`DJANGO_SETTINGS_MODULE`, `DOMINIO_BASE`, `DJANGO_HSTS_*`, `GIRO_REDES_PROXY`, `GIRO_ASAAS_URL` e as demais linhas sem segredo): o `producao.env` sai inteiro do cofre, então o que não estiver lá não chega ao contêiner. Asaas em teste: `GIRO_ASAAS_URL=https://api-sandbox.asaas.com/v3` com a chave do sandbox; o `$` inicial da chave é lido literalmente (T-475). Infraestrutura (`prd_infra`, modelo `infra/deploy/producao-infra.env.example`): senhas do Postgres e do Redis, `PGBACKREST_*`, `RESTIC_*`, `AWS_*` (credencial do bucket de backup), `ARQUIVOS_S3_*` (leitura do bucket de arquivos), `CLOUDFLARE_API_TOKEN`, `CERTBOT_EMAIL`, `ALERTA_*`, `BATIMENTO_URL`, `ADMIN_IPS`, e as variáveis só do compose `ENV_FILE=/etc/giro/producao.env`, `ADMIN_IPS_ARQUIVO=/etc/giro/admin-ips.conf` e `CLOUDFLARE_INI_ARQUIVO=/etc/giro/cloudflare.ini` (os scripts as exportam por `comum.sh`; num `docker compose` manual, sem elas no `producao-infra.env`, exporte-as antes). A chave de cifra do backup (`PGBACKREST_REPO1_CIPHER_PASS` e `RESTIC_PASSWORD`) também fica **com o dono, fora do provedor e do cofre**: sem ela o backup não abre.

### Imagens construídas fora da VPS (T-473)

No perfil 4 GB a VPS não constrói nada: `db`, `backend` e `frontend` saem da máquina da equipe já prontas, por `infra/deploy/enviar-imagens.sh`. Não há minutos de Actions para construir no CI.

- **Pré-requisitos:** Docker Desktop ligado (o script para cedo se não estiver), o repositório na tag que vai subir e chave SSH aceita pelo usuário `giro` da VPS (`ssh giro@187.53.112.199 docker ps` funciona sem senha).
- **Comando:** `sh infra/deploy/enviar-imagens.sh` (versão = `git describe --tags --always`) ou `sh infra/deploy/enviar-imagens.sh v1.0.0`. Constrói com `--platform linux/amd64`, marca cada imagem como `producao` e como a versão e envia por `docker save | gzip | ssh ... docker load`. Variáveis: `GIRO_VPS` (padrão `giro@187.53.112.199`), `GIRO_PLATAFORMA`, `API_URL_INTERNA` (build arg do frontend, padrão `http://backend:8000`; não é segredo, nenhuma imagem leva segredo) e `SO_CONSTRUIR=1` para não enviar.
- **Espaço e tempo:** cerca de 3 GB de imagens descomprimidas na máquina local (mais o cache de build) e na VPS; o envio comprimido fica perto de 1 GB. Build do zero de 15 a 30 minutos (o `next build` pesa mais; em Windows/Mac com chip ARM a emulação amd64 dobra isso); o envio depende do upload, de 5 a 20 minutos.
- **Na VPS depois:** `cd /opt/giro && git fetch --tags && git checkout <tag>`, `COFRE=doppler sh infra/deploy/baixar-segredos.sh` e `docker compose -f infra/deploy/docker-compose.producao.yml --env-file /etc/giro/producao.env --env-file /etc/giro/producao-infra.env up -d` **sem `--build`**, e em seguida `docker compose ... exec proxy nginx -s reload`. Os passos 5 e 6 do roteiro abaixo já usam `up -d` sem `--build`.
- **Antes de todo deploy que tenha migração, teste na cópia (T-535).** Com as imagens já carregadas e antes do `up -d`, na VPS: `sh infra/scripts/testar-migracao-na-copia.sh giro-backend:<tag>`. Ele copia o banco de produção por pipe para um Postgres descartável numa rede Docker interna (sem saída, sem acesso ao db, ao redis nem ao bucket de produção), roda o mesmo fluxo do `migrar` (`migrate_schemas`, `migrar_empresas`, conceder e conferir privilégios), repete uma segunda passada e lista a última migração de cada app em cada schema. Só siga se terminar em `RESULTADO: OK` (saída 0); ele apaga a cópia no fim, mesmo se falhar. Os dados têm pessoas reais: **só na VPS**, nunca um dump no PC. Quem mexe em migração de dados (`RunPython`) e em índice ou constraint na mesma migração deve esperar esse teste: foi ele que reproduziu o erro `pending trigger events` da `vendas.0006` (v0.3.0, T-534).
- **O `enviar-imagens.sh` marca `giro-postgres:producao` de novo.** Se o Postgres não mudou nesse deploy, o `up -d` recria o `db` à toa (imagem nova, mesmo conteúdo). Antes dele, na VPS, aponte a marca para a imagem que já roda: `docker tag $(docker inspect deploy-db-1 --format '{{.Image}}') giro-postgres:producao`.
- **No Windows, use o ssh do Windows.** O `ssh` do Git Bash não enxerga o ssh-agent do Windows e falha com `Permission denied` depois do build. Rode `enviar-imagens.sh` com `PATH="/c/Windows/System32/OpenSSH:$PATH"`, ou pelo PowerShell.
- **Se o `migrar` falhar**, o compose deixa backend, worker e beat apenas criados, e a produção fica sem API. Volte já: `git checkout <tag anterior>` e `GIRO_TAG=<tag anterior> docker compose ... up -d` (abaixo).
- **Rollback:** as versões anteriores continuam carregadas na VPS; `git checkout <tag anterior>` e `GIRO_TAG=<tag anterior> docker compose ... up -d` sobem as imagens daquela versão. Limpe imagens antigas de vez em quando (`docker image prune`) mantendo pelo menos a versão anterior.

### Roteiro de subida

1. **VPS:** crie com chave SSH (sem senha), `timedatectl set-timezone America/Sao_Paulo`, atualizações automáticas de segurança (`unattended-upgrades`), Docker e Compose v2, um usuário `giro` no grupo `docker`. Firewall do provedor: 80 e 443 abertos, 22 só para a equipe. O repositório vai em `/opt/giro` (`git clone`, tag de produção).
2. **DNS:** na Cloudflare, registros `A` de `giro.ceo` e `*.giro.ceo` para o IP da VPS, **sem proxy** (nuvem cinza: o nginx precisa ver o IP real para a lista do Admin e os limites). Para homologação, `homolog.giro.ceo` e `*.homolog.giro.ceo` do mesmo jeito. O token da Cloudflare só tem Zone > DNS > Edit da zona `giro.ceo`. **E-mail:** o envio pelo domínio (`nao-responda@giro.ceo`) só entrega com os registros SPF, DKIM e DMARC do provedor de envio; configure-os junto com o DNS.
3. **Cofre e segredos:** preencha `prd` e `prd_infra`. Na VPS: `sudo mkdir /etc/giro && sudo chown giro /etc/giro`, depois `COFRE=doppler sh infra/deploy/baixar-segredos.sh` (ou `COFRE=bws`, com as variáveis do cabeçalho do script). Ele grava `producao.env`, `producao-infra.env`, `admin-ips.conf` e `cloudflare.ini` em `/etc/giro`, permissão 600. Cada linha dos `.env` sai como `CHAVE='valor'` (T-474): entre aspas simples o Compose não interpola `$` (chave do Asaas `$aact_...`). Por isso nenhum valor no cofre pode ter aspa simples nem quebra de linha; o script para e diz qual chave. `GIRO_REDES_PROXY=172.30.0.0/24`.
   **Tokens do Doppler (T-473):** o token de serviço vale para uma config só. No Doppler, crie dois Service Tokens com Access: Read, um na config `prd` e outro na `prd_infra`, e grave-os em `/etc/giro/doppler.env` (`chmod 600`), fora do repositório:
   ```
   DOPPLER_TOKEN_APP=<token da prd>
   DOPPLER_TOKEN_INFRA=<token da prd_infra>
   ```
   O script carrega esse arquivo se existir e passa cada token só ao seu download. Sem as duas variáveis, usa o login do CLI.
4. **Certificado:** `sh infra/deploy/certificado.sh emitir` (curinga por DNS-01, cerca de 2 minutos). Confira que o arquivo existe no volume (`docker run --rm -v deploy_letsencrypt:/l alpine ls /l/live`; o projeto do compose se chama `deploy`, a pasta do arquivo).
5. **Banco, Redis e primeiro stanza:**
   ```
   docker compose -f infra/deploy/docker-compose.producao.yml --env-file /etc/giro/producao.env --env-file /etc/giro/producao-infra.env up -d db redis
   sh infra/backup/iniciar-pgbackrest.sh
   ```
   Até o stanza existir o arquivamento de WAL falha e o WAL se acumula: faça os dois comandos seguidos.
   No perfil 4 GB as imagens já foram carregadas por `enviar-imagens.sh` (seção acima), então é `up -d` sem `--build`; no perfil 8 GB, com a VPS construindo, acrescente `--build`.
6. **Aplicação:** o mesmo `up -d` (`--build` só no perfil 8 GB) sem nomes de serviço (o `migrar` roda, o resto sobe). O `ENV_FILE`, o `ADMIN_IPS_ARQUIVO` e o `CLOUDFLARE_INI_ARQUIVO` já vêm de `infra/backup/comum.sh`; fora dos scripts, exporte-os: `export ENV_FILE=/etc/giro/producao.env ADMIN_IPS_ARQUIVO=/etc/giro/admin-ips.conf CLOUDFLARE_INI_ARQUIVO=/etc/giro/cloudflare.ini`. Depois do `up -d`, recarregue o proxy: `docker compose -f infra/deploy/docker-compose.producao.yml --env-file /etc/giro/producao.env --env-file /etc/giro/producao-infra.env exec proxy nginx -s reload` (T-478: garante que o nginx use o IP novo do backend e do frontend recriados).
7. **Primeiro backup:** `sh infra/backup/backup-banco.sh full` e `sh infra/backup/backup-arquivos.sh`.
8. **Timers:** `sudo GIRO_RAIZ=/opt/giro GIRO_USUARIO=giro sh infra/backup/systemd/instalar.sh` (backups, renovação do certificado e monitoramento).
9. **Restauração testada, antes do primeiro cliente:** `sh infra/backup/restaurar-teste.sh`, o passo manual da foto pela URL assinada e a linha em `infra/backup/registro-restauracoes.md`. Sem isso não há backup (ADR 0033, item 3).
10. **Teste de fora:** só 80 e 443 respondem (`nmap` de outra rede), `https://admin.giro.ceo` abre com o certificado válido, `https://giro.ceo` abre a landing, `curl -sI https://www.giro.ceo/x` devolve 301 com `location: https://giro.ceo/x`, `https://<empresa>.giro.ceo/` vai para `/entrar` (se o template do proxy mudou, antes `up -d --force-recreate proxy`: só recarregar o nginx não aplica o template novo), `/admin/` responde 404 com a lista de IPs vazia, e um alerta de teste chega (pare o `worker` por um minuto e espere o monitoramento rápido avisar).
11. **Primeiro dono da plataforma:** o `seed_moto_rapida` não roda em produção (`prod.py`), e não confirmei um comando que crie o primeiro dono real do painel da plataforma. Isso é pendência do backend, registrada no handoff da T-373; a primeira empresa nasce pelo painel.

### Operação

- **Backup do banco:** completo no domingo, diferencial nos outros dias, WAL contínuo; cifra AES-256 do pgBackRest; **30 dias** de retenção (ADR 0033, item 1). `pgbackrest info` mostra o que existe: `docker compose ... exec -u postgres db pgbackrest info`.
- **Backup dos arquivos:** diário, restic cifrado, 30 dias. O espelho do bucket fica num volume do Docker (`espelho`): reserve disco igual ao tamanho do bucket.
- **Restauração:** `restaurar-teste.sh` uma vez por mês, com registro; até o minuto (`"AAAA-MM-DD HH:MM:SS-03"`) uma vez por trimestre. Restauração real: o mesmo `pgbackrest restore`, com o `db` parado e o volume do banco vazio.
- **Monitoramento** (`infra/monitoramento/verificar.sh`, e-mail com aviso a cada 6 horas por problema): serviços parados, Postgres (`pg_isready`, conexões a partir de 80%, falha do arquivamento de WAL, idade de transação, tamanho), disco a partir de 80% (crítico a partir de 90%) em `/` e `/var/lib/docker`, memória abaixo de 10%, certificado a menos de 21 dias, backup do banco e dos arquivos com mais de 26 horas. O batimento externo cobre a VPS inteira fora do ar.
- **Atualização, uma vez por mês:** patches do sistema (reinício planejado), versão menor do Postgres 16 (`docker compose build --pull db` e `up -d db`, depois `pgbackrest check`), imagens do Redis e do nginx, e o registro do que mudou. A cada deploy: `git pull` da tag, imagens enviadas por `enviar-imagens.sh` e `up -d` (`--build` só no perfil 8 GB) seguido de `docker compose ... exec proxy nginx -s reload`, `sh infra/scripts/auditoria-deps.sh` antes.
- **Variantes das fotos da vitrine (T-483, ADR 0045, item 8):** depois do deploy que traz a vitrine, uma vez em cada ambiente: `docker compose ... exec backend python manage.py gerar_variantes_das_fotos`. Cobre todas as empresas (inclusive suspensas), gera `cartao` e `grande` só das fotos que ainda não têm e imprime `<schema>: N de M foto(s) com variantes novas`. É idempotente: a segunda vez imprime 0 em cada schema, e pode ser repetida sem risco. Fotos enviadas depois ganham variantes sozinhas pela fila do Celery. O comando fica fora do `migrar` de propósito: recodifica imagens, pode demorar com a galeria cheia e não deve atrasar a subida do backend. Em homologação rode no `backend` do compose de homologação. Produção só quando o lote `develop` → `main` for liberado pelo dono.
- **Demonstração da Moto Rápida (T-476):** com a empresa criada e só o administrador convidado, `docker compose ... exec backend python manage.py carregar_demo_moto_rapida --confirmar motorapida` carrega os dados de negócio do seed sem criar conta, com 07 out 2026 virando o dia da carga; rodar de novo não faz nada, e empresa com outro usuário ou dados próprios é recusada.
- **Chave da cifra, acesso ao Admin e rotação de segredos:** a lista de IPs do Admin é o segredo `ADMIN_IPS` (vazio = fechado); mudar é regravar os segredos e `docker compose ... exec proxy nginx -s reload`.

## Base de IP para cidade (ADR 0048, T-538)

A tela Meu perfil mostra a cidade de cada aparelho conectado. O backend a acha por uma base local, sem mandar IP para fora (`comum.geoip.cidade_do_ip`, calculada uma vez ao abrir a sessão).

- **Base:** DB-IP "IP to City Lite" (CC BY 4.0), formato `.mmdb`. Escolhida no lugar da GeoLite2 porque **não pede conta, chave nem aceite de licença**: o arquivo é público, de URL fixa (`https://download.db-ip.com/free/dbip-city-lite-AAAA-MM.mmdb.gz`), então não há segredo novo no Doppler. Tamanho: cerca de 60 MB baixados e 125 MB em disco (dez 2026). A atribuição vai na página de licenças de terceiros do Giro, não na tela da locadora.
- **Onde fica:** volume `geoip` do Compose (desenvolvimento, homologação e produção), fora da imagem e fora do git. `backend` e `worker` montam em **só leitura** em `/geoip`; a variável `GIRO_GEOIP_ARQUIVO=/geoip/dbip-city-lite.mmdb` está no próprio Compose, não no `.env` nem no cofre. O serviço `geoip` (perfil `geoip`) é o único com escrita e não recebe `env_file`, nem segredo.
- **Atualização:** `scripts/atualizar_geoip.py` baixa o arquivo do mês (ou do anterior, se o novo ainda não saiu), confere tamanho, tipo da base e uma consulta de teste, e troca o arquivo por renomeação. Fica um arquivo só. Se falhar, a base antiga continua. O backend relê o arquivo pela data de modificação: **não precisa reiniciar**.
  - Desenvolvimento: `make geoip` (uma vez, e de vez em quando). Sem o arquivo, a sessão nasce sem cidade e o login funciona.
  - VPS: `sh infra/deploy/atualizar-geoip.sh`. O timer `giro-geoip-atualizar` (dia 2 de cada mês, 05:30) é instalado por `infra/backup/systemd/instalar.sh`. Na primeira subida, rode o script uma vez à mão. Em quem já tinha a VPS no ar antes desta tarefa, suba de novo o `backend` e o `worker` para montar o volume.
- **O que entra e sai da rede:** só o download mensal do arquivo público. O IP do usuário nunca é enviado a ninguém.

## IP do ator e proxies (ADR 0018, item 4, T-045)

- O backend só confia no `X-Forwarded-For` quando `REMOTE_ADDR` está numa rede de `GIRO_REDES_PROXY` (CIDR, por ambiente); aí pega o IP contando `GIRO_PROXIES_CONFIAVEIS` da direita. Sem o cabeçalho, ou de fora dessas redes, vale `REMOTE_ADDR`.
- **Homologação e produção:** o proxy reverso manda `/api/` direto ao Django, sem passar pelo Next. Ele acrescenta o IP do cliente (não repassa o que veio). `GIRO_PROXIES_CONFIAVEIS=1` e `GIRO_REDES_PROXY` = rede do proxy reverso. O Django só pode ser alcançável pelo proxy (regra de rede do ambiente, a fechar no deploy). O rewrite e o middleware do Next ficam fora desse caminho: se `/api/` passasse pelo Next, o middleware apagaria o IP que o proxy acrescentou.
- **Dev:** o proxy de mesma origem é o rewrite do Next, que repassa o `X-Forwarded-For` do cliente sem acrescentar o IP real (medido). Por isso `frontend/src/middleware.ts` descarta o cabeçalho em `/api/`: um valor forjado não chega ao Django (testado com `X-Forwarded-For: 6.6.6.6`). Em dev o ator aparece com o endereço do container do frontend. `GIRO_REDES_PROXY` em dev cobre as faixas privadas do Docker.

- **Vitrine pública (T-483, ADR 0045, item 2):** as páginas de `/vitrine` são renderizadas no servidor do Next, que chama o Django por `API_URL_INTERNA` (`http://backend:8000`, já fixada na imagem `frontend.producao.Dockerfile`) com `X-Forwarded-Host` e o `X-Forwarded-For` que o nginx gravou (um IP só). Para o Django aceitar esse cabeçalho, o `REMOTE_ADDR` do pedido, que é o contêiner do Next, tem que estar numa rede de `GIRO_REDES_PROXY`; senão todo visitante vira o mesmo IP e os limites por IP calam o site.
  - **Produção:** conferido. Todos os serviços do compose estão na rede `default`, sub-rede fixa `172.30.0.0/24`, que é o `GIRO_REDES_PROXY`; o `frontend` está nela. Nenhuma mudança em compose ou variável.
  - **Homologação:** o Next é externo (`FRONTEND_UPSTREAM`), então o `GIRO_REDES_PROXY` do `homologacao.env` tem que cobrir também de onde o Next chega ao backend (se for outra máquina, o IP dela vira uma entrada da lista, que aceita vários CIDR separados por vírgula), e `API_URL_INTERNA` do Next tem que apontar para o backend sem passar pelo proxy. Confira com um visitante de teste: duas visitas de IPs diferentes a `/vitrine` não podem aparecer com o mesmo IP no log do backend (o `_PorIP` registra aviso de IP vazio).

Nota para a subida do Next: no Next 16 `middleware.ts` passa a se chamar `proxy.ts`; mover `frontend/src/middleware.ts` quando a versão subir. O destino do rewrite é lido no build (`output: standalone`) e, em `next dev`, em execução.

## Proxy reverso (T-158, M-04)

Modelo em `infra/proxy/giro.conf.template` (nginx; a imagem oficial troca as variáveis `DOMINIO_BASE`, `BACKEND_UPSTREAM`, `FRONTEND_UPSTREAM` e `CERT_DIR` ao subir; `nginx -t` passa com a imagem 1.27). O produto do proxy ainda depende da ADR de deploy; se for outro, ele precisa cumprir esta lista antes de homologação:

- [ ] Landing pública (T-489): `https://giro.ceo` abre a landing (bloco próprio para `DOMINIO_BASE`). `www.giro.ceo` redireciona com 301 para `https://giro.ceo`, mantendo caminho e query, em 443 e já direto em 80 (sem dois saltos; vale também para `www.homolog.giro.ceo` → `homolog.giro.ceo`): `curl -sI https://www.giro.ceo/x` devolve 301 com `location: https://giro.ceo/x`. `https://<empresa>.giro.ceo/` vai para `/entrar`. Quem decide é o middleware do Next, pela variável `DOMINIO_BASE` do contêiner `frontend`, lida em execução (no compose de produção; em homologação o frontend é externo e precisa recebê-la também). Template do proxy mudou: **recrie** o proxy (`docker compose ... up -d --force-recreate proxy`); `nginx -s reload` não aplica, porque a imagem só troca as variáveis do template ao subir.

- [ ] Corpo de até 12 MB (`client_max_body_size 12m`; 413 acima). O Django não limita arquivo em multipart e `comum/arquivos.validar` só confere depois de receber tudo. O webhook tem 1 MB.
- [ ] `X-Forwarded-Host`, `X-Forwarded-Proto` e `X-Forwarded-For` **sobrescritos** pelo proxy (`$host`, `$scheme`, `$remote_addr`), nunca repassados do cliente; `Forwarded` apagado. O `TenantMainMiddleware` escolhe a empresa por `get_host()`, que segue o `X-Forwarded-Host`.
- [ ] `X-Forwarded-For` com um só valor (o IP da conexão), para `GIRO_PROXIES_CONFIAVEIS=1`. Com balanceador na frente, o proxy deve confiar nele (`set_real_ip_from`/`real_ip_header`) e o valor de `GIRO_PROXIES_CONFIAVEIS` e de `GIRO_REDES_PROXY` acompanha a cadeia real.
- [ ] `/api/` vai direto ao Django, sem passar pelo Next; o Django só é alcançável pelo proxy (regra de rede do ambiente).
- [ ] Rate limit de borda: `/api/auth/` (10 por minuto por IP, rajada de 10) e `/api/webhooks/` (120 por minuto, rajada de 60), resposta 429. Soma-se aos limites da aplicação, não os substitui.
- [ ] Vitrine pública (T-483, ADR 0045, item 9): zona `giro_vitrine` (10 por segundo por IP, rajada de 60, 429) em `location /vitrine` (ao Next) e `location /api/publico/vitrine/` (ao Django), antes do `/api/` e do `/` gerais. A tela é pública e indexável, então a borda só segura rajada; os limites finos são da aplicação. Mesmos cabeçalhos de encaminhamento das outras locations (um IP só). Template mudou: recrie o proxy.
- [ ] Host desconhecido recusado no proxy (444); HTTP redireciona para HTTPS; certificado curinga.
- [ ] Backend: `USE_X_FORWARDED_HOST` é `False` em `base.py` e `test.py`, e `True` só em `dev.py` (o rewrite do Next) e `prod.py`. Teste `test_t158_x_forwarded_host_so_em_dev_e_prod`.

## Servidor da aplicação e leitura de PDF (T-258)

Homologação e produção sobem a imagem `producao` do `infra/docker/backend.Dockerfile` (ADR 0027, T-264): só `requirements.txt` (com o `gunicorn`), usuário `giro` sem root, `collectstatic` feito no build e `CMD gunicorn -c /app/gunicorn.conf.py config.wsgi:application`, com o `infra/docker/gunicorn.conf.py` da T-258. Worker e beat usam a mesma imagem com o comando deles. O alvo `dev` (requirements-dev, root, `runserver` com o código por bind mount) é o do `docker-compose.yml`; o Dockerfile sem `--target` produz o `dev`, então todo uso de homologação ou produção pede `--target producao`.

`infra/deploy/docker-compose.homologacao.yml` sobe `estaticos`, `migrar`, `backend`, `worker`, `beat` e o `proxy` (nginx com `infra/proxy`). Banco, Redis e frontend ficam fora, por variável. O `migrar` roda `migrate_schemas` com `DATABASE_URL_MIGRACAO` e sai; o backend, o worker e o beat só sobem depois e usam `DATABASE_URL` (`giro_app`, sem DDL). É o mesmo cuidado de "uma migração por deploy" da ADR, com a credencial separada.

**Estáticos do Admin (decisão do devops, ADR 0027):** o proxy serve `/static/` a partir de um volume, sem dependência nova (nada de whitenoise). O `collectstatic` roda no build da imagem; o serviço `estaticos` copia `/app/staticfiles` para o volume a cada subida (um volume nomeado só se preencheria na primeira vez), e o `proxy` o monta somente leitura. Só os estáticos do Django passam por aí; os do Next ficam em `/_next/static/`. O Django Admin da plataforma é alcançado por `admin.<domínio>/admin/`, fechado por lista de IPs (T-291): ver "Como abrir o Admin".

**Teste de subida:** `sh infra/scripts/teste-subida-producao.sh` (Docker com Compose v2) builda o alvo `producao`, sobe o compose de homologação com banco e Redis descartáveis e as variáveis do `homologacao.env.example`, e confere: o processo 1 é o Gunicorn com 2 workers `gthread` e 4 threads; roda sem root e sem pytest; uma requisição pelo proxy chega ao Django; o estático do Admin sai pelo proxy; worker e beat de pé; e `docker stop` deixa terminar uma requisição de 8 s e sai com código 0. Passou em 16 out 2026 (17 conferências), com os papéis separados: a migração entra como `giro_migracao` (o serviço `migrar`) e o backend como `giro_app` (a T-276 corrigiu a troca de dono da função de expurgo da auditoria, que falhava com `permission denied for schema public`). Em banco gerenciado, aplicar o mesmo SQL do `infra/postgres/01-papeis.sh`, inclusive `ALTER SCHEMA public OWNER TO giro_migracao` e `GRANT giro_expurgo TO giro_migracao`.

**Por que isso importa para a ADR 0026:** a leitura do CRLV-e e da CNH-e espera um processo filho por até 8 s de relógio, dentro da requisição.

| Camada | Valor | Observação |
| --- | --- | --- |
| Gunicorn `timeout` | 30 s (3,75 vezes os 8 s) | Valor global: o Gunicorn não tem limite por rota. No `gthread` ele só mata worker que parou de responder ao mestre, não corta requisição lenta. |
| Proxy, leitura (`/api/veiculos/leitura-crlv/`, `/api/clientes/leitura-cnh/`) | 20 s de leitura e envio, corpo de 3 MB, 20 requisições por minuto por IP (rajada de 5) | É o corte por requisição. O arquivo lido tem até 2 MB. |
| Proxy, resto de `/api/` | 60 s, corpo de 12 MB | Como estava na T-158: nenhuma outra rota ficou mais frouxa. |

Conferido com `nginx -t` e com um servidor de mentira atrás do proxy (1,27): corpo de 2,8 MB passa na rota de leitura, 4 MB dá 413 nela e na CNH-e, 4 MB passa em `/api/veiculos/`, 13 MB dá 413; passada a rajada, 429. O salvar do veículo com o PDF anexado (até 10 MB, ADR 0026) não é a rota de leitura e vale os 12 MB.

**Workers e memória** (estimativa; o código da leitura ainda não existe, então nada abaixo foi medido com o filho real):

- Cada leitura em andamento custa até 512 MB de espaço de endereço no filho (`RLIMIT_AS`, que é virtual: o consumo real do `pypdf` num PDF de 500 KB deve ser bem menor) mais o worker que espera. O worker do Django em desenvolvimento ocupa cerca de 140 MiB parado (`docker stats`, `runserver`, medido em 15 out); em produção conte 250 a 300 MiB por worker, valor assumido.
- `gthread` com threads deixa qualquer requisição abrir um filho, então o pior caso é workers vezes threads leituras ao mesmo tempo. Os limites da aplicação (30 por hora por usuário, 200 por hora por empresa) e os da borda tornam isso raro, mas não impossível.
- Homologação: 2 workers, 4 threads, contêiner com 2 GiB (2 × 300 MiB mais 2 filhos de 512 MiB cabem; 8 filhos não). Produção: 3 workers, 4 threads, 4 GiB (3 × 300 MiB mais 5 filhos). Os dois números assumem que a leitura simultânea fica em 2 a 5 por vez.
- **Pedido ao backend:** limitar as leituras simultâneas por processo (um semáforo de 2) e devolver 429 ou 503 `leitura_ocupada` quando cheio. Com isso o pior caso deixa de depender de workers vezes threads e o teto de memória fica fechado. Medir o filho real (RSS de pico num CRLV-e e numa CNH-e fictícios) assim que o parser existir e rever esta tabela.
- O filho não precisa de rede (ADR 0026, item 5). Fechar a rede dele pelo contêiner (política de rede ou usuário sem rota) é pergunta aberta da segurança; o devops espera a resposta.

## Senha no Postgres e no Redis (T-274)

Condição da segurança na T-247 (o processo filho da leitura de PDF roda sem rede fechada): em homologação e produção, banco e Redis só com senha.

- **Backend:** `prod.py` recusa subir com `DATABASE_URL` sem senha e com `REDIS_URL`, `CELERY_BROKER_URL` ou `CELERY_RESULT_BACKEND` sem senha (a ausência de qualquer uma cai no padrão de `base.py`, sem senha, e também é recusada). Testes `test_t274_*` em `backend/tests/test_producao.py`.
- **Cofre** (`infra/deploy/*.env.example`): `DATABASE_URL=postgres://giro_app:<senha>@<host>:5432/giro`, `DATABASE_URL_MIGRACAO=postgres://giro_migracao:<senha>@<host>:5432/giro`, `REDIS_URL=redis://:<senha>@<host>:6379/0`, `CELERY_BROKER_URL` (banco 1) e `CELERY_RESULT_BACKEND` (banco 2) no mesmo formato. Com TLS, `rediss://`. Senhas geradas por ambiente, nunca as de dev.
- **Lado do serviço:** o Postgres gerenciado exige senha por padrão (`scram-sha-256`); o Redis tem de subir com `requirepass` (ou ACL com usuário). No teste de subida: `redis-server --requirepass`, e a conferência de que o Redis responde `NOAUTH` sem senha e o Postgres recusa `giro_app` sem senha.
- **Teste de subida** (`infra/scripts/teste-subida-producao.sh`): além do que já conferia, o serviço do compose usa as URLs com senha, o Redis e o Postgres recusam quem não manda a senha, e a imagem `producao` recusa `DATABASE_URL`, `REDIS_URL` e `CELERY_BROKER_URL` sem senha, com a mensagem de `prod.py`.
- **Não coberto:** a rede em si (Postgres e Redis só alcançáveis pela rede interna do ambiente) é regra de rede do deploy, sem teste aqui; senha forte e rotação são do cofre.

## Como abrir o Admin (T-291, ADR 0029)

O Django Admin da plataforma fica em `https://admin.<domínio>/admin/` e **vem fechado**: o proxy só o atende para os IPs de um arquivo do cofre, e responde 404 (não 403) para os outros e com o arquivo vazio. Só entra quem tem `is_staff` no `public` (hoje só o Dono, criado por `createsuperuser`), sempre com 2 etapas; a sessão dura 4 horas.

1. Descubra o IP público de quem vai entrar.
2. No cofre do ambiente, edite o arquivo da lista (modelo em `infra/deploy/<ambiente>.admin-ips.conf.example`, montado no proxy como `/etc/nginx/admin-ips.conf` por `ADMIN_IPS_ARQUIVO`) e acrescente `203.0.113.10 1;` (uma linha por IP, ou faixa `203.0.113.0/24 1;`). O histórico do cofre é o registro de quem abriu e quando.
3. Recarregue o proxy sem derrubá-lo: `docker compose -f infra/deploy/docker-compose.homologacao.yml exec proxy nginx -s reload`.
4. Entre em `/admin/login/` (10 tentativas por minuto por IP; o bloqueio por tentativas e a auditoria do login são os do Django).
5. Ao terminar, **tire a linha e recarregue de novo**. Lista vazia é o estado normal.

O proxy também envia `X-Robots-Tag: noindex, nofollow` no Admin. Nos hosts das empresas, `/admin/` continua sendo a Administração da locadora, no Next. Se o servidor ficar atrás de um balanceador, o IP que o `geo` vê é o da conexão: ver o item de balanceador em "Proxy reverso". O teste de subida (`infra/scripts/teste-subida-producao.sh`) confere o 404 com a lista vazia, a tela de login com estáticos com o IP na lista, e `/admin/contratos` de uma empresa no Next. Sem VPN por ora (ADR 0029): se a equipe passar a trabalhar de IP variável, entra por ADR nova.

**Painel da plataforma no host admin (T-525, ADR 0046).** A lista de IPs vale só para `/admin/`: as telas do painel (Next, no `/` do host admin, sem o prefixo `/plataforma`, adendo da ADR 0046) e `/api/plataforma/` atendem qualquer IP, protegidos pela aplicação (2 etapas, bloqueio da PLT-08). No `server` do host admin inteiro o proxy envia `X-Robots-Tag: noindex, nofollow`, `Content-Security-Policy: frame-ancestors 'none'`, `X-Frame-Options: DENY` e `Referrer-Policy: no-referrer` (arquivo `snippets/giro-painel-cabecalhos.conf.template`, repetido em cada `location` com `add_header` próprio, porque o nginx não herda), responde `robots.txt` com `Disallow: /` e põe `Cache-Control: no-store` em `/api/plataforma/` (o do Django sai). `/api/plataforma/auth/` e `/api/plataforma/convites/` entram na zona `giro_auth` (10 por minuto por IP). O `location /` do host admin mora no `server` (não no snippet `giro-locais`, porque o nginx não aceita dois `location /` e o host admin precisa do `if` e dos cabeçalhos do painel nele); não há mais `location /plataforma`: o Next responde nela o 308 para a rota sem o prefixo. O bloco `geo $painel_permitido` vem **aberto** (`default 1`): para fechar o painel por rede, troque para `default 0` e liste as faixas (`203.0.113.0/24 1;`); fora da lista, 404. Fechar por padrão pede ADR nova. O teste de subida confere os cabeçalhos em `/entrar`, `/plataforma/empresas` (link antigo), `/api/plataforma/auth/eu/`, `/` e `/admin/`; que `/`, `/entrar` e `/empresas/12` chegam ao Next com o caminho intacto (o Next de mentira devolve o que recebeu em `X-Caminho`); que `/plataforma/empresas?busca=x` chega como veio; o 404 de `/`, `/entrar` e da API com o `geo` fechado (`default 0`) e a volta ao aberto; o `robots.txt`, o `no-store` e o 429 do `giro_auth` nas duas rotas. Fora do alcance dele, porque o Next do teste é de mentira: a reescrita `/` → `/plataforma`, o 308 de `/plataforma/...` para a rota sem o prefixo e o 404 de `/plataforma/...` numa empresa são do Next (middleware por host, frontend).

## Cofre do deploy depois da T-157

`prod.py` recusa subir com e-mail de desenvolvimento, SMTP sem `EMAIL_HOST`, `GIRO_ARMAZENAMENTO` diferente de `s3`, `GIRO_PROVEDOR_PAGAMENTOS` diferente de `asaas` ou `GIRO_ASAAS_CHAVE_API` vazia. O que preencher, por ambiente:

| Variável | Homologação | Produção |
| --- | --- | --- |
| `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | SMTP de teste da própria conta, com remetente `EMAIL_FROM` | SMTP de produção (porta 587 com TLS; mude `EMAIL_PORT` se o provedor for outro) |
| `GIRO_ARMAZENAMENTO` | `s3` | `s3` |
| `S3_BUCKET`, `S3_ENDPOINT_URL`, `S3_REGIAO`, `S3_CHAVE_DE_ACESSO`, `S3_CHAVE_SECRETA` | bucket próprio da homologação | bucket próprio da produção, nunca o mesmo da homologação |
| `GIRO_PROVEDOR_PAGAMENTOS` | `asaas` | `asaas` |
| `GIRO_ASAAS_URL` | `https://api-sandbox.asaas.com/v3` (já no modelo) | `https://api.asaas.com/v3` (já no modelo) |
| `GIRO_ASAAS_CHAVE_API` | chave do sandbox | chave de produção |

Os dois modelos (`infra/deploy/*.env.example`) já listavam essas variáveis desde a T-157; a T-258 acrescentou o comentário do que preencher e as três do Gunicorn. O `prod.py` não confere os `S3_*`: com eles em branco o processo sobe e o erro só aparece na primeira foto (a sugestão ao backend é a mesma trava, no mesmo `prod.py`, e vai no handoff). WhatsApp continua só com o falso e entra na trava quando a integração real existir.

## Sentry sem segredos (T-270)

O backend e o worker iniciam o Sentry por `comum/sentry.py` (`opcoes_do_sentry`), com `SENTRY_DSN_BACKEND` (vazio desliga): sem variáveis locais da pilha, sem corpo de requisição, sem o cabeçalho `asaas-access-token`, `Authorization` e cookies (nas rotas `/api/webhooks/`, sem cabeçalho nenhum), `creditCardToken` e afins pelo `EventScrubber` recursivo, e só o nome da tarefa nas tarefas do Celery. O rastro da pilha e a mensagem da exceção continuam, então a mensagem nunca pode carregar dado pessoal. Testes em `backend/tests/aceitacao/test_t270_sentry.py`, com um transporte de mentira. O Sentry do frontend ainda não existe; quando entrar, precisa da mesma regra (sem corpo de requisição, sem cabeçalhos) e do host do DSN em `connect-src`.

## Endurecimento de produção (T-035)

Valores por ambiente (o processo precisa de `DJANGO_SETTINGS_MODULE`; `wsgi.py`, `asgi.py` e `config/celery.py` não têm mais padrão e falham sem ele, C-04):

| Variável | dev | homologação | produção |
| --- | --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.dev` | `config.settings.prod` | `config.settings.prod` |
| `JWT_SIGNING_KEY` | ausente ou vazia (usa `DJANGO_SECRET_KEY`) | obrigatória, própria; vazia é recusada | obrigatória, própria; vazia é recusada |
| `GIRO_PROXIES_CONFIAVEIS` | 1 (Next) | 1 (proxy reverso) | 1 (proxy reverso) |
| `GIRO_REDES_PROXY` | faixas privadas do Docker | rede do proxy reverso | rede do proxy reverso |
| `GIRO_CHAVE_DADOS_PESSOAIS`, `GIRO_CHAVE_SEGREDOS`, `GIRO_PEPPER_HMAC` | valores de exemplo do `.env.example` (ausente ou vazia cai neles) | obrigatórios, próprios, do cofre; vazios são recusados | obrigatórios, próprios, do cofre; vazios são recusados |

Modelos de homologação e produção, só com o que difere do dev: `infra/deploy/homologacao.env.example` e `infra/deploy/producao.env.example`. A `GIRO_REDES_PROXY` deles é um exemplo (`10.20.0.0/24`, `10.10.0.0/24`) e deve ser trocada pela sub-rede real do proxy reverso quando o ambiente existir; `prod.py` recusa lista vazia, rede inválida e `/0`.
| `DJANGO_HSTS_SEGUNDOS` / `DJANGO_HSTS_PRELOAD` | não se aplica | curto / 0 até estabilizar | 31536000 / 1 |
| `GIRO_EXPOR_DOCUMENTACAO_DA_API` | aberto | 0 (aberto só se pedido) | 0 |
| `GIRO_RECIBO_PUBLICO` (T-436) | 1 | 1 | 0 até o lote `develop` → `main` subir |
| `GIRO_PROPOSTA_PUBLICA` (T-503) | 0 (padrão do código) | 1 | 0 até o lote que levar o #768 (página `/proposta`) para a `main` |

**Link público do recibo (T-436, decisão do dono):** ligado em dev (`.env.example`) e em homologação (`infra/deploy/homologacao.env.example`; no cofre da homologação, `GIRO_RECIBO_PUBLICO=1`). Produção fica `0`. **Onde ligar quando o lote for para a `main`:** no cofre de produção (modelo `infra/deploy/producao.env.example`), troque `GIRO_RECIBO_PUBLICO=0` por `1` e recrie `backend`, `worker` e `beat` (`docker compose -f infra/deploy/docker-compose.producao.yml --env-file /etc/giro/producao.env --env-file /etc/giro/producao-infra.env up -d backend worker beat`, como no passo 3 do roteiro de subida). Na homologação o arquivo é `docker-compose.homologacao.yml`. Conferência: a ficha de uma devolução concluída traz `acoes.copiar_link_recibo` true, "Copiar link do recibo" aparece e `/recibo#<token>` abre (`docs/api/copiar-link.md`). Em homologação já em pé, a variável só vale depois do mesmo recriar.

**Link público da proposta de venda (VEN-15, T-503):** mesma lógica do recibo. Homologação em `1` (`infra/deploy/homologacao.env.example`); produção em `0` até o lote `develop` → `main` que levar a página `/proposta` (#768). **Onde ligar:** teste antes na homologação (no cofre dela, `GIRO_PROPOSTA_PUBLICA=1`, e recrie `backend`, `worker` e `beat` com `docker-compose.homologacao.yml`). Na produção, no cofre `prd` (modelo `infra/deploy/producao.env.example`), troque `GIRO_PROPOSTA_PUBLICA=0` por `1` e recrie `backend`, `worker` e `beat` com o mesmo comando do recibo (`docker-compose.producao.yml`, passo 3 do roteiro de subida). Desligada, copiar o link responde 409 `proposta_publica_desligada` e a consulta pública responde 404. Em ambiente já em pé, a variável só vale depois do recriar.

`prod.py` recusa subir se `JWT_SIGNING_KEY` faltar ou igualar `DJANGO_SECRET_KEY`, ou se `GIRO_REDES_PROXY` estiver vazia, inválida ou aberta (`/0`). Pela R-03 da revisão T-050 (T-052), recusa também: chave ou pepper com o valor do `.env.example` (a chave é comparada sem o id, então trocar só o `1:` não passa), a mesma chave em `GIRO_CHAVE_DADOS_PESSOAIS` e `GIRO_CHAVE_SEGREDOS`, chave que não decodifica para 32 bytes, pepper com menos de 32 bytes e pepper igual a `DJANGO_SECRET_KEY` ou `JWT_SIGNING_KEY`. Testes `test_r03_*` em `backend/tests/test_producao.py`. Fixa `SHOW_PUBLIC_IF_NO_TENANT_FOUND = False` (host desconhecido dá 404, S-16), HSTS com preload e subdomínios, `Referrer-Policy: same-origin` e `X-Frame-Options: DENY` (S-18).

Frontend: `next.config.ts` envia `Referrer-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Permissions-Policy` e HSTS; `src/middleware.ts` envia a CSP com nonce por requisição (`src/lib/csp.ts`), e o layout raiz é `force-dynamic` para o nonce chegar aos scripts do Next (página pré-renderizada ficava sem nonce, medido). Sentry no frontend, quando entrar, precisa abrir `connect-src`.

**CSP, avaliação da T-052 (sem mudança de código):** (1) `img-src` (T-479): o middleware acrescenta a `img-src` as origens de `GIRO_ARQUIVOS_ORIGEM` (uma ou mais, separadas por espaço; só `https://host[:porta]`, sem caminho nem curinga; valor inválido é ignorado). O compose de produção passa só essa variável ao `frontend`. Ela tem que cobrir o host das URLs assinadas que o boto gera: com `S3_ENDPOINT_URL` próprio e bucket com nome válido de DNS, o botocore atual usa host virtual (`https://<bucket>.<conta>.r2.cloudflarestorage.com`); ponha também a origem do endpoint para o estilo de caminho. Para o R2: `GIRO_ARQUIVOS_ORIGEM="https://giro-arquivos.<conta>.r2.cloudflarestorage.com https://<conta>.r2.cloudflarestorage.com"` no Doppler (prd). Vazia, a CSP fica como antes (dev usa a rota de mesma origem). Nenhuma tela embute PDF em iframe/embed, então `frame-src` não entra e `object-src 'none'` continua. Mudou a variável: recrie o contêiner `frontend` (lida em execução, sem rebuild). (2) `connect-src 'self'`: certo, porque `NEXT_PUBLIC_API_URL` fica vazia em todos os ambientes (cookie `__Host-`, ADR 0013); o Sentry do frontend vai precisar do host do DSN. (3) `force-dynamic` na raiz: aceito; os arquivos de `_next/static` continuam com cache longo, só o HTML deixa de ser estático, e o app é autenticado. Registrar no PR.

**Fica para o deploy (regra de rede):** o Django só alcançável pelo proxy reverso, que deve também sobrescrever `X-Forwarded-For` e `X-Forwarded-Proto` e repassar `Host`. Sem isso `GIRO_REDES_PROXY` não protege.

## Auditoria de dependências (T-361, M-04 da T-355)

`make auditoria-deps` (ou `sh infra/scripts/auditoria-deps.sh [pip|npm]`) roda o `pip-audit -r backend/requirements.txt` e o `npm audit --omit=dev` do frontend. Precisa de `pip-audit` (`pipx install pip-audit`), node e npm no computador.

- **Quando falha:** qualquer aviso do `pip-audit` (ele não separa por gravidade) e aviso **alto ou crítico** do `npm audit`, salvo as exceções abaixo.
- **Quando roda no CI:** `.github/workflows/auditoria.yml`, em todo PR que mude `requirements*.txt`, `package.json`, `package-lock.json` ou a lista de exceções, no push para a `main` nesses arquivos e toda segunda-feira (aviso novo aparece sem o código mudar). O deploy não tem script no repositório ainda (hoje só o `teste-subida-producao.sh`); quando o do desenho de produção (M-02) existir, ele chama `sh infra/scripts/auditoria-deps.sh` antes de subir.
- **Como registrar uma exceção:** uma linha em `infra/auditoria/excecoes.txt`, `pip | <ID> | <validade AAAA-MM-DD> | <justificativa>` (ou `npm | <GHSA> | ...`). Só para aviso que não dá para corrigir agora e que o Giro não alcança; a justificativa diz por quê e quem acompanha. Validade de no máximo 90 dias: vencida, a auditoria volta a falhar. O PR que acrescenta a linha passa pela Segurança. A lista começa vazia.
