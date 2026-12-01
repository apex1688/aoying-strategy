"""Set content-hash cache-busting versions for app.js / app.css / og.png in index.html."""
import hashlib, re
R='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-build'
h=lambda f:hashlib.md5(open(f'{R}/{f}','rb').read()).hexdigest()[:10]
s=open(f'{R}/index.html').read(); o=s
for f in ['assets/app.js','assets/app.css','assets/og.png']:
    s=re.sub(re.escape(f)+r'\?v=[0-9a-zA-Z]+', f'{f}?v={h(f)}', s)
if s!=o: open(f'{R}/index.html','w').write(s)
print('stamp', h('assets/app.js'))
