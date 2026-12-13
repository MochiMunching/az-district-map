"""Temporary probe: prints the layout of school data sources (removed after schools.py is written)."""
import json, requests, io, zipfile
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map"})
def show(label, url, **kw):
    try:
        r = S.get(url, timeout=120, **kw); print(f"== {label}: {r.status_code} {len(r.content)} bytes")
        return r
    except Exception as e:
        print(f"== {label}: {e}")
r = show("MAG layer 21 info", "https://geo.azmag.gov/arcgis/rest/services/readon/MapLIT_Service_2025/MapServer/21?f=pjson")
if r is not None and r.ok:
    j = r.json(); print("name", j.get("name"), "geom", j.get("geometryType"), "maxRecordCount", j.get("maxRecordCount")); print("fields", [(f["name"], f.get("alias")) for f in j.get("fields", [])])
r = show("MAG service layers", "https://geo.azmag.gov/arcgis/rest/services/readon/MapLIT_Service_2025/MapServer?f=pjson")
if r is not None and r.ok:
    print([(l["id"], l["name"]) for l in r.json().get("layers", [])])
r = show("MAG layer 21 sample", "https://geo.azmag.gov/arcgis/rest/services/readon/MapLIT_Service_2025/MapServer/21/query?where=1%3D1&outFields=*&resultRecordCount=3&f=json")
if r is not None and r.ok:
    print(json.dumps(r.json().get("features", [])[:3])[:2500])
    c = S.get("https://geo.azmag.gov/arcgis/rest/services/readon/MapLIT_Service_2025/MapServer/21/query?where=1%3D1&returnCountOnly=true&f=json", timeout=60).json(); print("count", c)
for y in (2023, 2022):
    r = show(f"urban district directory {y}", f"https://educationdata.urban.org/api/v1/school-districts/ccd/directory/{y}/?fips=4")
    if r is not None and r.ok:
        j = r.json(); print("count", j.get("count"), "keys", list(j["results"][0].keys()) if j.get("results") else None); print(json.dumps(j["results"][:1])[:1500]); break
for y in (2022, 2021, 2020):
    r = show(f"urban district finance {y}", f"https://educationdata.urban.org/api/v1/school-districts/ccd/finance/{y}/?fips=4")
    if r is not None and r.ok and r.json().get("results"):
        j = r.json(); print("count", j.get("count"), "keys", list(j["results"][0].keys())); print(json.dumps(j["results"][:1])[:1500]); break
for y in (2023, 2022):
    r = show(f"urban schools directory {y}", f"https://educationdata.urban.org/api/v1/schools/ccd/directory/{y}/?fips=4&page=1")
    if r is not None and r.ok:
        j = r.json(); print("count", j.get("count"), "next", j.get("next")); print(json.dumps(j["results"][:1])[:1500]); break
for t in ("UNSD", "ELSD", "SCSD"):
    for y in (2025, 2024):
        r = show(f"tiger {t} {y}", f"https://www2.census.gov/geo/tiger/TIGER{y}/{t}/tl_{y}_04_{t.lower()}.zip")
        if r is not None and r.ok:
            print(zipfile.ZipFile(io.BytesIO(r.content)).namelist()); break
