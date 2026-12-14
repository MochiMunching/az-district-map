"""2026 election results for each city and town: the precinct results (data/precinct_results.json) added up over the
voting precincts whose centre lies inside the city limits (data/cities.json). Covers the ten counties that publish a
precinct map; cities in the other five get no figures. Precincts straddling a boundary are counted wholly on the side of
their centre, so totals are close but not exact. Writes data/city_results.json.
"""
import json
from shapely.geometry import shape, Polygon, MultiPolygon
from shapely.prepared import prep


def polys(r):
    rings = r if isinstance(r[0][0][0], list) else [[x] for x in r]
    return MultiPolygon([Polygon(p[0], p[1:]) for p in rings]).buffer(0)


def main():
    P = json.load(open("data/precincts.json")); R = json.load(open("data/precinct_results.json")); C = json.load(open("data/cities.json"))
    cities = [(f["properties"]["name"], prep(shape(f["geometry"]).buffer(0)), shape(f["geometry"]).bounds) for f in C["features"]]
    out = {}
    for x in P["d"]:
        res = (R["c"].get(x["county"]) or {}).get(str(x["n"]))
        if not res: continue
        pt = polys(x["r"]).representative_point()
        for name, g, bb in cities:
            if bb[0] <= pt.x <= bb[2] and bb[1] <= pt.y <= bb[3] and g.contains(pt):
                o = out.setdefault(name, {"v": {}, "t": [0, 0], "n": 0, "county": x["county"]})
                for k, v in res["v"].items(): o["v"][k] = [a + b for a, b in zip(o["v"].get(k, [0, 0, 0]), v)]
                o["t"] = [a + b for a, b in zip(o["t"], res.get("t", [0, 0]))]; o["n"] += 1
                if res.get("p24"): o["p24"] = [a + b for a, b in zip(o.get("p24", [0, 0, 0, 0]), res["p24"])]
                break
    json.dump({"source": "County precinct maps and 2026 canvass results (OpenElections), added up by precinct centre",
               "races": R["races"], "cities": out}, open("data/city_results.json", "w"), separators=(",", ":"))
    print(len(out), "cities;", sorted(out, key=lambda k: -out[k]["t"][1])[:8], "missing:", sorted(set(n for n, _, _ in cities) - set(out))[:30])


if __name__ == "__main__":
    main()
