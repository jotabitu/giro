#!/bin/sh
# Testa as migrações de uma imagem do backend contra uma COPIA do banco de produção (T-535).
#
# Uso, na VPS, com a imagem nova já carregada por enviar-imagens.sh e ANTES do `up -d`:
#   sh infra/scripts/testar-migracao-na-copia.sh giro-backend:v0.3.2
# Saída 0 e "RESULTADO: OK" só se o fluxo do serviço `migrar` passar em todos os schemas e uma
# segunda passada terminar sem erro. No fim mostra a última migração de cada app, por schema.
#
# Segurança (os dados de produção têm pessoas reais):
#   - a cópia sai por pipe entre contêineres (pg_dump -> pg_restore): nada vai ao disco do host;
#   - o banco de produção só é lido. A cópia roda numa rede Docker --internal, sem saída e sem
#     acesso ao db, ao redis ou ao bucket de produção, com senhas aleatórias e sem pgbackrest;
#   - contêiner, rede e arquivos temporários são apagados no fim, mesmo se o teste falhar;
#   - nunca rode isto no PC nem leve a cópia para fora da VPS.
#
# Variáveis: DB_PRODUCAO (padrão deploy-db-1), PG_IMAGEM (padrão: a imagem desse contêiner),
# ENV_PRODUCAO (padrão /etc/giro/producao.env; só as configurações fixas, sem banco, Redis nem Sentry).
set -u
IMAGEM="${1:?imagem do backend (ex.: giro-backend:v0.3.2)}"
DB_PRODUCAO="${DB_PRODUCAO:-deploy-db-1}"
ENV_PRODUCAO="${ENV_PRODUCAO:-/etc/giro/producao.env}"
PG_IMAGEM="${PG_IMAGEM:-$(docker inspect "$DB_PRODUCAO" --format '{{.Image}}')}"
REDE=giro_copia_rede
COPIA=giro-copia-db
gerar() { head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n'; }
SENHA="$(gerar)"
SENHA_APP="$(gerar)"
SENHA_MIG="$(gerar)"
FILTRADO="$(mktemp)"
AVISOS="$(mktemp)"
SAIDA="$(mktemp)"

limpar() {
  docker rm -f "$COPIA" >/dev/null 2>&1
  docker network rm "$REDE" >/dev/null 2>&1
  rm -f "$FILTRADO" "$AVISOS" "$SAIDA"
  echo "==> cópia apagada (contêiner, rede e arquivos temporários)"
}
trap limpar EXIT
trap 'exit 130' INT TERM

echo "==> rede interna e contêiner da cópia (sem arquivamento de WAL, sem pgbackrest)"
docker network create --internal "$REDE" >/dev/null || exit 1
docker run -d --name "$COPIA" --init --network "$REDE" \
  -e POSTGRES_USER=giro -e POSTGRES_DB=giro -e POSTGRES_PASSWORD="$SENHA" \
  -e POSTGRES_PASSWORD_APP="$SENHA_APP" -e POSTGRES_PASSWORD_MIGRACAO="$SENHA_MIG" \
  "$PG_IMAGEM" postgres -c archive_mode=off -c wal_level=replica -c max_connections=100 \
  >/dev/null || exit 1
# A imagem sobe o Postgres duas vezes (init e definitivo): espera os dois.
until docker exec "$COPIA" pg_isready -U giro -d giro >/dev/null 2>&1; do sleep 1; done
sleep 3
until docker exec "$COPIA" pg_isready -U giro -d giro >/dev/null 2>&1; do sleep 1; done

echo "==> papéis (sem senhas) copiados da produção; senhas novas e aleatórias"
docker exec "$DB_PRODUCAO" pg_dumpall -U giro --roles-only --no-role-passwords \
  | docker exec -i "$COPIA" psql -U giro -d postgres -q >/dev/null 2>&1
docker exec "$COPIA" psql -U giro -d postgres -qc "alter role giro_migracao password '$SENHA_MIG'" >/dev/null
docker exec "$COPIA" psql -U giro -d postgres -qc "alter role giro_app password '$SENHA_APP'" >/dev/null

echo "==> copiando o banco de produção (pipe entre contêineres, nada vai ao disco do host)"
docker exec "$DB_PRODUCAO" pg_dump -U giro -d giro -Fc \
  | docker exec -i "$COPIA" pg_restore -U giro -d giro --clean --if-exists >/dev/null 2>"$AVISOS" \
  || { echo "restauração com avisos:"; head -n 8 "$AVISOS"; }

psql_copia() { docker exec "$COPIA" psql -U giro -d giro -At "$@"; }
echo "==> schemas na cópia: $(psql_copia -c "select string_agg(nspname, ', ') from pg_namespace where nspname !~ '^pg_|^information_schema$'")"
echo "==> migrações aplicadas antes (public): $(psql_copia -c "select count(*) from django_migrations")"

# Configurações fixas da aplicação, sem nada que aponte para a produção. O arquivo vem do cofre
# como CHAVE='valor'; o `docker run --env-file` não tira as aspas, então tiramos aqui.
grep -v '^\(DATABASE_URL\|DATABASE_URL_MIGRACAO\|REDIS_URL\|CELERY_\|SENTRY_\)' "$ENV_PRODUCAO" \
  | sed -e "s/='/=/" -e "s/'\$//" > "$FILTRADO"
URL="postgres://giro_migracao:${SENHA_MIG}@${COPIA}:5432/giro"
REDIS_FALSO="redis://:falsa@sem-redis:6379/0"   # a aplicação exige senha; o host não existe

migrar() {
  docker run --rm --network "$REDE" --env-file "$FILTRADO" \
    -e DATABASE_URL="$URL" -e DATABASE_URL_MIGRACAO="$URL" \
    -e POSTGRES_HOST="$COPIA" -e POSTGRES_USER=giro \
    -e REDIS_URL="$REDIS_FALSO" -e CELERY_BROKER_URL="$REDIS_FALSO" \
    -e CELERY_RESULT_BACKEND="$REDIS_FALSO" \
    -e RODAR_MIGRACOES=1 -e CONFERIR_PRIVILEGIOS=1 \
    "$IMAGEM" true
}

echo "==> migrar com $IMAGEM (mesmo fluxo do serviço migrar de produção)"
migrar > "$SAIDA" 2>&1
PRIMEIRA=$?
grep -v '^\s*$' "$SAIDA" | grep -v '^  File\|^    ' | tail -n 60
echo "==> primeira passada: saída $PRIMEIRA"
migrar > "$SAIDA" 2>&1
SEGUNDA=$?
echo "==> segunda passada (deve ser sem efeito): saída $SEGUNDA"

echo "==> última migração de CADA app, por schema:"
for s in public $(psql_copia -c "select schema_name from public.plataforma_empresa where schema_name is not null and schema_name <> 'public' order by 1" 2>/dev/null); do
  echo "  [$s] total=$(psql_copia -c "select count(*) from \"$s\".django_migrations")"
  psql_copia -F ' ' -c "select app, max(name) from \"$s\".django_migrations group by app order by app" | sed 's/^/      /'
done

if [ "$PRIMEIRA" = "0" ] && [ "$SEGUNDA" = "0" ]; then
  echo "RESULTADO: OK"
  exit 0
fi
echo "RESULTADO: FALHOU"
exit 1
