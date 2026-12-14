"""Taxes: what residents report on their federal income tax returns, and the sales tax rate in every city and county.

Writes data/taxes.json. Runs on GitHub Actions (taxes.yml); the Claude workspace can't reach these servers.

Sources
- IRS Statistics of Income, individual income tax data by ZIP code and by county (Forms 1040, newest tax year).
  Counties and the state come straight from the IRS county file. The IRS's own congressional district file uses
  the old (pre-2022) districts, so legislative and congressional districts and cities are built here from the ZIP
  code file: each ZIP is split between districts by where its residents live (2020 Census block populations).
- Census Bureau TIGERweb: 2020 census blocks (population and centre point) and ZIP Code Tabulation Areas.
- Arizona Department of Revenue, Transaction Privilege Tax (sales tax) rate table, newest CSV.
- IRS county and ZIP code totals for earlier tax years (back to 2018), for trend lines.
- Arizona Department of Revenue, State and County Abstract of the Assessment Roll (yearly PDF): average property tax
  rates by county, and limited property values for every county, city and town, and school district.
- Maricopa County, Adopted Property Tax Levies and Rates (yearly PDF): every Maricopa County taxing jurisdiction's
  primary and secondary rate, including school districts, for estimating the combined rate at an address.
- City sales tax collections: ADOR figures as compiled monthly by Northern Arizona University's Arizona Hospitality
  Research and Resource Center (retail, restaurants and bars, hotels), by fiscal year.
"""
import csv, io, json, re, sys, time
from collections import defaultdict
from datetime import datetime, timezone, date
from pathlib import Path
import requests
from pypdf import PdfReader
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
        for attempt in range(5):   # TIGERweb sometimes answers 503 "wait timeout"; try again after a pause
            try:
                j = S.get(url + "/query", params={**params, "f": "json", "resultOffset": off, "resultRecordCount": 2000}, timeout=300).json()
                if "error" in j: raise RuntimeError(f"{url}: {j['error']}")
                break
            except Exception as e:
                if attempt == 4: raise
                print("  retry", attempt + 1, str(e)[:120]); time.sleep(20 * (attempt + 1))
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

# ---------------- IRS trends ----------------
TREND = ["N1", "A00100", "A06500", "N59660"]
def irs_year(name, yy):
    r = S.get(f"https://www.irs.gov/pub/irs-soi/{yy:02d}{name}.csv", timeout=600)
    if r.status_code != 200 or not r.text[:20].upper().startswith("STATEFIPS"): return None
    return [x for x in csv.DictReader(io.StringIO(r.text)) if x.get("STATE") == "AZ"]

def trends(last_year, share, zpop, areas_):
    """Totals per tax year from the IRS 'noagi' files, split into districts and cities like the main figures."""
    out = {"years": [], "state": [], "co": defaultdict(list)} | {lv: defaultdict(list) for lv in areas_}
    for y in range(2018, last_year + 1):
        cy, zy = irs_year("incyallnoagi", y % 100), irs_year("zpallnoagi", y % 100)
        if not cy or not zy: print("trend: no IRS files for", y); continue
        out["years"].append(y); n = len(out["years"]); st = None
        for r in cy:
            v = [round(num(r, k)) for k in TREND]
            try: fips = int(r.get("COUNTYFIPS") or 0)
            except ValueError: continue
            if fips == 0: st = v; continue
            lst = out["co"][r["COUNTYNAME"].replace(" County", "").strip()]
            while len(lst) < n - 1: lst.append(None)
            lst.append(v)
        out["state"].append(st)
        acc = {lv: defaultdict(lambda: [0.0] * len(TREND)) for lv in areas_}
        for r in zy:
            z = str(r.get("ZIPCODE") or r.get("zipcode")).zfill(5)
            if z in ("00000", "99999") or zpop.get(z, 0) <= 0: continue
            v = [num(r, k) for k in TREND]
            for lv in areas_:
                for k, pop in share[lv][z].items():
                    w = pop / zpop[z]; a = acc[lv][k]
                    for i in range(len(TREND)): a[i] += v[i] * w
        n = len(out["years"])
        for lv in areas_:
            for k, a in acc[lv].items():
                lst = out[lv][k]
                while len(lst) < n - 1: lst.append(None)
                lst.append([round(x) for x in a])
        for d in [out["co"]] + [out[lv] for lv in areas_]:
            for lst in d.values():
                while len(lst) < n: lst.append(None)
    out["fields"] = TREND
    return {k: (dict(v) if isinstance(v, defaultdict) else v) for k, v in out.items()}

# ---------------- property tax ----------------
def pdf_pages(url):
    r = S.get(url, timeout=300); r.raise_for_status()
    if r.content[:4] != b"%PDF": raise RuntimeError(f"not a PDF: {url}")
    return [p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages]

NUM = re.compile(r"[\d,]+")
def ints(txt): return [int(x.replace(",", "")) for x in NUM.findall(txt) if x.replace(",", "").isdigit()]

def abstract():
    """ADOR abstract: county average rates, and limited/full cash values for each county, city/town and school district."""
    pages = pdf_pages("https://azdor.gov/sites/default/files/document/PROPERTY_AbstractAssessmentRoll.pdf")
    out = {"avg": {}, "co": {}, "city": {}, "sd": {}}
    for t in pages[:40]:
        m = re.search(r"(20\d\d) AVERAGE PRIMARY AND SECONDARY TAX RATES", t)
        if not m: continue
        out["avg_year"] = int(m.group(1))
        for l in t.splitlines():
            mm = re.match(r"^([A-Z][A-Z ]+?)\s+\$([\d.]+)\s+\$([\d.]+)\s+\$([\d.]+)", l.strip())
            if mm: out["avg"]["Arizona" if "STATEWIDE" in mm.group(1) else mm.group(1).title()] = [float(mm.group(i)) for i in (2, 3, 4)]
        break
    for t in pages:
        m = re.search(r"TAX YEAR (20\d\d)", t)
        if m: out["tax_year"] = int(m.group(1)); break
    tot = {}
    for t in pages[:40]:
        kind = "lpv" if "SUMMARY BY COUNTY - LIMITED PROPERTY VALUE" in t else "fcv" if "SUMMARY BY COUNTY - FULL CASH VALUE" in t else None
        if not kind: continue
        for l in t.splitlines():
            mm = re.match(r"^([A-Z][A-Z ]+?)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)", l.strip())
            if mm and mm.group(1) != "TOTALS": tot.setdefault(mm.group(1).title(), {})[kind] = int(mm.group(3).replace(",", ""))
    out["lpv_fcv"] = {k: round(v["lpv"] / v["fcv"], 4) for k, v in tot.items() if v.get("lpv") and v.get("fcv")}
    def split(ns):
        if len(ns) >= 5: return {"parcels": ns[-5], "value": ns[-4], "assessed": ns[-3], "net": ns[-1]}
        if len(ns) == 4:
            if ns[1] - ns[2] == ns[3]: return {"value": ns[0], "assessed": ns[1], "net": ns[3]}
            return {"parcels": ns[0], "value": ns[1], "assessed": ns[2], "net": ns[3]}
        if len(ns) == 3: return {"value": ns[0], "assessed": ns[1], "net": ns[2]}
        return None
    for t in pages:
        hm = re.search(r"ABSTRACT OF (LIMITED PROPERTY VALUES|FULL CASH VALUES) BY TAX AUTHORITY FOR THE COUNTY OF ([A-Z ]+)", t)
        if not hm: continue
        kind = "lpv" if hm.group(1).startswith("LIMITED") else "fcv"; county = hm.group(2).strip().title()
        cur = None
        for l in t.splitlines():
            l = l.strip()
            m = re.match(r"^(\d{5})\s+(.*?[A-Z#)].*?)\s+([\d,]+(?:\s+[\d,]+){2,4})$", l)
            if m:
                code, name, nums = m.group(1), m.group(2).strip(), ints(m.group(3)); v = split(nums)
                if not v: cur = None; continue
                pre = code[:2]
                if pre == "02": key, nm = ("co", county)
                elif pre == "04": key, nm = ("city", re.sub(r"^(CITY|TOWN) OF ", "", name).title())
                elif pre in ("05", "06", "07"): key, nm = ("sd", f"{county}|{code}|{name}")
                else: cur = None; continue
                rec = out[key].setdefault(nm, {"counties": []})
                if county not in rec["counties"]: rec["counties"].append(county)
                sub = rec.setdefault(kind, {})
                for kk, vv in v.items(): sub[kk] = sub.get(kk, 0) + vv
                cur = sub; continue
            m = re.match(r"^(?:LAP\s+|CVP\s+)?(0[34])\s+([\d,]+(?:\s+[\d,]+){2,4})$", l)
            if m and cur is not None:
                ns = ints(m.group(2)); k = "res" if m.group(1) == "03" else "rent"
                cur[k] = cur.get(k, 0) + ns[-1]
    print(f"abstract {out.get('tax_year')}: {len(out['avg'])} average rates, {len(out['co'])} counties, {len(out['city'])} cities, {len(out['sd'])} school districts")
    return out

def maricopa_levies():
    """Every Maricopa County jurisdiction's adopted rates (current year = first rate column)."""
    url = None
    for u in ("https://www.maricopa.gov/DocumentCenter/View/122845/Tax-Levy-2026-PDF",):
        url = u
    try:   # the county posts a new PDF each August; look for a newer one on the Finance page
        pg = S.get("https://www.maricopa.gov/625/Tax-Levy-Information", timeout=60).text
        links = re.findall(r'href="(/DocumentCenter/View/\d+/Tax-Levy-(\d{4})[^"]*)"', pg)
        if links: url = "https://www.maricopa.gov" + max(links, key=lambda x: int(x[1]))[0]
    except Exception as e: print("maricopa levy page:", e)
    pages = pdf_pages(url)
    yr = None; sec = "COUNTYWIDE"; cur = None; J = []
    LINE = re.compile(r"^(?:(\d{5})\s+)?(.+?)\s+([\d,]+(?:\.\d+)?|n/a\*)\s+([\d,]+|-)\s+(\d+\.\d{4})\s+([\d,]+(?:\.\d+)?|n/a\*)\s+([\d,]+|-)\s+(\d+\.\d{4})$")
    for t in pages:
        m = re.search(r"FISCAL YEAR \d{4} \((\d{4}) TAX LEVY\)", t)
        if m and not yr: yr = int(m.group(1))
        for l in t.splitlines():
            l = re.sub(r"\s+", " ", l.strip())
            if not l or l.startswith(("T/A", "NAV", "PRIMARY", "SECONDARY", "JURISDICTION", "MARICOPA COUNTY ADOPTED", "ADOPTED", "PER $100", "FISCAL", "Page ", "NET ASSESSED")): continue
            if re.fullmatch(r"[A-Z][A-Z &/,\-()*]+", l) and not re.search(r"\d", l):
                if "COUNTYWIDE" in l: sec = "COUNTYWIDE"
                elif "COMMUNITY COLLEGE" in l: sec = "COLLEGE"; cur = {"name": l.title(), "sec": sec, "nav": None, "items": []}; J.append(cur)
                elif "CITIES" in l: sec = "CITY"
                elif "UNION HIGH" in l: sec = "H"
                elif "UNIFIED" in l: sec = "U"
                elif "ELEMENTARY" in l or "COMMON SCHOOL" in l: sec = "E"
                elif "FIRE" in l: sec = "FIRE"
                elif "DISTRICT" in l or "SPECIAL" in l or "IMPROVEMENT" in l or "LIGHT" in l or "FACILITIES" in l: sec = "OTHER"
                continue
            m = LINE.match(l)
            if m:
                code, label, nav, rate = m.group(1), m.group(2).strip(), m.group(3), float(m.group(5))
                navv = None if nav.startswith("n/a") else float(nav.replace(",", ""))
                standalone = sec == "OTHER" or (sec == "FIRE" and code is not None)
                if sec == "COUNTYWIDE":
                    J.append({"name": "County (primary)" if label == "Primary Levy" else label, "sec": "COUNTYWIDE", "nav": navv, "items": [[label, rate]]}); continue
                if standalone or cur is None:
                    J.append({"name": label, "sec": sec, "nav": navv, "items": [[label, rate]]}); continue
                cur["items"].append([label, rate]);
                if cur["nav"] is None: cur["nav"] = navv
                continue
            m = re.match(r"^(\d{5})\s+(.+)$", l)
            if m and "COMMUNITY COLLEGE" in m.group(2).upper():
                sec = "COLLEGE"; cur = {"name": m.group(2).strip().title(), "sec": sec, "nav": None, "items": []}; J.append(cur); continue
            if m and sec in ("CITY", "E", "H", "U", "FIRE", "COLLEGE"):
                cur = {"name": m.group(2).strip(), "code": m.group(1), "sec": sec, "nav": None, "items": []}; J.append(cur)
    county_nav = max((j["nav"] or 0) for j in J if j["sec"] == "COUNTYWIDE") if J else 0
    J = [j for j in J if j["items"]]
    from collections import Counter
    print("Maricopa levy sections:", dict(Counter(j["sec"] for j in J)), [j["name"] for j in J if j["sec"] in ("E", "U")][:8])
    cw = [[j["name"], j["items"][0][1]] for j in J if j["sec"] == "COUNTYWIDE"]
    cw += [[j["name"], j["items"][0][1]] for j in J if j["sec"] == "OTHER" and j["nav"] and county_nav and j["nav"] >= .98 * county_nav and j["items"][0][1] < 1]
    prim = lambda lab: bool(re.search(r"Primary|Minimum School|Local Aid|Tort", lab, re.I))
    def tot(j): p = sum(r for l, r in j["items"] if prim(l)); s_ = sum(r for l, r in j["items"] if not prim(l)); return {"p": round(p, 4), "s": round(s_, 4)}
    col = next((j for j in J if j["sec"] == "COLLEGE"), None)
    out = {"tax_year": yr, "source": url, "countywide": cw, "college": tot(col) if col else None,
           "cities": {re.sub(r",\s*(City|Town) of$", "", j["name"]).strip(): tot(j) | {"nav": j["nav"]} for j in J if j["sec"] == "CITY"},
           "schools": {t: {re.sub(r"\(\s*", "(", j["name"]): tot(j) | {"nav": j["nav"]} for j in J if (("U" if re.search(r"\(\s*Unified\)", j["name"], re.I) else j["sec"]) == t and j["sec"] in ("E", "H", "U"))} for t in ("E", "H", "U")},
           "fire": {j["name"]: round(sum(r for _, r in j["items"]), 4) for j in J if j["sec"] == "FIRE"}}
    print(f"Maricopa {yr} levies: {len(cw)} countywide items, {len(out['cities'])} cities, " + ", ".join(f"{k} {len(v)}" for k, v in out["schools"].items()) + f", {len(out['fire'])} fire districts")
    return out

PIMA_ACFR = "https://www.azauditor.gov/sites/default/files/2026-03/PimaCountyJune30_2025FinancialReport.pdf"
def pima_rates():
    """Pima County's own annual financial report (statistical section, exhibits D-6 and D-6a): the latest tax year's
    county-wide, college, city and school district rates. The county posts no current levy report of its own."""
    url = PIMA_ACFR
    try:   # a newer report, if the Auditor General's Pima County page links one
        pg = S.get("https://www.azauditor.gov/reports-publications/counties/pima-county", timeout=60).text
        links = re.findall(r'(https?://www\.azauditor\.gov/sites/default/files/[\d-]+/PimaCountyJune30_(\d{4})FinancialReport\.pdf)', pg)
        if links: url = max(links, key=lambda x: int(x[1]))[0]
    except Exception as e: print("pima acfr page:", e)
    pages = pdf_pages(url); out = {"source": url, "schools": {}}
    rows = lambda t: [l.split() for l in t.splitlines() if re.match(r"^20\d\d\s+\d", l.strip())]
    for t in pages:
        if "Exhibit D - 6a" in t or "Overlapping Property Tax Rates - School Districts" in t:
            for l in t.splitlines():
                m = re.match(r"^(.+?\(#\d+\)|Unorganized)\d?\s+((?:\d+\.\d{4}\s*){5,})$", l.strip())
                if m: v = m.group(2).split(); out["schools"][m.group(1).strip()] = float(v[-1])
        elif "Exhibit D - 6" in t:
            r = rows(t)
            if len(r) >= 2:
                a = [x for x in r if len(x) == 7]; b = [x for x in r if len(x) > 7]
                if a: y, cp, cs, fl, lib, fda, _ = a[-1]; out["tax_year"] = int(y); out["countywide"] = [["County (primary)", float(cp)], ["County (secondary)", float(cs)], ["Flood Control (real property)", float(fl)], ["Library District", float(lib)], ["Fire District Assistance", float(fda)]]
                if b:
                    x = b[-1]; out["college"] = float(x[3]); out["cities"] = {"Tucson": float(x[4]), "South Tucson": float(x[5])}
                    out["countywide"].append(["Central Arizona Water Conservation", float(x[7])])
    ok = out.get("countywide") and 2 < sum(v for _, v in out["countywide"]) < 10 and out.get("college", 0) < 3 and len(out["schools"]) > 10
    print(f"Pima rates {out.get('tax_year')}: {len(out['schools'])} school districts, college {out.get('college')}, cities {out.get('cities')}; sane={bool(ok)}")
    if not ok: raise RuntimeError("Pima rates didn't parse")
    return out

def extra_rates():
    """Rates typed in by hand from a county's own tax-rate sheet, for counties (or fire districts) with no published
    machine-readable list: data/property_rates_extra.csv with columns county, kind (countywide | college | city |
    school | fire), name, primary, secondary, tax_year, source. Rates are per $100 of assessed value."""
    f = DATA / "property_rates_extra.csv"; out = {}
    if not f.exists(): return out
    for r in csv.DictReader(io.StringIO(f.read_text(encoding="utf-8-sig"))):
        try: p, s_ = float(r.get("primary") or 0), float(r.get("secondary") or 0)
        except ValueError: print("extra rates: bad row", r); continue
        c = (r.get("county") or "").strip().title(); k = (r.get("kind") or "").strip().lower(); nm = (r.get("name") or "").strip()
        if not c or k not in ("countywide", "college", "city", "school", "fire"): print("extra rates: skipped", r); continue
        C = out.setdefault(c, {"countywide": [], "college": None, "cities": {}, "schools": {}, "fire": {}, "tax_year": None, "source": []})
        if k == "countywide": C["countywide"].append([nm, round(p + s_, 4)])
        elif k == "college": C["college"] = round(p + s_, 4)
        elif k == "city": C["cities"][nm] = round(p + s_, 4)
        elif k == "school": C["schools"][nm] = {"p": p, "s": s_}
        else: C["fire"][nm] = round(p + s_, 4)
        if r.get("tax_year"): C["tax_year"] = int(r["tax_year"])
        if r.get("source") and r["source"] not in C["source"]: C["source"].append(r["source"])
    print("extra rates:", {c: {k: len(v) if isinstance(v, (list, dict)) else v for k, v in C.items()} for c, C in out.items()})
    return out

def cpi():
    """CPI-U, U.S. city average, annual averages (BLS public API, no key)."""
    y = datetime.now().year; data = []
    for a in range(y - 9, y + 1, 3):   # the keyless API returns at most three years per request
        r = S.get(f"https://api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0?startyear={a}&endyear={min(a + 2, y)}", timeout=60).json()
        data += r["Results"]["series"][0]["data"]; time.sleep(1)
    r = {"Results": {"series": [{"data": data}]}}
    out = {}
    def f(v):
        try: return float(v)
        except (TypeError, ValueError): return None
    mon = defaultdict(list)
    for d in r["Results"]["series"][0]["data"]:
        v = f(d.get("value"))
        if v is None: continue
        if d["period"] == "M13": out[d["year"]] = v
        elif d["period"].startswith("M"): mon[d["year"]].append(v)
    for yr, v in mon.items():
        if yr not in out and len(v) >= 11 and int(yr) < datetime.now().year: out[yr] = round(sum(v) / len(v), 3)   # a month BLS skipped doesn't sink the year
    # published annual averages never change; the keyless API only serves recent years
    for yr, v in {"2015": 237.017, "2016": 240.007, "2017": 245.120, "2018": 251.107, "2019": 255.657, "2020": 258.811, "2021": 270.970, "2022": 292.655, "2023": 304.702}.items():
        out.setdefault(yr, v)
    out = dict(sorted(out.items()))
    print("CPI annual averages:", out)
    return {"series": "CPI-U, U.S. city average (BLS CUUR0000SA0), annual average", "annual": {int(k): v for k, v in out.items()}}

# ---------------- city sales tax collections (NAU AHRRC from ADOR) ----------------
NAU = "https://in.nau.edu/wp-content/uploads/sites/212/"
def nau_table(kind, fy):
    for suf in ("", "-1", "-2"):
        try: pages = pdf_pages(f"{NAU}{kind}-FY{fy:02d}{suf}.pdf")
        except Exception: continue
        rows = {}
        for t in pages:
            for l in t.splitlines():
                l = re.sub(r"\s+", " ", l.strip())
                m = re.match(r"^([A-Za-z][A-Za-z .'\-]+?) ((?:\d+(?:\.\d+)?% ?)(?:to \d+(?:\.\d+)?%)?(?: Eff\.? ?[\d/]+)?) ((?:\$-?[\d,]+\.\d\d ?)+)$", l)
                if not m: continue
                name, rate, amts = m.group(1).strip(), m.group(2), [float(x.replace("$", "").replace(",", "")) for x in m.group(3).split()]
                rates = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)%", rate)]
                eff = re.search(r"Eff\.? ?(\d+)/(\d+)/(\d+)", rate)
                rows[name.upper()] = {"rates": rates, "eff": [int(x) for x in eff.groups()] if eff else None, "amts": amts}
        if rows: return rows
    return None

def collections(cities_norm):
    out = {"fy": [], "retail": defaultdict(list)}
    for fy in range(21, (datetime.now().year % 100) + 2):
        t = nau_table("Retail-017", fy)
        if not t: print("collections: no retail table for FY", fy); continue
        out["fy"].append(2000 + fy); n = len(out["fy"])
        for nm, r in t.items():
            k = cities_norm.get(norm(nm))
            if not k: continue
            a = r["amts"]; months = a[:-1] if len(a) >= 2 and abs(sum(a[:-1]) - a[-1]) < 1 else a
            # taxable sales: collections / rate in force for the sales month (reported a month later)
            sales = 0.0
            for i, v in enumerate(months):
                rt = r["rates"][-1]
                if r["eff"] and len(r["rates"]) > 1:
                    mo, _, yy = r["eff"]; yy += 2000 if yy < 100 else 0
                    sm_year, sm = (2000 + fy - 1, 6 + i) if 6 + i <= 12 else (2000 + fy, 6 + i - 12)
                    if sm == 0: sm_year, sm = sm_year - 1, 12
                    rt = r["rates"][-1] if (sm_year, sm) >= (yy, mo) else r["rates"][0]
                sales += v / (rt / 100) if rt else 0
            lst = out["retail"][k]
            while len(lst) < n - 1: lst.append(None)
            lst.append([round(sum(months)), len(months), round(sales), r["rates"][-1]])
        for lst in out["retail"].values():
            while len(lst) < n: lst.append(None)
    out["retail"] = dict(out["retail"])
    last_full = None
    for fy in sorted(out["fy"], reverse=True):
        i = out["fy"].index(fy)
        if sum(1 for v in out["retail"].values() if v[i] and v[i][1] == 12) > 20: last_full = fy; break
    out["full_fy"] = last_full
    if last_full:
        for kind, key in (("Restaurant-Bar-011", "restaurant"), ("Hotel-044", "hotel")):
            t = nau_table(kind, last_full % 100) or {}
            out[key] = {cities_norm[norm(nm)]: round(r["amts"][-1]) for nm, r in t.items() if norm(nm) in cities_norm and len(r["amts"]) >= 12}
    print(f"collections: FY {out['fy']}, {len(out['retail'])} cities; last full year FY{last_full}; restaurants {len(out.get('restaurant', {}))}, hotels {len(out.get('hotel', {}))}")
    return out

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
    old = json.loads((DATA / "taxes.json").read_text()) if (DATA / "taxes.json").exists() else {}
    cnames = {norm(f["properties"]["name"]): f["properties"]["name"] for f in json.loads((DATA / "cities.json").read_text())["features"]}
    try: out["trend"] = trends(zyear, share, zpop, list(A))
    except Exception as e: print("trends failed:", e); out["trend"] = old.get("trend")
    try:
        ab = abstract()
        ab["city"] = {cnames[norm(k)]: v for k, v in ab["city"].items() if norm(k) in cnames}
        out["property"] = {"abstract": ab}
    except Exception as e: print("abstract failed:", e); out["property"] = {"abstract": (old.get("property") or {}).get("abstract")}
    try: out["property"]["maricopa"] = maricopa_levies()
    except Exception as e: print("maricopa levies failed:", e); out["property"]["maricopa"] = (old.get("property") or {}).get("maricopa")
    try: out["property"]["pima"] = pima_rates()
    except Exception as e: print("pima rates failed:", e); out["property"]["pima"] = (old.get("property") or {}).get("pima")
    out["property"]["extra"] = extra_rates()
    try: out["cpi"] = cpi()
    except Exception as e: print("cpi failed:", e); out["cpi"] = old.get("cpi")
    try: out["collections"] = collections(cnames)
    except Exception as e: print("collections failed:", e); out["collections"] = old.get("collections")
    # --- sales tax
    try:
        st = sales_tax()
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
