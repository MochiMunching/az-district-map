"""How people get to work, and how long it takes: Census American Community Survey, by district, county and city.

Writes data/commute.json. Runs on GitHub Actions (commute.yml); the Claude workspace can't reach these servers.

Source: Census Bureau ACS 5-year estimates as published by Esri's Living Atlas ("ACS Transportation to Work" and
"ACS Travel Time to Work", the latest release): tables B08301 (means of transportation to work) and B08303 (travel
time to work). These need no API key. Census tracts are added up into legislative and congressional districts and
cities by the tract's centre point; counties and the state come straight from their own rows.
"""
import json, re, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
BASE = "https://P3ePLMYs2RVChkJx.svcs.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services"
MODE_SVC, TIME_SVC = BASE + "/ACS_Transportation_to_Work_View_Centroids/FeatureServer", BASE + "/ACS_Travel_Time_To_Work_View_Centroids/FeatureServer"
MODES = {"total": "B08301_001E", "car": "B08301_002E", "alone": "B08301_003E", "carpool": "B08301_004E", "transit": "B08301_010E", "bus": "B08301_011E",
         "lightrail": "B08301_014E", "taxi": "B08301_016E", "motorcycle": "B08301_017E", "bike": "B08301_018E", "walk": "B08301_019E", "other": "B08301_020E", "home": "B08301_021E"}
BINS = ["B08303_%03dE" % i for i in range(1, 14)]   # 001 = commuters, 002..013 = time bands

def query(url, where, fields, geom=False):
    out, off = [], 0
    while True:
        j = S.get(url + "/query", params={"where": where, "outFields": fields, "returnGeometry": str(geom).lower(), "outSR": 4326, "f": "json",
                                          "resultOffset": off, "resultRecordCount": 2000}, timeout=180).json()
        if "error" in j: raise RuntimeError(f"{url}: {j['error']}")
        f = j.get("features", []); out += f
        if not f or (not j.get("exceededTransferLimit") and len(f) < 2000): return out
        off += len(f)

def ring_has(r, x, y):
    c = False; j = len(r) - 1
    for i in range(len(r)):
        (xi, yi), (xj, yj) = r[i], r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: c = not c
        j = i
    return c
def shapes(fname, key):
    out = []
    for f in json.loads((DATA / fname).read_text())["features"]:
        g = f["geometry"]; polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        xs = [x for p in polys for x, _ in p[0]]; ys = [y for p in polys for _, y in p[0]]
        out.append((key(f["properties"]), polys, (min(xs), min(ys), max(xs), max(ys))))
    return out
AREAS = {"ld": shapes("ld.json", lambda p: str(p["district"])), "cd": shapes("cd.json", lambda p: str(p["district"])), "city": shapes("cities.json", lambda p: p["name"])}
def where(x, y):
    hit = {}
    for lv, sh in AREAS.items():
        for k, polys, (a, b, c, d) in sh:
            if a <= x <= c and b <= y <= d and any(ring_has(p[0], x, y) for p in polys): hit[lv] = k; break
    return hit

def vintage():
    """The ACS release Esri is serving, e.g. "2020-2024", from the item's description."""
    try:
        r = S.get("https://www.arcgis.com/sharing/rest/search", params={"q": 'title:"ACS Transportation to Work (Latest)" owner:esri_demographics', "f": "json", "num": 10}, timeout=60).json()
        for it in r.get("results", []):
            if "Latest" not in it.get("title", ""): continue
            d = S.get(f"https://www.arcgis.com/sharing/rest/content/items/{it['id']}", params={"f": "json"}, timeout=60).json()
            txt = re.sub(r"<[^>]+>", " ", (d.get("description") or "") + " " + (d.get("snippet") or ""))
            m = re.search(r"(20\d\d)\s*[-–]\s*(20\d\d)", txt)
            if m: return f"{m.group(1)}–{m.group(2)}"
    except Exception as e: print("vintage:", e)
    return None

def row(a):
    return {"m": {k: int(a.get(f) or 0) for k, f in MODES.items()}, "t": [int(a.get(f) or 0) for f in BINS]}

def main():
    mf, tf = ",".join(["GEOID"] + list(MODES.values())), ",".join(["GEOID"] + BINS)
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "vintage": vintage(),
           "source": "U.S. Census Bureau American Community Survey 5-year estimates (tables B08301 and B08303), via Esri Living Atlas",
           "bands": [[0, 5], [5, 10], [10, 15], [15, 20], [20, 25], [25, 30], [30, 35], [35, 40], [40, 45], [45, 60], [60, 90], [90, None]]}
    # state and counties: their own rows
    for lv, layer in (("state", 0), ("co", 1)):
        m = {f["attributes"]["GEOID"]: f["attributes"] for f in query(f"{MODE_SVC}/{layer}", "GEOID LIKE '04%'", mf + ",NAME")}
        t = {f["attributes"]["GEOID"]: f["attributes"] for f in query(f"{TIME_SVC}/{layer}", "GEOID LIKE '04%'", tf)}
        d = {}
        for g, a in m.items():
            r = row({**a, **t.get(g, {})}); name = (a.get("NAME") or "").replace(" County", "").replace(", Arizona", "")
            d["Arizona" if lv == "state" else name] = r
        out[lv] = d
    print(f"state and {len(out['co'])} counties")
    # tracts -> districts and cities
    m = query(f"{MODE_SVC}/2", "GEOID LIKE '04%'", mf, geom=True)
    t = {f["attributes"]["GEOID"]: f["attributes"] for f in query(f"{TIME_SVC}/2", "GEOID LIKE '04%'", tf)}
    agg = {lv: defaultdict(lambda: {"m": defaultdict(int), "t": [0] * len(BINS)}) for lv in AREAS}
    for f in m:
        a = f["attributes"]; g = f.get("geometry") or {}
        if "x" not in g: continue
        r = row({**a, **t.get(a["GEOID"], {})})
        for lv, k in where(g["x"], g["y"]).items():
            A = agg[lv][k]
            for kk, v in r["m"].items(): A["m"][kk] += v
            A["t"] = [x + y for x, y in zip(A["t"], r["t"])]
    for lv, d in agg.items(): out[lv] = {k: {"m": dict(v["m"]), "t": v["t"]} for k, v in d.items()}
    print(f"{len(m)} tracts -> {len(out['ld'])} LDs, {len(out['cd'])} CDs, {len(out['city'])} cities; vintage {out['vintage']}")
    if len(m) < 1000: sys.exit("too few tracts; keeping the last good file")
    (DATA / "commute.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"commute.json {(DATA / 'commute.json').stat().st_size // 1024} KB")

if __name__ == "__main__":
    main()
