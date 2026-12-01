#!/usr/bin/env python3
"""Rebuild collect.py bootstrap seeds from the artifacts already in the repo.

collect.py:52-64 (bootstrap) seeds site-data/raw/master from site-data/raw/*.json.
Without those seeds the historical fill history is lost forever (the live endpoint only
returns the newest 6000 rows per fetch).

Source of truth (read-only, upstream repo):
  downloads/positions.csv   -> raw/position-history.json   (108 rows)
  downloads/orders.csv      -> raw/order-history.json      (278 rows)
  downloads/fills.csv       -> raw/trade-history.json      (6994 rows)
  downloads/transfers.csv   -> raw/transfer-history.json   (16 rows)
  data/equity_curve.json    -> raw/performance_charts.json (chart_* daily series)
  data/summary.json         -> raw/performance_charts.json (perf_*/coin_* rollups)
  data/x_posts.json         -> site-data/x_posts.json + site-data/x_posts_all.json
  data/posts_trades.json    -> site-data/posts_trades.json (xanalyze output, see README)

NOTE on honesty: the CSVs are analyze.py OUTPUTS (flattened), not raw endpoint payloads,
so every field is remapped by name. Fields that exist only in the live endpoint payload
cannot be reconstructed and are listed in GAPS below; they are NOT invented.
"""
import csv
import json
import os
import sys
import datetime as dt

REPO = '/mnt/apex20260930/apps/aoying-strategy'
BASE = os.path.join(REPO, 'local-pipeline')
SD = os.path.join(BASE, 'site-data')
RAW = os.path.join(SD, 'raw')

SGT = dt.timezone(dt.timedelta(hours=8))

GAPS = {
    'position-history': [
        'live payload fields not present in downloads/positions.csv are NOT reconstructed '
        '(positionStatus/closeType/netProfit/... ) - analyze.py only reads the mapped ones',
    ],
    'order-history': [
        'live payload fields not present in downloads/orders.csv are NOT reconstructed',
        'position_id in orders.csv is an analyze.py-derived mapping (not a live field) -> dropped',
    ],
    'trade-history': [
        'live payload fields not present in downloads/fills.csv are NOT reconstructed (id/commissionAsset/positionId/...)',
        'repo fills.csv holds 6994 rows but the live endpoint reports 61596 fills -> '
        'history before 2026-11-21 is NOT in the repo and cannot be rebuilt',
    ],
    'transfer-history': [
        'live payload fields not present in downloads/transfers.csv are NOT reconstructed',
    ],
    'performance_charts': [
        'chart_7D_* / chart_30D_* daily series are NOT in the repo (only 90D and 180D were archived)',
        'chart_365D_* raw series are NOT in the repo; chart_ALL_* is seeded from the archived 180D series',
        'coin_*/perf_* rollups come from data/summary.json (real values, no series)',
    ],
    'x_posts': [
        'created_utc / ts are DERIVED from created_sgt (minute precision, seconds set to 00)',
        'labeled is INFERRED as cls in (P,C,M,F); the live labeled flag is not in the repo',
        'x_manual_labels.json (author hand labels) is absent -> xanalyze is skipped, not faked',
    ],
}


def die(msg):
    print('seed: FATAL', msg, file=sys.stderr)
    raise SystemExit(1)


def read_csv(path):
    if not os.path.exists(path):
        die(f'missing source {path}')
    with open(path, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def fnum(v, default=None):
    if v is None or v == '' or v == 'nan':
        return default
    try:
        return float(v)
    except ValueError:
        return default


def fint(v, default=None):
    if v is None or v == '' or v == 'nan':
        return default
    try:
        return int(float(v))
    except ValueError:
        return default


def fbool(v):
    return str(v).strip().lower() in ('true', '1', 'yes')


def snap(rows, meta_note):
    return {'rows': rows, 'meta': meta_note, 'fetched_at': int(dt.datetime.now().timestamp() * 1000)}


# ---------------- position-history ----------------
def seed_positions():
    src = read_csv(os.path.join(REPO, 'downloads', 'positions.csv'))
    rows = []
    for r in src:
        rows.append({
            'positionId': str(r['position_id']).strip(),
            'symbol': r['symbol'],
            'side': r['side'],
            'opened': fint(r['opened_ms']),
            'closed': fint(r['closed_ms']),
            'maxOpenInterest': fnum(r['qty']),
            'avgCost': fnum(r['avg_entry']),
            'avgClosePrice': fnum(r['avg_exit']),
            'closingPnl': fnum(r['pnl_usdt']),
            'leverage': fnum(r['leverage']),
            'roi': fnum(r['roi_reported']),
        })
    return rows


# ---------------- order-history ----------------
def seed_orders():
    src = read_csv(os.path.join(REPO, 'downloads', 'orders.csv'))
    rows = []
    for r in src:
        rows.append({
            'symbol': r['symbol'],
            'side': r['side'],
            'positionSide': r['position_side'],
            'type': r['type'],
            'executedQty': fnum(r['qty']),
            'avgPrice': fnum(r['avg_price']),
            'totalPnl': fnum(r['pnl_usdt']),
            'orderTime': fint(r['order_ms']),
        })
    return rows


# ---------------- trade-history (fills) ----------------
def seed_trades():
    src = read_csv(os.path.join(REPO, 'downloads', 'fills.csv'))
    rows = []
    for r in src:
        rows.append({
            'time': fint(r['time_ms']),
            'symbol': r['symbol'],
            'side': r['side'],
            'positionSide': r['position_side'],
            'price': fnum(r['price']),
            'qty': fnum(r['qty']),
            'quantity': fnum(r['notional_usdt']),
            'fee': fnum(r['fee']),
            'realizedProfit': fnum(r['realized_pnl']),
            'activeBuy': fbool(r['active_buy']),
        })
    return rows


# ---------------- transfer-history ----------------
def seed_transfers():
    src = read_csv(os.path.join(REPO, 'downloads', 'transfers.csv'))
    rows = []
    for r in src:
        rows.append({
            'time': fint(r['time_ms']),
            'amount': fnum(r['amount']),
            'coin': r['coin'],
            'from': r['frm'],
            'to': r['to'],
            'transType': r['type'],
        })
    return rows


# ---------------- performance_charts ----------------
def seed_perf():
    eq = json.load(open(os.path.join(REPO, 'data', 'equity_curve.json')))
    sm = json.load(open(os.path.join(REPO, 'data', 'summary.json')))
    bd = eq.get('binance_daily') or {}
    perf = {}
    for dtp in ('ROI', 'PNL', 'AUM', 'MDD'):
        s = bd.get(f'{dtp.lower()}_180d') or []
        if s:
            perf[f'chart_ALL_{dtp}'] = s
            perf[f'chart_180D_{dtp}'] = s
    for dtp in ('ROI', 'PNL'):
        s = bd.get(f'{dtp.lower()}_90d') or []
        if s:
            perf[f'chart_90D_{dtp}'] = s
    for k, v in (sm.get('binance_performance') or {}).items():
        perf[k] = v
    for k, v in (sm.get('asset_preference') or {}).items():
        perf[k] = v
    return perf


# ---------------- x posts ----------------
def seed_xposts():
    src = json.load(open(os.path.join(REPO, 'data', 'x_posts.json')))
    out = []
    for p in src:
        sgt = dt.datetime.strptime(p['created_sgt'], '%Y-%m-%d %H:%M').replace(tzinfo=SGT)
        utc = sgt.astimezone(dt.timezone.utc)
        q = dict(p)
        q['created_utc'] = utc.strftime('%Y-%m-%dT%H:%M:%S')
        q['ts'] = int(utc.timestamp() * 1000)
        q['is_reply'] = bool(p.get('reply'))
        q['labeled'] = p.get('cls') in ('P', 'C', 'M', 'F')
        out.append(q)
    return out


def main():
    os.makedirs(os.path.join(RAW, 'master'), exist_ok=True)
    seeds = {
        'position-history': seed_positions(),
        'order-history': seed_orders(),
        'trade-history': seed_trades(),
        'transfer-history': seed_transfers(),
    }
    report = {}
    for ep, rows in seeds.items():
        json.dump(snap(rows, [{'page': 0, 'n': len(rows), 'total': len(rows),
                               'source': 'repo-artifact-backfill'}]),
                  open(os.path.join(RAW, f'{ep}.json'), 'w'), ensure_ascii=False)
        report[ep] = len(rows)

    perf = seed_perf()
    json.dump(perf, open(os.path.join(RAW, 'performance_charts.json'), 'w'), ensure_ascii=False)
    report['performance_charts_keys'] = sorted(perf.keys())

    xp = seed_xposts()
    json.dump(xp, open(os.path.join(SD, 'x_posts.json'), 'w'), ensure_ascii=False)
    json.dump(xp, open(os.path.join(SD, 'x_posts_all.json'), 'w'), ensure_ascii=False)
    report['x_posts'] = len(xp)

    # posts_trades.json is an xanalyze.py output. xanalyze cannot run (manual labels absent),
    # so the repo's own artifact is used as-is instead of fabricating one.
    pt_src = os.path.join(REPO, 'data', 'posts_trades.json')
    if os.path.exists(pt_src):
        json.dump(json.load(open(pt_src)), open(os.path.join(SD, 'posts_trades.json'), 'w'),
                  ensure_ascii=False)
        report['posts_trades'] = 'copied from repo data/posts_trades.json (xanalyze output, not recomputed)'

    json.dump({'sources': {k: os.path.join(REPO, 'downloads', k) for k in ('positions.csv', 'orders.csv', 'fills.csv', 'transfers.csv')},
               'counts': report, 'gaps': GAPS},
              open(os.path.join(BASE, 'evidence', 'seed_backfill_report.json'), 'w'),
              ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    for ep, gaps in GAPS.items():
        for g in gaps:
            print(f'GAP[{ep}]: {g}', file=sys.stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
