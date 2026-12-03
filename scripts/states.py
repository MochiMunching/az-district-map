"""US state outlines for zoomed-out context: Natural Earth 10m US counties dissolved by state. Writes out/data/states.json."""
import geopandas as gpd, json
from shapely import make_valid
co = gpd.read_file("/home/claude/ne/10m_cultural/ne_10m_admin_2_counties.shp")[["REGION", "geometry"]]
co["geometry"] = co.geometry.buffer(0.001)
st = co.dissolve("REGION").reset_index()
st["geometry"] = st.geometry.buffer(-0.001).simplify(0.015, preserve_topology=True).apply(make_valid)
feats = []
for _, r in st.iterrows():
    g = r.geometry
    big = max(g.geoms, key=lambda x: x.area) if g.geom_type == "MultiPolygon" else g
    lp = big.representative_point()
    feats.append({"type": "Feature", "properties": {"abbr": r.REGION, "lbl": [round(lp.y, 3), round(lp.x, 3)]},
                  "geometry": json.loads(gpd.GeoSeries([g]).to_json())["features"][0]["geometry"]})
def rnd(o):
    if isinstance(o, list): return [rnd(x) for x in o]
    return round(o, 3) if isinstance(o, float) else o
for f in feats: f["geometry"]["coordinates"] = rnd(f["geometry"]["coordinates"])
json.dump({"type": "FeatureCollection", "features": feats}, open("out/data/states.json", "w"), separators=(",", ":"))
print(len(feats), sorted(f["properties"]["abbr"] for f in feats))
