"""Drought, snowpack, reservoirs and tribal lands for every state map: python scripts/states/env.py

Reads the outlines the main build made and writes states/<state>/data/env.json, plus two layers all the maps share:
states/shared/drought.json and states/shared/tribal.json. Runs weekly, after the Drought Monitor comes out on Thursdays."""
import datetime, json, math, re, sys
from email.utils import parsedate_to_datetime
from pathlib import Path
from shapely.geometry import mapping, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree
sys.dont_write_bytecode = True; sys.path.insert(0, str(Path(__file__).parent))
import geo
from config import STATES
from util import CACHE, ROOT, S, cached, get, unzip

NRCS = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/"; TODAY = datetime.date.today(); D = ROOT / "states"
flat = lambda g: transform(lambda x, y, z=None: (x * math.pi / 180, [math.sin(v * math.pi / 180) for v in y] if hasattr(y, "__len__") else math.sin(y * math.pi / 180)), g)   # equal-area, so shares are right even in Alaska
west = lambda g: transform(lambda x, y, z=None: ([v - 360 if v > 0 else v for v in x] if hasattr(x, "__len__") else (x - 360 if x > 0 else x), y), g)
dump = lambda p, d: json.dump(d, open(p, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)


def drought():
    """The current national map, kept to the West. Each level holds only its own category, so shares are added up below."""
    r = get("https://droughtmonitor.unl.edu/data/json/usdm_current.json"); raw = CACHE / "usdm.json"; raw.write_bytes(r.content); out = CACHE / "usdm_west.json"
    date = (parsedate_to_datetime(r.headers["Last-Modified"]).date() if r.headers.get("Last-Modified") else TODAY); date -= datetime.timedelta((date.weekday() - 1) % 7)   # maps describe conditions as of Tuesday
    geo.mapshaper("-i", raw, "-filter-fields", "DM", "-filter-slivers", "-clip", "bbox=-180,17,-101.9,72", "remove-slivers", "-simplify", "weighted", "interval=2500", "keep-shapes", "-clean", "-o", "precision=0.001", "format=geojson", "force", out)
    J = json.load(open(out)); return date.isoformat(), J, {f["properties"]["DM"]: shape(f["geometry"]).buffer(0) for f in J["features"] if f["geometry"]}


def tribal():
    """Reservations, trust land, Hawaiian home lands and Alaska Native villages. Areas drawn only for statistics elsewhere are left out."""
    p = CACHE / "tribal.json"
    geo.mapshaper("-i", unzip("https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_aiannh_500k.zip"), "-filter", "this.centroidX < -101.9 || this.centroidX > 170", "-simplify", "weighted", "interval=300", "keep-shapes", "-clean", "-o", "precision=0.001", "format=geojson", "force", p)
    F = json.load(open(p))["features"]; by = {}
    for f in F:
        n = f["properties"].get("NAMELSAD") or f["properties"]["NAME"]
        if not f["geometry"] or re.search(r"(TDSA|SDTSA|OTSA|Joint-Use)", n): continue
        n = re.sub(r" ANVSA$", " (Alaska Native village)", re.sub(r" and Off-Reservation Trust Land$|, .*Off-Reservation Trust Land$", "", n)); by.setdefault(n, []).append(shape(f["geometry"]).buffer(0))
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"n": n}, "geometry": mapping(unary_union(g))} for n, g in sorted(by.items())]}


def nrcs(path, **q):
    r = get(NRCS + path, params=q).json(); return r if isinstance(r, list) else []


def chunks(L, n=60): return [L[i:i + n] for i in range(0, len(L), n)]


def snow(st):
    try: L = {x["stationTriplet"]: x for x in nrcs("stations", stationTriplets=f"*:{st.upper()}:SNTL", activeOnly="true")}
    except RuntimeError: return None
    a, out = (TODAY - datetime.timedelta(6)).isoformat(), []; new = ""
    for c in chunks(list(L)):
        for x in nrcs("data", stationTriplets=",".join(c), elements="WTEQ", duration="DAILY", beginDate=a, endDate=TODAY.isoformat(), centralTendencyType="MEDIAN"):
            v = [z for z in (x["data"][0]["values"] if x["data"] else []) if z.get("value") is not None]; s = L[x["stationTriplet"]]
            if v: z = v[-1]; new = max(new, z["date"]); out.append([s["name"], round(s["latitude"], 3), round(s["longitude"], 3), round(s["elevation"]), z["value"], z.get("median")])
    both = [x for x in out if x[5]]
    return {"date": new, "pct": round(100 * sum(x[4] for x in both) / sum(x[5] for x in both)) if sum(x[5] or 0 for x in both) >= 5 else None, "with_median": len(both), "stations": out} if out else None


def lakes(st):
    try: L = {x["stationTriplet"]: x for x in nrcs("stations", stationTriplets=f"*:{st.upper()}:*", elements="RESC", activeOnly="true", returnReservoirMetadata="true")}
    except RuntimeError: return None
    a, out, first = (TODAY - datetime.timedelta(100)).isoformat(), [], TODAY.replace(day=1).isoformat()[:7]
    for c in chunks(list(L)):
        for x in nrcs("data", stationTriplets=",".join(c), elements="RESC", duration="MONTHLY", beginDate=a, endDate=TODAY.isoformat(), centralTendencyType="AVERAGE"):
            v = [z for z in (x["data"][0]["values"] if x["data"] else []) if z.get("value") is not None and f"{z['year']}-{z['month']:02d}" < first]; s = L[x["stationTriplet"]]; cap = (s.get("reservoirMetadata") or {}).get("capacity")
            if v and cap and 0 <= v[-1]["value"] <= 1.4 * cap: z = v[-1]; out.append([s["name"], round(s["latitude"], 3), round(s["longitude"], 3), f"{z['year']}-{z['month']:02d}", z["value"], cap, z.get("average")])
    if not out: return None
    m = max(x[3] for x in out); out = sorted([x for x in out if x[3] == m], key=lambda x: -x[5]); both = [x for x in out if x[6]]
    return {"month": m, "full": round(100 * sum(x[4] for x in out) / sum(x[5] for x in out)), "of_average": round(100 * sum(x[4] for x in both) / sum(x[6] for x in both)) if both else None, "lakes": out}


date, DJ, DM = drought(); TJ = tribal(); (D / "shared").mkdir(exist_ok=True); print("drought map", date, sorted(DM))
for f in TJ["features"]: f["geometry"] = mapping(west(shape(f["geometry"]).buffer(0)))
rnd = lambda c: [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 3), round(c[1], 3)]
for J in (DJ, TJ):
    for f in J["features"]: f["geometry"] = {"type": f["geometry"]["type"], "coordinates": rnd(f["geometry"]["coordinates"])}
dump(D / "shared/drought.json", {"date": date, **DJ}); dump(D / "shared/tribal.json", TJ)
FD = {k: flat(west(g)).buffer(0) for k, g in DM.items()}; TG = [(f["properties"]["n"], flat(shape(f["geometry"])).buffer(0)) for f in TJ["features"]]; TT = STRtree([g for _, g in TG]); keep = {}
from shapely.prepared import prep
FP = {k: prep(g) for k, g in FD.items()}
for d in sorted(D.glob("*/data")):
    st = d.parent.name
    if st == "west": continue
    dr, tr = {}, {}
    for p in sorted(d.glob("geo_*.json")):
        lv = p.stem[4:]; dr[lv], tr[lv] = {}, {}
        for f in json.load(open(p, encoding="utf-8"))["features"]:
            g = flat(shape(f["geometry"])).buffer(0); k = f["properties"]["k"]; own = [(g.area if FP[m].contains(g) else FD[m].intersection(g).area) / g.area if m in FP and FP[m].intersects(g) else 0 for m in range(5)]
            dr[lv][k] = [round(min(100, 100 * sum(own[m:])), 1) for m in range(5)]
            t = [(TG[i][0], round(TG[i][1].intersection(g).area / g.area, 3)) for i in TT.query(g)]; t = sorted([x for x in t if x[1] >= .002], key=lambda x: -x[1])[:25]
            if t: tr[lv][k] = t
    old = json.load(open(d / "env.json")) if (d / "env.json").exists() else {}
    e = {"drought": {"date": date, "places": dr}, "tribal": tr, "snow": snow(st) or None, "lakes": lakes(st) or old.get("lakes")}; dump(d / "env.json", e); keep[st] = e
    print(st, {lv: len(v) for lv, v in dr.items()}, "snow", e["snow"] and (e["snow"]["date"], e["snow"]["pct"], len(e["snow"]["stations"])), "lakes", e["lakes"] and (e["lakes"]["month"], len(e["lakes"]["lakes"]), e["lakes"]["full"], e["lakes"]["of_average"]), "tribal", {lv: len(v) for lv, v in tr.items()}, flush=True)
w = D / "west/data"
if w.exists():   # the same figures under the West's names, and each state's outline
    import region
    dr, tr = {"st": {}, "co": {}, "cd": {}, "city": {}}, {"st": {}, "co": {}, "cd": {}, "city": {}}
    names = {lv: {f["properties"]["k"] for f in json.load(open(w / f"geo_{lv}.json", encoding="utf-8"))["features"]} for lv in ("co", "cd", "city")}
    for st, e in keep.items():
        for lv in names:
            for src, dst in ((e["drought"]["places"], dr), (e["tribal"], tr)):
                for k, v in src[lv].items():
                    q = region.key(st, lv, k)
                    if q in names[lv]: dst[lv][q] = v
    for f in json.load(open(w / "geo_st.json", encoding="utf-8"))["features"]:
        g = flat(shape(f["geometry"])).buffer(0); own = [FD[m].intersection(g).area / g.area if m in FD else 0 for m in range(5)]; dr["st"][f["properties"]["k"]] = [round(min(100, 100 * sum(own[m:])), 1) for m in range(5)]
        tr["st"][f["properties"]["k"]] = sorted([x for x in ((n, round(t.intersection(g).area / g.area, 3)) for n, t in TG if t.intersects(g)) if x[1] >= .001], key=lambda x: -x[1])[:25]
    sn = [x for e in keep.values() if e["snow"] for x in e["snow"]["stations"]]; lk = [x for e in keep.values() if e["lakes"] for x in e["lakes"]["lakes"]]; b = [x for x in sn if x[5]]; a = [x for x in lk if x[6]]
    dump(w / "env.json", {"drought": {"date": date, "places": dr}, "tribal": tr, "snow": {"date": max(e["snow"]["date"] for e in keep.values() if e["snow"]), "pct": round(100 * sum(x[4] for x in b) / sum(x[5] for x in b)), "with_median": len(b), "stations": sn}, "lakes": {"month": max(x[3] for x in lk), "full": round(100 * sum(x[4] for x in lk) / sum(x[5] for x in lk)), "of_average": round(100 * sum(x[4] for x in a) / sum(x[6] for x in a)), "lakes": lk},
         "states": {STATES[s]["name"]: {"snow": e["snow"] and e["snow"]["pct"], "full": e["lakes"] and e["lakes"]["full"], "of_average": e["lakes"] and e["lakes"]["of_average"]} for s, e in keep.items()}})
