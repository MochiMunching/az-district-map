import requests, json
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
def info(k,u):
    j=S.get(u+"?f=json",timeout=60).json()
    if "layers" in j and "fields" not in j: out[k]=[(l["id"],l["name"],l.get("geometryType")) for l in j["layers"]]; u=u+"/"+str(j["layers"][0]["id"]); j=S.get(u+"?f=json",timeout=60).json()
    out[k+"_url"]=u; out[k+"_f"]=[f["name"] for f in j.get("fields",[])]
    r=S.get(u+"/query",params={"where":"1=1","outFields":"*","returnGeometry":"false","f":"json","resultRecordCount":3},timeout=60,headers={"Origin":"https://x.github.io"})
    out[k+"_cors"]=r.headers.get("Access-Control-Allow-Origin"); out[k+"_r"]=[{a:b for a,b in f["attributes"].items() if not a.lower().startswith(("shape","globalid","created","last_ed"))} for f in r.json().get("features",[])]
    out[k+"_n"]=S.get(u+"/query",params={"where":"1=1","returnCountOnly":"true","f":"json"},timeout=60).json()
for k,u in {"graham":"https://services.arcgis.com/rr5PkYU3R3HXxyDH/arcgis/rest/services/Voting_WFL1/FeatureServer",
 "greenlee":"https://services3.arcgis.com/RUEfB1MgvBVnXMHq/arcgis/rest/services/VoterPrecinct2282024/FeatureServer",
 "gila":"https://services1.arcgis.com/PEZ16KoOWXoETFQ5/arcgis/rest/services/GilaPrecincts_2022_12/FeatureServer",
 "tucw":"https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/COTWards_HFL/FeatureServer",
 "navp":"https://services.arcgis.com/cghC2lEIpJ2TRrs5/arcgis/rest/services/VotePrecincts/FeatureServer/10"}.items():
    try: info(k,u)
    except Exception as e: out[k]=repr(e)
json.dump(out,open("probe/out.json","w"),indent=1,default=str)
