import requests
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
r=S.get("https://apps.azsos.gov/election/VoterReg/2026/State-Voter-Registration-November-2026.csv",timeout=60)
open("probe/reg.csv","wb").write(r.content); print(r.status_code, len(r.content))
