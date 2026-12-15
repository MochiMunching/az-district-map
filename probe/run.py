import requests
s=requests.Session(); s.headers.update({"User-Agent":"Mozilla/5.0 (az-district-map probe)","X-Requested-With":"XMLHttpRequest"})
s.get("https://seethemoney.az.gov/Reporting/Explore")
form={"draw":"1","start":"0","length":"10"}
for ent in ("101696","201800057"):
  for pg in ("20","21","24"):
    for yrs in ("startYear=2025&endYear=2026","startYear=2023&endYear=2026","startYear=2026&endYear=2026"):
      q=f"?Page={pg}&{yrs}&JurisdictionId=0&TablePage=1&TableLength=10&Name=1~{ent}&ChartName={pg}&IsLessActive=false&ShowOfficeHolder=false&View=Detail"
      r=s.post("https://seethemoney.az.gov/Reporting/GetNEWDetailedTableData"+q,data=form,timeout=60); print(ent,pg,yrs,r.status_code,r.text[:300])
for opt in ("CSV","Excel","1","2"):
    q=f"?Page=20&startYear=2025&endYear=2026&JurisdictionId=0&Name=1~201800057&ExportOptions={opt}"
    r=s.get("https://seethemoney.az.gov/Reporting/ExportEntityTransactions/"+q,timeout=120); print("export",opt,r.status_code,r.headers.get("content-type"),len(r.content),r.text[:300].replace("\n"," | "))
