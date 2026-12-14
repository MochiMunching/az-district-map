import requests, re, json, io
from pypdf import PdfReader
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
out={}
for u in ("https://azdor.gov/sites/default/files/document/REPORTS_2024_LevyTaxWorksheet_0.pdf","https://www.azdor.gov/sites/default/files/document/REPORTS_2024_LevyTaxWorksheet_0.pdf",
          "https://azdor.gov/sites/default/files/document/REPORTS_2025_LevyTaxWorksheet.pdf","https://azdor.gov/sites/default/files/document/REPORTS_2025_LevyTaxWorksheet_0.pdf",
          "https://azdor.gov/sites/default/files/document/REPORTS_2026_LevyTaxWorksheet.pdf"):
    try:
        r=S.get(u,timeout=120); o={"status":r.status_code,"len":len(r.content),"pdf":r.content[:4]==b"%PDF"}
        if o["pdf"]:
            R=PdfReader(io.BytesIO(r.content)); o["n"]=len(R.pages)
            o["fire"]=[(i,R.pages[i].extract_text()[:5000]) for i in range(len(R.pages)) if "Fire District Levy" in (R.pages[i].extract_text() or "")][:3]
        out[u]=o
    except Exception as e: out[u]=str(e)
try:
    r=S.get("https://azdor.gov/reports-statistics-and-legal-research/property-tax-reports",timeout=60); out["page"]=[r.status_code]+sorted(set(re.findall(r'href="([^"]*LevyTax[^"]*)"',r.text)))
except Exception as e: out["page"]=str(e)
json.dump(out,open("probe/out.json","w"),indent=1)
