#!/usr/bin/env python3
"""Check the rendered site: not a blank page, no JSON load failure, KPI values present.

Reads the DOM dumped by Chrome headless (--dump-dom) and the screenshot.
"""
import html
import json
import os
import re
import sys

BASE = '/mnt/apex20260930/apps/aoying-strategy/local-pipeline'
EVID = os.path.join(BASE, 'evidence')

dom = open(os.path.join(EVID, 'site_rendered.html'), encoding='utf-8').read()
text = re.sub(r'<script.*?</script>', ' ', dom, flags=re.S)
text = re.sub(r'<style.*?</style>', ' ', text, flags=re.S)
text = html.unescape(re.sub(r'<[^>]+>', ' ', text))
text = re.sub(r'\s+', ' ', text).strip()

fail = []


def check(name, ok, detail=''):
    print(f'[{"PASS" if ok else "FAIL"}] {name} {detail}')
    if not ok:
        fail.append(name)


check('no JSON parse error banner', 'Failed to load data' not in text,
      ('FOUND: ' + text[:160]) if 'Failed to load data' in text else '')
check('DOM size indicates real render', len(dom) > 100000, f'({len(dom)} bytes)')
check('visible text length', len(text) > 2000, f'({len(text)} chars)')

# KPI cards: the hero numbers live in .kpi/.k / .v style blocks inside #app
nums = re.findall(r'[-+]?\d[\d,]*(?:\.\d+)?\s*(?:%|U|万|h)?', text)
big = [n for n in nums if re.search(r'\d', n)]
print(f'  numeric tokens in rendered text: {len(big)}')
check('rendered page contains numeric KPI values', len(big) > 50, f'({len(big)} numeric tokens)')

# key business strings that only appear when data loaded (the CN site writes "U", not "USDT")
for token in ('熬鹰', '胜率', '净赚', '笔', 'U'):
    check(f'rendered text contains {token!r}', token in text)

# the hero KPI values that come from site-data/summary.json
hero = [('108 笔', 'closed positions'), ('144 万 U', 'net pnl'), ('74%', 'short win rate'),
        ('2,882,495 U', 'full-period pnl'), ('15.62h', 'median hold'), ('128 次加仓', 'adds')]
for needle, what in hero:
    check(f'KPI present: {what} ({needle})', needle in text)

print()
print('  --- rendered excerpt (first 900 chars) ---')
print(' ', text[:900])
print()
print('RENDER CHECK:', 'ALL PASS' if not fail else f'{len(fail)} FAILED -> {fail}')
raise SystemExit(1 if fail else 0)
