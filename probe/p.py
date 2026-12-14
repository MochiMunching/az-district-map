import requests, re, json, io
from pypdf import PdfReader
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
links=set()
for u in ["https://azsos.gov/node/130","https://azsos.gov/elections/results-data/voter-registration-statistics","https://azsos.gov/elections/voter-registration-historical-election-data"]:
    try:
        r=S.get(u,timeout=60); out[u]=r.status_code; links|=set(re.findall(r'https?://apps\.azsos\.gov/election/VoterReg/20\d\d/[^"\'<> ]+',r.text))|set("https://apps.azsos.gov"+x for x in re.findall(r'"(/election/VoterReg/20\d\d/[^"]+)"',r.text))
    except Exception as e: out[u]=repr(e)
out["links"]=sorted(links)[-40:]
cands=[l for l in links if "State-Voter-Registration" in l or "State_Voter_Registration" in l]
for m in ["October","November","General","September"]:
    cands.append(f"https://apps.azsos.gov/election/VoterReg/2026/State-Voter-Registration_{m}_2026.pdf")
for u in cands[::-1]:
    try:
        r=S.get(u,timeout=60)
        if r.status_code==200 and r.content[:4]==b"%PDF":
            rd=PdfReader(io.BytesIO(r.content)); out["got"]=u; out["pages"]=len(rd.pages)
            out["text"]=[rd.pages[i].extract_text()[:2500] for i in range(min(5,len(rd.pages)))]
            break
        else: out.setdefault("miss",[]).append([u,r.status_code])
    except Exception as e: out.setdefault("miss",[]).append([u,repr(e)])
json.dump(out,open("probe/out.json","w"),indent=1)
