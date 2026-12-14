"""County supervisor and city council district boundaries, from each county's or city's own map service.

Writes data/local_districts.json: simplified polygons the address lookup checks the point against, with the
officeholder's name where the map service itself carries it; and data/precincts.json: voting precincts for the
counties that publish a precinct map.
Counties without a published boundary service are left out; the address card links to the county instead.
"""
import json, re, sys, datetime as dt, requests
from shapely.geometry import Polygon, MultiPolygon, mapping
from shapely.ops import unary_union

UA = {"User-Agent": "Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"}
AGO = "https://services.arcgis.com/ykpntM6e3tHvzKRJ/arcgis/rest/services/"
# voting precincts: (county, url, number field, name field, map year)
PRECINCTS = [
    ("Maricopa", AGO + "Maricopa_County_Voting_Precincts_(2026_)/FeatureServer/0", "PctNum", "BdName", "2026"),
    ("Pima", "https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/VoterPre_HFL/FeatureServer/5", "PRECINCT", None, ""),
    ("Yavapai", "https://services1.arcgis.com/BajuNXbtZNiBKFkx/ArcGIS/rest/services/Election_Districts_2024_WFL1/FeatureServer/0", "PREC_NUM", "PRECINCT", "2024"),
    ("Coconino", "https://services1.arcgis.com/Rlvx5g8pKeK13apH/arcgis/rest/services/Voting_Precincts/FeatureServer/0", "VOTENUM", "VOTENAME", ""),
    ("Navajo", "https://services.arcgis.com/cghC2lEIpJ2TRrs5/arcgis/rest/services/VotePrecincts/FeatureServer/10", "PrecinctNumber", "PrecinctName", ""),
    ("Mohave", "https://services7.arcgis.com/lmLFfg1NId9XINIK/arcgis/rest/services/Voting_Precincts_2023/FeatureServer/0", "VOTE", "NAME", "2024"),
    ("Cochise", "https://services6.arcgis.com/Yxem0VOcqSy8T6TE/arcgis/rest/services/Ele_Precinct2022/FeatureServer/0", "prct_num", "prct_name", "2022"),
    ("Gila", "https://services1.arcgis.com/PEZ16KoOWXoETFQ5/arcgis/rest/services/GilaPrecincts_2022_12/FeatureServer/0", "PrecinctNum", "NAME20", "2022"),
    ("Greenlee", "https://services3.arcgis.com/RUEfB1MgvBVnXMHq/arcgis/rest/services/VoterPrecinct2282024/FeatureServer/0", "PPartName", "District", "2024"),
    ("Graham", "https://services.arcgis.com/rr5PkYU3R3HXxyDH/arcgis/rest/services/Voting_WFL1/FeatureServer/3", None, None, ""),
]
SRC = [
    # kind sup = county board of supervisors, council = city council district / ward
    dict(county="Maricopa", kind="sup", url=AGO + "Maricopa_County_Supervisor_Districts_(2024-)/FeatureServer/0", num="bos",
         by="Maricopa County Elections"),
    dict(county="Maricopa", kind="council", url=AGO + "Maricopa_County_City_Council_Districts/FeatureServer/0", num="Ward", city="LglLabel",
         by="Maricopa County Elections"),
    dict(county="Pima", kind="sup", url="https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/CountySupDist_HFL/FeatureServer/4", rep="NAME",
         by="City of Tucson GIS (Pima County supervisor districts)"),
    dict(county="Pima", kind="council", url="https://services3.arcgis.com/9coHY2fvuFjG9HQX/arcgis/rest/services/COTWards_HFL/FeatureServer", city_fixed="City of Tucson", num="WARD", rep="NAME", phone="PHONE", link="URL",
         by="City of Tucson GIS"),
    dict(county="Pinal", kind="sup", url="https://services1.arcgis.com/Ezk9fcjSUkeadg6u/arcgis/rest/services/SupervisorDistricts/FeatureServer/0", num="DISTRICT", rep="NAME",
         by="University of Arizona GIS copy of Pinal County supervisor districts"),
    dict(county="Navajo", kind="sup", url="https://services.arcgis.com/cghC2lEIpJ2TRrs5/arcgis/rest/services/ElectionDistricts/FeatureServer/0", where="Type='BS'", num="Code",
         by="Navajo County"),
    dict(county="Mohave", kind="sup", url="https://mcgis.mohave.gov/arcgis/rest/services/BOUNDARIES/MapServer/0", num="APRVD_DIST", by="Mohave County"),
    dict(county="Yavapai", kind="sup", url="https://services1.arcgis.com/BajuNXbtZNiBKFkx/ArcGIS/rest/services/Election_Districts_2024_WFL1/FeatureServer/0", num="SUPER_DIST", rep="BOS", link="DISTRICTURL",
         by="Yavapai County (election precincts, joined by supervisor district)"),
    dict(county="Coconino", kind="sup", url="https://services1.arcgis.com/Rlvx5g8pKeK13apH/arcgis/rest/services/Adopted_Districts/FeatureServer", num="NAME", rep="REPNAME", link="DISTRICTUR", by="Coconino County"),
    dict(county="Cochise", kind="sup", url="https://services6.arcgis.com/Yxem0VOcqSy8T6TE/arcgis/rest/services/BOS_CochiseCo_2022/FeatureServer", rep="supervisor", by="Cochise County"),
    dict(county="Gila", kind="sup", url="https://services1.arcgis.com/PEZ16KoOWXoETFQ5/arcgis/rest/services/GilaPrecincts_2022_12/FeatureServer/0", num="Supervisor",
         by="Gila County precincts (2022), joined by supervisor district"),
    dict(county="Greenlee", kind="sup", url="https://services3.arcgis.com/RUEfB1MgvBVnXMHq/arcgis/rest/services/VoterPrecinct2282024/FeatureServer/0", num="Supervisor",
         by="Greenlee County precincts (2024), joined by supervisor district"),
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


def features(u, where="1=1"):
    feats, off = [], 0
    while True:
        j = get(u + "/query", where=where, outFields="*", outSR=4326, f="json", returnGeometry="true",
                resultOffset=off, resultRecordCount=1000, geometryPrecision=6)
        fs = j.get("features", []); feats += fs; off += len(fs)
        if not fs or not j.get("exceededTransferLimit"): break
    return feats


def rings_of(g, tol):
    g = g.simplify(tol, preserve_topology=True)
    geoms = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    return g, [[[[round(x, 5), round(y, 5)] for x, y in r.coords] for r in [p.exterior, *p.interiors]] for p in geoms if p.area > 1e-8]


def person(v):
    """A name only if it looks like a person's name (not 'District 1' or blank)."""
    v = re.sub(r"\s+", " ", str(v or "")).strip()
    if not v or re.search(r"\d|district|vacant|^none$", v, re.I) or len(v.split()) < 2: return None
    v = v.title() if v.isupper() else v
    return re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), v)


def fetch(src):
    u = layer_url(src["url"])
    meta = get(u, f="json")
    feats = features(u, src.get("where", "1=1"))
    rows = [f["attributes"] for f in feats]
    nf = num_field(meta.get("fields", []), rows, src.get("num"))
    groups, info = {}, {}
    for f in feats:
        a = f["attributes"]; raw = str(a.get(nf) or "").strip()
        m = re.search(r"\d+", raw)
        if not raw: continue
        n = int(m.group()) if m else raw.title()   # some cities name their districts (Glendale, Peoria)
        city = src.get("city_fixed") or (a.get(src["city"]) if src.get("city") else None)
        groups.setdefault((city, n), []).extend(polys(f.get("geometry") or {}))
        info.setdefault((city, n), []).append(a)
    out = []
    for (city, n), ps in sorted(groups.items(), key=lambda kv: (kv[0][0] or "", str(kv[0][1]).zfill(4))):
        g, rings = rings_of(unary_union(ps), 0.0004)
        if g.is_empty: continue
        d = {"county": src["county"], "kind": src["kind"], "city": (city or "").replace("City of ", "").replace("Town of ", "").title() or None,
             "n": n, "bb": [round(v, 4) for v in g.bounds], "r": rings}
        attrs = info[(city, n)]
        for key in ("rep", "phone", "link"):   # the most common value among the pieces (precinct-based layers repeat it)
            if not src.get(key): continue
            vals = [str(a.get(src[key]) or "").strip() for a in attrs]
            vals = [v for v in vals if v]
            if not vals: continue
            v = max(set(vals), key=vals.count)
            v = person(v) if key == "rep" else v if key == "phone" else (v if v.startswith("http") else None)
            if v: d[key] = v
        out.append(d)
    return out, nf


def main():
    res = {"updated": dt.date.today().isoformat(), "sources": [], "d": []}
    for s in SRC:
        try:
            ds, nf = fetch(s)
            res["d"] += ds
            res["sources"].append({"county": s["county"], "kind": s["kind"], "by": s["by"], "url": s["url"], "count": len(ds)})
            print(s["county"], s["kind"], nf, len(ds), [(d["city"], d["n"], d.get("rep")) for d in ds][:8])
        except Exception as e:
            print("FAILED", s["county"], s["kind"], e, file=sys.stderr)
    if not res["d"]: sys.exit("nothing fetched")
    res["source_note"] = "Officeholder names come from the map services themselves and can lag behind elections."
    json.dump(res, open("data/local_districts.json", "w"), separators=(",", ":"))
    pr = {"updated": dt.date.today().isoformat(), "sources": [], "d": []}
    for county, url, nf, mf, yr in PRECINCTS:
        try:
            u = layer_url(url); meta = get(u, f="json"); feats = features(u)
            rows = [f["attributes"] for f in feats]
            nf = nf or num_field(meta.get("fields", []), rows, None)
            if not mf:
                mf = next((f["name"] for f in meta.get("fields", []) if re.search(r"name|label", f["name"], re.I) and f["name"] != nf), None)
            groups, names = {}, {}
            for f in feats:
                a = f["attributes"]; m = re.search(r"\d+", str(a.get(nf) or ""))
                if not m: continue
                n = int(m.group())   # precinct parts (5.2, 5.3) join into precinct 5
                groups.setdefault(n, []).extend(polys(f.get("geometry") or {}))
                if mf and a.get(mf): names.setdefault(n, str(a[mf]).strip())
            for n, ps in sorted(groups.items()):
                g, rings = rings_of(unary_union(ps), 0.00015)
                if g.is_empty: continue
                nm = names.get(n, "")
                pr["d"].append({"county": county, "n": n, "name": (nm.title() if nm.isupper() else nm) if not re.fullmatch(r"[\d.\s-]*", nm) else "", "bb": [round(v, 4) for v in g.bounds], "r": rings})
            pr["sources"].append({"county": county, "url": url, "year": yr, "count": len(groups)})
            print("precincts", county, nf, mf, len(groups))
        except Exception as e:
            print("FAILED precincts", county, e, file=sys.stderr)
    if pr["d"]: json.dump(pr, open("data/precincts.json", "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
