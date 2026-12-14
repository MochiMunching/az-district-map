"""Probe round 2. Writes probe/bb_probe2.json."""
import json, requests, collections
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map probe)"
ENV = {"geometry": "-114.82,31.33,-109.04,37.01", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}
AZ = "https://services7.arcgis.com/qC17rByPyj7HLuIV/arcgis/rest/services/AZ_Broadband_G_Dev_View/FeatureServer"
ES = "https://services.arcgis.com/jIL9msH9OI208GCb/arcgis/rest/services/FCC_Broadband_Data_Collection_June_2022/FeatureServer"
out = {}
for k, url in {"az_geog": AZ + "/1", "az_h3_6": AZ + "/2", "az_h3_7": AZ + "/3", "az_fabric": AZ + "/0", "esri_county": ES + "/1", "esri_tract": ES + "/2", "esri_h3": ES + "/5"}.items():
    try:
        m = S.get(url, params={"f": "json"}, timeout=60).json()
        info = {"name": m.get("name"), "geom": m.get("geometryType"), "fields": [(f["name"], f.get("alias"), f.get("type")) for f in m.get("fields", [])], "editInfo": m.get("editingInfo"), "desc": (m.get("description") or "")[:600]}
        info["count"] = S.get(url + "/query", params={**({} if k.startswith("az") else ENV), "where": "1=1", "returnCountOnly": "true", "f": "json"}, timeout=120).json().get("count")
        smp = S.get(url + "/query", params={**({} if k.startswith("az") else ENV), "where": "1=1", "outFields": "*", "returnGeometry": "false", "resultRecordCount": 3, "f": "json"}, timeout=120).json()
        info["sample"] = [f["attributes"] for f in smp.get("features", [])]
        if k == "az_geog":
            allr = S.get(url + "/query", params={"where": "1=1", "outFields": "*", "returnGeometry": "false", "f": "json", "resultRecordCount": 2000}, timeout=120).json().get("features", [])
            info["all"] = [f["attributes"] for f in allr][:400]
        if k == "az_fabric":
            st = S.get(url + "/query", params={"where": "1=1", "groupByFieldsForStatistics": "max_st", "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"}]), "f": "json"}, timeout=180).json()
            info["by_max_st"] = st.get("features", st)
            st = S.get(url + "/query", params={"where": "1=1", "groupByFieldsForStatistics": "rel_st", "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"}]), "f": "json"}, timeout=180).json()
            info["by_rel_st"] = st.get("features", st)
        out[k] = info
    except Exception as e: out[k] = {"error": str(e)[:300]}
    print(k)
json.dump(out, open("probe/bb_probe2.json", "w"), indent=1, default=str)
