"""Each city's economic base: which industries its jobs are in, and where in the city those jobs are.
Writes data/city_economy.json.

Runs on GitHub's servers with the monthly population job (.github/workflows/population.yml).

Source: U.S. Census Bureau LEHD Origin-Destination Employment Statistics (LODES 8), the data behind
OnTheMap. The "workplace area characteristics" file counts jobs at each census block by industry
sector (NAICS); the crosswalk file gives each block's city and coordinates.
  https://lehd.ces.census.gov/data/lodes/LODES8/az/wac/az_wac_S000_JT00_{year}.csv.gz
  https://lehd.ces.census.gov/data/lodes/LODES8/az/az_xwalk.csv.gz

For each city and town:
  sectors  jobs located in the city by sector, with its share and a location quotient
           (the sector's share of the city's jobs divided by its share statewide; above 1 means
           the city specialises in it)
  hubs     for all jobs and for each of the city's top sectors, the areas (about 1 km squares)
           with the most of those jobs, placed at the jobs-weighted centre of their blocks

Run:  pip install requests && python scripts/city_economy.py
"""
import csv, gzip, io, json, sys
from collections import defaultdict
from datetime import date
from pathlib import Path
import requests

DATA = Path(__file__).resolve().parent.parent / "data"
BASE = "https://lehd.ces.census.gov/data/lodes/LODES8/az"
WAC = BASE + "/wac/az_wac_S000_JT00_{y}.csv.gz"
XWALK = BASE + "/az_xwalk.csv.gz"
SECTORS = {
    "CNS01": "Agriculture, forestry & fishing", "CNS02": "Mining", "CNS03": "Utilities", "CNS04": "Construction",
    "CNS05": "Manufacturing", "CNS06": "Wholesale trade", "CNS07": "Retail trade", "CNS08": "Transportation & warehousing",
    "CNS09": "Information", "CNS10": "Finance & insurance", "CNS11": "Real estate", "CNS12": "Professional, scientific & technical services",
    "CNS13": "Management of companies", "CNS14": "Administrative & support services", "CNS15": "Educational services",
    "CNS16": "Health care & social assistance", "CNS17": "Arts, entertainment & recreation", "CNS18": "Accommodation & food services",
    "CNS19": "Other services", "CNS20": "Public administration"}
TOP_SECTORS, HUBS = 6, 6
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})


def gz_rows(url):
    try:
        r = S.get(url, timeout=300)
    except requests.RequestException as e:
        print(f"  ! {url}: {e}"); return None
    if r.status_code != 200:
        return None
    return csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(r.content)), encoding="latin-1"))


def main():
    trends = json.loads((DATA / "city_trends.json").read_text()) if (DATA / "city_trends.json").exists() else {}
    fips = trends.get("fips") or {}
    if not fips:
        sys.exit("Needs data/city_trends.json (city place codes); run scripts/city_trends.py first.")
    by_plc = {"04" + f: n for n, f in fips.items()}

    year, wac = None, None
    for y in range(date.today().year - 1, 2017, -1):
        wac = gz_rows(WAC.format(y=y))
        if wac:
            year = y; print(f"LODES workplace jobs: {y}"); break
    xw = gz_rows(XWALK)
    if not wac or not xw:
        print("LODES files not reachable; keeping the previous data."); return

    blocks = {}
    for r in xw:
        n = by_plc.get(r.get("stplc", ""))
        if n:
            blocks[r["tabblk2020"]] = (n, float(r["blklatdd"]), float(r["blklondd"]))
    state = defaultdict(int); city = defaultdict(lambda: defaultdict(int))
    cells = defaultdict(lambda: defaultdict(lambda: [0, 0.0, 0.0]))     # (city, sector) -> cell -> [jobs, Σlat·j, Σlon·j]
    for r in wac:
        jobs = {k: int(r[k]) for k in SECTORS}; tot = int(r["C000"])
        for k, v in jobs.items(): state[k] += v
        state["C000"] += tot
        b = blocks.get(r["w_geocode"])
        if not b or tot == 0: continue
        n, lat, lon = b; cell = (round(lat / .01), round(lon / .012))
        for k, v in list(jobs.items()) + [("C000", tot)]:
            if not v: continue
            city[n][k] += v
            c = cells[(n, k)][cell]; c[0] += v; c[1] += lat * v; c[2] += lon * v

    out = {}
    for n, j in city.items():
        tot = j["C000"]
        if not tot: continue
        secs = []
        for k, name in SECTORS.items():
            v = j.get(k, 0)
            if not v: continue
            share = v / tot; lq = share / (state[k] / state["C000"]) if state[k] else None
            secs.append({"code": k, "name": name, "jobs": v, "share": round(100 * share, 1), "lq": round(lq, 2) if lq else None})
        secs.sort(key=lambda s: -s["jobs"])
        def hubs(k):
            cs = sorted(cells[(n, k)].values(), key=lambda c: -c[0])
            total = sum(c[0] for c in cs)
            return [{"lat": round(c[1] / c[0], 4), "lon": round(c[2] / c[0], 4), "jobs": c[0], "share": round(100 * c[0] / total, 1)}
                    for c in cs[:HUBS] if c[0] >= max(10, .02 * total)]
        out[n] = {"jobs": tot, "sectors": secs, "hubs": {"C000": hubs("C000"), **{s["code"]: hubs(s["code"]) for s in secs[:TOP_SECTORS]}}}
    res = {"year": year, "source": "U.S. Census Bureau, LEHD Origin-Destination Employment Statistics (LODES 8), workplace area characteristics",
           "source_urls": [WAC.format(y=year), XWALK], "sectors": SECTORS,
           "state_jobs": state["C000"], "state_share": {k: round(100 * state[k] / state["C000"], 1) for k in SECTORS},
           "note": "Jobs located in each city (where people work, not where they live), all jobs including public sector; "
                   "hubs are areas of about 1 km by 1 km.", "cities": out}
    (DATA / "city_economy.json").write_text(json.dumps(res, separators=(",", ":")))
    print(f"{len(out)} cities; {state['C000']:,} jobs statewide in {year}")


if __name__ == "__main__":
    main()
