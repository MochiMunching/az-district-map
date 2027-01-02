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
B="https://www.sos.state.co.us/pubs/elections/"
K,_=links(B+"VoterRegNumbers/VoterRegNumbers.html",r"xlsx|xls\b",30)
if K: book(K[0][0]); 
K,_=links(B+"Results/Archives.html",r"2026|2024",40)
for q in [k for k in K if re.search("precinct|turnout|general.*xlsx",k[0]+k[1],re.I)][:6]:
    if ".xls" in q[0]: book(q[0],4)
links("https://dpt.colorado.gov/annual-reports",r"annual report|drive|pdf|xls")
K,t=links("https://leg.colorado.gov/session-schedule",r"hearing|committee|calendar",15); P(re.sub(r"<[^>]+>|\s+"," ",t)[2000:3500])
links("https://leg.colorado.gov/content/committees",r"committees/",60)
for u in ("https://leg.colorado.gov/api","https://leg.colorado.gov/open-data","https://data.colorado.gov/api/catalog/v1?q=precinct&domains=data.colorado.gov&limit=8","https://www.arcgis.com/sharing/rest/search?f=json&num=20&q=colorado%20voting%20precincts%202024%20type:%22Feature%20Service%22","https://www.arcgis.com/sharing/rest/search?f=json&num=20&q=colorado%20statewide%20precincts%20type:%22Feature%20Service%22"):
    try:
        r=S.get(u,timeout=60); P("##",u,r.status_code)
        try: j=r.json(); [P("   ",x.get("title") or x["resource"]["name"],x.get("url") or x["resource"]["id"],x.get("owner")) for x in j.get("results",[])]
        except ValueError: P(re.sub(r"<[^>]+>|\s+"," ",r.text)[:600])
    except Exception as e: P("!!",u,e)
