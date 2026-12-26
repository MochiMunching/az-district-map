"""District, county and city outlines, and how they overlap.

Lines: Census TIGER/Line 2026 (120th Congress and 2026 state legislative districts), clipped to the shoreline with the Census
cartographic state outline and simplified with mapshaper so neighbours keep sharing the same edge.
"""
import csv, json, re, subprocess
from collections import defaultdict
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
from util import cached, unzip, CACHE

G = "https://www2.census.gov/geo/tiger/"


def mapshaper(*a): subprocess.run(["npx", "-y", "mapshaper@0.6.102", *map(str, a)], check=True)


def build(st, cfg, out):
    f = cfg["fips"]; land = CACHE / f"{st}_land.shp"
    if not land.exists(): mapshaper("-i", unzip(G + "GENZ2025/shp/cb_2025_us_state_500k.zip"), "-filter", f'STATEFP=="{f}"', "-o", land)
    layers = {}
    for lv in cfg["levels"]:
        i = lv["id"]; p = CACHE / f"{st}_{i}.json"
        if i == "co":
            src, flt, tidy = unzip(G + "GENZ2025/shp/cb_2025_us_county_500k.zip"), f'STATEFP=="{f}"', "k=NAME,a=ALAND,full=NAMELSAD,g=GEOID"
        else:
            t = lv["tiger"]; src = unzip(f"{G}TIGER2026/{'CD' if t == 'cd120' else t.upper()}/tl_2026_{f}_{t}.zip")
            code = {"cd120": "CD120FP", "sldu": "SLDUST", "sldl": "SLDLST"}[t]; flt = f'!/^Z+$/.test({code})'; tidy = f'k={code}.replace(/^0+/,"")||"At-large",a=ALAND'
        mapshaper("-i", src, "-filter", flt, *(["-clip", land] if i != "co" else []), "-simplify", "weighted", *(["variable", "interval=Math.min(700, Math.max(25, Math.sqrt(this.area) / 300))"] if cfg.get("wrap") else [f"interval={cfg.get('interval', 90)}"]), "keep-shapes", "-filter-islands", f"min-area={3 if cfg.get('wrap') else 0.15}km2", "remove-empty", "-clean",
                  "-each", tidy, "-filter-fields", "k,a,full,g" if i == "co" else "k,a", "-o", "precision=0.0001", "format=geojson", "force", p)
        layers[i] = json.load(open(p))["features"]
        assert len(layers[i]) == lv["n"], (st, i, len(layers[i]))
    p = CACHE / f"{st}_city.json"
    mapshaper("-i", unzip(f"{G}GENZ2025/shp/cb_2025_{f}_place_500k.zip"), "-filter", 'LSAD!="57"' if cfg.get("lsad", 0) is None else f'{json.dumps(cfg.get("lsad", ["25", "43", "47"]))}.includes(LSAD)', "-simplify", "weighted", "interval=60", "keep-shapes", "-clean",
              "-each", "k=NAME,a=ALAND,g=GEOID", "-filter-fields", "k,a,g", "-o", "precision=0.0001", "format=geojson", "force", p)
    layers["city"] = json.load(open(p))["features"]
    names = [x["properties"]["k"] for x in layers["city"]]; twice = {k for k in names if names.count(k) > 1}
    for x in layers["city"]:
        if x["properties"]["k"] in twice: x["properties"]["k"] += f" ({x['properties']['g'][2:]})"
    if twice:
        cs = {x["properties"]["NAME"] if "NAME" in x["properties"] else x["properties"]["k"]: shape(x["geometry"]).buffer(0) for x in layers["co"]}
        for x in layers["city"]:
            m = re.match(r"(.*) \((\d+)\)$", x["properties"]["k"])
            if m: pt = shape(x["geometry"]).buffer(0).representative_point(); x["properties"]["k"] = f"{m.group(1)} ({min(cs, key=lambda c: cs[c].distance(pt))} County)"
    if twice: print("  places sharing a name:", twice)
    fips_co = {}; full = {}
    for x in layers["co"]:
        q = x["properties"]; fips_co[q.pop("g")[2:]] = q["k"]; u = q.pop("full")
        if u != q["k"] + " County": full[q["k"]] = u
    if cfg.get("wrap"):   # Alaska crosses 180 degrees: keep the far Aleutians next to the rest
        def shift(c): return [shift(q) for q in c] if isinstance(c[0], list) else [round(c[0] - 360, 4) if c[0] > 0 else c[0], c[1]]
        for L in layers.values():
            for x in L: x["geometry"]["coordinates"] = shift(x["geometry"]["coordinates"])

    shp = {i: {x["properties"]["k"]: shape(x["geometry"]).buffer(0) for x in L} for i, L in layers.items()}
    for i, L in layers.items():
        for x in L:
            g = shp[i][x["properties"]["k"]]; big = max(getattr(g, "geoms", [g]), key=lambda q: q.area); c = big.representative_point() if not big.contains(big.centroid) else big.centroid
            x["properties"].update(lbl=[round(c.y, 4), round(c.x, 4)], sqmi=round(x["properties"].pop("a") / 2589988.11, 2 if i == "city" else 1))

    # block-group population centers place each census tract's people in districts
    bg = [(r["STATEFP"] + r["COUNTYFP"] + r["TRACTCE"], int(r["POPULATION"]), Point(float(r["LONGITUDE"]) - (360 if cfg.get("wrap") and float(r["LONGITUDE"]) > 0 else 0), float(r["LATITUDE"]))) for r in csv.DictReader(open(cached(f"https://www2.census.gov/geo/docs/reference/cenpop2020/blkgrp/CenPop2020_Mean_BG{f}.txt"), encoding="utf-8-sig"))]
    where = {}   # level -> key of each block group
    for i in [lv["id"] for lv in cfg["levels"]]:
        ks, gs = list(shp[i]), list(shp[i].values()); tree = STRtree(gs)
        w = []
        for _, _, pt in bg:
            h = [j for j in tree.query(pt) if gs[j].covers(pt)]; w.append(ks[h[0]] if h else ks[int(tree.nearest(pt))])
        where[i] = w
    tract = {i: defaultdict(lambda: defaultdict(float)) for i in where}; tp = defaultdict(int)
    for (t, p, _) in bg: tp[t] += p
    for n, (t, p, _) in enumerate(bg):
        for i in where: tract[i][where[i][n]][t] += p / tp[t] if tp[t] else 0
    pop = {i: defaultdict(int) for i in where}; cross = {i: defaultdict(lambda: defaultdict(lambda: defaultdict(int))) for i in where}
    for n, (_, p, _) in enumerate(bg):
        for i in where:
            pop[i][where[i][n]] += p
            for j in where:
                if j != i: cross[i][where[i][n]][j][where[j][n]] += p
    over = {i: {k: {j: [[a, round(v / pop[i][k], 3)] for a, v in sorted(d.items(), key=lambda z: -z[1]) if pop[i][k] and v / pop[i][k] >= .002] for j, d in m.items()} for k, m in cross[i].items()} for i in cross}
    for i in where:   # cities: share of the city's land inside each district
        tree = STRtree(list(shp["city"].values())); cn = list(shp["city"])
        for k, g in shp[i].items():
            L = []
            for j in tree.query(g):
                c = shp["city"][cn[j]]; s = c.intersection(g).area / c.area
                if s >= .01: L.append([cn[j], round(s, 3)])
            over[i].setdefault(k, {})["city"] = sorted(L, key=lambda z: -z[1])
    over["city"] = {c: {i: sorted([[k, s] for k in shp[i] for n, s in over[i][k]["city"] if n == c], key=lambda z: -z[1]) for i in where} for c in cn}
    for i, L in layers.items():
        json.dump({"type": "FeatureCollection", "features": L}, open(out / f"geo_{i}.json", "w"), separators=(",", ":"), ensure_ascii=False)
    json.dump(over, open(out / "overlap.json", "w"), separators=(",", ":"), ensure_ascii=False)
    nest = {}
    if cfg.get("nested"):   # Senate districts made of two House districts each
        for k, g in shp["lower"].items(): u = max(shp["upper"], key=lambda u: shp["upper"][u].intersection(g).area); nest[k] = u; assert shp["upper"][u].intersection(g).area > .88 * g.area, (st, k, u, shp["upper"][u].intersection(g).area / g.area)
        assert all(list(nest.values()).count(u) == 2 for u in shp["upper"]), nest
        nest = {k: None if u in cfg.get("nest_skip", ()) else u for k, u in nest.items()}
    return {"nest": nest, "fips_co": fips_co, "full": full, "layers": layers, "tract": tract, "pop20": pop, "over": over, "cross": cross}
