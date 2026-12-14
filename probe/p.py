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
pdf("abstract","https://azdor.gov/sites/default/files/document/PROPERTY_AbstractAssessmentRoll.pdf",[24,25,26,27,40,100,101,102,103,104,105,106,120,121,140,141])
for f in ("Retail-017-FY23","Retail-017-FY23-1","Retail-017-FY23-2","Retail-017-FY20","Retail-017-FY19","Restaurant-Bar-011-FY26","Hotel-044-FY26","Retail-017-FY26"):
    try: r=S.head(f"https://in.nau.edu/wp-content/uploads/sites/212/{f}.pdf",timeout=60,allow_redirects=True); out["head_"+f]=r.status_code
    except Exception as e: out["head_"+f]=str(e)
for u in ("https://in.nau.edu/economic-policy-institute/arizona-hospitality-research-resource-center/","https://in.nau.edu/economic-policy-institute/tax-collections/","https://in.nau.edu/ahrrc/","https://in.nau.edu/economic-policy-institute/city-tax-collections/"):
    try:
        r=S.get(u,timeout=60); out[u]=[r.status_code]+sorted(set(re.findall(r'https://in\.nau\.edu/wp-content/uploads/sites/212/[^"\']+\.pdf',r.text)))[:400]
    except Exception as e: out[u]=str(e)
json.dump(out,open("probe/out.json","w"),indent=1)
