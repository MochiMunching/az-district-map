import requests, json, csv, io
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
def info(k,u,pt=None):
    try:
        j=S.get(u+"?f=json",timeout=60).json()
        if "layers" in j and "fields" not in j: out[k]=[(l["id"],l["name"]) for l in j["layers"]]; u=u+"/"+str(j["layers"][0]["id"]); j=S.get(u+"?f=json",timeout=60).json()
        out[k+"_f"]=[f["name"] for f in j.get("fields",[])]
        p={"where":"1=1","outFields":"*","returnGeometry":"false","f":"json","resultRecordCount":2}
        if pt: p.update(geometry=f"{pt[1]},{pt[0]}",geometryType="esriGeometryPoint",inSR=4326,spatialRel="esriSpatialRelIntersects")
        r=S.get(u+"/query",params=p,timeout=60,headers={"Origin":"https://mochimunching.github.io"})
        out[k+"_cors"]=r.headers.get("Access-Control-Allow-Origin")
        out[k+"_r"]=[{a:b for a,b in f["attributes"].items() if not a.lower().startswith(("shape","globalid"))} for f in r.json().get("features",[])]
        out[k+"_count"]=S.get(u+"/query",params={"where":"1=1","returnCountOnly":"true","f":"json"},timeout=60).json()
    except Exception as e: out[k]=repr(e)[:200]
info("mcp","https://services.arcgis.com/ykpntM6e3tHvzKRJ/arcgis/rest/services/Maricopa_County_Voting_Precincts_(2026_)/FeatureServer",(33.4255,-111.94))
info("pima","https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/VoterPre_HFL/FeatureServer",(32.23,-110.95))
info("yav","https://services1.arcgis.com/BajuNXbtZNiBKFkx/ArcGIS/rest/services/Election_Districts_2024_WFL1/FeatureServer/0",(34.54,-112.4685))
info("coch","https://services6.arcgis.com/Yxem0VOcqSy8T6TE/arcgis/rest/services/Ele_Precinct2022/FeatureServer",(31.55,-110.3))
for q in ['Pinal County voting precincts','Pima County voting precincts','Coconino precincts','Mohave precincts','Yuma County precincts','Navajo County precincts']:
    r=S.get("https://www.arcgis.com/sharing/rest/search",params={"q":q+' type:"Feature Service"',"f":"json","num":8},timeout=60).json()
    out["s:"+q]=[(i["title"],i["owner"],i.get("url"),i.get("modified")) for i in r.get("results",[])]
try:
    r=S.get("https://share.mobilitydata.org/catalogs-csv",timeout=120)
    rows=list(csv.DictReader(io.StringIO(r.text)))
    out["mdb_cols"]=list(rows[0].keys())
    out["mdb_az"]=[{k:v for k,v in x.items() if k in ("mdb_source_id","data_type","provider","name","location.subdivision_name","location.municipality","urls.direct_download","urls.latest","status","redirect.id")} for x in rows if x.get("location.subdivision_name")=="Arizona" and x.get("data_type")=="gtfs"]
except Exception as e: out["mdb"]=repr(e)
json.dump(out,open("probe/out.json","w"),indent=1,default=str)
