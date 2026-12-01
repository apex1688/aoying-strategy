#!/usr/bin/env python3
"""Relocate the upstream aoying pipeline from /workspace/aoying to this machine.

Only rewrites string literals inside local-pipeline/scripts/*.py and nightly.sh.
Longest-prefix-first so /workspace/aoying/site-data is not eaten by the bare
/workspace/aoying rule. Idempotent: running it twice changes nothing.

Usage: python3 tools/relocate_paths.py [--check]
"""
import os
import re
import sys

BASE = '/mnt/apex20260930/apps/aoying-strategy/local-pipeline'
SCRIPTS = os.path.join(BASE, 'scripts')

# longest first
RULES = [
    ('/workspace/aoying/site-data', f'{BASE}/site-data'),
    ('/workspace/aoying/site-repo', f'{BASE}/site-build'),
    ('/workspace/aoying/scripts', f'{BASE}/scripts'),
    ('/workspace/aoying/xraw', f'{BASE}/xraw'),
    ('/workspace/aoying/screens', f'{BASE}/screens'),
    ('/workspace/aoying/_orders_trades_raw.json', f'{BASE}/_orders_trades_raw.json'),
    ('/workspace/aoying', BASE),
]


def rewrite(text: str) -> str:
    for old, new in RULES:
        text = text.replace(old, new)
    return text


def main() -> int:
    check = '--check' in sys.argv
    targets = sorted(
        f for f in os.listdir(SCRIPTS)
        if f.endswith('.py') or f.endswith('.sh')
    )
    changed, residual = [], []
    for name in targets:
        p = os.path.join(SCRIPTS, name)
        with open(p, encoding='utf-8') as fh:
            src = fh.read()
        out = rewrite(src)
        if '/workspace/aoying' in out:
            residual.append(name)
        if out != src:
            changed.append(name)
            if not check:
                with open(p, 'w', encoding='utf-8') as fh:
                    fh.write(out)
    print(f'relocate: {len(targets)} files scanned, {len(changed)} rewritten, {len(residual)} residual')
    if changed:
        print('rewritten:', ', '.join(changed))
    if residual:
        print('RESIDUAL /workspace/aoying in:', ', '.join(residual))
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
