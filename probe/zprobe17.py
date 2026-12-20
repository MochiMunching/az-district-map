import requests, json, re
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}; O={"Origin":"https://mochimunching.github.io"}
out={}
B="https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/"
for k,u,pt in [("b0",B+"Boundaries/MapServer/0",(-110.94,32.12)),("b1",B+"Boundaries/MapServer/1",(-110.94,32.12)),("b2",B+"Boundaries/MapServer/2",(-110.94,32.12)),("e0",B+"Environmental/MapServer/0",(-111.05,32.30)),("e5",B+"Environmental/MapServer/5",(-111.10,32.40))]:
    m=requests.get(u,params={"f":"json"},headers=H,timeout=40).json()
    j=requests.get(u+"/query",params={"where":"1=1","outFields":"*","returnGeometry":"false","resultRecordCount":"3","f":"json"},headers={**H,**O},timeout=40)
    g=requests.get(u+"/query",params={"where":"1=1","geometry":f"{pt[0]},{pt[1]}","geometryType":"esriGeometryPoint","inSR":"4326","spatialRel":"esriSpatialRelIntersects","outFields":"*","returnGeometry":"false","f":"json"},headers=H,timeout=40).json()
    c=requests.get(u+"/query",params={"where":"1=1","returnCountOnly":"true","f":"json"},headers=H,timeout=40).json()
    out[k]={"name":m.get("name"),"fields":[f["name"] for f in m.get("fields") or []],"cors":j.headers.get("Access-Control-Allow-Origin"),"count":c.get("count"),
      "sample":[{a:b for a,b in f["attributes"].items() if b not in (None,"") and not re.match(r"(?i)shape|globalid",a)} for f in j.json().get("features",[])],"pt":[{a:b for a,b in f["attributes"].items() if b not in (None,"") and not re.match(r"(?i)shape|globalid",a)} for f in g.get("features",[])][:2]}
json.dump(out,open("probe/zoning_probe17.json","w"),indent=1,default=str)
