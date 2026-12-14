import requests, re, json, io, zipfile, csv
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
for k,u in {"vm":"https://phoenixopendata.com/dataset/3eae9a4a-98b9-40c8-8df7-8c00c1756235/resource/28ccc0a5-49c8-495c-b91f-193de5ce2cb7/download/googletransit.zip","st":"https://www.suntran.com/wp-content/uploads/2024/07/SunTranGTFS.zip"}.items():
    try:
        r=S.get(u,timeout=180); o={"status":r.status_code,"len":len(r.content)}
        if r.content[:2]==b"PK":
            z=zipfile.ZipFile(io.BytesIO(r.content)); o["files"]=z.namelist()
            for f in ("routes.txt","calendar.txt","feed_info.txt","agency.txt"):
                if f in z.namelist(): o[f]=z.read(f).decode("utf-8-sig").splitlines()[:6]
            o["trips_head"]=z.read("trips.txt").decode("utf-8-sig").splitlines()[:3]
            o["st_head"]=z.read("stop_times.txt").decode("utf-8-sig").splitlines()[:3]
        out[k]=o
    except Exception as e: out[k]=str(e)
for q in ['"Supervisor Districts" Maricopa','"Supervisor Districts" Pima','"Supervisorial Districts" Arizona','"Council Districts" Phoenix','Tucson Wards','"Council Districts" Mesa','"Board of Supervisors" districts Arizona county','"Supervisor Districts" Pinal']:
    try:
        r=S.get("https://www.arcgis.com/sharing/rest/search",params={"q":q+' type:"Feature Service"',"f":"json","num":15},timeout=60).json()
        out["s:"+q]=[(i["title"],i["owner"],i.get("url"),i.get("modified")) for i in r.get("results",[])]
    except Exception as e: out["s:"+q]=str(e)
json.dump(out,open("probe/out.json","w"),indent=1)
