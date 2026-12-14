"""One-time probe: find the transportation datasets and their fields. Writes probe/transport_probe.json."""
import json, requests
S = requests.Session(); S.headers["User-Agent"] = "az-district-map probe"
ENV = {"geometry": "-114.82,31.33,-109.04,37.01", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}
out = {}
def items(q):
    r = S.get("https://www.arcgis.com/sharing/rest/search", params={"q": q, "f": "json", "num": 10, "sortField": "numViews", "sortOrder": "desc"}, timeout=60).json()
    return [{"title": i["title"], "owner": i["owner"], "type": i["type"], "url": i.get("url"), "id": i["id"], "modified": i.get("modified")} for i in r.get("results", [])]
def layer(url):
    try:
        m = S.get(url, params={"f": "json"}, timeout=60).json()
        if "layers" in m and m["layers"]:
            return {"service_layers": [(l["id"], l["name"]) for l in m["layers"]], "first": layer(url.rstrip("/") + "/" + str(m["layers"][0]["id"]))}
        info = {"name": m.get("name"), "geometryType": m.get("geometryType"), "fields": [(f["name"], f["type"]) for f in m.get("fields", [])][:80], "maxRecordCount": m.get("maxRecordCount")}
        c = S.get(url + "/query", params={**ENV, "where": "1=1", "returnCountOnly": "true", "f": "json"}, timeout=90).json(); info["az_count"] = c.get("count", c)
        smp = S.get(url + "/query", params={**ENV, "where": "1=1", "outFields": "*", "returnGeometry": "false", "resultRecordCount": 2, "f": "json"}, timeout=90).json()
        info["sample"] = [f["attributes"] for f in smp.get("features", [])]
        return info
    except Exception as e:
        return {"error": str(e)[:300]}
for q in ['NTAD Aviation Facilities', 'NTAD Amtrak Stations', 'NTAD North American Rail Network Lines', 'NTAD National Transit Map Routes',
          'NTAD National Transit Map Stops', 'Arizona AADT', 'ADOT AADT traffic counts', 'ADOT traffic volume', 'HPMS Arizona', 'Valley Metro light rail',
          'Valley Metro routes', 'Sun Tran routes Tucson']:
    res = items(q); out[q] = {"items": res, "layers": {}}
    for it in [i for i in res if i["type"] in ("Feature Service", "Map Service") and i["url"]][:3]:
        out[q]["layers"][it["url"]] = layer(it["url"])
    print(q, len(res))
# FAA passenger boardings spreadsheets
faa = {}
for y in (2025, 2024, 2023):
    for u in [f"https://www.faa.gov/sites/faa.gov/files/cy{str(y)[2:]}-all-enplanements.xlsx", f"https://www.faa.gov/sites/faa.gov/files/cy{str(y)[2:]}_all_enplanements.xlsx",
              f"https://www.faa.gov/sites/faa.gov/files/CY{y}-All-Enplanements.xlsx", f"https://www.faa.gov/sites/faa.gov/files/cy{str(y)[2:]}-commercial-service-enplanements.xlsx"]:
        try: r = S.head(u, timeout=30, allow_redirects=True); faa[u] = r.status_code
        except Exception as e: faa[u] = str(e)[:80]
try:
    pg = S.get("https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger", timeout=60).text
    import re; faa["page_links"] = sorted(set(re.findall(r'href="([^"]+\.xlsx?)"', pg)))[:40]
except Exception as e: faa["page"] = str(e)[:200]
out["faa"] = faa
json.dump(out, open("probe/transport_probe.json", "w"), indent=1, default=str)
