import requests, json, re
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}; O={"Origin":"https://mochimunching.github.io"}
out={}
def get(u,hdr=None,**p):
    p.setdefault("f","json")
    try:
        r=requests.get(u,params=p,headers={**H,**(hdr or {})},timeout=45); return r.json(), r.headers.get("Access-Control-Allow-Origin")
    except Exception as e: return {"err":str(e)[:200]}, None
def info(u,lo=None,la=None):
    m,_=get(u); r={"name":m.get("name"),"geom":m.get("geometryType"),"fields":[f["name"] for f in m.get("fields") or []][:30],"err":m.get("error"),"oid":m.get("objectIdField")}
    j,c=get(u+"/query",O,where="1=1",outFields="*",returnGeometry="false",resultRecordCount="3"); r["cors"]=c
    r["sample"]=[{k:v for k,v in f["attributes"].items() if v not in (None,"") and not re.match(r"(?i)shape|globalid|created|last_ed",k)} for f in j.get("features",[])]
    cj,_=get(u+"/query",where="1=1",returnCountOnly="true"); r["count"]=cj.get("count")
    if lo is not None:
        pj,_=get(u+"/query",where="1=1",geometry=f"{lo},{la}",geometryType="esriGeometryPoint",inSR="4326",spatialRel="esriSpatialRelIntersects",outFields="*",returnGeometry="false")
        r["pt"]=[{k:v for k,v in f["attributes"].items() if v not in (None,"") and not re.match(r"(?i)shape|globalid",k)} for f in pj.get("features",[])][:1]
    st,_=get(u+"/query",where="1=1",groupByFieldsForStatistics=(r["fields"][2] if len(r["fields"])>2 else "OBJECTID"),outStatistics=json.dumps([{"statisticType":"count","onStatisticField":r["oid"] or "OBJECTID","outStatisticFieldName":"n"}]))
    return r
PS="https://gis.pinal.gov/mapping/rest/services/CompPlan2019/MapServer"
j,_=get(PS); out["pinal_cp_layers"]=[(l["id"],l["name"],l.get("geometryType")) for l in j.get("layers",[])]
for lid,nm,g in out["pinal_cp_layers"]:
    if g=="esriGeometryPolygon": out[f"pinal_cp_{lid}"]=info(f"{PS}/{lid}",-111.60,32.95)
out["moh_gp1"]=info("https://mcgis.mohave.gov/arcgis/rest/services/PZ_GeneralPlan/MapServer/1",-114.30,35.05)
# group LandUse values
j,_=get("https://mcgis.mohave.gov/arcgis/rest/services/PZ_GeneralPlan/MapServer/1/query",where="1=1",groupByFieldsForStatistics="LandUse",outStatistics=json.dumps([{"statisticType":"count","onStatisticField":"OBJECTID","outStatisticFieldName":"n"}]))
out["moh_gp_landuse"]=[(f["attributes"].get("LandUse"),f["attributes"].get("n")) for f in j.get("features",[])]
# Pima / Tucson water providers
for u in ["https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Utilities/MapServer","https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Boundaries/MapServer","https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Environmental/MapServer"]:
    j,_=get(u); out["pima_"+u.split("/")[-2]]=[(l["id"],l["name"]) for l in j.get("layers",[])][:80] or str(j)[:200]
j,_=get("https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData"); out["pima_open"]=[s["name"] for s in j.get("services",[])]
# Phoenix permits at a point
P="https://maps.phoenix.gov/pub/rest/services/Public/Planning_Permit/MapServer/1/query"
j,c=get(P,O,where="PER_ISSUE_DATE >= DATE '2021-01-01'",geometry="-112.0790,33.4590",geometryType="esriGeometryPoint",inSR="4326",spatialRel="esriSpatialRelIntersects",distance="40",units="esriSRUnit_Meter",outFields="PER_NUM,PER_TYPE_DESC,SCOPE_DESC,PER_ISSUE_DATE,PERMIT_STAT,STREET_FULL_NAME",returnGeometry="false")
out["permits_pt"]=[f["attributes"] for f in j.get("features",[])][:6]
json.dump(out,open("probe/zoning_probe16.json","w"),indent=1,default=str)
