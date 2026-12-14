"""One-time probe: find broadband coverage datasets. Writes probe/bb_probe.json."""
import json, requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map probe)"
ENV = {"geometry": "-114.82,31.33,-109.04,37.01", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}
out = {}
def items(q):
    r = S.get("https://www.arcgis.com/sharing/rest/search", params={"q": q, "f": "json", "num": 12, "sortField": "modified", "sortOrder": "desc"}, timeout=60).json()
    return [{"title": i["title"], "owner": i["owner"], "type": i["type"], "url": i.get("url"), "modified": i.get("modified"), "snippet": (i.get("snippet") or "")[:160]} for i in r.get("results", [])]
def layer(url):
    try:
        m = S.get(url, params={"f": "json"}, timeout=60).json()
        if "layers" in m and m["layers"]:
            return {"service_layers": [(l["id"], l["name"]) for l in m["layers"]][:20], "first": layer(url.rstrip("/") + "/" + str(m["layers"][0]["id"]))}
        info = {"name": m.get("name"), "geometryType": m.get("geometryType"), "fields": [(f["name"], f.get("alias")) for f in m.get("fields", [])][:90], "error": m.get("error")}
        c = S.get(url + "/query", params={**ENV, "where": "1=1", "returnCountOnly": "true", "f": "json"}, timeout=90).json(); info["az_count"] = c.get("count", c)
        smp = S.get(url + "/query", params={**ENV, "where": "1=1", "outFields": "*", "returnGeometry": "false", "resultRecordCount": 2, "f": "json"}, timeout=90).json()
        info["sample"] = [f["attributes"] for f in smp.get("features", [])]
        return info
    except Exception as e: return {"error": str(e)[:200]}
for q in ['FCC broadband availability county', 'FCC National Broadband Map', 'FCC Broadband Data Collection', 'broadband availability census tract FCC',
          'Arizona broadband map', 'Arizona broadband unserved underserved', 'BEAD Arizona eligible locations', 'ACS internet access broadband subscription county',
          'ACS Internet Access tract', 'broadband subscription census tract Living Atlas']:
    res = items(q); out[q] = {"items": res, "layers": {}}
    for it in [i for i in res if i["type"] in ("Feature Service", "Map Service") and i["url"]][:4]:
        out[q]["layers"][it["url"]] = layer(it["url"])
    print(q, len(res))
for u in ["https://broadbandmap.fcc.gov/api/public/map/listAsOfDates", "https://broadbandmap.fcc.gov/nbm/map/api/published/filing",
          "https://broadbandmap.fcc.gov/nbm/map/api/national_map_process/nbm_get_data_download/2025-06-30"]:
    try: r = S.get(u, timeout=60); out[u] = {"status": r.status_code, "body": r.text[:600]}
    except Exception as e: out[u] = str(e)[:200]
json.dump(out, open("probe/bb_probe.json", "w"), indent=1, default=str)
