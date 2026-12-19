import requests, json, concurrent.futures as cf
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 az-district-map zoning probe"
def js(u, **k):
    try:
        r = S.get(u, timeout=40, **k); return r.json() if r.ok else {"_status": r.status_code}
    except Exception as e: return {"_err": str(e)[:200]}
C = json.load(open("probe/cands2.json"))
def info(u):
  try:
    return info2(u)
  except Exception as e:
    return u, {"_err": str(e)[:300]}
def info2(u):
    m = js(u + "?f=json")
    fl = [(f["name"], f.get("type"), f.get("alias"), bool(f.get("domain"))) for f in m.get("fields", []) or []]
    doms = {f["name"]: f["domain"].get("codedValues") for f in m.get("fields", []) or [] if f.get("domain") and f["domain"].get("codedValues")}
    ext = js(u + "/query", params={"where": "1=1", "returnExtentOnly": "true", "outSR": "4326", "f": "json"})
    out = {"name": m.get("name"), "fields": fl, "domains": doms, "ext": ext.get("extent"), "count": ext.get("count"), "maxRec": m.get("maxRecordCount"),
           "fmts": m.get("supportedQueryFormats"), "caps": m.get("capabilities"), "copyright": m.get("copyrightText"), "desc": (m.get("description") or "")[:400]}
    # distinct values of string fields that look like zoning
    stats = {}
    for f, t, a, d in fl:
        if t not in ("esriFieldTypeString", "esriFieldTypeInteger", "esriFieldTypeSmallInteger") : continue
        if not any(k in (f + " " + (a or "")).lower() for k in ("zon", "zcode", "class", "desc", "cat", "label", "district", "gen_")): continue
        r = js(u + "/query", params={"where": "1=1", "groupByFieldsForStatistics": f, "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": f, "outStatisticFieldName": "n"}]), "f": "json"})
        vals = [(x["attributes"].get(f), x["attributes"].get("n")) for x in r.get("features", [])] if "features" in r else r
        stats[f] = vals if isinstance(vals, dict) else sorted(vals, key=lambda v: -(v[1] or 0))[:400]
    out["stats"] = stats
    try:
        g = S.get(u + "/query", params={"where": "1=1", "outFields": "*", "resultRecordCount": 1, "outSR": "4326", "f": "geojson"}, timeout=40)
        out["geojson"] = g.ok and g.text.startswith("{") and '"FeatureCollection"' in g.text[:200]
    except Exception as e: out["geojson"] = str(e)[:100]
    return u, out
res = {}
with cf.ThreadPoolExecutor(8) as ex:
    for u, o in ex.map(info, [c["url"] for c in C]): res[u] = o; print(u, o.get("count"), flush=True)
ag = []
for q in ["zoning Mesa Arizona", "Mesa zoning districts", "Chandler zoning districts", "zoning Goodyear", "zoning Avondale", "zoning Lake Havasu", "zoning Bullhead City", "zoning Apache Junction", "zoning City of Maricopa", "zoning Florence Arizona", "zoning Sahuarita", "zoning Pinal County", "zoning Cochise County", "zoning Yuma County", "zoning Gila County", "zoning Mohave County", "zoning El Mirage", "zoning Sedona", "zoning Show Low", "zoning Payson", "zoning Prescott Valley", "zoning Oro Valley", "zoning Somerton", "zoning San Luis Arizona", "zoning Tolleson", "zoning Litchfield Park", "zoning Cave Creek", "zoning Carefree", "zoning Wickenburg", "zoning Douglas Arizona", "zoning Safford", "zoning Globe Arizona", "zoning Benson Arizona", "zoning Bisbee"]:
    d = js("https://www.arcgis.com/sharing/rest/search", params={"f": "json", "num": 50, "q": f'({q}) AND (type:"Feature Service" OR type:"Map Service")'})
    for it in d.get("results", []): ag.append({"q": q, "title": it.get("title"), "url": it.get("url"), "owner": it.get("owner"), "extent": it.get("extent"), "modified": it.get("modified")})
json.dump({"layers": res, "agol2": ag}, open("probe/zoning_probe2.json", "w"), indent=1, default=str)
