import io, json, re, zipfile, requests
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})
def show(label, url, n=600, z=False):
    try:
        r = S.get(url, timeout=180)
        print(f"\n=== {label}: {r.status_code} {len(r.content)} bytes {r.headers.get('content-type')}")
        if r.status_code != 200: print(r.text[:300]); return None
        if z:
            zf = zipfile.ZipFile(io.BytesIO(r.content)); print([ (i.filename, i.file_size) for i in zf.infolist()][:60]); return zf
        print(r.text[:n]); return r
    except Exception as e:
        print(f"\n=== {label}: ERROR {e}")
q = "/query?where=state%3D%27AZ%27&outFields=*&returnGeometry=false&f=json"
for lbl, base in [("nasa hifld", "https://maps.nccs.nasa.gov/mapping/rest/services/hifld_open/energy/FeatureServer/26"),
                  ("services6", "https://services6.arcgis.com/tboeqGwETr5ppr5Q/ArcGIS/rest/services/Electric_Retail_Service_Territories/FeatureServer/0"),
                  ("pnnl", "https://eedgis.pnnl.gov/arcgis/rest/services/Hosted/Electric_Service_Territories/FeatureServer/0"),
                  ("services1", "https://services1.arcgis.com/Hp6G80Pky0om7QvQ/ArcGIS/rest/services/Retail_Service_Territories/FeatureServer/0")]:
    r = show(lbl, base + q, 200)
    if r:
        try:
            j = r.json(); fs = j.get("features", [])
            print(len(fs), "features"); 
            for f in fs[:40]: a = f["attributes"]; print({k: a.get(k) for k in a if k.lower() in ("id","name","type","customers","retail_mwh","source","sourcedate","year","holding_co","regulated","cntrl_area","plan_area","val_date")})
        except Exception as e: print("json err", e)
for y in (2025, 2024):
    zf = show(f"eia861 {y}", f"https://www.eia.gov/electricity/data/eia861/zip/f861{y}.zip", z=True)
    if zf: break
for y in (2025, 2024):
    zf = show(f"eia860 {y}", f"https://www.eia.gov/electricity/data/eia860/xls/eia860{y}.zip", z=True)
    if zf: break
for y in (2025, 2024):
    zf = show(f"eia923 {y}", f"https://www.eia.gov/electricity/data/eia923/xls/f923_{y}.zip", z=True)
zf = show("lead AZ", "https://data.openei.org/files/6219/AZ-2022-LEAD-data.zip", z=True)
if zf:
    for i in zf.infolist()[:3]:
        print(i.filename, zf.read(i)[:700])
show("gazetteer tracts", "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/2024_gaz_tracts_04.txt", 300)
show("ghg facility 2023", "https://data.epa.gov/efservice/PUB_DIM_FACILITY/STATE/=/AZ/YEAR/=/2023/ROWS/0:2/JSON", 1500)
show("ghg facility 2024", "https://data.epa.gov/efservice/PUB_DIM_FACILITY/STATE/=/AZ/YEAR/=/2024/ROWS/0:1/JSON", 400)
show("ghg sector 2023", "https://data.epa.gov/efservice/PUB_FACTS_SECTOR_GHG_EMISSION/YEAR/=/2023/ROWS/0:3/JSON", 900)
show("ghg sector dim", "https://data.epa.gov/efservice/PUB_DIM_SECTOR/JSON", 1500)
r = show("adwr collection", "https://infoshare.azwater.gov/docushare/dsweb/View/Collection-23506", 300)
if r:
    for m in re.finditer(r'href="([^"]+)"[^>]*>([^<]{3,120})<', r.text):
        if "Document" in m.group(1) or "Get" in m.group(1): print(m.group(1), "|", m.group(2).strip())
