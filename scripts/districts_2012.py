"""Arizona's previous district lines (2012 to 2022 elections), drawn by the 2011 Independent Redistricting Commission,
for comparison with today's maps. Writes data/districts_2012.json: {"ld": FeatureCollection, "cd": FeatureCollection}.
Source: Census TIGERweb (2012 state legislative districts; 113th Congress districts), simplified to about 150 m.
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from taxes import query

TW = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/tigerWMS_Census2010/MapServer"

def fc(layer, key):
    feats = query(f"{TW}/{layer}", {"where": "STATE='04'", "outFields": "*", "returnGeometry": "true", "outSR": "4326", "maxAllowableOffset": "0.0015", "geometryPrecision": "4"})
    out = []
    for f in feats:
        a = f["attributes"]; rings = (f.get("geometry") or {}).get("rings") or []
        d = next((a[k] for k in key if a.get(k) not in (None, "")), None)
        try: d = int(str(d).lstrip("0") or 0)
        except ValueError: continue
        if not rings or not d: continue
        out.append({"type": "Feature", "properties": {"district": d}, "geometry": {"type": "Polygon" if len(rings) == 1 else "MultiPolygon", "coordinates": rings if len(rings) == 1 else [[r] for r in rings]}})
    print(layer, len(out), "districts", sorted(f["properties"]["district"] for f in out))
    return {"type": "FeatureCollection", "features": sorted(out, key=lambda f: f["properties"]["district"])}

def main():
    out = {"source": "Census TIGERweb: 2012 state legislative districts (upper chamber; Arizona uses the same districts for both chambers) and 113th Congress districts", "ld": fc(64, ["SLDU", "BASENAME", "NAME"]), "cd": fc(60, ["CD113", "BASENAME", "NAME"])}
    json.dump(out, open("data/districts_2012.json", "w"), separators=(",", ":"))
    print(os.path.getsize("data/districts_2012.json"), "bytes")

if __name__ == "__main__":
    main()
