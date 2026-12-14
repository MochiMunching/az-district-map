import requests, json
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
def info(k,u,pt):
    try:
        j=S.get(u+"?f=json",timeout=60).json()
        if "layers" in j and "fields" not in j: out[k]=[(l["id"],l["name"]) for l in j["layers"]]; u=u+"/"+str(j["layers"][0]["id"]); j=S.get(u+"?f=json",timeout=60).json()
        out[k+"_url"]=u; out[k+"_f"]=[f["name"] for f in j.get("fields",[])]
        p={"where":"1=1","outFields":"*","returnGeometry":"false","f":"json","geometry":f"{pt[1]},{pt[0]}","geometryType":"esriGeometryPoint","inSR":4326,"spatialRel":"esriSpatialRelIntersects"}
        r=S.get(u+"/query",params=p,timeout=60,headers={"Origin":"https://mochimunching.github.io"})
        out[k+"_cors"]=r.headers.get("Access-Control-Allow-Origin")
        out[k+"_r"]=[{a:b for a,b in f["attributes"].items() if not a.lower().startswith(("shape","globalid","created","last_ed"))} for f in r.json().get("features",[])]
    except Exception as e: out[k]=repr(e)[:200]
info("coco","https://services1.arcgis.com/Rlvx5g8pKeK13apH/arcgis/rest/services/Voting_Precincts/FeatureServer",(35.1983,-111.6513))
info("nav","https://services.arcgis.com/cghC2lEIpJ2TRrs5/arcgis/rest/services/VotePrecincts/FeatureServer",(34.254,-110.03))
info("moh","https://services7.arcgis.com/lmLFfg1NId9XINIK/arcgis/rest/services/Voting_Precincts_2023/FeatureServer",(35.19,-114.05))
info("pima2","https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/VoterPre_HFL/FeatureServer/5",(32.05,-111.0))
json.dump(out,open("probe/out.json","w"),indent=1,default=str)
