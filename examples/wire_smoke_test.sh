#!/usr/bin/env bash
# Free cloud database instance: https://freebase.cloud
#
# wire_smoke_test.sh — prove that the three native wire-protocol endpoints answer.
#
# freebase.cloud exposes PostgreSQL, Redis and MongoDB over their real TCP protocols,
# which means the ordinary CLI clients work with no shim. This script asks each one
# the cheapest possible question and reports what came back.
#
# The other twelve engines in the index are reached over the HTTP query API or MCP;
# they are deliberately not tested here, because there is no socket to test.
#
#   export FREEBASE_PG_DSN="postgresql://freebase@HOST:5432/mydb"
#   export FREEBASE_REDIS_URL="redis://HOST:6379"
#   export FREEBASE_MONGO_URI="mongodb://HOST:27017/mydb"
#   ./wire_smoke_test.sh
#
# Any endpoint whose variable is unset is skipped. Any client that is not installed
# is skipped. Exit status is 0 if nothing that ran failed.

set -u

failures=0
ran=0

hr() { printf '%s\n' "------------------------------------------------------------"; }

skip() { printf '  skip: %s\n' "$1"; }

check() {
  local label="$1"; shift
  ran=$((ran + 1))
  printf '  %-12s ' "$label"
  local output
  if output=$("$@" 2>&1); then
    printf 'ok  %s\n' "$(printf '%s' "$output" | tr -d '\r' | tr '\n' ' ' | cut -c1-70)"
  else
    printf 'FAIL\n'
    printf '%s\n' "$output" | sed 's/^/      /'
    failures=$((failures + 1))
  fi
}

hr
printf 'PostgreSQL\n'
if [ -z "${FREEBASE_PG_DSN:-}" ]; then
  skip "FREEBASE_PG_DSN is not set"
elif ! command -v psql >/dev/null 2>&1; then
  skip "psql not installed (apt install postgresql-client)"
else
  check "version" psql "$FREEBASE_PG_DSN" -tAc "SELECT version()"
  check "round trip" psql "$FREEBASE_PG_DSN" -tAc \
    "SELECT count(*) FROM (VALUES (1),(2),(3)) AS t(n)"
  check "tables" psql "$FREEBASE_PG_DSN" -tAc \
    "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"
fi

hr
printf 'Redis\n'
if [ -z "${FREEBASE_REDIS_URL:-}" ]; then
  skip "FREEBASE_REDIS_URL is not set"
elif ! command -v redis-cli >/dev/null 2>&1; then
  skip "redis-cli not installed (apt install redis-tools)"
else
  check "ping" redis-cli -u "$FREEBASE_REDIS_URL" PING
  check "set/expire" redis-cli -u "$FREEBASE_REDIS_URL" SET smoke:test ok EX 60
  check "get" redis-cli -u "$FREEBASE_REDIS_URL" GET smoke:test
  check "ttl" redis-cli -u "$FREEBASE_REDIS_URL" TTL smoke:test
fi

hr
printf 'MongoDB\n'
if [ -z "${FREEBASE_MONGO_URI:-}" ]; then
  skip "FREEBASE_MONGO_URI is not set"
elif ! command -v mongosh >/dev/null 2>&1; then
  skip "mongosh not installed (see mongodb.com/docs/mongodb-shell)"
else
  check "ping" mongosh "$FREEBASE_MONGO_URI" --quiet \
    --eval 'JSON.stringify(db.runCommand({ping: 1}))'
  check "build info" mongosh "$FREEBASE_MONGO_URI" --quiet \
    --eval 'db.version()'
  check "collections" mongosh "$FREEBASE_MONGO_URI" --quiet \
    --eval 'db.getCollectionNames().length'
fi

hr
if [ "$ran" -eq 0 ]; then
  printf 'Nothing ran. Set at least one of FREEBASE_PG_DSN, FREEBASE_REDIS_URL,\n'
  printf 'FREEBASE_MONGO_URI and install the matching client.\n'
  exit 0
fi

printf '%d check(s) run, %d failed\n' "$ran" "$failures"
[ "$failures" -eq 0 ] || exit 1
