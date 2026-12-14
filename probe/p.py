import requests, re, json, io
from pypdf import PdfReader
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
r=S.get("https://www.azauditor.gov/sites/default/files/2026-03/PimaCountyJune30_2025FinancialReport.pdf",timeout=180); R=PdfReader(io.BytesIO(r.content))
out["pima"]={i:R.pages[i].extract_text() for i in range(185,193)}
for u in ("https://www.pinal.gov/195/Treasurer","https://www.pinal.gov/DocumentCenter/Index/","https://www.yavapaiaz.gov/County-Government/Treasurer"):
    try: r=S.get(u,timeout=60); out[u]=[r.status_code]+sorted(set(re.findall(r'href="([^"]*(?:[Tt]ax[ -_]?[Rr]ate|[Ll]ev(?:y|ies))[^"]*)"',r.text)))[:30]
    except Exception as e: out[u]=str(e)
json.dump(out,open("probe/out.json","w"),indent=1)
