import requests, json
H={"User-Agent":"az-district-map probe (github.com/MochiMunching)"}; O={"Origin":"https://mochimunching.github.io"}; out={}
for m in ("m05m","m25m","m50m"):
    r=requests.get(f"https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/nexrad-n0q-900913-{m}/6/12/25.png",headers={**H,**O},timeout=60); out[m]=(r.status_code,r.headers.get("Content-Type"),len(r.content))
r=requests.get("https://api.weather.gov/alerts/active",params={"area":"AZ"},headers={**H,"Accept":"application/geo+json",**O},timeout=60); j=r.json()
out["nws"]=(r.status_code,r.headers.get("Access-Control-Allow-Origin"),len(j.get("features",[])),[(f["properties"]["event"],bool(f.get("geometry")),f["properties"].get("affectedZones",[])[:2]) for f in j.get("features",[])][:8])
r=requests.get("https://api.weather.gov/zones/forecast/AZZ537",headers={**H,"Accept":"application/geo+json",**O},timeout=60); out["zone"]=(r.status_code,r.headers.get("Access-Control-Allow-Origin"),(r.json().get("geometry") or {}).get("type"),len(r.content))
r=requests.get("https://www.cpc.ncep.noaa.gov/products/predictions/long_range/seasonal.php?lead=1",headers=H,timeout=60); out["cpc"]=(r.status_code,"Seasonal" in r.text or "seasonal" in r.text)
json.dump(out,open("probe/zoning_probe21.json","w"),indent=1,default=str)
