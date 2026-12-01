"""Fetch latest Binance copy-trading data for the lead and MERGE into site-data/raw/master (never drops records)."""
from bapi import *
import json, time, os, collections, sys
RAW='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-data/raw'; M=RAW+'/master'; os.makedirs(M,exist_ok=True)
F='v1/friendly/future/copy-trade/lead-portfolio/'
U='v1/public/future/copy-trade/lead-portfolio/'
def paged(ep, maxpages=200, size=50):
    rows=[]; meta=[]
    for p in range(1,maxpages+1):
        c,j=call_retry(F+ep, body={'pageNumber':p,'pageSize':size,'portfolioId':PID})
        d=j.get('data') if isinstance(j,dict) else None
        if not isinstance(d,dict): meta.append({'page':p,'err':str(j)[:200]}); break
        l=d.get('list') or []; meta.append({'page':p,'n':len(l),'total':d.get('total')}); rows+=l
        if not l: break
        time.sleep(1.2)
    return rows, meta
def load(name, default):
    f=f'{M}/{name}.json'
    return json.load(open(f)) if os.path.exists(f) else default
def save(name,obj): json.dump(obj,open(f'{M}/{name}.json','w'),ensure_ascii=False)
KEYS={'position-history':lambda r:str(r['positionId']),
      'order-history':lambda r:f"{r['symbol']}|{r['orderTime']}|{r['side']}|{r['positionSide']}|{r['executedQty']}|{r['type']}",
      'transfer-history':lambda r:f"{r['time']}|{r['amount']}|{r.get('transType')}"}
FK=lambda r:f"{r['time']}|{r['symbol']}|{r['side']}|{r['price']}|{r['qty']}|{r['positionSide']}|{r['fee']}|{r['realizedProfit']}"
def merge_unique(old,new,key):
    d={key(r):r for r in old}; added=[]
    for r in new:
        k=key(r)
        if k not in d: added.append(r)
        d[k]=r   # newer snapshot wins (e.g. position status updates)
    return list(d.values()), added
def merge_multiset(old,new,key,tk='time'):
    # identical fills in the same second are legit; keep max multiplicity seen in any snapshot
    co=collections.Counter(key(r) for r in old); cn=collections.Counter(key(r) for r in new)
    byk={}
    for r in old+new: byk.setdefault(key(r),r)
    out=[]; added=0
    for k in set(co)|set(cn):
        n=max(co[k],cn[k]); added+=max(0,cn[k]-co[k]); out+= [byk[k]]*n
    out.sort(key=lambda r:r[tk]); return out, added
def rebase_merge(old,new,dt):
    """Binance window charts are cumulative from the window start, so a rolled window is rebased.
    Keep old points before the new window and shift the new series onto the old baseline at the first overlapping day."""
    if not new: return old
    od={p['dateTime']:p for p in old}; t0=new[0]['dateTime']; adj=lambda v:v
    if t0 in od:
        o=float(od[t0]['value']); n=float(new[0]['value'])
        if dt=='ROI': adj=lambda v,o=o,n=n:((1+o/100)*(1+float(v)/100)/(1+n/100)-1)*100
        else: adj=lambda v,o=o,n=n:float(v)+(o-n)
    out=[p for p in old if p['dateTime']<t0]+[dict(p,value=adj(p['value'])) for p in new]
    return out
def bootstrap():
    # first run: seed master from earlier snapshots
    if os.path.exists(f'{M}/position-history.json'): return
    for ep in KEYS:
        f=f'{RAW}/{ep}.json'
        if os.path.exists(f): save(ep, json.load(open(f))['rows'])
    fills=[]
    for f in [f'{RAW}/trade-history.json','/mnt/apex20260930/apps/aoying-strategy/local-pipeline/_orders_trades_raw.json']:
        if os.path.exists(f):
            d=json.load(open(f)); rows=d.get('rows') or d.get('trades') or []
            fills,_=merge_multiset(fills,rows,FK)
    save('trade-history',fills)
    if os.path.exists(f'{RAW}/performance_charts.json'): save('performance_charts',json.load(open(f'{RAW}/performance_charts.json')))
def main():
    bootstrap(); summ={}
    c,j=call_retry(F+'detail', params={'portfolioId':PID})
    if isinstance(j,dict) and j.get('data'):
        json.dump(j,open(f'{RAW}/detail.json','w'),ensure_ascii=False,indent=1)
        d=j['data']; h=load('detail_history',[])
        snap=dict(t=int(time.time()*1000),**{k:d.get(k) for k in ('currentCopyCount','maxCopyCount','totalCopyCount','mockCopyCount','favoriteCount','aumAmount','copyAum','marginBalance','copierPnl','badgeCopierCount')})
        h.append(snap); save('detail_history',h)
    else: print(f'WARN detail fetch failed: {str(j)[:200]}',file=sys.stderr)
    # performance: keep latest snapshot, but merge daily chart series by dateTime so history beyond 180D survives
    perf=load('performance_charts',{})
    for tr in ['7D','30D','90D','180D']:
        for dt in ['ROI','PNL','AUM','MDD']:
            c,j=call_retry(U+'chart-data',params={'portfolioId':PID,'timeRange':tr,'dataType':dt}); new=j.get('data') if isinstance(j,dict) else None
            if new:
                perf[f'chart_{tr}_{dt}']=new
            time.sleep(0.5)
        for kind,ep in (('perf','performance'),('coin','performance/coin')):
            c,j=call_retry(U+ep,params={'portfolioId':PID,'timeRange':tr})
            if isinstance(j,dict) and j.get('data'): perf[f'{kind}_{tr}']=j['data']
            time.sleep(0.5)
    # 365D daily series (ROI/PNL; AUM/MDD return PnL) -> archive into chart_ALL so nothing rolls off; plus lifetime coin mix
    for dt in ['ROI','PNL']:
        c,j=call_retry(U+'chart-data',params={'portfolioId':PID,'timeRange':'365D','dataType':dt}); new=j.get('data') if isinstance(j,dict) else None
        if new:
            new=[p for p in new if float(p['value'])!=0 or p['dateTime']>=1780444800000]
            perf[f'chart_365D_{dt}']=new; perf[f'chart_ALL_{dt}']=rebase_merge(perf.get(f'chart_ALL_{dt}',[]),new,dt)
        else: print(f'WARN 365D {dt} chart fetch failed: {str(j)[:200]}',file=sys.stderr)
        time.sleep(0.5)
    c,j=call_retry(U+'performance/coin',params={'portfolioId':PID,'timeRange':'ALL'})
    if isinstance(j,dict) and j.get('data'): perf['coin_ALL']=j['data']
    save('performance_charts',perf); json.dump(perf,open(f'{RAW}/performance_charts.json','w'),ensure_ascii=False)
    for ep,key in KEYS.items():
        rows,meta=paged(ep)
        json.dump({'rows':rows,'meta':meta,'fetched_at':int(time.time()*1000)},open(f'{RAW}/{ep}.json','w'),ensure_ascii=False)
        if meta and 'err' in meta[-1]: print(f"WARN {ep} fetch {'failed' if not rows else 'partial ('+str(len(rows))+' rows)'}: {meta[-1]}",file=sys.stderr)
        if ep=='order-history':  # identical orders in the same ms are legit (split orders) -> multiset
            merged,n=merge_multiset(load(ep,[]),rows,key,'orderTime'); added=[None]*n
        else: merged,added=merge_unique(load(ep,[]),rows,key)
        save(ep,merged); summ[ep]={'fetched':len(rows),'new':len(added),'total':len(merged)}
        if ep=='position-history': summ['new_positions']=added
    rows,meta=paged('trade-history')
    if meta and 'err' in meta[-1] and len(rows)<6000: print(f"WARN trade-history fetch partial ({len(rows)} rows): {meta[-1]}",file=sys.stderr)
    json.dump({'rows':rows,'meta':meta,'fetched_at':int(time.time()*1000)},open(f'{RAW}/trade-history.json','w'),ensure_ascii=False)
    old_fills=load('trade-history',[]); prev_max=max((r['time'] for r in old_fills),default=0)
    fetched_min=min((r['time'] for r in rows),default=None)
    gap=bool(rows and prev_max and len(rows)>=6000 and fetched_min>prev_max)
    if gap: print(f'WARN fill gap: oldest fetched fill {fetched_min} is newer than newest stored fill {prev_max}; fills in between are lost',file=sys.stderr)
    summ['fill_gap']=dict(gap=gap,prev_max=prev_max,fetched_min=fetched_min,fetched=len(rows))
    merged,added=merge_multiset(old_fills,rows,FK); save('trade-history',merged)
    summ['trade-history']={'fetched':len(rows),'new':added,'total':len(merged)}
    json.dump(summ,open('/mnt/apex20260930/apps/aoying-strategy/local-pipeline/scripts/last_collect.json','w'),ensure_ascii=False,indent=1)
    for k,v in summ.items():
        if k!='new_positions': print(k,v)
if __name__=='__main__': main()
