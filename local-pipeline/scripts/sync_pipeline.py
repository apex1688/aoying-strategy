"""Mirror /mnt/apex20260930/apps/aoying-strategy/local-pipeline/scripts into site-repo/pipeline (no logs, local secrets or caches)."""
import os,shutil,fnmatch
S='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/scripts'; D='/mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-build/pipeline'
EX=['*.log','*.err','.env*','__pycache__','last_collect.json','README.md','*.pyc']
os.makedirs(D,exist_ok=True)
keep=set()
for f in os.listdir(S):
    p=os.path.join(S,f)
    if any(fnmatch.fnmatch(f,e) for e in EX) or not os.path.isfile(p): continue
    shutil.copy2(p,os.path.join(D,f)); keep.add(f)
for f in os.listdir(D):
    if f not in keep and f!='README.md': os.remove(os.path.join(D,f))
print('pipeline mirrored:',len(keep),'files')
