import requests, re, json
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
r=S.get("https://www.to.pima.gov/pctoDocs/",timeout=60); out["page"]=r.text[:3000]
js=re.findall(r'src="([^"]+\.js[^"]*)"',r.text); out["js"]=js
for j in js[:6]:
    u=j if j.startswith("http") else "https://www.to.pima.gov"+(j if j.startswith("/") else "/pctoDocs/"+j)
    try:
        t=S.get(u,timeout=60).text
        out["api_"+j]=sorted(set(re.findall(r'["\'`](/?(?:api|static|pctoDocs)[^"\'`]{2,120})["\'`]',t)))[:80]
        out["levy_"+j]=[t[m.start()-200:m.end()+200] for m in re.finditer(r'(?i)levies',t)][:5]
    except Exception as e: out["err_"+j]=str(e)
for u in ("https://www.to.pima.gov/static/files/","https://www.to.pima.gov/api/documents","https://www.to.pima.gov/pctoDocs/api/files"):
    try: r=S.get(u,timeout=30); out[u]=[r.status_code, r.text[:800]]
    except Exception as e: out[u]=str(e)
json.dump(out,open("probe/out.json","w"),indent=1)
