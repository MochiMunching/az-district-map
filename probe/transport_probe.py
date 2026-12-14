"""Probe round 3. Writes probe/transport_probe3.json."""
import json, io, requests, collections
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map probe)"
ENV = {"geometry": "-114.82,31.33,-109.04,37.01", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}
out = {}
def allrows(url, where="1=1", fields="*"):
    rows, off = [], 0
    while True:
        j = S.get(url + "/query", params={**ENV, "where": where, "outFields": fields, "returnGeometry": "false", "resultOffset": off, "resultRecordCount": 2000, "f": "json"}, timeout=180).json()
        f = j.get("features", []); rows += [x["attributes"] for x in f]
        if not j.get("exceededTransferLimit") and len(f) < 2000: return rows
        off += len(f)
try:
    import openpyxl
    for name in ("arp-cy2025-all-enplanements.xlsx", "ARP-CY2025-all-cargo-airports.xlsx"):
        r = S.get("https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger/" + name, timeout=120)
        wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True)
        ws = wb[wb.sheetnames[0]]; rows = [[str(c) if c is not None else "" for c in row] for row in ws.iter_rows(values_only=True)]
        out[name] = {"status": r.status_code, "sheets": wb.sheetnames, "head": rows[:6], "az": [r for r in rows if "AZ" in r][:40]}
except Exception as e: out["faa_error"] = str(e)[:300]
try:
    a = allrows("https://services6.arcgis.com/clPWQMwZfdWn4MQZ/arcgis/rest/services/ADOT_2025_Highway_Performance_Monitoring_System_(HPMS)_Roadway_Data/FeatureServer/0", fields="RouteId,AADT,SubmittalYear,FromMeasure,ToMeasure")
    pre = collections.Counter(r["RouteId"].strip().split(" ")[0][:4] for r in a)
    v = sorted(r["AADT"] or 0 for r in a)
    out["aadt25"] = {"n": len(a), "prefix": pre.most_common(40), "years": collections.Counter(r["SubmittalYear"] for r in a).most_common(5),
                     "q": [v[int(len(v) * q)] for q in (0, .25, .5, .75, .9, .99)] if v else None, "ids": sorted({r["RouteId"].strip() for r in a})[:60],
                     "over10k": sum(1 for x in v if x >= 10000), "over5k": sum(1 for x in v if x >= 5000)}
except Exception as e: out["aadt_error"] = str(e)[:300]
try:
    rl = allrows("https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_North_American_Rail_Network_Lines/FeatureServer/0", where="STATEAB='AZ'", fields="RROWNER1,NET,PASSNGR,YARDNAME,MILES,TRACKS,SUBDIV")
    out["rail"] = {"n": len(rl), "net": collections.Counter(r["NET"] for r in rl).most_common(), "owner": collections.Counter(r["RROWNER1"] for r in rl).most_common(20),
                   "passngr": collections.Counter(r["PASSNGR"] for r in rl).most_common(), "yard": sum(1 for r in rl if r["YARDNAME"]), "miles_by_net": {k: round(sum(r["MILES"] or 0 for r in rl if r["NET"] == k)) for k in {r["NET"] for r in rl}},
                   "subdiv": collections.Counter(r["SUBDIV"] for r in rl).most_common(20)}
except Exception as e: out["rail_error"] = str(e)[:300]
try:
    tr = allrows("https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_National_Transit_Map_Routes/FeatureServer/0", fields="ntd_id,route_type_text,route_short_name,route_long_name")
    out["ntm_routes"] = {"n": len(tr), "by_ntd": collections.Counter((r["ntd_id"], r["route_type_text"]) for r in tr).most_common(60)}
    st = allrows("https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_National_Transit_Map_Stops/FeatureServer/0", where="stop_type IN ('0','1','2')", fields="ntd_id,stop_name,stop_type_text,location_type")
    out["ntm_rail_stops"] = {"n": len(st), "by": collections.Counter((r["ntd_id"], r["stop_type_text"], r["location_type"]) for r in st).most_common(20), "sample": st[:5]}
except Exception as e: out["ntm_error"] = str(e)[:300]
try:
    c = S.get("https://api.us.socrata.com/api/catalog/v1", params={"domains": "data.transportation.gov", "q": "NTD agency information", "limit": 10}, timeout=60).json()
    out["ntd_catalog"] = [(r["resource"]["name"], r["resource"]["id"], r["resource"].get("updatedAt")) for r in c.get("results", [])]
except Exception as e: out["ntd_error"] = str(e)[:300]
json.dump(out, open("probe/transport_probe3.json", "w"), indent=1, default=str)
