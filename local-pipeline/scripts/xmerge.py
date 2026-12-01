"""Merge X search result files (search_posts_all JSON dumps) into site-data/x_posts_raw.json.
Usage: python3 xmerge.py <dir-with-json-dumps> ...   Dedupes by id and drops superseded edit versions
(ids listed as non-final in another post's edit_history, plus same-text near-duplicates within 2h)."""
import json,sys,glob,os,datetime as D,difflib
SD='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-data'; F=f'{SD}/x_posts_raw.json'
SGT=D.timezone(D.timedelta(hours=8))
def parse(f):
    s=open(f).read(); i=s.find('{')
    if i<0: return {}
    try: return json.JSONDecoder(strict=False).raw_decode(s[i:])[0]
    except Exception: return {}
old=json.load(open(F)) if os.path.exists(F) else []
by={p['id']:p for p in old}; superseded=set(); added=0
for d in sys.argv[1:]:
    for f in sorted(glob.glob(os.path.join(d,'*.txt'))+glob.glob(os.path.join(d,'*.json'))):
        for x in (parse(f).get('data') or []):
            if x.get('author_id') and x['author_id']!='705564530936418304': continue
            h=x.get('edit_history_tweet_ids') or []
            superseded.update(h[:-1])
            refs=[r['type'] for r in x.get('referenced_tweets',[])]
            ts=int(D.datetime.fromisoformat(x['created_at'].replace('Z','+00:00')).timestamp()*1000)
            rec=dict(id=x['id'],created_utc=x['created_at'],text=x.get('text',''),metrics=x.get('public_metrics',{}),is_reply='replied_to' in refs,is_quote='quoted' in refs,
                     url=x.get('url') or f"https://x.com/thankUcrypto/status/{x['id']}",ts=ts,created_sgt=D.datetime.fromtimestamp(ts/1000,SGT).strftime('%Y-%m-%d %H:%M'),
                     conversation_id=x.get('conversation_id'),edit_history=h)
            if 'retweeted' in refs: continue
            if x['id'] not in by: added+=1
            else: rec={**by[x['id']],**{k:v for k,v in rec.items() if v not in (None,[],'')}}
            by[x['id']]=rec
ps=sorted(by.values(),key=lambda p:p['ts'])
# near-duplicate (edited/reposted) detection: same text >=0.85 similar within 2h -> keep the later one
drop=set(i for i in superseded if i in by)
for i,a in enumerate(ps):
    for b in ps[i+1:i+8]:
        if b['ts']-a['ts']>2*3600*1000: break
        if a['id'] in drop: break
        if len(a['text'])>30 and difflib.SequenceMatcher(None,a['text'],b['text']).ratio()>=0.85: drop.add(a['id'])
out=[p for p in ps if p['id'] not in drop]
json.dump(out,open(F,'w'),ensure_ascii=False)
json.dump(sorted(drop),open(f'{SD}/x_dropped_dupes.json','w'))
print(f'x_posts_raw: {len(out)} posts (+{added} new ids, {len(drop)} superseded/duplicate dropped), {out[0]["created_sgt"]} → {out[-1]["created_sgt"]}, replies {sum(p["is_reply"] for p in out)}')
