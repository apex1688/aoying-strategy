#!/usr/bin/env bash
# Nightly refresh for the 熬鹰 strategy site. Usage: /mnt/apex20260930/apps/aoying-strategy/local-pipeline/scripts/nightly.sh
set -uo pipefail
cd /mnt/apex20260930/apps/aoying-strategy/local-pipeline/scripts
LOG=/mnt/apex20260930/apps/aoying-strategy/local-pipeline/scripts/nightly.log
exec > >(tee -a "$LOG") 2>&1
echo "=== nightly $(date '+%F %T %Z') ==="
# ---- LOCAL PORT: upstream opened an SSH SOCKS tunnel to a remote host; this machine has
# none. All egress goes through the LAN resin HTTP entry instead (no credentials).
PY=${PY:-/mnt/apex20260930/apps/aoying-strategy/.venv/bin/python}
export AOYING_PROXY=${AOYING_PROXY:-http://192.168.0.19:2268}
if ! curl -s -m 12 -x "$AOYING_PROXY" https://fapi.binance.com/fapi/v1/ping >/dev/null 2>&1; then
  echo "FAIL: proxy egress not usable: $AOYING_PROXY"; exit 1
fi
echo "egress proxy: $AOYING_PROXY"
"$PY" collect.py 2>collect.err; RC=$?; cat collect.err
[ $RC = 0 ] || { echo "FAIL: collect"; exit 1; }
NWARN=$(grep -c '^WARN' collect.err 2>/dev/null || true)
"$PY" klines.py    || { echo "FAIL: klines"; exit 1; }
"$PY" analyze.py > analyze.log 2>&1 || { echo "FAIL: analyze (see analyze.log)"; tail -20 analyze.log; exit 1; }
"$PY" xanalyze.py > xanalyze.log 2>&1; RC=$?
if [ $RC = 3 ]; then echo "SKIP xanalyze (manual labels unavailable)"; else
  [ $RC = 0 ] || { echo "FAIL: xanalyze (see xanalyze.log)"; tail -20 xanalyze.log; exit 1; }
fi
"$PY" extras.py    || { echo "FAIL: extras"; exit 1; }
"$PY" report.py    || { echo "FAIL: report"; exit 1; }
"$PY" build_site.py || { echo "FAIL: build_site"; exit 1; }
"$PY" og.py        || echo "WARN: og image not refreshed"
"$PY" stamp.py     || echo "WARN: asset version stamp failed"
"$PY" - <<'PY'
import json,datetime
s=json.load(open('/mnt/apex20260930/apps/aoying-strategy/local-pipeline/scripts/last_collect.json'))
new=s.get('new_positions',[])
print(f"new closed positions: {len(new)} | new orders: {s['order-history']['new']} | new fills: {s['trade-history']['new']} | totals: positions {s['position-history']['total']}, orders {s['order-history']['total']}, fills {s['trade-history']['total']}")
tz=datetime.timezone(datetime.timedelta(hours=8))
for r in sorted(new,key=lambda r:r['opened']):
    o=datetime.datetime.fromtimestamp(r['opened']/1000,tz).strftime('%m-%d %H:%M'); c=datetime.datetime.fromtimestamp(r['closed']/1000,tz).strftime('%m-%d %H:%M')
    print(f"  {r['symbol']:<14} {r['side']:<5} {o} → {c} SGT  PnL {r['closingPnl']:+,.0f} USDT  lev {r['leverage']}x")
PY
# keep a copy of the pipeline (minus logs, local secrets or caches) in the local build tree
"$PY" /mnt/apex20260930/apps/aoying-strategy/local-pipeline/scripts/sync_pipeline.py || echo 'WARN: pipeline mirror failed'
# ---- LOCAL PORT: upstream committed and pushed this site to GitHub Pages here.
# The local pipeline never commits or pushes; site-build/ is a plain output directory.
echo "site: local build only - git commit/push disabled by design (see README-LOCAL.md)"
# ---- LOCAL PORT: upstream checked the live GitHub Pages deployment here; out of scope locally.
echo "site: live-site monitor skipped (local pipeline, production check out of scope)"
[ "${NWARN:-0}" != 0 ] && echo "WARN: collect reported ${NWARN} endpoint warning(s), see above"
echo "=== done $(date '+%T') ==="
