"""Water for every Arizona district, county and city. Writes data/water.json.

Runs on GitHub's servers weekly (.github/workflows/water.yml). Free public sources, no keys:

  ADWR             Groundwater Active Management Areas (AMAs) and Irrigation Non-Expansion Areas (INAs):
                   boundaries from the Arizona Department of Water Resources map service. Each district, county
                   and city gets the share of its area inside each one; the outlines are also a map layer.
  Reclamation      Lake Mead and Lake Powell surface elevation (feet), daily, from the Bureau of Reclamation.
  Drought Monitor  Share of each county in each drought category, weekly (U.S. Drought Monitor, UNL).

The Colorado River operating rules are written below by hand from Reclamation's announcements, with sources;
update COLORADO when Reclamation sets the next period's operations (each August).

Each part is optional: a source that can't be reached keeps its last good copy.

Run:  pip install requests shapely && python scripts/water.py
"""
import csv, io, json, time
from datetime import date, timedelta
from pathlib import Path
import requests
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from shapely.validation import make_valid

DATA = Path(__file__).resolve().parent.parent / "data"
OUT = DATA / "water.json"
TODAY = date.today()
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})

AMA_URL = ("https://azwatermaps.azwater.gov/arcgis/rest/services/General/AMA_and_INA_2024/FeatureServer/0/query"
           "?where=1%3D1&outFields=*&outSR=4326&f=geojson")
AMA_PAGE = "https://www.azwater.gov/ama"
LAKES = {  # Reclamation Upper Colorado hydrodata: site id; parameter 49 = pool elevation (ft)
    "mead": {"name": "Lake Mead", "site": 921, "full": "1941-01-01"},      # record low counted after first filling
    "powell": {"name": "Lake Powell", "site": 919, "full": "1980-07-01"},
}
HYDRO = "https://www.usbr.gov/uc/water/hydrodata/reservoir_data/{site}/csv/49.csv"
USDM = ("https://usdmdataservices.unl.edu/api/CountyStatistics/GetDroughtSeverityStatisticsByAreaPercent"
        "?aoi=AZ&startdate={a}&enddate={b}&statisticsType=2")

# Statutory goals and what each kind of area means. Plain-language summaries of A.R.S. Title 45, Chapter 2.
AMA_INFO = {
    "PHOENIX AMA": "Goal: safe-yield, pumping no more groundwater than is naturally and artificially recharged.",
    "TUCSON AMA": "Goal: safe-yield, pumping no more groundwater than is naturally and artificially recharged.",
    "PRESCOTT AMA": "Goal: safe-yield, pumping no more groundwater than is naturally and artificially recharged.",
    "PINAL AMA": "Goal: allow non-farm water uses to develop while preserving the farm economy as long as feasible.",
    "SANTA CRUZ AMA": "Goal: safe-yield and preventing long-term declines in the local water table.",
    "DOUGLAS AMA": "Designated by local voters in 2022; see ADWR for its management goal.",
    "WILLCOX AMA": "A newer AMA; see ADWR for its management goal.",
    "RANEGRAS PLAIN AMA": "A newer AMA; see ADWR for its management goal.",
}
KIND_INFO = {
    "AMA": "Active Management Area: groundwater pumping is metered and regulated, new farmland can't be irrigated, "
           "and new subdivisions must prove a 100-year assured water supply.",
    "INA": "Irrigation Non-Expansion Area: no new farmland can be irrigated with groundwater; large wells report their pumping.",
}

# Colorado River operations, from Reclamation (update each August).
COLORADO = {
    "as_of": "2026-08-21",
    "headline": "2027–2028 Operating Guidelines in effect",
    "points": [
        "Interior signed new Colorado River operating guidelines for 2027 and 2028 on August 21, 2026. They follow the 2007 Interim Guidelines, which governed operations through 2026.",
        "Lower Basin deliveries are cut by 1.25 million acre-feet in each of the two years. Under the Lower Basin states' proposed sharing agreement, Arizona's share of the cut is 760,000 acre-feet a year.",
        "The Lower Basin states are also to conserve and store at least 700,000 acre-feet over the two years.",
        "Releases from Lake Powell are set to keep it at or above 3,510 feet to protect Glen Canyon Dam.",
    ],
    "arizona_note": "Arizona's Colorado River water reaches Maricopa, Pinal and Pima counties through the Central Arizona Project canal; cuts fall first on CAP supplies.",
    "sources": [
        {"name": "Reclamation news release, Aug 21, 2026", "url": "https://www.usbr.gov/newsroom/news-release/5392"},
        {"name": "2027–2028 Operating Guidelines (PDF)", "url": "https://www.usbr.gov/ColoradoRiverBasin/post2026/decision-doc/2027-2028OperatingGuidelines_Final.pdf"},
    ],
}


def get(url, **kw):
    for i in range(3):
        try:
            r = S.get(url, timeout=120, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (400, 403, 404):
                print(f"  ! {r.status_code} {url}"); return None
        except requests.RequestException as e:
            print(f"  ! {url}: {e}")
        time.sleep(4 * (i + 1))
    return None


def geom(f):
    g = make_valid(shape(f["geometry"]))
    return g if g.is_valid else g.buffer(0)


# ---------- groundwater areas ----------
def groundwater():
    r = get(AMA_URL)
    if not r:
        return None
    fc = r.json()
    areas = []
    for f in fc.get("features", []):
        p = {k.upper(): v for k, v in (f.get("properties") or {}).items()}
        name = (p.get("BASIN_NAME") or p.get("NAME") or "").strip()
        if not name or not f.get("geometry"):
            continue
        kind = "AMA" if "AMA" in name.upper() else "INA" if "INA" in name.upper() else (p.get("TYPE") or p.get("AREA_TYPE") or "").upper()[:3]
        if kind not in ("AMA", "INA"):
            continue
        areas.append({"name": name.upper(), "kind": kind, "g": geom(f)})
    merged = {}
    for a in areas:  # one shape per area
        merged.setdefault((a["name"], a["kind"]), []).append(a["g"])
    areas = [{"name": n, "kind": k, "g": unary_union(gs)} for (n, k), gs in merged.items()]
    print(f"  groundwater: {len(areas)} areas: {sorted(a['name'] for a in areas)}; fields {sorted((fc['features'][0].get('properties') or {}).keys()) if fc.get('features') else []}")
    return areas


def pretty(n):
    return " ".join(w.capitalize() if w not in ("AMA", "INA") else w for w in n.split())


def overlaps(areas):
    out = {}
    for lv, path in (("ld", "ld.json"), ("cd", "cd.json"), ("co", "co.json"), ("cities", "cities.json")):
        fc = json.loads((DATA / path).read_text())
        res = {}
        for f in fc["features"]:
            g = geom(f)
            if g.is_empty or not g.area:
                continue
            key = f["properties"]["name"] if lv in ("co", "cities") else str(f["properties"]["district"])
            hits = []
            for a in areas:
                if not g.intersects(a["g"]):
                    continue
                share = g.intersection(a["g"]).area / g.area
                if share >= 0.005:
                    hits.append({"name": pretty(a["name"]), "kind": a["kind"], "share": round(share, 3)})
            res[key] = sorted(hits, key=lambda h: -h["share"])
        out[lv] = res
        print(f"  overlaps {lv}: {sum(1 for v in res.values() if v)} of {len(res)} touch a groundwater area")
    return out


def outlines(areas):
    feats = []
    for a in areas:
        g = a["g"].simplify(0.003, preserve_topology=True)
        feats.append({"type": "Feature", "properties": {"name": pretty(a["name"]), "kind": a["kind"]},
                      "geometry": json.loads(json.dumps(mapping(g), default=float), parse_float=lambda x: round(float(x), 4))})
    return {"type": "FeatureCollection", "features": feats}


# ---------- reservoirs ----------
def lake(site, full):
    r = get(HYDRO.format(site=site))
    if not r:
        return None
    rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
    pts = []
    for row in rows[1:]:
        if len(row) >= 2 and row[1].strip():
            try:
                pts.append([row[0].strip()[:10], round(float(row[1]), 2)])
            except ValueError:
                pass
    if not pts:
        return None
    pts.sort()
    cutoff = (TODAY - timedelta(days=365 * 15)).isoformat()
    monthly = {}
    for d, v in pts:
        if d >= cutoff:
            monthly[d[:7]] = v          # last reading of each month
    return {"latest": pts[-1], "monthly": [[k, v] for k, v in sorted(monthly.items())],
            "year_ago": next((p for p in reversed(pts) if p[0] <= (date.fromisoformat(pts[-1][0]) - timedelta(days=365)).isoformat()), None),
            "record_low": min((p for p in pts if p[0] >= full), key=lambda p: p[1])}


def lakes():
    out = {}
    for k, L in LAKES.items():
        s = lake(L["site"], L["full"])
        if s:
            out[k] = {"name": L["name"], **s}
            print(f"  {L['name']}: {s['latest'][1]} ft on {s['latest'][0]}")
        else:
            print(f"  {L['name']}: not reachable")
    return out


# ---------- drought ----------
def drought():
    a = (TODAY - timedelta(days=21)).strftime("%m/%d/%Y"); b = TODAY.strftime("%m/%d/%Y")
    r = get(USDM.format(a=a, b=b), headers={"Accept": "application/json"})
    if not r:
        return {}
    try:
        rows = r.json()
    except ValueError:
        rows = list(csv.DictReader(io.StringIO(r.text)))
    latest = {}
    for row in rows:
        row = {k.lower(): v for k, v in row.items()}
        name = (row.get("county") or "").replace(" County", "").strip()
        when = (row.get("validstart") or row.get("mapdate") or "")[:10]
        if not name or not when:
            continue
        if name not in latest or when > latest[name]["date"]:
            vals = {}
            for c in ("none", "d0", "d1", "d2", "d3", "d4"):
                try:
                    vals[c] = round(float(row.get(c, 0) or 0), 1)
                except ValueError:
                    vals[c] = 0.0
            latest[name] = {"date": when, **vals}
    print(f"  drought: {len(latest)} counties" + (f", week of {max(v['date'] for v in latest.values())}" if latest else ""))
    return latest


def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    print("Groundwater areas (ADWR)")
    areas = groundwater()
    gw = {"overlaps": overlaps(areas), "outlines": outlines(areas)} if areas else {k: old.get(k) for k in ("overlaps", "outlines")}
    print("Reservoirs (Reclamation)")
    lk = lakes() or old.get("lakes") or {}
    for k in LAKES:
        if k not in lk and k in (old.get("lakes") or {}):
            lk[k] = old["lakes"][k]
    print("Drought (U.S. Drought Monitor)")
    dr = drought() or old.get("drought") or {}
    out = {"updated": TODAY.isoformat(), "overlaps": gw["overlaps"], "outlines": gw["outlines"],
           "ama_info": {pretty(k): v for k, v in AMA_INFO.items()}, "kind_info": KIND_INFO,
           "lakes": lk, "drought": dr, "colorado": COLORADO,
           "sources": {"groundwater": {"name": "Arizona Department of Water Resources, AMA and INA boundaries", "url": AMA_PAGE},
                       "lakes": {"name": "Bureau of Reclamation reservoir data", "url": "https://www.usbr.gov/uc/water/hydrodata/reservoir_data/site_map.html"},
                       "drought": {"name": "U.S. Drought Monitor (National Drought Mitigation Center, USDA, NOAA)", "url": "https://droughtmonitor.unl.edu/"}}}
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print(f"wrote {OUT.name}")


if __name__ == "__main__":
    main()
