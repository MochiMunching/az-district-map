"""Put the 13 Western states on one map: python scripts/states/region.py

Reads states/<state>/data and writes states/west/data in the same format, so the page's rankings, comparisons and charts work across
state lines. Also writes the API's list of state files."""
import csv, datetime, json, shutil, sys
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, str(Path(__file__).parent))
from config import STATES
ROOT = Path(__file__).resolve().parents[2]; D = ROOT / "states"; W = D / "west/data"
SUM = ("population", "population_latest", "citizens_18_plus", "jobs"); CITY = 5000; TREND = 25000
dump = lambda p, d: json.dump(d, open(p, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)


def key(st, lv, k): return f"{st.upper()}-{'AL' if k == 'At-large' else k}" if lv == "cd" else f"{k}, {st.upper()}"


def main():
    import geo
    from util import CACHE, unzip
    W.mkdir(parents=True, exist_ok=True); st_ = [s for s in STATES if (D / s / "data/stats.json").exists()]; assert len(st_) == 13, st_
    A = {s: {n: json.load(open(D / s / "data" / f"{n}.json", encoding="utf-8")) for n in ("stats", "trends", "elections", "members", "overlap", "config", *(f"geo_{l}" for l in ("cd", "city", "co")))} for s in st_}; nm = {s: STATES[s]["name"] for s in st_}
    cat = {}
    for s in st_:
        for c in A[s]["stats"]["catalog"]:
            if c["topic"] != "Voting" or c["id"] in ("margin_pres24", "turnout_2024_pct"): cat.setdefault(c["id"], []).append(c)
    cat = [{**max(L, key=lambda c: c["period"]), **({"source": "State election results"} if L[0]["topic"] == "Voting" else {})} for L in cat.values()]; cat = [{**c, "source": "State election results; adult citizens from the Census"} if c["id"] == "turnout_2024_pct" else c for c in cat]; ids = [c["id"] for c in cat]
    row = lambda s, v: (lambda ix: [v[ix[i]] if i in ix else None for i in ids])({c["id"]: n for n, c in enumerate(A[s]["stats"]["catalog"])})
    val = {l: {} for l in ("st", "co", "cd", "city")}; big = set(); p = ids.index("population")
    for s in st_:
        T = A[s]["stats"]; val["st"][nm[s]] = [T["state"].get(i) for i in ids]
        for l in ("co", "cd", "city"):
            for k, v in T["values"][l].items():
                r = row(s, v)
                if l != "city" or (r[p] or 0) >= CITY: val[l][key(s, l, k)] = r
    con = {s: next(c for c in A[s]["elections"]["contests"] if c["id"] == "pres24") for s in st_}; three = lambda v: [v[0], v[1], sum(v[2:])]; tot = [sum(three(con[s]["total"])[j] for s in st_) for j in range(3)]
    whole = {i: sum(v[ids.index(i)] for v in val["st"].values()) if i in SUM else None for i in ids}; area = sum(f["properties"]["sqmi"] for s in st_ for f in A[s]["geo_co"]["features"])
    whole.update(margin_pres24=round(100 * (tot[0] - tot[1]) / sum(tot), 1), people_per_sq_mi=round(whole["population"] / area, 1), turnout_2024_pct=round(100 * sum(tot) / whole["citizens_18_plus"], 1))
    base = sum(v[ids.index("population_latest")] / (1 + v[ids.index("population_growth_pct")] / 100) for v in val["st"].values()); whole["population_growth_pct"] = round(100 * (whole["population_latest"] / base - 1), 1)
    dump(W / "stats.json", {"generated": datetime.date.today().isoformat(), "catalog": cat, "state": whole, "values": val, "tract_check": A["ca"]["stats"]["tract_check"]})
    tr = {"st": {nm[s]: A[s]["trends"]["state"] for s in st_}, "co": {key(s, "co", k): v for s in st_ for k, v in A[s]["trends"]["co"].items()}, "city": {q: v for s in st_ for k, v in A[s]["trends"]["city"].items() if (q := key(s, "city", k)) in val["city"] and val["city"][q][p] >= TREND}, "state": {}}
    dump(W / "trends.json", tr)
    v = {l: {} for l in ("st", "co", "cd")}
    for s in st_:
        v["st"][nm[s]] = three(con[s]["total"])
        for l in ("co", "cd"): v[l].update({key(s, l, k): three(x) for k, x in con[s]["v"].get(l, {}).items()})
    dump(W / "elections.json", {"contests": [{"id": "pres24", "name": "President", "year": 2024, "cands": [["Kamala Harris", "D"], ["Donald Trump", "R"], ["Others", ""]], "v": v, "total": tot, "note": "Alaska reports no results by borough. California's and Utah's congressional districts were redrawn for 2026, so the 2024 vote isn't shown for them."}],
         "races": {"cd": {key(s, "cd", k): L for s in st_ for k, L in A[s]["elections"]["races"].get("cd", {}).items()}}, "sources": [[f"{nm[s]}: {A[s]['elections']['sources'][-1][0]}", A[s]["elections"]["sources"][-1][1]] for s in st_]})
    M = {s: A[s]["members"] for s in st_}; dump(W / "members.json", {"districts": {"cd": {key(s, "cd", k): L for s in st_ for k, L in M[s]["districts"]["cd"].items()}, "st": {nm[s]: M[s].get("officials", []) + [{**m, "post": "U.S. senator"} for m in M[s]["senators"]] for s in st_}}, "senators": [], "officials": [], "as_of": min(M[s]["as_of"] for s in st_)})
    ov = {l: {} for l in ("st", "co", "cd", "city")}; pop = lambda l, k: val[l][k][p] or 0
    for s in st_:
        n = nm[s]; total = sum(pop("co", key(s, "co", k)) for k in A[s]["stats"]["values"]["co"]); tc = sum(pop("cd", key(s, "cd", k)) for k in A[s]["stats"]["values"]["cd"])
        ov["st"][n] = {"cd": [[q, round(pop("cd", q) / tc, 3)] for q in sorted((key(s, "cd", k) for k in A[s]["stats"]["values"]["cd"]), key=lambda q: (len(q), q))], "co": sorted([[q := key(s, "co", k), round(pop("co", q) / total, 4)] for k in A[s]["stats"]["values"]["co"]], key=lambda x: -x[1])}
        for l in ("co", "cd", "city"):
            for k, m in A[s]["overlap"][l].items():
                q = key(s, l, k)
                if q in val[l]: ov[l][q] = {"st": [[n, 1]], **{j: [[y, x[1]] for x in m[j] if (y := key(s, j, x[0])) in val[j]] for j in ("co", "cd", "city") if j in m}}
    dump(W / "overlap.json", ov)
    names = {"co": {key(s, "co", k): f"{A[s]['config'].get('full', {}).get(k, k + ' County')}, {s.upper()}" for s in st_ for k in A[s]["stats"]["values"]["co"]}, "cd": {key(s, "cd", k): f"{nm[s]} at-large district" if k == "At-large" else f"{nm[s]} District {k}" for s in st_ for k in A[s]["stats"]["values"]["cd"]}}
    cfg = {"id": "west", "name": "The West", "region": True, "whole": "West", "wrap": True, "tz": "auto", "codes": [s.upper() for s in st_], "state_names": {nm[s]: s for s in st_}, "view": [[31.2, -124.9], [49.1, -102]], "max": [[17, -190], [72, -100]], "names": names, "seated": False,
           "city": {"name": "City", "plural": f"Cities of {CITY:,} people or more", "button": "Cities"},
           "levels": [{"id": "st", "name": "State", "plural": "States", "short": "", "n": 13}, {"id": "cd", "name": "Congressional District", "plural": "Congressional districts", "short": "", "n": len(val["cd"]), "chamber": "U.S. House", "title": "U.S. representative"}, {"id": "co", "name": "County", "plural": "Counties", "short": "", "n": len(val["co"])}],
           "notes": ["The 13 states the Census Bureau counts as the West. Alaska and Hawaii lie outside the opening view: zoom out, or choose them in the list below.", "Alaska's boroughs and census areas are listed with counties."]}
    dump(W / "config.json", cfg)
    # outlines: coarser than the state maps, with neighbors still sharing edges
    f = json.dumps([STATES[s]["fips"] for s in st_]); fp = {STATES[s]["fips"]: s for s in st_}; shift = lambda c: [shift(x) for x in c] if isinstance(c[0], list) else [round(c[0] - 360, 3) if c[0] > 0 else round(c[0], 3), round(c[1], 3)]; G = {}
    for l, src, flt, keep, iv in (("st", "state", f"{f}.includes(STATEFP)", "STATEFP,NAME", 900), ("co", "county", f"{f}.includes(STATEFP)", "STATEFP,NAME", 500)):
        q = CACHE / f"west_{l}.json"; geo.mapshaper("-i", unzip(f"{geo.G}GENZ2025/shp/cb_2025_us_{src}_500k.zip"), "-filter", flt, "-simplify", "weighted", f"interval={iv}", "keep-shapes", "-filter-islands", "min-area=4km2", "-clean", "-filter-fields", keep, "-o", "precision=0.001", "format=geojson", "force", q); G[l] = json.load(open(q))["features"]
    cds = CACHE / "west_cd_in.json"; dump(cds, {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": x["geometry"], "properties": {"k": key(s, "cd", x["properties"]["k"]), "sqmi": x["properties"]["sqmi"], "lat": x["properties"]["lbl"][0], "lon": x["properties"]["lbl"][1]}} for s in st_ for x in A[s]["geo_cd"]["features"]]})
    q = CACHE / "west_cd.json"; geo.mapshaper("-i", cds, "-simplify", "weighted", "variable", "interval=Math.min(700, Math.max(80, Math.sqrt(this.area) / 200))", "keep-shapes", "-o", "precision=0.001", "format=geojson", "force", q); G["cd"] = json.load(open(q))["features"]
    lbl = {key(s, "co", x["properties"]["k"]): x["properties"] for s in st_ for x in A[s]["geo_co"]["features"]}; from shapely.geometry import shape
    for l in G:
        for x in G[l]:
            o = x["properties"]; x["geometry"]["coordinates"] = shift(x["geometry"]["coordinates"])
            if l == "cd": x["properties"] = {"k": o["k"], "sqmi": o["sqmi"], "lbl": [o["lat"], o["lon"]]}
            elif l == "co": k = key(fp[o["STATEFP"]], "co", o["NAME"]); x["properties"] = {"k": k, "sqmi": lbl[k]["sqmi"], "lbl": lbl[k]["lbl"]}
            else: g = max(getattr(shape(x["geometry"]).buffer(0), "geoms", [shape(x["geometry"])]), key=lambda z: z.area); c = g.centroid if g.contains(g.centroid) else g.representative_point(); x["properties"] = {"k": o["NAME"], "sqmi": round(sum(z["properties"]["sqmi"] for z in A[fp[o["STATEFP"]]]["geo_co"]["features"])), "lbl": [round(c.y, 3), round(c.x, 3)]}
    G["city"] = [{"type": "Feature", "geometry": x["geometry"], "properties": {"k": q, "sqmi": x["properties"]["sqmi"], "lbl": x["properties"]["lbl"]}} for s in st_ for x in A[s]["geo_city"]["features"] if (q := key(s, "city", x["properties"]["k"])) in val["city"]]
    for l in G: dump(W / f"geo_{l}.json", {"type": "FeatureCollection", "features": G[l]})
    c = W / "csv"; shutil.rmtree(c, ignore_errors=True); c.mkdir()
    for l, n in (("st", "states"), ("co", "counties"), ("cd", "congressional"), ("city", "cities")):
        with open(c / f"{n}.csv", "w", newline="", encoding="utf-8") as h: w = csv.writer(h); w.writerow(["place", *ids]); w.writerows([k, *x] for k, x in val[l].items())
    print("west", {l: len(x) for l, x in val.items()}, "statistics", len(ids), {l: (W / f"geo_{l}.json").stat().st_size // 1024 for l in G}, "KB"); api(nm)


def api(nm):
    """api/v1/states/: a catalog and file list for each state. The files themselves are the ones the map uses."""
    B = "https://mochimunching.github.io/az-district-map/states/"; O = ROOT / "api/v1/states"; shutil.rmtree(O, ignore_errors=True); O.mkdir(parents=True); L = []
    for s in [*sorted((x for x in nm if x != "az"), key=nm.get), "west"]:
        T = json.load(open(D / s / "data/stats.json", encoding="utf-8")); C = json.load(open(D / s / "data/config.json", encoding="utf-8")); n = C["name"]; u = f"{B}{s}/data/"
        tables = [{"level": f.stem, "csv": f"{u}csv/{f.name}", "places": sum(1 for _ in open(f, encoding="utf-8")) - 1} for f in sorted((D / s / "data/csv").glob("*.csv"))]
        json.dump({"id": s, "name": n, "generated": T["generated"], "map": f"{B}?s={s}", "values": {c["id"]: T["state"].get(c["id"]) for c in T["catalog"]}, "indicators": T["catalog"], "tables": tables, "files": {"elections": u + "elections.json", "members": u + "members.json", "changes_over_time": u + "trends.json", "drought_snow_reservoirs_tribal_lands": u + "env.json", "district_overlap": u + "overlap.json", **{n: u + f for n, f in (("voters_turnout_property_taxes", "depth.json"), ("hearings_committees", "hearings.json")) if (D / s / "data" / f).exists()}, "outlines": [f"{u}geo_{l}.json" for l in [x["id"] for x in C["levels"]] + ["city"]]}}, open(O / f"{s}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        L.append({"id": s, "name": n, "url": f"https://mochimunching.github.io/az-district-map/api/v1/states/{s}.json", "indicators": len(T["catalog"]), "places": sum(t["places"] for t in tables)})
    json.dump({"description": "Statistics, elections, members and outlines for the other Western states, and for the whole West. Arizona's files are elsewhere in this API.", "states": L}, open(O / "index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__": main()
