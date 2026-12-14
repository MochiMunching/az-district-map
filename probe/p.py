import requests, re, json, io
from pypdf import PdfReader
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
U={"pinal":"https://www.azauditor.gov/sites/default/files/2026-08/PinalCountyJune30_2025AnnualComprehensiveFinancialReport.pdf",
   "yavapai":"https://www.azauditor.gov/sites/default/files/2026-03/YavapaiCountyJune%2030_2025AnnualComprehensiveFinancialReport_0.pdf",
   "pima":"https://www.azauditor.gov/sites/default/files/2026-03/PimaCountyJune30_2025FinancialReport.pdf"}
for k,u in U.items():
    try:
        r=S.get(u,timeout=180); R=PdfReader(io.BytesIO(r.content)); hits=[]
        for i,p in enumerate(R.pages):
            t=p.extract_text() or ""
            if i>60 and (re.search(r"Overlapping",t,re.I) or (k=="pima" and re.search(r"Fire Dist",t))): hits.append((i,t[:7000]))
        out[k]={"n":len(R.pages),"hits":hits[:8]}
    except Exception as e: out[k]=str(e)
for c in ("pinal-county","yavapai-county","pima-county"):
    try:
        r=S.get(f"https://www.azauditor.gov/reports-publications/counties/{c}",timeout=60); out["idx_"+c]=[r.status_code]+sorted(set(re.findall(r'href="([^"]*(?:Financial|ACFR)[^"]*\.pdf)"',r.text)))[:20]
    except Exception as e: out["idx_"+c]=str(e)
json.dump(out,open("probe/out.json","w"),indent=1)
