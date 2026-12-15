import requests, json
s=requests.Session(); s.headers.update({"User-Agent":"Mozilla/5.0 (az-district-map probe)","X-Requested-With":"XMLHttpRequest"})
s.get("https://seethemoney.az.gov/Reporting/Explore")
base="https://seethemoney.az.gov/Reporting/GetNEWDetailedTableData"
form={"draw":"1","start":"0","length":"25","order[0][column]":"4","order[0][dir]":"desc","search[value]":"","columns[4][data]":"Amount","columns[2][data]":"TransactionDate"}
for q in ["?JurisdictionId=0&Page=20&startYear=2025&endYear=2026&Name=1~101696&TablePage=1&TableLength=25&ChartName=20&IsLessActive=false&ShowOfficeHolder=false",
          "?Page=20&startYear=2025&endYear=2026&JurisdictionId=0&Name=1~101696&ChartName=20",
          "?Page=20&startYear=2025&endYear=2026&JurisdictionId=0|Page&Name=1~101696&ChartName=20",
          "?JurisdictionId=0&Page=20&startYear=2026&endYear=2026&Name=1~101696&ChartName=20&IsLessActive=false&ShowOfficeHolder=false"]:
    r=s.post(base+q,data=form,timeout=60); print(q, r.status_code, r.text[:1500]); print()
i=s.get("https://seethemoney.az.gov/Reporting/Explore").text
import re; k=i.find("GetParameters"); print(i[k-200:k+1500] if k>0 else "no GetParameters in html")
