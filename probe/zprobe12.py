import requests, json
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}
PN="https://gis.maricopa.gov/arcgis/rest/services/PND/PlanNet/MapServer/"
TZ="https://gis.tucsonaz.gov/public/rest/services/PublicMaps/Zoning/MapServer/"
L={**{f"pn{i}":PN+str(i) for i in (26,27,73,74,75,76,77,78,79,80)},**{f"tz{i}":TZ+str(i) for i in (0,4,12,14)},
"tempe_ca":"https://services.arcgis.com/lQySeXwbBg53XWDi/arcgis/rest/services/CharacterAreaBoundary/FeatureServer/0",
"gilbert_ca":"https://services1.arcgis.com/JLuzSHjNrLL4Okwb/arcgis/rest/services/Character_Areas/FeatureServer/0",
"surprise_ca":"https://services.arcgis.com/rAkRDX3xCHZjZTGW/arcgis/rest/services/GP2035_Character_Areas/FeatureServer/0",
"pima_dm":"https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/LandRecords/MapServer/6"}
out={}
for k,u in L.items():
    r={}
    try:
        m=requests.get(u,params={"f":"json"},headers=H,timeout=40).json()
        r["name"]=m.get("name"); r["fields"]=[f["name"] for f in m.get("fields",[])]; r["geom"]=m.get("geometryType")
        g=requests.get(u+"/query",params={"where":"1=1","outFields":"*","returnGeometry":"false","resultRecordCount":"4","f":"json"},headers=H,timeout=40).json()
        r["sample"]=[{a:b for a,b in f["attributes"].items() if b not in (None,"") and not str(a).lower().startswith(("shape","globalid","created","last_ed"))} for f in g.get("features",[])]
        r["count"]=requests.get(u+"/query",params={"where":"1=1","returnCountOnly":"true","f":"json"},headers=H,timeout=40).json().get("count")
        gj=requests.get(u+"/query",params={"where":"1=1","outFields":"*","returnGeometry":"true","outSR":"4326","resultRecordCount":"1","maxAllowableOffset":"0.0001","f":"geojson"},headers=H,timeout=60)
        r["gj"]=gj.ok and '"FeatureCollection"' in gj.text; r["gjsize"]=len(gj.content)
        r["cors"]=requests.get(u+"/query",params={"where":"1=1","returnCountOnly":"true","f":"json"},headers={**H,"Origin":"https://mochimunching.github.io"},timeout=40).headers.get("Access-Control-Allow-Origin")
    except Exception as ex: r["err"]=str(ex)
    out[k]=r; print(k,r.get("name"),r.get("count"),r.get("gj"),r.get("cors"),str(r.get("sample"))[:300],flush=True)
json.dump(out,open("probe/zoning_probe12.json","w"),indent=1,default=str)
