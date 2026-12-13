"""Local economy for each Arizona county and the state. Writes data/county_economy.json.

Runs on GitHub's servers once a month (.github/workflows/housing.yml, "Housing and economy"). Free public
sources, no keys needed:

  BLS QCEW      Quarterly Census of Employment and Wages: jobs at employers located in the county, number of
                business establishments, and average weekly pay, overall and for each private industry
                (NAICS sector), with the change from the same quarter a year earlier.
                https://www.bls.gov/cew/  (open data API: data.bls.gov/cew/data/api)
  BLS LAUS      Local Area Unemployment Statistics: unemployment rate and labor force, monthly, 10 years.
  Census BFS    Business Formation Statistics: applications to start a business (EIN applications), by year.

Each part is optional: a source that can't be reached keeps its last good copy.

Run:  pip install requests && python scripts/county_economy.py
"""
import csv, io, json, re, time
from datetime import date
from pathlib import Path
import requests

DATA = Path(__file__).resolve().parent.parent / "data"
OUT = DATA / "county_economy.json"
TODAY = date.today()
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})

COUNTY_FIPS = {"Apache": "001", "Cochise": "003", "Coconino": "005", "Gila": "007", "Graham": "009", "Greenlee": "011",
               "La Paz": "012", "Maricopa": "013", "Mohave": "015", "Navajo": "017", "Pima": "019", "Pinal": "021",
               "Santa Cruz": "023", "Yavapai": "025", "Yuma": "027"}
QCEW = "https://data.bls.gov/cew/data/api/{y}/{q}/area/{area}.csv"
BLS = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
BFS = "https://www.census.gov/econ/bfs/xlsx/bfs_county_apps_annual.xlsx"   # released each June
SECTORS = {"11": "Agriculture", "21": "Mining", "22": "Utilities", "23": "Construction", "31-33": "Manufacturing",
           "42": "Wholesale", "44-45": "Retail", "48-49": "Transportation & warehousing", "51": "Information",
           "52": "Finance & insurance", "53": "Real estate", "54": "Professional services", "55": "Management of companies",
           "56": "Administrative & support", "61": "Education", "62": "Health care", "71": "Arts & recreation",
           "72": "Hotels & restaurants", "81": "Other services"}


def get(url, **kw):
    for i in range(3):
        try:
            r = S.get(url, timeout=120, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (400, 403, 404):
                return None
        except requests.RequestException as e:
            print(f"  ! {url}: {e}")
        time.sleep(3 * (i + 1))
    return None


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---------- QCEW ----------
def qcew_area(area):
    """Newest quarter with data for this area. Returns (year, quarter, rows) or None."""
    for y in range(TODAY.year, TODAY.year - 3, -1):
        for q in (4, 3, 2, 1):
            r = get(QCEW.format(y=y, q=q, area=area))
            if r and len(r.content) > 500:
                return y, q, list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    return None


def qcew_summary(rows, county):
    tot_lvl, sec_lvl = ("70", "74") if county else ("50", "54")
    emp = lambda r: num(r.get("month3_emplvl"))
    tot = next((r for r in rows if r["own_code"] == "0" and r["agglvl_code"] == tot_lvl), None)
    if not tot:
        return None
    out = {"jobs": int(emp(tot) or 0), "establishments": int(num(tot["qtrly_estabs"]) or 0), "weekly_wage": int(num(tot["avg_wkly_wage"]) or 0),
           "jobs_chg": num(tot.get("oty_month3_emplvl_pct_chg")), "wage_chg": num(tot.get("oty_avg_wkly_wage_pct_chg")),
           "estab_chg": num(tot.get("oty_qtrly_estabs_pct_chg"))}
    gov = [r for r in rows if r["own_code"] in ("1", "2", "3") and r["agglvl_code"] == ("71" if county else "51")]
    out["government_jobs"] = int(sum(emp(r) or 0 for r in gov))
    inds = []
    for r in rows:
        if r["own_code"] == "5" and r["agglvl_code"] == sec_lvl and r["industry_code"] in SECTORS and r.get("disclosure_code", "") != "N":
            e = emp(r)
            if e:
                inds.append({"code": r["industry_code"], "name": SECTORS[r["industry_code"]], "jobs": int(e),
                             "establishments": int(num(r["qtrly_estabs"]) or 0), "weekly_wage": int(num(r["avg_wkly_wage"]) or 0),
                             "jobs_chg": num(r.get("oty_month3_emplvl_pct_chg"))})
    inds.sort(key=lambda x: -x["jobs"])
    out["industries"] = inds
    return out


def qcew():
    res, period = {}, None
    for name, f in [("Arizona", "04000")] + [(n, "04" + c) for n, c in COUNTY_FIPS.items()]:
        got = qcew_area(f)
        if not got:
            print(f"  qcew {name}: none"); continue
        y, q, rows = got
        s = qcew_summary(rows, name != "Arizona")
        if s:
            s["period"] = f"{y} Q{q}"; res[name] = s; period = period or s["period"]
    print(f"  qcew: {len(res)} areas, newest {period}")
    return res


# ---------- LAUS ----------
def laus():
    ids = {"LASST040000000000003": ("Arizona", "rate"), "LASST040000000000006": ("Arizona", "force")}
    for n, c in COUNTY_FIPS.items():
        ids[f"LAUCN04{c}0000000003"] = (n, "rate"); ids[f"LAUCN04{c}0000000006"] = (n, "force")
    out, keys = {}, list(ids)
    for a, b in ((TODAY.year - 9, TODAY.year),):
        for i in range(0, len(keys), 25):
            try:
                r = S.post(BLS, json={"seriesid": keys[i:i + 25], "startyear": str(a), "endyear": str(b)}, timeout=90).json()
            except (requests.RequestException, ValueError) as e:
                print(f"  ! laus: {e}"); return {}
            if r.get("status") != "REQUEST_SUCCEEDED":
                print(f"  ! laus: {r.get('message')}"); return {}
            for s in r["Results"]["series"]:
                name, kind = ids[s["seriesID"]]
                pts = sorted([f"{d['year']}-{d['period'][1:]}", num(d["value"])] for d in s["data"] if d["period"].startswith("M") and d["period"] != "M13" and num(d["value"]) is not None)
                if kind == "rate":
                    out.setdefault(name, {})["unemployment"] = [[p, v] for p, v in pts]
                elif pts:
                    out.setdefault(name, {})["labor_force"] = [pts[-1][0], int(pts[-1][1])]
            time.sleep(1)
    print(f"  laus: {len(out)} areas")
    return out


# ---------- BFS ----------
def bfs():
    r = get(BFS)
    if not r:
        print("  bfs: not reachable"); return {}, None
    try:
        import openpyxl
    except ImportError:
        print("  bfs: needs openpyxl (pip install openpyxl)"); return {}, None
    wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)
    by_code = {v: k for k, v in COUNTY_FIPS.items()}
    for ws in wb.worksheets:
        rows = [[("" if c is None else str(c).strip()) for c in row] for row in ws.iter_rows(values_only=True)]
        head_i = next((i for i, row in enumerate(rows[:30]) if any("county code" in c.lower() for c in row)), None)
        if head_i is None:
            continue
        head = rows[head_i]
        code_i = next(i for i, c in enumerate(head) if "county code" in c.lower())
        yrs = [(i, m.group(1)) for i, c in enumerate(head) for m in [re.search(r"((?:19|20)\d\d)", c)] if m]
        out = {}
        for row in rows[head_i + 1:]:
            c = re.sub(r"\D", "", row[code_i] if code_i < len(row) else "").zfill(5)
            n = by_code.get(c[2:]) if c.startswith("04") else None
            if n:
                out[n] = [[y, int(num(row[i]))] for i, y in yrs if i < len(row) and num(row[i]) is not None][-10:]
        print(f"  bfs: {len(out)} counties, years {yrs[0][1] if yrs else '?'}-{yrs[-1][1] if yrs else '?'} (sheet {ws.title})")
        if out:
            return out, BFS
    print("  bfs: no county table found in the workbook")
    return {}, None


def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    print("QCEW"); q = qcew()
    print("LAUS"); l = laus()
    print("BFS"); b, burl = bfs()
    areas = {}
    for name in ["Arizona"] + list(COUNTY_FIPS):
        o = (old.get("areas") or {}).get(name, {})
        a = {}
        a["qcew"] = q.get(name) or o.get("qcew")
        lv = l.get(name) or {}
        a["unemployment"] = lv.get("unemployment") or o.get("unemployment")
        a["labor_force"] = lv.get("labor_force") or o.get("labor_force")
        if name != "Arizona":
            a["business_applications"] = b.get(name) or o.get("business_applications")
        areas[name] = {k: v for k, v in a.items() if v}
    out = {"updated": TODAY.isoformat(), "areas": areas, "sources": {
        "qcew": {"name": "BLS Quarterly Census of Employment and Wages", "url": "https://www.bls.gov/cew/"},
        "laus": {"name": "BLS Local Area Unemployment Statistics", "url": "https://www.bls.gov/lau/"},
        **({"bfs": {"name": "Census Bureau Business Formation Statistics", "url": burl}} if burl else
           ({"bfs": old["sources"]["bfs"]} if "bfs" in (old.get("sources") or {}) else {}))}}
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print(f"wrote {OUT.name}: {sum(1 for v in areas.values() if v.get('qcew'))} with QCEW, "
          f"{sum(1 for v in areas.values() if v.get('unemployment'))} with unemployment, "
          f"{sum(1 for v in areas.values() if v.get('business_applications'))} with business applications")


if __name__ == "__main__":
    main()
