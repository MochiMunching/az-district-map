import requests, json
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}; O={"Origin":"https://mochimunching.github.io"}
out={}
def get(u,hdr=None,**p):
    p.setdefault("f","json")
    try:
        r=requests.get(u,params=p,headers={**H,**(hdr or {})},timeout=45); return r.json(), r.headers.get("Access-Control-Allow-Origin")
    except Exception as e: return {"err":str(e)[:200]}, None
def svc(u):
    j,_=get(u); return [(l["id"],l["name"],l.get("geometryType")) for l in j.get("layers",[])] if "layers" in j else str(j)[:200]
def pt(u,lo,la):
    m,_=get(u)
    j,c=get(u+"/query",O,where="1=1",geometry=f"{lo},{la}",geometryType="esriGeometryPoint",inSR="4326",spatialRel="esriSpatialRelIntersects",outFields="*",returnGeometry="false")
    return {"name":m.get("name"),"max":m.get("maxRecordCount"),"fmt":m.get("supportedQueryFormats"),"cors":c,"a":[{k:v for k,v in f["attributes"].items() if v not in (None,"",0)} for f in j.get("features",[])][:1] if "features" in j else str(j)[:300]}
S={"yav":("https://services1.arcgis.com/BajuNXbtZNiBKFkx/arcgis/rest/services/Parcels_in_Yavapai_County/FeatureServer",-112.4685,34.5400),
"coc":("https://services1.arcgis.com/Rlvx5g8pKeK13apH/arcgis/rest/services/Coconino_County_Parcels_Open_Data/FeatureServer",-111.6513,35.1982),
"coch":("https://services6.arcgis.com/Yxem0VOcqSy8T6TE/arcgis/rest/services/Cad_Parcel_TaxInfo/FeatureServer",-110.2773,31.5546),
"moh":("https://mcgis.mohave.gov/arcgis/rest/services/PARCELS/MapServer",-114.0530,35.1894),
"yavsub":("https://services1.arcgis.com/BajuNXbtZNiBKFkx/ArcGIS/rest/services/Subdivisions/FeatureServer",-112.4685,34.5400)}
for k,(u,lo,la) in S.items():
    L=svc(u); out[k+"_layers"]=L
    if isinstance(L,list):
        for lid,nm,g in L[:6]:
            if g=="esriGeometryPolygon": out[f"{k}_{lid}"]=pt(f"{u}/{lid}",lo,la)
j,_=get("https://gis.pinal.gov/mapping/rest/services/ParcelFabric"); out["pinal_pf"]=j.get("services")
for s in (j.get("services") or [])[:6]:
    u=f"https://gis.pinal.gov/mapping/rest/services/{s['name']}/{s['type']}"; L=svc(u); out["pinal_"+s["name"]]=L
    if isinstance(L,list):
        for lid,nm,g in L[:10]:
            if g=="esriGeometryPolygon" and "arcel" in nm: out[f"pinal_{s['name']}_{lid}"]=pt(f"{u}/{lid}",-111.7570,32.8795)
# FEMA geojson envelope test
F="https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28/query"
r=requests.get(F,params={"where":"1=1","geometry":"-112.08,33.44,-112.06,33.46","geometryType":"esriGeometryEnvelope","inSR":"4326","outFields":"FLD_ZONE,ZONE_SUBTY,SFHA_TF,STATIC_BFE,DEPTH","returnGeometry":"true","outSR":"4326","maxAllowableOffset":"0.00003","geometryPrecision":"6","f":"geojson"},headers={**H,**O},timeout=60)
out["fema_env"]={"ok":r.ok,"size":len(r.content),"n":len(r.json().get("features",[])) if r.ok else r.text[:200],"zones":list({f["properties"]["FLD_ZONE"] for f in r.json().get("features",[])}) if r.ok else None}
r=requests.get(F,params={"where":"SFHA_TF='T'","geometry":"-112.2,33.3,-111.8,33.7","geometryType":"esriGeometryEnvelope","inSR":"4326","returnCountOnly":"true","f":"json"},headers=H,timeout=60); out["fema_sfha_count"]=r.json()
m,_=get("https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28"); out["fema_max"]=(m.get("maxRecordCount"),m.get("supportedQueryFormats"))
json.dump(out,open("probe/zoning_probe14.json","w"),indent=1,default=str)
