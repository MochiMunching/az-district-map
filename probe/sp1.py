import requests,re,io,openpyxl,traceback
from urllib.parse import urljoin
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
L=open("probe/sp1.log","w"); P=lambda *a:print(*a,file=L,flush=True)
def links(u,pat,n=40):
    try: r=S.get(u,timeout=60); P("##",u,r.status_code,len(r.text)); K=[(urljoin(r.url,a),re.sub(r"<[^>]+>|\s+"," ",t).strip()[:90]) for a,t in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',r.text,re.S)]; K=[k for k in K if re.search(pat,k[0]+" "+k[1],re.I)]; [P("  ",k) for k in K[:n]]; return K,r.text
    except Exception as e: P("!!",u,e); return [],""
def book(u,rows=6):
    try:
        r=S.get(u,timeout=180); P("==",u,r.status_code,len(r.content)); wb=openpyxl.load_workbook(io.BytesIO(r.content),read_only=True,data_only=True)
        for w in wb.worksheets[:25]:
            R=list(w.iter_rows(max_row=rows,values_only=True)); P("  [",w.title,w.max_row,w.max_column,"]"); [P("    ",[c for c in x if c is not None][:16]) for x in R]
    except Exception as e: P("!!",u,str(e)[:200])



def main(u):
    r=S.get(u,timeout=60); t=re.sub(r"<(script|style|select).*?</\1>","",r.text,flags=re.S); i=t.find("<main"); P("##",u,r.status_code); return t[i:]
t=main("https://leg.colorado.gov/committees/2026A/house/Education"); P(re.sub(r"\n\s*\n+","\n",t)[2000:9000])
t=main("https://leg.colorado.gov/committees"); P(sorted(set(re.findall(r'(?:href|value|url)="(/committees[^"]+)"',t))))
for u in ("https://leg.colorado.gov/committees?sess=2027a","https://leg.colorado.gov/committees/2027A/house/Education","https://leg.colorado.gov/legislators?sess=2027a"): r=S.get(u); P(u,r.status_code,r.url,len(r.text),"2027" in r.text, re.findall(r'href="(/legislators/[^"]+)"',r.text)[:5])
r=S.get("https://leg.colorado.gov/session-schedule"); t=r.text; P(re.findall(r'<h3 class="text-center">([^<]+)',t))
wb=openpyxl.load_workbook(io.BytesIO(S.get("https://www.sos.state.co.us/pubs/elections/Results/2026/2026GeneralCandidateResults.xlsx").content),read_only=True); R=list(wb.worksheets[0].iter_rows(values_only=True)); P(sorted({x[0] for x in R if x[0]})[:400])
L.close()
