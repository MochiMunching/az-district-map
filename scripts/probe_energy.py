import re, json, requests
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})
def sb(q):
    r = S.get("https://www.sciencebase.gov/catalog/items", params={"q": q, "format": "json", "fields": "title,files,parentId", "max": 8}, timeout=120)
    print(f"\n=== sciencebase '{q}': {r.status_code}")
    for it in r.json().get("items", []):
        print("ITEM", it["id"], it.get("title"))
        for f in it.get("files", []) or []:
            print("    ", f.get("name"), f.get("size"), f.get("downloadUri") or f.get("url"))
for q in ["Public supply water use reanalysis HUC12 deliveries estimates", "Irrigation water use reanalysis 2000-20 HUC12 month year", "irrigation water use estimates HUC12 2000-2020 withdrawals", "thermoelectric water use reanalysis power plant 2008-2020 estimates"]:
    try: sb(q)
    except Exception as e: print("ERR", e)
r = S.get("https://www.eia.gov/electricity/data/water/", timeout=60); print("\n=== eia water", r.status_code)
print(sorted(set(re.findall(r'href="([^"]+\.(?:xlsx|zip|csv))"', r.text)))[:40])
r = S.get("https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer/6/query", params={"where": "states LIKE '%AZ%'", "returnCountOnly": "true", "f": "json"}, timeout=120)
print("\n=== wbd huc12 count", r.status_code, r.text[:300])
