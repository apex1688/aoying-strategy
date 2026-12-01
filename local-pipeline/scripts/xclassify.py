"""Rule-based classification of @thankUcrypto posts. Input xraw/all_posts.json -> site-data/x_posts_all.json"""
import json,re
SYM=[('BTCUSDT',r'BTC|比特币|大饼|(?<![二姨])饼(?!干)'),('ETHUSDT',r'ETH|以太|二饼|姨太'),('SOLUSDT',r'\bSOL\b|索拉纳'),
 ('SKHYNIXUSDT',r'海力士|hynix|SKH'),('SNDKUSDT',r'闪迪|SNDK|sandisk'),('MUUSDT',r'美光|\bMU\b'),('NVDAUSDT',r'英伟达|NVDA|老黄'),
 ('ZECUSDT',r'ZEC|大零币|零币'),('HYPEUSDT',r'HYPE'),('XAUUSDT',r'黄金|XAU|gold'),('CLUSDT',r'原油|石油|\bCL\b|WTI'),('ASTERUSDT',r'aster'),
 ('TSLAUSDT',r'特斯拉|TSLA'),('SPCXUSDT',r'spacex|SPCX|星链|[Ss]pace ?[Xx]'),('MSTRUSDT',r'MSTR|微策略'),('CRCLUSDT',r'CRCL|circle'),
 ('DOGEUSDT',r'DOGE|狗狗币'),('ZAMAUSDT',r'zama'),('QQQ',r'QQQ|纳指|纳斯达克|美股'),('STORAGE',r'存储|内存|显卡')]
MACRO=r'CPI|PPI|PCE|FOMC|美联储|联储|降息|加息|利率|鲍威尔|非农|就业|失业|GDP|通胀|衰退|关税|财报|earnings|ETF|SEC|特朗普|川普|国债|收益率|日元|日本央行|美元|政策|战争|伊朗|以色列|俄|乌|停火|政府停摆|大选|议息|点阵图|缩表|流动性危机|宏观|经济数据|数据公布|合并|上市|IPO'
DISC=r'开了|开仓|加仓|减仓|补仓|平了|平仓了|全平|止盈了|止损了|损了|损空单|损多单|割了|清仓|清了|入场|进场|上车了|下车|进了|接回来|抄了|抄底了|做空了|做多了|空了点|多了点|空了一|多了一|开空|开多|反手|锁仓|吃空单|吃多单|空单|多单|拿着|还在拿|没平|浮盈|浮亏|我(现在|目前|也)?(在)?(做空|做多|空着|多着)|仓位还|持仓|挂单|挂了'
CALL=r'看多|看空|看涨|看跌|会涨|会跌|要涨|要跌|还要跌|还会跌|还能涨|反弹|回调|突破|假突破|跌破|新高|新低|见顶|顶部|底部|筑底|抄底|可抄|做多|做空|目标|支撑|压力|阻力|止跌|拉盘|砸盘|起飞|暴跌|暴涨|画门|下跌|上涨|多头|空头|机会|该(空|多)|可以(空|多)|别(空|多)|不要(空|多)|上方|下方|\d{4,6}(-|到|~)\d{4,6}|剧本|趋势'
def syms(t): return [s for s,p in SYM if re.search(p,t,re.I if s in ('ASTERUSDT','ZAMAUSDT','SPCXUSDT','SNDKUSDT','SKHYNIXUSDT','CRCLUSDT') else 0)]
def direction(t):
    up=len(re.findall(r'看多|看涨|会涨|要涨|还能涨|反弹|突破(?!失败)|新高|抄底|可抄|做多|开多|多单|起飞|暴涨|上涨|多头|筑底|底部|止跌|拉盘|接回|上车',t))
    dn=len(re.findall(r'看空|看跌|会跌|要跌|还要跌|还会跌|跌破|新低|见顶|顶部|做空|开空|空单|砸盘|暴跌|画门|下跌|空头|补跌|拉稀|开跌|空回来',t))
    return 1 if up>dn else -1 if dn>up else 0
def classify(p):
    t=p['text']; tags=[]
    if re.search(DISC,t): tags.append('position')
    if re.search(CALL,t) and (syms(t) or re.search(r'\d{4,6}',t)): tags.append('call')
    if re.search(MACRO,t): tags.append('macro')
    main=tags[0] if tags else 'other'
    return main,tags
if __name__=='__main__':
    L=json.load(open('/mnt/apex20260930/apps/aoying-strategy/local-pipeline/xraw/all_posts.json'))
    for p in L:
        p['cls'],p['tags']=classify(p); p['symbols']=syms(p['text']); p['dir']=direction(p['text'])
    json.dump(L,open('/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-data/x_posts_all.json','w'),ensure_ascii=False)
    import collections; print(collections.Counter(p['cls'] for p in L), collections.Counter(s for p in L for s in p['symbols']).most_common(12))
