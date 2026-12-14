"""Probe 3: the exact requests the page makes. Writes probe/hr_probe3.json and a sample image."""
import json, requests, io
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0", "Origin": "https://mochimunching.github.io"})
U = "https://mapservices.weather.noaa.gov/experimental/rest/services/NWS_HeatRisk/ImageServer"
out = {}
cat = S.get(U + "/query", params={"where": "1=1", "outFields": "objectid,name,idp_validtime", "returnGeometry": "false", "f": "json"}, timeout=60).json()
out["cat"] = cat.get("features")
d1 = sorted(cat["features"], key=lambda f: f["attributes"]["name"])[0]["attributes"]
for name, extra in [("rft_lock", {"renderingRule": json.dumps({"rasterFunction": "heatrisk.rft"}), "mosaicRule": json.dumps({"mosaicMethod": "esriMosaicLockRaster", "lockRasterIds": [d1["objectid"]]})}),
                    ("default", {})]:
    r = S.get(U + "/exportImage", params={"bbox": "-12800000,3700000,-12100000,4450000", "bboxSR": 3857, "imageSR": 3857, "size": "500,500", "format": "png32", "transparent": "true", "f": "image", **extra}, timeout=60)
    info = {"status": r.status_code, "ctype": r.headers.get("content-type"), "acao": r.headers.get("access-control-allow-origin"), "len": len(r.content)}
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(r.content)).convert("RGBA"); info["colors"] = sorted(im.getcolors(10000) or [], reverse=True)[:6]
        im.save(f"probe/hr_{name}.png")
    except Exception as e: info["err"] = str(e)[:200]; info["body"] = r.text[:300]
    out[name] = info
g = json.dumps({"x": -112.07, "y": 33.45, "spatialReference": {"wkid": 4326}})
r = S.get(U + "/identify", params={"geometry": g, "geometryType": "esriGeometryPoint", "returnCatalogItems": "true", "returnGeometry": "false", "f": "json"}, timeout=60)
out["identify_acao"] = r.headers.get("access-control-allow-origin")
json.dump(out, open("probe/hr_probe3.json", "w"), indent=1, default=str)
