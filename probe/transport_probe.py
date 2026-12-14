"""Probe round 2: fields and samples of the chosen layers. Writes probe/transport_probe2.json."""
import json, requests
S = requests.Session(); S.headers["User-Agent"] = "az-district-map probe"
ENV = {"geometry": "-114.82,31.33,-109.04,37.01", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}
L = {
 "aviation": "https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_Aviation_Facilities/FeatureServer/0",
 "aadt25_service": "https://services6.arcgis.com/clPWQMwZfdWn4MQZ/arcgis/rest/services/ADOT_2025_Highway_Performance_Monitoring_System_(HPMS)_Roadway_Data/FeatureServer",
 "aadt24": "https://services6.arcgis.com/clPWQMwZfdWn4MQZ/arcgis/rest/services/HPMS_2024_Data/FeatureServer/0",
 "fsys24": "https://services6.arcgis.com/clPWQMwZfdWn4MQZ/arcgis/rest/services/HPMS_2024_Data/FeatureServer/21",
 "aadt23": "https://services6.arcgis.com/clPWQMwZfdWn4MQZ/arcgis/rest/services/ADOT_AverageAnnualDailyTraffic_2023/FeatureServer/0",
 "ntm_stops": "https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_National_Transit_Map_Stops/FeatureServer/0",
 "tucson_core": "https://gis.tucsonaz.gov/arcgis/rest/services/PublicMaps/OpenData_Transportation/MapServer/23",
 "vm_bus_routes": "https://services2.arcgis.com/2t1927381mhTgWNC/arcgis/rest/services/ValleyMetroBusRoutes/FeatureServer/0",
}
out = {}
for k, url in L.items():
    try:
        m = S.get(url, params={"f": "json"}, timeout=60).json()
        if "layers" in m: out[k] = {"layers": [(l["id"], l["name"]) for l in m["layers"]]}; continue
        info = {"name": m.get("name"), "geometryType": m.get("geometryType"), "fields": [(f["name"], f["type"], f.get("alias")) for f in m.get("fields", [])], "maxRecordCount": m.get("maxRecordCount"), "error": m.get("error")}
        c = S.get(url + "/query", params={**ENV, "where": "1=1", "returnCountOnly": "true", "f": "json"}, timeout=120).json(); info["az_count"] = c.get("count", c)
        smp = S.get(url + "/query", params={**ENV, "where": "1=1", "outFields": "*", "returnGeometry": "true", "outSR": 4326, "resultRecordCount": 3, "f": "json"}, timeout=120).json()
        info["sample"] = [{"a": f["attributes"], "g": str(f.get("geometry"))[:200]} for f in smp.get("features", [])]
        if k == "aviation":
            q = S.get(url + "/query", params={**ENV, "where": "1=1", "outFields": "*", "returnGeometry": "false", "f": "json"}, timeout=120).json()
            info["all_types"] = sorted({str({kk: vv for kk, vv in f["attributes"].items() if kk.lower() in ("fac_type", "site_type_code", "type_code", "fac_use", "ownership", "hub", "commercial_ops")}) for f in q.get("features", [])})[:40]
        out[k] = info
    except Exception as e: out[k] = {"error": str(e)[:300]}
    print(k, "ok")
json.dump(out, open("probe/transport_probe2.json", "w"), indent=1, default=str)
