import requests, re, json, io
from pypdf import PdfReader
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
for y in (2026,2025,2024,2023,2022):
    for nm in (f"StatutoryReportForCtyCitiesSchoolsFDs_TaxYear{y}.pdf",):
        u="https://www.to.pima.gov/static/files/"+nm
        try:
            r=S.get(u,timeout=120); o={"status":r.status_code,"len":len(r.content)}
            if r.status_code==200 and r.content[:4]==b"%PDF":
                R=PdfReader(io.BytesIO(r.content)); o["pages"]=len(R.pages); o["text"]=[R.pages[i].extract_text()[:4000] for i in (0,1,2,5,8) if i<len(R.pages)]
            out["pima"+str(y)]=o
        except Exception as e: out["pima"+str(y)]=str(e)
try:
    r=S.get("https://www.to.pima.gov/",timeout=60); out["pima_home_links"]=sorted(set(re.findall(r'(?:href|src)="([^"]*(?:Statutory|TaxRate|Tax_Rate|taxrate|Levies|levies)[^"]*)"',r.text)))
except Exception as e: out["pima_home_links"]=str(e)
F="https://services6.arcgis.com/clPWQMwZfdWn4MQZ/ArcGIS/rest/services/Arizona_Fire_Districts_Spatial_Join/FeatureServer"
try:
    j=S.get(F+"?f=json",timeout=60).json(); out["fire_layers"]=[(l["id"],l["name"]) for l in j.get("layers",[])]
    lid=j["layers"][0]["id"]; L=S.get(f"{F}/{lid}?f=json",timeout=60).json(); out["fire_fields"]=[f["name"] for f in L.get("fields",[])]
    q=S.get(f"{F}/{lid}/query",params={"where":"1=1","outFields":"*","returnGeometry":"false","f":"json","resultRecordCount":15},timeout=60).json(); out["fire_sample"]=[f["attributes"] for f in q.get("features",[])]
    q=S.get(f"{F}/{lid}/query",params={"geometry":"-111.70,33.70","geometryType":"esriGeometryPoint","inSR":4326,"spatialRel":"esriSpatialRelIntersects","outFields":"*","returnGeometry":"false","f":"json"},timeout=60); out["fire_pt"]=q.json(); out["fire_cors"]=dict(S.get(f"{F}/{lid}/query?where=1=1&f=json&resultRecordCount=1",headers={"Origin":"https://mochimunching.github.io"},timeout=60).headers)
except Exception as e: out["fire_err"]=str(e)
N="https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_National_Transit_Map_Stops/FeatureServer/0"
try:
    L=S.get(N+"?f=json",timeout=60).json(); out["ntm_fields"]=[f["name"] for f in L.get("fields",[])]
    env={"geometry":"-114.82,31.33,-109.04,37.01","geometryType":"esriGeometryEnvelope","inSR":4326,"spatialRel":"esriSpatialRelIntersects"}
    out["ntm_count"]=S.get(N+"/query",params={**env,"where":"1=1","returnCountOnly":"true","f":"json"},timeout=60).json()
    out["ntm_types"]=S.get(N+"/query",params={**env,"where":"1=1","outFields":"stop_type","groupByFieldsForStatistics":"stop_type","outStatistics":json.dumps([{"statisticType":"count","onStatisticField":"stop_type","outStatisticFieldName":"n"}]),"f":"json"},timeout=60).json()
    out["ntm_sample"]=S.get(N+"/query",params={**env,"where":"stop_type='3'","outFields":"*","returnGeometry":"false","f":"json","resultRecordCount":5},timeout=60).json().get("features")
except Exception as e: out["ntm_err"]=str(e)
try:
    r=S.get("https://api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0?startyear=2017&endyear=2026",timeout=60); out["bls"]=r.text[:1500]
except Exception as e: out["bls"]=str(e)
json.dump(out,open("probe/out.json","w"),indent=1,default=str)
