"""Outlines for the national map.

Writes one vector tile archive per level (us/tiles/<level>.pmtiles) and a small index per level (names, centers, extents).
A tile holds only shapes and a row number, so the same tiles serve every statistic, and the browser downloads just what is in view."""
import csv, hashlib, json, re, subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from shapely import STRtree
from shapely.geometry import shape, Point
from common import *
from util import cached, unzip


def mapshaper(*a):
    r = subprocess.run(["npx", "-y", "mapshaper@0.6.102", *map(str, a)], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-600:])


def features(lv, detail):
    """GeoJSON features with g (GEOID), n (name) and a (land area)."""
    clean = ["-simplify", "weighted", f"interval={detail}", "keep-shapes", "-filter-islands", "min-area=0.3km2", "remove-empty", "-clean"]
    tidy = lambda n: ["-each", f"g=GEOID,n={n},a=ALAND", "-filter-fields", "g,n,a", "-o", "precision=0.00001", "format=geojson", "force"]; keep = json.dumps(list(STATES))
    if lv in ("st", "co", "city"):
        src = unzip(f"{G}GENZ2025/shp/cb_2025_us_{ {'st': 'state', 'co': 'county', 'city': 'place'}[lv]}_500k.zip"); p = TMP / f"{lv}.json"
        if not p.exists(): mapshaper("-i", src, "-filter", f"{keep}.includes(STATEFP)", *clean, *tidy("NAMELSAD" if lv == "co" else "NAME"), p)
        return json.load(open(p))["features"]
    t = {"cd": "cd120", "upper": "sldu", "lower": "sldl"}[lv]; code = {"cd": "CD120FP", "upper": "SLDUST", "lower": "SLDLST"}[lv]
    def one(f):
        p = TMP / f"{lv}_{f}.json"; land = TMP / f"land_{f}.shp"
        if not p.exists():
            if not land.exists(): mapshaper("-i", unzip(G + "GENZ2025/shp/cb_2025_us_state_500k.zip"), "-filter", f'STATEFP=="{f}"', "-o", land)
            mapshaper("-i", unzip(f"{G}TIGER2026/{'CD' if lv == 'cd' else t.upper()}/tl_2026_{f}_{t}.zip"), "-filter", f"!/^Z+$/.test({code})", "-clip", land, *clean, *tidy("NAMELSAD"), p)
        return json.load(open(p))["features"]
    unzip(G + "GENZ2025/shp/cb_2025_us_state_500k.zip")
    with ThreadPoolExecutor(4) as ex: return [x for L in ex.map(one, [f for f in STATES if not (lv == "lower" and f in ("11", "31"))]) for x in L]


def shift(g):   # keeps the far Aleutians beside the rest of Alaska
    from shapely.ops import transform
    return transform(lambda x, y, z=None: ([v - 360 if v > 0 else v for v in x], y), g)


def groups():
    """Census block groups: tract, 2020 people and center."""
    for f in STATES:
        for r in csv.DictReader(open(cached(f"https://www2.census.gov/geo/docs/reference/cenpop2020/blkgrp/CenPop2020_Mean_BG{f}.txt"), encoding="utf-8-sig")):
            lon = float(r["LONGITUDE"]); yield f, tract(r["STATEFP"] + r["COUNTYFP"] + r["TRACTCE"]), int(r["POPULATION"]), Point(lon - 360 if lon > 0 else lon, float(r["LATITUDE"]))


def assign(shp, bg):
    """The district each block group sits in, state by state."""
    by = defaultdict(list); out = [None] * len(bg)
    for g in shp: by[g[:2]].append(g)
    T = {f: (ks, STRtree([shp[k] for k in ks])) for f, ks in by.items()}
    for n, (f, _, _, pt) in enumerate(bg):
        if f in T: ks, t = T[f]; h = t.query(pt, predicate="within"); out[n] = ks[int(h[0]) if len(h) else int(t.nearest(pt))]
    return out


def old_lines():
    """The lines the newest Census survey tables use, to find districts that have changed since."""
    out = {}
    for lv, n, c in (("cd", "cd119", "CD119FP"), ("upper", "sldu", "SLDUST"), ("lower", "sldl", "SLDLST")):
        p = TMP / f"old_{lv}.json"
        if not p.exists(): mapshaper("-i", unzip(f"{G}GENZ2024/shp/cb_2024_us_{n}_500k.zip"), "-filter", f"{json.dumps(list(STATES))}.includes(STATEFP) && !/^Z+$/.test({c})", "-filter-fields", "GEOID", "-o", "precision=0.0001", "format=geojson", "force", p)
        out[lv] = {x["properties"]["GEOID"]: shift(shape(x["geometry"]).buffer(0)) for x in json.load(open(p))["features"]}
    return out


def build(population):
    """population(level, geoid) decides which cities are large enough."""
    (OUT.parent / "tiles").mkdir(parents=True, exist_ok=True); shp = {}; idx = {}
    hp = OUT.parent / "tiles/made-from.json"; made = json.load(open(hp)) if hp.exists() else {}
    for lv, _, _, _, (z0, z1), detail in LEVELS:
        F = features(lv, detail)
        if lv == "city": F = [x for x in F if (population("city", x["properties"]["g"]) or 0) >= CITY_MIN]
        F.sort(key=lambda x: x["properties"]["g"]); shp[lv] = {}; I = {"g": [], "n": [], "lon": [], "lat": [], "box": [], "sqmi": []}
        with open(TMP / f"{lv}.ndjson", "w") as h:
            for i, x in enumerate(F):
                q = x["properties"]; g = shift(shape(x["geometry"]).buffer(0)); shp[lv][q["g"]] = g; big = max(getattr(g, "geoms", [g]), key=lambda z: z.area); c = big.centroid if big.contains(big.centroid) else big.representative_point()
                I["g"].append(q["g"]); I["n"].append(q["n"]); I["lon"].append(round(c.x, 3)); I["lat"].append(round(c.y, 3)); I["box"].append([round(v, 2) for v in g.bounds]); I["sqmi"].append(round(q["a"] / 2589988.11, 2 if q["a"] < 5e7 else 1))
                h.write(json.dumps({"type": "Feature", "id": i, "properties": {}, "geometry": x["geometry"]}, separators=(",", ":")) + "\n")
        idx[lv] = I; o = OUT.parent / "tiles" / f"{lv}.pmtiles"
        mark = hashlib.sha1((TMP / f"{lv}.ndjson").read_bytes()).hexdigest()
        if made.get(lv) == mark and o.exists(): print(lv, len(F), "outlines unchanged"); continue   # the large files are rewritten only when a line moves
        made[lv] = mark
        subprocess.run(["tippecanoe", "-q", "--force", "-o", str(o), "-l", "a", "-Z", str(z0), "-z", str(z1), "--no-tiny-polygon-reduction", "--no-feature-limit", "--no-tile-size-limit", "--no-simplification-of-shared-nodes", "--simplification=4", "--low-detail=11", "--buffer=2", "-n", lv, "-A", "U.S. Census Bureau", str(TMP / f"{lv}.ndjson")], check=True)
        print(lv, len(F), o.stat().st_size // 1024, "KB of tiles", flush=True)
    json.dump(made, open(hp, "w"), indent=1); names = idx["city"]["n"]; st = [g[:2] for g in idx["city"]["g"]]; seen = defaultdict(int)
    for a in zip(names, st): seen[a] += 1
    bg = list(groups()); where = {lv: assign(shp[lv], bg) for lv in ("cd", "co", "upper", "lower")}; cn = dict(zip(idx["co"]["g"], idx["co"]["n"]))
    if any(v > 1 for v in seen.values()):
        t = STRtree(list(shp["co"].values())); ks = list(shp["co"])
        for i, a in enumerate(zip(list(names), st)):
            if seen[a] > 1: names[i] += f" ({cn[ks[int(t.nearest(Point(idx['city']['lon'][i], idx['city']['lat'][i])))]]})"
    # tract weights, overlaps by people, and which districts have new lines
    tp = defaultdict(int); w = {lv: defaultdict(lambda: defaultdict(float)) for lv in where}; pop = {lv: defaultdict(int) for lv in where}; cross = defaultdict(int)
    for _, t, p, _ in bg: tp[t] += p
    for n, (_, t, p, _) in enumerate(bg):
        for lv in where:
            k = where[lv][n]
            if k is None: continue
            pop[lv][k] += p
            if tp[t]: w[lv][k][t] += p / tp[t]
            for j in where:
                if j != lv and where[j][n]: cross[lv, k, j, where[j][n]] += p
    over = {lv: defaultdict(lambda: defaultdict(list)) for lv in where}
    for (lv, k, j, q), v in cross.items():
        if pop[lv][k] and v / pop[lv][k] >= .01: over[lv][k][j].append([q, round(v / pop[lv][k], 2)])
    changed = {}
    for lv, S in old_lines().items():
        a = assign(S, bg); same = defaultdict(int); was = defaultdict(int)
        for n, (_, _, p, _) in enumerate(bg):
            if a[n]: was[a[n]] += p
            if a[n] and a[n] == where[lv][n]: same[a[n]] += p
        kept = {k: same[k] / max(pop[lv][k], was[k], 1) for k in shp[lv]}; low = defaultdict(lambda: 1)   # a few block groups always fall on the other side of a simplified line
        for k, v in kept.items():
            if pop[lv][k]: low[k[:2]] = min(low[k[:2]], v)
        changed[lv] = {k for k, v in kept.items() if pop[lv][k] and v < .97 and low[k[:2]] < .75}
        print("   least kept", lv, {STATES[f][0]: round(v, 2) for f, v in sorted(low.items(), key=lambda x: x[1]) if v < .95})
        print("new lines", lv, len(changed[lv]), sorted({STATES[k[:2]][0] for k in changed[lv]}), flush=True)
    return idx, w, over, changed
