import requests, re, json
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
L={"mc_sup":"https://services.arcgis.com/ykpntM6e3tHvzKRJ/arcgis/rest/services/Maricopa_County_Supervisor_Districts_(2024-)/FeatureServer/0",
   "mc_cc":"https://services.arcgis.com/ykpntM6e3tHvzKRJ/arcgis/rest/services/Maricopa_County_City_Council_Districts/FeatureServer/0",
   "tuc_wards":"https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Boundaries2/MapServer/3",
   "mohave":"https://mcgis.mohave.gov/arcgis/rest/services/BOUNDARIES/MapServer/0",
   "navajo":"https://services.arcgis.com/cghC2lEIpJ2TRrs5/arcgis/rest/services/ElectionDistricts/FeatureServer/0",
   "pinal_ua":"https://services1.arcgis.com/Ezk9fcjSUkeadg6u/arcgis/rest/services/SupervisorDistricts/FeatureServer/0"}
for k,u in L.items():
    try:
        j=S.get(u+"?f=json",timeout=60).json(); out[k+"_fields"]=[f["name"] for f in j.get("fields",[])]; out[k+"_name"]=j.get("name")
        q=S.get(u+"/query",params={"where":"1=1","outFields":"*","returnGeometry":"false","f":"json","resultRecordCount":60},timeout=60).json()
        out[k+"_rows"]=[f["attributes"] for f in q.get("features",[])][:60]
    except Exception as e: out[k]=str(e)
for u in ("https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Boundaries2/MapServer?f=json","https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Boundaries/MapServer?f=json"):
    try: out[u]=[(l["id"],l["name"]) for l in S.get(u,timeout=60).json().get("layers",[])]
    except Exception as e: out[u]=str(e)
for u in ("https://www.suntran.com/","https://www.suntran.com/developers/","https://www.suntran.com/gtfs/"):
    try: r=S.get(u,timeout=60); out[u]=[r.status_code]+sorted(set(re.findall(r'href="([^"]+\.zip)"',r.text)))
    except Exception as e: out[u]=str(e)
r=S.get("https://www.arcgis.com/sharing/rest/search",params={"q":'"County Supervisor" OR "Board of Supervisors" Arizona type:"Feature Service"',"f":"json","num":40},timeout=60).json()
out["search"]=[(i["title"],i["owner"],i.get("url")) for i in r.get("results",[])]
json.dump(out,open("probe/out.json","w"),indent=1,default=str)
