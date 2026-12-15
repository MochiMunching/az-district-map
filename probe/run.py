import requests, json
UA={"User-Agent":"Mozilla/5.0 (az-district-map probe)"}
out={}
def get(name, url, method="get", **kw):
    try:
        r=getattr(requests,method)(url, headers=UA, timeout=90, **kw); out[name]={"status":r.status_code,"len":len(r.content)}
        open(f"probe/{name}.txt","w").write(r.text[:300000]); return r
    except Exception as e: out[name]={"err":repr(e)}
MVC="https://services.arcgis.com/ykpntM6e3tHvzKRJ/arcgis/rest/services/Maricopa_County_Vote_Centers/FeatureServer"
get("mvc_meta", MVC+"/0", params={"f":"json"})
get("mvc_q", MVC+"/0/query", params={"where":"1=1","outFields":"*","f":"json","resultRecordCount":3,"returnGeometry":"true","outSR":"4326"})
get("mvc_n", MVC+"/0/query", params={"where":"1=1","returnCountOnly":"true","f":"json"})
NAV="https://services.arcgis.com/cghC2lEIpJ2TRrs5/arcgis/rest/services/PollingLocationsView/FeatureServer"
get("nav_q", NAV+"/0/query", params={"where":"1=1","outFields":"*","f":"json","resultRecordCount":3,"outSR":"4326"})
get("sos_dates", "https://azsos.gov/elections/calendar-dates")
get("stm_post", "https://seethemoney.az.gov/Reporting/GetNEWTableData/", method="post", data={"Page":"1","startYear":"2025","endYear":"2026","JurisdictionId":"0","TablePage":"1","TableLength":"25","Name":"1~","ChartName":"1","ShowAllYears":"false","draw":"1","start":"0","length":"25"})
get("stm_explore", "https://seethemoney.az.gov/Reporting/Explore")
for y in (2021, 2022, 2023):
    get(f"urb_{y}", f"https://educationdata.urban.org/api/v1/school-districts/edfacts/assessments/{y}/grade-8/", params={"fips":"4"})
get("tw2010", "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/tigerWMS_Census2010/MapServer", params={"f":"json"})
json.dump(out, open("probe/summary.json","w"), indent=1)
