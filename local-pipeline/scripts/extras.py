"""Extra analyses for the 熬鹰 site -> site-data/extras.json
1 full-period reconstruction from Binance daily PnL (365D archive)   3 risk metrics (window + full period)
4 inferred open positions (from orders, labelled as inference)       5 copier/AUM history (detail_history snapshots)
6 macro calendar (macro_calendar.json)                               7 asset classes + fee/funding decomposition
8 lifetime coin mix (performance/coin ALL)"""
import json,os,math,statistics as st,datetime as D,collections
import localjson   # LOCAL PORT: NaN-safe JSON writer
SD='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-data'; M=f'{SD}/raw/master'; HERE=os.path.dirname(os.path.abspath(__file__))
SGT=D.timezone(D.timedelta(hours=8)); UTC=D.timezone.utc
sgt=lambda ms:D.datetime.fromtimestamp(ms/1000,SGT).strftime('%Y-%m-%d %H:%M')
L=lambda f,d=None:json.load(open(f)) if os.path.exists(f) else d
perf=L(f'{M}/performance_charts.json',{}); P=L(f'{SD}/positions.json',[]); O=L(f'{SD}/orders.json',[])
FILLS=L(f'{M}/trade-history.json',[]); DH=L(f'{M}/detail_history.json',[]); DET=(L(f'{SD}/raw/detail.json',{}) or {}).get('data',{})
POSRAW={str(r['positionId']):r for r in L(f'{M}/position-history.json',[])}
XP=L(f'{SD}/x_posts_all.json',[]); CAL=L(f'{HERE}/macro_calendar.json',{'events':[]}); TR=L(f'{M}/transfer-history.json',[])
R={'generated_sgt':D.datetime.now(SGT).strftime('%Y-%m-%d %H:%M')}
P=sorted(P,key=lambda p:p['closed_ms'])
med=lambda a:round(st.median(a),3) if a else None
# ---------------- 1. full period
pnl=perf.get('chart_ALL_PNL') or []; roi=perf.get('chart_ALL_ROI') or []
day=lambda t:D.datetime.fromtimestamp(t/1000,UTC).strftime('%Y-%m-%d')   # 365D stamp = end of that UTC day
daily=[]; prev=0.0
for x in pnl:
    v=float(x['value']); daily.append(dict(d=day(x['dateTime']),cum=round(v,2),delta=round(v-prev,2))); prev=v
w0=P[0]['opened_ms'] if P else None; w0d=day(w0) if w0 else None
pre=[x for x in daily if x['d']<w0d] if w0d else []
pre_pnl=pre[-1]['cum'] if pre else 0.0; total=daily[-1]['cum'] if daily else 0.0
closed_sum=sum(p['pnl_usdt'] for p in P)
top=max(P,key=lambda p:p['pnl_usdt']) if P else None
labeled=[p for p in XP if p.get('labeled') and p.get('cls') in ('P','C','M','F')]
def posts_on(d):
    t0=int(D.datetime.fromisoformat(d+'T00:00:00+00:00').timestamp()*1000); t1=t0+32*3600*1000   # that UTC day + next SGT morning
    return [dict(sgt=p['created_sgt'],cls=p['cls'],text=p['text'][:160],url=p['url']) for p in labeled if t0<=p['ts']<t1][:3]
def ev(rows,k,rev): return [dict(**x,posts=posts_on(x['d'])) for x in sorted(rows,key=lambda x:x[k],reverse=rev)[:6]]
mon=collections.OrderedDict()
for x in daily: mon[x['d'][:7]]=x['cum']
mrows=[];pv=0
for m,v in mon.items(): mrows.append(dict(m=m,pnl=round(v-pv),period=('pre' if w0d and m<w0d[:7] else 'mixed' if w0d and m==w0d[:7] else 'post'))); pv=v
pk=-1e18;mdd=0;pkd=trd=None;cur_pk_d=None
for x in daily:
    if x['cum']>pk: pk=x['cum'];cur_pk_d=x['d']
    if x['cum']-pk<mdd: mdd=x['cum']-pk; pkd=cur_pk_d; trd=x['d']
rec=None
if trd:
    pkv=[x['cum'] for x in daily if x['d']==pkd][0]
    rec=next((x['d'] for x in daily if x['d']>trd and x['cum']>=pkv),None)
trf=[dict(sgt=sgt(t['time']),amount=round(float(t['amount'])),type=t.get('transType')) for t in sorted(TR,key=lambda t:t['time'])]
R['full']=dict(start=daily[0]['d'] if daily else None,end=daily[-1]['d'] if daily else None,n_days=len(daily),total=round(total),
  window_start=w0d,pre_window_pnl=round(pre_pnl),post_window_binance=round(total-pre_pnl),closed_positions_pnl=round(closed_sum),
  pre_share=round(pre_pnl/total,3) if total else None,
  top_trade=dict(asset=top['asset'],side=top['side'],pnl=round(top['pnl_usdt']),opened_sgt=top['opened_sgt'],share_window=round(top['pnl_usdt']/closed_sum,3),share_full=round(top['pnl_usdt']/total,3)) if top else None,
  pnl_ex_top_full=round(total-(top['pnl_usdt'] if top else 0)),
  pos_days=sum(x['delta']>0 for x in daily),neg_days=sum(x['delta']<0 for x in daily),
  best_days=ev(daily,'delta',True),worst_days=ev(daily,'delta',False),
  pre_best=ev(pre,'delta',True)[:5],pre_worst=ev(pre,'delta',False)[:5],
  monthly=mrows,max_dd=dict(u=round(mdd),peak=pkd,trough=trd,recovered=rec),daily=daily,transfers=trf,
  note='Binance daily cumulative PnL (365D chart, archived nightly). Includes unrealised PnL at each daily snapshot, so it differs slightly from summed closed positions.')
# ---------------- 3. risk metrics
def streaks(seq):
    out=collections.Counter(); cur=0; mx=0
    for x in seq+[None]:
        if x is not None and x<0: cur+=1
        else:
            if cur: out[cur]+=1
            mx=max(mx,cur); cur=0
    return mx,dict(sorted(out.items()))
pn=[p['pnl_usdt'] for p in P]; wins=[x for x in pn if x>0]; loss=[x for x in pn if x<=0]
c=pk=0;dd=0;ddpk=ddtr=None;pkt=None
for p in P:
    c+=p['pnl_usdt']
    if c>pk: pk=c;pkt=p['closed_sgt']
    if c-pk<dd: dd=c-pk;ddpk=pkt;ddtr=p['closed_sgt']
ls,lhist=streaks(pn); ws,_=streaks([-x for x in pn])
after_loss=[P[i+1]['notional_usdt'] for i in range(len(P)-1) if P[i]['pnl_usdt']<=0]
after_win=[P[i+1]['notional_usdt'] for i in range(len(P)-1) if P[i]['pnl_usdt']>0]
big_dd_next=[]
for i in range(len(P)-1):
    if P[i]['pnl_usdt']<-50000: big_dd_next.append(P[i+1]['notional_usdt']/max(1,P[i]['notional_usdt']))
win_pos=[p for p in P if p['pnl_usdt']>0]; los_pos=[p for p in P if p['pnl_usdt']<=0]
rw=dict(n=len(P),win_rate=round(len(wins)/len(pn),3) if pn else None,profit_factor=round(sum(wins)/abs(sum(loss)),3) if loss else None,
  payoff=round(st.mean(wins)/abs(st.mean(loss)),3) if wins and loss else None,expectancy=round(st.mean(pn)) if pn else None,
  expectancy_ex_top=round(st.mean(sorted(pn)[:-1])) if len(pn)>1 else None,
  max_dd_u=round(dd),dd_peak=ddpk,dd_trough=ddtr,longest_loss_streak=ls,longest_win_streak=ws,loss_streak_hist=lhist,
  hold_win_med=med([p['hold_hours'] for p in win_pos]),hold_loss_med=med([p['hold_hours'] for p in los_pos]),
  mae_win_med=med([p['mae_pct'] for p in win_pos if p.get('mae_pct') is not None]),mae_loss_med=med([p['mae_pct'] for p in los_pos if p.get('mae_pct') is not None]),
  loss_move_med=med([p['price_move_pct'] for p in los_pos]),loss_move_p90=round(sorted(p['price_move_pct'] for p in los_pos)[max(0,int(len(los_pos)*0.1)-1)],3) if los_pos else None,
  notional_after_loss_med=round(med(after_loss) or 0),notional_after_win_med=round(med(after_win) or 0),
  size_ratio_after_big_loss_med=med(big_dd_next),n_big_losses=len(big_dd_next),
  worst_trade=round(min(pn)) if pn else None,best_trade=round(max(pn)) if pn else None)
# full-period, from Binance ROI (time-weighted, so deposits/withdrawals do not distort it)
rets=[];pv=0.0
for x in roi:
    v=float(x['value']); rets.append((1+v/100)/(1+pv/100)-1); pv=v
def ratio(prs):
    if len(prs)<10: return {}
    rs=[r for d,r in prs]
    mu=st.mean(rs); sd=st.pstdev(rs); dn=math.sqrt(sum(min(0,r)**2 for r in rs)/len(rs))
    eq=1;pk=1;m=0;pkd=prs[0][0];ddp=ddt=None
    for d,r in prs:
        eq*=1+r
        if eq>pk: pk=eq;pkd=d
        if eq/pk-1<m: m=eq/pk-1;ddp=pkd;ddt=d
    bi=max(range(len(rs)),key=lambda i:rs[i]); wi=min(range(len(rs)),key=lambda i:rs[i])
    return dict(n_days=len(rs),sharpe_ann=round(mu/sd*math.sqrt(365),2) if sd else None,sortino_ann=round(mu/dn*math.sqrt(365),2) if dn else None,
                vol_ann=round(sd*math.sqrt(365),3),best_day=round(rs[bi],4),best_day_d=prs[bi][0],worst_day=round(rs[wi],4),worst_day_d=prs[wi][0],
                max_dd_twr=round(m,4),dd_peak=ddp,dd_trough=ddt,pos_share=round(sum(r>0 for r in rs)/len(rs),3))
rd=[(day(x['dateTime']),r) for x,r in zip(roi,rets)]
R['risk']=dict(window=rw,full_twr=ratio(rd),pre_twr=ratio([x for x in rd if w0d and x[0]<w0d]),post_twr=ratio([x for x in rd if w0d and x[0]>=w0d]),
  binance_sharpe=DET.get('sharpRatio'),binance_mdd_180d=(perf.get('perf_180D') or {}).get('mdd'),
  note='Window metrics use closed positions (U). Full-period Sharpe/Sortino/drawdown use day-over-day changes of Binance\'s cumulative ROI (time-weighted), annualised with 365 days, risk-free 0. Estimates only.')
# ---------------- 4. inferred open positions
last_close=collections.defaultdict(int)
for p in P: last_close[(p['symbol'],p['side'].upper())]=max(last_close[(p['symbol'],p['side'].upper())],p['closed_ms'])
og=collections.defaultdict(lambda:dict(qty=0.0,cost=0.0,first=None,last=None,n=0))
for o in O:
    if o.get('position_id'): continue
    ps=(o.get('position_side') or '').upper(); k=(o['symbol'],ps)
    if o['order_ms']<=last_close.get(k,0): continue
    g=og[k]; sgn=1 if o['action']=='open' else -1; g['qty']+=sgn*o['qty']; g['n']+=1
    if o['action']=='open': g['cost']+=o['qty']*o['avg_price']
    g['first']=min(g['first'] or o['order_ms'],o['order_ms']); g['last']=max(g['last'] or 0,o['order_ms'])
og_rows=[dict(symbol=k[0],side=k[1].title(),qty_est=round(g['qty'],4),avg_entry_est=round(g['cost']/max(1e-12,g['qty']),6) if g['qty']>0 else None,
   notional_est=round(g['cost']),first_order_sgt=sgt(g['first']),last_order_sgt=sgt(g['last']),n_orders=g['n']) for k,g in og.items() if g['qty']>1e-9]
lt=DET.get('lastTradeTime'); lastclose=max((p['closed_ms'] for p in P),default=0)
R['open_guess']=dict(rows=og_rows,last_trade_sgt=sgt(int(lt)) if lt else None,last_close_sgt=sgt(lastclose) if lastclose else None,
  orders_until=sgt(max(o['order_ms'] for o in O)) if O else None,positions_hidden=not DET.get('positionShow',False),
  note='Inference only: opening orders after the latest closed position of the same symbol/side, net of later closing orders. Binance hides current positions from non-copiers. Orders are refreshed nightly, so this can lag by up to a day.')
# ---------------- 5. copiers
keys=['currentCopyCount','maxCopyCount','totalCopyCount','mockCopyCount','favoriteCount','aumAmount','copyAum','marginBalance','copierPnl','badgeCopierCount']
series=[dict(t=sgt(s['t']),**{k:(float(s[k]) if s.get(k) not in (None,'') else None) for k in keys}) for s in DH]
days=len(set(s['t'][:10] for s in series))
R['copiers']=dict(series=series,n_snapshots=len(series),n_days=days,status='accumulating' if days<14 else 'ok',min_days=14,
  note='One snapshot per nightly run since 2026-11-30. Correlations with posts/trades are only computed after 14+ days.')
if days>=14:
    def chg(k): 
        v=[s[k] for s in series if s[k] is not None]; return round(v[-1]-v[0],2) if len(v)>1 else None
    R['copiers']['change']={k:chg(k) for k in ('favoriteCount','copyAum','aumAmount','totalCopyCount','mockCopyCount')}
# ---------------- 6. macro
now=D.datetime.now(UTC).strftime('%Y-%m-%dT%H:%M')
R['macro']=dict(upcoming=[dict(e,sgt=D.datetime.fromisoformat(e['utc']+'+00:00').astimezone(SGT).strftime('%Y-%m-%d %H:%M')) for e in CAL['events'] if e['utc']>now][:10],
  n_events=len(CAL['events']),updated=CAL.get('updated'),note=CAL.get('note'))
# ---------------- 7. asset classes + fees
def grp(rows):
    if not rows: return None
    pn=[p['pnl_usdt'] for p in rows]; w=[x for x in pn if x>0]; l=[x for x in pn if x<=0]
    return dict(n=len(rows),win_rate=round(len(w)/len(rows),3),pnl=round(sum(pn)),pf=round(sum(w)/abs(sum(l)),2) if l else None,
      med_hold=med([p['hold_hours'] for p in rows]),med_lev=med([float(p['leverage']) for p in rows]),med_notional=round(med([p['notional_usdt'] for p in rows]) or 0),
      long_pnl=round(sum(p['pnl_usdt'] for p in rows if p['dir']>0)),short_pnl=round(sum(p['pnl_usdt'] for p in rows if p['dir']<0)),
      n_long=sum(p['dir']>0 for p in rows),n_short=sum(p['dir']<0 for p in rows))
cls=collections.defaultdict(list)
for p in P: cls[p['asset_class']].append(p)
H=L(f'{SD}/histograms.json',{}); ses=collections.defaultdict(list)
for r in (H.get('tradfi_entry_session') or {}).get('rows',[]): ses[r['session']].append(r['pnl'])
R['assets']=dict(by_class={k:grp(v) for k,v in cls.items()},
  tradfi_sessions={k:dict(n=len(v),pnl=round(sum(v)),win_rate=round(sum(x>0 for x in v)/len(v),3)) for k,v in ses.items()},
  coin_all=(perf.get('coin_ALL') or {}).get('data'))
cov=[]
f0=min((f['time'] for f in FILLS),default=None)
for p in P:
    if f0 is None or p['opened_ms']<f0: continue
    fs=[f for f in FILLS if f['symbol']==p['symbol'] and p['opened_ms']-1000<=f['time']<=p['closed_ms']+1000 and f['positionSide'].upper()==p['side'].upper()]
    if not fs: continue
    rp=sum(f['realizedProfit'] for f in fs); fee=sum(f['fee'] for f in fs); turn=sum(abs(f['quantity']) for f in fs)
    cov.append(dict(symbol=p['asset'],side=p['side'],opened_sgt=p['opened_sgt'],gross=round(rp,2),fee=round(fee,2),funding_other=round(p['pnl_usdt']-rp-fee,2),net=round(p['pnl_usdt'],2),turnover=round(turn),n_fills=len(fs)))
if cov:
    g=sum(x['gross'] for x in cov); fe=sum(x['fee'] for x in cov); fu=sum(x['funding_other'] for x in cov); tu=sum(x['turnover'] for x in cov)
    rate=abs(fe)/tu if tu else 0
    est_turn=sum(2*p['notional_usdt'] for p in P)
    R['fees']=dict(covered=cov,n_covered=len(cov),gross=round(g),fees=round(fe),funding_other=round(fu),net=round(g+fe+fu),turnover=round(tu),fee_bps=round(rate*1e4,2),
      fee_share_of_gross=round(abs(fe)/abs(g),3) if g else None,est_all_turnover=round(est_turn),est_all_fees=round(est_turn*rate),
      est_fee_share_of_net=round(est_turn*rate/abs(closed_sum),3) if closed_sum else None,
      note='Exact for positions inside the fill window (fills keep only the latest 6,000 rows per fetch, accumulated nightly). funding_other = net position PnL − realised − fees, i.e. funding plus rounding. The all-period figure is an estimate: 2 × max notional × observed fee rate.')
else: R['fees']=None
# per-period stats in USDT (not distorted by the small starting capital)
def ustats(rows,base):
    if not rows: return {}
    pk=base;pkd=None;m=0;ddp=ddt=None
    for x in rows:
        if x['cum']>pk: pk=x['cum'];pkd=x['d']
        if x['cum']-pk<m: m=x['cum']-pk;ddp=pkd;ddt=x['d']
    b=max(rows,key=lambda x:x['delta']); w=min(rows,key=lambda x:x['delta'])
    return dict(max_dd_u=round(m),dd_peak=ddp,dd_trough=ddt,best_u=round(b['delta']),best_d=b['d'],worst_u=round(w['delta']),worst_d=w['d'])
_F=R['full']; _dl=_F['daily']; _ws=_F['window_start']
_pre=[x for x in _dl if x['d']<_ws]; _post=[x for x in _dl if x['d']>=_ws]
_F['period_u']=dict(full=ustats(_dl,0),pre=ustats(_pre,0),post=ustats(_post,_pre[-1]['cum'] if _pre else 0))
_sd=_F['start']; _F['start_capital']=[dict(sgt=t['sgt'],amount=t['amount'],type=t['type']) for t in _F.get('transfers',[]) if t['sgt'][:10]==_sd and 'WITHDRAW' not in t['type']]
localjson.dump(R,f'{SD}/extras.json',indent=None)
s=R['full']; print('extras: full total',s['total'],'pre',s['pre_window_pnl'],'top share full',(s['top_trade'] or {}).get('share_full'),'| risk',R['risk']['window']['max_dd_u'],R['risk']['full_twr'].get('sharpe_ann'),
      '| open_guess',len(og_rows),'| copiers',R['copiers']['n_snapshots'],'| fees',R['fees'] and R['fees']['fee_bps'],'| upcoming',len(R['macro']['upcoming']))
