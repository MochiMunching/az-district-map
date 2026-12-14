import requests, re, json, io
from pypdf import PdfReader
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
def pdf(name,url,pages=None,full=False):
    try:
        r=S.get(url,timeout=180); o={"status":r.status_code,"len":len(r.content),"ct":r.headers.get("content-type")}
        if r.status_code==200 and r.content[:4]==b"%PDF":
            R=PdfReader(io.BytesIO(r.content)); o["pages"]=len(R.pages)
            ps=pages if pages else range(min(len(R.pages),4))
            o["text"]={i:R.pages[i].extract_text()[:6000 if not full else 30000] for i in ps if i<len(R.pages)}
        out[name]=o
    except Exception as e: out[name]={"err":str(e)}
pdf("abstract","https://azdor.gov/sites/default/files/document/PROPERTY_AbstractAssessmentRoll.pdf",[0,6,7,8,9,10,11,12,16,17,18,19,20,21])
for y in ("2026","2025"):
    for suf in ("","_0"):
        pdf(f"levy{y}{suf}",f"https://azdor.gov/sites/default/files/document/REPORTS_{y}_LevyTaxWorksheet{suf}.pdf",[0,1,2,3,4,5,6,7])
pdf("levy2024","https://azdor.gov/sites/default/files/document/REPORTS_2024_LevyTaxWorksheet_0.pdf",[0,1,2,3,4,5,6,7,8])
pdf("maricopa","https://www.maricopa.gov/DocumentCenter/View/122845/Tax-Levy-2026-PDF",[0,1,2,10,20,30,40,52])
pdf("nau_retail","https://in.nau.edu/wp-content/uploads/sites/212/Retail-017-FY26.pdf",[0,1,2,3])
for f in ("Retail-017-FY27","Retail-017-FY25","Retail-017-FY24","Retail-017-FY23","Retail-017-FY22","Retail-017-FY21","Retail-017-FY20"):
    try: r=S.head(f"https://in.nau.edu/wp-content/uploads/sites/212/{f}.pdf",timeout=60,allow_redirects=True); out["head_"+f]=r.status_code
    except Exception as e: out["head_"+f]=str(e)
try:
    r=S.get("https://in.nau.edu/economic-policy-institute/",timeout=60); out["nau_page"]=sorted(set(re.findall(r'https://in\.nau\.edu/wp-content/uploads/sites/212/[^"\']+\.pdf',r.text)))[:300]
except Exception as e: out["nau_page"]=str(e)
try:
    r=S.get("https://azdor.gov/business/property-tax/property-tax-publications",timeout=60); out["ador_pub"]=sorted(set(re.findall(r'href="([^"]+\.pdf)"',r.text)))
    r=S.get("https://azdor.gov/reports-statistics-and-legal-research/property-tax-reports",timeout=60); out["ador_rep"]=[r.status_code]+sorted(set(re.findall(r'href="([^"]+\.pdf)"',r.text)))
except Exception as e: out["ador_pub"]=str(e)
json.dump(out,open("probe/out.json","w"),indent=1)
