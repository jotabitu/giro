#!/bin/sh
# Atualiza a base local de IP para cidade na VPS (ADR 0048, USR-14): baixa a DB-IP "IP to City
# Lite" do mês (CC BY 4.0, sem conta nem chave) para o volume `geoip`, confere o arquivo e troca o
# antigo por renomeação. O backend e o worker releem o arquivo sozinhos pela data de modificação:
# não precisa reiniciar nada. Se falhar, a base que já estava instalada continua valendo.
# Nenhum IP de usuário sai do servidor: só um arquivo público de URL fixa entra.
# Uso: sh infra/deploy/atualizar-geoip.sh   (o timer mensal de infra/backup/systemd/instalar.sh)
set -eu
. "$(dirname "$0")/../backup/comum.sh"

$COMPOSE --profile geoip run --rm --no-deps geoip
registrar "base de IP para cidade atualizada"
