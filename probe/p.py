import requests, json
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
out={}
for q in ['Pinal County Voting Precincts','Pinal Election Precincts','Yuma County Voting Precincts','Yuma Precincts','Gila County Precincts','Graham County Voting Precincts','Greenlee County Precincts','La Paz County Precincts','Santa Cruz County Arizona Precincts','Apache County Precincts','Arizona voting precincts statewide','Arizona precincts 2024']:
    r=S.get("https://www.arcgis.com/sharing/rest/search",params={"q":q+' type:"Feature Service"',"f":"json","num":10},timeout=60).json()
    out["s:"+q]=[(i["title"],i["owner"],i.get("url"),i.get("modified")) for i in r.get("results",[])]
json.dump(out,open("probe/out.json","w"),indent=1,default=str)
