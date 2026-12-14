"""Probe: where NWS HeatRisk is served. Writes probe/hr_probe.json."""
import json, requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map probe)"
out = {}
def get(u, **p):
    try:
        r = S.get(u, params={"f": "json", **p}, timeout=60); 
        try: return r.status_code, r.json()
        except Exception: return r.status_code, r.text[:800]
    except Exception as e: return None, str(e)[:200]
for base in ["https://mapservices.weather.noaa.gov/experimental/rest/services", "https://mapservices.weather.noaa.gov/vector/rest/services",
             "https://mapservices.weather.noaa.gov/raster/rest/services", "https://mapservices.weather.noaa.gov/eventdriven/rest/services"]:
    st, j = get(base); out[base] = {"status": st, "services": [s for s in (j.get("services", []) if isinstance(j, dict) else [])], "folders": j.get("folders") if isinstance(j, dict) else None}
hits = []
for base, v in list(out.items()):
    for s in v["services"]:
        if "heat" in s["name"].lower(): hits.append(base + "/" + s["name"] + "/" + s["type"])
    for fo in v["folders"] or []:
        st, j = get(base + "/" + fo)
        for s in (j.get("services", []) if isinstance(j, dict) else []):
            if "heat" in s["name"].lower(): hits.append(base + "/" + s["name"] + "/" + s["type"])
out["hits"] = hits
for h in hits:
    st, j = get(h); out[h] = {"status": st, "meta": json.dumps(j)[:3000] if not isinstance(j, str) else j}
r = S.get("https://www.arcgis.com/sharing/rest/search", params={"q": "HeatRisk", "f": "json", "num": 25}, timeout=60).json()
out["agol"] = [(i["title"], i["owner"], i["type"], i.get("url")) for i in r.get("results", [])]
for u in ["https://www.wpc.ncep.noaa.gov/heatrisk/", "https://www.wpc.ncep.noaa.gov/heatrisk/data/"]:
    try: rr = S.get(u, timeout=60); out[u] = {"status": rr.status_code, "body": rr.text[:2500]}
    except Exception as e: out[u] = str(e)[:200]
json.dump(out, open("probe/hr_probe.json", "w"), indent=1, default=str)
