"""American Community Survey 5-year figures for every Arizona ZIP code tabulation area -> data/zip_acs.json.

Needs a CENSUS_API_KEY repository secret (the Census API requires a key); without one it does nothing.
"""
import json, os, sys, pathlib, datetime
import requests

KEY = os.environ.get("CENSUS_API_KEY", "").strip()
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "zip_acs.json"
V = {"inc": "B19013_001E", "age": "B01002_001E", "val": "B25077_001E", "rent": "B25064_001E", "own": "B25003_002E", "occ": "B25003_001E", "pov": "B17001_002E", "povu": "B17001_001E"}

def get(year, geo):
    r = requests.get(f"https://api.census.gov/data/{year}/acs/acs5", params={"get": ",".join(V.values()), "for": geo, "key": KEY}, timeout=120)
    r.raise_for_status(); rows = r.json(); return rows[0], rows[1:]

def num(x):
    try: v = float(x); return None if v < 0 else v   # the API uses large negative codes for "not available"
    except (TypeError, ValueError): return None

def pack(h, r):
    a = {k: num(r[h.index(c)]) for k, c in V.items()}
    return {"inc": a["inc"], "age": a["age"], "val": a["val"], "rent": a["rent"],
            "own": round(a["own"] / a["occ"], 4) if a["own"] is not None and a["occ"] else None,
            "pov": round(a["pov"] / a["povu"], 4) if a["pov"] is not None and a["povu"] else None}

def main():
    if not KEY: print("No CENSUS_API_KEY secret: skipping ZIP census figures."); return 0
    y = datetime.date.today().year - 1
    for year in (y, y - 1, y - 2):
        try:
            h, rows = get(year, "zip code tabulation area:*"); hs, st = get(year, "state:04"); break
        except Exception as e:
            print(f"ACS {year}: {e}", file=sys.stderr)
    else:
        return 1
    zips = {r[-1]: pack(h, r) for r in rows if r[-1][:2] in ("85", "86")}
    OUT.write_text(json.dumps({"span": f"{year - 4}–{year}", "updated": datetime.date.today().isoformat(), "az": pack(hs, st[0]), "zips": zips}, separators=(",", ":")))
    print(f"{len(zips)} Arizona ZIP codes written for ACS {year - 4}-{year}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
