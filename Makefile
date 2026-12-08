# Alvos do dia a dia. Precisa de Docker com Compose v2 e make.
# No Windows rode pelo Git Bash ou WSL (make não vem no Windows por padrão).

COMPOSE := docker compose
# Com dependências: o pytest precisa do Postgres de pé.
BACKEND_RUN := $(COMPOSE) run --rm backend
FRONTEND_RUN := $(COMPOSE) run --rm --no-deps frontend

.PHONY: help up down logs ps check infra-check backend-check frontend-check seed geoip migrate shell api-schema api-client relogio auditoria-deps

help:
	@echo "make up              sobe tudo (Postgres, Redis, backend, worker, beat, frontend)"
	@echo "make down            para tudo (make down V=1 apaga também os volumes)"
	@echo "make check           infra + backend + frontend"
	@echo "make seed            carrega a empresa Moto Rápida"
	@echo "make geoip          baixa ou atualiza a base de IP para cidade (DB-IP, sem conta; ADR 0048)"
	@echo "make relogio         aplica GIRO_DATA_REFERENCIA do .env (recria backend, worker e beat)"
	@echo "make migrate         migrate_schemas em todos os schemas"
	@echo "make api-schema      gera docs/api/openapi.yaml"
	@echo "make api-client      gera o cliente tipado do frontend"
	@echo "make auditoria-deps  pip-audit e npm audit, com as exceções de infra/auditoria/excecoes.txt"
	@echo "make logs / ps / shell"

.env:
	cp .env.example .env
	@echo ".env criado a partir de .env.example"

up: .env
	$(COMPOSE) up --build -d
	@echo "Frontend em http://localhost:3000 e API em http://localhost:8000/api/schema/ (portas em .env)"

down:
	$(COMPOSE) down $(if $(V),-v,)

logs:
	$(COMPOSE) logs -f --tail=100

ps:
	$(COMPOSE) ps

shell: .env
	$(COMPOSE) exec backend python manage.py shell

migrate: .env
	$(COMPOSE) exec backend python manage.py migrate_schemas --shared --noinput
	$(COMPOSE) exec backend python manage.py migrar_empresas

seed: .env
	$(COMPOSE) exec backend python manage.py seed_moto_rapida

# ADR 0048: baixa a base DB-IP para o volume `geoip` e confere o arquivo antes de trocar o antigo.
# Backend e worker leem o volume só para leitura e passam a usar o arquivo novo sozinhos; se eles
# subiram antes de existir o volume, rode `make up` de novo para montá-lo. Uma vez por mês.
geoip: .env
	$(COMPOSE) --profile geoip run --rm --no-deps geoip

# ADR 0021: backend, worker e beat leem o mesmo .env e ficam sempre na mesma data.
relogio: .env
	$(COMPOSE) up -d --force-recreate backend worker beat

# MSYS_NO_PATHCONV: no Git Bash, impede que /tmp/... vire caminho do Windows.
api-schema: .env
	MSYS_NO_PATHCONV=1 $(COMPOSE) exec backend python manage.py spectacular --urlconf config.urls_openapi --file /tmp/openapi.yaml --validate
	MSYS_NO_PATHCONV=1 $(COMPOSE) cp backend:/tmp/openapi.yaml docs/api/openapi.yaml

api-client: .env
	$(COMPOSE) exec frontend npm run api:gerar

check: infra-check backend-check frontend-check

infra-check: .env
	sh infra/scripts/check-env.sh
	$(COMPOSE) config --quiet

backend-check: .env
	$(BACKEND_RUN) sh -c "ruff check . && ruff format --check . && mypy . && pytest -q"

frontend-check: .env
	$(FRONTEND_RUN) sh -c "npm run lint && npm run typecheck && npm test -- --run && npm run build"

# Precisa de pip-audit (pipx install pip-audit), node e npm no computador; não usa o Compose.
auditoria-deps:
	sh infra/scripts/auditoria-deps.sh
