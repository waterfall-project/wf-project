#!/bin/bash
# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
# Temporary (US-5370/L2): where the loading of the template of the witness spends its time on a runner.
set -u
cd "$(dirname "$0")/.."
id=$(docker ps --quiet --filter publish=5432)
ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$id")
proxied=$WATERFALL_TEST_DATABASE_URL
direct=postgresql://postgres@$ip:5432/postgres
cg=$(find /sys/fs/cgroup -type d -name "docker-$(docker inspect --format '{{.Id}}' "$id")*" | head -1)
say() { echo "DIAG $*"; }
say "part=$SHARD nproc=$(nproc) model=$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2) threads=$(lscpu | grep -i 'thread(s)' | tr -s ' ')"
pg() { awk '/usage_usec/{print int($2/1000000)}' "$cg/cpu.stat"; }
steal() { awk '/^cpu /{print $9}' /proc/stat; }
idle() { awk '/^cpu /{print $5}' /proc/stat; }
proxy() { for p in $(pgrep docker-proxy); do awk '{print $14+$15}' /proc/$p/stat; done | awk '{n+=$1} END {print n+0}'; }
uv run --frozen python -c 'import coverage, sys; print("DIAG", sys.version.split()[0], coverage.__version__)'
cat > /tmp/alone.py <<'P'
import json, resource, sys, time, warnings, os
import witness_template as wt
warnings.simplefilter("error")
t = wt.Template.planned()
(t.directory / wt._STARTED).write_text(json.dumps({"deadline": time.time()}))
b = time.monotonic()
wt.load(t, os.environ["WATERFALL_TEST_DATABASE_URL"])
s = time.monotonic() - b
u = resource.getrusage(resource.RUSAGE_SELF)
print(f"DIAG alone {sys.argv[1]} seconds={s:.0f} python={u.ru_utime + u.ru_stime:.0f}", flush=True)
wt.dropped(t, os.environ["WATERFALL_TEST_DATABASE_URL"])
P
export PYTHONPATH=tests:src:.:../tools/src
alone() {
  local p s i x; p=$(pg); s=$(steal); i=$(idle); x=$(proxy)
  WATERFALL_TEST_DATABASE_URL=$2 COVERAGE_FILE=/tmp/cov.$1 uv run --frozen "${@:3}" /tmp/alone.py "$1" | grep DIAG
  say "alone $1 postgres=$(( $(pg)-p )) steal_cs=$(( $(steal)-s )) idle_cs=$(( $(idle)-i )) proxy_cs=$(( $(proxy)-x ))"
}
alone plain-proxied "$proxied" python
alone traced-proxied "$proxied" python -m coverage run
alone traced-direct "$direct" python -m coverage run
unset PYTHONPATH
# The tests as they are, until the template is loaded.
s=$(steal); i=$(idle); x=$(proxy); p=$(pg); b=$(date +%s)
setsid uv run --frozen pytest -n "$(nproc)" --maxprocesses 8 --dist worksteal --quiet --cov --cov-report= --shard="$SHARD" > /tmp/before.log 2>&1 &
run=$!
until grep -hs "loading took" /tmp/waterfall-witness-*/loading.log || ! kill -0 $run 2>/dev/null; do sleep 1; done | sed 's/^/DIAG as-it-is /'
say "as-it-is wall=$(( $(date +%s)-b )) postgres=$(( $(pg)-p )) steal_cs=$(( $(steal)-s )) idle_cs=$(( $(idle)-i )) proxy_cs=$(( $(proxy)-x ))"
kill -TERM -- -$run; sleep 15; kill -KILL -- -$run; sleep 3
psql -h "$ip" -U postgres -qAtc "SELECT format('DROP DATABASE %I WITH (FORCE)', datname) FROM pg_database WHERE datname LIKE 'waterfall%'" | psql -h "$ip" -U postgres -q
rm -rf /tmp/waterfall-witness-* .coverage*
case $SHARD in
  1/7) free=4 at=$direct;; 2/7) free=4 at=$direct;;
  3/7) free=2 at=$proxied;; 4/7) free=2 at=$direct;;
  5/7) free=1 at=$proxied;; 6/7) free=1 at=$direct;;
  *) free=0 at=$direct;;
esac
say "variant free=$free at=$at"
s=$(steal); i=$(idle); b=$(date +%s)
WITNESS_FREE=$free WATERFALL_TEST_DATABASE_URL=$at uv run --frozen pytest -n "$(nproc)" --maxprocesses 8 --dist worksteal --quiet --cov --cov-report= --shard="$SHARD" --durations=25 > /tmp/variant.log 2>&1
status=$?
say "variant status=$status wall=$(( $(date +%s)-b )) steal_cs=$(( $(steal)-s )) idle_cs=$(( $(idle)-i ))"
tail -n 60 /tmp/variant.log
exit $status
