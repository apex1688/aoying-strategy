"""Render the 1200x630 share card (assets/og.png) from current site data."""
import json, asyncio
from playwright.async_api import async_playwright
R='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-build'
S=json.load(open(f'{R}/data/summary.json')); E=json.load(open(f'{R}/data/extras.json'))
o=S['stats']['overall']; sh=S['stats']['by_side'].get('Short',{}) if isinstance(S['stats'].get('by_side'),dict) else {}
F=E['full']; T=json.load(open(f'{R}/data/trades_table.json'))
rows=T if isinstance(T,list) else T.get('rows',[])
w0=min(r['opened_sgt'] for r in rows)[:10]; w1=max(r['closed_sgt'] for r in rows)[:10]
md=lambda x:f"{int(x[5:7])}/{int(x[8:10])}"
def wan(x): return f"{x/1e4:.0f} 万 U"
chips=[('全周期累计',wan(F['total']),f"{md(F['start'])}–{md(F['end'])} 币安日线"),
       ('逐笔已平仓',wan(o['pnl']),f"{len(rows)} 笔 · {md(w0)}–{md(w1)}"),
       ('胜率',f"{o['win_rate']*100:.0f}%",f"盈利因子 {E['risk']['window']['profit_factor']}"),
       ('单笔最大占比',f"{F['top_trade']['share_full']*100:.0f}%",f"{F['top_trade']['asset']} {'空单' if F['top_trade']['side']=='Short' else '多单'} · 全周期")]
html=f'''<html><head><meta charset="utf-8"><style>
body{{margin:0;width:1200px;height:630px;background:radial-gradient(900px 500px at 85% -10%,#24314f 0,transparent 60%),#0b0e14;color:#e6e9f0;font-family:"Noto Sans CJK SC","PingFang SC","Microsoft YaHei",sans-serif;box-sizing:border-box;padding:56px 64px;position:relative}}
.b{{display:inline-block;background:linear-gradient(90deg,#f0b90b,#ffd65a);color:#111;font-weight:800;padding:6px 16px;border-radius:999px;font-size:22px}}
h1{{font-size:58px;margin:26px 0 8px;line-height:1.15}}.s{{color:#8a94a8;font-size:26px}}
.g{{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;margin-top:44px}}.c{{background:#151b29;border:1px solid #232c40;border-radius:18px;padding:18px 20px}}
.l{{color:#8a94a8;font-size:21px}}.v{{font-size:40px;font-weight:800;color:#f0b90b;margin:6px 0}}.n{{color:#8a94a8;font-size:18px}}
.f{{position:absolute;left:64px;right:64px;bottom:40px;display:flex;justify-content:space-between;color:#8a94a8;font-size:21px}}
</style></head><body><span class="b">🦅 策略拆解 · Strategy Deep Dive</span>
<h1>熬鹰资本 @thankUcrypto</h1><div class="s">币安带单实盘交易记录 · 风险指标 · 推文 × 交易 · 每晚自动更新</div>
<div class="g">{''.join(f'<div class="c"><div class="l">{a}</div><div class="v">{b}</div><div class="n">{c}</div></div>' for a,b,c in chips)}</div>
<div class="f"><span>数据截至 {S.get('generated_sgt','')[:16]} (UTC+8)</span><span>分析：zgysgx</span></div></body></html>'''
async def run():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':1200,'height':630})
        await pg.set_content(html); await pg.wait_for_timeout(300)
        await pg.screenshot(path=f'{R}/assets/og.png'); await b.close()
asyncio.run(run()); print('og ok')
