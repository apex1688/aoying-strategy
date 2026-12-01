import json, os, math, random, collections
import numpy as np, pandas as pd
from datetime import datetime, timezone, timedelta
import localjson   # LOCAL PORT: NaN-safe JSON writer (bare NaN is invalid JSON -> blank page)
random.seed(42); np.random.seed(42)
SD='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-data'; KD=SD+'/klines'
SGT=timezone(timedelta(hours=8))
def ts(ms,tz=SGT): return datetime.fromtimestamp(ms/1000,tz).strftime('%Y-%m-%d %H:%M:%S')
TRADFI={'SKHYNIX','SNDK','MU','NVDA','CL','SPCX','XAU','CRCL','MSTR','ANT','GOOGL','TSLA','QQQ','XAG'}
def base(sym): return sym[:-4] if sym.endswith('USDT') else sym
def aclass(sym):
    b=base(sym); 
    if b in ('CL','XAU','XAG'): return 'commodity'
    return 'us_stock' if b in TRADFI else 'crypto'

M=SD+'/raw/master'
pos=json.load(open(M+'/position-history.json'))
ords=json.load(open(M+'/order-history.json'))
trans=json.load(open(M+'/transfer-history.json'))
perf=json.load(open(M+'/performance_charts.json'))
for dt in ('ROI','PNL','AUM','MDD'):
    perf.setdefault(f'chart_ALL_{dt}',perf.get(f'chart_180D_{dt}',[]))
detail=json.load(open(SD+'/raw/detail.json'))['data']
fills_all=sorted(json.load(open(M+'/trade-history.json')),key=lambda r:r['time'])

# ---------- klines ----------
IVMS={'1m':60_000,'5m':300_000,'15m':900_000,'1h':3_600_000,'4h':14_400_000,'1d':86_400_000}
_kc={}
def K(sym,iv):
    key=(sym,iv)
    if key in _kc: return _kc[key]
    f=f'{KD}/{iv}/{sym}.csv'
    if not os.path.exists(f): _kc[key]=None; return None
    d=pd.read_csv(f)
    if len(d)<30: _kc[key]=None; return None
    d=d.sort_values('open_time').reset_index(drop=True)
    c,h,l,v=d.close,d.high,d.low,d.volume
    for n in (9,21,50,200): d[f'ema{n}']=c.ewm(span=n,adjust=False).mean()
    d['ma120']=c.rolling(120).mean(); d['ma20']=c.rolling(20).mean()
    dl=c.diff(); up=dl.clip(lower=0); dn=-dl.clip(upper=0)
    rs=up.ewm(alpha=1/14,adjust=False).mean()/dn.ewm(alpha=1/14,adjust=False).mean()
    d['rsi']=100-100/(1+rs)
    m=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
    d['macd']=m; d['macds']=m.ewm(span=9,adjust=False).mean(); d['macdh']=d.macd-d.macds
    sd=c.rolling(20).std(); d['bbu']=d.ma20+2*sd; d['bbl']=d.ma20-2*sd
    d['pctb']=(c-d.bbl)/(d.bbu-d.bbl)
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    d['atr']=tr.ewm(alpha=1/14,adjust=False).mean(); d['rng_atr']=(h-l)/d.atr.shift()
    d['dch']=h.rolling(20).max().shift(); d['dcl']=l.rolling(20).min().shift()
    d['volr']=v/v.rolling(20).mean().shift()
    if iv!='1d':
        day=(d.open_time//86_400_000)
        tp=(h+l+c)/3
        d['vwap']=(tp*v).groupby(day).cumsum()/v.groupby(day).cumsum()
    else: d['vwap']=np.nan
    d['ret6']=c/c.shift(6)-1; d['ret24']=c/c.shift(24)-1
    d['hi24']=h.rolling(24).max(); d['lo24']=l.rolling(24).min()
    d['close_time']=d.open_time+IVMS[iv]
    _kc[key]=d; return d

def snap(sym,iv,t):
    d=K(sym,iv)
    if d is None: return None
    i=np.searchsorted(d.close_time.values,t,side='right')-1  # last bar closed at/before t
    if i<1: return None
    if t-d.close_time.values[i] > 3*IVMS[iv]: return None  # data gap (1m windows)
    r=d.iloc[i]; p=d.iloc[i-3] if i>=3 else d.iloc[0]
    if pd.isna(r.ema21) or (iv!='1m' and i<60): return None
    return r,d.iloc[max(0,i-3):i+1]

COND_DESC={
 'ema9_21':('EMA9 在 EMA21 同向一侧','EMA9 on trade side of EMA21'),
 'ema_cross3':('近3根K线 EMA9/21 同向金叉/死叉','EMA9/21 cross in trade direction within last 3 bars'),
 'above_ema50':('价格在 EMA50 同向一侧','Price on trade side of EMA50'),
 'above_ema200':('价格在 EMA200 同向一侧','Price on trade side of EMA200'),
 'above_ma120':('价格在 MA120 同向一侧','Price on trade side of MA120'),
 'rsi_side':('RSI 同向(多>50/空<50)','RSI on trade side of 50'),
 'rsi_extreme_with':('RSI 顺势极端(多>70/空<30，追单)','RSI extreme in trade direction (chasing: >70 long / <30 short)'),
 'rsi_extreme_against':('RSI 逆势极端(多<30/空>70，抄底摸顶)','RSI extreme against trade (fading: <30 long / >70 short)'),
 'macd_side':('MACD 柱同向','MACD histogram on trade side'),
 'macd_cross3':('近3根 MACD 同向交叉','MACD signal cross in trade direction within last 3 bars'),
 'bb_break_with':('收盘突破布林带同向轨','Close beyond Bollinger band in trade direction'),
 'bb_break_against':('收盘在布林带反向轨外(逆势)','Close beyond Bollinger band against trade (mean-reversion)'),
 'vwap_side':('价格在当日 VWAP 同向一侧','Price on trade side of daily VWAP'),
 'donchian_with':('突破前20根高/低点(顺势突破)','Breakout of prior 20-bar high/low in trade direction'),
 'donchian_against':('跌破/升破前20根反向极值(逆势接)','Break of prior 20-bar extreme against trade'),
 'vol_spike':('成交量 >2倍20均量','Volume > 2x 20-bar average'),
 'atr_bar':('K线振幅 >1.5倍ATR','Bar range > 1.5x ATR'),
 'mom24_with':('前24根K线涨跌与方向一致(动量)','Prior 24-bar return in trade direction (momentum)'),
 'mom24_against':('前24根K线涨跌与方向相反(逆势)','Prior 24-bar return against trade direction (contrarian)'),
 'near_extreme_good':('入场价位于近24根区间有利的1/4(多在低位/空在高位)','Entry in favourable quartile of last-24-bar range (long near low / short near high)'),
}
def conds(r,win,dirn,iv):
    s=dirn; c=r.close; out={}
    out['ema9_21']=(r.ema9-r.ema21)*s>0
    e=(win.ema9-win.ema21).values
    out['ema_cross3']=bool(len(e)>=2 and any((e[k-1]*s<=0) and (e[k]*s>0) for k in range(1,len(e))))
    out['above_ema50']=(c-r.ema50)*s>0
    out['above_ema200']=(c-r.ema200)*s>0
    out['above_ma120']=None if pd.isna(r.ma120) else bool((c-r.ma120)*s>0)
    out['rsi_side']=(r.rsi-50)*s>0
    out['rsi_extreme_with']=(r.rsi>70) if s>0 else (r.rsi<30)
    out['rsi_extreme_against']=(r.rsi<30) if s>0 else (r.rsi>70)
    out['macd_side']=r.macdh*s>0
    h=win.macdh.values
    out['macd_cross3']=bool(len(h)>=2 and any((h[k-1]*s<=0) and (h[k]*s>0) for k in range(1,len(h))))
    out['bb_break_with']=(c>r.bbu) if s>0 else (c<r.bbl)
    out['bb_break_against']=(c<r.bbl) if s>0 else (c>r.bbu)
    out['vwap_side']=None if pd.isna(r.vwap) else bool((c-r.vwap)*s>0)
    out['donchian_with']=(r.high>r.dch) if s>0 else (r.low<r.dcl)
    out['donchian_against']=(r.low<r.dcl) if s>0 else (r.high>r.dch)
    out['vol_spike']=r.volr>2
    out['atr_bar']=r.rng_atr>1.5
    out['mom24_with']=r.ret24*s>0
    out['mom24_against']=r.ret24*s<0
    rng=r.hi24-r.lo24
    pct=(c-r.lo24)/rng if rng>0 else 0.5
    out['near_extreme_good']=(pct<0.25) if s>0 else (pct>0.75)
    return {k:(None if v is None else bool(v)) for k,v in out.items()}, {'rsi':round(float(r.rsi),2),'pctb':round(float(r.pctb),3) if not pd.isna(r.pctb) else None,'macdh':float(r.macdh),'volr':round(float(r.volr),2) if not pd.isna(r.volr) else None,'range_pct24':round(float(pct),3),'dist_ema50_pct':round(float((c/r.ema50-1)*100),3),'dist_ema200_pct':round(float((c/r.ema200-1)*100),3),'ret24_pct':round(float(r.ret24*100),3) if not pd.isna(r.ret24) else None}

TFS=['1m','5m','15m','1h','4h','1d']
# ---------- positions ----------
P=[]
for r in sorted(pos,key=lambda x:x['opened']):
    dirn=1 if r['side']=='Long' else -1
    hold=(r['closed']-r['opened'])/3.6e6
    notional=r['maxOpenInterest']*r['avgCost']
    lev=float(r['leverage'])
    mv=dirn*(r['avgClosePrice']/r['avgCost']-1)*100
    P.append(dict(position_id=r['positionId'],symbol=r['symbol'],asset=base(r['symbol']),asset_class=aclass(r['symbol']),side=r['side'],dir=dirn,
      opened_ms=r['opened'],closed_ms=r['closed'],opened_sgt=ts(r['opened']),closed_sgt=ts(r['closed']),opened_utc=ts(r['opened'],timezone.utc),
      hold_hours=round(hold,3),avg_entry=r['avgCost'],avg_exit=r['avgClosePrice'],qty=r['maxOpenInterest'],notional_usdt=round(notional,2),
      leverage=lev,margin_est_usdt=round(notional/lev,2),pnl_usdt=round(r['closingPnl'],2),roi_reported=float(r['roi'] or 0),
      price_move_pct=round(mv,4),win=r['closingPnl']>0,
      entry_hour_sgt=int(ts(r['opened'])[11:13]),entry_hour_utc=int(ts(r['opened'],timezone.utc)[11:13]),
      entry_weekday_utc=datetime.fromtimestamp(r['opened']/1000,timezone.utc).weekday()))
# MFE / MAE from 5m (fallback 15m/1h)
for p in P:
    for iv in ('1m','5m','15m','1h'):
        d=K(p['symbol'],iv)
        if d is None: continue
        w=d[(d.open_time+IVMS[iv]>p['opened_ms'])&(d.open_time<p['closed_ms'])]
        if len(w)==0: continue
        need=(p['closed_ms']-p['opened_ms'])/IVMS[iv]
        if iv=='1m' and len(w) < need*0.97: continue   # 1m only kept around timestamps; require full coverage
        hi,lo=w.high.max(),w.low.min()
        if p['dir']>0: mfe=(hi/p['avg_entry']-1)*100; mae=(lo/p['avg_entry']-1)*100
        else: mfe=(1-lo/p['avg_entry'])*100; mae=(1-hi/p['avg_entry'])*100
        p['mfe_pct']=round(mfe,3); p['mae_pct']=round(mae,3); p['mfe_mae_tf']=iv
        p['exit_capture']=round(p['price_move_pct']/mfe,3) if mfe>0 else None
        break
# forward / backward direction-adjusted returns
HZ=[('5m','1m',5),('15m','1m',15),('1h','5m',12),('4h','15m',16),('12h','1h',12),('24h','1h',24),('72h','1h',72)]
def price_at(sym,t):
    for iv in ('1m','5m','15m','1h'):
        d=K(sym,iv)
        if d is None: continue
        i=np.searchsorted(d.open_time.values,t,side='right')-1
        if i<0 or i>=len(d): continue
        if t-d.open_time.values[i] > IVMS[iv]*2: continue
        return float(d.close.values[i])
    return None
def ref_price(sym,t):
    for iv in ('1m','5m','15m','1h'):
        d=K(sym,iv)
        if d is None: continue
        i=np.searchsorted(d.open_time.values,t,side='right')-1
        if 0<=i<len(d) and t-d.open_time.values[i]<IVMS[iv]: return float(d.open.values[i])
    return None
for p in P:
    p['entry_ref_price']=ref_price(p['symbol'],p['opened_ms']) or p['avg_entry']
    p['avg_vs_first_pct']=round(p['dir']*(p['avg_entry']/p['entry_ref_price']-1)*100,3)
    for name,_,_ in HZ:
        hrs={'5m':5/60,'15m':.25,'1h':1,'4h':4,'12h':12,'24h':24,'72h':72}[name]
        a=price_at(p['symbol'],p['opened_ms']+hrs*3.6e6); b=price_at(p['symbol'],p['opened_ms']-hrs*3.6e6)
        p[f'fwd_{name}_pct']=None if a is None or p['opened_ms']+hrs*3.6e6>datetime.now().timestamp()*1000 else round(p['dir']*(a/p['entry_ref_price']-1)*100,3)
        p[f'pre_{name}_pct']=None if b is None else round(p['dir']*(p['entry_ref_price']/b-1)*100,3)
# indicator snapshots
for p in P:
    p['ind']={}
    for iv in TFS:
        s=snap(p['symbol'],iv,p['opened_ms'])
        if s is None: continue
        c,v=conds(s[0],s[1],p['dir'],iv); p['ind'][iv]={'cond':c,'val':v}
# ---------- baseline ----------
t0=min(p['opened_ms'] for p in P); t1=max(p['closed_ms'] for p in P)
BASE={iv:collections.defaultdict(list) for iv in TFS}
NB=60
base_fwd=collections.defaultdict(list); base_pre=collections.defaultdict(list)
for p in P:
    sym=p['symbol']
    for iv in TFS:
        d=K(sym,iv)
        if d is None: continue
        if iv=='1m':
            cand=d.close_time.values[200:]
        else:
            m=(d.close_time>=t0-5*86400000)&(d.close_time<=t1); cand=d.close_time.values[m.values]
            cand=cand[cand>d.close_time.values[min(60,len(d)-1)]]
        if len(cand)==0: continue
        for t in np.random.choice(cand,NB):
            s=snap(sym,iv,int(t)+1)
            if s is None: continue
            c,_=conds(s[0],s[1],p['dir'],iv)
            for k,vv in c.items():
                if vv is not None: BASE[iv][k].append(vv)
    # baseline returns on 1h grid
    d=K(sym,'1h')
    if d is not None:
        m=(d.open_time>=t0)&(d.open_time<=t1-72*3.6e6)
        cand=d.open_time.values[m.values]
        for t in np.random.choice(cand,min(40,len(cand))) if len(cand) else []:
            e=price_at(sym,int(t))
            if not e: continue
            for name,_,_ in HZ:
                hrs={'5m':5/60,'15m':.25,'1h':1,'4h':4,'12h':12,'24h':24,'72h':72}[name]
                a=price_at(sym,int(t+hrs*3.6e6)); b=price_at(sym,int(t-hrs*3.6e6))
                if a: base_fwd[name].append(p['dir']*(a/e-1)*100)
                if b: base_pre[name].append(p['dir']*(e/b-1)*100)
IND=[]
for iv in TFS:
    for k,(zh,en) in COND_DESC.items():
        ev=[p['ind'][iv]['cond'][k] for p in P if iv in p['ind'] and p['ind'][iv]['cond'].get(k) is not None]
        bv=BASE[iv][k]
        if len(ev)<10 or len(bv)<50: continue
        pe=sum(ev)/len(ev); pb=sum(bv)/len(bv)
        se=math.sqrt(max(pb*(1-pb),1e-9)/len(ev)); z=(pe-pb)/se
        # win rate when condition true vs false
        wt=[p['win'] for p in P if iv in p['ind'] and p['ind'][iv]['cond'].get(k) is True]
        wf=[p['win'] for p in P if iv in p['ind'] and p['ind'][iv]['cond'].get(k) is False]
        IND.append(dict(timeframe=iv,condition=k,desc_zh=zh,desc_en=en,n_entries=len(ev),entry_rate=round(pe,4),baseline_rate=round(pb,4),
            lift=round(pe/pb,3) if pb>0 else None,z=round(z,2),n_baseline=len(bv),
            winrate_when_true=round(sum(wt)/len(wt),3) if wt else None,n_true=len(wt),winrate_when_false=round(sum(wf)/len(wf),3) if wf else None))
IND.sort(key=lambda x:-abs(x['z']))
# ---------- orders mapping ----------
O=[]
for o in sorted(ords,key=lambda x:x['orderTime']):
    opening=(o['side']=='BUY' and o['positionSide']=='LONG') or (o['side']=='SELL' and o['positionSide']=='SHORT')
    O.append(dict(symbol=o['symbol'],asset=base(o['symbol']),side=o['side'],position_side=o['positionSide'],type=o['type'],action='open' if opening else 'close',
       qty=o['executedQty'],avg_price=o['avgPrice'],notional_usdt=round(o['executedQty']*o['avgPrice'],2),pnl_usdt=round(o['totalPnl'],2),order_ms=o['orderTime'],order_sgt=ts(o['orderTime']),position_id=None))
for p in P:
    ps='LONG' if p['dir']>0 else 'SHORT'
    mine=[o for o in O if o['symbol']==p['symbol'] and o['position_side']==ps and p['opened_ms']-2000<=o['order_ms']<=p['closed_ms']+2000]
    for o in mine: o['position_id']=p['position_id']
    p['orders_mapped']=len(mine)
    op=[o for o in mine if o['action']=='open']; cl=[o for o in mine if o['action']=='close']
    p['n_open_orders']=len(op) if p['opened_ms']>=1790800000000 else None
    p['n_close_orders']=len(cl) if p['opened_ms']>=1790800000000 else None
    if op and p['opened_ms']>=1790800000000:
        f=op[0]['avg_price']
        adds=[p['dir']*(o['avg_price']/f-1)*100 for o in op[1:]]
        p['add_moves_pct']=[round(a,3) for a in adds]
        p['open_order_types']=dict(collections.Counter(o['type'] for o in op)); p['close_order_types']=dict(collections.Counter(o['type'] for o in cl))
        p['first_order_share']=round(op[0]['qty']/sum(o['qty'] for o in op),3)
# ---------- fills ----------
F=[]
for r in fills_all:
    rate=abs(r['fee'])/r['quantity'] if r['quantity'] else None
    F.append(dict(time_ms=r['time'],time_sgt=ts(r['time']),symbol=r['symbol'],side=r['side'],position_side=r['positionSide'],price=r['price'],qty=r['qty'],
       notional_usdt=r['quantity'],fee=r['fee'],fee_rate_bps=round(rate*1e4,3) if rate else None,realized_pnl=r['realizedProfit'],active_buy=r['activeBuy']))
fr=[f['fee_rate_bps'] for f in F if f['fee_rate_bps']]
fee_hist=collections.Counter(round(x,1) for x in fr).most_common(12)
# bursts: group fills by symbol/side/positionSide with gap<120s
bursts=[]; cur=None
for f in sorted(F,key=lambda x:(x['symbol'],x['side'],x['position_side'],x['time_ms'])):
    k=(f['symbol'],f['side'],f['position_side'])
    if cur and cur['k']==k and f['time_ms']-cur['end']<=120000:
        cur['n']+=1; cur['end']=f['time_ms']; cur['notional']+=f['notional_usdt']; cur['times'].append(f['time_ms'])
    else:
        if cur: bursts.append(cur)
        cur={'k':k,'start':f['time_ms'],'end':f['time_ms'],'n':1,'notional':f['notional_usdt'],'times':[f['time_ms']]}
if cur: bursts.append(cur)
gaps=[]
for b in bursts:
    t=sorted(set(b['times'])); gaps+= [ (t[i]-t[i-1])/1000 for i in range(1,len(t))]
fills_summary=dict(n_fills=len(F),first=F[0]['time_sgt'] if F else None,last=F[-1]['time_sgt'] if F else None,
   fee_rate_bps_top=fee_hist,fee_rate_note='Fee rate is 2.5 bps on crypto perps and 1.25 bps on TradFi perps in every fill observed; it tracks the symbol class, not maker/taker, so maker share cannot be inferred.',fee_rate_by_symbol={k:round(float(v),3) for k,v in pd.DataFrame(F).groupby('symbol').fee_rate_bps.median().items()} if F else None,
   n_bursts=len(bursts),median_fills_per_burst=float(np.median([b['n'] for b in bursts])) if bursts else None,
   median_burst_duration_s=float(np.median([(b['end']-b['start'])/1000 for b in bursts])) if bursts else None,
   median_gap_between_distinct_fill_seconds=float(np.median(gaps)) if gaps else None,
   gap_hist_s=dict(collections.Counter(min(int(g),60) for g in gaps).most_common(15)),
   top_bursts=[dict(symbol=b['k'][0],side=b['k'][1],position_side=b['k'][2],start_sgt=ts(b['start']),dur_s=(b['end']-b['start'])/1000,n=b['n'],notional=round(b['notional'])) for b in sorted(bursts,key=lambda x:-x['notional'])[:15]])
# ---------- aggregates ----------
df=pd.DataFrame([{k:v for k,v in p.items() if k not in('ind','add_moves_pct','open_order_types','close_order_types')} for p in P])
def stats(sub):
    w=sub[sub.pnl_usdt>0]; l=sub[sub.pnl_usdt<=0]
    return dict(n=len(sub),wins=len(w),win_rate=round(len(w)/len(sub),4) if len(sub) else None,pnl=round(sub.pnl_usdt.sum(),2),
      avg_win=round(w.pnl_usdt.mean(),2) if len(w) else None,avg_loss=round(l.pnl_usdt.mean(),2) if len(l) else None,
      profit_factor=round(w.pnl_usdt.sum()/-l.pnl_usdt.sum(),3) if len(l) and l.pnl_usdt.sum()<0 else None,
      median_hold_h=round(sub.hold_hours.median(),2) if len(sub) else None, median_notional=round(sub.notional_usdt.median()) if len(sub) else None)
summary=dict(overall=stats(df),long=stats(df[df.dir>0]),short=stats(df[df.dir<0]))
summary['by_class']={c:stats(df[df.asset_class==c]) for c in df.asset_class.unique()}
summary['by_symbol']=sorted([dict(symbol=s,**stats(df[df.symbol==s])) for s in df.symbol.unique()],key=lambda x:-x['n'])
summary['by_month']={m:stats(df[df.opened_sgt.str[:7]==m]) for m in sorted(df.opened_sgt.str[:7].unique())}
summary['by_leverage']={str(l):stats(df[df.leverage==l]) for l in sorted(df.leverage.unique())}
srt=df.sort_values('pnl_usdt',ascending=False)
summary['top1_share_of_pnl']=round(srt.pnl_usdt.iloc[0]/df.pnl_usdt.sum(),4)
summary['pnl_ex_top1']=round(df.pnl_usdt.sum()-srt.pnl_usdt.iloc[0],2); summary['pnl_ex_top3']=round(df.pnl_usdt.sum()-srt.pnl_usdt.iloc[:3].sum(),2)
bins=[0,0.25,1,4,12,24,72,168,1e9]; labels=['<15m','15m-1h','1-4h','4-12h','12-24h','1-3d','3-7d','>7d']
df['hold_bucket']=pd.cut(df.hold_hours,bins,labels=labels,right=False)
summary['by_hold']={str(b):stats(df[df.hold_bucket==b]) for b in labels if (df.hold_bucket==b).any()}
losers=df[df.pnl_usdt<0]
summary['loser_price_move_pct_quantiles']=losers.price_move_pct.quantile([.1,.25,.5,.75,.9]).round(3).to_dict()
summary['winner_price_move_pct_quantiles']=df[df.pnl_usdt>0].price_move_pct.quantile([.1,.25,.5,.75,.9]).round(3).to_dict()
summary['mae_losers_vs_exit']=[dict(symbol=r.symbol,opened=r.opened_sgt,exit_move=r.price_move_pct,mae=r.get('mae_pct')) for _,r in losers.iterrows()]
if 'mae_pct' in df:
    w=df[df.pnl_usdt>0]
    summary['winners_mae_quantiles']=w.mae_pct.quantile([.1,.25,.5,.75,.9]).round(3).to_dict()
    summary['exit_capture_median_winners']=round(w.exit_capture.median(),3)
summary['hold_hours_quantiles']=df.hold_hours.quantile([.1,.25,.5,.75,.9]).round(2).to_dict()
summary['leverage_counts']=df.leverage.value_counts().sort_index().to_dict()
summary['notional_quantiles']=df.notional_usdt.quantile([.1,.25,.5,.75,.9]).round(0).to_dict()
# returns profile
def agg(lst): 
    a=np.array([x for x in lst if x is not None and not np.isnan(x)]); 
    return dict(n=len(a),mean=round(float(a.mean()),3),median=round(float(np.median(a)),3),pos_share=round(float((a>0).mean()),3),pos_share_nonzero=round(float((a[a!=0]>0).mean()),3) if (a!=0).any() else None) if len(a) else None
RET={'forward':{},'pre':{}}
for name,_,_ in HZ:
    RET['forward'][name]=dict(entries=agg([p.get(f'fwd_{name}_pct') for p in P]),baseline=agg(base_fwd[name]))
    RET['pre'][name]=dict(entries=agg([p.get(f'pre_{name}_pct') for p in P]),baseline=agg(base_pre[name]))
# order stats
od=pd.DataFrame(O)
order_stats=dict(n=len(od),first=od.order_sgt.min(),last=od.order_sgt.max(),type_by_action=od.groupby(['action','type']).size().to_dict(),
   type_counts=od.type.value_counts().to_dict())
order_stats['type_by_action']={f'{a}|{t}':int(v) for (a,t),v in order_stats['type_by_action'].items()}
pp=[p for p in P if p.get('n_open_orders') is not None]
order_stats['positions_with_orders']=len(pp)
order_stats['open_orders_per_position']=dict(collections.Counter(p['n_open_orders'] for p in pp))
order_stats['close_orders_per_position']=dict(collections.Counter(p['n_close_orders'] for p in pp))
adds=[a for p in pp for a in p.get('add_moves_pct',[])]
order_stats['adds_total']=len(adds); order_stats['adds_in_profit_share']=round(sum(1 for a in adds if a>0)/len(adds),3) if adds else None
order_stats['adds_move_quantiles']=pd.Series(adds).quantile([.1,.25,.5,.75,.9]).round(3).to_dict() if adds else None
lc=[o for o in O if o['action']=='close' and o['position_id']]
order_stats['losing_close_types']=dict(collections.Counter(o['type'] for o in lc if o['pnl_usdt']<0))
order_stats['winning_close_types']=dict(collections.Counter(o['type'] for o in lc if o['pnl_usdt']>0))
# histograms
H={}
H['hold_hours']=[dict(bucket=k,**v) for k,v in summary['by_hold'].items()]
H['entry_hour_sgt']=[dict(hour=h,n=int((df.entry_hour_sgt==h).sum()),pnl=round(df[df.entry_hour_sgt==h].pnl_usdt.sum(),2)) for h in range(24)]
H['entry_hour_utc']=[dict(hour=h,n=int((df.entry_hour_utc==h).sum()),pnl=round(df[df.entry_hour_utc==h].pnl_usdt.sum(),2)) for h in range(24)]
H['entry_weekday_utc']=[dict(weekday=d,n=int((df.entry_weekday_utc==d).sum()),pnl=round(df[df.entry_weekday_utc==d].pnl_usdt.sum(),2)) for d in range(7)]
H['leverage']=[dict(leverage=k,**v) for k,v in summary['by_leverage'].items()]
H['pnl_per_trade']=[dict(position_id=p['position_id'],symbol=p['asset'],side=p['side'],opened_sgt=p['opened_sgt'],pnl=p['pnl_usdt']) for p in P]
H['price_move_pct_bins']=dict(pd.cut(df.price_move_pct,[-100,-10,-5,-3,-2,-1,0,1,2,3,5,10,100]).value_counts().sort_index().rename(str).to_dict())
H['exit_hour_sgt']=[dict(hour=h,n=int((pd.to_datetime(df.closed_sgt).dt.hour==h).sum())) for h in range(24)]
# equity
eq=[]; c=0
for p in sorted(P,key=lambda x:x['closed_ms']): c+=p['pnl_usdt']; eq.append(dict(t_ms=p['closed_ms'],t_sgt=p['closed_sgt'],cum_pnl=round(c,2),symbol=p['asset'],pnl=p['pnl_usdt']))
charts={k:v for k,v in perf.items() if k.startswith('chart_')}
equity=dict(from_closed_positions=eq,binance_daily=dict(roi_180d=perf['chart_ALL_ROI'],pnl_180d=perf['chart_ALL_PNL'],aum_180d=perf['chart_ALL_AUM'],mdd_180d=perf['chart_ALL_MDD'],roi_90d=perf['chart_90D_ROI'],pnl_90d=perf['chart_90D_PNL']),
   transfers=[dict(time_sgt=ts(t['time']),time_ms=t['time'],amount=t['amount'],coin=t['coin'],frm=t['from'],to=t['to'],type=t.get('transType')) for t in trans])
# timeframe fit: per-TF mean |z| of top conditions
tf_fit={iv:dict(mean_abs_z=round(float(np.mean([abs(x['z']) for x in IND if x['timeframe']==iv])),3) if any(x['timeframe']==iv for x in IND) else None,
   n_sig_2=sum(1 for x in IND if x['timeframe']==iv and abs(x['z'])>=2),n_tests=sum(1 for x in IND if x['timeframe']==iv),
   n_entries=sum(1 for p in P if iv in p['ind'])) for iv in TFS}
# ---------- write ----------
def W(name,obj): localjson.dump(obj,f'{SD}/{name}')
flat=[]
for p in P:
    q={k:v for k,v in p.items() if k!='ind'}
    for iv,s in p['ind'].items():
        for k,v in s['cond'].items(): q[f'{iv}_{k}']=v
        for k,v in s['val'].items(): q[f'{iv}_{k}']=v
    flat.append(q)
pd.DataFrame(flat).to_csv(f'{SD}/positions.csv',index=False)
W('positions.json',P)
pd.DataFrame(O).to_csv(f'{SD}/orders.csv',index=False); W('orders.json',O)
pd.DataFrame(F).to_csv(f'{SD}/fills.csv',index=False)
pd.DataFrame(equity['transfers']).to_csv(f'{SD}/transfers.csv',index=False)
SUMMARY=dict(generated_sgt=datetime.now(SGT).strftime('%Y-%m-%d %H:%M'),lead=dict(portfolio_id=detail['leadPortfolioId'],nickname=detail['nickname'],description=detail['description'],start_sgt=ts(detail['startTime']),
   followers=detail['currentCopyCount'],total_copiers=detail['totalCopyCount'],closed_lead_count=detail['closeLeadCount'],aum=float(detail['aumAmount']),margin_balance=float(detail['marginBalance']),
   copier_pnl=float(detail['copierPnl']),profit_share=detail['profitSharingRate'],sharpe=detail['sharpRatio'],badge=detail['badgeName'],tags=[t['tagName'] for t in detail['tagItemVos']],x='@thankUcrypto',ai_summary=detail.get('aiSummary'),positions_hidden=not detail['positionShow']),
   binance_performance={k:v for k,v in perf.items() if k.startswith('perf_')},asset_preference={k:v for k,v in perf.items() if k.startswith('coin_')},
   stats=summary,orders=order_stats,fills=fills_summary,returns_profile=RET,timeframe_fit=tf_fit)
W('indicator_stats.json',IND); W('histograms.json',H); W('equity_curve.json',equity)
print(json.dumps(dict(overall=summary['overall'],long=summary['long'],short=summary['short'],tf_fit=tf_fit),ensure_ascii=False,indent=0))

# ---- extra: US session timing for TradFi entries ----
def us_open_utc(dt):
    # US DST 2026: Mar 8 - Nov 1
    dst = datetime(2026,3,8,tzinfo=timezone.utc) <= dt < datetime(2026,11,1,6,tzinfo=timezone.utc)
    return dt.replace(hour=13 if dst else 14,minute=30,second=0,microsecond=0)
sess=collections.Counter(); rows=[]
for p in P:
    if p['asset_class']!='us_stock': continue
    dt=datetime.fromtimestamp(p['opened_ms']/1000,timezone.utc); o=us_open_utc(dt); mins=(dt-o).total_seconds()/60
    wk=dt.weekday()>=5
    if wk: lab='weekend'
    elif mins<-330: lab='asia/overnight'
    elif mins<0: lab='US pre-market'
    elif mins<390: lab='US cash session' if mins>=30 else 'US open 0-30min'
    else: lab='US after-hours'
    if p['asset']=='SKHYNIX' and not wk:
        h=dt.hour
        if 0<=h<6 or (h==23 and dt.minute>=30): lab='KRX session (09:00-15:30 KST)'
    sess[lab]+=1; rows.append(dict(symbol=p['asset'],opened_utc=p['opened_utc'],session=lab,mins_from_us_open=round(mins),pnl=p['pnl_usdt']))
H['tradfi_entry_session']=dict(counts=dict(sess),rows=rows)
W('histograms.json',H)
# per-position chart-ready table (compact)
tbl=[]
for p in P:
    q={k:p.get(k) for k in ['position_id','symbol','asset','asset_class','side','opened_sgt','closed_sgt','hold_hours','avg_entry','avg_exit','entry_ref_price','notional_usdt','leverage','pnl_usdt','price_move_pct','mfe_pct','mae_pct','pre_15m_pct','pre_1h_pct','fwd_1h_pct','fwd_4h_pct','fwd_24h_pct','n_open_orders','n_close_orders']}
    q['signals']={iv:[k for k,v in s['cond'].items() if v] for iv,s in p['ind'].items()}
    q['values']={iv:s['val'] for iv,s in p['ind'].items()}
    tbl.append(q)
W('trades_table.json',tbl)
print('sessions',dict(sess))

# ---- composite hypotheses with joint baseline ----
def feats(sym,t,dirn):
    out={}
    for iv in ('1m','5m','15m','1h','4h','1d'):
        s=snap(sym,iv,t)
        if s is None: return None
        out[iv]=conds(s[0],s[1],dirn,iv)[0]
    return out
def H_momo_low(f): return any(f[iv][k] for iv in ('1m','5m') for k in ('bb_break_with','donchian_with','rsi_extreme_with'))
def H_volburst(f): return f['5m']['vol_spike'] or f['15m']['vol_spike'] or f['1h']['vol_spike']
def H_htf_fade(f): return any(f[iv][k] for iv in ('1h','4h') for k in ('rsi_extreme_against','bb_break_against','donchian_against'))
def H_htf_trend(f): return f['4h']['ema9_21'] and f['4h']['above_ema50'] and f['1d']['above_ma120'] is True
def H_combo(f): return H_htf_fade(f) and H_momo_low(f)
def H_ema_cross_15m_1h(f): return f['15m']['ema_cross3'] or f['1h']['ema_cross3']
def H_macd_cross_15m_1h(f): return f['15m']['macd_cross3'] or f['1h']['macd_cross3']
def H_daily_ma120(f): return f['1d']['above_ma120'] is True
HYP={'lowtf_momentum_breakout':(H_momo_low,'1m/5m 顺势突破（布林外轨、20根高低点、RSI极端）任一成立','1m/5m momentum breakout (BB band, 20-bar high/low, RSI extreme) in trade direction'),
     'volume_burst':(H_volburst,'5m/15m/1h 任一出现 >2倍放量','Volume >2x on 5m, 15m or 1h'),
     'htf_exhaustion_fade':(H_htf_fade,'1h/4h 处在反向极端（RSI超买超卖、布林反向轨外、反向突破20根极值）','1h/4h at an extreme against the trade (RSI, Bollinger, 20-bar extreme)'),
     'htf_exhaustion_plus_lowtf_trigger':(H_combo,'大级别反向极端 + 小级别顺势突破 同时成立','HTF exhaustion against + LTF momentum trigger together'),
     'htf_trend_aligned':(H_htf_trend,'4h EMA9>21 且在EMA50同侧 且日线MA120同侧（顺大势）','4h EMA9/21 + EMA50 aligned and daily MA120 aligned (trend following)'),
     'ema_cross_15m_1h':(H_ema_cross_15m_1h,'15m或1h 近3根 EMA9/21 同向交叉','EMA9/21 cross within 3 bars on 15m or 1h'),
     'macd_cross_15m_1h':(H_macd_cross_15m_1h,'15m或1h 近3根 MACD 同向交叉','MACD cross within 3 bars on 15m or 1h'),
     'daily_ma120_side':(H_daily_ma120,'价格在日线MA120同向一侧','Price on trade side of daily MA120')}
ent=[];bas=[]
for p in P:
    f=feats(p['symbol'],p['opened_ms'],p['dir'])
    if f: ent.append((p,f))
    d1=K(p['symbol'],'1m')
    cand=d1.close_time.values[300:] if d1 is not None else []
    for t in (np.random.choice(cand,40) if len(cand) else []):
        g=feats(p['symbol'],int(t)+1,p['dir'])
        if g: bas.append(g)
COMBO=[]
for k,(fn,zh,en) in HYP.items():
    e=[fn(f) for _,f in ent]; b=[fn(g) for g in bas]
    pe=sum(e)/len(e); pb=sum(b)/len(b); z=(pe-pb)/math.sqrt(max(pb*(1-pb),1e-9)/len(e))
    wt=[p['win'] for (p,f),v in zip(ent,e) if v]; wf=[p['win'] for (p,f),v in zip(ent,e) if not v]
    pt=[p['pnl_usdt'] for (p,f),v in zip(ent,e) if v]; pf=[p['pnl_usdt'] for (p,f),v in zip(ent,e) if not v]
    COMBO.append(dict(hypothesis=k,desc_zh=zh,desc_en=en,n_entries=len(e),entry_rate=round(pe,3),baseline_rate=round(pb,3),lift=round(pe/pb,2) if pb else None,z=round(z,2),n_baseline=len(b),
        winrate_true=round(sum(wt)/len(wt),3) if wt else None,winrate_false=round(sum(wf)/len(wf),3) if wf else None,pnl_true=round(sum(pt)),pnl_false=round(sum(pf))))
COMBO.sort(key=lambda x:-x['z'])
W('hypotheses_stats.json',COMBO)
for c in COMBO: print(c['hypothesis'],c['entry_rate'],c['baseline_rate'],c['lift'],c['z'],c['winrate_true'],c['winrate_false'],c['pnl_true'],c['pnl_false'])


# ================= v2 extras =================
if os.path.exists(SD+'/x_posts_raw.json'):
    X=json.load(open(SD+'/x_posts_raw.json')); _lab=json.load(open(SD+'/x_manual_labels.json')) if os.path.exists(SD+'/x_manual_labels.json') else {}
    for _x in X: _x['strategy_relevant']=_x['id'] in _lab and _lab[_x['id']]['cls']!='O'
else: X=json.load(open(SD+'/x_posts.json')) if os.path.exists(SD+'/x_posts.json') else []
dfp=pd.DataFrame([{k:v for k,v in p.items() if k not in('ind','add_moves_pct','open_order_types','close_order_types')} for p in P]).sort_values('closed_ms')
# drawdown on cumulative closed PnL + ex-top3 curve
top3=set(dfp.sort_values('pnl_usdt',ascending=False).position_id.head(3))
c=0;c3=0;peak=0;curve=[]
for _,r in dfp.iterrows():
    c+=r.pnl_usdt; c3+= 0 if r.position_id in top3 else r.pnl_usdt; peak=max(peak,c)
    curve.append(dict(t_ms=int(r.closed_ms),cum_pnl=round(c,2),cum_pnl_ex_top3=round(c3,2),drawdown=round(c-peak,2)))
equity['curve_v2']=curve
# monthly
mon=[]
for m,g in dfp.groupby(dfp.closed_sgt.str[:7]):
    mon.append(dict(month=m,n=len(g),pnl=round(g.pnl_usdt.sum(),2),pnl_ex_top3=round(g[~g.position_id.isin(top3)].pnl_usdt.sum(),2),win_rate=round((g.pnl_usdt>0).mean(),3),long_pnl=round(g[g.dir>0].pnl_usdt.sum(),2),short_pnl=round(g[g.dir<0].pnl_usdt.sum(),2)))
H['monthly_closed']=mon
for key,col in (('entry_hour_sgt','entry_hour_sgt'),('entry_hour_utc','entry_hour_utc')):
    for r in H[key]:
        g=dfp[dfp[col]==r['hour']]; r['win_rate']=round((g.pnl_usdt>0).mean(),3) if len(g) else None
# copier rough simulation: lead balance back-filled from current margin balance
cur_bal=float(detail['marginBalance']); now_ms=int(datetime.now().timestamp()*1000)
tr_ev=[(t['time'],(t['amount'] if 'DEPOSIT' in str(t.get('transType')) or t.get('transType')=='LEAD_INVEST' else -t['amount'])) for t in trans]
def bal_at(t):
    b=cur_bal
    b-=sum(p['pnl_usdt'] for p in P if p['closed_ms']>t)
    b-=sum(a for (tt,a) in tr_ev if tt>t)
    return b
sim=[];eq_g=1.0;eq_n=1.0
for p in sorted(P,key=lambda x:x['closed_ms']):
    b=bal_at(p['opened_ms'])
    if b<=1000: continue
    r=p['pnl_usdt']/b; cost=2*0.0005*p['notional_usdt']/b   # ~5bp slippage per side
    eq_g*= (1+r); net=r-cost; net = net*0.9 if net>0 else net; eq_n*=(1+net)
    sim.append(dict(t_ms=p['closed_ms'],symbol=p['asset'],side=p['side'],lead_balance_est=round(b),ret_pct=round(r*100,3),copier_equity_gross=round(eq_g,4),copier_equity_net=round(eq_n,4)))
mx=0;mdd=0
for s_ in sim: mx=max(mx,s_['copier_equity_net']); mdd=min(mdd,s_['copier_equity_net']/mx-1)
COPY=dict(method='Lead balance at each entry is back-filled from the current margin balance minus later realized PnL and later net transfers (funding/fees/unrealized ignored). Each closed position is applied as a % of that balance, compounded in close order; net = minus ~5 bp slippage per side and 10% profit share on winning trades. Overlapping positions are treated sequentially. Rough illustration only.',
    n=len(sim),start=ts(sim[0]['t_ms']) if sim else None,end=ts(sim[-1]['t_ms']) if sim else None,
    gross_multiple=round(eq_g,3),net_multiple=round(eq_n,3),net_max_drawdown=round(mdd,4),
    example_10k_net=round(10000*eq_n),binance_copier_pnl=float(detail['copierPnl']),binance_copier_aum=float(detail['copyAum']),series=sim,
    worst_trades=[dict(symbol=x['symbol'],side=x['side'],t=ts(x['t_ms']),ret_pct=x['ret_pct']) for x in sorted(sim,key=lambda x:x['ret_pct'])[:5]])
# X post timing vs entries
import bisect
xt=sorted(int(datetime.strptime(x['created_utc'][:19],'%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc).timestamp()*1000) for x in X)
xrel=sorted(int(datetime.strptime(x['created_utc'][:19],'%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc).timestamp()*1000) for x in X if x.get('strategy_relevant'))
XT=None
if xt:
    lo_=xt[0]; cover=[p for p in P if p['opened_ms']>=lo_]
    def near(arr,t,w):
        i=bisect.bisect_left(arr,t-w); return i<len(arr) and arr[i]<=t+w
    def lag(arr,t):
        i=bisect.bisect_left(arr,t); cands=[]
        if i<len(arr): cands.append((arr[i]-t)/60000)
        if i>0: cands.append((arr[i-1]-t)/60000)
        return min(cands,key=abs) if cands else None
    rows=[]
    for p in cover:
        l=lag(xt,p['opened_ms']); rows.append(dict(position_id=p['position_id'],symbol=p['asset'],side=p['side'],opened_sgt=p['opened_sgt'],nearest_post_lag_min=round(l,1) if l is not None else None,pnl=p['pnl_usdt']))
    w2=[r for r in rows if r['nearest_post_lag_min'] is not None and abs(r['nearest_post_lag_min'])<=120]
    # baseline: random times in same span
    rng=np.random.default_rng(7); rt=rng.integers(lo_,max(p['opened_ms'] for p in P),2000)
    base=np.mean([near(xt,int(t),2*3600000) for t in rt])
    XT=dict(n_entries_covered=len(cover),posts=len(xt),posts_relevant=len(xrel),share_within_2h=round(len(w2)/len(cover),3) if cover else None,baseline_share_within_2h=round(float(base),3),
        posted_after_share=round(sum(1 for r in w2 if r['nearest_post_lag_min']>0)/len(w2),3) if w2 else None,
        median_abs_lag_min=float(np.median([abs(r['nearest_post_lag_min']) for r in w2])) if w2 else None,
        note='All original posts since 2026-07-28 plus trade-keyword replies (full-archive search).',rows=rows)
SUMMARY['copier_sim']={k:v for k,v in COPY.items() if k!='series'}
SUMMARY['x_timing']={k:v for k,v in XT.items() if k!='rows'} if XT else None
SUMMARY['stats']['win_rate_by_hold']={k:v['win_rate'] for k,v in summary['by_hold'].items()}
SUMMARY['stats']['pnl_ex_top3_curve_final']=curve[-1]['cum_pnl_ex_top3'] if curve else None
SUMMARY['stats']['max_drawdown_closed_usdt']=min(x['drawdown'] for x in curve) if curve else None
SUMMARY['data_as_of_sgt']=ts(max(max(p['closed_ms'] for p in P),max((o['order_ms'] for o in O),default=0)))
W('summary.json',SUMMARY); W('equity_curve.json',equity); W('histograms.json',H)
W('copier_sim.json',COPY); W('x_timing.json',XT or {})
print('copier',COPY['gross_multiple'],COPY['net_multiple'],COPY['net_max_drawdown'],'x',SUMMARY['x_timing'])
