import requests, json, re
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 az-district-map", "Origin": "https://mochimunching.github.io"})
def js(u, **k):
    try:
        r = S.get(u, timeout=40, **k); return r.json() if r.ok else {"_status": r.status_code}
    except Exception as e: return {"_err": str(e)[:200]}
out = {"lists": {}, "layers": {}, "agol": []}
for u in ["https://maps.phoenix.gov/pub/rest/services/Public/AllZoning/MapServer", "https://maps.phoenix.gov/pub/rest/services/Public/GeneralPlan/MapServer", "https://maps.phoenix.gov/pub/rest/services/Public/Planning_Permit/MapServer",
          "https://gis.maricopa.gov/arcgis/rest/services/PND/PlanNet/MapServer", "https://gis.tucsonaz.gov/public/rest/services/PublicMaps/Zoning/MapServer", "https://gis.tucsonaz.gov/public/rest/services/PDSD/pdsdMain_General5/MapServer",
          "https://maps.gilbertaz.gov/arcgis/rest/services/PZCasesPublic/FeatureServer", "https://services1.arcgis.com/JLuzSHjNrLL4Okwb/arcgis/rest/services/General_Plan/FeatureServer",
          "https://services.arcgis.com/rAkRDX3xCHZjZTGW/arcgis/rest/services/General_Plan_Landuse/FeatureServer", "https://services.arcgis.com/cghC2lEIpJ2TRrs5/arcgis/rest/services/FutureLandUse/FeatureServer",
          "https://maps.scottsdaleaz.gov/arcgis/rest/services/OpenData/MapServer", "https://gis.peoriaaz.gov/arcgis/rest/services/CD/Peoria_Zoning/MapServer"]:
    d = js(u + "?f=json"); out["lists"][u] = [(l["id"], l["name"]) for l in d.get("layers", [])] if "layers" in d else d
want = []
for u, ls in out["lists"].items():
    if not isinstance(ls, list): continue
    for i, n in ls:
        if re.search(r"case|rezon|general plan|land use|landuse|future|flum|pending|application", n, re.I) or "General_Plan" in u or "FutureLandUse" in u or "PZCases" in u: want.append(f"{u}/{i}")
want += ["https://services9.arcgis.com/i3qUnF4Y18Qp5Dp2/arcgis/rest/services/Chino_Valley_Zoning_Web/FeatureServer/4"]
for q in ["general plan land use Arizona", "future land use Arizona city", "general plan Mesa Arizona", "general plan Tempe", "general plan Scottsdale", "general plan Chandler", "general plan Glendale Arizona", "general plan Peoria Arizona", "general plan Buckeye", "general plan Goodyear", "general plan Tucson", "Pima County comprehensive plan land use", "Maricopa County comprehensive plan land use", "general plan Flagstaff regional plan", "general plan Yuma", "rezoning cases Arizona", "zoning cases Phoenix", "planning cases Mesa", "zoning cases Scottsdale", "zoning cases Tempe", "development cases Chandler"]:
    d = js("https://www.arcgis.com/sharing/rest/search", params={"f": "json", "num": 40, "q": f'({q}) AND (type:"Feature Service" OR type:"Map Service")'})
    for it in d.get("results", []):
        e = it.get("extent") or [[0, 0], [0, 0]]
        if -115.5 < e[0][0] < -108.5 and 31 < e[0][1] < 37.5: out["agol"].append({"q": q, "title": it.get("title"), "url": it.get("url"), "owner": it.get("owner"), "mod": it.get("modified")})
for u in want[:80]:
    m = js(u + "?f=json"); flds = [(f["name"], f.get("type")) for f in m.get("fields", []) or []]
    cnt = js(u + "/query", params={"where": "1=1", "returnCountOnly": "true", "f": "json"}).get("count")
    smp = js(u + "/query", params={"where": "1=1", "outFields": "*", "returnGeometry": "false", "resultRecordCount": 3, "f": "json"})
    st = {}
    for f, t in flds:
        if t == "esriFieldTypeString" and re.search(r"lu|land|use|desc|cat|class|status|type|plan|desig|gp|flum", f, re.I):
            r = js(u + "/query", params={"where": "1=1", "groupByFieldsForStatistics": f, "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": f, "outStatisticFieldName": "n"}]), "f": "json"})
            if "features" in r: st[f] = sorted([(x["attributes"].get(f), x["attributes"].get("n")) for x in r["features"]], key=lambda v: -(v[1] or 0))[:60]
    e = js(u + "/query", params={"where": "1=1", "returnExtentOnly": "true", "outSR": "4326", "f": "json"}).get("extent")
    out["layers"][u] = {"name": m.get("name"), "geom": m.get("geometryType"), "count": cnt, "fields": flds[:50], "sample": [x.get("attributes") for x in smp.get("features", [])][:2], "stats": st, "ext": e, "oid": m.get("objectIdField")}
    print(u, m.get("name"), cnt, flush=True)
json.dump(out, open("probe/zoning_probe6.json", "w"), indent=1, default=str)
