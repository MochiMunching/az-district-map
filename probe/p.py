import requests, re, json, io, zipfile, csv
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
def grab(name,url,n=4000):
    try:
        r=S.get(url,timeout=180); out[name]={"status":r.status_code,"len":len(r.content),"ct":r.headers.get("content-type")}
        return r
    except Exception as e: out[name]={"err":str(e)}
for y in ("24","23","22"):
    for f in ("zpallagi","zpallnoagi","incyallagi","incyallnoagi","incdallagi"):
        r=grab(f"irs_{y}{f}",f"https://www.irs.gov/pub/irs-soi/{y}{f}.csv")
        if r is not None and r.status_code==200:
            t=r.text.splitlines(); out[f"irs_{y}{f}"]["head"]=t[0]
            out[f"irs_{y}{f}"]["az"]=[l for l in t if re.match(r'^"?04"?,|^.*,AZ,',l)][:8]
r=grab("irs_zip_page","https://www.irs.gov/statistics/soi-tax-stats-individual-income-tax-statistics-2023-zip-code-data-soi")
if r is not None: out["irs_zip_page"]["links"]=sorted(set(re.findall(r'href="([^"]+\.(?:csv|zip|xlsx|docx))"',r.text)))
r=grab("ador_page","https://azdor.gov/node/831")
if r is not None:
    links=sorted(set(re.findall(r'href="([^"]+\.csv)"',r.text))); out["ador_page"]["csv"]=links
    if links:
        u=links[-1] if links[-1].startswith("http") else "https://azdor.gov"+links[-1]
        for l in links:
            if "ALL" in l: u=l if l.startswith("http") else "https://azdor.gov"+l; break
        c=grab("ador_csv",u)
        if c is not None:
            t=c.text.splitlines(); out["ador_csv"]["url"]=u; out["ador_csv"]["head"]=t[:40]
            out["ador_csv"]["retail"]=[l for l in t if re.search(r'\b017\b|Retail',l)][:150]
            out["ador_csv"]["n"]=len(t)
for svc in ("tigerWMS_Census2020","Tracts_Blocks","PUMA_TAD_TAZ_UGA_ZCTA"):
    r=grab("tw_"+svc,f"https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/{svc}/MapServer?f=json")
    try: out["tw_"+svc]["layers"]=[(l["id"],l["name"]) for l in r.json().get("layers",[])]
    except Exception as e: out["tw_"+svc]["e"]=str(e)
json.dump(out,open("probe/out.json","w"),indent=1)
