"""Energy: who supplies electricity in each place, how much is used, and where it comes from -> data/energy.json

Sources (all free, no key):
  Electric retail service territories: HIFLD / Oak Ridge National Laboratory, served by PNNL's map server.
  Utility ownership, customers, sales and revenue: EIA Form 861 (newest annual file).
  Power plants, generators and their owners: EIA Form 860; plant output by fuel: EIA Form 923.
  Household energy spending and energy burden by census tract: DOE Low-Income Energy Affordability Data (LEAD).
  Largest on-site fuel users: EPA Greenhouse Gas Reporting Program (facilities emitting 25,000+ tons CO2e a year).

Shares of a district covered by each utility are by area. Territories come from federal maps that often outline a
utility by whole counties or towns, so they overlap and are approximate; the utility's own service map is final.
"""
import csv, io, json, math, re, time, zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path
import requests, openpyxl, shapely
from shapely.geometry import shape, Point, mapping
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree
from shapely.validation import make_valid

DATA = Path(__file__).resolve().parent.parent / "data"
OUT = DATA / "energy.json"
TERR_OUT = DATA / "utility_territories.json"
TODAY = date.today()
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})

TERR = "https://eedgis.pnnl.gov/arcgis/rest/services/Hosted/Electric_Service_Territories/FeatureServer/0/query"
EIA861 = "https://www.eia.gov/electricity/data/eia861/zip/f861{y}.zip"
EIA860 = "https://www.eia.gov/electricity/data/eia860/xls/eia860{y}.zip"
EIA923 = "https://www.eia.gov/electricity/data/eia923/xls/f923_{y}.zip"
LEAD = "https://data.openei.org/files/6219/AZ-2022-LEAD-data.zip"
GAZ = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/{y}_Gazetteer/{y}_gaz_tracts_04.txt"
EF = "https://data.epa.gov/efservice/"

OWN = {  # EIA ownership -> plain label, public/private
    "Investor Owned": ("Investor-owned company", "private"),
    "Cooperative": ("Member-owned cooperative", "coop"),
    "Municipal": ("City-owned utility", "public"),
    "Political Subdivision": ("Public power district", "public"),
    "State": ("State or tribal utility authority", "public"),
    "Federal": ("Federal agency", "public"),
    "Tribal": ("Tribal utility authority", "public"),
    "Retail Power Marketer": ("Retail power marketer", "private"),
}
TRIBAL = re.compile(r"tribal|navajo|ak-chin|tohono|gila river|hopi|aha macav|san carlos|colorado river indian", re.I)
FUEL = [  # (label, EIA codes)
    ("Nuclear", {"NUC"}), ("Coal", {"COL", "BIT", "SUB", "LIG", "RC", "WC", "SGC", "ANT"}),
    ("Natural gas", {"NG", "OG", "BFG", "PG", "SG"}), ("Solar", {"SUN"}), ("Wind", {"WND"}),
    ("Hydro", {"HYC", "WAT"}), ("Geothermal", {"GEO"}), ("Oil", {"DFO", "RFO", "PC", "JF", "KER", "WO", "PET", "RG"}),
    ("Biomass", {"WOO", "WWW", "WDS", "WDL", "BLQ", "AB", "MSW", "MSB", "OBS", "OBL", "LFG", "OBG", "MLG", "ORW", "BIO"}),
    ("Battery storage", {"MWH"}),
]
FCODE = {c: lab for lab, cs in FUEL for c in cs}
fuel_of = lambda c: FCODE.get(str(c or "").strip().upper(), "Other")


def get(url, **kw):
    for i in range(3):
        try:
            r = S.get(url, timeout=600, **kw)
            if r.status_code == 200:
                return r
            print(f"  ! {url}: HTTP {r.status_code}")
            if r.status_code in (400, 403, 404):
                return None
        except requests.RequestException as e:
            print(f"  ! {url}: {e}")
        time.sleep(5 * (i + 1))
    return None


def newest(url_fmt, tries=3, full_year=False):
    """Newest yearly EIA zip; with full_year, skip early-release files that cover only part of a year."""
    for y in range(TODAY.year, TODAY.year - tries - 1, -1):
        r = get(url_fmt.format(y=y))
        if r and r.content[:2] == b"PK":
            zf = zipfile.ZipFile(io.BytesIO(r.content))
            if full_year and not any(re.search(r"_M_12_|Final|Annual", n) and not re.search(r"Early|YTD", n, re.I) for n in zf.namelist()):
                print(f"  skipping {url_fmt.format(y=y)}: not a full year ({zf.namelist()[:2]})"); continue
            return y, zf
    return None, None


def sheet_rows(zf, part, sheet=None, header_has="Plant"):
    """Rows of a sheet in an EIA workbook as dicts keyed by the header row (found by a known column name)."""
    name = next(n for n in zf.namelist() if part in n)
    wb = openpyxl.load_workbook(io.BytesIO(zf.read(name)), read_only=True, data_only=True)
    ws = wb[sheet] if sheet else wb.worksheets[0]
    head = None
    for row in ws.iter_rows(values_only=True):
        if head is None:
            cells = [str(c).replace("\n", " ").strip() if c is not None else "" for c in row]
            if any(c.startswith(header_has) or c == header_has for c in cells):
                head = cells
            continue
        yield dict(zip(head, row))


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


# ---------- geography ----------
def geom(f):
    g = make_valid(shape(f["geometry"]))
    return g if g.is_valid else g.buffer(0)


def regions():
    out = []
    for lv, path in (("ld", "ld.json"), ("cd", "cd.json"), ("co", "co.json"), ("cities", "cities.json")):
        for f in json.loads((DATA / path).read_text())["features"]:
            key = f["properties"]["name"] if lv in ("co", "cities") else str(f["properties"]["district"])
            out.append((lv, key, geom(f)))
    return out, STRtree([g for _, _, g in out])


def locate(pt, regs, tree):
    hits = {}
    for i in tree.query(pt):
        lv, key, g = regs[int(i)]
        if lv not in hits and g.covers(pt):
            hits[lv] = key
    return hits


KX = math.cos(math.radians(34))   # degrees² -> near-equal-area units for Arizona (x scaled by cos latitude)


def arizona():
    az = unary_union([geom(f) for f in json.loads((DATA / "co.json").read_text())["features"]])
    print(f"  Arizona outline: {az.geom_type}, {az.area:.2f} sq degrees")
    return az


# ---------- utilities: EIA-861 ----------
def eia861():
    y, zf = newest(EIA861)
    if not zf:
        return None, {}
    own, util = {}, {}
    for r in sheet_rows(zf, "Utility_Data", "States", "Utility Number"):
        if r.get("Utility Number"):
            own[int(r["Utility Number"])] = r.get("Ownership Type") or ""
    name = next(n for n in zf.namelist() if "Sales_Ult_Cust_" in n and "_CS_" not in n)
    wb = openpyxl.load_workbook(io.BytesIO(zf.read(name)), read_only=True, data_only=True)
    rows = list(wb["States"].iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(rows) if r and r[0] == "Data Year")
    secs = [("res", 9), ("com", 12), ("ind", 15), ("tra", 18), ("tot", 21)]
    for r in rows[hi + 1:]:
        if not r or r[6] != "AZ" or not r[1] or r[1] == 99999 or r[7] == "Behind the Meter":
            continue
        uid = int(r[1]); u = util.setdefault(uid, {"name": r[2], "own": r[7] or own.get(uid, ""), "ba": r[8], "rev": {}, "mwh": {}, "cust": {}})
        for k, c in secs:
            for key, off in (("rev", 0), ("mwh", 1), ("cust", 2)):
                v = num(r[c + off]); u[key][k] = u[key].get(k, 0) + v
    for u in util.values():
        u["price"] = {k: round(u["rev"][k] / u["mwh"][k] * 100, 1) for k in ("res", "com", "ind", "tot") if u["mwh"].get(k)}   # cents/kWh
    counties = defaultdict(set)
    try:
        for r in sheet_rows(zf, "Service_Territory", "Counties_States", "Utility Number"):
            if r.get("State") == "AZ" and r.get("Utility Number"):
                counties[int(r["Utility Number"])].add(str(r["County"]).strip())
    except Exception as e:
        print(f"  ! service territory counties: {e}")
    print(f"  eia861 {y}: {len(util)} Arizona utilities with sales; county lists for {len(counties)}")
    return y, {"util": util, "own": own, "counties": counties}


# ---------- power plants: EIA-860 + EIA-923 ----------
def plants_and_mix(util_ids):
    y860, z860 = newest(EIA860)
    y923, z923 = newest(EIA923, full_year=True)
    if not z860:
        return None
    plants = {}
    for r in sheet_rows(z860, "2___Plant", None, "Plant Code"):
        if r.get("Plant Code"):
            plants[int(r["Plant Code"])] = {"n": r["Plant Name"], "st": r["State"], "lat": num(r["Latitude"]), "lon": num(r["Longitude"]),
                                           "op": r["Utility Name"], "opid": int(num(r["Utility ID"])), "co": r.get("County"), "sector": r.get("Sector Name")}
    gens = {}
    for r in sheet_rows(z860, "3_1_Generator", "Operable", "Plant Code"):
        if r.get("Plant Code") and r.get("Status") in ("OP", "SB", "OS", "OA"):
            gens[(int(r["Plant Code"]), str(r["Generator ID"]))] = (num(r["Nameplate Capacity (MW)"]), fuel_of(r["Energy Source 1"]), int(num(r["Utility ID"])))
    owners = defaultdict(dict)
    for r in sheet_rows(z860, "4___Owner", None, "Plant Code"):
        if r.get("Plant Code"):
            owners[(int(r["Plant Code"]), str(r["Generator ID"]))][int(num(r["Ownership ID"]))] = num(r["Percent Owned"])
    # capacity by plant and fuel, and each utility's share of each plant
    for (pc, gid), (mw, fu, op) in gens.items():
        p = plants.get(pc)
        if not p:
            continue
        p.setdefault("mwf", defaultdict(float))[fu] += mw
        for o, pct in (owners.get((pc, gid)) or {op: 1.0}).items():
            p.setdefault("own_mw", defaultdict(float))[o] += mw * pct
    gen = defaultdict(lambda: defaultdict(float)); mmbtu = defaultdict(float)
    if z923:
        gcol = None
        for r in sheet_rows(z923, "Schedules_2_3_4_5", "Page 1 Generation and Fuel Data", "Plant Id"):
            if gcol is None:
                gcol = next(k for k in r if k.lower().startswith("net generation") and "megawatthours" in k.lower())
                fcol = next((k for k in r if k.lower().startswith("total fuel consumption") and "mmbtu" in k.lower()), None)
            if not r.get("Plant Id") or str(r.get("Plant Id")).strip() in ("", "99999"):
                continue
            pc = int(num(r["Plant Id"])); fu = fuel_of(r.get("MER Fuel Type Code") or r.get("Reported Fuel Type Code"))
            if fu in ("Battery storage",) or str(r.get("Reported Fuel Type Code")) == "WAT" and r.get("Reported Prime Mover") == "PS":
                continue
            gen[pc][fu] += num(r[gcol])
            if fcol:
                mmbtu[pc] += num(r[fcol])
    # utilities' owned generation mix
    mix = {u: defaultdict(float) for u in util_ids}; owned_mw = {u: defaultdict(float) for u in util_ids}; uplants = defaultdict(list)
    for pc, p in plants.items():
        tot = sum(p.get("mwf", {}).values())
        if not tot:
            continue
        for u, mw in p.get("own_mw", {}).items():
            if u not in mix or mw <= 0:
                continue
            share = min(1, mw / tot)
            for fu, mwh in gen.get(pc, {}).items():
                mix[u][fu] += share * mwh
            for fu, m in p["mwf"].items():
                owned_mw[u][fu] += share * m
            uplants[u].append((pc, round(share, 3), mw))
    keep = {pc for pc, p in plants.items() if p["st"] == "AZ"} | {pc for u in uplants for pc, _, _ in uplants[u]}
    out = {}
    for pc in keep:
        p = plants[pc]; mwf = p.get("mwf") or {}
        if not mwf and not gen.get(pc):
            continue
        out[str(pc)] = {"n": p["n"], "st": p["st"], "lat": round(p["lat"], 4), "lon": round(p["lon"], 4), "op": p["op"], "opid": p["opid"],
                        "mw": round(sum(mwf.values()), 1), "fuel": max(mwf, key=mwf.get) if mwf else max(gen[pc], key=gen[pc].get),
                        "mwf": {k: round(v, 1) for k, v in sorted(mwf.items(), key=lambda kv: -kv[1])},
                        "mwh": round(sum(v for v in gen.get(pc, {}).values())), "gen": {k: round(v) for k, v in gen.get(pc, {}).items() if round(v)},
                        "mmbtu": round(mmbtu.get(pc, 0)), "sector": p.get("sector")}
    az_mix = defaultdict(float)
    for pc, p in plants.items():
        if p["st"] == "AZ":
            for fu, v in gen.get(pc, {}).items():
                az_mix[fu] += v
    print(f"  eia860 {y860} / eia923 {y923}: {len(out)} plants kept ({sum(1 for p in out.values() if p['st'] == 'AZ')} in Arizona)")
    return {"y860": y860, "y923": y923, "plants": out, "az_mix": {k: round(v) for k, v in az_mix.items() if round(v) > 0},
            "mix": {u: {k: round(v) for k, v in m.items() if round(v) > 0} for u, m in mix.items()},
            "owned_mw": {u: {k: round(v, 1) for k, v in m.items() if v >= .05} for u, m in owned_mw.items()},
            "uplants": {u: [[str(pc), sh] for pc, sh, mw in sorted(v, key=lambda t: -t[2])] for u, v in uplants.items()}}


# ---------- territories ----------
def territories(az, counties=None):
    cgeo = {f["properties"]["name"]: geom(f) for f in json.loads((DATA / "co.json").read_text())["features"]}
    params = {"geometry": "-114.9,31.2,-108.9,37.1", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
              "outFields": "*", "returnGeometry": "true", "outSR": 4326, "maxAllowableOffset": 0.003, "f": "geojson"}
    r = get(TERR, params=params)
    if not r or "error" in r.text[:200]:
        print(f"  ! territories: {r.text[:300] if r else 'no response'}"); return []
    out = []; fs = r.json().get("features", [])
    print(f"  territories: {len(fs)} returned; fields {sorted((fs[0]['properties'] if fs else {}).keys())}")
    for j, f in enumerate(fs):
        try:
            g = geom(f).intersection(az)
        except Exception as e:
            print(f"  ! territory {f['properties'].get('name')}: {e}"); continue
        p = f["properties"]
        if g.is_empty or g.area * KX < (1e-5 if str(p.get("state") or "") == "AZ" else 2e-3):   # other states' utilities: only real Arizona service areas
            continue
        uid = int(num(p["id"])); cs = (counties or {}).get(uid)
        if cs:   # keep only the counties EIA says this utility serves
            g2 = g.intersection(unary_union([cgeo[c] for c in cs if c in cgeo]))
            if not g2.is_empty and g2.area * KX >= 1e-5:
                g = g2
        # approximate outlines: drawn from whole counties or Census urban areas rather than the utility's own map
        src = str(p.get("source") or "")
        whole = [c for c, cg in cgeo.items() if cg.intersects(g) and g.intersection(cg).area >= .97 * cg.area]
        county_based = whole and sum(cgeo[c].area for c in whole) >= .9 * g.area
        approx = bool(county_based or "Urban Areas" in src or uid == 27000)
        out.append((uid, p["name"], g, p.get("year"), p.get("type"), approx))
        if approx:
            print(f"    approximate outline: {p['name']} ({src}){' = ' + ', '.join(whole) + ' county' if county_based else ''}")
    print(f"  territories: {len(out)} utilities with a service area in Arizona, {sum(1 for t in out if not t[5])} with detailed outlines")
    return out


def overlaps(terr, regs, county_lists=None):
    res = {lv: {} for lv in ("ld", "cd", "co", "cities")}
    cgeo = {k: g for lv, k, g in regs if lv == "co"}
    by_county = defaultdict(set)
    for uid, cs in (county_lists or {}).items():
        for c in cs:
            by_county[c].add(uid)
    eqt = [(uid, g, approx) for uid, _, g, _, _, approx in terr]
    tree = STRtree([g for _, g, _ in eqt])
    for lv, key, g in regs:
        ge = g; a = ge.area
        if not a:
            continue
        hits, also = [], []
        for i in tree.query(ge):
            uid, tg, approx = eqt[int(i)]
            try:
                sh = ge.intersection(tg).area / a
            except Exception:
                continue
            if sh >= 0.005:
                (also if approx else hits).append([uid, round(sh, 3)])
        res[lv][key] = sorted(hits, key=lambda h: -h[1])
        also = [u for u, _ in sorted(also, key=lambda h: -h[1])]
        # where the detailed outlines leave much of the place uncovered, add utilities EIA lists for its counties
        cos = [key] if lv == "co" else [c for c, cg in cgeo.items() if cg.intersects(g) and cg.intersection(g).area >= .01 * a]
        if lv == "co" or sum(h[1] for h in hits) < .9:
            mapped = {h[0] for h in hits}
            also += sorted(u for c in cos for u in by_county.get(c, ()) if u not in mapped and u not in also)
        if also:
            res.setdefault("also_" + lv, {})[key] = list(dict.fromkeys(also))
    return res


# ---------- household energy spending (DOE LEAD) ----------
def household(regs, tree):
    r = get(LEAD)
    if not r:
        return None
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    name = next(n for n in zf.namelist() if "AMI Census Tracts" in n)
    t = defaultdict(lambda: [0.0] * 8)   # units, inc*u, inc_u, elec*u, elec_u, gas*u, gas_u, fuel*u
    for row in csv.DictReader(io.TextIOWrapper(zf.open(name), encoding="utf-8")):
        a = t[row["FIP"].zfill(11)]
        for i, k in enumerate(("UNITS", "HINCP*UNITS", "HINCP UNITS", "ELEP*UNITS", "ELEP UNITS", "GASP*UNITS", "GASP UNITS", "FULP*UNITS")):
            a[i] += num(row.get(k))
    pts = {}
    for y in (TODAY.year, TODAY.year - 1, 2024, 2023):
        g = get(GAZ.format(y=y))
        if g:
            lines = g.text.splitlines(); sep = "|" if "|" in lines[0] else "\t"; hd = [h.strip().upper().lstrip("\ufeff") for h in lines[0].split(sep)]
            if not {"GEOID", "INTPTLAT", "INTPTLONG"} <= set(hd):
                print(f"  gazetteer {y}: unexpected header {lines[0][:120]!r}"); continue
            gi, la, lo = hd.index("GEOID"), hd.index("INTPTLAT"), hd.index("INTPTLONG")
            for line in lines[1:]:
                c = line.split(sep)
                if len(c) > lo:
                    pts[c[gi].strip()[-11:]] = Point(float(c[lo]), float(c[la]))
            print(f"  gazetteer {y}: {len(pts)} tract centers"); break
    sums = {lv: defaultdict(lambda: [0.0] * 8) for lv in ("ld", "cd", "co", "cities", "state")}
    for fip, a in t.items():
        where = locate(pts[fip], regs, tree) if fip in pts else {}
        where["state"] = "Arizona"
        for lv, key in where.items():
            s = sums[lv][key]
            for i in range(8):
                s[i] += a[i]
    def fin(s):
        if not s[0]:
            return None
        inc = s[1] / s[2] if s[2] else 0; el = s[3] / s[4] if s[4] else 0; gas = s[5] / s[6] if s[6] else 0; fu = s[7] / s[4] if s[4] else 0
        return {"hh": round(s[0]), "elec": round(el), "gas": round(gas), "other": round(fu), "income": round(inc), "burden": round(100 * (el + gas + fu) / inc, 1) if inc else None}
    out = {lv: {k: fin(v) for k, v in d.items() if fin(v)} for lv, d in sums.items()}
    out["state"] = out["state"].get("Arizona")
    print(f"  household energy (LEAD): {len(t)} tracts, {len(out['ld'])} legislative districts, {len(out['cities'])} cities")
    return out


# ---------- largest on-site fuel users (EPA GHGRP) ----------
def facilities(regs, tree):
    for y in range(TODAY.year - 1, TODAY.year - 6, -1):
        r = get(f"{EF}PUB_DIM_FACILITY/STATE/=/AZ/YEAR/=/{y}/JSON")
        fac = r.json() if r else []
        if fac:
            break
    else:
        return None
    sect = {s["sector_id"]: s["sector_name"] for s in (get(f"{EF}PUB_DIM_SECTOR/JSON").json() or [])}
    em = defaultdict(lambda: defaultdict(float))
    r = get(f"{EF}PUB_DIM_FACILITY/STATE/=/AZ/YEAR/=/{y}/PUB_FACTS_SECTOR_GHG_EMISSION/JSON")
    rows = r.json() if r else []
    if not rows:   # join not supported: one query per facility
        for f in fac:
            rr = get(f"{EF}PUB_FACTS_SECTOR_GHG_EMISSION/FACILITY_ID/=/{f['facility_id']}/YEAR/=/{y}/JSON")
            rows += rr.json() if rr else []
            time.sleep(.3)
    for e in rows:
        if e.get("year", y) == y and e.get("co2e_emission") is not None:
            em[e["facility_id"]][sect.get(e.get("sector_id"), "Other")] += float(e["co2e_emission"])
    out = []
    for f in fac:
        e = {k: v for k, v in (em.get(f["facility_id"]) or {}).items() if "Supplier" not in k and "Supply" not in k}
        tot = sum(e.values())
        if not tot or not f.get("latitude"):
            continue
        out.append({"id": f["facility_id"], "n": (f.get("facility_name") or "").strip(), "lat": round(float(f["latitude"]), 4), "lon": round(float(f["longitude"]), 4),
                    "city": (f.get("city") or "").title(), "sector": max(e, key=e.get), "t": round(tot), "parent": (f.get("parent_company") or "").strip() or None,
                    "naics": f.get("naics_code")})
    out.sort(key=lambda f: -f["t"])
    where = {lv: defaultdict(list) for lv in ("ld", "cd", "co", "cities")}
    for i, f in enumerate(out):
        for lv, key in locate(Point(f["lon"], f["lat"]), regs, tree).items():
            where[lv][key].append(i)
    print(f"  GHGRP {y}: {len(out)} Arizona facilities")
    return {"year": y, "list": out, "in": {lv: dict(d) for lv, d in where.items()}}


def short(n):
    n = re.sub(r"\s*-\s*\(AZ\)|, Inc\.?|,? Inc$| Co$| Company$", "", n or "").strip()
    return {"Arizona Public Service": "APS", "Salt River Project": "SRP", "Tucson Electric Power": "TEP"}.get(n, n)


def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    regs, tree = regions(); az = arizona()
    y861, e861 = eia861()
    terr = territories(az, e861.get("counties"))
    ids = set(e861.get("util", {})) | {t[0] for t in terr}
    pm = plants_and_mix(ids) or {}
    out = {"updated": TODAY.isoformat(), "years": {"sales": y861, "plants": pm.get("y860"), "generation": pm.get("y923")}, "utilities": {}}
    tinfo = {t[0]: t for t in terr}
    for uid in ids:
        u = e861.get("util", {}).get(uid) or {}
        t = tinfo.get(uid)
        nm = u.get("name") or (t[1].title() if t else str(uid))
        raw = u.get("own") or e861.get("own", {}).get(uid) or (t[4].title() if t else "")
        raw = {"Political Subdivision": "Political Subdivision", "Investor Owned": "Investor Owned"}.get(raw, raw)
        lab, kind = OWN.get(raw, (raw or "Unknown", "public" if raw else "unknown"))
        if TRIBAL.search(nm) and kind == "public":
            lab = "Tribal utility authority"
        sold = u.get("mwh", {}).get("tot") or 0; mix = pm.get("mix", {}).get(uid, {})
        out["utilities"][str(uid)] = {"name": nm, "short": short(nm), "own": lab, "kind": kind, "cust": {k: round(v) for k, v in u.get("cust", {}).items() if v},
                                      "mwh": {k: round(v) for k, v in u.get("mwh", {}).items() if v}, "price": u.get("price", {}),
                                      "mix": mix, "owned_mw": pm.get("owned_mw", {}).get(uid, {}), "plants": pm.get("uplants", {}).get(uid, [])[:8],
                                      "self": round(sum(mix.values()) / sold, 2) if sold and mix else None, "map_year": t[3] if t else None,
                                      "approx": bool(t[5]) if t else None}
    out["overlaps"] = overlaps(terr, regs, e861.get("counties")) if terr else old.get("overlaps", {})
    out["plants"] = pm.get("plants", old.get("plants", {}))
    pin = {lv: defaultdict(list) for lv in ("ld", "cd", "co", "cities")}
    for pc, p in out["plants"].items():
        if p["st"] == "AZ":
            for lv, key in locate(Point(p["lon"], p["lat"]), regs, tree).items():
                pin[lv][key].append(pc)
    out["plants_in"] = {lv: dict(d) for lv, d in pin.items()}
    out["az_mix"] = pm.get("az_mix") or old.get("az_mix")
    st = defaultdict(float)
    for u in e861.get("util", {}).values():
        for k in ("res", "com", "ind", "tot"):
            st["mwh_" + k] += u["mwh"].get(k, 0); st["rev_" + k] += u["rev"].get(k, 0); st["cust_" + k] += u["cust"].get(k, 0)
    out["state"] = {"mwh": {k: round(st["mwh_" + k]) for k in ("res", "com", "ind", "tot")}, "cust": {k: round(st["cust_" + k]) for k in ("res", "com", "ind", "tot")},
                    "price": {k: round(st["rev_" + k] / st["mwh_" + k] * 100, 1) for k in ("res", "com", "ind", "tot") if st["mwh_" + k]}} if st else old.get("state")
    out["household"] = household(regs, tree) or old.get("household")
    out["facilities"] = facilities(regs, tree) or old.get("facilities")
    out["sources"] = {
        "territories": {"name": "Electric Retail Service Territories (HIFLD / Oak Ridge National Laboratory)", "url": "https://eedgis.pnnl.gov/arcgis/rest/services/Hosted/Electric_Service_Territories/FeatureServer/0"},
        "eia861": {"name": f"EIA Form 861 ({y861})", "url": "https://www.eia.gov/electricity/data/eia861/"},
        "eia860": {"name": f"EIA Forms 860 and 923 ({pm.get('y923')})", "url": "https://www.eia.gov/electricity/data/eia923/"},
        "lead": {"name": "DOE Low-Income Energy Affordability Data (LEAD), 2022", "url": "https://www.energy.gov/scep/low-income-energy-affordability-data-lead-tool"},
        "ghgrp": {"name": "EPA Greenhouse Gas Reporting Program (FLIGHT)", "url": "https://ghgdata.epa.gov/ghgp/main.do"},
    }
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    if terr:
        feats = [{"type": "Feature", "properties": {"id": uid, "name": out["utilities"][str(uid)]["short"], "kind": out["utilities"][str(uid)]["kind"]},
                  "geometry": mapping(g.simplify(0.002, preserve_topology=True))} for uid, _, g, _, _, approx in terr if not approx]
        TERR_OUT.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
    print(f"wrote energy.json ({OUT.stat().st_size // 1024} KB), {len(out['utilities'])} utilities, {len(out['plants'])} plants")


if __name__ == "__main__":
    main()
