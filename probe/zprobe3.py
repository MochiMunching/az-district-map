import requests, json, re
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 az-district-map zoning probe"
def js(u, **k):
    try:
        r = S.get(u, timeout=40, **k); return r.json() if r.ok else {"_status": r.status_code}
    except Exception as e: return {"_err": str(e)[:200]}
out = {"svc": {}, "links": {}, "agol": []}
for u in ["https://geo.azmag.gov/arcgis/rest/services/Hosted?f=json", "https://geo.azmag.gov/arcgis/rest/services?f=json", "https://gis.yavapaiaz.gov/ArcGIS/rest/services/Zoning/MapServer?f=json",
          "https://services1.arcgis.com/BajuNXbtZNiBKFkx/arcgis/rest/services/IncorporatedZoning/FeatureServer?f=json", "https://services1.arcgis.com/MdyCMZnX1raZ7TS3/arcgis/rest/services/Wickenburg_Zoning_Codes/FeatureServer?f=json",
          "https://services1.arcgis.com/MdyCMZnX1raZ7TS3/arcgis/rest/services/Guadalupe_Zoning/FeatureServer?f=json", "https://services6.arcgis.com/clPWQMwZfdWn4MQZ/arcgis/rest/services/TOC_Zoning/FeatureServer?f=json",
          "https://services5.arcgis.com/gJAeEJVykiKW6D8d/arcgis/rest/services/Tolleson_Zoning_WFL1/FeatureServer?f=json", "https://gis.chandleraz.gov/arcgis/rest/services?f=json", "https://maps.chandleraz.gov/arcgis/rest/services?f=json",
          "https://gis.chandleraz.gov/server/rest/services?f=json", "https://mapserver.chandleraz.gov/arcgis/rest/services?f=json", "https://gis.lhcaz.gov/arcgis/rest/services?f=json", "https://gis.bullheadcity.com/arcgis/rest/services?f=json"]:
    d = js(u); out["svc"][u] = {k: d.get(k) for k in ("services", "folders", "layers", "_status", "_err")}
    for l in (d.get("layers") or [])[:30]:
        base = u.split("?")[0]; lu = f"{base}/{l['id']}"; m = js(lu + "?f=json")
        flds = [f["name"] for f in m.get("fields", []) or []]
        zf = [f for f in flds if re.search(r"zon|code|desc|juris|city|town|label", f, re.I)][:6]
        st = {}
        for f in zf[:4]:
            r = js(lu + "/query", params={"where": "1=1", "groupByFieldsForStatistics": f, "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": f, "outStatisticFieldName": "n"}]), "f": "json"})
            st[f] = sorted([(x["attributes"].get(f), x["attributes"].get("n")) for x in r.get("features", [])], key=lambda v: -(v[1] or 0))[:120]
        e = js(lu + "/query", params={"where": "1=1", "returnExtentOnly": "true", "outSR": "4326", "f": "json"}).get("extent")
        out["svc"][lu] = {"name": l.get("name"), "fields": flds[:40], "stats": st, "ext": e, "doms": {f["name"]: f["domain"].get("codedValues") for f in m.get("fields", []) or [] if f.get("domain") and f["domain"].get("codedValues")}}
for q in ["Chandler zoning", "City of Chandler zoning districts", "Lake Havasu City zoning", "Bullhead City zoning", "Apache Junction zoning", "Maricopa AZ zoning districts", "El Mirage zoning", "Sedona zoning", "Goodyear zoning districts", "Pinal County zoning districts"]:
    d = js("https://www.arcgis.com/sharing/rest/search", params={"f": "json", "num": 60, "q": f'({q}) AND (type:"Feature Service" OR type:"Map Service")'})
    for it in d.get("results", []): out["agol"].append({"q": q, "title": it.get("title"), "url": it.get("url"), "owner": it.get("owner"), "extent": it.get("extent")})
for u in json.load(open("probe/links.json")):
    try:
        r = S.get(u, timeout=30, allow_redirects=True); out["links"][u] = [r.status_code, r.url]
    except Exception as e: out["links"][u] = [None, str(e)[:100]]
json.dump(out, open("probe/zoning_probe3.json", "w"), indent=1, default=str)
