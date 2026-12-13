import io, csv, json, re, zipfile, requests, openpyxl
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})
def get(u):
    try: r = S.get(u, timeout=240); print(f"\n=== {u}: {r.status_code} {len(r.content)} {r.headers.get('content-type')}"); return r if r.status_code == 200 else None
    except Exception as e: print(f"\n=== {u}: ERROR {e}")
# ADWR GIS server catalog
r = get("https://azwatermaps.azwater.gov/arcgis/rest/services?f=json")
if r:
    j = r.json(); print(j.get("folders")); print([s["name"] for s in j.get("services", [])])
    for fo in j.get("folders", []):
        r2 = get(f"https://azwatermaps.azwater.gov/arcgis/rest/services/{fo}?f=json")
        if r2: print([ (s["name"], s["type"]) for s in r2.json().get("services", [])])
get("https://www.azwater.gov/sites/default/files/2022-07/03_2022OD_Dashboard_Data_2.xlsx")
r = get("https://water.usgs.gov/watuse/data/2015/usco2015v2.0.csv")
if r: print(r.text[:600])
def head(zurl, members, rows=8):
    r = get(zurl); zf = zipfile.ZipFile(io.BytesIO(r.content))
    for m in members:
        name = next(n for n in zf.namelist() if m in n)
        wb = openpyxl.load_workbook(io.BytesIO(zf.read(name)), read_only=True, data_only=True)
        for ws in wb.worksheets[:3]:
            print(f"--- {name} / {ws.title}")
            for i, row in enumerate(ws.iter_rows(values_only=True)):
                print([c for c in row][:40]);
                if i >= rows: break
        if "Sales_Ult" in name:
            ws = wb.worksheets[0]
            for row in ws.iter_rows(values_only=True):
                if row and "AZ" in [str(c) for c in row[:8]]: print("AZ:", row[:30])
head("https://www.eia.gov/electricity/data/eia861/zip/f8612025.zip", ["Sales_Ult_Cust_2025", "Utility_Data", "Service_Territory"], 4)
head("https://www.eia.gov/electricity/data/eia860/xls/eia8602025.zip", ["2___Plant", "4___Owner", "3_1_Generator"], 3)
head("https://www.eia.gov/electricity/data/eia923/xls/f923_2025.zip", ["Schedules_2_3_4_5"], 7)
r = get("https://data.openei.org/files/6219/AZ-2022-LEAD-data.zip")
zf = zipfile.ZipFile(io.BytesIO(r.content))
rd = csv.DictReader(io.TextIOWrapper(zf.open("AZ AMI Census Tracts 2022.csv"), encoding="utf-8"))
tot = {}; n = 0
for row in rd:
    if n < 3: print(row)
    n += 1
    t = tot.setdefault(row["FIP"], [0,0,0,0,0])
    def f(k):
        try: return float(row[k] or 0)
        except: return 0
    t[0]+=f("UNITS"); t[1]+=f("ELEP*UNITS"); t[2]+=f("ELEP UNITS"); t[3]+=f("HINCP*UNITS"); t[4]+=f("GASP*UNITS")
print(n, "rows", len(tot), "tracts")
for k in list(tot)[:5]: t = tot[k]; print(k, t, "elec avg", t[1]/max(t[2],1), "inc avg", t[3]/max(t[0],1))
