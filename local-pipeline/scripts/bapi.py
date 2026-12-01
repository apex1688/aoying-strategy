import requests, json, time, os
# proxy: env AOYING_PROXY wins, default = LAN resin HTTP entry (no credentials).
# upstream used socks5h://127.0.0.1:1088 (an SSH tunnel that does not exist on this host).
_PROXY=os.environ.get('AOYING_PROXY','http://192.168.0.19:2268').strip()
PROX={'http':_PROXY,'https':_PROXY} if _PROXY else None
B='https://www.binance.com/bapi/futures/'
H={'content-type':'application/json','clienttype':'web','lang':'en','user-agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36'}
PID='5075281354358777856'
S=requests.Session()
def call(path, body=None, params=None, method=None, tries=3):
    url=B+path
    for i in range(tries):
        try:
            if body is not None or method=='POST':
                r=S.post(url,json=body or {},params=params,headers=H,proxies=PROX,timeout=30)
            else:
                r=S.get(url,params=params,headers=H,proxies=PROX,timeout=30)
            try: return r.status_code, r.json()
            except Exception: return r.status_code, r.text[:300]
        except Exception as e:
            err=str(e); time.sleep(2)
    return None, err

def call_retry(path, body=None, params=None, tries=8, pause=1.5):
    c=j=None
    for i in range(tries):
        c,j=call(path, body=body, params=params)
        if isinstance(j,dict) and j.get('code')=='000000': return c,j
        # 429/403 = upstream throttling the shared egress IP -> back off harder than a plain retry
        time.sleep(pause*(i+1)+5 if c in (429,403) else pause*(i+1))
    return c,j
