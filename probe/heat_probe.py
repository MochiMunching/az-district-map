"""One-time probe: find heat datasets. Writes probe/heat_probe.json."""
import json, re, requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map probe)"
ENV = {"geometry": "-114.82,31.33,-109.04,37.01", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}
out = {}
def items(q):
    r = S.get("https://www.arcgis.com/sharing/rest/search", params={"q": q, "f": "json", "num": 10, "sortField": "modified", "sortOrder": "desc"}, timeout=60).json()
    return [{"title": i["title"], "owner": i["owner"], "type": i["type"], "url": i.get("url"), "snippet": (i.get("snippet") or "")[:150]} for i in r.get("results", [])]
def layer(url):
    try:
        m = S.get(url, params={"f": "json"}, timeout=60).json()
        if "layers" in m and m["layers"]:
            return {"service_layers": [(l["id"], l["name"]) for l in m["layers"]][:20], "first": layer(url.rstrip("/") + "/" + str(m["layers"][0]["id"]))}
        info = {"name": m.get("name"), "geom": m.get("geometryType"), "fields": [(f["name"], f.get("alias")) for f in m.get("fields", [])][:70], "err": m.get("error"),
                "edit": (m.get("editingInfo") or {}).get("dataLastEditDate")}
        info["az_count"] = S.get(url + "/query", params={**ENV, "where": "1=1", "returnCountOnly": "true", "f": "json"}, timeout=90).json().get("count")
        smp = S.get(url + "/query", params={**ENV, "where": "1=1", "outFields": "*", "returnGeometry": "false", "resultRecordCount": 2, "f": "json"}, timeout=90).json()
        info["sample"] = [f["attributes"] for f in smp.get("features", [])]
        return info
    except Exception as e: return {"error": str(e)[:200]}
for q in ['Heat Relief Network', 'cooling centers Arizona', 'cooling center Maricopa', 'cooling centers Pima County', 'Heat and Health Index', 'HeatRisk NWS',
          'heat deaths Arizona', 'extreme heat days county', 'heat vulnerability index Arizona', 'urban heat island Phoenix land surface temperature']:
    res = items(q); out[q] = {"items": res, "layers": {}}
    for it in [i for i in res if i["type"] in ("Feature Service", "Map Service") and i["url"]][:3]:
        out[q]["layers"][it["url"]] = layer(it["url"])
    print(q, len(res))
# CDC Environmental Public Health Tracking API (keyless)
for u in ["https://ephtracking.cdc.gov/apigateway/api/v1/contentareas/json", "https://ephtracking.cdc.gov/apigateway/api/v1/measures/35/json"]:
    try: r = S.get(u, timeout=60); out[u] = {"status": r.status_code, "body": r.text[:1500]}
    except Exception as e: out[u] = str(e)[:200]
# ADHS heat death reports
for u in ["https://www.azdhs.gov/preparedness/epidemiology-disease-control/extreme-weather/heat-safety/index.php",
          "https://www.azdhs.gov/preparedness/epidemiology-disease-control/extreme-weather/heat-safety/extreme-heat-data/index.php",
          "https://www.maricopa.gov/1858/Heat-Surveillance"]:
    try:
        r = S.get(u, timeout=60); links = sorted(set(re.findall(r'href="([^"]+(?:\.pdf|\.xlsx?|\.csv)[^"]*)"', r.text, re.I)))
        out[u] = {"status": r.status_code, "links": [l for l in links if re.search(r"heat|death|mortal", l, re.I)][:40]}
    except Exception as e: out[u] = str(e)[:200]
json.dump(out, open("probe/heat_probe.json", "w"), indent=1, default=str)
