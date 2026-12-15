"""Where each current district's residents lived before redistricting: the share of every 2022 legislative and
congressional district's 2020 Census population that was in each 2012-2022 district. Writes data/crosswalk.json:
{"ld": {"<new>": {"<old>": share}}, "cd": {...}, "back": {"ld": {"<old>": {"<new>": share}}, "cd": {...}}}.
Blocks are placed by their internal point (Census TIGERweb 2020 blocks)."""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
from taxes import query, TW

def tree(fc):
    gs = [(f["properties"]["district"], shape(f["geometry"]).buffer(0)) for f in fc["features"]]
    return gs, STRtree([g for _, g in gs])

def which(gs, t, pt):
    for i in t.query(pt):
        if gs[i][1].contains(pt): return gs[i][0]

def main():
    old = json.load(open("data/districts_2012.json"))
    sets = {lv: (tree(json.load(open(f"data/{lv}.json"))), tree(old[lv])) for lv in ("ld", "cd")}
    blocks = query(f"{TW}/10", {"where": "STATE='04' AND POP100>0", "outFields": "POP100,INTPTLAT,INTPTLON", "returnGeometry": "false"})
    acc = {lv: {} for lv in sets}
    for b in blocks:
        a = b["attributes"]; pt = Point(float(a["INTPTLON"]), float(a["INTPTLAT"])); w = int(a["POP100"])
        for lv, ((ng, nt), (og, ot)) in sets.items():
            n, o = which(ng, nt, pt), which(og, ot, pt)
            if n is None or o is None: continue
            d = acc[lv].setdefault(n, {}); d[o] = d.get(o, 0) + w
    out = {"source": "2020 Census block populations (TIGERweb) placed in the 2022 and the 2012-2022 district maps", "ld": {}, "cd": {}, "back": {"ld": {}, "cd": {}}, "pop": {}}
    for lv, m in acc.items():
        for n, d in m.items():
            t = sum(d.values()); out[lv][str(n)] = {str(o): round(v / t, 4) for o, v in sorted(d.items(), key=lambda x: -x[1]) if v / t >= .005}
            for o, v in d.items(): out["back"][lv].setdefault(str(o), {})[str(n)] = out["back"][lv].get(str(o), {}).get(str(n), 0) + v
        for o, d in out["back"][lv].items():
            t = sum(d.values()); out["back"][lv][o] = {n: round(v / t, 4) for n, v in sorted(d.items(), key=lambda x: -x[1]) if v / t >= .005}
        print(lv, len(out[lv]), "new districts; e.g.", list(out[lv].items())[:2])
    json.dump(out, open("data/crosswalk.json", "w"), separators=(",", ":"))

if __name__ == "__main__":
    main()
