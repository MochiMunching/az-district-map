import requests, json, re
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}
O={"Origin":"https://mochimunching.github.io"}
out={}
def get(u,hdr=None,**p):
    p.setdefault("f","json")
    try:
        r=requests.get(u,params=p,headers={**H,**(hdr or {})},timeout=45); return r.json(), r.headers.get("Access-Control-Allow-Origin")
    except Exception as e: return {"err":str(e)[:200]}, None
def layers(u):
    j,_=get(u); return [(l["id"],l["name"]) for l in j.get("layers",[])] if "layers" in j else str(j)[:300]
def pt(u,lo,la,flds="*"):
    j,c=get(u+"/query",O,where="1=1",geometry=f"{lo},{la}",geometryType="esriGeometryPoint",inSR="4326",spatialRel="esriSpatialRelIntersects",outFields=flds,returnGeometry="false")
    return {"cors":c,"a":[{k:v for k,v in f["attributes"].items() if v not in (None,"")} for f in j.get("features",[])][:2] if "features" in j else str(j)[:300]}
FE="https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer"
out["fema_layers"]=layers(FE)
out["fema_pt"]=pt(FE+"/28",-112.0300,33.5200)   # near a wash? any
out["fema_pt2"]=pt(FE+"/28",-111.9600,33.4300)
out["mca_flood"]=layers("https://gis.mcassessor.maricopa.gov/arcgis/rest/services/Flood/MapServer")
out["mca_flood_pt"]=pt("https://gis.mcassessor.maricopa.gov/arcgis/rest/services/Flood/MapServer/0",-112.03,33.52)
out["fcd"]=layers("https://gis.maricopa.gov/arcgis/rest/services/FCD/FloodplainsFEMA/MapServer") 
j,_=get("https://gis.maricopa.gov/arcgis/rest/services"); out["mc_folders"]=j.get("folders")
for f in ["WRRM","PND","Reference","IndividualService"]:
    j,_=get(f"https://gis.maricopa.gov/arcgis/rest/services/{f}"); out["mc_"+f]=[s["name"] for s in j.get("services",[])]
# parcels in other counties
cands={"pinal":["https://gis.pinal.gov/mapping/rest/services","https://rogue.casagrandeaz.gov/arcgis/rest/services"],
 "yavapai":["https://gis.yavapaiaz.gov/arcgis/rest/services","https://gis.yavapai.us/arcgis/rest/services"],
 "coconino":["https://gis.coconino.az.gov/arcgis/rest/services","https://webmaps.coconino.az.gov/arcgis/rest/services"],
 "mohave":["https://gis.mohave.gov/arcgis/rest/services","https://mcgis.mohave.gov/arcgis/rest/services"],
 "yuma":["https://gis.yumacountyaz.gov/arcgis/rest/services"],
 "cochise":["https://gis.cochise.az.gov/arcgis/rest/services"]}
for k,us in cands.items():
    for u in us:
        j,_=get(u); 
        out["root_"+k+"_"+u.split("/")[2]]={"folders":j.get("folders"),"services":[s["name"] for s in j.get("services",[])][:60],"err":j.get("err")}
# AZGeo hosted services with parcels
j,_=get("https://services6.arcgis.com/clPWQMwZfdWn4MQZ/arcgis/rest/services")
out["azgeo_parcel"]=[s["name"] for s in j.get("services",[]) if re.search("parcel",s["name"],re.I)]
# arcgis online search for county parcel services
for q in ["Pinal County parcels","Yavapai County parcels","Coconino County parcels","Mohave County parcels","Yuma County parcels","Cochise County parcels"]:
    j,_=get("https://www.arcgis.com/sharing/rest/search",q=f'title:"{q.split()[0]}" parcels type:"Feature Service"',num="8")
    out["ago_"+q]=[(r.get("title"),r.get("owner"),r.get("url")) for r in j.get("results",[])]
TZ="https://gis.tucsonaz.gov/public/rest/services/PublicMaps/Zoning/MapServer/0"
out["tz0_pt"]=pt(TZ,-110.87,32.19)
out["pima_sub"]=pt("https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/LandRecords/MapServer/15",-110.95,32.25)
out["mca_parcel_outline"]=layers("https://gis.mcassessor.maricopa.gov/arcgis/rest/services/ParcelOutline/MapServer")
j,_=get("https://gis.mcassessor.maricopa.gov/arcgis/rest/services/Parcels/MapServer/0"); out["mca_maxrec"]=(j.get("maxRecordCount"),j.get("supportedQueryFormats"))
json.dump(out,open("probe/zoning_probe13.json","w"),indent=1,default=str)
