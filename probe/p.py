import requests, re, json, io
from pypdf import PdfReader
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
r=S.get("https://www.azauditor.gov/sites/default/files/2026-03/PimaCountyJune30_2025FinancialReport.pdf",timeout=180)
out["status"]=[r.status_code,len(r.content)]
R=PdfReader(io.BytesIO(r.content)); out["n"]=len(R.pages)
hits=[]
for i,p in enumerate(R.pages):
    t=p.extract_text() or ""
    if re.search(r"Direct and Overlapping Property Tax Rates",t,re.I) and i>100: hits.append((i,t[:6000]))
out["hits"]=hits[:6]
json.dump(out,open("probe/out.json","w"),indent=1)
