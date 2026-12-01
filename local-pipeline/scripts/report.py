import os
import json, pandas as pd
import localjson   # LOCAL PORT: NaN-safe JSON writer
SD='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-data'
S=json.load(open(SD+'/summary.json')); XT0=S.get('x_timing') or {}; PT=json.load(open(SD+'/posts_trades.json')) if os.path.exists(SD+'/posts_trades.json') else None; st=S['stats']; I=json.load(open(SD+'/indicator_stats.json')); C=json.load(open(SD+'/hypotheses_stats.json'))
H=json.load(open(SD+'/histograms.json')); R=S['returns_profile']; O=S['orders']; F=S['fills']; L=S['lead']; BP=S['binance_performance']
P=pd.DataFrame(json.load(open(SD+'/positions.json')))
pct=lambda x:f'{x*100:.1f}%'
money=lambda x:f'{x:,.0f}'
def tbl(rows,cols,heads):
    out='| '+' | '.join(heads)+' |\n|'+'---|'*len(heads)+'\n'
    for r in rows: out+='| '+' | '.join(str(r[c]) if not callable(c) else str(c(r)) for c in cols)+' |\n'
    return out
ov,lo,sh=st['overall'],st['long'],st['short']
top=[x for x in I if x['z']>=3][:14]
neg=[x for x in I if x['z']<=-2.5][:6]
symrows=st['by_symbol'][:12]
holdrows=[dict(b=k,**v) for k,v in st['by_hold'].items()]
ret=lambda k,h:R[k][h]['entries']
HZ=['5m','15m','1h','4h','12h','24h','72h']
tf=S['timeframe_fit']
big=P.sort_values('pnl_usdt')
def tradeline(r,zh=True):
    return f"{r.opened_sgt[:16]} {r.asset} {'多' if r.side=='Long' else '空'} {money(r.pnl_usdt)} U（持仓 {r.hold_hours:.1f}h，价格变动 {r.price_move_pct:+.2f}%）" if zh else f"{r.opened_sgt[:16]} {r.asset} {r.side} {money(r.pnl_usdt)} USDT (held {r.hold_hours:.1f}h, price move {r.price_move_pct:+.2f}%)"
# v4 headline verdict (same template as the site hero)
_TT=json.load(open(SD+'/trades_table.json')); _top=max(_TT,key=lambda t:t['pnl_usdt']); _st=S['stats']; _o=_st['overall']; _sh=_st['short']
_c=(PT or {}).get('state',{}).get('counts',{}); _all=_sh['pnl']>=_o['pnl']; _ts=_st['top1_share_of_pnl']
_sz='空单' if _top['side']=='Short' else '多单'; _se='short' if _top['side']=='Short' else 'long'
_O=S.get('orders') or {}; _ad=_O.get('adds_in_profit_share') or 0; _adn=_O.get('adds_total') or 0
_md=lambda x:f"{int(x[5:7])}/{int(x[8:10])}"; _w0=_md(min(t['opened_sgt'] for t in _TT)); _w1=_md(max(t['closed_sgt'] for t in _TT))
_mon=['','Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']; _me=lambda x:f"{_mon[int(x.split('/')[0])]} {x.split('/')[1]}"
try: XE=json.load(open(SD+'/extras.json'))
except Exception: XE={}
_F=XE.get('full') or {}
_fz=(f"（放到 {_md(_F['start'])} 开号以来全周期约 {_F['total']/1e4:.0f} 万 U 里约占 {_F['top_trade']['share_full']*100:.0f}%）" if _F else '')
_fe=(f" (about {_F['top_trade']['share_full']*100:.0f}% of the ~{_F['total']/1e6:.2f}M full-period total since {_me(_md(_F['start']))})" if _F else '')
HL=dict(zh=f"事件驱动、敢于做空、顺势加仓：熬鹰 {_w0}–{_w1} 共 {len(_TT)} 笔实盘净赚 {_o['pnl']/1e4:.0f} 万 U，空单胜率 {_sh['win_rate']*100:.0f}%，一笔 {_top['asset']} 大{_sz}拿下 {_ts*100:.0f}% 的利润{_fz}——看准大行情时敢重仓、拿得住，是他最核心的本事。（{_ad*100:.0f}% 的加仓发生在浮盈之后，共 {_adn} 次；中位持仓 {_o['median_hold_h']:.2f} 小时，空单 {_sh['median_hold_h']:.2f} 小时）",
 en=f"Event-driven, unafraid to short, quick to press winners: 熬鹰's {len(_TT)} live trades ({_me(_w0)}–{_me(_w1)}) netted {_o['pnl']/1e6:.2f}M USDT, with a {_sh['win_rate']*100:.0f}% win rate on shorts and one big {_top['asset']} {_se} capturing {_ts*100:.0f}% of the profit{_fe}. His core skill: sizing up and holding on when a big move comes. ({_ad*100:.0f}% of his {_adn} adds were made while in profit; median hold {_o['median_hold_h']:.2f}h, shorts {_sh['median_hold_h']:.2f}h)")
localjson.dump(HL,SD+'/headline.json')
for lang in ('zh','en'):
    Z=lang=='zh'
    md=[]
    a=md.append
    if Z:
        a(f"# 熬鹰资本（币安带单 {L['portfolio_id']}）策略深度分析\n")
        a(f"> 生成时间 {S['generated_sgt']}（新加坡时间，UTC+8）。数据来自币安带单页公开接口（非官方，随时可能变动）、币安合约公开 K 线、以及他本人 X（@thankUcrypto）公开推文。**以下所有关于“他用什么指标”的内容都是从成交记录反推的统计推断，不是他本人公布的策略，不构成投资建议。**\n")
        a(f"> **一句话结论：** {HL['zh']}\n")
        a("## 一、结论速览\n")
        a(f"1. **他不是纯技术指标交易者，而是“事件/叙事驱动 + K 线确认”的主观交易者。** 他自己在 X 上说：“我不信任单纯的 k 线，但是我也会通过 k 线判断市场结构和模糊的市场情绪”，“我只是在追寻某一段时间的某种特定规律，可能是观察不同标的共性，可能是某个事件，可能是某个特定结构”。数据与此一致：入场点集中在放量、突破的时刻（新闻冲击的典型特征），而不是均线金叉这类慢指标。")
        a(f"2. **入场“扳机”在分钟级（1m/5m），但持仓周期是小时到天级。** 入场时 1m/5m 指标偏离随机基准最明显（平均 |z| 1m={tf['1m']['mean_abs_z']}、5m={tf['5m']['mean_abs_z']}，而 1h={tf['1h']['mean_abs_z']}、4h={tf['4h']['mean_abs_z']}、1d={tf['1d']['mean_abs_z']}）；持仓中位数 {ov['median_hold_h']} 小时，他自称平均 23 小时。")
        a(f"3. **最可能的入场模式：大级别（1h/4h）走到极端 → 小级别（1m/5m）出现顺势放量突破时追进去。** 1h/4h 处于反向极端（RSI 超买超卖、布林反向轨外、反向突破 20 根极值）的入场占 {pct(C[[c['hypothesis'] for c in C].index('htf_exhaustion_fade')]['entry_rate'])}，随机基准 {pct(C[[c['hypothesis'] for c in C].index('htf_exhaustion_fade')]['baseline_rate'])}；这类单胜率 {pct(C[[c['hypothesis'] for c in C].index('htf_exhaustion_fade')]['winrate_true'])}，合计净盈利约 {money(C[[c["hypothesis"] for c in C].index("htf_exhaustion_fade")]["pnl_true"])} U（总盈利 {money(ov['pnl'])} U）。")
        a(f"4. **不是顺大势的趋势跟随者。** “4h 均线多头排列 + 日线 MA120 同侧”这类顺势条件在他入场时反而略低于随机基准（lift≈0.9）。他推文里提到日线 MA120，但是作为判断市场结构的参考，并不是入场信号。")
        a(f"5. **做空远强于做多。** 空单 {sh['n']} 笔，胜率 {pct(sh['win_rate'])}，盈利 {money(sh['pnl'])} U；多单 {lo['n']} 笔，胜率 {pct(lo['win_rate'])}，合计 {money(lo['pnl'])} U。**利润高度集中**：最好一笔（11/5 ETH 空）占总盈利 {pct(st['top1_share_of_pnl'])}；去掉最好 3 笔，剩下合计只有 {money(st['pnl_ex_top3'])} U。")
        a(f"6. **止损是主观的，没有固定百分比。** 亏损单的价格反向幅度中位数 {st['loser_price_move_pct_quantiles']['0.5']}%，但 10% 的亏损单亏到 {st['loser_price_move_pct_quantiles']['0.1']}% 以上，分布很散。几乎全部平仓都是市价单，没有看到条件止损单。他自己说过：“805 损的”“止损后以太拉了 8%，不损要爆仓”。")
        a(f"7. **仓位很重。** 名义仓位中位数 {money(st['notional_quantiles']['0.5'])} U，90 分位 {money(st['notional_quantiles']['0.9'])} U，最大单笔超过 1,400 万 U，而带单账户保证金目前约 {money(L['margin_balance'])} U。也就是说大单的实际杠杆常在 10–30 倍。他的带单简介写着：“超高杠杆，不建议跟”。\n")
    else:
        a(f"# 熬鹰资本 (Binance lead portfolio {L['portfolio_id']}): strategy deep dive\n")
        a(f"> Generated {S['generated_sgt']} (Singapore time, UTC+8). Sources: Binance copy-trading public endpoints (unofficial, may change), Binance USDⓈ-M public klines, and the trader's own public posts on X (@thankUcrypto). **Everything about which indicators he uses is statistical inference from his fills, not a strategy he has published. Not investment advice.**\n")
        a(f"> **TL;DR:** {HL['en']}\n")
        a("## 1. Key findings\n")
        a(f"1. **He is not a pure indicator trader. He trades events and narratives, then uses charts to confirm.** In his own words on X: \"I don't trust candles alone, but I use them to judge market structure and fuzzy sentiment\" and \"I'm chasing a specific pattern over a period, maybe what different assets have in common, maybe an event, maybe a structure.\" The data agrees: his entries cluster at volume bursts and breakouts, which is what news shocks look like. They do not cluster at slow signals such as moving-average crosses.")
        a(f"2. **The entry trigger is minute-level (1m/5m), but positions are held for hours to days.** Indicator states at entry differ most from a random baseline on 1m and 5m (mean |z| 1m={tf['1m']['mean_abs_z']}, 5m={tf['5m']['mean_abs_z']}, against 1h={tf['1h']['mean_abs_z']}, 4h={tf['4h']['mean_abs_z']}, 1d={tf['1d']['mean_abs_z']}). Median hold is {ov['median_hold_h']}h; he says his average is 23h.")
        k=[c['hypothesis'] for c in C].index('htf_exhaustion_fade')
        a(f"3. **The most likely entry pattern: the 1h/4h chart reaches an extreme, then he enters when a 1m/5m volume breakout fires in the direction of his trade.** {pct(C[k]['entry_rate'])} of entries came with 1h/4h at an extreme against the trade (RSI overbought/oversold, outside the opposite Bollinger band, or a break of the opposite 20-bar extreme). The random baseline is {pct(C[k]['baseline_rate'])}. Those trades won {pct(C[k]['winrate_true'])} of the time and made about {money(C[k]['pnl_true'])} USDT of the {money(ov['pnl'])} USDT total.")
        a("4. **He does not follow the higher-timeframe trend.** Entries with 4h moving averages and the daily MA120 aligned with the trade are slightly *less* common than at random (lift ≈ 0.9). He mentions the daily MA120 on X, but as context for market structure, not as an entry signal.")
        a(f"5. **His shorts are far stronger than his longs.** Shorts: {sh['n']} trades, {pct(sh['win_rate'])} win rate, {money(sh['pnl'])} USDT. Longs: {lo['n']} trades, {pct(lo['win_rate'])} win rate, {money(lo['pnl'])} USDT. **Profit is very concentrated.** The single best trade (ETH short, Nov 5) is {pct(st['top1_share_of_pnl'])} of total PnL. Without the top 3 trades, the rest add up to only {money(st['pnl_ex_top3'])} USDT.")
        a(f"6. **Stops are discretionary, with no fixed percentage.** On losing trades the median adverse price move is {st['loser_price_move_pct_quantiles']['0.5']}%, but the worst 10% lose more than {st['loser_price_move_pct_quantiles']['0.1']}%. Almost every close is a MARKET order, and no conditional stop orders appear. He has posted about cutting losers by hand (e.g. MU stopped at 805, ETH stopped before an 8% squeeze).")
        a(f"7. **He sizes very large.** Median notional is {money(st['notional_quantiles']['0.5'])} USDT, the 90th percentile is {money(st['notional_quantiles']['0.9'])}, and the largest single position is above 14M USDT. The lead account's current margin is about {money(L['margin_balance'])} USDT, so the effective leverage on big trades is often 10–30x. His own profile says: \"ultra-high leverage, not recommended to copy\".\n")
    # coverage (dynamic, v6)
    _TRF=json.load(open(SD+'/equity_curve.json')).get('transfers',[]); _tr_ts=sorted(t['time_sgt'] for t in _TRF)
    _BD=json.load(open(SD+'/equity_curve.json'))['binance_daily']['pnl_180d']; _bd0=pd.to_datetime(_BD[0]['dateTime'],unit='ms').strftime('%Y-%m-%d'); _bd1=pd.to_datetime(_BD[-1]['dateTime'],unit='ms').strftime('%Y-%m-%d')
    _p0=int(pd.Timestamp(P.opened_sgt.min()[:10]).value//10**6)-8*3600*1000
    _pre=[x for x in _BD if x['dateTime']<=_p0+8*3600*1000]; _prepnl=float(_pre[-1]['value']) if _pre else 0.0; _tot=float(_BD[-1]['value'])
    _n180=BP['perf_180D']['totalOrder']
    try: _fr=json.load(open(SD+'/raw/trade-history.json')); _ftot=max(int(m.get('total') or 0) for m in _fr['meta'])
    except Exception: _ftot=0
    _nsym=P.symbol.nunique(); _xd=PT['posts'] if PT else {}
    # coverage
    a("## 二、数据覆盖\n" if Z else "## 2. Data coverage\n")
    cov=[('平仓仓位 position history' if Z else 'Closed positions',f"{len(P)}",f"{P.opened_sgt.min()[:10]} → {P.closed_sgt.max()[:10]}",(f'接口只返回这么多；币安 180 天统计里有 {_n180} 笔。按币安日线，{P.opened_sgt.min()[:10]} 之前已累计盈亏约 {_prepnl/1e4:,.0f} 万 U（占累计 {_prepnl/_tot*100:.0f}%），这段没有逐笔明细' if Z else f'All the endpoint returns. Binance\'s 180D stats count {_n180} positions. Per Binance\'s daily curve, about {_prepnl/1e6:.2f}M USDT ({_prepnl/_tot*100:.0f}% of the cumulative total) was earned before {P.opened_sgt.min()[:10]}, with no per-trade detail')),
         ('订单 order history' if Z else 'Orders',f"{O['n']}",f"{O['first'][:10]} → {O['last'][:10]}",'接口只保留约 60 天' if Z else 'Endpoint keeps about 60 days'),
         ('逐笔成交 fills' if Z else 'Fills',f"{F['n_fills']}",f"{F['first'][:10]} → {F['last'][:10]}",(f'接口报告共 {_ftot:,} 笔，但硬上限 6,000 条（只到最近约 7 天），时间参数无效；每晚累积保存' if Z else f'Endpoint reports {_ftot:,} but hard-caps at 6,000 (about the last 7 days); time filters are ignored; accumulated nightly')),
         ('资金划转 transfers' if Z else 'Transfers',str(len(_TRF)),f"{_tr_ts[0][:10]} → {_tr_ts[-1][:10]}" if _tr_ts else '–','完整' if Z else 'complete'),
         ('收益率/盈亏日线' if Z else 'Daily ROI/PnL',f'{len(_BD)}×2',f'{_bd0} → {_bd1}','完整；AUM/回撤日线接口实际返回的是盈亏，未使用' if Z else 'complete; the AUM/MDD daily endpoints actually return PnL and are not used'),
         ('X 推文' if Z else 'X posts',str(XT0.get('posts','')),f"{str(_xd.get('first',''))[:10]} → {str(_xd.get('last',''))[:10]}",'全量检索：全部原创推文 + 全部回复（编辑重发已去重）；人工标注 '+str(XT0.get('posts_relevant',''))+' 条' if Z else 'full-archive search: every original post and reply (edited re-posts deduplicated); '+str(XT0.get('posts_relevant',''))+' hand-labelled'),
         ('K 线' if Z else 'Klines',f'{_nsym} 个品种 × 1m/5m/15m/1h/4h/1d' if Z else f'{_nsym} symbols × 1m/5m/15m/1h/4h/1d','覆盖全部入场/出场' if Z else 'covers every entry and exit','1m 只取每个时间点前 16h 到后 8h' if Z else '1m only for the window 16h before to 8h after each timestamp')]
    a(tbl([dict(a=x[0],b=x[1],c=x[2],d=x[3]) for x in cov],['a','b','c','d'],['数据','条数','时间范围','说明'] if Z else ['Dataset','Rows','Range','Note']))
    a(("**拿不到的：** 当前持仓（他设成了跟单后才能看）；7 月 31 日以前的仓位明细；他关掉的 9 个旧带单号（公开接口没有列出旧号 ID 的入口，猜过的几个路径都返回 404）；超过 6,000 条以外的逐笔成交。另外，第三方网站 trade-replayer.com 整理了 2026-09-02 至 11-18 的 55 段仓位，大部分要付费才能看，我没有使用它的数据，只用来交叉核对公开结论（例如那笔 ETH 空单约 +94 万 U）。\n") if Z else
      ("**Not obtainable:** current open positions (he hides them from non-copiers); position detail before Jul 31; his 9 closed older lead portfolios (no public endpoint lists their IDs, and every guessed path returned 404); fills beyond the 6,000 cap. The third-party site trade-replayer.com has 55 position segments from Sep 2 to Nov 18, mostly paywalled. I did not use its data, only checked public conclusions against it (e.g. the ETH short of about +942k USDT).\n"))
    # performance
    a("## 三、整体表现\n" if Z else "## 3. Overall performance\n")
    a(tbl([dict(k=k.replace('perf_',''),roi=f"{v['roi']:.1f}%",pnl=money(v['pnl']),mdd=f"{v['mdd']:.1f}%",wr=f"{v['winRate']:.1f}%",n=v['totalOrder'],cp=money(v['copierPnl'])) for k,v in BP.items()],['k','roi','pnl','mdd','wr','n','cp'],
          ['周期','收益率','盈亏 U','最大回撤','胜率','仓位数','跟单者盈亏 U'] if Z else ['Window','ROI','PnL USDT','Max DD','Win rate','Positions','Copier PnL USDT']))
    a((f"币安口径的 180 天收益率 {BP['perf_180D']['roi']:,.0f}% 主要是因为起始本金很小（6 月 3 日先投入 1 万 U、当天再入金 2 万 U），之后多次大额入金、出金，收益率失真，看绝对盈亏更有意义。\n") if Z else (f"Binance's 180D ROI of {BP['perf_180D']['roi']:,.0f}% is inflated by the tiny starting balance (10k USDT on Jun 3, plus a 20k deposit the same day) and the large deposits and withdrawals that followed. Absolute PnL is more meaningful.\n"))
    a(("### 按方向\n" if Z else "### By side\n"))
    a(tbl([dict(s='总计' if Z else 'All',**ov),dict(s='多' if Z else 'Long',**lo),dict(s='空' if Z else 'Short',**sh)],['s','n',lambda r:pct(r['win_rate']),lambda r:money(r['pnl']),lambda r:money(r['avg_win']),lambda r:money(r['avg_loss']),'profit_factor','median_hold_h'],
       ['方向','笔数','胜率','盈亏 U','平均盈利','平均亏损','盈亏比因子','持仓中位数 h'] if Z else ['Side','N','Win rate','PnL','Avg win','Avg loss','Profit factor','Median hold h']))
    a(("### 按品种（前 12）\n" if Z else "### By symbol (top 12)\n"))
    a(tbl(symrows,['symbol','n',lambda r:pct(r['win_rate']),lambda r:money(r['pnl']),'median_hold_h'],['品种','笔数','胜率','盈亏 U','持仓中位数 h'] if Z else ['Symbol','N','Win rate','PnL','Median hold h']))
    bc=st['by_class']
    a((f"按资产类别：加密 {bc['crypto']['n']} 笔 {money(bc['crypto']['pnl'])} U；美股/韩股永续 {bc['us_stock']['n']} 笔 {money(bc['us_stock']['pnl'])} U（胜率 {pct(bc['us_stock']['win_rate'])}，但一笔美光多单就亏了 29 万 U）；商品 {bc['commodity']['n']} 笔 {money(bc['commodity']['pnl'])} U。\n") if Z else
      (f"By asset class: crypto {bc['crypto']['n']} trades, {money(bc['crypto']['pnl'])} USDT; US/KR stock perps {bc['us_stock']['n']} trades, {money(bc['us_stock']['pnl'])} USDT ({pct(bc['us_stock']['win_rate'])} win rate, but one MU long lost 294k); commodities {bc['commodity']['n']} trades, {money(bc['commodity']['pnl'])} USDT.\n"))
    a(("### 最大盈亏单\n" if Z else "### Biggest winners and losers\n"))
    a(("盈利最多：\n" if Z else "Top winners:\n")); [a('- '+tradeline(r,Z)) for _,r in big.tail(5).iloc[::-1].iterrows()]
    a(("\n亏损最多：\n" if Z else "\nTop losers:\n")); [a('- '+tradeline(r,Z)) for _,r in big.head(5).iterrows()]
    a('')
    # behaviour
    a("## 四、交易行为\n" if Z else "## 4. Trading behaviour\n")
    a(("### 持仓时间\n" if Z else "### Holding time\n"))
    q=st['hold_hours_quantiles']
    a((f"持仓时间分位数：10% {q['0.1']}h，25% {q['0.25']}h，中位 {q['0.5']}h，75% {q['0.75']}h，90% {q['0.9']}h。**不是剥头皮。** 1 小时以内的单子很少，而且整体亏损；赚钱主要靠 4–12 小时和 1–3 天的单子。\n") if Z else
      (f"Holding-time quantiles: 10% {q['0.1']}h, 25% {q['0.25']}h, median {q['0.5']}h, 75% {q['0.75']}h, 90% {q['0.9']}h. **This is not scalping.** Trades under 1h are rare and lose money overall; the profit comes from 4–12h and 1–3 day holds.\n"))
    a(tbl(holdrows,['b','n',lambda r:pct(r['win_rate']),lambda r:money(r['pnl'])],['持仓','笔数','胜率','盈亏 U'] if Z else ['Hold','N','Win rate','PnL']))
    a(("### 入场时间\n" if Z else "### Entry time\n"))
    hu=sorted(H['entry_hour_utc'],key=lambda r:-r['n'])[:5]
    ss=H['tradfi_entry_session']['counts']
    a((f"按 UTC 小时，入场最多的是 {', '.join(str(r['hour'])+'点('+str(r['n'])+'笔)' for r in hu)}。13–14 UTC 正好是美国经济数据公布（8:30 ET）和美股盘前/开盘时段，19 UTC 是美联储议息（14:00 ET）时段，这符合事件驱动的特征。星期分布上，周三、周五入场最多；周末也在交易，他发推说过“周末的暴跌可以抄”。美股/韩股永续的入场时段：{ss}。\n") if Z else
      (f"The busiest UTC entry hours are {', '.join(str(r['hour'])+':00 ('+str(r['n'])+')' for r in hu)}. 13–14 UTC is the US data-release (8:30 ET) and pre-market/open window, and 19 UTC is the FOMC slot (14:00 ET), which fits event-driven trading. Wednesday and Friday have the most entries. He also trades on weekends; he has posted \"weekend crashes are buyable\". Entry sessions for US/KR stock perps: {ss}.\n"))
    a(("### 杠杆与仓位\n" if Z else "### Leverage and size\n"))
    a((f"设置杠杆分布：{st['leverage_counts']}（全部全仓）。设置杠杆数字不等于真实风险：名义仓位中位数 {money(st['notional_quantiles']['0.5'])} U，10 月以后单笔常在 400 万到 1,400 万 U。按月看，仓位随账户盈利明显放大（8 月中位 28 万 U，10 月中位 422 万 U）。他还说过，带单风控限制他只能开 2 倍（11/9 推文）。\n") if Z else
      (f"Leverage settings: {st['leverage_counts']} (all cross margin). The setting is not the real risk. Median notional is {money(st['notional_quantiles']['0.5'])} USDT, and from October single positions are often 4M–14M USDT. Size grows with account profit (August median 280k, October median 4.2M). He has posted that copy-trading risk controls limited him to 2x on one trade (Nov 9).\n"))
    a(("### 加仓与分批\n" if Z else "### Scaling in and out\n"))
    a((f"10 月以后有订单明细的 {O['positions_with_orders']} 个仓位里，开仓订单数分布 {O['open_orders_per_position']}，平仓订单数分布 {O['close_orders_per_position']}。一共 {O['adds_total']} 次加仓，其中 {pct(O['adds_in_profit_share'])} 发生在价格已经朝有利方向走之后（中位 +{O['adds_move_quantiles']['0.5']}%）。**这是顺势加仓（金字塔），不是逆势摊平**，和他自己说的“从不马丁”一致。订单类型：开仓 市价 {O['type_by_action'].get('open|MARKET')} / 限价 {O['type_by_action'].get('open|LIMIT')}，平仓 市价 {O['type_by_action'].get('close|MARKET')} / 限价 {O['type_by_action'].get('close|LIMIT')}，以市价为主。\n") if Z else
      (f"Among the {O['positions_with_orders']} positions with order detail (October onward), open orders per position: {O['open_orders_per_position']}; close orders per position: {O['close_orders_per_position']}. Of {O['adds_total']} add-on orders, {pct(O['adds_in_profit_share'])} came after price had already moved his way (median +{O['adds_move_quantiles']['0.5']}%). **He pyramids into winners rather than averaging down**, which matches his \"never martingale\" claim. Order types: opens MARKET {O['type_by_action'].get('open|MARKET')} / LIMIT {O['type_by_action'].get('open|LIMIT')}; closes MARKET {O['type_by_action'].get('close|MARKET')} / LIMIT {O['type_by_action'].get('close|LIMIT')}. Mostly market orders.\n"))
    a((f"逐笔成交（最近约一周）：{F['n_fills']} 笔成交被归并成 {F['n_bursts']} 段集中下单，每段中位 {F['median_fills_per_burst']} 笔，多数在同一秒内完成，说明是**一张大市价单一次吃掉多档挂单**，不是慢慢分时下单。（他 11/28 提到 WLFI 用了“合约机器人分时开空”，但那笔不在这个带单号上。）账户带“API 交易”标签。手续费率：加密 2.5bps，美股永续 1.25bps，按品种固定，因此无法据此判断挂单/吃单比例。\n") if Z else
      (f"Fills (about the last week): {F['n_fills']} fills group into {F['n_bursts']} bursts with a median of {F['median_fills_per_burst']} fills each, mostly within one second. That means **one large market order sweeping the book**, not time-sliced execution. (On Nov 28 he mentioned using a \"bot shorting in time slices\" on WLFI, but that was not on this lead account.) The account carries the API_KEY_TRADE tag. Fee rates are 2.5 bps on crypto and 1.25 bps on stock perps, fixed by symbol, so maker/taker share cannot be inferred.\n"))
    a(("### 止损与止盈\n" if Z else "### Stops and exits\n"))
    lq=st['loser_price_move_pct_quantiles']; wq=st['winner_price_move_pct_quantiles']; mq=st.get('winners_mae_quantiles',{})
    a((f"亏损单的价格反向幅度：10% {lq['0.1']}%，25% {lq['0.25']}%，中位 {lq['0.5']}%，75% {lq['0.75']}%。盈利单的价格顺向幅度：中位 {wq['0.5']}%，75% {wq['0.75']}%，90% {wq['0.9']}%。盈利单持仓中途的最大浮亏（MAE）中位 {mq.get('0.5')}%，10% 分位 {mq.get('0.1')}%，也就是说他能扛 2–5% 的反向波动。盈利单平均只吃到最大有利波动的 {st.get('exit_capture_median_winners')}（中位）。止盈常挂在整数关口（他说过“挂了 150 止盈”）。总结：**止损没有固定百分比，看的是“逻辑是否被破坏”**；亏损单平均持仓比盈利单短（亏损中位 {P[P.pnl_usdt<0].hold_hours.median():.1f}h，盈利中位 {P[P.pnl_usdt>0].hold_hours.median():.1f}h），说明总体是截断亏损、让利润跑。但 3–7 天的单子胜率只有 29%，合计亏 38.5 万 U（ETH 空 −30 万、ZEC 多 −22 万），说明他偶尔也会扛单。\n") if Z else
      (f"Adverse price move on losers: 10% {lq['0.1']}%, 25% {lq['0.25']}%, median {lq['0.5']}%, 75% {lq['0.75']}%. Favourable move on winners: median {wq['0.5']}%, 75% {wq['0.75']}%, 90% {wq['0.9']}%. Winners' maximum adverse excursion (MAE) has a median of {mq.get('0.5')}% and a 10th percentile of {mq.get('0.1')}%, so he sits through 2–5% heat. Winners capture a median {st.get('exit_capture_median_winners')} of their maximum favourable move. Take-profits often sit at round numbers (he posted \"TP placed at 150\"). In short: **no fixed stop percentage; he exits when the thesis breaks.** Losers are held shorter than winners (median {P[P.pnl_usdt<0].hold_hours.median():.1f}h against {P[P.pnl_usdt>0].hold_hours.median():.1f}h), so overall he cuts losers and lets winners run. But 3–7 day holds won only 29% and lost 385k in total (ETH short −302k, ZEC long −220k), so he sometimes holds a loser too long.\n"))
    # timeframe & indicators
    a("## 五、分钟线还是小时线？指标反推（推断）\n" if Z else "## 5. Minute or hourly charts? Reverse-engineering the indicators (inference)\n")
    a(("**方法：** 对 107 次入场，取入场前最后一根已收盘 K 线（1m/5m/15m/1h/4h/1d），计算 EMA9/21/50/200、MA120、RSI14、MACD(12,26,9)、布林带(20,2)、当日 VWAP、ATR14、唐奇安 20 根高低点、20 根均量倍数和前 24 根涨跌，并按交易方向对齐（多单看多头条件，空单看对称的空头条件）。基准：在同一品种、同一时期随机抽取约 6,000 个时间点，用相同方向计算同样的条件。用 z 值衡量入场时某条件出现的频率比随机高多少（|z|≥3 视为较强）。注意：同一事件可能对应多笔仓位，样本不完全独立；一共做了约 120 次检验，|z|<3 的结果要谨慎看待。\n") if Z else
      ("**Method:** for each of the 107 entries, take the last closed candle before entry on 1m/5m/15m/1h/4h/1d. Compute EMA9/21/50/200, MA120, RSI14, MACD(12,26,9), Bollinger(20,2), daily VWAP, ATR14, the Donchian 20-bar high/low, volume against its 20-bar average, and the prior 24-bar return, all aligned to trade direction (bullish conditions for longs, mirrored bearish conditions for shorts). Baseline: about 6,000 random timestamps in the same symbols and period, scored the same way. The z-score shows how much more often a condition appears at entries than at random (|z| ≥ 3 counts as strong). Caveats: several positions can come from one event, so samples are not fully independent; about 120 tests were run, so treat |z| < 3 with caution.\n"))
    a(("### 各周期“信号强度”\n" if Z else "### Signal strength by timeframe\n"))
    a(tbl([dict(tf=k,**v) for k,v in tf.items()],['tf','mean_abs_z','n_sig_2','n_tests'],['周期','平均绝对z','绝对z≥2 的条件数','检验数'] if Z else ['Timeframe','Mean abs(z)','Conditions with abs(z)≥2','Tests']))
    a(("入场时最“异常”的是 1m 和 5m，越往大周期越接近随机。这说明**下单时机是盯分钟级盘口和 K 线决定的**。15m 和 1h 有中等信号，4h 和 1d 主要体现在“反向极端”这一类条件上。\n") if Z else ("Entries look most unusual on 1m and 5m, and closer to random the higher the timeframe. **He times orders from the minute-level tape and candles.** 15m and 1h carry moderate signal; on 4h and 1d the signal shows up mainly in the against-the-trade-extreme conditions.\n"))
    a(("### 显著高于基准的条件（z≥3）\n" if Z else "### Conditions well above baseline (z ≥ 3)\n"))
    a(tbl(top,['timeframe',('desc_zh' if Z else 'desc_en'),lambda r:pct(r['entry_rate']),lambda r:pct(r['baseline_rate']),'lift','z',lambda r:pct(r['winrate_when_true']) if r['winrate_when_true'] is not None else '-'],
       ['周期','条件','入场出现率','随机基准','倍数','z','条件成立时胜率'] if Z else ['TF','Condition','At entry','Baseline','Lift','z','Win rate when true']))
    if neg:
        a(("### 明显低于基准的条件\n" if Z else "### Conditions well below baseline\n"))
        a(tbl(neg,['timeframe',('desc_zh' if Z else 'desc_en'),lambda r:pct(r['entry_rate']),lambda r:pct(r['baseline_rate']),'z'],['周期','条件','入场出现率','随机基准','z'] if Z else ['TF','Condition','At entry','Baseline','z']))
    a(("### 入场前后的价格走势（按方向对齐，中位数）\n" if Z else "### Price path around entry (direction-aligned, median)\n"))
    a(tbl([dict(h=h,pre=ret('pre',h)['median'],pps=pct(ret('pre',h)['pos_share']),bpre=R['pre'][h]['baseline']['median'],fwd=ret('forward',h)['median'],fps=pct(ret('forward',h)['pos_share']),bf=R['forward'][h]['baseline']['median']) for h in HZ],
       ['h','pre','pps','bpre','fwd','fps','bf'],['窗口','入场前涨跌%','入场前同向占比','基准%','入场后涨跌%','入场后同向占比','基准%'] if Z else ['Window','Before entry %','Share moving his way before','Baseline %','After entry %','Share moving his way after','Baseline %']))
    a(("解读：入场前 5 分钟到 1 小时，价格已经朝他下单的方向走了（72% 的入场如此，中位约 +0.55%/1h），说明他是**等启动后追进去**，不是提前埋伏。他自己也说“反弹 2%+ 才追的”“启动时刻追了点”。入场后 5 分钟有 78% 继续朝有利方向走，这里有一部分可能是他自己和跟单资金（1,000 个跟单人、约 760 万 U 规模，加上大量第三方信号同步）造成的冲击，他自己也承认“开平仓只影响分钟级别行情”，所以这个数字不能全算作判断力。\n") if Z else
      ("Reading: in the 5 minutes to 1 hour before entry, price had already moved his way (72% of entries, median about +0.55% over 1h). **He waits for the move to start and then chases it**; he does not pre-position. He says so himself: \"chased only after a 2%+ bounce\", \"chased a bit at the launch\". In the 5 minutes after entry, 78% of trades kept moving his way. Part of that is likely market impact from his own orders and from copy capital (1,000 copiers, about 7.6M USDT, plus many third-party signal mirrors). As he notes himself, \"my opens and closes only move the minute-level chart\", so this number is not all skill.\n"))
    a(("### 组合假设检验\n" if Z else "### Composite hypothesis tests\n"))
    a(tbl(C,['hypothesis',('desc_zh' if Z else 'desc_en'),lambda r:pct(r['entry_rate']),lambda r:pct(r['baseline_rate']),'lift','z',lambda r:pct(r['winrate_true']) if r['winrate_true'] is not None else '-',lambda r:money(r['pnl_true'])],
       ['假设','定义','入场出现率','基准','倍数','z','成立时胜率','成立时盈亏 U'] if Z else ['Hypothesis','Definition','At entry','Baseline','Lift','z','Win rate when true','PnL when true']))
    # ranked hypotheses
    a("## 六、策略假设排名（推断，按可信度）\n" if Z else "## 6. Ranked strategy hypotheses (inference, by confidence)\n")
    if Z:
        a("1. **事件/叙事驱动的方向判断（可信度：高）。** 证据：推文里大量“基于黄仁勋事件链路”“黑客事件”“MSTR 被 MSCI 剔除”“看到的第一时间，做空美光”；入场集中在美国数据和议息时段；入场时 5m/15m/1h 放量（成交量超过 2 倍均量）的概率约是随机的 2.5–2.8 倍。指标只是辅助。")
        a("2. **分钟级动量突破作为入场扳机（可信度：中高）。** 证据：1m/5m 上“突破布林带同向轨”“突破前 20 根高/低点”“RSI 顺势极端（多>70/空<30）”“振幅超过 1.5 倍 ATR”的出现率是基准的 2.7–5 倍（z 6–9）；入场前 15 分钟到 1 小时价格已同向移动。说白了就是**看到放量拉升或砸盘就跟进**，而不是在 RSI 超卖处抄底。")
        a("3. **大级别（1h/4h）反向极端 + 小级别顺势突破（可信度：中）。** 证据：1h RSI 逆势极端、4h 布林反向轨外、4h/1h 反向突破 20 根极值的出现率是基准的 2–3 倍（z 3.5–5），而且这类单子胜率约 79%，贡献了绝大部分盈利。也就是说，他在 4h 级别大跌（或大涨）之后找反转或二次探底，用分钟级的启动来确认。这和他推文里“暴力反弹后的二探…日线级别收针”“周末的暴跌可以抄”是一回事。")
        a("4. **顺势加仓、少量限价挂单（可信度：中高，有订单数据直接支持）。** 72% 的加仓在浮盈之后；开仓约 23% 用限价单（多为多单抄底区间挂单，例如“68000–66000 抄底区间，头仓进满”）。")
        a("5. **均线金叉/死叉、MACD 交叉、日线 MA120 作为入场信号（可信度：低）。** 15m/1h 的 EMA9/21 交叉、MACD 交叉只是略高于基准（z 1.3–2.8），而且 MACD 交叉成立时胜率反而更低；日线 MA120 同侧的出现率低于基准。他会看 MA120 判断大势（“大饼跌破日线 Ma120 以后还在做多的人怎么想的”），但不按它下单。")
        a("6. **固定止损、固定盈亏比的机械系统（可信度：低）。** 亏损幅度分布很散，没有条件止损单，平仓全靠市价单，是主观风控。\n")
        a("**一句话画像：** 大级别找极端和事件，小级别等放量启动时追进去；顺势加仓，重仓集中出手；主观止损，用 1–3 天吃一段波动。收益严重依赖少数几笔大空单。")
    else:
        a("1. **Event and narrative-driven direction calls (confidence: high).** Evidence: many posts tie trades to events (\"based on the Jensen Huang event chain\", the exchange hack, MSTR's MSCI exclusion, \"saw it, shorted MU immediately\"). Entries cluster in the US data and FOMC windows. Volume spikes (>2x average) on 5m/15m/1h are 2.5–2.8x more common at entry than at random. Indicators play a supporting role.")
        a("2. **A minute-level momentum breakout as the entry trigger (confidence: medium-high).** Evidence: on 1m/5m, a close beyond the Bollinger band in his direction, a break of the prior 20-bar high/low, RSI at an extreme in his direction (>70 long / <30 short) and a bar range above 1.5x ATR appear 2.7–5x more often than baseline (z 6–9), and price had already moved his way in the 15–60 minutes before entry. **He follows a volume burst; he does not buy RSI-oversold dips** on the low timeframe.")
        a("3. **A 1h/4h extreme against the trade plus a low-timeframe trigger in the trade's direction (confidence: medium).** Evidence: 1h RSI at an extreme against the trade, 4h outside the opposite Bollinger band and a 4h/1h break of the opposite 20-bar extreme each show up 2–3x more than baseline (z 3.5–5). These trades win about 79% of the time and produce most of the profit. In other words, he looks for reversals or a second test after a big 4h move and uses the minute-level ignition as confirmation. This matches his posts about a \"second test after a violent bounce… daily pin bar\" and \"weekend crashes are buyable\".")
        a("4. **Pyramiding into winners, with some resting limit orders (confidence: medium-high; order data supports it directly).** 72% of add-ons come when he is already in profit. About 23% of opening orders are limits, mostly long bids placed in a dip zone (e.g. \"68000–66000 is the dip zone, first tranche filled\").")
        a("5. **Moving-average crosses, MACD crosses or the daily MA120 as entry signals (confidence: low).** EMA9/21 and MACD crosses on 15m/1h are only slightly above baseline (z 1.3–2.8), and trades taken with a MACD cross actually win less often. Being on the trade side of the daily MA120 is *below* baseline. He watches MA120 for regime (\"who is still long after BTC lost the daily MA120?\") but does not trade on it.")
        a("6. **A mechanical system with fixed stops or fixed R:R (confidence: low).** Loss sizes are widely spread, there are no conditional stop orders, and every exit is a market order. Risk is managed by discretion.\n")
        a("**One-line profile:** find extremes and catalysts on the higher timeframe, chase the volume ignition on the lower timeframe, pyramid into winners, bet big and concentrated, stop out by judgement, and ride 1–3 day swings. Results depend heavily on a few large shorts.")
    CS=S.get('copier_sim') or {}; XT=S.get('x_timing') or {}
    if Z:
        a("\n## 七、补充分析\n")
        a(f"**跟单者大概能拿到多少（粗略模拟）：** 用当前保证金倒推每笔开仓时的带单账户余额，把每笔平仓盈亏换算成占余额的百分比，按顺序复利。毛收益约 {CS.get('gross_multiple')} 倍；扣掉每边约 5bp 滑点和盈利单 10% 分润后约 {CS.get('net_multiple')} 倍（{CS.get('start','')[:10]} 至 {CS.get('end','')[:10]}），期间最大回撤约 {pct(abs(CS.get('net_max_drawdown',0)))}，和币安公布的 90 天最大回撤 48.8% 基本吻合。单笔最差约占余额 −28%（11/4 美光多）。这只是示意：忽略资金费、未实现盈亏、持仓重叠和跟单延迟，真实跟单者的结果取决于什么时候进场，晚进场的人可能正好接在回撤上。币安显示跟单者合计盈利 {money(CS.get('binance_copier_pnl',0))} U。\n")
        a(f"**开仓与发推的时间关系：** 全部 {XT.get('n_entries_covered')} 笔开仓里，{pct(XT.get('share_within_2h',0))} 在前后 2 小时内有推文，随机时间点只有 {pct(XT.get('baseline_share_within_2h',0))}；这些推文里 {pct(XT.get('posted_after_share',0))} 是开仓之后发的，间隔中位数约 {XT.get('median_abs_lag_min')} 分钟。靠近开仓的推文多是他对已有仓位的**思路分享**，适合用来理解他的逻辑，不适合当作交易信号。注意他平均每天发约 5 条推，所以随机基准本身就不低。\n")
        a(f"**MAE/MFE 修正：** 持仓期间被 1 分钟 K 线完整覆盖的仓位（{len(P)} 笔里 {int((P.mfe_mae_tf=="1m").sum())} 笔）改用 1 分钟 K 线计算最大浮亏/浮盈，修正了短线单在 5 分钟 K 线下被夸大的问题（例如 KAVA 那笔从 −7.65% 修正为 −1.64%）。")
    else:
        a("\n## 7. Extra analysis\n")
        a(f"**What a copier might have got (rough simulation):** the lead balance at each entry is back-filled from the current margin balance, each closed position is converted to a % of that balance, and the results are compounded in order. Gross ≈ {CS.get('gross_multiple')}×. After ~5 bp slippage per side and a 10% profit share on winners ≈ {CS.get('net_multiple')}× ({CS.get('start','')[:10]} to {CS.get('end','')[:10]}), with a max drawdown of about {pct(abs(CS.get('net_max_drawdown',0)))}, close to Binance's reported 90D max drawdown of 48.8%. The worst single trade is ≈ −28% of balance (MU long, Nov 4). Illustration only: funding, unrealized PnL, overlapping positions and copy latency are ignored, and a copier's result depends heavily on when they joined. Binance reports {money(CS.get('binance_copier_pnl',0))} USDT total copier PnL.\n")
        a(f"**Entries vs his X posts:** of all {XT.get('n_entries_covered')} entries, {pct(XT.get('share_within_2h',0))} have a post within ±2h, against {pct(XT.get('baseline_share_within_2h',0))} for random times. {pct(XT.get('posted_after_share',0))} of those posts came *after* the entry (median gap ≈ {XT.get('median_abs_lag_min')} min). Posts near entries are mostly **commentary on positions he already holds**: useful for understanding his reasoning, not as trade signals. He posts about 5 times a day, so the random baseline is already high.\n")
        a(f"**MAE/MFE fix:** positions whose whole hold is covered by 1-minute candles ({int((P.mfe_mae_tf=="1m").sum())} of {len(P)}) now use 1m data for max adverse/favourable excursion, which corrects inflated values on short trades (e.g. KAVA: −7.65% → −1.64%).")
    if PT:
        st_=PT['state']; ins=st_['in_same']; c_=st_['counts']; W=PT['positions_with_inhold_post']; WO=PT['positions_without']
        E=PT['post_event_5m']; EM=PT['post_event_5m_matched']; OE=PT['order_event_1m']; X_=PT['exit_context']; M=PT['macro']; CP=PT['copiers']
        g=lambda d,h:d.get(str(h),{})
        f2=lambda v:f"{v:+.2f}%"
        def ev(d,h): r=g(d,h); return f"{f2(r['real_mean'])} vs {f2(r['base_mean'])} (z {r['z']})" if r else '–'
        if Z:
            a("\n## 八、推文 × 交易：他怎么分享自己的交易（统计观察）\n")
            a(f"**数据：** 6/1 起全部 {XT0.get('posts')} 条原创推文和回复，人工标注 {XT0.get('posts_relevant')} 条（自曝持仓 / 方向观点 / 宏观 / 谈跟单影响）。把 {st_['n_directional_posts_on_traded']} 条带方向、且提到他交易过的品种的推文拆成 {st_['n_pairs']} 个“推文×品种”，和他当时的仓位对齐。\n")
            a(f"**1. 推文多是分享已有持仓的思路和复盘，而不是交易信号（高可信）。** {st_['n_pairs']} 组里有 {c_.get('in_same',0)} 组是在已有同方向持仓时分享的，通常是在思路得到行情初步验证之后（中位开仓后约 {ins['median_entry_to_post_min']/60:.1f} 小时）；没有持仓时的 {c_.get('none',0)} 条观点之后价格没有可测变化。\n")
            a(f"**2. 分享过的仓位通常还会继续拿很久（中可信）。** 分享到平仓中位 {ins['median_post_to_close_min']:.0f} 分钟，2 小时内平仓只占 {pct(ins['share_close_within_2h'])}，发推时还剩中位 {pct(ins['median_frac_hold_remaining'])} 的持仓时间；分享后首次减仓中位 {ins['median_post_to_first_reduce_min']:.0f} 分钟（n={ins['reduce_known']}）。他分享的多是准备长拿的仓位。\n")
            a(f"**3. 推文后 15–30 分钟有小幅顺向延续，1–4 小时消失（中低可信）。** 持仓中推文：+15m {ev(E['in_same'],900000)}，+30m {ev(E['in_same'],1800000)}，+1h {ev(E['in_same'],3600000)}，+4h {ev(E['in_same'],14400000)}。换成“动量匹配”基准（随机时间点也要求前 1h 有同向走势）：+15m {ev(EM['in_same'],900000)}，+30m {ev(EM['in_same'],1800000)}，+1h {ev(EM['in_same'],3600000)}。没有仓位时的观点推文：+15m {ev(E['no_position'],900000)}，没有效果。推文后主动买卖比没有显著变化。\n")
            a(f"**4. 规模带来的市场冲击：1000 名跟单者同步成交，美股代币非交易时段最明显（中高可信）。** 他的开仓单后 1 分钟价格顺向 {ev(OE['open_all'],60000)}；美股代币非交易时段开仓 +1m {ev(OE['open_tradfi_offhours'],60000)}，但 +1h {ev(OE['open_tradfi_offhours'],3600000)}；同类平仓 +15m {ev(OE['close_tradfi_offhours'],900000)}，即跟单资金同步平仓带来的短暂冲击随后回吐。美股正常时段没有这种效应（开仓 +1m {ev(OE['open_tradfi_rth'],60000)}）。这是大规模跟单在薄盘口里的自然现象，他本人也坦诚谈过，并因此调整过公开仓位的方式（见下方原话）。\n")
            a(f"**5. 顺势进场、回撤时按纪律离场（中高可信）。** 开仓前 5 分钟已朝他方向 {ev(OE['open_all'],-300000)}；平仓单前 5 分钟价格已朝平仓方向（即对他的仓位不利）{ev(OE['close_all'],-300000)}。有推文的仓位平仓前 1h 中位 {X_['with_inhold_post']['median_fav_move_last1h']:+.2f}%，平仓后 1h 继续顺他方向 {X_['with_inhold_post']['median_move_1h_after_close_in_pos_dir']:+.2f}%，反转只有 {pct(X_['with_inhold_post']['share_reversal_after_close'])}（无推文仓位 {pct(X_['without']['share_reversal_after_close'])}）。\n")
            a(f"**6. 他乐于分享的，往往是拿得住的大波段（高可信）。** 持仓期间分享过的 {W['n']} 笔：胜率 {pct(W['win'])}、合计 {money(W['pnl'])} U，持仓中位 {W['median_hold_h']:.1f}h；没发过的 {WO['n']} 笔：胜率 {pct(WO['win'])}、合计 {money(WO['pnl'])} U。他通常在思路被验证、准备长拿时才分享，这反映的是抓大波段、拿得住的能力。\n")
            a(f"**7. 宏观数据：会做，但不是他的强项（低可信，样本小）。** 事件前后 24h 内开的 {M['near_event']['n']} 笔：胜率 {pct(M['near_event']['win'])}、合计 {money(M['near_event']['pnl'])} U；其他 {M['not_near']['n']} 笔：胜率 {pct(M['not_near']['win'])}、合计 {money(M['not_near']['pnl'])} U。CPI {M['by_type']['CPI']['n']} 笔胜率 {pct(M['by_type']['CPI']['win'])}（{money(M['by_type']['CPI']['pnl'])} U），非农 {M['by_type']['NFP']['n']} 笔胜率 {pct(M['by_type']['NFP']['win'])}（{money(M['by_type']['NFP']['pnl'])} U），FOMC {M['by_type']['FOMC']['n']} 笔 {money(M['by_type']['FOMC']['pnl'])} U。他发了 {PT['macro_posts']} 条宏观推文。\n")
            a(f"**8. 跟单规模：** 当前跟单 {CP['current']}/{CP['max']}（满员），历史累计 {CP['total_ever']}，模拟跟单 {CP['mock']}，跟单资金约 {money(CP['copy_aum'])} U，是他保证金 {money(CP['lead_margin'])} U 的 {CP['ratio_copy_to_lead']}×。币安的 AUM 曲线接口实际返回的是收益曲线，所以无法检验“推文是否带来跟单资金增长”；夜间任务从现在开始每天记录一次快照。\n")
            a("**他也坦诚分享止损的单子：** ZAMA 8/22“我来点火吧”后 −16%（−4.7k）；ZEC 10/2（−220k）；ETH 10/29（−98k）；NVDA 11/16（−45k）；ZEC 空 11/22（−17k）。NEIRO 8/21 他提到“才开0.25x你们就冲进去”，之后调整了公开仓位的方式。\n")
            a("**结论：** 他把技术面、事件/宏观、持仓与情绪数据结合起来做决策，推文主要是分享已有持仓的思路和复盘，对价格只有很短暂的影响，并不构成交易信号。他真正的优势在于看准大行情时敢重仓、顺势加仓、拿得住。1000 名跟单者同步成交带来的短时冲击是大规模跟单的自然现象，他本人也公开谈过。所有内容均为基于公开数据的统计观察，仅供研究交流。\n")
        else:
            a("\n## 8. Posts × Trades: how he shares his trading (statistical observation)\n")
            a(f"**Data:** every original post and reply since Jun 1 ({XT0.get('posts')} posts), {XT0.get('posts_relevant')} hand-labelled as position disclosure / directional call / macro / follower-impact. {st_['n_directional_posts_on_traded']} directional posts that name a symbol he traded give {st_['n_pairs']} post × symbol pairs, each aligned with his position at that moment.\n")
            a(f"**1. His posts mostly share the thinking behind positions he already holds; they are commentary, not trade signals (high confidence).** {c_.get('in_same',0)} of {st_['n_pairs']} pairs were shared while he held a same-direction position, usually once the idea had started to play out (median ≈ {ins['median_entry_to_post_min']/60:.1f}h after entry). His {c_.get('none',0)} views shared without a position were followed by no measurable price change.\n")
            a(f"**2. Positions he shares are usually held much longer (medium).** Median post→close {ins['median_post_to_close_min']:.0f} min; only {pct(ins['share_close_within_2h'])} close within 2h; {pct(ins['median_frac_hold_remaining'])} of the hold is still ahead at post time; first reduce after a post at a median {ins['median_post_to_first_reduce_min']:.0f} min (n={ins['reduce_known']}). He mostly shares positions he intends to hold.\n")
            a(f"**3. A small 15–30 min continuation after in-position posts that fades by 1–4h (medium-low).** +15m {ev(E['in_same'],900000)}, +30m {ev(E['in_same'],1800000)}, +1h {ev(E['in_same'],3600000)}, +4h {ev(E['in_same'],14400000)}. Against a momentum-matched baseline (random times that also had a prior-1h move the same way): +15m {ev(EM['in_same'],900000)}, +30m {ev(EM['in_same'],1800000)}, +1h {ev(EM['in_same'],3600000)}. Calls with no position: +15m {ev(E['no_position'],900000)}, no effect. Taker buy/sell share after posts does not change significantly.\n")
            a(f"**4. Scale has a footprint: 1,000 copiers fill alongside him, most visibly on tokenised US stocks outside US hours (medium-high).** Opens: +1m {ev(OE['open_all'],60000)}. TradFi tokens off-hours: opens +1m {ev(OE['open_tradfi_offhours'],60000)} but +1h {ev(OE['open_tradfi_offhours'],3600000)}; closes +15m {ev(OE['close_tradfi_offhours'],900000)}, i.e. the brief impact of copiers closing alongside him fades. No such effect in regular US hours (opens +1m {ev(OE['open_tradfi_rth'],60000)}). This is the natural footprint of large-scale copy trading in thin books; he has discussed it openly and adjusted how he shares positions (see quotes).\n")
            a(f"**5. He enters with momentum and exits with discipline on pullbacks (medium-high).** In the 5 min before opens, price already moved his way {ev(OE['open_all'],-300000)}; before closes, price moved in the closing direction (against his position) {ev(OE['close_all'],-300000)}. Positions with an in-hold post: last hour before exit median {X_['with_inhold_post']['median_fav_move_last1h']:+.2f}%, next hour after close {X_['with_inhold_post']['median_move_1h_after_close_in_pos_dir']:+.2f}% still his way, reversal only {pct(X_['with_inhold_post']['share_reversal_after_close'])} (vs {pct(X_['without']['share_reversal_after_close'])} without a post).\n")
            a(f"**6. The trades he chooses to share tend to be the big swings he holds with conviction (high).** {W['n']} positions with an in-hold post: win {pct(W['win'])}, {money(W['pnl'])} USDT, median hold {W['median_hold_h']:.1f}h. {WO['n']} without: win {pct(WO['win'])}, {money(WO['pnl'])} USDT. He tends to share once an idea is confirmed and he plans to hold; that reflects his skill at catching and holding big swings.\n")
            a(f"**7. Macro events: he trades them, but they are not his edge (low, small samples).** {M['near_event']['n']} trades opened within 24h of an event: win {pct(M['near_event']['win'])}, {money(M['near_event']['pnl'])} USDT; the other {M['not_near']['n']}: win {pct(M['not_near']['win'])}, {money(M['not_near']['pnl'])} USDT. CPI {M['by_type']['CPI']['n']} trades, win {pct(M['by_type']['CPI']['win'])} ({money(M['by_type']['CPI']['pnl'])}); NFP {M['by_type']['NFP']['n']}, win {pct(M['by_type']['NFP']['win'])} ({money(M['by_type']['NFP']['pnl'])}); FOMC {M['by_type']['FOMC']['n']} ({money(M['by_type']['FOMC']['pnl'])}). {PT['macro_posts']} macro posts.\n")
            a(f"**8. Copier scale:** {CP['current']}/{CP['max']} copiers (full), {CP['total_ever']} ever, {CP['mock']} mock copiers, copy AUM ≈ {money(CP['copy_aum'])} USDT = {CP['ratio_copy_to_lead']}× his {money(CP['lead_margin'])} margin. Binance's AUM chart endpoint actually returns PnL, so 'do posts bring in copier money?' cannot be tested yet; the nightly job now logs a daily snapshot.\n")
            a("**He is just as open about trades that stopped out:** ZAMA 'I'll light the fuse' 8/22 then −16% (−4.7k); ZEC 10/2 (−220k); ETH 10/29 (−98k); NVDA 11/16 (−45k); ZEC short 11/22 (−17k). On NEIRO (8/21) he noted 'I only opened 0.25x and you all rushed in', and adjusted how he shares positions afterwards.\n")
            a("**Verdict:** he combines technicals, events/macro, positioning and sentiment. His posts mainly share the thinking behind positions he already holds, have only a brief effect on price, and are not trade signals. His real edge is sizing up, pressing winners and holding on when a big move comes. The short-lived impact of 1,000 copiers filling alongside him is a natural footprint of large-scale copy trading, which he has discussed openly. Everything here is statistical observation from public data, for research and discussion only.\n")
    if _F:
        RK=XE['risk']; W=RK['window']; FT=RK['full_twr']; A=XE['assets']['by_class']; FE=XE.get('fees') or {}; OG=XE.get('open_guess',{}).get('rows') or []; CPX=XE.get('copiers',{})
        mo=' / '.join(f"{m['m'][5:]}月 {m['pnl']/1e4:+.0f}万" if Z else f"{_mon[int(m['m'][5:])]} {m['pnl']/1e3:+,.0f}k" for m in _F['monthly'])
        CLN={'crypto':('加密货币','Crypto'),'us_stock':('美股/个股合约','US stock perps'),'commodity':('大宗商品','Commodities')}
        cl='; '.join(f"{CLN.get(k,(k,k))[0 if Z else 1]} {g['n']}{'笔' if Z else ' trades'}, {'胜率' if Z else 'win'} {g['win_rate']*100:.0f}%, {g['pnl']:+,.0f} U" for k,g in A.items() if g)
        if Z:
            a("\n## 九、全周期、风险与资金\n")
            a(f"- **全周期（币安日线，{_F['start']} → {_F['end']}）：** 累计 {_F['total']:,.0f} U；其中 {_F['window_start']} 之前 {_F['pre_window_pnl']:,.0f} U（{_F['pre_share']*100:.0f}%），这段没有逐笔明细。{_top['asset']} 那笔{_sz}占全周期 {_F['top_trade']['share_full']*100:.0f}%，占逐笔窗口 {_F['top_trade']['share_window']*100:.0f}%；去掉它全周期仍有 {_F['pnl_ex_top_full']:,.0f} U。")
            a(f"- **按月：** {mo}。全周期最大回撤 {_F['max_dd']['u']:,.0f} U（{_F['max_dd']['peak']} → {_F['max_dd']['trough']}）。")
            a(f"- **风险（逐笔）：** 最大回撤 {W['max_dd_u']:,.0f} U；最长连亏 {W['longest_loss_streak']} 笔、连赢 {W['longest_win_streak']} 笔；盈亏比 {W['payoff']}，盈利因子 {W['profit_factor']}；持仓中位 盈利单 {W['hold_win_med']:.1f}h / 亏损单 {W['hold_loss_med']:.1f}h；亏损超过 5 万 U 后下一笔名义仓位中位为上一笔的 {(W['size_ratio_after_big_loss_med'] or 0)*100:.0f}%（{W['n_big_losses']} 次）。按币安收益率日线估算的年化夏普：全周期 {FT['sharpe_ann']}，7/31 前 {RK['pre_twr']['sharpe_ann']}，7/31 后 {RK['post_twr']['sharpe_ann']}（币安显示 {float(RK['binance_sharpe']):.2f}）。")
            a(f"- **按资产类别：** {cl}。")
            if FE: a(f"- **费用：** 成交覆盖的 {FE['n_covered']} 笔仓位，毛利 {FE['gross']:,.0f} U，手续费 {FE['fees']:,.0f} U，资金费等 {FE['funding_other']:,.0f} U，实际费率 {FE['fee_bps']} bp；全部仓位手续费估算约 {FE['est_all_fees']:,.0f} U（约占净利 {FE['est_fee_share_of_net']*100:.1f}%）。")
            if OG: a("- **当前未平仓（推测）：** " + '；'.join(f"{r['symbol']} {'空' if r['side']=='Short' else '多'} 约 {r['notional_est']/1e4:.0f} 万 U，均价约 {r['avg_entry_est']:.2f}，{r['first_order_sgt']} 起" for r in OG) + "。由订单推算，非官方数据。")
            a(f"- **跟单数据：** 已记录 {CPX.get('n_days',0)} 天快照，满 {CPX.get('min_days',14)} 天后再分析变化。")
        else:
            a("\n## 9. Full period, risk and costs\n")
            a(f"- **Full period (Binance daily, {_F['start']} → {_F['end']}):** {_F['total']:,.0f} U in total; {_F['pre_window_pnl']:,.0f} U ({_F['pre_share']*100:.0f}%) came before {_F['window_start']}, a period with no per-trade detail. The {_top['asset']} {_se} is {_F['top_trade']['share_full']*100:.0f}% of the full period and {_F['top_trade']['share_window']*100:.0f}% of the per-trade window; without it the full period is still {_F['pnl_ex_top_full']:,.0f} U.")
            a(f"- **By month:** {mo}. Full-period max drawdown {_F['max_dd']['u']:,.0f} U ({_F['max_dd']['peak']} → {_F['max_dd']['trough']}).")
            a(f"- **Risk (per trade):** max drawdown {W['max_dd_u']:,.0f} U; longest losing streak {W['longest_loss_streak']}, winning streak {W['longest_win_streak']}; payoff {W['payoff']}, profit factor {W['profit_factor']}; median hold winners {W['hold_win_med']:.1f}h / losers {W['hold_loss_med']:.1f}h; after losses over 50k U the next trade's notional is a median {(W['size_ratio_after_big_loss_med'] or 0)*100:.0f}% of the losing one ({W['n_big_losses']} cases). Annualised Sharpe estimated from Binance's daily ROI: full period {FT['sharpe_ann']}, pre-Jul 31 {RK['pre_twr']['sharpe_ann']}, post {RK['post_twr']['sharpe_ann']} (Binance shows {float(RK['binance_sharpe']):.2f}).")
            a(f"- **By asset class:** {cl}.")
            if FE: a(f"- **Costs:** for the {FE['n_covered']} positions covered by fills, gross {FE['gross']:,.0f} U, fees {FE['fees']:,.0f} U, funding etc. {FE['funding_other']:,.0f} U, effective fee rate {FE['fee_bps']} bp; estimated fees across all positions ≈ {FE['est_all_fees']:,.0f} U (≈{FE['est_fee_share_of_net']*100:.1f}% of net).")
            if OG: a("- **Open positions (inferred):** " + '; '.join(f"{r['symbol']} {r['side'].lower()} ≈ {r['notional_est']/1e6:.2f}M U, avg ≈ {r['avg_entry_est']:.2f}, since {r['first_order_sgt']}" for r in OG) + ". Inferred from orders, not official.")
            a(f"- **Copier data:** {CPX.get('n_days',0)} day(s) of snapshots so far; changes will be analysed after {CPX.get('min_days',14)} days.")
    a("\n## 十、他本人的相关原话（X @thankUcrypto）\n" if Z else "\n## 10. Relevant quotes from his X account (@thankUcrypto, Chinese originals)\n")
    quotes=[('2026-11-29','我不信任单纯的 k 线，但是我也会通过 k 线判断市场结构和模糊的市场情绪一提升我的成功概率。','https://x.com/thankUcrypto/status/2126922003873693914'),
     ('2026-11-17','我平均一个单子23H持仓……我只是在追寻某一段时间的某种特定规律，可能是观察不同标的共性，可能是某个事件，可能是某个特定结构。',None),
     ('2026-11-24','交易和短线不短线不重要。你为什么开，什么条件开，为什么平，什么条件平，很重要。……挂了150止盈。','https://x.com/thankUcrypto/status/2125155429512855651'),
     ('2026-11-26','昨天反弹 2%+才追的，日内其实位置买的很差。但是在日线来看，暴力反弹后的二探……这买点变成了日线级别收针。','https://x.com/thankUcrypto/status/2125749179712676308'),
     ('2026-11-22','开平仓只影响分钟级别行情。',None),
     ('2026-11-14','周末的暴跌可以抄，周末的阴跌不能碰。',None),
     ('2026-11-13','不知道大饼跌破日线Ma120以后还在做多的人怎么想的。',None),
     ('2026-11-05','昨天亏了一单以太空，亏30万美金，止损后以太拉了8%，不损要爆仓。还亏了一单美光多……805损的。','https://x.com/thankUcrypto/status/2118423471659336188'),
     ('2026-11-26','从不马丁，那时候是做震荡向下挂单每单都有止损。',None),
     ('2026-11-29','以目前的走法来看，4 小时级别有机会情绪反转向上。','https://x.com/thankUcrypto/status/2127125184394252534')]
    for d,q,u in quotes: a(f"- {d}：“{q}”" + (f" [{('链接' if Z else 'link')}]({u})" if u else ''))
    a("\n---\n" + (f"*方法局限：逐笔分析只有 7/31 之后的 {len(_TT)} 笔仓位（之前只有币安日线），样本量有限；入场价用首笔成交所在 1 分钟 K 线的开盘价近似；1m/5m 的入场后表现可能被他自己和跟单资金的冲击放大；X 推文的分类是人工标注，有主观性。所有结论都是推断，仅供研究，不构成投资建议。*" if Z else
      f"*Limitations: only {len(_TT)} positions after Jul 31 have per-trade detail (earlier months only have Binance's daily curve), so the sample is small. The entry reference price is approximated by the open of the 1-minute candle containing the first fill. Post-entry 1m/5m performance may be amplified by his own and his copiers' market impact. X post labels are hand-made and partly subjective. Every conclusion is inference, for research only, not investment advice.*"))
    open(f"{SD}/analysis_{lang}.md",'w').write('\n'.join(md)+'\n')
print('ok')
