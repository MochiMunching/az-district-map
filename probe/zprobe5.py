import requests, json, urllib.parse as up
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0", "Origin": "https://mochimunching.github.io"})
bb = "-111.9272,33.4950,-111.9053,33.5133"; out = {}
for base in ["https://maps.scottsdaleaz.gov/arcgis/rest/services/OpenData/MapServer/24", "https://maps.scottsdaleaz.gov/arcgis/rest/services/Parcel_Information/MapServer/28", "https://maps.scottsdaleaz.gov/arcgis/rest/services/Economic_Development/MapServer/17"]:
    for name, extra in [("full", "&geometryPrecision=6&maxAllowableOffset=0.00004292&f=geojson"), ("noOff", "&geometryPrecision=6&f=geojson"), ("noPrec", "&maxAllowableOffset=0.00004292&f=geojson"), ("plain", "&f=geojson"), ("json", "&maxAllowableOffset=0.00004292&f=json")]:
        u = f"{base}/query?where=1%3D1&geometry={bb}&geometryType=esriGeometryEnvelope&inSR=4326&spatialRel=esriSpatialRelIntersects&outFields=full_zoning&returnGeometry=true&outSR=4326{extra}"
        try: j = S.get(u, timeout=60).json(); out[base[-40:] + " " + name] = [len(j.get("features", [])), j.get("error")]
        except Exception as e: out[base[-40:] + " " + name] = str(e)[:100]
        print(base[-40:], name, out[base[-40:] + " " + name], flush=True)
Z = json.load(open("probe/zoning.json")); oid = {}
for s in Z["services"]:
    try: m = S.get(s["url"] + "?f=json", timeout=40).json(); oid[s["id"]] = m.get("objectIdField") or next((f["name"] for f in m.get("fields", []) if f.get("type") == "esriFieldTypeOID"), None)
    except Exception as e: oid[s["id"]] = None
out["oid"] = oid; print(oid)
json.dump(out, open("probe/zoning_probe5.json", "w"), indent=1)
