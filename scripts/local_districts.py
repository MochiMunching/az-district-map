"""County supervisor and city council district boundaries, from each county's or city's own map service.

Writes data/local_districts.json: simplified polygons the address lookup checks the point against.
Counties without a published boundary service are left out; the address card links to the county instead.
"""
import json, re, sys, datetime as dt, requests
from shapely.geometry import Polygon, MultiPolygon, mapping
from shapely.ops import unary_union

UA = {"User-Agent": "Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"}
AGO = "https://services.arcgis.com/ykpntM6e3tHvzKRJ/arcgis/rest/services/"
SRC = [
    # kind sup = county board of supervisors, council = city council district / ward
    dict(county="Maricopa", kind="sup", url=AGO + "Maricopa_County_Supervisor_Districts_(2024-)/FeatureServer/0", num="bos",
         by="Maricopa County Elections"),
    dict(county="Maricopa", kind="council", url=AGO + "Maricopa_County_City_Council_Districts/FeatureServer/0", num="Ward", city="LglLabel",
         by="Maricopa County Elections"),
    dict(county="Pima", kind="sup", url="https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/CountySupDist_HFL/FeatureServer/4",
         by="City of Tucson GIS (Pima County supervisor districts)"),
    dict(county="Pima", kind="council", url="https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/COTWards_HFL/FeatureServer", city_fixed="City of Tucson",
         by="City of Tucson GIS"),
    dict(county="Pinal", kind="sup", url="https://services1.arcgis.com/Ezk9fcjSUkeadg6u/arcgis/rest/services/SupervisorDistricts/FeatureServer/0", num="DISTRICT",
         by="University of Arizona GIS copy of Pinal County supervisor districts"),
    dict(county="Navajo", kind="sup", url="https://services.arcgis.com/cghC2lEIpJ2TRrs5/arcgis/rest/services/ElectionDistricts/FeatureServer/0", where="Type='BS'", num="Code",
         by="Navajo County"),
    dict(county="Mohave", kind="sup", url="https://mcgis.mohave.gov/arcgis/rest/services/BOUNDARIES/MapServer/0", num="APRVD_DIST", by="Mohave County"),
    dict(county="Yavapai", kind="sup", url="https://services1.arcgis.com/BajuNXbtZNiBKFkx/ArcGIS/rest/services/Election_Districts_2024_WFL1/FeatureServer/0", num="SUPER_DIST",
         by="Yavapai County (election precincts, joined by supervisor district)"),
    dict(county="Coconino", kind="sup", url="https://services1.arcgis.com/Rlvx5g8pKeK13apH/arcgis/rest/services/Adopted_Districts/FeatureServer", by="Coconino County"),
    dict(county="Cochise", kind="sup", url="https://services6.arcgis.com/Yxem0VOcqSy8T6TE/arcgis/rest/services/BOS_CochiseCo_2022/FeatureServer", by="Cochise County"),
]


def get(u, **p):
    for i in range(4):
        try:
            r = requests.get(u, params=p, headers=UA, timeout=120); r.raise_for_status(); return r.json()
        except Exception as e:
            err = e
    raise err


def layer_url(u):
    """A service URL without a layer number gets its first polygon layer."""
    if re.search(r"/\d+$", u): return u
    j = get(u, f="json")
    for l in j.get("layers", []):
        lj = get(f"{u}/{l['id']}", f="json")
        if lj.get("geometryType") == "esriGeometryPolygon": return f"{u}/{l['id']}"
    raise RuntimeError("no polygon layer in " + u)


def num_field(fields, rows, given):
    if given: return given
    names = [f["name"] for f in fields]
    for pat in (r"^(dist|district|bos|ward|supdist|sup_dist|district_n|distnum|dist_num)$", r"dist|ward|bos", r"name|label"):
        for n in names:
            if re.search(pat, n, re.I) and not re.search(r"shape|globalid|objectid|area|len|url|link|web", n, re.I):
                vals = [str(r.get(n) or "") for r in rows]
                if any(re.search(r"\d", v) for v in vals): return n
    raise RuntimeError("no district number field in " + ", ".join(names))


def polys(geom):
    """Esri rings -> polygons: outer rings run clockwise, holes counter-clockwise."""
    shells, holes = [], []
    for ring in geom.get("rings", []):
        if len(ring) < 4: continue
        a = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:]))
        (shells if a < 0 else holes).append(ring)
    out = [Polygon(s) for s in shells]
    for h in holes:
        hp = Polygon(h)
        for i, p in enumerate(out):
            if p.contains(hp.representative_point()): out[i] = p.difference(hp); break
    return [p.buffer(0) for p in out]


def fetch(src):
    u = layer_url(src["url"])
    meta = get(u, f="json")
    feats, off = [], 0
    while True:
        j = get(u + "/query", where=src.get("where", "1=1"), outFields="*", outSR=4326, f="json", returnGeometry="true",
                resultOffset=off, resultRecordCount=1000, geometryPrecision=6)
        fs = j.get("features", []); feats += fs; off += len(fs)
        if not fs or not j.get("exceededTransferLimit"): break
    rows = [f["attributes"] for f in feats]
    nf = num_field(meta.get("fields", []), rows, src.get("num"))
    print("  fields:", [f["name"] for f in meta.get("fields", [])][:25], "| sample:", {k: v for k, v in (rows[0] if rows else {}).items() if not re.search("shape|globalid", k, re.I)} if src["kind"] == "sup" else sorted({str(r.get(nf)) for r in rows})[:80])
    groups = {}
    for f in feats:
        a = f["attributes"]; raw = str(a.get(nf) or "").strip()
        m = re.search(r"\d+", raw)
        if not raw: continue
        n = int(m.group()) if m else raw.title()   # some cities name their districts (Glendale, Peoria)
        city = src.get("city_fixed") or (a.get(src["city"]) if src.get("city") else None)
        groups.setdefault((city, n), []).extend(polys(f.get("geometry") or {}))
    out = []
    for (city, n), ps in sorted(groups.items(), key=lambda kv: (kv[0][0] or "", str(kv[0][1]).zfill(4))):
        g = unary_union(ps).simplify(0.0004, preserve_topology=True)
        if g.is_empty: continue
        geoms = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
        rings = [[[round(x, 5), round(y, 5)] for x, y in r.coords] for p in geoms if p.area > 1e-8 for r in [p.exterior, *p.interiors]]
        bb = g.bounds
        out.append({"county": src["county"], "kind": src["kind"], "city": (city or "").replace("City of ", "").replace("Town of ", "").title() or None,
                    "n": n, "bb": [round(v, 4) for v in bb], "r": rings})
    return out, nf


def main():
    res = {"updated": dt.date.today().isoformat(), "sources": [], "d": []}
    for s in SRC:
        try:
            ds, nf = fetch(s)
            res["d"] += ds
            res["sources"].append({"county": s["county"], "kind": s["kind"], "by": s["by"], "url": s["url"], "count": len(ds)})
            print(s["county"], s["kind"], nf, len(ds), sorted({(d["city"], d["n"]) for d in ds})[:12])
        except Exception as e:
            print("FAILED", s["county"], s["kind"], e, file=sys.stderr)
    if not res["d"]: sys.exit("nothing fetched")
    json.dump(res, open("data/local_districts.json", "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
