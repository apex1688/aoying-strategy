import sys, asyncio
from playwright.async_api import async_playwright
import re; BASE=re.sub(r'[?&]lang=[a-z]+','',sys.argv[1]); TAG=sys.argv[2] if len(sys.argv)>2 else 'local'
async def run():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for name,vp,lang in [('desktop',{'width':1366,'height':900},'zh'),('mobile',{'width':390,'height':844},'zh'),('desktop',{'width':1366,'height':900},'en'),('mobile',{'width':390,'height':844},'en')]:
            ctx=await b.new_context(viewport=vp,device_scale_factor=2 if name=='mobile' else 1)
            pg=await ctx.new_page(); errs=[]
            pg.on('console',lambda m: errs.append(m.text) if m.type=='error' else None)
            pg.on('pageerror',lambda e: errs.append(str(e)))
            url=BASE+((('&' if '?' in BASE else '?')+'lang=en') if lang=='en' else '')
            r=await pg.goto(url,wait_until='networkidle')
            await pg.wait_for_selector('#eqChart canvas',timeout=15000)
            ncan=await pg.locator('#eqChart canvas').count()
            sw=await pg.evaluate('document.documentElement.scrollWidth')
            await pg.screenshot(path=f'/mnt/apex20260930/apps/aoying-strategy/local-pipeline/screens/{TAG}_{name}_{lang}_top.png')
            for sel,nm in [('#full','full1'),('#fullChart','full2'),('#full .g4','full3'),('#full .guess','full4'),('#full table >> nth=-1','full5')]:
                await pg.locator(sel).first.scroll_into_view_if_needed(); await pg.evaluate('window.scrollBy(0,-120)'); await pg.wait_for_timeout(300)
                await pg.screenshot(path=f'/mnt/apex20260930/apps/aoying-strategy/local-pipeline/screens/{TAG}_{name}_{lang}_{nm}.png')
            fc=await pg.locator('#fullChart canvas').count()
            print('fullcanvas',fc)
            await pg.locator('#indicators').scroll_into_view_if_needed(); await pg.wait_for_timeout(300)
            await pg.screenshot(path=f'/mnt/apex20260930/apps/aoying-strategy/local-pipeline/screens/{TAG}_{name}_{lang}_indicators.png')
            await pg.locator('#postsx').scroll_into_view_if_needed(); await pg.wait_for_selector('#pxChart canvas',timeout=15000)
            await pg.locator('#pxTabs button[data-s="ETHUSDT"]').click(); await pg.wait_for_timeout(1200)
            await pg.locator('#pxChart').scroll_into_view_if_needed(); await pg.wait_for_timeout(300)
            pxposts=await pg.locator('#pxPosts .post').count()
            await pg.screenshot(path=f'/mnt/apex20260930/apps/aoying-strategy/local-pipeline/screens/{TAG}_{name}_{lang}_postsx.png')
            await pg.locator('#postsx .take').scroll_into_view_if_needed(); await pg.wait_for_timeout(300)
            await pg.screenshot(path=f'/mnt/apex20260930/apps/aoying-strategy/local-pipeline/screens/{TAG}_{name}_{lang}_postsx_findings.png')
            await pg.locator('#profile').scroll_into_view_if_needed(); await pg.wait_for_timeout(300)
            await pg.screenshot(path=f'/mnt/apex20260930/apps/aoying-strategy/local-pipeline/screens/{TAG}_{name}_{lang}_playbook.png')
            await pg.locator('#tradeTable tr.click').first.scroll_into_view_if_needed(); await pg.locator('#tradeTable tr.click').first.click()
            await pg.wait_for_selector('#tradeChart canvas',timeout=20000); await pg.wait_for_timeout(800)
            await pg.wait_for_selector('#tfRow button'); await pg.locator('#tfRow button').first.click(); await pg.wait_for_timeout(600)
            tfs=await pg.locator('#tfRow button').all_inner_texts()
            tc=await pg.locator('#tradeChart canvas').count()
            await pg.screenshot(path=f'/mnt/apex20260930/apps/aoying-strategy/local-pipeline/screens/{TAG}_{name}_{lang}_trade.png')
            await pg.click('#modalClose')
            # click zh/en toggle roundtrip
            await pg.click('#btn-en' if lang=='zh' else '#btn-zh'); await pg.wait_for_timeout(500)
            t=await pg.title()
            xl=await pg.locator('.xlink').is_visible(); xh=await pg.locator('.xlink').get_attribute('href')
            hm=await pg.locator('#heatmap td.z').count(); cp=await pg.locator('#cpChart canvas').count()
            print(name,lang,'pxposts',pxposts,'tfs',tfs,'xlink',xl,xh,'heat',hm,'copier',cp,'status',r.status,'eqcanvas',ncan,'tradecanvas',tc,'scrollW',sw,'title-after-toggle',t,'errors',errs)
            await ctx.close()
        await b.close()
asyncio.run(run())
