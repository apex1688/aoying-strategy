"""Post-push checks for the live site. Prints OK/WARN lines; exit 1 if the live site is down.
Usage: python3 monitor.py [--wait SECONDS]"""
import json, re, sys, time, datetime, urllib.request
BASE='https://0xverybigorange.github.io/aoying-strategy/'
R='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-build'; SC='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/scripts'
wait=int(sys.argv[sys.argv.index('--wait')+1]) if '--wait' in sys.argv else 600
def get(u):
    req=urllib.request.Request(u+('&' if '?' in u else '?')+'_=%d'%time.time(),headers={'Cache-Control':'no-cache','User-Agent':'aoying-monitor'})
    with urllib.request.urlopen(req,timeout=20) as r: return r.status, r.read().decode('utf-8','replace')
local=open(f'{R}/index.html').read()
want=re.search(r'app\.js\?v=([0-9a-zA-Z]+)',local).group(1)
want_gen=json.load(open(f'{R}/data/summary.json')).get('generated_sgt','')
warn=0; t0=time.time(); st=None; ver=None; gen=None
while True:
    try:
        st,html=get(BASE); m=re.search(r'app\.js\?v=([0-9a-zA-Z]+)',html); ver=m.group(1) if m else None
        _,sj=get(BASE+'data/summary.json'); gen=json.loads(sj).get('generated_sgt','')
    except Exception as e: st=f'error {e}'
    if st==200 and ver==want and gen==want_gen: break
    if time.time()-t0>wait: break
    time.sleep(30)
if st!=200: print(f'FAIL: live site status {st}'); sys.exit(1)
print(f'OK: live 200, app.js v={ver}' + ('' if ver==want else f' (WARN: expected {want})'))
if ver!=want: warn+=1
if gen!=want_gen: print(f'WARN: live summary generated_sgt {gen} != local {want_gen} (Pages may still be deploying)'); warn+=1
tz=datetime.timezone(datetime.timedelta(hours=8)); now=datetime.datetime.now(tz)
try:
    g=datetime.datetime.strptime(want_gen[:16],'%Y-%m-%d %H:%M').replace(tzinfo=tz)
    if (now-g).total_seconds()>36*3600: print(f'WARN: data is stale, generated {want_gen}'); warn+=1
except Exception: pass
try:
    s=json.load(open(f'{SC}/last_collect.json'))
    if (s.get('fill_gap') or {}).get('gap'): print(f"WARN: fills gap — {s['fill_gap']}"); warn+=1
except Exception as e: print(f'WARN: cannot read last_collect.json ({e})'); warn+=1
try:
    for f in ['extras.json','x_posts.json','trades_table.json']:
        c,_=get(BASE+'data/'+f)
        if c!=200: print(f'WARN: data/{f} status {c}'); warn+=1
    c,_=get(BASE+'assets/og.png')
except Exception as e: print(f'WARN: asset check failed ({e})'); warn+=1
print(f'monitor: {warn} warning(s)')
