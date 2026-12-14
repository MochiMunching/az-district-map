"""Broadband coverage for the map: which homes and businesses can get fast internet, by area and by district.

Writes data/broadband.json. Runs on GitHub Actions (broadband.yml); the Claude workspace can't reach these servers.

Sources
  - Arizona Commerce Authority broadband office (ConnectAllAZ), the state's broadband map: every broadband
    serviceable location (home or business) classed by the fastest reliable service offered there, summarised into
    H3 hexagons. Hexagons are drawn on the map, and the small ones (resolution 8, about 0.7 sq km) are added up by
    legislative district, congressional district, county and city.
  - FCC Broadband Data Collection by census tract (Esri Living Atlas): which technology serves each location (fiber,
    cable, fixed wireless, DSL) and the count a year earlier, added up by district from tract centres.
  - ConnectAllAZ BEAD project areas: where the federal BEAD grant is paying to build new service.
Classes (the federal BEAD definitions): served = at least 100 Mbps down / 20 up; underserved = 25/3 up to 100/20;
unserved = below 25/3 or nothing.
"""
import json, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
AZ = "https://services7.arcgis.com/qC17rByPyj7HLuIV/arcgis/rest/services/AZ_Broadband_G_Dev_View/FeatureServer"
BEAD = "https://services7.arcgis.com/qC17rByPyj7HLuIV/arcgis/rest/services/BEAD_Project_Areas/FeatureServer/0"
FCC = "https://services.arcgis.com/jIL9msH9OI208GCb/arcgis/rest/services/FCC_Broadband_Data_Collection_June_2022/FeatureServer"

def query(url, where="1=1", fields="*", geom=False, centroid=False, offset=None, page=2000):
    out, off = [], 0
    while True:
        p = {"where": where, "outFields": fields, "returnGeometry": str(geom).lower(), "outSR": 4326, "f": "json", "resultOffset": off, "resultRecordCount": page}
        if centroid: p["returnCentroid"] = "true"
        if geom and offset: p.update(maxAllowableOffset=offset, geometryPrecision=5)
        for attempt in range(4):
            try: j = S.get(url + "/query", params=p, timeout=180).json(); break
            except Exception as e:
                if attempt == 3: raise
                print("  retry", e)
        if "error" in j: raise RuntimeError(f"{url}: {j['error']}")
        f = j.get("features", []); out += f
        if not f or (not j.get("exceededTransferLimit") and len(f) < page): return out
        off += len(f)

def info(url):
    m = S.get(url, params={"f": "json"}, timeout=60).json()
    t = ((m.get("editingInfo") or {}).get("dataLastEditDate"))
    return datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%Y-%m-%d") if t else None

# ---------- point in polygon, for adding hexagons and tracts up by district ----------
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
AREAS = {"ld": shapes("ld.json", lambda p: str(p["district"])), "cd": shapes("cd.json", lambda p: str(p["district"])),
         "co": shapes("co.json", lambda p: p["name"]), "city": shapes("cities.json", lambda p: p["name"])}
def where(x, y):
    hit = {}
    for lv, sh in AREAS.items():
        for k, polys, (a, b, c, d) in sh:
            if a <= x <= c and b <= y <= d and any(ring_has(p[0], x, y) and not any(ring_has(h, x, y) for h in p[1:]) for p in polys):
                hit[lv] = k; break
    return hit
def centre(f):
    c = f.get("centroid")
    if c: return c["x"], c["y"]
    r = ((f.get("geometry") or {}).get("rings") or [[]])[0]
    return (sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r)) if r else (None, None)

def main():
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
           "classes": {"served": "100/20 Mbps or faster", "underserved": "25/3 up to 100/20 Mbps", "unserved": "below 25/3 Mbps, or none"},
           "sources": {"locations": "Arizona Commerce Authority broadband office (ConnectAllAZ) state broadband map",
                       "technology": "FCC Broadband Data Collection by census tract (Esri Living Atlas)", "bead": "ConnectAllAZ BEAD project areas"}}
    out["as_of"] = info(AZ + "/2")
    # map hexagons (resolution 6, about 36 sq km each)
    hx = query(AZ + "/2", fields="h3_id,served,underserved,unserved", geom=True, offset=0.0005)
    out["hex"] = [[[[round(x, 4), round(y, 4)] for x, y in f["geometry"]["rings"][0]], f["attributes"]["served"] or 0, f["attributes"]["underserved"] or 0, f["attributes"]["unserved"] or 0]
                  for f in hx if f.get("geometry")]
    print(f"{len(out['hex'])} map hexagons")
    # district, county and city totals from the small hexagons (resolution 8)
    tot = {lv: defaultdict(lambda: [0, 0, 0]) for lv in AREAS}
    h8 = query(AZ + "/4", fields="served,underserved,unserved", centroid=True)
    if h8 and not h8[0].get("centroid"): h8 = query(AZ + "/4", fields="served,underserved,unserved", geom=True, offset=0.001)
    miss = 0
    for f in h8:
        x, y = centre(f); a = f["attributes"]
        if x is None: continue
        w = where(x, y)
        if not w: miss += 1
        for lv, k in w.items():
            t = tot[lv][k]; t[0] += a["served"] or 0; t[1] += a["underserved"] or 0; t[2] += a["unserved"] or 0
    out["areas"] = {lv: {k: v for k, v in d.items()} for lv, d in tot.items()}
    print(f"{len(h8)} small hexagons added up ({miss} outside every county); statewide served {sum(v[0] for v in tot['co'].values()):,}")
    # official summaries the state publishes (counties, congressional and legislative districts, tribal nations)
    try:
        gs = query(AZ + "/1", fields="name,geog_type,total_locations,served,underserved,unserved")
        out["state_summaries"] = [{k: f["attributes"][k] for k in ("name", "geog_type", "total_locations", "served", "underserved", "unserved")} for f in gs]
    except Exception as e: print("summaries:", e)
    # technology mix and change over a year, FCC data by tract
    try:
        flds = ["TotalBSLs", "ServedBSLs", "UnderservedBSLs", "UnservedBSLs", "ServedBSLsFiber", "ServedBSLsCable", "ServedBSLsCopper", "ServedBSLsLTFW", "ServedBSLsLBRTFW", "ServedBSLs_12monthPrevious", "UnservedBSLs_12monthPrevious"]
        tr = query(FCC + "/2", where="StateAbbr='AZ'", fields=",".join(flds), centroid=True)
        if tr and not tr[0].get("centroid"): tr = query(FCC + "/2", where="StateAbbr='AZ'", fields=",".join(flds), geom=True, offset=0.002)
        tech = {lv: defaultdict(lambda: [0] * len(flds)) for lv in AREAS}
        for f in tr:
            x, y = centre(f)
            if x is None: continue
            for lv, k in where(x, y).items():
                t = tech[lv][k]
                for i, fl in enumerate(flds): t[i] += f["attributes"].get(fl) or 0
        out["tech_fields"] = ["total", "served", "underserved", "unserved", "fiber", "cable", "copper", "licensed_fixed_wireless", "unlicensed_fixed_wireless", "served_year_before", "unserved_year_before"]
        out["tech"] = {lv: dict(d) for lv, d in tech.items()}
        out["tech_as_of"] = info(FCC + "/2")
        print(f"{len(tr)} FCC tracts")
    except Exception as e: print("FCC tracts:", e)
    try:
        bd = query(BEAD, fields="Project_ID", geom=True, offset=0.001)
        out["bead"] = [{"id": f["attributes"]["Project_ID"], "g": [[[round(x, 4), round(y, 4)] for x, y in r] for r in f["geometry"]["rings"]]} for f in bd if f.get("geometry")]
        print(f"{len(out['bead'])} BEAD project areas")
    except Exception as e: print("BEAD:", e)
    if len(out["hex"]) < 500: sys.exit("too few hexagons; keeping the last good file")
    (DATA / "broadband.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"broadband.json {(DATA / 'broadband.json').stat().st_size // 1024} KB")

if __name__ == "__main__":
    main()
