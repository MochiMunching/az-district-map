import requests, json
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}; O={"Origin":"https://mochimunching.github.io"}; out={}
U="https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Interagency_Perimeters_Current/FeatureServer/0"
m=requests.get(U,params={"f":"json"},headers=H,timeout=40).json(); out["fields"]=[f["name"] for f in m.get("fields",[])][:80]
for w in ["attr_POOState='US-AZ'","poly_IncidentName IS NOT NULL"]:
    r=requests.get(U+"/query",params={"where":w,"returnCountOnly":"true","f":"json"},headers={**H,**O},timeout=40); out["count "+w]=(r.json(),r.headers.get("Access-Control-Allow-Origin"))
r=requests.get(U+"/query",params={"where":"1=1","outFields":"poly_IncidentName,attr_IncidentName,poly_GISAcres,attr_PercentContained,attr_POOState,poly_DateCurrent","returnGeometry":"false","resultRecordCount":"3","f":"json"},headers=H,timeout=40); out["sample"]=r.json().get("features",[])[:3] or r.text[:300]
# Open-Meteo archive
r=requests.get("https://archive-api.open-meteo.com/v1/archive",params={"latitude":33.45,"longitude":-112.07,"start_date":"2016-06-15","end_date":"2026-12-15","daily":"precipitation_sum","precipitation_unit":"inch","timezone":"America/Phoenix"},headers=O,timeout=60)
j=r.json(); out["archive"]=(r.status_code,r.headers.get("Access-Control-Allow-Origin"),len(j.get("daily",{}).get("time",[])),j.get("daily",{}).get("time",[None])[-1])
json.dump(out,open("probe/zoning_probe18.json","w"),indent=1,default=str)
