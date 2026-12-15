import requests, json, re, traceback
UA={"User-Agent":"Mozilla/5.0 (az-district-map probe)"}
out={}
def get(name, url, **kw):
    try:
        r=requests.get(url, headers=UA, timeout=60, **kw); out[name]={"status":r.status_code,"len":len(r.content),"ct":r.headers.get("content-type")}
        open(f"probe/{name}.txt","w").write(r.text[:200000]); return r
    except Exception as e: out[name]={"err":repr(e)}
# A polling places
get("agol_vote", "https://www.arcgis.com/sharing/rest/search", params={"q":"(vote center OR voting location OR polling) Arizona","f":"json","num":50,"sortField":"modified","sortOrder":"desc"})
get("agol_vote2", "https://www.arcgis.com/sharing/rest/search", params={"q":"Maricopa vote centers","f":"json","num":30})
get("agol_vote3", "https://www.arcgis.com/sharing/rest/search", params={"q":"Pima County polling places","f":"json","num":30})
# B campaign finance
get("stm_home", "https://seethemoney.az.gov/")
get("stm_api", "https://seethemoney.az.gov/Reporting/GetNEWTableData/", params={"Page":"1","startYear":"2025","endYear":"2026","JurisdictionId":"0","TablePage":"1","TableLength":"25","Name":"1~","ChartName":"1","ShowAllYears":"false"})
get("stm_api2", "https://seethemoney.az.gov/Reporting/GetNEWTableData", params={"Page":"1","startYear":"2025","endYear":"2026","JurisdictionId":"0|Page","TablePage":"1","TableLength":"25","ChartName":"1","IsLessActive":"false","ShowOfficeHolder":"false"})
# C election calendar
get("sos_cal", "https://azsos.gov/elections/election-calendar-upcoming-events")
get("sos_cal2", "https://azsos.gov/elections")
get("sos_cty", "https://azsos.gov/elections/voters/contact-information-county-election-officials")
# D school assessments
get("urban_asmt", "https://educationdata.urban.org/api/v1/school-districts/edfacts/assessments/2020/grade-8/", params={"fips":"4"})
get("urban_asmt2", "https://educationdata.urban.org/api/v1/school-districts/edfacts/assessments/2018/grade-8/", params={"fips":"4"})
get("ade_files", "https://www.azed.gov/accountability-research/data")
# E census tract trends
for y in (2014, 2019, 2024):
    get(f"acs_{y}", f"https://api.census.gov/data/{y}/acs/acs5", params={"get":"NAME,B01003_001E,B19013_001E,B25077_001E,B25064_001E","for":"tract:*","in":"state:04"})
get("tw_tracts", "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/tigerWMS_ACS2024/MapServer/8/query", params={"where":"STATE='04'","outFields":"GEOID,INTPTLAT,INTPTLON","returnGeometry":"false","f":"json","resultRecordCount":5})
json.dump(out, open("probe/summary.json","w"), indent=1)
