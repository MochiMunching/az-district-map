"""Probe: keyless ACS commuting layers. Writes probe/cm_probe.json."""
import json, requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map probe)"
out = {}
def items(q):
    r = S.get("https://www.arcgis.com/sharing/rest/search", params={"q": q, "f": "json", "num": 12}, timeout=60).json()
    return [{"title": i["title"], "owner": i["owner"], "type": i["type"], "url": i.get("url"), "snippet": (i.get("snippet") or "")[:160]} for i in r.get("results", [])]
for q in ['ACS Commuting Boundaries owner:esri_demographics', 'ACS Means of Transportation to Work', 'ACS Travel Time to Work', 'ACS Commute Characteristics', 'owner:Esri_US_Federal_Data ACS commuting']:
    out[q] = items(q); print(q, len(out[q]))
def layer(u):
    m = S.get(u, params={"f": "json"}, timeout=60).json()
    if m.get("layers"): return {"layers": [(l["id"], l["name"]) for l in m["layers"]], "first": layer(u.rstrip("/") + "/" + str([l for l in m["layers"]][-1]["id"]))}
    return {"name": m.get("name"), "fields": [(f["name"], f.get("alias")) for f in m.get("fields", [])], "desc": (m.get("description") or "")[:500]}
seen = set(); out["layers"] = {}
for q, its in list(out.items()):
    if q == "layers": continue
    for it in its:
        if it["type"] == "Feature Service" and it["url"] and it["url"] not in seen and any(w in it["title"] for w in ("Commut", "Transportation to Work", "Travel Time")):
            seen.add(it["url"])
            try: out["layers"][it["url"]] = layer(it["url"])
            except Exception as e: out["layers"][it["url"]] = str(e)[:200]
json.dump(out, open("probe/cm_probe.json", "w"), indent=1, default=str)
