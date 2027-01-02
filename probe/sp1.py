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


import subprocess,time
B="https://www.sos.state.co.us/pubs/elections/"
book(B+"VoterRegNumbers/2026/NovemberStatistics2026.xlsx",6); time.sleep(5)
r=S.get(B+"Results/2026/2026GeneralStateAbstractofResultsCast.pdf",timeout=200); P("abstract",r.status_code,len(r.content))
if r.ok:
    open("/tmp/b.pdf","wb").write(r.content); pg=subprocess.run(["pdftotext","-layout","/tmp/b.pdf","-"],capture_output=True,text=True).stdout.split("\f"); P(len(pg))
    k=[i for i,x in enumerate(pg) if re.search(r"ballots cast|turnout|active voters",x,re.I)]; P("turnout pages",k[:20]); [P("-----",i,"\n"+"\n".join(pg[i].split("\n")[:22])) for i in k[:3]]
r=S.get("https://drive.google.com/uc?export=download&id=1o7SdDlCCAR98_LLksjL0tOga84z6QWNJ",timeout=300); open("/tmp/a.pdf","wb").write(r.content); pg=subprocess.run(["pdftotext","-layout","-f","1052","-l","1053","/tmp/a.pdf","-"],capture_output=True,text=True).stdout; P(pg)
def main(u):
    r=S.get(u,timeout=60); t=re.sub(r"<(script|style|nav|header|footer).*?</\1>","",r.text,flags=re.S); i=t.find("<main"); P("##",u,r.status_code); return t[i:]
t=main("https://leg.colorado.gov/committees/2026A/year-round/JointBudgetCommittee"); P(re.sub(r"\n\s*\n+","\n",t)[:5000])
t=main("https://leg.colorado.gov/committees"); P(sorted(set(re.findall(r'href="(/committees/[^"]+)"',t)))[:60])
t=main("https://leg.colorado.gov/agenda/committee/2026121015345721"); P(re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",t))[:2500])
t=main("https://leg.colorado.gov/legislators"); P(re.sub(r"\n\s*\n+","\n",t)[1500:4000])
L.close()
