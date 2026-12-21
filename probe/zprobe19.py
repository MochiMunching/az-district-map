import requests, json
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}; O={"Origin":"https://mochimunching.github.io"}; out={}
B="https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/PUMA_TAD_TAZ_UGA_ZCTA/MapServer"
j=requests.get(B,params={"f":"json"},headers=H,timeout=60).json(); out["layers"]=[(l["id"],l["name"]) for l in j.get("layers",[])]
for lid,nm in out["layers"]:
    if "ZIP" in nm or "ZCTA" in nm:
        m=requests.get(f"{B}/{lid}",params={"f":"json"},headers=H,timeout=60).json()
        r=requests.get(f"{B}/{lid}/query",params={"where":"ZCTA5='85004'","outFields":"*","returnGeometry":"true","outSR":"4326","f":"geojson"},headers={**H,**O},timeout=60)
        try: fc=r.json(); out[f"l{lid}"]={"name":nm,"fields":[f["name"] for f in m.get("fields",[])],"cors":r.headers.get("Access-Control-Allow-Origin"),"n":len(fc.get("features",[])),"props":fc["features"][0]["properties"] if fc.get("features") else r.text[:200]}
        except Exception as e: out[f"l{lid}"]={"name":nm,"err":str(e),"txt":r.text[:200]}
json.dump(out,open("probe/zoning_probe19.json","w"),indent=1,default=str)
