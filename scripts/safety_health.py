"""Road safety and community health for every Arizona district, county and city. Writes data/safety_health.json.

Runs on GitHub's servers once a month (.github/workflows/housing.yml, "Housing and economy"). Free public
sources, no keys:

  NHTSA FARS     Fatality Analysis Reporting System: every fatal traffic crash, with its location. Each crash is
                 placed in its legislative and congressional district, county and city; counts cover the newest
                 5 years NHTSA has published (final data comes out about 2 years after the crash year).
  CDC PLACES     Model-based estimates of health measures for adults (uninsured, obesity, diabetes, high blood
                 pressure, depression, frequent mental distress, smoking and others) for counties, cities and
                 census tracts. District figures are averages of the tracts whose centers fall in the district,
                 weighted by tract population.

Each part is optional: a source that can't be reached keeps its last good copy.

Run:  pip install requests shapely && python scripts/safety_health.py
"""
import csv, io, json, re, time, zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path
import requests
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
from shapely.validation import make_valid

DATA = Path(__file__).resolve().parent.parent / "data"
OUT = DATA / "safety_health.json"
TODAY = date.today()
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})

FARS = "https://static.nhtsa.gov/nhtsa/downloads/FARS/{y}/National/FARS{y}NationalCSV.zip"
CATALOG = "https://api.us.socrata.com/api/catalog/v1?domains=data.cdc.gov&q={q}&limit=50"
SODA = "https://data.cdc.gov/resource/{id}.json"
MEASURES = {  # PLACES measure id: (label, group)
    "ACCESS2": ("No health insurance (ages 18–64)", "Access"),
    "CHECKUP": ("Routine checkup in the past year", "Access"),
    "DENTAL": ("Dental visit in the past year", "Access"),
    "OBESITY": ("Obesity", "Conditions"),
    "DIABETES": ("Diabetes", "Conditions"),
    "BPHIGH": ("High blood pressure", "Conditions"),
    "CASTHMA": ("Asthma", "Conditions"),
    "CHD": ("Coronary heart disease", "Conditions"),
    "DEPRESSION": ("Depression", "Mental health"),
    "MHLTH": ("Frequent mental distress", "Mental health"),
    "PHLTH": ("Frequent physical distress", "Conditions"),
    "CSMOKING": ("Current smoking", "Behaviors"),
    "BINGE": ("Binge drinking", "Behaviors"),
    "LPA": ("No leisure-time physical activity", "Behaviors"),
    "SLEEP": ("Short sleep (under 7 hours)", "Behaviors"),
    "DISABILITY": ("Any disability", "Conditions"),
    "FOODINSECU": ("Food insecurity", "Social needs"),
    "HOUSINSECU": ("Housing insecurity", "Social needs"),
    "LACKTRPT": ("Lack of reliable transportation", "Social needs"),
    "ISOLATION": ("Feeling socially isolated", "Social needs"),
}


def get(url, **kw):
    for i in range(3):
        try:
            r = S.get(url, timeout=300, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (400, 403, 404):
                return None
        except requests.RequestException as e:
            print(f"  ! {url}: {e}")
        time.sleep(4 * (i + 1))
    return None


def geom(f):
    g = make_valid(shape(f["geometry"]))
    return g if g.is_valid else g.buffer(0)


def regions():
    """[(level, key, geometry)] for districts, counties and cities, plus an index for point lookups."""
    out = []
    for lv, path in (("ld", "ld.json"), ("cd", "cd.json"), ("co", "co.json"), ("cities", "cities.json")):
        for f in json.loads((DATA / path).read_text())["features"]:
            key = f["properties"]["name"] if lv in ("co", "cities") else str(f["properties"]["district"])
            out.append((lv, key, geom(f)))
    tree = STRtree([g for _, _, g in out])
    return out, tree


def locate(pt, regs, tree):
    hits = {}
    for i in tree.query(pt):
        lv, key, g = regs[int(i)]
        if lv not in hits and g.covers(pt):
            hits[lv] = key
    return hits


# ---------- fatal crashes ----------
def fars_year(y):
    r = None
    for url in (FARS.format(y=y), FARS.format(y=y).replace("NationalCSV", "NationalCSV_v2")):
        try:
            r = S.get(url, timeout=300)
        except requests.RequestException as e:
            print(f"  ! fars {y}: {e}"); r = None
        if r is not None and r.status_code == 200:
            break
        print(f"  fars {y}: {url} -> {getattr(r, 'status_code', 'error')}")
        r = None
    if not r:
        return None
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = z.namelist()
    name = next((n for n in names if n.lower().endswith("accident.csv")), None)
    if not name:   # some years nest the tables in a second zip
        inner = next((n for n in names if n.lower().endswith(".zip")), None)
        if inner:
            z = zipfile.ZipFile(io.BytesIO(z.read(inner))); names = z.namelist()
            name = next((n for n in names if n.lower().endswith("accident.csv")), None)
    if not name:
        print(f"  fars {y}: no accident.csv in {names[:12]}"); return None
    rows = csv.DictReader(io.StringIO(z.read(name).decode("latin-1")))
    out = []
    for row in rows:
        row = {re.sub(r"[^A-Z_0-9]", "", k.upper()): v for k, v in row.items() if k}   # some years start with a byte-order mark
        if row.get("STATE") not in ("4", "04"):
            continue
        try:
            lat, lon = float(row.get("LATITUDE", 0)), float(row.get("LONGITUD", 0))
        except ValueError:
            continue
        if not (31 < lat < 37.1 and -115 < lon < -108.9):
            lat = lon = None
        peds = int(float(row.get("PEDS") or row.get("PERNOTMVIT") or 0) or 0)
        out.append({"lat": lat, "lon": lon, "deaths": int(float(row.get("FATALS") or 0)), "peds": peds,
                    "month": int(float(row.get("MONTH") or 0)), "hour": int(float(row.get("HOUR") or 99))})
    return out


def crashes(regs, tree):
    years = {}
    for y in range(TODAY.year - 1, TODAY.year - 9, -1):
        rows = fars_year(y)
        if rows:
            years[y] = rows
            print(f"  fars {y}: {len(rows)} fatal crashes in Arizona")
        elif years:
            print(f"  fars {y}: missing, so the run of years stops at {min(years)}")
            break
        if len(years) == 5:
            break
    if not years:
        print("  fars: not reachable"); return None
    agg = {lv: defaultdict(lambda: {"crashes": 0, "deaths": 0, "ped_crashes": 0, "night": 0, "by_year": defaultdict(int)}) for lv in ("ld", "cd", "co", "cities", "state")}
    unplaced = 0
    newest = max(years)
    points = []
    for y, rows in years.items():
        for c in rows:
            where = locate(Point(c["lon"], c["lat"]), regs, tree) if c["lat"] is not None else {}
            if not where:
                unplaced += 1
            where["state"] = "Arizona"
            for lv, key in where.items():
                a = agg[lv][key]
                a["crashes"] += 1; a["deaths"] += c["deaths"]; a["by_year"][y] += c["deaths"]
                if c["peds"]:
                    a["ped_crashes"] += 1
                if c["hour"] < 6 or 18 <= c["hour"] < 24:
                    a["night"] += 1
            if y == newest and c["lat"] is not None:
                points.append([round(c["lat"], 4), round(c["lon"], 4), c["deaths"], 1 if c["peds"] else 0])
    print(f"  fars: {unplaced} crashes without a usable location (counted statewide only)")
    out = {"years": sorted(years), "points_year": newest, "points": points}
    for lv, d in agg.items():
        out[lv] = {k: {**{x: v[x] for x in ("crashes", "deaths", "ped_crashes", "night")},
                       "by_year": [[str(y), v["by_year"].get(y, 0)] for y in sorted(years)]} for k, v in d.items()}
    return out


# ---------- PLACES ----------
def places_ids():
    """Newest PLACES county, place and tract datasets (they're republished each year under new ids)."""
    found = {}
    for geo in ("County", "Place", "Census Tract"):
        r = get(CATALOG.format(q=requests.utils.quote(f"PLACES Local Data for Better Health {geo} Data")))
        if not r:
            continue
        best = None
        for res in r.json().get("results", []):
            name = res["resource"]["name"]
            m = re.match(rf"PLACES: Local Data for Better Health, {geo} Data (\d{{4}}) release$", name)
            if m and res["resource"].get("type") == "dataset" and (not best or int(m.group(1)) > best[0]):
                best = (int(m.group(1)), res["resource"]["id"], name)
        if best:
            found[geo] = best
    print("  places datasets: " + "; ".join(f"{g}: {v[2]} ({v[1]})" for g, v in found.items()))
    return found


def soda_all(ds, where, select):
    rows, off = [], 0
    while True:
        r = get(SODA.format(id=ds), params={"$where": where, "$select": select, "$limit": 50000, "$offset": off})
        if not r:
            return rows if rows else None
        batch = r.json()
        rows += batch
        if len(batch) < 50000:
            return rows
        off += 50000


def places(regs, tree):
    ids = places_ids()
    if not ids:
        return None
    mlist = ",".join(f"'{m}'" for m in MEASURES)
    where = f"stateabbr='AZ' AND datavaluetypeid='CrdPrv' AND measureid in({mlist})"
    out = {"release": None, "measures": {}, "co": {}, "cities": {}, "ld": {}, "cd": {}, "state": {}}
    city_names = {re.sub(r"[^a-z]", "", f["properties"]["name"].lower()): f["properties"]["name"]
                  for f in json.loads((DATA / "cities.json").read_text())["features"]}
    seen = set()
    for geo, bucket in (("County", "co"), ("Place", "cities")):
        if geo not in ids:
            continue
        year, ds, name = ids[geo]
        out["release"] = out["release"] or year
        rows = soda_all(ds, where, "locationname,measureid,data_value,year")
        for r in rows or []:
            n = r["locationname"]
            key = n if bucket == "co" else city_names.get(re.sub(r"[^a-z]", "", n.lower()))
            if key and r.get("data_value") not in (None, ""):
                out[bucket].setdefault(key, {})[r["measureid"]] = float(r["data_value"]); seen.add(r["measureid"])
                out["measures"].setdefault(r["measureid"], r.get("year"))
        print(f"  places {geo}: {len(out[bucket])} areas")
    if "Census Tract" in ids:
        year, ds, name = ids["Census Tract"]
        rows = soda_all(ds, where, "locationname,measureid,data_value,totalpopulation,geolocation")
        tracts = {}
        for r in rows or []:
            if r.get("data_value") in (None, "") or not r.get("geolocation"):
                continue
            t = tracts.setdefault(r["locationname"], {"pop": float(r.get("totalpopulation") or 0), "pt": r["geolocation"]["coordinates"], "v": {}})
            t["v"][r["measureid"]] = float(r["data_value"])
        sums = {lv: defaultdict(lambda: defaultdict(lambda: [0.0, 0.0])) for lv in ("ld", "cd", "state")}
        for t in tracts.values():
            where_ = locate(Point(*t["pt"]), regs, tree); where_["state"] = "Arizona"
            for lv in ("ld", "cd", "state"):
                if lv in where_:
                    for m, v in t["v"].items():
                        s = sums[lv][where_[lv]][m]; s[0] += v * t["pop"]; s[1] += t["pop"]
        for lv, d in sums.items():
            for k, ms in d.items():
                out[lv][k] = {m: round(a / b, 1) for m, (a, b) in ms.items() if b}
        print(f"  places tracts: {len(tracts)} tracts → {len(out['ld'])} legislative, {len(out['cd'])} congressional districts")
    out["measures"] = {m: {"label": MEASURES[m][0], "group": MEASURES[m][1], "year": y} for m, y in out["measures"].items() if m in MEASURES}
    out["state"] = out["state"].get("Arizona", {})
    return out if out["co"] or out["ld"] else None


def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    regs, tree = regions()
    print("Fatal crashes (NHTSA FARS)")
    cr = crashes(regs, tree) or old.get("crashes")
    print("Health (CDC PLACES)")
    he = places(regs, tree) or old.get("health")
    out = {"updated": TODAY.isoformat(), "crashes": cr, "health": he, "sources": {
        "crashes": {"name": "NHTSA Fatality Analysis Reporting System (FARS)", "url": "https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars"},
        "health": {"name": "CDC PLACES: Local Data for Better Health", "url": "https://www.cdc.gov/places/"}}}
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print(f"wrote {OUT.name} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
