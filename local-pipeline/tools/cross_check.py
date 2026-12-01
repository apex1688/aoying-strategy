#!/usr/bin/env python3
"""Cross-check the locally rebuilt pipeline output against the repo's own artifacts.

The repo's data/*.json were produced by the upstream author on 2026-11-30.
The local pipeline re-derives everything from scratch (real endpoints + backfilled
seeds) on this machine. Comparing them shows whether the localisation changed any
statistic.
"""
import json
import os

REPO = '/mnt/apex20260930/apps/aoying-strategy'
BASE = os.path.join(REPO, 'local-pipeline')
SD = os.path.join(BASE, 'site-data')
L = lambda p: json.load(open(p, encoding='utf-8'))

local_sum = L(os.path.join(SD, 'summary.json'))
repo_sum = L(os.path.join(REPO, 'data', 'summary.json'))
local_tt = L(os.path.join(SD, 'trades_table.json'))
repo_tt = L(os.path.join(REPO, 'data', 'trades_table.json'))
local_eq = L(os.path.join(SD, 'equity_curve.json'))
repo_eq = L(os.path.join(REPO, 'data', 'equity_curve.json'))

rows = []
def cmp(name, a, b, tol=0.0):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        ok = (abs(a - b) <= tol) if tol else (a == b)
        detail = f'local={a} repo={b}'
    else:
        ok = a == b
        detail = f'local={a!r} repo={b!r}'
    rows.append((name, ok, detail))

for grp in ('overall', 'long', 'short'):
    for k in ('n', 'wins', 'win_rate', 'pnl', 'profit_factor', 'median_hold_h', 'median_notional'):
        cmp(f'stats.{grp}.{k}', local_sum['stats'][grp].get(k), repo_sum['stats'][grp].get(k))

cmp('trades_table count', len(local_tt), len(repo_tt))
cmp('trades_table position_id set',
    {str(t['position_id']) for t in local_tt}, {str(t['position_id']) for t in repo_tt})
cmp('equity from_closed_positions count',
    len(local_eq['from_closed_positions']), len(repo_eq['from_closed_positions']))
cmp('equity final cum_pnl',
    local_eq['from_closed_positions'][-1]['cum_pnl'],
    repo_eq['from_closed_positions'][-1]['cum_pnl'], tol=0.01)
cmp('equity curve_v2 points', len(local_eq.get('curve_v2') or []), len(repo_eq.get('curve_v2') or []))
cmp('fills n_fills', local_sum['fills']['n_fills'], repo_sum['fills']['n_fills'])
cmp('orders n', local_sum['orders']['n'], repo_sum['orders']['n'])
cmp('lead nickname', local_sum['lead']['nickname'], repo_sum['lead']['nickname'])
cmp('lead portfolio_id', local_sum['lead']['portfolio_id'], repo_sum['lead']['portfolio_id'])
cmp('lead sharpe', local_sum['lead']['sharpe'], repo_sum['lead']['sharpe'])
cmp('data_as_of_sgt', local_sum['data_as_of_sgt'], repo_sum['data_as_of_sgt'])
cmp('binance_performance keys', sorted(local_sum['binance_performance']), sorted(repo_sum['binance_performance']))

# per-symbol / per-hold breakdown
cmp('stats.by_symbol symbols',
    [s['symbol'] for s in local_sum['stats']['by_symbol']],
    [s['symbol'] for s in repo_sum['stats']['by_symbol']])
cmp('stats.by_hold buckets', sorted(local_sum['stats']['by_hold']), sorted(repo_sum['stats']['by_hold']))

npass = sum(1 for _, ok, _ in rows if ok)
for name, ok, detail in rows:
    print(f'[{"PASS" if ok else "DIFF"}] {name:42s} {detail}')
print()
print(f'CROSS-CHECK: {npass}/{len(rows)} identical, {len(rows)-npass} differ')
json.dump([{'item': n, 'identical': o, 'detail': d} for n, o, d in rows],
          open(os.path.join(BASE, 'evidence', 'cross_check_vs_repo.json'), 'w'),
          ensure_ascii=False, indent=1)
