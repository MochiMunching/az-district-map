"""Residents and homes in each mapped voting precinct in 2010 and 2020, from Census block counts (TIGERweb).
Writes data/precinct_change.json: c[county][precinct] = [pop 2010, pop 2020, housing units 2010, housing units 2020].
Blocks are placed by their internal point; 2010 blocks are assigned to today's precincts, so the change is for the
same area in both years.
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from shapely.geometry import Point
from shapely.strtree import STRtree
from taxes import query
from city_results import polys

TW = {2010: ("https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/tigerWMS_Census2010/MapServer/18", "STATE='04'"),
      2020: ("https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/tigerWMS_Census2020/MapServer/10", "STATE='04'")}

def main():
    P = json.load(open("data/precincts.json"))
    pg = [(x["county"], str(x["n"]), polys(x["r"])) for x in P["d"]]; tree = STRtree([g for _, _, g in pg])
    acc = {}
    for i, (y, (url, where)) in enumerate(sorted(TW.items())):
        blocks = query(url, {"where": where + " AND (POP100>0 OR HU100>0)", "outFields": "POP100,HU100,INTPTLAT,INTPTLON", "returnGeometry": "false"})
        print(y, len(blocks), "blocks")
        for b in blocks:
            a = b["attributes"]; pt = Point(float(a["INTPTLON"]), float(a["INTPTLAT"]))
            hit = [k for k in tree.query(pt) if pg[k][2].contains(pt)]
            if not hit: continue
            c, n, _ = pg[hit[0]]; v = acc.setdefault(c, {}).setdefault(n, [0, 0, 0, 0])
            v[i] += int(a.get("POP100") or 0); v[2 + i] += int(a.get("HU100") or 0)
    json.dump({"source": "Census 2010 and 2020 block counts (TIGERweb), assigned to today's precinct maps", "c": acc}, open("data/precinct_change.json", "w"), separators=(",", ":"))
    print({c: [sum(v[j] for v in d.values()) for j in range(4)] for c, d in acc.items()})

if __name__ == "__main__":
    main()
