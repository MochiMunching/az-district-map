import requests, re, json
UA={"User-Agent":"Mozilla/5.0 (az-district-map probe)","X-Requested-With":"XMLHttpRequest"}
s=requests.Session(); s.headers.update(UA)
h=s.get("https://seethemoney.az.gov/Reporting/Explore").text
open("probe/explore.html","w").write(h)
js=set(re.findall(r'src="([^"]+\.js[^"]*)"',h)); print(js)
for u in js:
    if u.startswith("/"): u="https://seethemoney.az.gov"+u
    if "seethemoney" not in u: continue
    t=s.get(u).text; eps=sorted(set(re.findall(r'["\'](/?Reporting/[A-Za-z]+[^"\']*)["\']',t)))
    print(u, len(t), eps[:60])
    open("probe/"+re.sub(r'\W','_',u)[-60:]+".txt","w").write(t[:400000])
eps=sorted(set(re.findall(r'(/?Reporting/[A-Za-z]+)',h))); print("in html:", eps)
# try candidate detail
for path in ["Reporting/GetNEWDetailedTableData/","Reporting/GetDetailedTableData/","Reporting/GetNEWTableData/"]:
    for page in ("20","24","21"):
        form={"Page":page,"startYear":"2025","endYear":"2026","JurisdictionId":"0","TablePage":"1","TableLength":"10","Name":"1~101696","entityId":"101696","ChartName":"1","IsLessActive":"false","ShowOfficeHolder":"false","draw":"1","start":"0","length":"10"}
        try:
            r=s.post("https://seethemoney.az.gov/"+path,data=form,timeout=60); print(path,page,r.status_code,r.text[:500])
        except Exception as e: print(path,e)
