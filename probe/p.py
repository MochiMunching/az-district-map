import requests, json
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
def info(k,u):
    try:
        j=S.get(u+"?f=json",timeout=60).json()
        if "layers" in j: out[k]=[(l["id"],l["name"]) for l in j["layers"]]; return
        out[k+"_f"]=[f["name"] for f in j.get("fields",[])]
        q=S.get(u+"/query",params={"where":"1=1","outFields":"*","returnGeometry":"false","f":"json","resultRecordCount":40},timeout=60).json()
        out[k+"_r"]=[{a:b for a,b in f["attributes"].items() if not a.lower().startswith(("shape","globalid"))} for f in q.get("features",[])]
    except Exception as e: out[k]=repr(e)[:200]
info("pimasup","https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/CountySupDist_HFL/FeatureServer")
info("pimasup0","https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/CountySupDist_HFL/FeatureServer/0")
info("yav","https://services1.arcgis.com/BajuNXbtZNiBKFkx/ArcGIS/rest/services/Election_Districts_2024_WFL1/FeatureServer")
info("yav0","https://services1.arcgis.com/BajuNXbtZNiBKFkx/ArcGIS/rest/services/Election_Districts_2024_WFL1/FeatureServer/0")
for q in ['owner:tucsondata_cotgis Ward','owner:lsharp1_cotgis Ward Boundaries','Tucson City Council Ward Boundaries','Coconino Supervisor Districts','Cochise Supervisor Districts','Yuma County Supervisor Districts','Pinal County Supervisor Districts 2022','Pima County Supervisor Districts']:
    r=S.get("https://www.arcgis.com/sharing/rest/search",params={"q":q+' type:"Feature Service"',"f":"json","num":12},timeout=60).json()
    out["s:"+q]=[(i["title"],i["owner"],i.get("url"),i.get("modified")) for i in r.get("results",[])]
json.dump(out,open("probe/out.json","w"),indent=1,default=str)
