import requests, json, re
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 az-district-map", "Origin": "https://mochimunching.github.io"})
def js(u, **k):
    try:
        r = S.get(u, timeout=40, **k); return r.json() if r.ok else {"_status": r.status_code}
    except Exception as e: return {"_err": str(e)[:200]}
SV = ["https://services1.arcgis.com/MdyCMZnX1raZ7TS3/arcgis/rest/services/MAG_Land_Use_Viewer/FeatureServer", "https://services6.arcgis.com/clPWQMwZfdWn4MQZ/arcgis/rest/services/GeneralPlan/FeatureServer",
      "https://services.arcgis.com/lQySeXwbBg53XWDi/arcgis/rest/services/General_Plan_2050_(Open_Data_View)/FeatureServer", "https://services1.arcgis.com/sixrqw8b8BHDvWq2/arcgis/rest/services/GeneralPlanLandUse/FeatureServer",
      "https://services5.arcgis.com/89INMfS7IDCndmLF/arcgis/rest/services/GeneralPlan2035/FeatureServer", "https://services1.arcgis.com/t16ZiY9Utsg4bsyA/arcgis/rest/services/Queen_Creek_General_Plan_Land_Use/FeatureServer"]
LY = ["https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/LandRecords/MapServer/5", "https://gis.tucsonaz.gov/arcgis/rest/services/PublicMaps/OpenData_PropertyPlanning/MapServer/18",
      "https://maps.phoenix.gov/pub/rest/services/Public/AllZoning/MapServer/0", "https://maps.phoenix.gov/pub/rest/services/Public/AllZoning/MapServer/1", "https://maps.phoenix.gov/pub/rest/services/Public/Planning_Permit/MapServer/2",
      "https://maps.phoenix.gov/pub/rest/services/Public/Planning_Permit/MapServer/5", "https://gis.tucsonaz.gov/public/rest/services/PublicMaps/Zoning/MapServer/6", "https://gis.tucsonaz.gov/public/rest/services/PublicMaps/Zoning/MapServer?f=json"]
out = {"lists": {}, "layers": {}}
for u in SV:
    d = js(u + "?f=json"); ls = [(l["id"], l["name"]) for l in d.get("layers", [])]; out["lists"][u] = ls or d
    LY += [f"{u}/{i}" for i, n in ls[:12]]
for u in LY:
    if "?f=json" in u: out["lists"][u] = [(l["id"], l["name"]) for l in js(u).get("layers", [])]; continue
    m = js(u + "?f=json"); flds = [(f["name"], f.get("type")) for f in m.get("fields", []) or []]
    cnt = js(u + "/query", params={"where": "1=1", "returnCountOnly": "true", "f": "json"}).get("count")
    smp = js(u + "/query", params={"where": "1=1", "outFields": "*", "returnGeometry": "false", "resultRecordCount": 2, "f": "json"})
    st = {}
    for f, t in flds:
        if t == "esriFieldTypeString" and not re.search(r"globalid|shape|url|link|comment|applicant|contact|phone|email|addr", f, re.I):
            r = js(u + "/query", params={"where": "1=1", "groupByFieldsForStatistics": f, "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": f, "outStatisticFieldName": "n"}]), "f": "json"})
            if "features" in r and len(r["features"]) < 400: st[f] = sorted([(x["attributes"].get(f), x["attributes"].get("n")) for x in r["features"]], key=lambda v: -(v[1] or 0))[:50]
    e = js(u + "/query", params={"where": "1=1", "returnExtentOnly": "true", "outSR": "4326", "f": "json"}).get("extent")
    out["layers"][u] = {"name": m.get("name"), "geom": m.get("geometryType"), "count": cnt, "fields": flds[:50], "sample": [x.get("attributes") for x in smp.get("features", [])][:2], "stats": st, "ext": e, "oid": m.get("objectIdField"), "max": m.get("maxRecordCount"), "desc": (m.get("description") or "")[:300]}
    print(u, m.get("name"), cnt, flush=True)
json.dump(out, open("probe/zoning_probe7.json", "w"), indent=1, default=str)
