"""Build the detailed AZ district map layers from the IRC official KMZ maps and supporting data.

Outputs (in out/data/): ld.json, cd.json, counties.json, cities.json, tribal.json, roads.json, centers.json
"""
import html, json, re, zipfile, sys
from pathlib import Path
import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry import Polygon, MultiPolygon, mapping
from shapely.validation import make_valid

SRC = Path("/home/claude/src/data")
OUT = Path("/home/claude/build/out/data"); OUT.mkdir(parents=True, exist_ok=True)
EQ = "EPSG:26912"   # NAD83 / UTM 12N, metres, for areas
TOL_DIST = 12       # metres: simplification for district boundaries
FIELDS = {          # IRC field -> output key
    "POPULATION": "pop", "TARGET_DEV": "dev", "TARGET_DEV_P": "dev_p",
    "TOTAL18": "vap", "ST1519_M2_": "cvap",
    "OMB_LATINO_P": "latino", "OMB_NH_WHT_P": "white", "OMB_BLK_P": "black",
    "OMB_ASNPI_P": "asian", "OMB_NATIVE_P": "native",
    "ST1519_M21_P": "cvap_latino", "ST1519_M22_P": "cvap_white", "ST1519_M23_P": "cvap_black",
    "ST1519_M24_P": "cvap_native", "ST1519_M25_P": "cvap_asian",
    "CompDemVotes_P": "comp_d", "CompRepVotes_P": "comp_r",
    "Pres2020_DEM_P": "pres20", "Sen2020_DEM_P": "sen20", "Gov2018_DEM_P": "gov18",
    "Sen2018_DEM_P": "sen18", "Pres2016_DEM_P": "pres16",
}

def read_kmz(path):
    with zipfile.ZipFile(path) as z:
        t = z.read([n for n in z.namelist() if n.endswith(".kml")][0]).decode("utf-8", "ignore")
    rows = []
    for pm in re.findall(r"<Placemark.*?</Placemark>", t, re.S):
        num = int(re.search(r"<name>\s*District\s*(\d+)", pm).group(1))
        desc = html.unescape(re.search(r"<description>(.*?)</description>", pm, re.S).group(1))
        attrs = dict(re.findall(r"<td>(.*?)</td><td>(.*?)</td>", desc))
        polys = []
        for poly in re.findall(r"<Polygon.*?</Polygon>", pm, re.S):
            rings = []
            for tag in ("outerBoundaryIs", "innerBoundaryIs"):
                for blk in re.findall(rf"<{tag}.*?</{tag}>", poly, re.S):
                    c = re.search(r"<coordinates>(.*?)</coordinates>", blk, re.S).group(1)
                    rings.append([tuple(map(float, p.split(",")[:2])) for p in c.split()])
            polys.append(Polygon(rings[0], rings[1:]))
        geom = make_valid(MultiPolygon(polys) if len(polys) > 1 else polys[0])
        row = {"district": num, "geometry": geom}
        for k, v in FIELDS.items():
            val = float(attrs[k]); row[v] = int(val) if k in ("POPULATION", "TARGET_DEV", "TOTAL18", "ST1519_M2_") else val
        rows.append(row)
    return gpd.GeoDataFrame(rows, crs="EPSG:4326").sort_values("district").reset_index(drop=True)

def simplify_coverage(gdf, tol_m):
    """Simplify shared borders together so neighbouring districts never gap or overlap."""
    g = gdf.to_crs(EQ)
    g["geometry"] = shapely.coverage_simplify(g.geometry.values, tol_m)
    return g.to_crs("EPSG:4326")

def rnd(geom, nd=5):
    return shapely.set_precision(geom, 10 ** -nd) if geom is not None else geom

def overlaps(a, b, key_a, key_b, min_share=0.005):
    """Share of each feature in a that lies in each feature in b (equal-area)."""
    A, B = a.to_crs(EQ), b.to_crs(EQ)
    A["_area"] = A.area
    B = B[[key_b, "geometry"]].rename(columns={key_b: "_b"})
    inter = gpd.overlay(A[[key_a, "_area", "geometry"]], B, how="intersection", keep_geom_type=True)
    inter = inter.rename(columns={"_b": key_b if key_b != key_a else "other"})
    inter["share"] = inter.area / inter["_area"]
    inter["sqmi"] = inter.area / 2_589_988.11
    inter = inter[inter.share >= min_share]
    out = {}
    for k, grp in inter.groupby(key_a):
        out[k] = grp.sort_values("share", ascending=False)
    return out

def write(name, gdf, props):
    feats = []
    for _, r in gdf.iterrows():
        feats.append({"type": "Feature", "properties": {p: r[p] for p in props},
                      "geometry": mapping(rnd(r.geometry))})
    s = json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":"), default=lambda o: o.item() if hasattr(o, "item") else str(o))
    (OUT / f"{name}.json").write_text(s)
    print(f"{name}: {len(feats)} features, {len(s)/1024:.0f} KB")

# ---------- districts ----------
ld_full = read_kmz(SRC / "boundaries/Approved_Official_Legislative_Map.kmz")
cd_full = read_kmz(SRC / "boundaries/Approved_Official_Congressional_Map.kmz")
state = ld_full.to_crs(EQ).union_all().buffer(0)
print("LD pop", ld_full["pop"].sum(), "CD pop", cd_full["pop"].sum())

# ---------- counties (Natural Earth 10m, clipped to the IRC state outline) ----------
co = gpd.read_file("/home/claude/ne/10m_cultural/ne_10m_admin_2_counties.shp")
co = co[co["REGION"] == "AZ"][["NAME", "geometry"]].rename(columns={"NAME": "name"}).to_crs(EQ)
co["geometry"] = co.geometry.intersection(state)
co = co.to_crs("EPSG:4326")
assert len(co) == 15, len(co)

# ---------- cities (AZ State Land Dept incorporated boundaries, 2017) ----------
ci = gpd.read_file(next(Path("/home/claude/cities").glob("*.shp"))).to_crs(EQ)
ci["geometry"] = ci.geometry.buffer(0)
ci = ci.dissolve(by="NAME", aggfunc={"POP": "first", "INC": "first"}).reset_index()
ci["name"] = ci["NAME"].str.title().str.replace("Mcnary", "McNary")
ci["pop"] = ci["POP"].astype(int); ci["inc"] = ci["INC"].astype(int)
ci["geometry"] = ci.geometry.simplify(15)
ci = ci.to_crs("EPSG:4326")

# ---------- tribal lands (ASLD 2015 land ownership: Indian Lands) ----------
tr = gpd.read_file(next(Path("/home/claude/x/a__2015_Arizona_Native_American_Land").glob("*.shp")))
tr = tr[tr["CATEGORY"] == "Indian Lands"].copy()
tr["name"] = (tr["DESC_"].fillna("Tribal land").str.replace(r"\s+", " ", regex=True).str.strip()
              .str.replace(r"\bRes\.?$", "Reservation", regex=True).str.replace(r"\bInd\.?\b", "Indian", regex=True))
tr = tr.to_crs(EQ); tr["geometry"] = tr.geometry.buffer(0)
NAMES = {"Tohono Indian Reservation": "Tohono O'odham Nation", "White Mtn Apache Indian Reservation": "Fort Apache Reservation (White Mountain Apache)",
         "Fort-Mohave Indian Reservation": "Fort Mojave Indian Reservation", "Navajo Indian Reservation": "Navajo Nation",
         "Pascua Yaqui Reservation": "Pascua Yaqui Reservation", "San Carlos Indian Reservation": "San Carlos Apache Reservation",
         "Indian Allotments": "Indian allotments", "Hopi Trust Land": "Hopi trust land"}
tr = tr[~tr["name"].str.contains(r"N\.M", regex=True)]
tr["name"] = tr["name"].replace(NAMES)
tr = tr.dissolve(by="name").reset_index()[["name", "geometry"]]
tr["geometry"] = tr.geometry.intersection(state).simplify(40)
tr = tr[~tr.geometry.is_empty]
tr["sqmi"] = (tr.area / 2_589_988.11).round(0).astype(int)
tr = tr[tr.sqmi >= 1].to_crs("EPSG:4326")

# ---------- roads (Natural Earth 10m major + secondary highways in AZ) ----------
rd = gpd.read_file("/home/claude/ne/10m_cultural/ne_10m_roads.shp", bbox=(-115.0, 31.2, -108.9, 37.1))
rd = rd[rd["type"].isin(["Major Highway", "Secondary Highway", "Beltway"])].to_crs(EQ)
rd["geometry"] = rd.geometry.intersection(state.buffer(2000))
rd = rd[~rd.geometry.is_empty]
pre = {"Interstate": "I-", "Federal": "US ", "State": "SR "}
rd["label"] = [("Loop " if n in ("101", "202", "303") else pre.get(l, "")) + str(n) for l, n in zip(rd["level"], rd["name"])]
rd["major"] = rd["expressway"].fillna(0).astype(int)
rd = rd.dissolve(by=["label", "major"]).reset_index()
rd["geometry"] = rd.geometry.simplify(60)
rd = rd.to_crs("EPSG:4326")

# ---------- enrichment ----------
leg = json.load(open(SRC / "legislators.json"))
me = json.load(open(SRC / "members_elect.json"))

tr_total = dict(zip(tr["name"], tr["sqmi"]))
def area_sqmi(g): return round(gpd.GeoSeries([g], crs="EPSG:4326").to_crs(EQ).area.iloc[0] / 2_589_988.11)

def enrich(full, level, other, other_key):
    full = full.copy()
    full["sqmi"] = [area_sqmi(g) for g in full.geometry]
    co_ov = overlaps(full, co, "district", "name", 0.01)
    ci_ov = overlaps(ci, full, "name", "district", 0.01)     # share of each CITY inside each district
    tr_ov = overlaps(full, tr, "district", "name", 0.0)
    ot_ov = overlaps(full, other, "district", other_key); other_key = "other"
    city_in = {}
    for cname, grp in ci_ov.items():
        pop = int(ci.loc[ci.name == cname, "pop"].iloc[0])
        for _, r in grp.iterrows():
            city_in.setdefault(int(r["district"]), []).append({"name": cname, "share": round(r.share, 3), "pop": pop})
    info = {}
    for _, r in full.iterrows():
        d = int(r.district)
        rec = {"counties": [{"name": x["name"], "share": round(x.share, 3)} for _, x in co_ov.get(d, pd.DataFrame()).iterrows()],
               "cities": sorted(city_in.get(d, []), key=lambda c: -c["pop"] * c["share"]),
               "tribal": [{"name": x["name"], "sqmi": round(x.sqmi)} for _, x in tr_ov.get(d, pd.DataFrame()).iterrows()
                          if x.sqmi >= 5 or x.sqmi >= 0.25 * tr_total[x["name"]]],
               "overlap": [{"district": int(x[other_key]), "share": round(x.share, 3)} for _, x in ot_ov.get(d, pd.DataFrame()).iterrows()]}
        if level == "ld":
            rec["members"] = [{k: m.get(k) for k in ("name", "chamber", "party", "leadership_title", "email", "phone", "profile_url")}
                              | {"committees": [c["name"] for c in m.get("committees", [])]}
                              for m in leg["members"] if m["district"] == d and m["status"] == "active"]
            rec["elect"] = [{k: m.get(k) for k in ("name", "chamber", "party", "status")} for m in me["members_elect"] if m["district"] == d]
        info[d] = rec
    return full, info

ld_full, ld_info = enrich(ld_full, "ld", cd_full, "district")
cd_full, cd_info = enrich(cd_full, "cd", ld_full, "district")

ld = simplify_coverage(ld_full, TOL_DIST)
cd = simplify_coverage(cd_full, TOL_DIST)
props = ["district", "sqmi"] + list(FIELDS.values())
for gdf, info in ((ld, ld_info), (cd, cd_info)):
    gdf["info"] = [json.dumps(info[int(d)], separators=(",", ":")) for d in gdf.district]
write("ld", ld, props + ["info"])
write("cd", cd, props + ["info"])
write("counties", co, ["name"])
write("cities", ci, ["name", "pop", "inc"])
write("tribal", tr, ["name", "sqmi"])
write("roads", rd, ["label", "major"])
(OUT / "meta.json").write_text(json.dumps({
    "legislators": {"session": leg.get("session_label") or "57th Legislature, 2nd Regular Session (2026)", "retrieved": leg["retrieved"]},
    "members_elect": {"status": me["results_status"]}}))
print("points LD full", sum(len(shapely.get_coordinates(g)) for g in ld_full.geometry), "simplified", sum(len(shapely.get_coordinates(g)) for g in ld.geometry))

# ---------- label points + neighbour-aware colour index ----------
from shapely.ops import polylabel
def labels_and_colors(name, gdf):
    path = OUT / f"{name}.json"; fc = json.loads(path.read_text())
    g = gdf.to_crs(EQ).reset_index(drop=True)
    adj = {i: set() for i in range(len(g))}
    for i in range(len(g)):
        for j in range(i + 1, len(g)):
            if g.geometry[i].buffer(50).intersects(g.geometry[j]): adj[i].add(j); adj[j].add(i)
    color = {}
    for i in sorted(adj, key=lambda k: -len(adj[k])):
        used = {color[j] for j in adj[i] if j in color}
        color[i] = next(c for c in range(8) if c not in used)
    for i, f in enumerate(fc["features"]):
        geom = gdf.geometry.iloc[i]
        big = max(geom.geoms, key=lambda p: p.area) if geom.geom_type == "MultiPolygon" else geom
        p = polylabel(big, tolerance=0.001)
        f["properties"]["lbl"] = [round(p.y, 4), round(p.x, 4)]
        f["properties"]["c"] = color[i]
    path.write_text(json.dumps(fc, separators=(",", ":")))
labels_and_colors("ld", ld); labels_and_colors("cd", cd)
# city label points: ASU/ALRIS city centre points (town centres), falling back to a point inside the boundary
norm = lambda n: re.sub(r"[^a-z]", "", str(n).lower())
cp = gpd.read_file(next(Path("/home/claude/x/cp").rglob("*.shp"))).sort_values("INCORP", ascending=False)
centre = {}
for _, r in cp.iterrows(): centre.setdefault(norm(r["NAME"]), (round(r["LAT_DD"], 4), round(r["LON_DD"], 4)))
fc = json.loads((OUT / "cities.json").read_text())
for f, geom in zip(fc["features"], ci.geometry):
    c = centre.get(norm(f["properties"]["name"]))
    if c is None:
        big = max(geom.geoms, key=lambda p: p.area) if geom.geom_type == "MultiPolygon" else geom
        p = big.representative_point(); c = (round(p.y, 4), round(p.x, 4)); print("fallback point:", f["properties"]["name"])
    f["properties"]["lbl"] = list(c)
(OUT / "cities.json").write_text(json.dumps(fc, separators=(",", ":")))
print("labels + colours done")
