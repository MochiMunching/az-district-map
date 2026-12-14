"""Probe 2: NWS HeatRisk image service details. Writes probe/hr_probe2.json."""
import json, requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map probe)"
U = "https://mapservices.weather.noaa.gov/experimental/rest/services/NWS_HeatRisk/ImageServer"
out = {}
m = S.get(U, params={"f": "json"}, timeout=60).json()
out["keys"] = {k: (v if k not in ("serviceDescription", "description") else str(v)[:200]) for k, v in m.items() if k not in ("fields",)}
out["fields"] = m.get("fields")
for path, p in [("/query", {"where": "1=1", "outFields": "*", "returnGeometry": "false", "f": "json"}),
                ("/rasterFunctionInfos", {"f": "json"}), ("/multiDimensionalInfo", {"f": "json"}), ("/keyProperties", {"f": "json"}),
                ("/identify", {"geometry": json.dumps({"x": -112.07, "y": 33.45, "spatialReference": {"wkid": 4326}}), "geometryType": "esriGeometryPoint", "returnCatalogItems": "true", "returnGeometry": "false", "f": "json"}),
                ("/legend", {"f": "json"})]:
    try: r = S.get(U + path, params=p, timeout=60); out[path] = r.text[:4000]
    except Exception as e: out[path] = str(e)[:200]
r = S.get(U + "/exportImage", params={"bbox": "-115,31,-109,37.1", "bboxSR": 4326, "imageSR": 3857, "size": "400,400", "format": "png", "transparent": "true", "f": "image"}, headers={"Origin": "https://mochimunching.github.io"}, timeout=60)
out["export"] = {"status": r.status_code, "ctype": r.headers.get("content-type"), "acao": r.headers.get("access-control-allow-origin"), "len": len(r.content)}
r = S.get(U, params={"f": "json"}, headers={"Origin": "https://mochimunching.github.io"}, timeout=60); out["json_acao"] = r.headers.get("access-control-allow-origin")
json.dump(out, open("probe/hr_probe2.json", "w"), indent=1, default=str)
