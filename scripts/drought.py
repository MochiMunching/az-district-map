"""U.S. Drought Monitor's current map, clipped to Arizona -> data/drought.json.

The full national GeoJSON is about 14 MB; this keeps only Arizona, simplified, so the map can load it fast.
"""
import json, datetime, requests
from shapely.geometry import shape, box, mapping

AZ = box(-114.9, 31.25, -108.95, 37.05)
r = requests.get("https://droughtmonitor.unl.edu/data/json/usdm_current.json", timeout=120, headers={"User-Agent": "az-district-map"})
r.raise_for_status()
J = r.json()
out = []
for f in J.get("features", []):
    p = f.get("properties") or {}
    dm = p.get("DM", p.get("dm"))
    if dm is None:
        continue
    g = shape(f["geometry"]).buffer(0).intersection(AZ)
    if g.is_empty:
        continue
    g = g.simplify(0.004, preserve_topology=True)
    polys = [g] if g.geom_type == "Polygon" else [x for x in getattr(g, "geoms", []) if x.geom_type == "Polygon"]
    rings = []
    for pg in polys:
        if pg.area < 1e-5:
            continue
        rings.append([[[round(x, 3), round(y, 3)] for x, y in ring.coords] for ring in [pg.exterior, *pg.interiors]])
    if rings:
        out.append({"dm": int(dm), "polys": rings})
print("properties seen:", list((J.get("features") or [{}])[0].get("properties", {}).keys()))
date = r.headers.get("Last-Modified", "")
areas = sorted(out, key=lambda a: a["dm"])
# keep the last 12 weekly maps for the week-by-week trend on district profiles
from email.utils import parsedate_to_datetime
try:
    week = parsedate_to_datetime(date).date().isoformat() if date else datetime.date.today().isoformat()
except Exception:
    week = datetime.date.today().isoformat()
try:
    H = json.load(open("data/drought_history.json"))
except Exception:
    H = {"weeks": []}
H["weeks"] = [w for w in H.get("weeks", []) if w.get("date") != week] + [{"date": week, "areas": areas}]
H["weeks"] = sorted(H["weeks"], key=lambda w: w["date"])[-12:]
json.dump(H, open("data/drought_history.json", "w"), separators=(",", ":"))
json.dump({"fetched": datetime.date.today().isoformat(), "modified": date, "source": "U.S. Drought Monitor (droughtmonitor.unl.edu)", "areas": areas}, open("data/drought.json", "w"), separators=(",", ":"))
print(len(out), "drought categories in Arizona")
