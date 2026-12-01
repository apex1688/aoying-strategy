"""Incremental Binance USD-M kline fetcher. Merges into site-data/klines/{iv}/{SYM}.csv."""
import requests, json, time, os, csv, sys
import numpy as np
from concurrent.futures import ThreadPoolExecutor
# proxy: env AOYING_PROXY wins, default = LAN resin HTTP entry (no credentials).
_PROXY=os.environ.get('AOYING_PROXY','http://192.168.0.19:2268').strip()
P={'https':_PROXY} if _PROXY else None
# egress concurrency cap (AGENTS.md: the shared egress IP is throttled by upstreams)
WORKERS=int(os.environ.get('AOYING_KLINE_WORKERS','3') or 3)
# optional scope limit for smoke runs: AOYING_KLINE_SYMBOLS=BTCUSDT,ETHUSDT / AOYING_KLINE_MAX=2
_only=[s.strip() for s in (os.environ.get('AOYING_KLINE_SYMBOLS','') or '').split(',') if s.strip()]
_max=int(os.environ.get('AOYING_KLINE_MAX','0') or 0)
OUT='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-data/klines'; M='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-data/raw/master'
pos=json.load(open(f'{M}/position-history.json')); ords=json.load(open(f'{M}/order-history.json'))
syms=sorted(set(r['symbol'] for r in pos)|set(r['symbol'] for r in ords))
if _only: syms=[s for s in syms if s in set(_only)]
if _max>0: syms=syms[:_max]
if not syms: print('klines: no symbols in scope (check AOYING_KLINE_SYMBOLS / AOYING_KLINE_MAX)',file=sys.stderr)
NOW=int(time.time()*1000)
MS={'1m':60_000,'5m':300_000,'15m':900_000,'1h':3_600_000,'4h':14_400_000,'1d':86_400_000}
LOOK={'1d':400,'4h':120,'1h':40,'15m':12,'5m':5}
S=requests.Session()
def get(sym,iv,start,end):
    rows=[]; t=int(start)
    while t<end:
        d=None
        for a in range(6):
            try:
                r=S.get('https://fapi.binance.com/fapi/v1/klines',params={'symbol':sym,'interval':iv,'startTime':t,'endTime':int(end),'limit':1500},proxies=P,timeout=30)
                if r.status_code==200: d=r.json(); break
                time.sleep(2+a*2)
            except Exception: time.sleep(2+a*2)
        if not d: break
        rows+=d; t=d[-1][0]+MS[iv]
        if len(d)<1500: break
    return [[r[0],r[1],r[2],r[3],r[4],r[5],r[7],r[8],r[9]] for r in rows]
def read(sym,iv):
    f=f'{OUT}/{iv}/{sym}.csv'
    if not os.path.exists(f): return {}
    with open(f) as fh:
        rd=csv.reader(fh); next(rd,None); return {int(r[0]):r for r in rd}
def write(sym,iv,d):
    os.makedirs(f'{OUT}/{iv}',exist_ok=True)
    with open(f'{OUT}/{iv}/{sym}.csv','w',newline='') as f:
        w=csv.writer(f); w.writerow(['open_time','open','high','low','close','volume','quote_volume','trades','taker_buy_base'])
        for k in sorted(d): w.writerow(d[k])
def job(sym):
    ts=[r['opened'] for r in pos if r['symbol']==sym]+[r['closed'] for r in pos if r['symbol']==sym]+[r['orderTime'] for r in ords if r['symbol']==sym]
    lo=min(ts); out={}
    for iv,days in LOOK.items():
        d=read(sym,iv); start=lo-days*864e5
        if d and min(d)<=start+MS[iv]: start=max(d)  # only extend (re-fetch last bar, may have been open)
        for r in get(sym,iv,start,NOW): d[int(r[0])]=[str(x) for x in r]
        write(sym,iv,d); out[iv]=len(d)
    d=read(sym,'1m'); keys=np.array(sorted(d)) if d else np.array([],dtype=np.int64); n0=len(d)
    for t in sorted(set(ts)):
        a,b=int(t-16*36e5),int(min(t+8*36e5,NOW))
        if len(keys):
            i=np.searchsorted(keys,a); j=np.searchsorted(keys,b-MS['1m'],side='right')
            if j-i >= (b-a)//MS['1m']-5: continue   # window already covered
        for r in get(sym,'1m',a,b): d[int(r[0])]=[str(x) for x in r]
    write(sym,'1m',d); out['1m']=len(d); out['1m_new']=len(d)-n0
    return sym,out
if __name__=='__main__':
    with ThreadPoolExecutor(max(1,min(WORKERS,3))) as ex: res=dict(ex.map(job,syms))
    json.dump(res,open(f'{OUT}/_coverage.json','w'),indent=1)
    print('klines updated:',len(res),'symbols; new 1m bars:',sum(v['1m_new'] for v in res.values()))
