"""Latest Census Bureau population estimates for Arizona cities, towns and counties. Writes data/population.json.

Runs on GitHub's servers (.github/workflows/population.yml) on the 1st of each month and keeps the newest
"vintage" it finds; the Census Bureau publishes a new one each year (counties in March, cities in May,
county race and ethnicity in June). District populations stay on the 2020 Census, which the districts
were drawn from.

Files (Census Bureau Population Estimates Program):
  cities and towns:   .../popest/datasets/2020-{V}/cities/totals/sub-est{V}_4.csv
  county detail:      .../popest/datasets/2020-{V}/counties/asrh/cc-est{V}-alldata-04.csv

Run:  pip install requests && python scripts/population.py
"""
import csv, io, json, re, sys
from datetime import date
from pathlib import Path
import requests

DATA = Path(__file__).resolve().parent.parent / "data"
BASE = "https://www2.census.gov/programs-surveys/popest/datasets"
CITIES = BASE + "/2020-{v}/cities/totals/sub-est{v}_4.csv"
COUNTY = BASE + "/2020-{v}/counties/asrh/cc-est{v}-alldata-04.csv"
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})


def fetch(url):
    try:
        r = S.get(url, timeout=120)
    except requests.RequestException as e:
        print(f"  ! {url}: {e}"); return None
    if r.status_code != 200 or not r.content[:200].lstrip().upper().startswith((b"SUMLEV", b"\xef\xbb\xbfSUMLEV")):
        return None
    return list(csv.DictReader(io.StringIO(r.content.decode("latin-1").lstrip("﻿"))))


def newest(pattern):
    for v in range(date.today().year, 2023, -1):
        rows = fetch(pattern.format(v=v))
        if rows:
            print(f"found vintage {v}: {pattern.format(v=v)}")
            return v, rows
    return None, None


def key(name, census=False):
    """'Bullhead City city' (Census) and 'Bullhead City' (map) both become 'bullheadcity'."""
    n = re.sub(r"\s+(city|town|village|CDP)$", "", name.strip(), flags=re.I) if census else name
    return re.sub(r"[^a-z]", "", n.lower())


def main():
    names = [f["properties"]["name"] for f in json.loads((DATA / "cities.json").read_text())["features"]]
    counties = [f["properties"]["name"] for f in json.loads((DATA / "co.json").read_text())["features"]]
    prev = json.loads((DATA / "population.json").read_text()) if (DATA / "population.json").exists() else {}
    out = {"note": "U.S. Census Bureau Population Estimates Program, estimates as of July 1. District populations stay on the "
                   "2020 Census, which Arizona's districts were drawn from.", "cities": {}, "counties": {}}

    v, rows = newest(CITIES)
    if rows:
        col = f"POPESTIMATE{v}"
        by = {key(r["NAME"], True): r for r in rows if r["SUMLEV"] == "162"}            # incorporated places, whole
        for n in names:
            r = by.get(key(n))
            if not r: print(f"  ! no estimate for {n}"); continue
            pop, base = int(r[col]), int(r["ESTIMATESBASE2020"])
            out["cities"][n] = {"pop": pop, "base2020": base, "growth_pct": round(100 * (pop - base) / base, 1) if base else None}
        cty = {key(r["NAME"].replace(" County", ""), True): r for r in rows if r["SUMLEV"] == "050"}
        for n in counties:
            r = cty.get(key(n))
            if r: out["counties"][n] = {"pop": int(r[col]), "base2020": int(r["ESTIMATESBASE2020"])}
        out["cities_vintage"], out["cities_as_of"], out["cities_source"] = v, f"{v}-07-01", CITIES.format(v=v)
    elif prev.get("cities"):
        print("City estimates not reachable; keeping the previous ones.")
        for k in ("cities", "cities_vintage", "cities_as_of", "cities_source"): out[k] = prev.get(k)
        out["counties"] = prev.get("counties", {})

    cv, crow = newest(COUNTY)
    if crow:
        yr = str(cv - 2020 + 2)                       # YEAR code for July 1 of the vintage year (1 = April 2020 base)
        for r in crow:
            if r["AGEGRP"] != "0" or r["YEAR"] != yr: continue
            n = r["CTYNAME"].replace(" County", "")
            if n not in counties: continue
            g = lambda *cols: sum(int(r[c + "_MALE"]) + int(r[c + "_FEMALE"]) for c in cols)
            tot = int(r["TOT_POP"]); pc = lambda x: round(100 * x / tot, 1)
            c = out["counties"].setdefault(n, {})
            c.update({"pop": tot, "latino": pc(g("H")), "white": pc(g("NHWA")), "black": pc(g("NHBA")),
                      "asian": pc(g("NHAA", "NHNA")), "native": pc(g("NHIA"))})
            base = c.get("base2020") or (prev.get("counties", {}).get(n) or {}).get("base2020")
            if base: c["base2020"], c["growth_pct"] = base, round(100 * (tot - base) / base, 1)
        out["counties_vintage"], out["counties_as_of"], out["counties_source"] = cv, f"{cv}-07-01", COUNTY.format(v=cv)
        out["race_note"] = "County shares: Latino of any race; other groups are non-Hispanic and one race alone (Asian / PI includes Native Hawaiian and Pacific Islander)."
    elif prev.get("counties_vintage"):
        print("County detail not reachable; keeping the previous figures.")
        for k in ("counties_vintage", "counties_as_of", "counties_source", "race_note"): out[k] = prev.get(k)
        for n, c in prev.get("counties", {}).items():
            out["counties"].setdefault(n, {}).update({k: c[k] for k in ("latino", "white", "black", "asian", "native") if k in c})
    for n, c in out["counties"].items():                # growth from city-file totals when the detail file is missing
        if "growth_pct" not in c and c.get("base2020"): c["growth_pct"] = round(100 * (c["pop"] - c["base2020"]) / c["base2020"], 1)

    if not out["cities"] and not out["counties"]:
        sys.exit("No Census files could be read.")
    tot = sum(c["pop"] for c in out["counties"].values() if c.get("pop"))
    out["arizona"] = {"pop": tot}
    (DATA / "population.json").write_text(json.dumps(out, indent=1))
    print(f"{len(out['cities'])} cities, {len(out['counties'])} counties; Arizona total {tot:,}")


if __name__ == "__main__":
    main()
