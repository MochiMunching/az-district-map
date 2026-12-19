import requests, json, re, concurrent.futures as cf, time
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 az-district-map zoning probe"
def get(u, **k):
    try:
        r = S.get(u, timeout=25, **k); return r
    except Exception as e: return None
def js(u, **k):
    r = get(u, **k)
    try: return r.json() if r is not None and r.ok else None
    except Exception: return None
cities = {f["properties"]["name"]: f["properties"]["lbl"] for f in json.load(open("data/cities.json"))["features"]}
out = {"roots": {}, "agol": [], "layers": {}, "codes": {}}
ROOTS = ["https://maps.phoenix.gov/pub/rest/services", "https://gis.tucsonaz.gov/public/rest/services", "https://gis.maricopa.gov/arcgis/rest/services", "https://gis.maricopa.gov/planning/rest/services",
 "https://geo.azmag.gov/arcgis/rest/services", "https://gis.mesaaz.gov/arcgis/rest/services", "https://maps.mesaaz.gov/arcgis/rest/services", "https://maps.gilbertaz.gov/arcgis/rest/services",
 "https://gis.chandleraz.gov/arcgis/rest/services", "https://maps.scottsdaleaz.gov/arcgis/rest/services", "https://gis.tempe.gov/arcgis/rest/services", "https://gis.glendaleaz.com/arcgis/rest/services",
 "https://gis.peoriaaz.gov/arcgis/rest/services", "https://gis.surpriseaz.gov/arcgis/rest/services", "https://gis.yumaaz.gov/arcgis/rest/services", "https://gis.flagstaffaz.gov/arcgis/rest/services",
 "https://gis.pinal.gov/mapping/rest/services", "https://gis.pinalcountyaz.gov/arcgis/rest/services", "https://gis.yavapaiaz.gov/arcgis/rest/services", "https://gis.mohave.gov/arcgis/rest/services",
 "https://gis.goodyearaz.gov/arcgis/rest/services", "https://gis.avondaleaz.gov/arcgis/rest/services", "https://gis.buckeyeaz.gov/arcgis/rest/services", "https://gis.coconino.az.gov/arcgis/rest/services",
 "https://gis.casagrandeaz.gov/arcgis/rest/services", "https://gis.prescott-az.gov/arcgis/rest/services", "https://gis.lakehavasucity.az.gov/arcgis/rest/services", "https://gis.orovalleyaz.gov/arcgis/rest/services",
 "https://gis.maranaaz.gov/arcgis/rest/services", "https://gis.cochise.az.gov/arcgis/rest/services", "https://gis.yumacountyaz.gov/arcgis/rest/services", "https://gis.sierravistaaz.gov/arcgis/rest/services"]
ZRE = re.compile(r"zon", re.I); SVCRE = re.compile(r"zon|plan|land|pds|p&d|dev|public|open|od|base|parcel|community", re.I)
def walk(root):
    found = []; top = js(root + "?f=json")
    if not top: return root, None
    svcs = list(top.get("services", [])); folders = top.get("folders", [])[:40]
    for fd in folders:
        d = js(f"{root}/{fd}?f=json"); svcs += (d or {}).get("services", [])
    for s in svcs:
        if s.get("type") not in ("MapServer", "FeatureServer") or not SVCRE.search(s["name"]): continue
        su = f"{root}/{s['name']}/{s['type']}"; d = js(su + "?f=json")
        for l in (d or {}).get("layers", []):
            if ZRE.search(l.get("name", "")) or ZRE.search(s["name"]): found.append({"url": f"{su}/{l['id']}", "name": l["name"], "svc": s["name"]})
    return root, found
with cf.ThreadPoolExecutor(12) as ex:
    for root, f in ex.map(walk, ROOTS): out["roots"][root] = f; print(root, None if f is None else len(f), flush=True)
qs = ['zoning arizona', 'zoning AZ city', 'zoning town arizona'] + [f'zoning "{c}"' for c in sorted(cities, key=lambda c: -0)][:0]
big = ["Phoenix","Tucson","Mesa","Chandler","Gilbert","Glendale","Scottsdale","Peoria","Tempe","Surprise","San Tan Valley","Yuma","Avondale","Goodyear","Flagstaff","Buckeye","Lake Havasu City","Casa Grande","Maricopa","Sierra Vista","Prescott Valley","Oro Valley","Prescott","Bullhead City","Apache Junction","Marana","El Mirage","Kingman","Queen Creek","Sahuarita","Florence","Fountain Hills","Nogales","Douglas","Eloy","Payson","Somerton","Paradise Valley","Coolidge","Cottonwood","Camp Verde","Chino Valley","Show Low","Sedona","Winslow","Safford","Page","Wickenburg","Litchfield Park","Tolleson","Cave Creek","Youngtown","Pinal County","Maricopa County","Yavapai County","Mohave County","Coconino County","Cochise County","Yuma County","Navajo County","Gila County"]
seen = set()
for q in ["zoning arizona"] + [f"zoning {c}" for c in big]:
    for start in (1, 101) if q == "zoning arizona" else (1,):
        d = js("https://www.arcgis.com/sharing/rest/search", params={"f": "json", "num": 100, "start": start, "q": f'({q}) AND (type:"Feature Service" OR type:"Map Service")'})
        for it in (d or {}).get("results", []):
            if it["id"] in seen: continue
            seen.add(it["id"]); out["agol"].append({"q": q, "title": it.get("title"), "url": it.get("url"), "owner": it.get("owner"), "access": it.get("access"), "modified": it.get("modified"), "snippet": (it.get("snippet") or "")[:150], "extent": it.get("extent")})
print("agol", len(out["agol"]), flush=True)
# expand AGOL services in Arizona extent into layers
def inaz(e):
    try: (x0, y0), (x1, y1) = e; return -115.5 < x0 < -108.5 and 31 < y0 < 37.5 and x1 - x0 < 4
    except Exception: return False
cands = [l for f in out["roots"].values() if f for l in f]
for it in out["agol"]:
    if not it["url"] or not inaz(it.get("extent")) or not ZRE.search(it["title"] or ""): continue
    d = js(it["url"].rstrip("/") + "?f=json")
    for l in (d or {}).get("layers", []):
        if ZRE.search(l.get("name", "")) or ZRE.search(it["title"]): cands.append({"url": it["url"].rstrip("/") + f"/{l['id']}", "name": l["name"], "svc": it["title"], "owner": it["owner"]})
print("cands", len(cands), flush=True)
def test(c):
    m = js(c["url"] + "?f=json") or {}
    flds = [f["name"] for f in m.get("fields", []) or []]
    ext = m.get("extent")
    # sample one record + point query near the middle of its extent
    q = js(c["url"] + "/query", params={"where": "1=1", "outFields": "*", "returnGeometry": "false", "resultRecordCount": 3, "f": "json"})
    r = get(c["url"] + "/query", params={"where": "1=1", "returnCountOnly": "true", "f": "json"}, headers={"Origin": "https://mochimunching.github.io"})
    cors = r.headers.get("Access-Control-Allow-Origin") if r is not None else None
    cnt = None
    try: cnt = r.json().get("count")
    except Exception: pass
    return {**c, "geom": m.get("geometryType"), "fields": flds[:40], "sample": [x.get("attributes") for x in (q or {}).get("features", [])][:3], "count": cnt, "cors": cors, "maxRec": m.get("maxRecordCount"), "desc": (m.get("description") or "")[:300], "sr": (ext or {}).get("spatialReference"), "ext": ext}
with cf.ThreadPoolExecutor(10) as ex:
    for t in ex.map(test, cands): out["layers"][t["url"]] = t
print("tested", len(out["layers"]), flush=True)
# zoning ordinance libraries
d = js("https://api.municode.com/Clients/stateAbbr", params={"stateAbbr": "AZ"}); out["codes"]["municode"] = d
for nm, u in [("amlegal", "https://codelibrary.amlegal.com/regions/az"), ("codepublishing", "https://www.codepublishing.com/AZ/"), ("ecode360", "https://ecode360.com/AZ"), ("sterling", "https://sterlingcodifiers.com/codebook/index.php?state=AZ")]:
    r = get(u); out["codes"][nm] = {"status": r.status_code if r is not None else None, "links": sorted(set(re.findall(r'href="([^"]+)"[^>]*>([^<]{2,80})<', r.text)))[:800] if r is not None and r.ok else []}
json.dump(out, open("probe/zoning_probe.json", "w"), indent=1, default=str)
