import requests, re, json
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
r=S.get("https://www.to.pima.gov/pctoDocs/?activeTab=TaxLeviesAndRates",timeout=60); t=r.text
out["pdfs"]=sorted(set(re.findall(r'(?:href|data-[a-z]+)="([^"]+\.(?:pdf|xlsx?|csv))"',t,re.I)))
i=t.find("TaxLeviesAndRates"); out["ctx"]=[t[m.start()-300:m.end()+1500] for m in re.finditer("TaxLeviesAndRates",t)][:4]
out["ajax"]=sorted(set(re.findall(r'url\s*:\s*["\']([^"\']+)["\']',t)))+sorted(set(re.findall(r'\$\.(?:get|post|ajax|getJSON)\(\s*["\']([^"\']+)',t)))
json.dump(out,open("probe/out.json","w"),indent=1)
