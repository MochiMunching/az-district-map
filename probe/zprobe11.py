import requests, json, re
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}
out={}
def get(u,**p):
    p.setdefault("f","json")
    try: return requests.get(u,params=p,headers=H,timeout=40).json()
    except Exception as e: return {"err":str(e)}
def layers(u):
    j=get(u); return [(l["id"],l["name"]) for l in j.get("layers",[])] if "layers" in j else j
out["plannet"]=layers("https://gis.maricopa.gov/arcgis/rest/services/PND/PlanNet/MapServer")
out["tuc_zoning"]=layers("https://gis.tucsonaz.gov/public/rest/services/PublicMaps/Zoning/MapServer")
out["mca_root"]=get("https://gis.mcassessor.maricopa.gov/arcgis/rest/services")
out["mca_parcels"]=layers("https://gis.mcassessor.maricopa.gov/arcgis/rest/services/Parcels/MapServer")
out["maricopa_root"]=[s["name"] for s in get("https://gis.maricopa.gov/arcgis/rest/services").get("services",[])]+get("https://gis.maricopa.gov/arcgis/rest/services").get("folders",[])
out["pima_root"]=get("https://gisdata.pima.gov/arcgis1/rest/services").get("folders")
out["pima_gisopen"]=layers("https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/LandRecords/MapServer")
# parcel at a point (Phoenix Roosevelt + Tucson)
for nm,(lo,la),u in [("mca",(-112.079,33.459),"https://gis.mcassessor.maricopa.gov/arcgis/rest/services/Parcels/MapServer/0"),("pima",(-110.95,32.23),"https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/LandRecords/MapServer/12")]:
    j=get(u+"/query",where="1=1",geometry=f"{lo},{la}",geometryType="esriGeometryPoint",inSR="4326",spatialRel="esriSpatialRelIntersects",outFields="*",returnGeometry="false")
    out["pt_"+nm]=j if "features" not in j else [f["attributes"] for f in j["features"]][:2]
    r=requests.get(u+"/query",params={"where":"1=1","returnCountOnly":"true","f":"json"},headers={**H,"Origin":"https://mochimunching.github.io"},timeout=40)
    out["cors_"+nm]=r.headers.get("Access-Control-Allow-Origin")
# AZ military airport vicinity (ADRE/AZ Dept of Real Estate / AZGeo)
s=get("https://services6.arcgis.com/clPWQMwZfdWn4MQZ/arcgis/rest/services")
out["azgeo_hits"]=[x["name"] for x in s.get("services",[]) if re.search(r"milit|airport|noise|luke|davis|aicuz|parcel",x["name"],re.I)]
for k in ("tempe","gilbert","surprise"):
    pass
json.dump(out,open("probe/zoning_probe11.json","w"),indent=1,default=str)
