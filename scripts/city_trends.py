"""Population and economic trends for each Arizona city and town. Writes data/city_trends.json.

Runs on GitHub's servers with the population job (.github/workflows/population.yml), monthly.

Series (each a list of [period, value], oldest first):
  population  Census Bureau population estimates, July 1 of each year.
              2015-2019 from the 2010s estimates (vintage 2019), 2020 on from the newest vintage.
              The two sets are built on different census bases, so a small step at 2020 is possible.
  jobs        Employed residents (household survey), BLS Local Area Unemployment Statistics.
              Monthly; BLS publishes this for cities of about 25,000 people or more.
  unemployment  Unemployment rate (%), same source and coverage, monthly.
  income      Median household income (dollars, not adjusted for inflation), Census American
              Community Survey 5-year estimates, by the survey's last year. All cities and towns.
              The Census API needs a free key: set the repository secret CENSUS_API_KEY
              (sign up at https://api.census.gov/data/key_signup.html). Without it, income is skipped.

Run:  pip install requests && python scripts/city_trends.py
"""
import csv, io, json, os, re, sys, time
from datetime import date
from pathlib import Path
import requests

DATA = Path(__file__).resolve().parent.parent / "data"
POP_NEW = "https://www2.census.gov/programs-surveys/popest/datasets/2020-{v}/cities/totals/sub-est{v}_4.csv"
POP_2010S = ["https://www2.census.gov/programs-surveys/popest/datasets/2010-2019/cities/totals/sub-est2019_4.csv",
             "https://www2.census.gov/programs-surveys/popest/datasets/2010-2019/cities/totals/SUB-EST2019_4.csv"]
ACS = "https://api.census.gov/data/{y}/acs/acs5?get=NAME,B19013_001E&for=place:*&in=state:04"
BLS = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})
TODAY = date.today()


def get_csv(url):
    try:
        r = S.get(url, timeout=120)
    except requests.RequestException as e:
        print(f"  ! {url}: {e}"); return None
    if r.status_code != 200 or b"SUMLEV" not in r.content[:300].upper():
        return None
    return list(csv.DictReader(io.StringIO(r.content.decode("latin-1").lstrip("﻿"))))


def key(name, census=False):
    n = re.sub(r"\s+(city|town|village|CDP)$", "", name.strip(), flags=re.I) if census else name
    return re.sub(r"[^a-z]", "", n.lower())


def population(names):
    out, fips, src = {n: {} for n in names}, {}, []
    for v in range(TODAY.year, 2023, -1):
        rows = get_csv(POP_NEW.format(v=v))
        if rows:
            src.append(POP_NEW.format(v=v)); break
    else:
        rows, v = None, None
    if rows:
        by = {key(r["NAME"], True): r for r in rows if r["SUMLEV"] == "162"}
        for n in names:
            r = by.get(key(n))
            if not r: continue
            fips[n] = r["PLACE"].zfill(5)
            for y in range(2020, v + 1):
                if r.get(f"POPESTIMATE{y}"): out[n][y] = int(r[f"POPESTIMATE{y}"])
    old = next((x for x in (get_csv(u) for u in POP_2010S) if x), None)
    if old:
        src.append("Census Bureau vintage 2019 city estimates (2010-2019)")
        cols = {c.upper(): c for c in old[0]}
        by = {key(r[cols["NAME"]], True): r for r in old if r[cols["SUMLEV"]] == "162"}
        for n in names:
            r = by.get(key(n))
            if not r: continue
            fips.setdefault(n, r[cols["PLACE"]].zfill(5))
            for y in range(2010, 2020):
                c = cols.get(f"POPESTIMATE{y}")
                if c and r[c]: out[n][y] = int(r[c])
    print(f"population: {sum(1 for n in out if out[n])} cities; latest year {v}")
    return {n: sorted([str(y), p] for y, p in s.items()) for n, s in out.items() if s}, fips, src


def income(fips):
    """Needs a free Census API key in the CENSUS_API_KEY environment variable (a GitHub secret)."""
    key = os.environ.get("CENSUS_API_KEY")
    if not key:
        print("income: skipped (no CENSUS_API_KEY; the Census API now requires a free key)")
        return {}, []
    by_fips = {f: n for n, f in fips.items()}
    out, years = {}, []
    for y in range(TODAY.year - 1, 2012, -1):
        try:
            r = S.get(ACS.format(y=y) + "&key=" + key, timeout=60)
            rows = r.json() if r.status_code == 200 else None
        except (requests.RequestException, ValueError):
            rows = None
        if not rows:
            continue
        years.append(y)
        hdr = rows[0]; iv, ip = hdr.index("B19013_001E"), hdr.index("place")
        for row in rows[1:]:
            n = by_fips.get(row[ip])
            try: val = int(row[iv])
            except (TypeError, ValueError): continue
            if n and val > 0: out.setdefault(n, {})[y] = val
        if len(years) >= 11: break
        time.sleep(0.3)
    print(f"income: ACS 5-year {min(years) if years else '-'}-{max(years) if years else '-'}, {len(out)} cities")
    return {n: sorted([str(y), v] for y, v in s.items()) for n, s in out.items()}, years


def bls(fips, pops):
    """Monthly employment (measure 05) and unemployment rate (03) for cities of ~25,000+."""
    sid = lambda f, m: f"LAUCT04{f}000000{m}"
    big = [n for n in fips if pops.get(n, 0) >= 20000]
    series = {sid(fips[n], m): (n, k) for n in big for m, k in (("05", "jobs"), ("03", "unemployment"))}
    out, ids, notes = {}, list(series), []
    end = TODAY.year
    spans = [(end - 9, end), (end - 11, end - 10)]           # v1 allows 10 years per request
    for i in range(0, len(ids), 25):
        for a, b in spans:
            try:
                r = S.post(BLS, json={"seriesid": ids[i:i + 25], "startyear": str(a), "endyear": str(b)}, timeout=90)
                j = r.json()
            except (requests.RequestException, ValueError) as e:
                notes.append(str(e)); continue
            if j.get("status") != "REQUEST_SUCCEEDED":
                notes.append("; ".join(j.get("message") or [j.get("status", "?")]));
                if "threshold" in " ".join(j.get("message") or []).lower(): return out, notes
            for s in (j.get("Results") or {}).get("series", []):
                n, k = series[s["seriesID"]]
                for d in s.get("data", []):
                    p = d["period"]
                    if not p.startswith("M") or p == "M13" or d.get("value") in (None, "-", ""): continue
                    out.setdefault(n, {}).setdefault(k, {})[f"{d['year']}-{p[1:]}"] = float(d["value"])
            time.sleep(1)
    print(f"BLS: {len(out)} cities with jobs data")
    res = {n: {k: sorted([m, (int(v) if k == "jobs" else v)] for m, v in s.items()) for k, s in d.items()} for n, d in out.items()}
    return res, [x for x in notes if "does not exist" not in x.lower()][:5]


def main():
    names = [f["properties"]["name"] for f in json.loads((DATA / "cities.json").read_text())["features"]]
    prev = json.loads((DATA / "city_trends.json").read_text()) if (DATA / "city_trends.json").exists() else {}
    pop, fips, psrc = population(names)
    if not fips:
        sys.exit("Couldn't read the Census city estimates.")
    latest = {n: s[-1][1] for n, s in pop.items()}
    inc, iyears = income(fips)
    jobs, notes = bls(fips, latest)
    cities = {}
    for n in names:
        c = {}
        if n in pop: c["population"] = pop[n]
        if n in inc: c["income"] = inc[n]
        elif (prev.get("cities", {}).get(n) or {}).get("income"): c["income"] = prev["cities"][n]["income"]
        j = jobs.get(n) or (prev.get("cities", {}).get(n) or {})
        for k in ("jobs", "unemployment"):
            if j.get(k): c[k] = j[k]
        if c: cities[n] = c
    out = {"updated": TODAY.isoformat(), "fips": fips, "cities": cities,
           "sources": {"population": psrc, "income": f"Census ACS 5-year estimates, table B19013 ({min(iyears) if iyears else ''}-{max(iyears) if iyears else ''})",
                       "jobs": "BLS Local Area Unemployment Statistics (employed residents), monthly", "unemployment": "BLS Local Area Unemployment Statistics, monthly"},
           "notes": notes}
    (DATA / "city_trends.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"{len(cities)} cities written; BLS notes: {notes or 'none'}")


if __name__ == "__main__":
    main()
