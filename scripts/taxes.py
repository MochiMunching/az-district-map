"""Taxes: what residents report on their federal income tax returns, and the sales tax rate in every city and county.

Writes data/taxes.json. Runs on GitHub Actions (taxes.yml); the Claude workspace can't reach these servers.

Sources
- IRS Statistics of Income, individual income tax data by ZIP code and by county (Forms 1040, newest tax year).
  Counties and the state come straight from the IRS county file. The IRS's own congressional district file uses
  the old (pre-2022) districts, so legislative and congressional districts and cities are built here from the ZIP
  code file: each ZIP is split between districts by where its residents live (2020 Census block populations).
- Census Bureau TIGERweb: 2020 census blocks (population and centre point) and ZIP Code Tabulation Areas.
- Arizona Department of Revenue, Transaction Privilege Tax (sales tax) rate table, newest CSV.
"""
import csv, io, json, re, sys
from collections import defaultdict
from datetime import datetime, timezone, date
from pathlib import Path
import requests
from shapely.geometry import shape, Point
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
TW = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/tigerWMS_Census2020/MapServer"
AZ_BOX = "-114.82,31.33,-109.04,37.01"
# IRS fields kept (sums). N = number of returns with the item, A = amount in thousands of dollars.
KEEP = ["N1", "N2", "ELDERLY", "A00100", "N00200", "A00200", "N00900", "A00900", "N01000", "A01000", "N02500", "A02500",
        "N04470", "A04470", "N18500", "A18500", "N18425", "A18425", "N06500", "A06500", "N10300", "A10300", "N59660", "A59660",
        "N07225", "A07225", "N11070", "A11070", "N11902", "A11902", "N11901", "A11901"]

def irs_csv(name):
    """Newest tax year the IRS has posted for this file, as (year, rows for Arizona)."""
    for yy in range(datetime.now().year % 100 - 1, 19, -1):
        r = S.get(f"https://www.irs.gov/pub/irs-soi/{yy}{name}.csv", timeout=600)
        if r.status_code != 200 or "csv" not in r.headers.get("content-type", "") and not r.text[:20].startswith("STATEFIPS"): continue
        rows = [x for x in csv.DictReader(io.StringIO(r.text)) if x.get("STATE") == "AZ"]
        if rows: return 2000 + yy, rows
    raise RuntimeError(f"no IRS file found for {name}")

def num(row, k):
    for kk in (k, k.lower(), k.upper()):
        if kk in row and row[kk] not in ("", None):
            try: return float(row[kk])
            except ValueError: return 0.0
    return 0.0

def pack(acc):
    return {k: round(v, 1) for k, v in acc.items() if k != "b"} | {"b": [round(x) for x in acc.get("b", [0] * 6)]}

def query(url, params):
    out, off = [], 0
    while True:
        j = S.get(url + "/query", params={**params, "f": "json", "resultOffset": off, "resultRecordCount": 2000}, timeout=300).json()
        if "error" in j: raise RuntimeError(f"{url}: {j['error']}")
        f = j.get("features", []); out += f
        if not f or not j.get("exceededTransferLimit"): return out
        off += len(f)

def esri_poly(g):
    """Esri rings: outer rings run clockwise, holes counter-clockwise. Holes go back into the outer ring that holds them."""
    from shapely.geometry import Polygon, MultiPolygon
    def area(r): return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1])) / 2
    outer, holes = [], []
    for r in g.get("rings") or []:
        (outer if area(r) < 0 else holes).append(r)
    polys = [[o, []] for o in outer]
    for h in holes:
        hp = Polygon(h).representative_point()
        for o in polys:
            if Polygon(o[0]).contains(hp): o[1].append(h); break
    return MultiPolygon([Polygon(o, hs).buffer(0) for o, hs in polys]).buffer(0) if len(polys) > 1 else Polygon(polys[0][0], polys[0][1]).buffer(0)

def areas():
    out = {}
    for lv, fname, key in (("ld", "ld.json", lambda p: str(p["district"])), ("cd", "cd.json", lambda p: str(p["district"])),
                           ("city", "cities.json", lambda p: p["name"])):
        fs = json.loads((DATA / fname).read_text())["features"]
        geoms = [shape(f["geometry"]).buffer(0) for f in fs]
        out[lv] = (STRtree(geoms), geoms, [key(f["properties"]) for f in fs])
    return out

def locate(tree, pt):
    t, geoms, keys = tree
    for i in t.query(pt):
        if geoms[i].contains(pt): return keys[i]
    return None

def sales_tax():
    page = S.get("https://azdor.gov/node/831", timeout=120).text
    links = set(re.findall(r'https://azdor\.gov/sites/default/files/document/TPT_RATETABLE_ALL_(\d{8})\.csv', page))
    if not links: raise RuntimeError("no ADOR CSV links")
    def dkey(s): return s[4:] + s[:4]
    stamp = max(links, key=dkey)
    url = f"https://azdor.gov/sites/default/files/document/TPT_RATETABLE_ALL_{stamp}.csv"
    rows = list(csv.DictReader(io.StringIO(S.get(url, timeout=120).content.decode("utf-8-sig"))))
    today = date.today()
    def d(s):
        try: return datetime.strptime(s.split()[0], "%m/%d/%Y").date()
        except Exception: return None
    reg = defaultdict(dict)
    for r in rows:
        a, b = d(r.get("RateStartDate", "")), d(r.get("RateEndDate", ""))
        if (a and a > today) or (b and b < today) or r.get("TaxRateType", "Percent") != "Percent": continue
        try: rate = float(r["TaxRate"])
        except (ValueError, KeyError): continue
        reg[(r["RegionCode"].strip(), r["RegionName"].strip())][r["BusinessCodesName"].strip().upper()] = rate
    print(f"ADOR {stamp}: {len(rows)} rows, {len(reg)} regions")
    want = {"retail": "RETAIL", "restaurant": "RESTAURANTS AND BARS", "hotel": "HOTELS", "hotel_extra": "HOTEL/MOTEL (ADDITIONAL TAX)",
            "rent": "RESIDENTIAL RENTAL, LEASING AND LICENSING FOR USE", "utilities": "UTILITIES", "contracting": "CONTRACTING - PRIME"}
    def pick(codes):
        o = {k: codes[v] for k, v in want.items() if v in codes}
        food = [v for k, v in codes.items() if "FOOD FOR HOME CONSUMPTION" in k and "MARKETPLACE" not in k and "REMOTE" not in k]
        if food: o["food"] = max(food)
        return o
    counties = {"APA": "Apache", "COH": "Cochise", "COC": "Coconino", "GLA": "Gila", "GRA": "Graham", "GRN": "Greenlee", "LAP": "La Paz",
                "MAR": "Maricopa", "MOH": "Mohave", "NAV": "Navajo", "PMA": "Pima", "PNL": "Pinal", "STC": "Santa Cruz", "YAV": "Yavapai", "YMA": "Yuma"}
    co, city = {}, {}
    for (code, name), codes in reg.items():
        if code in counties: co[counties[code]] = pick(codes)
        elif len(code) == 2: city[name] = pick(codes)
    return {"as_of": f"{stamp[4:]}-{stamp[:2]}-{stamp[2:4]}", "source": url, "state_rate": 5.6, "co": co, "city": city}

def norm(s): return re.sub(r"[^A-Z]", "", s.upper().replace("SAINT", "ST"))

def main():
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
           "source": "IRS Statistics of Income, individual income tax statistics by ZIP code and county; Arizona Department of Revenue TPT rate table",
           "stubs": [[1, 25000], [25000, 50000], [50000, 75000], [75000, 100000], [100000, 200000], [200000, None]]}
    # --- counties and state, straight from the IRS county file
    year, crow = irs_csv("incyallagi"); out["year"] = year
    co = defaultdict(lambda: defaultdict(float))
    for r in crow:
        nm = "Arizona" if r["COUNTYFIPS"] == "000" else r["COUNTYNAME"].replace(" County", "").strip()
        acc = co[nm]; stub = int(num(r, "agi_stub"))
        for k in KEEP: acc[k] += num(r, k)
        acc.setdefault("b", [0] * 6)
        # county file: 1 = no AGI, 2 = $1-10k, 3 = $10-25k, 4 = $25-50k, 5 = $50-75k, 6 = $75-100k, 7 = $100-200k, 8 = $200k+
        if 1 <= stub <= 8: acc["b"][max(0, stub - 3)] += num(r, "N1")
    out["state"] = pack(co.pop("Arizona")); out["co"] = {k: pack(v) for k, v in co.items()}
    print(f"IRS county file {year}: {len(out['co'])} counties, {out['state']['N1']:.0f} returns statewide")
    # --- ZIP codes -> districts and cities, by 2020 block population
    zyear, zrow = irs_csv("zpallagi")
    if zyear != year: print(f"note: ZIP file is {zyear}, county file is {year}")
    out["zip_year"] = zyear
    zf = query(f"{TW}/84", {"geometry": AZ_BOX, "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
                            "outFields": "ZCTA5,GEOID,BASENAME", "returnGeometry": "true", "outSR": 4326, "maxAllowableOffset": 0.0003, "where": "1=1"})
    zg, zk = [], []
    for f in zf:
        a = f["attributes"]; z = a.get("ZCTA5") or a.get("BASENAME") or a.get("GEOID")
        try: zg.append(esri_poly(f["geometry"])); zk.append(str(z)[-5:])
        except Exception as e: print("zcta", z, e)
    ztree = (STRtree(zg), zg, zk)
    print(f"{len(zk)} ZCTAs")
    blocks = query(f"{TW}/10", {"where": "STATE='04' AND POP100>0", "outFields": "GEOID,POP100,CENTLAT,CENTLON,INTPTLAT,INTPTLON", "returnGeometry": "false"})
    print(f"{len(blocks)} populated blocks")
    if len(blocks) < 50000: sys.exit("too few blocks; keeping the last good file")
    A = areas()
    zpop = defaultdict(float); share = {lv: defaultdict(lambda: defaultdict(float)) for lv in A}; apop = {lv: defaultdict(float) for lv in A}
    for b in blocks:
        a = b["attributes"]
        try: y, x = float(a.get("CENTLAT") or a["INTPTLAT"]), float(a.get("CENTLON") or a["INTPTLON"])
        except (TypeError, ValueError, KeyError): continue
        p = Point(x, y); z = locate(ztree, p); pop = float(a["POP100"])
        for lv, t in A.items():
            k = locate(t, p)
            if k is None: continue
            apop[lv][k] += pop
            if z: share[lv][z][k] += pop
        if z: zpop[z] += pop
    zips = defaultdict(lambda: defaultdict(float))
    for r in zrow:
        z = str(r.get("zipcode") or r.get("ZIPCODE")).zfill(5)
        if z in ("00000", "99999"): continue
        stub = int(num(r, "agi_stub")); acc = zips[z]
        for k in KEEP: acc[k] += num(r, k)
        acc.setdefault("b", [0] * 6)
        if 1 <= stub <= 6: acc["b"][stub - 1] += num(r, "N1")
    total = sum(v["N1"] for v in zips.values()); placed = 0.0
    agg = {lv: defaultdict(lambda: defaultdict(float)) for lv in A}
    for z, v in zips.items():
        if zpop.get(z, 0) <= 0: continue
        placed += v["N1"]
        for lv in A:
            for k, pop in share[lv][z].items():
                w = pop / zpop[z]; acc = agg[lv][k]
                for kk in KEEP: acc[kk] += v[kk] * w
                b = acc.setdefault("b", [0] * 6)
                for i in range(6): b[i] += v["b"][i] * w
    for lv in A:
        out[lv] = {k: pack(v) for k, v in agg[lv].items()}
        # share of each area's 2020 residents who live in a ZIP code the IRS published figures for
        cov = defaultdict(float)
        for z, d in share[lv].items():
            if z in zips:
                for k, pop in d.items(): cov[k] += pop
        for k, v in out[lv].items(): v["cov"] = round(cov[k] / apop[lv][k], 3) if apop[lv][k] else None
    out["zip_coverage"] = round(placed / total, 4) if total else None
    print("IRS ZIPs with no 2020 ZCTA (left out):", sorted((z, v["N1"]) for z, v in zips.items() if zpop.get(z, 0) <= 0))
    miss = sum(p for z, p in zpop.items() if z not in zips and z.startswith(("85", "86")))
    print(f"residents in ZIPs the IRS didn't publish: {miss:,.0f}")
    print(f"ZIP {zyear}: {len(zips)} ZIPs, {placed/total:.1%} of returns placed -> {len(out['ld'])} LDs, {len(out['cd'])} CDs, {len(out['city'])} cities")
    # --- sales tax
    try:
        st = sales_tax()
        cnames = {norm(f["properties"]["name"]): f["properties"]["name"] for f in json.loads((DATA / "cities.json").read_text())["features"]}
        home = {}
        for f in json.loads((DATA / "co.json").read_text())["features"]:
            info = json.loads(f["properties"].get("info") or "{}")
            for c in info.get("cities", []):
                if c["name"] not in home or c.get("share", 0) > home[c["name"]][1]: home[c["name"]] = (f["properties"]["name"], c.get("share", 0))
        cities, miss = {}, []
        for nm, rates in st["city"].items():
            k = cnames.get(norm(nm))
            if not k: miss.append(nm); continue
            cty = home.get(k, (None,))[0]
            cities[k] = {"rates": rates, "county": cty}
        print(f"sales tax: {len(st['co'])} counties, {len(cities)} cities matched; unmatched ADOR names: {miss}")
        print("cities with no ADOR rate:", sorted(set(cnames.values()) - set(cities)))
        st["city"] = cities; out["sales"] = st
    except Exception as e:
        print("sales tax failed:", e)
        old = DATA / "taxes.json"
        if old.exists(): out["sales"] = json.loads(old.read_text()).get("sales")
    (DATA / "taxes.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"taxes.json {(DATA / 'taxes.json').stat().st_size // 1024} KB")

if __name__ == "__main__":
    main()
