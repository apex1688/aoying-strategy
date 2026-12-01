#!/usr/bin/env bash
# Local runner for the aoying-strategy pipeline (localised copy).
#
#   collect -> klines -> [xanalyze] -> analyze -> extras -> report -> build_site
#
# Rules honoured by this script:
#   * any step failure exits non-zero (no `|| true` swallowing)
#   * every step prints its name and elapsed seconds
#   * no git commit/push, no systemd/cron, no production (/var/www/aoying) writes
#   * all egress goes through AOYING_PROXY (default: LAN resin HTTP entry)
#
# Env knobs
#   AOYING_PROXY        proxy for all outbound HTTP (default http://192.168.0.19:2268)
#   AOYING_KLINE_SYMBOLS  comma list of symbols to limit klines to (smoke runs)
#   AOYING_KLINE_MAX      cap the number of symbols klines fetches (0 = no cap)
#   AOYING_KLINE_WORKERS  klines concurrency (hard-capped at 3: shared egress IP)
#   SKIP_XAN=1         skip the X-post chain (xanalyze) entirely
#   RUN_SEED=1         re-run the repo-artifact seed backfill before collecting
set -uo pipefail

BASE=/mnt/apex20260930/apps/aoying-strategy/local-pipeline
PY=${PY:-/mnt/apex20260930/apps/aoying-strategy/.venv/bin/python}
export AOYING_PROXY=${AOYING_PROXY:-http://192.168.0.19:2268}
export AOYING_KLINE_WORKERS=${AOYING_KLINE_WORKERS:-3}

cd "$BASE/scripts" || { echo "FAIL: cannot cd $BASE/scripts"; exit 1; }
T_ALL=$(date +%s)

echo "=============================================================="
echo " aoying local pipeline | $(date '+%F %T %Z')"
echo " proxy    : $AOYING_PROXY"
echo " python   : $PY"
echo " klines   : symbols=${AOYING_KLINE_SYMBOLS:-<all>} max=${AOYING_KLINE_MAX:-0} workers=${AOYING_KLINE_WORKERS}"
echo "=============================================================="

step() {                      # step <name> <cmd...>
  local name="$1"; shift
  local t0 t1 rc
  t0=$(date +%s)
  echo ""
  echo "── [$name] start $(date '+%T')"
  "$@"
  rc=$?
  t1=$(date +%s)
  echo "── [$name] exit=$rc elapsed=$((t1-t0))s"
  if [ "$rc" -ne 0 ]; then
    echo "FAIL: $name (rc=$rc) - aborting pipeline"
    exit "$rc"
  fi
  return 0
}

if [ "${RUN_SEED:-0}" = "1" ]; then
  step "seed-backfill" "$PY" "$BASE/tools/seed_from_repo.py"
fi

step "collect" "$PY" collect.py

step "klines" "$PY" klines.py

if [ "${SKIP_XAN:-0}" = "1" ]; then
  echo ""
  echo "── [xanalyze] skipped (SKIP_XAN=1)"
else
  t0=$(date +%s)
  echo ""
  echo "── [xanalyze] start $(date '+%T')"
  "$PY" xanalyze.py
  rc=$?
  t1=$(date +%s)
  echo "── [xanalyze] exit=$rc elapsed=$((t1-t0))s"
  if [ "$rc" -eq 3 ]; then
    echo "SKIP: xanalyze needs x_manual_labels.json (author hand labels, not reproducible) - continued"
  elif [ "$rc" -ne 0 ]; then
    echo "FAIL: xanalyze (rc=$rc) - aborting pipeline"
    exit "$rc"
  fi
fi

step "analyze" "$PY" analyze.py
step "extras"  "$PY" extras.py
step "report"  "$PY" report.py
step "build_site" "$PY" build_site.py

T_END=$(date +%s)
echo ""
echo "=============================================================="
echo " pipeline OK | total $((T_END-T_ALL))s"
echo " site-data : $BASE/site-data"
echo " site-build: $BASE/site-build"
echo "=============================================================="
