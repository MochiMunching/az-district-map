import requests, json, re
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 az-district-map", "Origin": "https://mochimunching.github.io"})
def js(u, **k):
    try:
        r = S.get(u, timeout=40, **k); return r.json() if r.ok else {"_status": r.status_code}
    except Exception as e: return {"_err": str(e)[:200]}
out = {"layers": {}, "area": {}, "lists": {}}
for u in ["https://gis.tucsonaz.gov/public/rest/services/PublicMaps/Zoning/MapServer", "https://gis.tucsonaz.gov/public/rest/services/PDSD/pdsdMain_General5/MapServer", "https://maps.phoenix.gov/pub/rest/services/Public/Planning_Permit/MapServer"]:
    out["lists"][u] = [(l["id"], l["name"]) for l in js(u + "?f=json").get("layers", [])]
LY = ["https://maps.phoenix.gov/pub/rest/services/Public/AllZoning/MapServer/4", "https://maps.phoenix.gov/pub/rest/services/Public/Planning_Permit/MapServer/8", "https://maps.phoenix.gov/pub/rest/services/Public/Planning_Permit/MapServer/1",
      "https://maps.phoenix.gov/pub/rest/services/Public/AllZoning/MapServer/6", "https://maps.phoenix.gov/pub/rest/services/Public/AllZoning/MapServer/7", "https://gis.maricopa.gov/arcgis/rest/services/PND/PlanNet/MapServer/7",
      "https://gis.tucsonaz.gov/public/rest/services/PDSD/pdsdMain_General5/MapServer/6", "https://gis.tucsonaz.gov/public/rest/services/PublicMaps/Zoning/MapServer/22", "https://gis.tucsonaz.gov/public/rest/services/PublicMaps/Zoning/MapServer/46"]
for u in LY:
    m = js(u + "?f=json"); flds = [(f["name"], f.get("type")) for f in m.get("fields", []) or []]
    cnt = js(u + "/query", params={"where": "1=1", "returnCountOnly": "true", "f": "json"}).get("count")
    smp = js(u + "/query", params={"where": "1=1", "outFields": "*", "returnGeometry": "false", "resultRecordCount": 2, "orderByFields": flds[0][0] + " DESC" if flds else "", "f": "json"})
    st = {}
    for f, t in flds:
        if t == "esriFieldTypeString" and not re.search(r"globalid|shape|url|addr|owner|name$|phone", f, re.I):
            r = js(u + "/query", params={"where": "1=1", "groupByFieldsForStatistics": f, "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": f, "outStatisticFieldName": "n"}]), "f": "json"})
            if "features" in r and len(r["features"]) < 300: st[f] = sorted([(x["attributes"].get(f), x["attributes"].get("n")) for x in r["features"]], key=lambda v: -(v[1] or 0))[:40]
    dates = {f: js(u + "/query", params={"where": "1=1", "outStatistics": json.dumps([{"statisticType": "max", "onStatisticField": f, "outStatisticFieldName": "mx"}, {"statisticType": "min", "onStatisticField": f, "outStatisticFieldName": "mn"}]), "f": "json"}).get("features") for f, t in flds if t == "esriFieldTypeDate"}
    e = js(u + "/query", params={"where": "1=1", "returnExtentOnly": "true", "outSR": "4326", "f": "json"}).get("extent")
    out["layers"][u] = {"name": m.get("name"), "geom": m.get("geometryType"), "count": cnt, "fields": flds[:50], "sample": [x.get("attributes") for x in smp.get("features", [])][:2], "stats": st, "dates": dates, "ext": e, "max": m.get("maxRecordCount")}
    print(u, m.get("name"), cnt, flush=True)
Z = json.load(open("probe/zoning.json"))
for s in Z["services"]:
    m = js(s["url"] + "?f=json"); af = [f["name"] for f in m.get("fields", []) or [] if re.search(r"area", f["name"], re.I) and f.get("type") == "esriFieldTypeDouble"]
    res = {"fields": af}
    for f in af[:3]:
        r = js(s["url"] + "/query", params={"where": s.get("where", "1=1"), "groupByFieldsForStatistics": s.get("code") or s.get("desc"), "outStatistics": json.dumps([{"statisticType": "sum", "onStatisticField": f, "outStatisticFieldName": "a"}]), "f": "json"})
        res[f] = sorted([(x["attributes"].get(s.get("code") or s.get("desc")), x["attributes"].get("a")) for x in r.get("features", [])], key=lambda v: -(v[1] or 0))[:6] if "features" in r else r
    res["sr"] = (m.get("extent") or {}).get("spatialReference")
    out["area"][s["id"]] = res; print(s["id"], af, flush=True)
json.dump(out, open("probe/zoning_probe8.json", "w"), indent=1, default=str)
