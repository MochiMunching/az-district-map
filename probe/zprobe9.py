import requests, json, re
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}
out={"layers":{},"search":{},"permit":{}}
def get(u,**p):
    p.setdefault("f","json")
    try: return requests.get(u,params=p,headers=H,timeout=40).json()
    except Exception as e: return {"err":str(e)}
KW=re.compile(r"histor|overlay|preserv|landmark|infill|hillside|airport|noise|redevelop|opportunity|special.?plan|specific.?plan|downtown|character",re.I)
# 1. sibling layers of each city's zoning service
roots={"mesa":"https://services2.arcgis.com/1gVyYKfYgW5Nxb1V/arcgis/rest/services","tempe":"https://services.arcgis.com/lQySeXwbBg53XWDi/arcgis/rest/services","scottsdale":"https://maps.scottsdaleaz.gov/arcgis/rest/services/OpenData/MapServer","glendale":"https://services1.arcgis.com/9fVTQQSiODPjLUTa/arcgis/rest/services","peoria":"https://gis.peoriaaz.gov/arcgis/rest/services/CD/Peoria_Zoning/MapServer","gilbert":"https://services1.arcgis.com/JLuzSHjNrLL4Okwb/arcgis/rest/services","flagstaff":"https://services6.arcgis.com/CNNo1rxoi1NqCYkY/arcgis/rest/services","yuma":"https://services1.arcgis.com/tzW2OKwR84ufoH3y/arcgis/rest/services","prescott":"https://services1.arcgis.com/BajuNXbtZNiBKFkx/arcgis/rest/services","casagrande":"https://gis.casagrandeaz.gov/arcgis/rest/services","buckeye":"https://services1.arcgis.com/sixrqw8b8BHDvWq2/arcgis/rest/services","surprise":"https://services.arcgis.com/rAkRDX3xCHZjZTGW/arcgis/rest/services","avondale":"https://services1.arcgis.com/bjrqSw6mT69D2CVA/arcgis/rest/services"}
for k,r in roots.items():
    j=get(r); hits=[]
    if "layers" in j: hits=[(r+"/"+str(l["id"]),l["name"]) for l in j["layers"]+j.get("tables",[]) if KW.search(l["name"])]
    for s in j.get("services",[]):
        if KW.search(s["name"]): hits.append((f'{r}/{s["name"]}/{s["type"]}',s["name"]))
    for f in j.get("folders",[]):
        if re.search(r"plan|zon|histor|commun|develop|open",f,re.I):
            jj=get(r+"/"+f)
            for s in jj.get("services",[]):
                u=f'{r}/{s["name"]}/{s["type"]}'
                if KW.search(s["name"]): hits.append((u,s["name"]))
    out["layers"][k]={"n":len(j.get("services",j.get("layers",[]))),"err":j.get("err") or j.get("error"),"hits":hits[:30]}
    print(k,out["layers"][k]["n"],hits[:12],flush=True)
# 2. expand hits: layer lists of matched services
for k,v in out["layers"].items():
    ex=[]
    for u,n in v["hits"][:10]:
        if re.search(r"(Feature|Map)Server$",u):
            j=get(u); ex+= [(u+"/"+str(l["id"]),l["name"],l.get("geometryType")) for l in j.get("layers",[])][:12]
        else:
            j=get(u); ex.append((u,j.get("name"),j.get("geometryType"),(j.get("extent") or {}).get("xmin")))
    v["expand"]=ex
# 3. Phoenix permits date counts
P="https://maps.phoenix.gov/pub/rest/services/Public/Planning_Permit/MapServer/1/query"
out["permit"]["count_month"]=get(P,where="PER_ISSUE_DATE >= DATE '2026-11-01' AND PER_ISSUE_DATE < DATE '2026-12-01'",returnCountOnly="true")
out["permit"]["count_new"]=get(P,where="PER_ISSUE_DATE >= DATE '2026-11-01' AND PER_ISSUE_DATE < DATE '2026-12-01' AND (SCOPE_DESC LIKE '%NEW%' OR PER_TYPE_DESC LIKE '%NEW%')",returnCountOnly="true")
out["permit"]["extract"]=get(P,where="PER_ISSUE_DATE >= DATE '2025-12-01'",groupByFieldsForStatistics="EXTRACT(MONTH FROM PER_ISSUE_DATE)",outStatistics=json.dumps([{"statisticType":"count","onStatisticField":"OBJECTID","outStatisticFieldName":"n"}]))
out["permit"]["scope_stats"]=get(P,where="PER_ISSUE_DATE >= DATE '2025-12-01'",groupByFieldsForStatistics="SCOPE_DESC",outStatistics=json.dumps([{"statisticType":"count","onStatisticField":"OBJECTID","outStatisticFieldName":"n"}]),orderByFields="n DESC")
sf=out["permit"]["scope_stats"].get("features",[])
out["permit"]["scope_stats"]=[(f["attributes"].get("SCOPE_DESC"),f["attributes"].get("n")) for f in sf][:80]
out["permit"]["env"]=get(P,where="PER_ISSUE_DATE >= DATE '2025-12-01'",geometry="-112.09,33.43,-112.05,33.47",geometryType="esriGeometryEnvelope",inSR="4326",returnCountOnly="true")
# 4. Phoenix historic search
out["hist"]=get("https://maps.phoenix.gov/pub/rest/services/Public/AllZoning/MapServer/7/query",where="UPPER(NAME) LIKE '%ROOSEVELT%' OR UPPER(NAME2) LIKE '%ROOSEVELT%' OR UPPER(NAME3) LIKE '%ROOSEVELT%'",outFields="NAME,NAME2,NAME3,TYPE,STATUS,ADDRESS",returnGeometry="false",resultRecordCount="5")
# 5. Phoenix council districts
out["council"]=get("https://maps.phoenix.gov/pub/rest/services/Public/Council_Districts/MapServer")
json.dump(out,open("probe/zoning_probe9.json","w"),indent=1)
