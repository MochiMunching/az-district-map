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
book(B+"VoterRegNumbers/2026/NovemberStatistics2026.xlsx",5)
K,_=links(B+"VoterRegNumbers/VoterRegNumbers.html",r"Statistics",3)
j=S.get("https://services5.arcgis.com/b1fZk1fY2MHCTEXz/arcgis/rest/services/ElectionGeography_public/FeatureServer?f=json").json(); P([(l["id"],l["name"]) for l in j.get("layers",[])],j.get("description","")[:300])
for l in j.get("layers",[])[:3]:
    q=S.get(f"https://services5.arcgis.com/b1fZk1fY2MHCTEXz/arcgis/rest/services/ElectionGeography_public/FeatureServer/{l['id']}/query?where=1=1&outFields=*&resultRecordCount=2&returnGeometry=false&f=json").json(); P(l["name"],[f["attributes"] for f in q.get("features",[])])
for q in ("colorado precincts","CO precincts 2024","Colorado voter precincts","Colorado election precinct boundaries","statewide voting precincts Colorado SOS"):
    r=S.get("https://www.arcgis.com/sharing/rest/search",params={"f":"json","num":25,"q":q+' (type:"Feature Service" OR type:"Shapefile" OR type:"File Geodatabase")',"sortField":"modified","sortOrder":"desc"}).json(); P("##",q,[(x["title"],x["type"],x["url"],x["owner"]) for x in r["results"]][:25])
r=S.get("https://raw.githubusercontent.com/nvkelso/election-geodata/master/README.md"); P(r.status_code)
for u in ("https://gis.dola.colorado.gov/arcgis/rest/services?f=json","https://services3.arcgis.com/66aUo8zsujfVXRIT/arcgis/rest/services?f=json","https://demography.dola.colorado.gov/assets/html/gis.html"):
    try: r=S.get(u,timeout=40); P("##",u,r.status_code,re.findall(r"[^\"<>]*[Pp]recinct[^\"<>]*",r.text)[:12])
    except Exception as e: P("!!",u,str(e)[:100])
r=S.get("https://drive.google.com/uc?export=download&id=1o7SdDlCCAR98_LLksjL0tOga84z6QWNJ",timeout=300); P("drive",r.status_code,r.headers.get("content-type"),len(r.content))
if r.content[:4]==b"%PDF":
    open("/tmp/a.pdf","wb").write(r.content); import subprocess; t=subprocess.run(["pdftotext","-layout","/tmp/a.pdf","-"],capture_output=True,text=True).stdout; pg=t.split("\f"); P("pages",len(pg)); [P(i,re.sub(r"\s+"," ",x)[:150]) for i,x in enumerate(pg)][:0]
    for i,x in enumerate(pg):
        if re.search(r"Alamosa",x) and re.search(r"Yuma|Boulder",x): P("---- page",i); P("\n".join(x.split("\n")[:16]))
else: P(r.text[:500])
r=S.get("https://leg.colorado.gov/session-schedule"); t=r.text; i=t.find("/agenda/committee/"); P(t[max(0,i-5000):i+1500])
r=S.get("https://leg.colorado.gov/agenda/committee/2026121015345721"); P(re.sub(r"<script.*?</script>","",r.text,flags=re.S)[9000:15000])
L.close()
