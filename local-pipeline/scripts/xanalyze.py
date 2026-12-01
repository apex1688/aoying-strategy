"""Posts x Trades analysis for 熬鹰. Inputs: xraw/all_posts.json (or site-data/x_posts_all.json), x_manual_labels.json,
master positions/orders, klines. Output: site-data/posts_trades.json (+ px/<sym>.json timeline data)."""
import json,os,random,bisect,statistics as st,datetime as D,math,sys
sys.path.insert(0,os.path.dirname(__file__))
import xclassify as XC
B='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-data'; M=f'{B}/raw/master'; K=f'{B}/klines'
SGT=D.timezone(D.timedelta(hours=8))
def sgt(ms): return D.datetime.fromtimestamp(ms/1000,SGT).strftime('%Y-%m-%d %H:%M')
random.seed(7)
# ---------- posts
src=f'{B}/x_posts_raw.json'
posts=json.load(open(src)) if os.path.exists(src) else json.load(open(f'{B}/x_posts_all.json'))
# x_manual_labels.json holds the author's ~348 hand-made labels: NOT reproducible and not
# shipped in the repo. Running without it degrades every post to cls='O'/labeled=False and
# would then overwrite site-data/x_posts_all.json with a label-stripped copy (line 19).
# Skip the whole chain instead of silently emitting a fake annotation set.
_LAB=f'{B}/x_manual_labels.json'
if not os.path.exists(_LAB):
    print('SKIP xanalyze: x_manual_labels.json not found (non-reproducible manual labels); '
          'no output written, posts_trades.json / px/* left untouched',file=sys.stderr)
    sys.exit(3)
lab=json.load(open(_LAB))
for p in posts:
    p['auto_cls'],_=XC.classify(p); p['auto_symbols']=XC.syms(p['text'])
    l=lab.get(p['id'])
    if l: p['cls']=l['cls']; p['dir']=l['dir']; p['symbols']=l['symbols']; p['labeled']=True
    else: p['cls']='O'; p['dir']=0; p['symbols']=[s for s in p['auto_symbols']]; p['labeled']=False
json.dump(posts,open(f'{B}/x_posts_all.json','w'),ensure_ascii=False)
# ---------- positions / orders
pos=json.load(open(f'{M}/position-history.json'))
P=[dict(id=str(r['positionId']),sym=r['symbol'],side=1 if r['side'].upper().startswith('L') else -1,o=r['opened'],c=r['closed'],pnl=float(r['closingPnl']),entry=float(r.get('avgCost') or r.get('entryPrice') or 0),exit=float(r.get('avgClosePrice') or 0)) for r in pos]
traded=set(x['sym'] for x in P)
ords=json.load(open(f'{M}/order-history.json'))
EXPAND={'STORAGE':['SKHYNIXUSDT','SNDKUSDT','MUUSDT']}
def psyms(p):
    out=[]
    for s in p['symbols']: out+=EXPAND.get(s,[s])
    return [s for s in dict.fromkeys(out) if s in traded]
# ---------- klines
KC={}
def kl(sym,tf):
    k=(sym,tf)
    if k in KC: return KC[k]
    f=f'{K}/{tf}/{sym}.csv'; T=[];O=[];H=[];L=[];C=[];V=[];TB=[]
    if os.path.exists(f):
        for i,line in enumerate(open(f)):
            if i==0: continue
            a=line.split(','); T.append(int(a[0]));O.append(float(a[1]));H.append(float(a[2]));L.append(float(a[3]));C.append(float(a[4]));V.append(float(a[5]));TB.append(float(a[8]))
    KC[k]=(T,O,H,L,C,V,TB); return KC[k]
STEP={'1m':60000,'5m':300000,'1h':3600000}
def px_at(sym,tf,t):
    T,O,H,L,C,V,TB=kl(sym,tf); i=bisect.bisect_right(T,t)-1
    if i<0 or t-T[i]>STEP[tf]*2: return None
    return C[i]
def win(sym,tf,t0,t1):
    T,O,H,L,C,V,TB=kl(sym,tf); i=bisect.bisect_left(T,t0); j=bisect.bisect_left(T,t1)
    return i,j
def metrics(sym,tf,t,d,horizons,pre):
    """direction-aligned returns (%) from t, plus volume ratio and taker share after vs before"""
    T,O,H,L,C,V,TB=kl(sym,tf)
    if not T: return None
    i=bisect.bisect_right(T,t)-1
    if i<1 or t-T[i]>STEP[tf]*2: return None
    p0=C[i]; out={}
    for h in horizons+[-x for x in pre]:
        j=bisect.bisect_right(T,t+h)-1
        if j<0 or j>=len(T) or abs(T[j]-(t+h))>STEP[tf]*2: return None
        out[h]=d*(C[j]/p0-1)*100 if h>0 else d*(p0/C[j]-1)*100
    n=int(3600000/STEP[tf])  # 1h window
    if i-24*n<0 or i+n>=len(T): return None
    va=sum(V[i+1:i+1+n]); vb=sum(V[i+1-n:i+1]); base=st.median([sum(V[k:k+n]) for k in range(i-24*n,i-n,n)]) or 1
    out['vol_ratio']=va/base
    def tshare(a,b):
        vv=sum(V[a:b]); return (sum(TB[a:b])/vv) if vv else 0.5
    ta=tshare(i+1,i+1+n); tb=tshare(i+1-n,i+1)
    out['taker_after']=ta if d>0 else 1-ta; out['taker_before']=tb if d>0 else 1-tb
    return out
def summarize(rows,keys):
    s={}
    for k in keys:
        v=[r[k] for r in rows if r and k in r]
        if v: s[str(k)]=dict(mean=round(st.mean(v),4),median=round(st.median(v),4),pos_share=round(sum(x>0 for x in v)/len(v),3),n=len(v))
    return s
def compare(real,base,keys):
    """real: list of metric dicts; base: list of lists (per event, baseline metric dicts). z of real mean vs baseline-mean distribution (bootstrap over baseline draws)"""
    out={}
    for k in keys:
        rv=[r[k] for r in real if r and k in r]
        if len(rv)<5: continue
        # build null distribution: for each draw b, take one baseline per event
        draws=[]
        for b in range(300):
            v=[]
            for bl in base:
                bl=[x for x in bl if x and k in x]
                if bl: v.append(random.choice(bl)[k])
            if v: draws.append(st.mean(v))
        mu=st.mean(draws); sd=st.pstdev(draws) or 1e-9
        out[str(k)]=dict(real_mean=round(st.mean(rv),4),real_median=round(st.median(rv),4),base_mean=round(mu,4),z=round((st.mean(rv)-mu)/sd,2),n=len(rv),real_pos_share=round(sum(x>0 for x in rv)/len(rv),3))
    return out
def baseline_times(sym,tf,t,n=40,span=7*86400000):
    T=kl(sym,tf)[0]
    if not T: return []
    lo,hi=max(T[0]+86400000*2,t-span),min(T[-1]-86400000//4,t+span)
    if hi<=lo: return []
    return [random.randint(lo,hi) for _ in range(n)]
H5=[15*60000,30*60000,3600000,4*3600000]; PRE5=[15*60000,3600000]
R={}
# ============ 1. post vs position state
dirposts=[p for p in posts if p['labeled'] and p['cls'] in('P','C','F','M') and p['dir']!=0 and psyms(p)]
state=[]
for p in dirposts:
    t=p['ts']
    for s in psyms(p):
        inpos=[x for x in P if x['sym']==s and x['o']<=t<=x['c']]
        after=[x for x in P if x['sym']==s and t<x['o']<=t+6*3600000]
        before_close=[x for x in P if x['sym']==s and t-6*3600000<=x['c']<t]
        st_='none'; ref=None
        if any(x['side']==p['dir'] for x in inpos): st_='in_same'; ref=[x for x in inpos if x['side']==p['dir']][0]
        elif inpos: st_='in_opposite'; ref=inpos[0]
        elif any(x['side']==p['dir'] for x in after): st_='opens_after'; ref=[x for x in after if x['side']==p['dir']][0]
        elif before_close: st_='closed_before'; ref=before_close[-1]
        row=dict(post_id=p['id'],url=p['url'],sgt=p['created_sgt'],cls=p['cls'],dir=p['dir'],sym=s,state=st_,text=p['text'][:140],impr=p['metrics'].get('impression_count'))
        if ref:
            row.update(pos_id=ref['id'],side=ref['side'],pnl=round(ref['pnl']),opened=sgt(ref['o']),closed=sgt(ref['c']),hold_h=round((ref['c']-ref['o'])/3.6e6,2))
            if st_=='in_same':
                row['entry_to_post_min']=round((t-ref['o'])/60000); row['post_to_close_min']=round((ref['c']-t)/60000)
                row['frac_hold_remaining']=round((ref['c']-t)/max(1,ref['c']-ref['o']),3)
                p0=px_at(s,'5m',t); p1=px_at(s,'5m',ref['c'])
                if p0 and p1: row['move_post_to_close_pct']=round(ref['side']*(p1/p0-1)*100,3)
                pe=px_at(s,'5m',ref['o'])
                if pe and p0: row['move_entry_to_post_pct']=round(ref['side']*(p0/pe-1)*100,3)
                # first reduce order after post (orders exist from Oct 1)
                red=[o for o in ords if o['symbol']==s and o['orderTime']>t and o['orderTime']<=ref['c']+60000 and ((o['positionSide']=='LONG' and o['side']=='SELL') or (o['positionSide']=='SHORT' and o['side']=='BUY'))]
                if red: row['post_to_first_reduce_min']=round((min(o['orderTime'] for o in red)-t)/60000)
            if st_=='opens_after': row['post_to_entry_min']=round((ref['o']-t)/60000)
        state.append(row)
from collections import Counter
cnt=Counter(r['state'] for r in state)
same=[r for r in state if r['state']=='in_same']
def med(v): return round(st.median(v),2) if v else None
R['state']=dict(n_directional_posts_on_traded=len(dirposts),n_pairs=len(state),counts=dict(cnt),
  by_cls={c:dict(Counter(r['state'] for r in state if r['cls']==c)) for c in 'PCFM'},
  in_same=dict(n=len(same),median_entry_to_post_min=med([r['entry_to_post_min'] for r in same]),median_post_to_close_min=med([r['post_to_close_min'] for r in same]),
     share_close_within_2h=round(sum(r['post_to_close_min']<=120 for r in same)/max(1,len(same)),3),share_close_within_6h=round(sum(r['post_to_close_min']<=360 for r in same)/max(1,len(same)),3),
     median_frac_hold_remaining=med([r['frac_hold_remaining'] for r in same]),
     median_move_entry_to_post=med([r['move_entry_to_post_pct'] for r in same if 'move_entry_to_post_pct' in r]),
     median_move_post_to_close=med([r['move_post_to_close_pct'] for r in same if 'move_post_to_close_pct' in r]),
     share_move_post_to_close_pos=round(sum(r.get('move_post_to_close_pct',0)>0 for r in same)/max(1,len(same)),3),
     win_share=round(sum(r['pnl']>0 for r in same)/max(1,len(same)),3),
     reduce_known=sum('post_to_first_reduce_min' in r for r in same),median_post_to_first_reduce_min=med([r['post_to_first_reduce_min'] for r in same if 'post_to_first_reduce_min' in r])))
R['state_rows']=state
# positions with vs without an aligned post during the hold
withp=set(r['pos_id'] for r in same)
def grp(ids):
    xs=[x for x in P if x['id'] in ids]
    return dict(n=len(xs),win=round(sum(x['pnl']>0 for x in xs)/max(1,len(xs)),3),pnl=round(sum(x['pnl'] for x in xs)),median_hold_h=med([(x['c']-x['o'])/3.6e6 for x in xs]))
R['positions_with_inhold_post']=grp(withp); R['positions_without']=grp(set(x['id'] for x in P)-withp)
# ============ 2. event study: posts (5m)
def event_study(evts,tf,H,PRE):
    real=[];base=[]
    for (s,t,d) in evts:
        m=metrics(s,tf,t,d,H,PRE)
        if not m: continue
        real.append(m); base.append([metrics(s,tf,bt,d,H,PRE) for bt in baseline_times(s,tf,t)])
    return compare(real,base,H+[-x for x in PRE]+['vol_ratio','taker_after','taker_before'])
ev_all=[(r['sym'],next(p['ts'] for p in posts if p['id']==r['post_id']),r['dir']) for r in state]
ev_same=[(r['sym'],next(p['ts'] for p in posts if p['id']==r['post_id']),r['dir']) for r in state if r['state']=='in_same']
ev_none=[(r['sym'],next(p['ts'] for p in posts if p['id']==r['post_id']),r['dir']) for r in state if r['state'] in('none','closed_before','opens_after')]
def event_study_matched(evts,tf,H,PRE,key=-3600000):
    real=[];base=[]
    for (s,t,d) in evts:
        m=metrics(s,tf,t,d,H,PRE)
        if not m: continue
        thr=max(0.5*m[key],0.3) if m[key]>0 else None
        bl=[]
        if thr is not None:
            for bt in baseline_times(s,tf,t,n=600,span=14*86400000):
                b=metrics(s,tf,bt,d,H,PRE)
                if b and b[key]>=thr: bl.append(b)
                if len(bl)>=30: break
        else:
            bl=[metrics(s,tf,bt,d,H,PRE) for bt in baseline_times(s,tf,t)]
        if len(bl)>=5: real.append(m); base.append(bl)
    return compare(real,base,H+[-x for x in PRE]+['vol_ratio','taker_after'])
R['post_event_5m_matched']=dict(all=event_study_matched(ev_all,'5m',H5,PRE5),in_same=event_study_matched(ev_same,'5m',H5,PRE5),
   note='baseline restricted to random times in the same symbol (±14d) whose prior-1h move in the post direction was at least half of the post’s own prior-1h move (momentum-matched)')
R['post_event_5m']=dict(all=event_study(ev_all,'5m',H5,PRE5),in_same=event_study(ev_same,'5m',H5,PRE5),no_position=event_study(ev_none,'5m',H5,PRE5),
   horizons_ms=H5,pre_ms=PRE5)
# ============ 3. order-level follower impact (1m, orders since Oct 1)
H1=[60000,3*60000,5*60000,15*60000,60*60000]; PRE1=[5*60000,15*60000,60*60000]
def is_tradfi(s): return s in ('SKHYNIXUSDT','SNDKUSDT','MUUSDT','NVDAUSDT','XAUUSDT','CLUSDT','SPCXUSDT','MSTRUSDT','CRCLUSDT','TSLAUSDT')
def us_closed(t):
    d=D.datetime.fromtimestamp(t/1000,D.timezone(D.timedelta(hours=-5)))  # ET approx (EST)
    return d.weekday()>=5 or not (9.5<=d.hour+d.minute/60<16)
op=[];cl=[]
for o in ords:
    s=o['symbol']; opening=(o['positionSide']=='LONG')==(o['side']=='BUY'); d=1 if o['side']=='BUY' else -1
    (op if opening else cl).append((s,o['orderTime'],d,o))
def order_study(lst,filt=lambda s,t:True):
    ev=[(s,t,d) for (s,t,d,o) in lst if filt(s,t)]
    return event_study(ev,'1m',H1,PRE1) | {'n_orders':len(ev)}
R['order_event_1m']=dict(open_all=order_study(op),close_all=order_study(cl),
   open_crypto=order_study(op,lambda s,t:not is_tradfi(s)),close_crypto=order_study(cl,lambda s,t:not is_tradfi(s)),
   open_tradfi_offhours=order_study(op,lambda s,t:is_tradfi(s) and us_closed(t)),close_tradfi_offhours=order_study(cl,lambda s,t:is_tradfi(s) and us_closed(t)),
   open_tradfi_rth=order_study(op,lambda s,t:is_tradfi(s) and not us_closed(t)),close_tradfi_rth=order_study(cl,lambda s,t:is_tradfi(s) and not us_closed(t)),
   horizons_ms=H1,pre_ms=PRE1,note='d = order side (BUY=+1, SELL=-1). For a close order (e.g. SELL to close a long) a positive pre-return means price had risen into his sell (he exited into strength); a positive post-return means price kept moving in the direction of his close (adverse for anyone still holding the position).')
# ============ 4. exits into post-driven moves (position level)
ex=[]
for x in P:
    ps=[r for r in same if r['pos_id']==x['id']]
    pre=metrics(x['sym'],'5m',x['c'],-x['side'],[3600000],[3600000,4*3600000])  # d=-side: closing direction
    row=dict(id=x['id'],sym=x['sym'],had_post=bool(ps),pnl=x['pnl'])
    if pre: row['pre1h_closing_dir']=pre[-3600000]; row['pre4h_closing_dir']=pre[-4*3600000]; row['post1h_closing_dir']=pre[3600000]
    ex.append(row)
def exs(rows):
    r=[x for x in rows if 'pre1h_closing_dir' in x]
    # closing_dir aligned: pre-return >0 means price moved AGAINST the close direction before close, i.e. in favour of position -> he sold into strength
    return dict(n=len(r),median_fav_move_last1h=med([-x['pre1h_closing_dir'] for x in r]),median_fav_move_last4h=med([-x['pre4h_closing_dir'] for x in r]),
                median_move_1h_after_close_in_pos_dir=med([-x['post1h_closing_dir'] for x in r]),share_reversal_after_close=round(sum(x['post1h_closing_dir']>0 for x in r)/max(1,len(r)),3))
R['exit_context']=dict(with_inhold_post=exs([x for x in ex if x['had_post']]),without=exs([x for x in ex if not x['had_post']]))
# ============ 5. macro events
_CAL=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'macro_calendar.json')))
_now=D.datetime.now(D.timezone.utc).strftime('%Y-%m-%dT%H:%M')
EV=[(e['name'],e['utc']) for e in _CAL['events'] if e['utc']<=_now]
EVT=[(n,int(D.datetime.fromisoformat(s).replace(tzinfo=D.timezone.utc).timestamp()*1000)) for n,s in EV]
def near(x,w=24*3600000):
    hits=[]
    for n,t in EVT:
        if x['o']-w<=t<=x['c'] or abs(x['o']-t)<=w: 
            if n.endswith('earnings') and not ((n.startswith('NVDA') and x['sym']=='NVDAUSDT') or (n.startswith('MU') and x['sym'] in('MUUSDT','SKHYNIXUSDT','SNDKUSDT'))): continue
            hits.append(n)
    return hits
mac=[dict(id=x['id'],sym=x['sym'],ev=near(x),pnl=x['pnl'],side=x['side'],opened=sgt(x['o'])) for x in P]
def g2(rows): return dict(n=len(rows),win=round(sum(r['pnl']>0 for r in rows)/max(1,len(rows)),3),pnl=round(sum(r['pnl'] for r in rows)),avg=round(st.mean([r['pnl'] for r in rows])) if rows else None,median=round(st.median([r['pnl'] for r in rows])) if rows else None)
R['macro']=dict(events=[dict(name=n,sgt=sgt(t)) for n,t in EVT],near_event=g2([r for r in mac if r['ev']]),not_near=g2([r for r in mac if not r['ev']]),
   by_type={k:g2([r for r in mac if any(e==k for e in r['ev'])]) for k in ['FOMC','CPI','NFP','PPI','NVDA earnings','MU earnings']},
   rows=[r for r in mac if r['ev']])
# macro posts count
R['macro_posts']=sum(1 for p in posts if p['cls']=='M')
# ============ 6. copier / AUM
det=json.load(open(f'{B}/raw/detail.json'))['data']
hist=json.load(open(f'{M}/detail_history.json')) if os.path.exists(f'{M}/detail_history.json') else []
R['copiers']=dict(current=det.get('currentCopyCount'),max=det.get('maxCopyCount'),total_ever=det.get('totalCopyCount'),mock=det.get('mockCopyCount'),favorites=det.get('favoriteCount'),
   copy_aum=float(det.get('copyAum') or 0),lead_margin=float(det.get('marginBalance') or 0),copier_pnl=float(det.get('copierPnl') or 0),history_points=len(hist),
   ratio_copy_to_lead=round(float(det.get('copyAum') or 0)/max(1,float(det.get('marginBalance') or 1)),1))
# ============ 7. posting stats
R['posts']=dict(n=len(posts),n_original=sum(not p['is_reply'] for p in posts),n_reply_keyword=sum(p['is_reply'] for p in posts),first=posts[0]['created_sgt'],last=posts[-1]['created_sgt'],
   labeled=sum(p['labeled'] for p in posts),by_cls=dict(Counter(p['cls'] for p in posts)),
   monthly={m:sum(p['created_sgt'][:7]==m for p in posts) for m in sorted(set(p['created_sgt'][:7] for p in posts))})
# notable quotes (hand-picked ids by index at label time)
json.dump(R,open(f'{B}/posts_trades.json','w'),ensure_ascii=False,indent=1)
print(json.dumps({k:R[k] for k in ['state','positions_with_inhold_post','positions_without','exit_context','copiers','posts']},ensure_ascii=False,indent=1)[:6000])
print(json.dumps(R['post_event_5m_matched'],indent=0)[:4000])
print(json.dumps(R['order_event_1m'],indent=0)[:5000])
print(json.dumps({k:R['macro'][k] for k in ['near_event','not_near','by_type']},indent=0))
