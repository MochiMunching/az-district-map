"""Housing and cost of living for every Arizona city, county and district. Writes data/housing.json.

Runs on GitHub's servers once a month (.github/workflows/housing.yml). Three free public sources:

  Zillow Research   Typical home value (ZHVI, middle third of homes, seasonally adjusted) and typical
                    rent (ZORI, all rentals), monthly, for cities and counties Zillow covers (larger places).
                    https://www.zillow.com/research/data/
  Census ACS        5-year American Community Survey: median gross rent, median home value, share of
                    renters paying 30% or more of income on housing, share of homes owner-occupied, median
                    household income. Every city and town, county, legislative district and congressional
                    district. Needs the free key in the repository secret CENSUS_API_KEY.
  Census building   New housing units authorized by permit each year, split single-family and
  permits survey    multifamily, for cities, towns and counties.

Each part is optional: if a source can't be reached the rest still writes, and the last good copy of the
missing part is kept.

Run:  pip install requests && python scripts/housing.py
"""
import csv, io, json, os, re, time
from datetime import date
from pathlib import Path
import requests

DATA = Path(__file__).resolve().parent.parent / "data"
OUT = DATA / "housing.json"
TODAY = date.today()
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})

ZILLOW = "https://files.zillowstatic.com/research/public_csvs/{kind}/{geo}_{file}.csv"
ZHVI = ["zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month"]
ZORI = ["zori_uc_sfrcondomfr_sm_sa_month", "zori_uc_sfrcondomfr_sm_month"]
ACS = "https://api.census.gov/data/{y}/acs/acs5"
ACS_VARS = {  # code: name
    "B25064_001E": "rent", "B25077_001E": "value", "B19013_001E": "income",
    "B25070_001E": "r_all", "B25070_007E": "r30", "B25070_008E": "r35", "B25070_009E": "r40", "B25070_010E": "r50", "B25070_011E": "r_na",
    "B25003_001E": "occ", "B25003_002E": "own",
}
BPS_PLACE = "https://www2.census.gov/econ/bps/Place/West%20Region/we{y}a.txt"
BPS_COUNTY = "https://www2.census.gov/econ/bps/County/co{y}a.txt"


def norm(name):
    n = re.sub(r"\s+(city|town|village|CDP|county)$", "", name.strip(), flags=re.I)
    return re.sub(r"[^a-z]", "", n.lower())


def get(url, **kw):
    for i in range(3):
        try:
            r = S.get(url, timeout=180, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (404, 400, 204):
                return None
        except requests.RequestException as e:
            print(f"  ! {url}: {e}")
        time.sleep(3 * (i + 1))
    return None


# ---------- Zillow ----------
def zillow_series(kind, files, geo, want):
    """want: function(row) -> key or None. Returns {key: [[YYYY-MM, value], ...]}, source url."""
    for f in files:
        url = ZILLOW.format(kind=kind, geo=geo, file=f)
        r = get(url)
        if not r:
            continue
        rows = csv.reader(io.StringIO(r.content.decode("utf-8-sig")))
        head = next(rows)
        dates = [(i, h[:7]) for i, h in enumerate(head) if re.match(r"\d{4}-\d{2}-\d{2}$", h)]
        col = {h: i for i, h in enumerate(head)}
        out = {}
        first_keep = f"{TODAY.year - 11}-01"
        for row in rows:
            k = want(row, col)
            if not k:
                continue
            s = [[d, round(float(row[i]))] for i, d in dates if d >= first_keep and row[i] not in ("", "NA")]
            if s:
                out[k] = s
        print(f"  zillow {kind} {geo}: {len(out)} Arizona areas")
        return out, url
    print(f"  zillow {kind} {geo}: not reachable")
    return {}, None


def zillow(city_names, county_names):
    ck = {norm(n): n for n in city_names}
    cok = {norm(n): n for n in county_names}
    city = lambda row, c: ck.get(norm(row[c["RegionName"]])) if row[c["State"]] == "AZ" else None
    county = lambda row, c: cok.get(norm(row[c["RegionName"]])) if row[c["State"]] == "AZ" else None
    state = lambda row, c: "Arizona" if row[c["RegionName"]] == "Arizona" else None
    res, src = {}, []
    for kind, files, label in (("zhvi", ZHVI, "home_value"), ("zori", ZORI, "rent")):
        for geo, fn, bucket in (("City", city, "cities"), ("County", county, "counties"), ("State", state, "state")):
            s, url = zillow_series(kind, files, geo, fn)
            if url:
                src.append(url)
            for k, v in s.items():
                res.setdefault(bucket, {}).setdefault(k, {})[label] = v
    return res, src


# ---------- Census ACS ----------
def acs():
    key = os.environ.get("CENSUS_API_KEY")
    if not key:
        print("  acs: skipped (set the CENSUS_API_KEY repository secret; the Census API needs a free key)")
        return {}, None
    geos = {
        "cities": ("place:*", "state:04"),
        "counties": ("county:*", "state:04"),
        "ld": ("state legislative district (upper chamber):*", "state:04"),
        "cd": ("congressional district:*", "state:04"),
    }
    for y in range(TODAY.year - 1, TODAY.year - 5, -1):
        out = {}
        for bucket, (f, i) in geos.items():
            r = get(ACS.format(y=y), params={"get": "NAME," + ",".join(ACS_VARS), "for": f, "in": i, "key": key})
            if not r:
                break
            try:
                rows = r.json()
            except ValueError:
                break
            head = rows[0]
            for row in rows[1:]:
                d = dict(zip(head, row))
                v = {ACS_VARS[c]: (int(float(d[c])) if d[c] not in (None, "") and float(d[c]) >= 0 else None) for c in ACS_VARS}
                rec = {"rent": v["rent"], "value": v["value"], "income": v["income"]}
                denom = (v["r_all"] or 0) - (v["r_na"] or 0)
                if denom > 0:
                    rec["burden"] = round(100 * sum(v[k] or 0 for k in ("r30", "r35", "r40", "r50")) / denom, 1)
                    rec["renters"] = denom
                if v["occ"]:
                    rec["owner"] = round(100 * (v["own"] or 0) / v["occ"], 1)
                if rec["rent"] and rec["income"]:
                    rec["rent_share"] = round(100 * rec["rent"] * 12 / rec["income"], 1)
                if bucket == "cities":
                    k = "fips:" + d["place"]
                elif bucket == "counties":
                    k = re.sub(r" County, Arizona$", "", d["NAME"])
                elif bucket == "ld":
                    k = str(int(d["state legislative district (upper chamber)"])) if d["state legislative district (upper chamber)"].isdigit() else None
                else:
                    k = str(int(d["congressional district"])) if d["congressional district"].isdigit() else None
                if k:
                    out.setdefault(bucket, {})[k] = rec
        else:
            print(f"  acs {y}: " + ", ".join(f"{b} {len(out.get(b, {}))}" for b in geos))
            return {"year": y, **out}, ACS.format(y=y)
        print(f"  acs {y}: not published yet, trying the year before")
    return {}, None


# ---------- Census building permits ----------
def bps_rows(url):
    r = get(url)
    if not r:
        return None
    lines = r.content.decode("latin-1").splitlines()
    rows = list(csv.reader(lines))
    if len(rows) < 3:
        return None
    return rows


def units(row, start):
    """After the name come 1-unit, 2-unit, 3-4 and 5+ columns, each as buildings, units, value; take the units."""
    try:
        u = [int(float(row[start + j])) for j in (2, 5, 8, 11)]
    except (ValueError, IndexError):
        return None
    return u[0], u[1] + u[2] + u[3]


def permits(fips_by_city, county_names):
    by_fips = {f: n for n, f in fips_by_city.items()}
    cok = {norm(n): n for n in county_names}
    cities, counties, years = {}, {}, []
    for y in range(TODAY.year - 1, TODAY.year - 12, -1):
        rows = bps_rows(BPS_PLACE.format(y=y))
        if rows:
            years.append(y)
            head = [a.strip().lower() + " " + b.strip().lower() for a, b in zip(rows[0], rows[1] + [""] * len(rows[0]))]
            name_i = next((i for i, h in enumerate(head) if "place" in h and "name" in h), 16)
            st_i = next((i for i, h in enumerate(head) if "state" in h and "code" in h), 1)
            fp_i = next((i for i, h in enumerate(head) if "fips" in h and "place" in h), 5)
            if y == TODAY.year - 1 or not years[:-1]:
                print(f"  permits {y} columns: state={st_i} fips={fp_i} name={name_i}; header: {head[:20]}")
            for row in rows[2:]:
                if len(row) <= name_i + 12 or row[st_i].strip() not in ("4", "04"):
                    continue
                f = row[fp_i].strip().zfill(5)
                n = by_fips.get(f)
                u = units(row, name_i)
                if n and u:
                    a = cities.setdefault(n, {})
                    a[y] = [a.get(y, [0, 0])[0] + u[0], a.get(y, [0, 0])[1] + u[1]]
        crow = bps_rows(BPS_COUNTY.format(y=y))
        if crow:
            head = [a.strip().lower() + " " + b.strip().lower() for a, b in zip(crow[0], crow[1] + [""] * len(crow[0]))]
            name_i = next((i for i, h in enumerate(head) if "county" in h and "name" in h), 5)
            st_i = next((i for i, h in enumerate(head) if "fips" in h and "state" in h), 1)
            for row in crow[2:]:
                if len(row) <= name_i + 12 or row[st_i].strip() not in ("4", "04"):
                    continue
                n = cok.get(norm(row[name_i]))
                u = units(row, name_i)
                if n and u:
                    counties[n] = {**counties.get(n, {}), y: list(u)}
    fix = lambda d: {k: [[str(y), *v] for y, v in sorted(s.items())] for k, s in d.items()}
    print(f"  permits: years {sorted(years)}, {len(cities)} cities, {len(counties)} counties")
    return fix(cities), fix(counties), sorted(years)


def main():
    trends = json.loads((DATA / "city_trends.json").read_text())
    fips = trends.get("fips", {})                         # city name -> 5-digit place code
    cities = json.loads((DATA / "cities.json").read_text())
    city_names = [f["properties"]["name"] for f in cities["features"]]
    county_names = [f["properties"]["name"] for f in json.loads((DATA / "co.json").read_text())["features"]]
    old = json.loads(OUT.read_text()) if OUT.exists() else {}

    print("Zillow home values and rents")
    z, zsrc = zillow(city_names, county_names)
    print("Census ACS")
    a, asrc = acs()
    print("Census building permits")
    pc, pco, pyears = permits(fips, county_names)

    out = {"updated": TODAY.isoformat(), "cities": {}, "counties": {}, "ld": {}, "cd": {}, "state": {}, "sources": {}}
    if z:
        for b in ("cities", "counties", "state"):
            for k, v in z.get(b, {}).items():
                out[b].setdefault(k if b != "state" else "Arizona", {}).update(v)
        out["sources"]["zillow"] = {"name": "Zillow Research (ZHVI typical home value, ZORI typical rent)", "url": "https://www.zillow.com/research/data/", "files": zsrc}
    else:
        for b in ("cities", "counties", "state"):
            for k, v in (old.get(b) or {}).items():
                for f in ("home_value", "rent"):
                    if f in v:
                        out[b].setdefault(k, {})[f] = v[f]
        if "zillow" in old.get("sources", {}):
            out["sources"]["zillow"] = old["sources"]["zillow"]
    if a:
        by_fips = {f: n for n, f in fips.items()}
        for k, rec in a.get("cities", {}).items():
            n = by_fips.get(k[5:])
            if n:
                out["cities"].setdefault(n, {})["acs"] = rec
        for b in ("counties", "ld", "cd"):
            for k, rec in a.get(b, {}).items():
                out[b].setdefault(k, {})["acs"] = rec
        out["acs_year"] = a["year"]
        out["sources"]["acs"] = {"name": f"Census Bureau American Community Survey 5-year estimates, {a['year'] - 4}–{a['year']}", "url": asrc}
    else:
        for b in ("cities", "counties", "ld", "cd"):
            for k, v in (old.get(b) or {}).items():
                if "acs" in v:
                    out[b].setdefault(k, {})["acs"] = v["acs"]
        if "acs_year" in old:
            out["acs_year"] = old["acs_year"]; out["sources"]["acs"] = old["sources"]["acs"]
    if pyears:
        for n, s in pc.items():
            out["cities"].setdefault(n, {})["permits"] = s
        for n, s in pco.items():
            out["counties"].setdefault(n, {})["permits"] = s
        out["sources"]["permits"] = {"name": "Census Bureau Building Permits Survey (annual, units authorized)", "url": "https://www.census.gov/construction/bps/"}
    else:
        for b in ("cities", "counties"):
            for k, v in (old.get(b) or {}).items():
                if "permits" in v:
                    out[b].setdefault(k, {})["permits"] = v["permits"]
        if "permits" in old.get("sources", {}):
            out["sources"]["permits"] = old["sources"]["permits"]

    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print(f"wrote {OUT.name}: {len(out['cities'])} cities, {len(out['counties'])} counties, "
          f"{len(out['ld'])} legislative and {len(out['cd'])} congressional districts")


if __name__ == "__main__":
    main()
