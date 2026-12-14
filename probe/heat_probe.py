"""Probe round 2. Writes probe/heat_probe2.json."""
import json, io, collections, requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map probe)"
out = {}
from pypdf import PdfReader
for k, u in {"deaths": "https://www.azdhs.gov/documents/preparedness/epidemiology-disease-control/extreme-weather/pubs/heat-related-mortality-year-2014-2025.pdf",
             "ed": "https://www.azdhs.gov/documents/preparedness/epidemiology-disease-control/extreme-weather/pubs/heat-related-illness-emergency-department-and-inpatient-admissions-in-arizona-by-year-2021-2025.pdf"}.items():
    try:
        r = S.get(u, timeout=120); rd = PdfReader(io.BytesIO(r.content))
        out[k] = {"pages": len(rd.pages), "text": [p.extract_text()[:3500] for p in rd.pages[:8]]}
    except Exception as e: out[k] = str(e)[:300]
NRI = "https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Census_Tracts/FeatureServer/0"
m = S.get(NRI, params={"f": "json"}, timeout=60).json()
out["nri_hwav"] = [(f["name"], f.get("alias")) for f in m.get("fields", []) if f["name"].startswith(("HWAV", "NRI_VER")) or "VER" in f["name"]]
smp = S.get(NRI + "/query", params={"where": "STATEABBRV='AZ'", "outFields": ",".join(f for f, _ in out["nri_hwav"]) + ",TRACTFIPS,POPULATION", "returnGeometry": "false", "resultRecordCount": 3, "f": "json"}, timeout=90).json()
out["nri_sample"] = [f["attributes"] for f in smp.get("features", [])]
out["nri_count"] = S.get(NRI + "/query", params={"where": "STATEABBRV='AZ'", "returnCountOnly": "true", "f": "json"}, timeout=90).json()
CP = "https://services1.arcgis.com/mpVYz37anSdrK4d8/arcgis/rest/services/CSAs_Infographic_Data/FeatureServer"
m = S.get(CP, params={"f": "json"}, timeout=60).json(); out["cp_layers"] = [(l["id"], l["name"]) for l in m.get("layers", [])]
if m.get("layers"):
    lm = S.get(CP + "/" + str(m["layers"][0]["id"]), params={"f": "json"}, timeout=60).json()
    out["cp_fields"] = [(f["name"], f.get("alias")) for f in lm.get("fields", [])][:150]
AZC = "https://services1.arcgis.com/mpVYz37anSdrK4d8/arcgis/rest/services/AZCoolingandHydration/FeatureServer/19"
rows = S.get(AZC + "/query", params={"where": "1=1", "outFields": "Year,Hydration,HydrationActivities,City,Facility,Organization,End_Date,Start_Date,Date_Updated,Collection", "returnGeometry": "false", "f": "json", "resultRecordCount": 2000}, timeout=90).json().get("features", [])
a = [r["attributes"] for r in rows]
out["azc"] = {"n": len(a), "years": collections.Counter(x["Year"] for x in a).most_common(), "hyd": collections.Counter(x["HydrationActivities"] for x in a).most_common(15), "sample": a[:3],
              "cities": collections.Counter(x["City"] for x in a).most_common(15)}
HRN = "https://services1.arcgis.com/MdyCMZnX1raZ7TS3/arcgis/rest/services/HRN_Public_view/FeatureServer/0"
rows = S.get(HRN + "/query", params={"where": "1=1", "outFields": "Year,HeatRelief_Type,City,Active,Status", "returnGeometry": "false", "f": "json", "resultRecordCount": 2000}, timeout=90).json().get("features", [])
a = [r["attributes"] for r in rows]
out["hrn"] = {"n": len(a), "years": collections.Counter(x["Year"] for x in a).most_common(), "types": collections.Counter(x["HeatRelief_Type"] for x in a).most_common(15), "active": collections.Counter((x["Active"], x["Status"]) for x in a).most_common()}
json.dump(out, open("probe/heat_probe2.json", "w"), indent=1, default=str)
