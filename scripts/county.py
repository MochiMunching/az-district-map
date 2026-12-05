"""County layer: the 15 Arizona counties as a third clickable level (like LDs and CDs). Writes out/data/co.json.

Boundaries: Natural Earth 10m counties, clipped to the IRC state outline (same as the reference county lines).
Population: 2020 Census (P.L. 94-171) county totals; they add up to Arizona's 7,151,502.
Overlaps with LDs/CDs, cities and tribal lands are by area, computed here from the map's own layers.
"""
import json
import geopandas as gpd, pandas as pd
from shapely.ops import polylabel
from pathlib import Path

OUT = Path("/home/claude/build/out/data"); EQ = "EPSG:5070"
POP = {"Apache": 66021, "Cochise": 125447, "Coconino": 145101, "Gila": 53272, "Graham": 38533, "Greenlee": 9563, "La Paz": 16557,
       "Maricopa": 4420568, "Mohave": 213267, "Navajo": 106717, "Pima": 1043433, "Pinal": 425264, "Santa Cruz": 47669,
       "Yavapai": 236209, "Yuma": 203881}
SEAT = {"Apache": "St. Johns", "Cochise": "Bisbee", "Coconino": "Flagstaff", "Gila": "Globe", "Graham": "Safford", "Greenlee": "Clifton",
        "La Paz": "Parker", "Maricopa": "Phoenix", "Mohave": "Kingman", "Navajo": "Holbrook", "Pima": "Tucson", "Pinal": "Florence",
        "Santa Cruz": "Nogales", "Yavapai": "Prescott", "Yuma": "Yuma"}
assert sum(POP.values()) == 7151502

rd = lambda n: gpd.read_file(OUT / f"{n}.json").set_crs("EPSG:4326", allow_override=True)
co = rd("counties").sort_values("name").reset_index(drop=True)
co["district"] = range(1, len(co) + 1)
ld, cd, ci, tr = rd("ld"), rd("cd"), rd("cities"), rd("tribal")
for g in (co, ld, cd, ci, tr): g["geometry"] = g.geometry.buffer(0)

def share(a, b, key_a, key_b, min_share):
    A, B = a.to_crs(EQ)[[key_a, "geometry"]], b.to_crs(EQ)[[key_b, "geometry"]].rename(columns={key_b: "_b"})
    A["_area"] = A.area
    x = gpd.overlay(A, B, how="intersection", keep_geom_type=True)
    x["share"] = x.area / x["_area"]; x["sqmi"] = x.area / 2_589_988.11
    return x[x.share >= min_share]

co_eq = co.to_crs(EQ); co["sqmi"] = (co_eq.area / 2_589_988.11).round().astype(int)
o_ld = share(ld, co, "district", "district", 0.01)        # share of each DISTRICT inside each county
o_cd = share(cd, co, "district", "district", 0.01)
o_ci = share(ci, co, "name", "district", 0.01)          # share of each CITY inside each county
o_tr = share(co, tr, "district", "name", 0.0)
tr_tot = dict(zip(tr["name"], tr["sqmi"]))

# neighbour-aware colour index and label points
adj = {i: {j for j in range(len(co)) if j != i and co_eq.geometry[i].buffer(50).intersects(co_eq.geometry[j])} for i in range(len(co))}
color = {}
for i in sorted(adj, key=lambda k: -len(adj[k])):
    color[i] = next(c for c in range(8) if c not in {color[j] for j in adj[i] if j in color})

feats = []
for i, r in co.iterrows():
    d, n = int(r.district), r["name"]
    big = max(r.geometry.geoms, key=lambda p: p.area) if r.geometry.geom_type == "MultiPolygon" else r.geometry
    p = polylabel(big, tolerance=0.001)
    cities = [{"name": x["name"], "share": round(x.share, 3), "pop": int(ci.loc[ci.name == x["name"], "pop"].iloc[0])} for _, x in o_ci[o_ci._b == d].iterrows()]
    info = {"counties": [{"name": n, "share": 1.0}], "seat": SEAT[n],
            "cities": sorted(cities, key=lambda c: -c["pop"] * c["share"]),
            "tribal": [{"name": x["_b"], "sqmi": round(x.sqmi)} for _, x in o_tr[o_tr.district == d].sort_values("sqmi", ascending=False).iterrows() if x.sqmi >= 5 or x.sqmi >= 0.25 * tr_tot[x["_b"]]],
            "ld": sorted([{"district": int(x["district"]), "share": round(x.share, 3)} for _, x in o_ld[o_ld._b == d].iterrows()], key=lambda o: (-o["share"], o["district"])),
            "cd": sorted([{"district": int(x["district"]), "share": round(x.share, 3)} for _, x in o_cd[o_cd._b == d].iterrows()], key=lambda o: (-o["share"], o["district"]))}
    feats.append({"type": "Feature", "properties": {"district": d, "name": n, "sqmi": int(r.sqmi), "pop": POP[n], "lbl": [round(p.y, 4), round(p.x, 4)], "c": color[i],
                  "info": json.dumps(info, separators=(",", ":"))},
                  "geometry": json.loads(gpd.GeoSeries([r.geometry]).set_precision(1e-5).to_json())["features"][0]["geometry"]})
(OUT / "co.json").write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
for f in feats:
    i = json.loads(f["properties"]["info"]); print(f"{f['properties']['district']:2d} {f['properties']['name']:10s} {f['properties']['pop']:>9,} {f['properties']['sqmi']:>6,} sq mi  LD {[x['district'] for x in i['ld']]}  CD {[x['district'] for x in i['cd']]}  cities {len(i['cities'])}")
print(round((OUT / "co.json").stat().st_size / 1024), "KB")
