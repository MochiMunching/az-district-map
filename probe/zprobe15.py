import requests, json, re
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}; O={"Origin":"https://mochimunching.github.io"}
out={}
def get(u,hdr=None,**p):
    p.setdefault("f","json")
    try:
        r=requests.get(u,params=p,headers={**H,**(hdr or {})},timeout=45); return r.json(), r.headers.get("Access-Control-Allow-Origin")
    except Exception as e: return {"err":str(e)[:200]}, None
def info(u,lo=None,la=None):
    m,_=get(u); r={"name":m.get("name"),"geom":m.get("geometryType"),"fields":[f["name"] for f in m.get("fields") or []][:30],"err":m.get("error")}
    j,c=get(u+"/query",O,where="1=1",outFields="*",returnGeometry="false",resultRecordCount="3"); r["cors"]=c
    r["sample"]=[{k:v for k,v in f["attributes"].items() if v not in (None,"") and not re.match(r"(?i)shape|globalid|created|last_ed|objectid",k)} for f in j.get("features",[])]
    cj,_=get(u+"/query",where="1=1",returnCountOnly="true"); r["count"]=cj.get("count")
    if lo is not None:
        pj,_=get(u+"/query",where="1=1",geometry=f"{lo},{la}",geometryType="esriGeometryPoint",inSR="4326",spatialRel="esriSpatialRelIntersects",outFields="*",returnGeometry="false")
        r["pt"]=[{k:v for k,v in f["attributes"].items() if v not in (None,"")} for f in pj.get("features",[])][:1]
    return r
def layers(u):
    j,_=get(u); return [(l["id"],l["name"],l.get("geometryType")) for l in j.get("layers",[])] if "layers" in j else str(j)[:200]
PN="https://gis.maricopa.gov/arcgis/rest/services/PND/PlanNet/MapServer/"
for i in (48,49,63,64,65,66): out[f"pn{i}"]=info(PN+str(i),-112.074,33.448)
j,_=get("https://gis.pinal.gov/mapping/rest/services"); out["pinal_all"]=[s["name"]+"/"+s["type"] for s in j.get("services",[])]
PS="https://gis.pinal.gov/mapping/rest/services/"
for s in ["Earth_Fissures","Arizona_Active_Land_Subsidence_Areas","AMA","Zoning","CompPlan2019","Water_Providers","Water_Provider"]:
    for t in ("MapServer","FeatureServer"):
        L=layers(PS+s+"/"+t)
        if isinstance(L,list):
            out["pinal_"+s]=(t,L)
            for lid,nm,g in L[:4]:
                if g: out[f"pinal_{s}_{lid}"]=info(f"{PS}{s}/{t}/{lid}",-111.757,32.8795)
            break
MO="https://mcgis.mohave.gov/arcgis/rest/services/"
for s in ["LHC_Zoning","BHC_Zoning_Parcels","PZ_GeneralPlan"]:
    L=layers(MO+s+"/MapServer"); out["moh_"+s]=L
    if isinstance(L,list):
        for lid,nm,g in L[:6]:
            if g=="esriGeometryPolygon": out[f"moh_{s}_{lid}"]=info(f"{MO}{s}/MapServer/{lid}",-114.33,34.48 if s=="LHC_Zoning" else 35.14)
out["fema_loma"]=info("https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/34")
j,_=get("https://gis.mcassessor.maricopa.gov/arcgis/rest/services/Parcels/MapServer/0"); out["mca_fields"]=[f["name"] for f in j.get("fields",[])]
json.dump(out,open("probe/zoning_probe15.json","w"),indent=1,default=str)
