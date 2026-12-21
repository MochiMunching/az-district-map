import requests, json
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}; O={"Origin":"https://mochimunching.github.io"}; out={}
for y in (2024,2023):
    r=requests.get(f"https://api.census.gov/data/{y}/acs/acs5",params={"get":"NAME,B19013_001E,B01002_001E,B25077_001E,B25064_001E,B25003_002E,B25003_001E,B17001_002E,B17001_001E","for":"zip code tabulation area:85004,85142"},headers={**H,**O},timeout=60)
    out[f"acs{y}"]=(r.status_code,r.headers.get("Access-Control-Allow-Origin"),r.text[:400])
r=requests.get("https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/nexrad-n0q-900913/6/12/25.png",headers={**H,**O},timeout=60); out["iem"]=(r.status_code,r.headers.get("Content-Type"),len(r.content),r.headers.get("Access-Control-Allow-Origin"))
r=requests.get("https://archive-api.open-meteo.com/v1/archive",params={"latitude":33.45,"longitude":-112.07,"start_date":"1991-01-01","end_date":"2020-12-31","daily":"temperature_2m_max,temperature_2m_min,precipitation_sum","temperature_unit":"fahrenheit","precipitation_unit":"inch","timezone":"America/Phoenix"},headers=O,timeout=90)
out["normals"]=(r.status_code,len(r.content),len(r.json().get("daily",{}).get("time",[])))
r=requests.get("https://api.open-meteo.com/v1/forecast",params={"latitude":33.45,"longitude":-112.07,"daily":"sunrise,sunset,daylight_duration","timezone":"America/Phoenix","forecast_days":1},headers=O,timeout=60); out["sun"]=r.text[:300]
Z="https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/PUMA_TAD_TAZ_UGA_ZCTA/MapServer/7/query"
r=requests.get(Z,params={"where":"1=1","geometry":"-112.2,33.35,-111.9,33.55","geometryType":"esriGeometryEnvelope","inSR":"4326","spatialRel":"esriSpatialRelIntersects","outFields":"ZCTA5,POP100","returnGeometry":"true","outSR":"4326","maxAllowableOffset":"0.0003","geometryPrecision":"5","f":"geojson"},headers=O,timeout=60)
out["zcta env"]=(r.status_code,len(r.content),len(r.json().get("features",[])))
json.dump(out,open("probe/zoning_probe20.json","w"),indent=1,default=str)
