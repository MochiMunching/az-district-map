"""2026 election results for each city and town, from the precinct results (data/precinct_results.json).

Preferred method: each precinct's votes are split between cities by where its residents live (2020 Census block
populations from TIGERweb), so a large rural precinct gives a town only the share of voters who live inside it.
Fallback (if the Census service can't be reached): the precincts whose centre lies inside the city limits (data/cities.json). Covers the ten counties that publish a
precinct map; cities in the other five get no figures. Precincts straddling a boundary are counted wholly on the side of
their centre, so totals are close but not exact. Writes data/city_results.json.
"""
import json
from shapely.geometry import shape, Polygon, MultiPolygon
from shapely.prepared import prep


def polys(r):
    rings = r if isinstance(r[0][0][0], list) else [[x] for x in r]
    return MultiPolygon([Polygon(p[0], p[1:]) for p in rings]).buffer(0)


def block_weights(P, cities):
    """{(county, precinct n): {city: share of the precinct's 2020 population living inside the city}}"""
    import sys, os
    from shapely.geometry import Point
    from shapely.strtree import STRtree
    sys.path.insert(0, os.path.dirname(__file__))
    from taxes import query, TW
    blocks = query(f"{TW}/10", {"where": "STATE='04' AND POP100>0", "outFields": "POP100,CENTLAT,CENTLON,INTPTLAT,INTPTLON", "returnGeometry": "false"})
    pg = [(x["county"], x["n"], polys(x["r"])) for x in P["d"]]
    ptree = STRtree([g for _, _, g in pg]); ctree = STRtree([g for _, g in cities])
    pop = {}; tot = {}
    for b in blocks:
        a = b["attributes"]; y = float(a.get("CENTLAT") or a["INTPTLAT"]); x = float(a.get("CENTLON") or a["INTPTLON"]); w = float(a["POP100"]); pt = Point(x, y)
        hit = [i for i in ptree.query(pt) if pg[i][2].contains(pt)]
        if not hit: continue
        k = pg[hit[0]][:2]; tot[k] = tot.get(k, 0) + w
        c = [i for i in ctree.query(pt) if cities[i][1].contains(pt)]
        if c: d = pop.setdefault(k, {}); n = cities[c[0]][0]; d[n] = d.get(n, 0) + w
    print("blocks:", len(blocks), "precincts with people:", len(tot))
    pp = {}
    for (c, n), v in tot.items(): pp.setdefault(c, {})[str(n)] = round(v)
    json.dump({"source": "2020 Census block populations (TIGERweb) inside each county precinct map's precincts", "c": pp}, open("data/precinct_pop.json", "w"), separators=(",", ":"))
    return {k: {n: v / tot[k] for n, v in d.items()} for k, d in pop.items() if tot.get(k)}


def main():
    P = json.load(open("data/precincts.json")); R = json.load(open("data/precinct_results.json")); C = json.load(open("data/cities.json"))
    cities = [(f["properties"]["name"], prep(shape(f["geometry"]).buffer(0)), shape(f["geometry"]).bounds) for f in C["features"]]
    shapes = {f["properties"]["name"]: shape(f["geometry"]).buffer(0) for f in C["features"]}
    out = {}
    try:
        W = block_weights(P, list(shapes.items()))
    except Exception as e:
        print("block weights unavailable, using precinct centres:", e); W = None
    if W:
        for x in P["d"]:
            res = (R["c"].get(x["county"]) or {}).get(str(x["n"]))
            if not res: continue
            for name, w in W.get((x["county"], x["n"]), {}).items():
                if w < .01: continue
                o = out.setdefault(name, {"v": {}, "t": [0, 0], "n": 0, "county": x["county"], "method": "pop"})
                for k, v in res["v"].items(): o["v"][k] = [a + b * w for a, b in zip(o["v"].get(k, [0, 0, 0]), v)]
                o["t"] = [a + b * w for a, b in zip(o["t"], res.get("t", [0, 0]))]; o["n"] += 1
                o.setdefault("pcts", []).append([x["n"], round(w, 3)])   # precinct number and the share of its residents in the city
                if w < .9: o["split"] = o.get("split", 0) + 1
                if res.get("p24"): o["p24"] = [a + b * w for a, b in zip(o.get("p24", [0, 0, 0, 0]), res["p24"])]
        for o in out.values():
            o["v"] = {k: [round(a) for a in v] for k, v in o["v"].items()}; o["t"] = [round(a) for a in o["t"]]
            if "p24" in o: o["p24"] = [round(a) for a in o["p24"]]
        json.dump({"source": "County precinct maps and 2026 canvass results (OpenElections), split between cities by 2020 Census block population",
                   "method": "pop", "races": R["races"], "cities": out}, open("data/city_results.json", "w"), separators=(",", ":"))
        print(len(out), "cities (population-weighted)"); return
    def add(name, x, res, approx=False):
        o = out.setdefault(name, {"v": {}, "t": [0, 0], "n": 0, "county": x["county"]})
        for k, v in res["v"].items(): o["v"][k] = [a + b for a, b in zip(o["v"].get(k, [0, 0, 0]), v)]
        o["t"] = [a + b for a, b in zip(o["t"], res.get("t", [0, 0]))]; o["n"] += 1
        if res.get("p24"): o["p24"] = [a + b for a, b in zip(o.get("p24", [0, 0, 0, 0]), res["p24"])]
        if approx: o["approx"] = True
    geo = {}
    # counties whose precincts are large and rural: split each precinct between cities by the share of its area inside
    AREA = set()   # area splitting undercounts towns inside big rural precincts; the population method above replaces it
    def add_part(name, x, res, w):
        o = out.setdefault(name, {"v": {}, "t": [0, 0], "n": 0, "county": x["county"], "area_split": True})
        for k, v in res["v"].items(): o["v"][k] = [a + b * w for a, b in zip(o["v"].get(k, [0, 0, 0]), v)]
        o["t"] = [a + b * w for a, b in zip(o["t"], res.get("t", [0, 0]))]; o["n"] += 1
        if res.get("p24"): o["p24"] = [a + b * w for a, b in zip(o.get("p24", [0, 0, 0, 0]), res["p24"])]
    for x in P["d"]:
        res = (R["c"].get(x["county"]) or {}).get(str(x["n"]))
        if not res: continue
        pg = polys(x["r"]); geo[(x["county"], x["n"])] = (pg, res, x)
        if x["county"] in AREA:
            for name, cg in shapes.items():
                if pg.intersects(cg):
                    w = pg.intersection(cg).area / pg.area
                    if w >= .02: add_part(name, x, res, w)
            continue
        pt = pg.representative_point()
        for name, g, bb in cities:
            if bb[0] <= pt.x <= bb[2] and bb[1] <= pt.y <= bb[3] and g.contains(pt):
                add(name, x, res); break
    # towns with no precinct centred inside: use the precincts that hold a large share of the town's area (approximate)
    for name, cg in shapes.items():
        if name in out or cg.area <= 0: continue
        for (cty, n), (pg, res, x) in geo.items():
            if not pg.intersects(cg): continue
            inter = pg.intersection(cg).area
            if inter / cg.area >= .25: add(name, x, res, approx=True); out[name].setdefault("town_share", []).append(round(inter / cg.area, 2))
    for o in out.values():   # area-split figures are estimates: round them
        if o.get("area_split"):
            o["v"] = {k: [round(a) for a in v] for k, v in o["v"].items()}; o["t"] = [round(a) for a in o["t"]]
            if "p24" in o: o["p24"] = [round(a) for a in o["p24"]]
    json.dump({"source": "County precinct maps and 2026 canvass results (OpenElections), added up by precinct centre",
               "races": R["races"], "cities": out}, open("data/city_results.json", "w"), separators=(",", ":"))
    print(len(out), "cities;", sorted(out, key=lambda k: -out[k]["t"][1])[:8], "missing:", sorted(set(n for n, _, _ in cities) - set(out))[:30])


if __name__ == "__main__":
    main()
