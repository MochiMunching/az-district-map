"""What's in each place: schools, road deaths, new homes, reported income, airports, stations and power plants.

The same national sources the Arizona map uses, read once for every state: python scripts/states/local.py

states/<state>/data/local.json     figures per place (joined to the statistics by the page), school districts, years
states/<state>/data/schools.json   every public school: name, position, students, teachers, level, charter, district
states/<state>/data/spots.json     airports, passenger rail stations, power plants and the newest year's fatal crashes
A source that can't be reached keeps the last good copy of its part."""
import csv, datetime, io, json, re, sys, zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from shapely import STRtree
from shapely.geometry import Point, shape
sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[1])]
from config import STATES
from region import key
from stats import plainname
from util import ROOT, S, cached, get, num
import energy as EN

YEAR = datetime.date.today().year; dump = lambda p, d: json.dump(d, open(p, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
CAT = [("students", "Public school students", "Schools", "students", 0), ("students_per_teacher", "Students per teacher", "Schools", "students", 1), ("charter_pct", "Students in charter schools", "Schools", "percent", 1),
       ("road_death_rate", "Road deaths a year per 100,000 people", "Road safety", "deaths", 1), ("permits_per_1000", "New homes permitted per 1,000 people", "Housing", "homes", 1), ("reported_income", "Average income on federal tax returns", "Economy", "dollars", 0)]
LEVEL = {1: "Elementary", 2: "Middle", 3: "High"}
NTAD = "https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/"


def part(name, f, *a):
    try: r = f(*a); print(f"  {name}: ok", flush=True); return r
    except Exception as e: print(f"  ! {name}: {type(e).__name__} {str(e)[:200]}", flush=True); return None


# ---------- sources ----------
def urban(path, fips):
    out, url = [], f"https://educationdata.urban.org/api/v1/{path}/?fips={int(fips)}"
    while url: j = get(url).json(); out += j.get("results", []); url = j.get("next")
    return out


def schools(fips):
    def newest(path, back, ok=lambda r: True):
        for y in range(YEAR - 1, YEAR - back, -1):
            try: r = urban(path.format(y=y), fips)
            except RuntimeError: r = None
            if r and ok(r): return y, r
        raise RuntimeError(path)
    sy, sc = newest("schools/ccd/directory/{y}", 6, lambda r: sum(bool(x.get("latitude")) for x in r) > .5 * len(r))   # a new year is posted before its map positions are
    dy, ds = newest("school-districts/ccd/directory/{y}", 6); fy, fin = part("school finance", newest, "school-districts/ccd/finance/{y}", 9) or (None, [])
    fin = {r["leaid"]: r for r in fin}; D = {}; out = []; pos = lambda v: v if v and v > 0 else None
    for r in ds:
        f = fin.get(r["leaid"], {}); sp, e = pos(f.get("exp_current_elsec_total")), pos(f.get("enrollment_fall_responsible")) or pos(f.get("enrollment_fall_school"))
        D[r["leaid"]] = [re.sub(r"\s*\(\d+\)\s*$", "", r["lea_name"]).strip(), pos(r.get("enrollment")), round(sp / e) if sp and e else None]
    ids = {}; names = []
    for r in sc:
        if r.get("school_status") not in (1, 3, 4, 5, 8) or not pos(r.get("enrollment")) or not r.get("latitude"): continue
        if r["leaid"] not in ids: ids[r["leaid"]] = len(names); names.append(D.get(r["leaid"]) or [r.get("lea_name") or "", None, None])
        out.append([r["school_name"], round(r["latitude"], 4), round(r["longitude"], 4), r["enrollment"], round(pos(r.get("teachers_fte")) or 0, 1), LEVEL.get(r.get("school_level"), "Other"), int(r.get("charter") == 1), ids[r["leaid"]], int(r.get("virtual") == 1)])
    return {"year": f"{sy}-{(sy + 1) % 100:02d}", "finance": fy, "districts": names, "schools": sorted(out, key=lambda x: -x[3])}


def crashes():
    """{year: {state: [[lat, lon, deaths, people on foot or bike]]}} for the newest five years."""
    out = {}; fips = {int(c["fips"]) for c in STATES.values()}
    for y in range(YEAR - 1, YEAR - 9, -1):
        r = None
        for u in ("", "_v2"):
            q = S.get(f"https://static.nhtsa.gov/nhtsa/downloads/FARS/{y}/National/FARS{y}NationalCSV{u}.zip", timeout=300)
            if q.status_code == 200: r = q; break
        if not r:
            if out: break
            continue
        z = zipfile.ZipFile(io.BytesIO(r.content)); n = next((n for n in z.namelist() if n.lower().endswith("accident.csv")), None)
        if not n: z = zipfile.ZipFile(io.BytesIO(z.read(next(n for n in z.namelist() if n.lower().endswith(".zip"))))); n = next(n for n in z.namelist() if n.lower().endswith("accident.csv"))
        d = out[y] = defaultdict(list)
        for w in csv.DictReader(io.StringIO(z.read(n).decode("latin-1"))):
            w = {re.sub(r"[^A-Z_0-9]", "", k.upper()): v for k, v in w.items() if k}; f = int(w["STATE"])
            if f not in fips: continue
            la, lo = float(w["LATITUDE"] or 0), float(w["LONGITUD"] or 0); ok = 17 < la < 72 and -180 <= lo < -101
            d[f].append([round(la, 4) if ok else None, round(lo, 4) if ok else None, int(w["FATALS"]), int(float(w.get("PEDS") or 0)), int(w["COUNTY"])])
        if len(out) == 5: break
    return out


def permits():
    """New homes by place and county for the newest full year."""
    for y in range(YEAR - 1, YEAR - 5, -1):
        try: P, C = (list(csv.reader(cached(u).read_bytes().decode("latin-1").splitlines())) for u in (f"https://www2.census.gov/econ/bps/Place/West%20Region/we{y}a.txt", f"https://www2.census.gov/econ/bps/County/co{y}a.txt"))
        except RuntimeError: continue
        head = lambda R: [f"{a} {b}".strip().lower() for a, b in zip(R[0], R[1] + [""] * len(R[0]))]; out = {}
        for k, R, name, code in (("city", P, "place name", "fips place"), ("co", C, "county name", "fips county")):
            h = head(R); i = next(j for j, x in enumerate(h) if "name" in x); s = next(j for j, x in enumerate(h) if "state" in x); c = next((j for j, x in enumerate(h) if "fips" in x and k[:2] in ("ci",) and "place" in x or k == "co" and "county" in x and j < i), None); print("   permit columns", k, h[:8], "...", i, s, c)
            for r in R[2:]:
                if len(r) < i + 13: continue
                try: u = [int(float(r[i + j])) for j in (2, 5, 8, 11)]
                except ValueError: continue
                o = out.setdefault((k, r[s].strip().zfill(2)), {}); q = (r[c].strip().zfill(3), r[i].strip()) if c is not None else ("", r[i].strip()); v = o.get(q, [0, 0]); o[q] = [v[0] + u[0], v[1] + sum(u[1:])]
        return y, out


def income():
    for yy in range(YEAR % 100 - 1, 19, -1):
        r = S.get(f"https://www.irs.gov/pub/irs-soi/{yy}incyallnoagi.csv", timeout=600)
        if r.status_code == 200 and r.text[:20].upper().startswith("STATEFIPS"):
            return 2000 + yy, {(x["STATEFIPS"].zfill(2), x["COUNTYFIPS"].zfill(3)): (float(x["N1"]), float(x["A00100"]) * 1000) for x in csv.DictReader(io.StringIO(r.text))}
    raise RuntimeError("no IRS county file")


def arcgis(layer, where, fields="*"):
    out, off = [], 0
    while True:
        j = get(NTAD + layer + "/FeatureServer/0/query", params={"where": where, "outFields": fields, "returnGeometry": "false", "f": "json", "resultOffset": off, "resultRecordCount": 2000}).json()
        if "error" in j: raise RuntimeError(j["error"])
        f = [x["attributes"] for x in j["features"]]; out += f; off += len(f)
        if not f or not j.get("exceededTransferLimit"): return out


def airports():
    import openpyxl
    enp = {}; y = None
    for cy in range(YEAR, YEAR - 4, -1):
        r = S.get(f"https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger/arp-cy{cy}-all-enplanements.xlsx", timeout=120)
        if r.status_code != 200: continue
        R = list(openpyxl.load_workbook(io.BytesIO(r.content), read_only=True).worksheets[0].iter_rows(values_only=True)); i = next(i for i, x in enumerate(R) if "Locid" in [str(c).strip() for c in x if c]); h = [re.sub(r"\s+", " ", str(c or "")).strip() for c in R[i]]; c = next(j for j, x in enumerate(h) if re.match(r"CY \d\d Enplanements", x)); l = h.index("Locid")
        enp = {str(x[l]).strip(): int(float(x[c] or 0)) for x in R[i + 1:] if x[l]}; y = cy; break
    out = defaultdict(list); L = ",".join(f"'{s.upper()}'" for s in STATES)
    for a in arcgis("NTAD_Aviation_Facilities", f"SITE_TYPE_CODE='A' AND STATE_CODE IN ({L})"):
        i = (a.get("ARPT_ID") or "").strip()
        if (a.get("ARPT_STATUS") or "O") != "O" or a.get("FACILITY_USE_CODE") != "PU" and i not in enp: continue
        out[a["STATE_CODE"].lower()].append([(a.get("ARPT_NAME") or "").title().replace(" Afb", " AFB").replace(" Aaf", " AAF"), round(a["LAT_DECIMAL"], 4), round(a["LONG_DECIMAL"], 4), i, enp.get(i) or 0])
    return y, {k: sorted(v, key=lambda x: -x[4]) for k, v in out.items()}


def stations():
    out = defaultdict(list); L = ",".join(f"'{s.upper()}'" for s in STATES)
    for a in arcgis("NTAD_Amtrak_Stations", f"State IN ({L})"):
        if a.get("StnType") != "BUS": out[a["State"].lower()].append([re.sub(r", [A-Z]{2}$", "", a["StationName"]), round(a["lat"], 4), round(a["lon"], 4), "Amtrak"])
    return out


def plants():
    y, z = EN.newest(EN.EIA860); P = {}; mw = defaultdict(lambda: defaultdict(float)); up = {s.upper() for s in STATES}
    for r in EN.sheet_rows(z, "2___Plant", None, "Plant Code"):
        if r.get("Plant Code") and r["State"] in up: P[int(r["Plant Code"])] = (r["State"].lower(), r["Plant Name"], EN.num(r["Latitude"]), EN.num(r["Longitude"]), r["Utility Name"])
    for r in EN.sheet_rows(z, "3_1_Generator", "Operable", "Plant Code"):
        if r.get("Plant Code") and int(r["Plant Code"]) in P and r.get("Status") in ("OP", "SB", "OS", "OA"): mw[int(r["Plant Code"])][EN.fuel_of(r["Energy Source 1"])] += EN.num(r["Nameplate Capacity (MW)"])
    out = defaultdict(list)
    for k, m in mw.items(): s, n, la, lo, op = P[k]; out[s].append([n, round(la, 4), round(lo, 4), max(m, key=m.get), round(sum(m.values()), 1), op]) if la else None
    return y, {k: sorted(v, key=lambda x: -x[4]) for k, v in out.items()}


# ---------- per state ----------
def one(st, SC, FA, BP, IR, AP, AM, PP):
    cfg = STATES[st]; d = ROOT / "states" / st / "data"; f = cfg["fips"]; stats = json.load(open(d / "stats.json")); pi = next(i for i, c in enumerate(stats["catalog"]) if c["id"] == "population"); full = json.load(open(d / "config.json")).get("full", {})
    old = json.load(open(d / "local.json")) if (d / "local.json").exists() else {}; spots = json.load(open(d / "spots.json")) if (d / "spots.json").exists() else {}
    V = {lv: {k: {} for k in L} for lv, L in stats["values"].items()}; pop = {lv: {k: v[pi] for k, v in L.items()} for lv, L in stats["values"].items()}; state = {}; per = {}; src = {}; extra = {lv: defaultdict(dict) for lv in V}
    G = {}
    for lv in V:
        F = json.load(open(d / f"geo_{lv}.json"))["features"]; G[lv] = ([x["properties"]["k"] for x in F], STRtree([shape(x["geometry"]).buffer(0) for x in F]))
    def at(la, lo):
        p = Point(lo, la)
        for lv, (ks, t) in G.items():
            for i in t.query(p, predicate="within"): yield lv, ks[int(i)]
    def keep(ids):   # the last good copy of a part that failed today
        for i in ids:
            if i not in old.get("ids", []): continue
            n = old["ids"].index(i); per[i], src[i] = old["period"][i], old["source"][i]; state[i] = old["state"].get(i)
            for lv in V:
                for k in V[lv]: V[lv][k][i] = (old["values"].get(lv, {}).get(k) or [None] * 99)[n]
    if SC:
        T = defaultdict(lambda: [0, 0.0, 0, 0, 0])   # students, teachers, their students, charter students, schools
        for s in SC["schools"]:
            for w in [("state", ""), *at(s[1], s[2])]:
                t = T[w]; t[0] += s[3]; t[3] += s[3] * s[6]; t[4] += 1
                if s[4]: t[1] += s[4]; t[2] += s[3]
        for (lv, k), t in T.items():
            o = state if lv == "state" else V[lv][k]; o.update(students=t[0], students_per_teacher=t[2] / t[1] if t[1] and t[2] > .8 * t[0] else None, charter_pct=100 * t[3] / t[0])
            if lv != "state": extra[lv][k]["schools"] = t[4]
        for i in ("students", "students_per_teacher", "charter_pct"): per[i] = f"{SC['year']} school year"; src[i] = "National Center for Education Statistics, Common Core of Data"
        dump(d / "schools.json", SC)
    else: keep(("students", "students_per_teacher", "charter_pct"))
    if FA:
        T = defaultdict(lambda: [0, 0, 0]); ys = sorted(FA); lost = n = 0
        for y in ys:
            for la, lo, k, ped, _ in FA[y].get(int(f), []):
                n += 1; lost += la is None
                for w in [("state", ""), *(at(la, lo) if la else ())]: t = T[w]; t[0] += 1; t[1] += k; t[2] += ped > 0
        for lv in V:
            for k in V[lv]:
                t = T.get((lv, k), [0, 0, 0]); extra[lv][k]["crashes"] = t
                if (pop[lv][k] or 0) >= 5000: V[lv][k]["road_death_rate"] = t[1] / len(ys) / pop[lv][k] * 1e5
        state["road_death_rate"] = T["state", ""][1] / len(ys) / stats["state"]["population"] * 1e5; per["road_death_rate"] = f"{ys[0]} to {ys[-1]}"; src["road_death_rate"] = "National Highway Traffic Safety Administration, FARS"; spots["crashes"] = {"year": ys[-1], "at": [x[:4] for x in FA[ys[-1]].get(int(f), []) if x[0]]}; extra["years"] = [ys[0], ys[-1]]
        print(f"   {st}: {n} fatal crashes, {lost} without a position", flush=True)
    else: keep(("road_death_rate",))
    if BP:
        y, B = BP; tot = 0; miss = []; names = {plainname(k): k for k in V["city"]}; back = {v: k for k, v in full.items()}; cn = {plainname(re.sub(r" (County|Borough|Census Area|Municipality|City and Borough)$", "", k)): k for k in V["co"]}
        for (_, n), u in B.get(("co", f), {}).items():
            k = cn.get(plainname(re.sub(r" (County|Borough|Census Area|Municipality|City and Borough)$", "", n))); tot += sum(u)
            if not k: k = next((v for a, v in cn.items() if plainname(n).startswith(a) or len(n) > 20 and a.startswith(plainname(n)[:20])), None)   # long names are cut short in this file
            if not k: miss.append(n); continue
            extra["co"][k]["homes"] = u; V["co"][k]["permits_per_1000"] = 1000 * sum(u) / pop["co"][k] if pop["co"][k] else None
        for (_, n), u in B.get(("city", f), {}).items():
            k = names.get(plainname(re.sub(r" (city|town|village|borough|municipality|city and borough)$", "", n, flags=re.I)))
            if k: extra["city"][k]["homes"] = u; V["city"][k]["permits_per_1000"] = 1000 * sum(u) / pop["city"][k] if (pop["city"][k] or 0) >= 1000 else None
        state["permits_per_1000"] = 1000 * tot / stats["state"]["population"]; per["permits_per_1000"] = str(y); src["permits_per_1000"] = "U.S. Census Bureau, Building Permits Survey"; print(f"   {st}: permits {tot}, counties not matched {miss[:5]}, cities {sum('homes' in e for e in extra['city'].values())}", flush=True)
    else: keep(("permits_per_1000",))
    if IR:
        y, R = IR; shp = {k: c for c, k in fips_names(f, V["co"]).items()}
        for k in V["co"]:
            r = R.get((f, shp.get(k, "")));
            if r and r[0]: V["co"][k]["reported_income"] = r[1] / r[0]
        r = R.get((f, "000")); state["reported_income"] = r[1] / r[0] if r else None; per["reported_income"] = f"Tax year {y}"; src["reported_income"] = "IRS Statistics of Income"
    else: keep(("reported_income",))
    for n, v in (("airports", AP), ("plants", PP)):
        if v: spots[n] = {"year": v[0], "at": v[1].get(st, [])}
    if AM is not None: spots["stations"] = {"at": AM.get(st, [])}
    dump(d / "spots.json", spots); ids = [c[0] for c in CAT if c[0] in per]; dec = {c[0]: c[4] for c in CAT}; r = lambda i, v: None if v is None else round(v, dec[i]) if dec[i] else round(v)
    dump(d / "local.json", {"ids": ids, "catalog": [{"id": i, "label": l, "topic": t, "unit": u, "dec": n, "period": per[i], "source": src[i]} for i, l, t, u, n in CAT if i in per], "period": per, "source": src, "state": {i: r(i, state.get(i)) for i in ids},
         "values": {lv: {k: [r(i, v.get(i)) for i in ids] for k, v in L.items()} for lv, L in V.items()}, "more": {k: dict(v) if isinstance(v, defaultdict) else v for k, v in (extra if FA and SC and BP else {**old.get("more", {}), **{k: v for k, v in extra.items() if v}}).items()}})


def fips_names(f, names):
    """{county code: this project's name for it}"""
    rows = csv.DictReader(io.StringIO(cached("https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/counties/totals/co-est2025-alldata.csv").read_bytes().decode("latin-1"))); have = {plainname(k): k for k in names}; out = {}
    for r in rows:
        if r["STATE"].zfill(2) == f and r["COUNTY"].zfill(3) != "000":
            n = r["CTYNAME"]; k = have.get(plainname(n)) or have.get(plainname(re.sub(r" (County|City and Borough|Borough|Census Area|Municipality)$", "", n)))
            if k: out[r["COUNTY"].zfill(3)] = k
    return out


def west():
    """The map of the whole West gets the finished state files, joined."""
    w = ROOT / "states/west/data"; W = json.load(open(w / "stats.json"))["values"]; ids = None; V = {lv: {} for lv in W}; more = {lv: {} for lv in W}; spots = {n: {"at": []} for n in ("airports", "stations", "plants")}; cat = {}
    L = {st: json.load(open(ROOT / f"states/{st}/data/local.json")) for st in STATES}; ids = [c[0] for c in CAT if all(c[0] in x["ids"] for x in L.values())]
    for st, x in L.items():
        ix = [x["ids"].index(i) for i in ids]; V["st"][STATES[st]["name"]] = [x["state"][i] for i in ids]
        for lv in ("cd", "co", "city"):
            for k, v in x["values"][lv].items():
                q = key(st, lv, k)
                if q in W[lv]: V[lv][q] = [v[i] for i in ix]; more[lv][q] = x["more"].get(lv, {}).get(k, {})
        s = json.load(open(ROOT / f"states/{st}/data/spots.json"))
        for n in spots: spots[n]["at"] += [p for p in s[n]["at"] if n != "plants" or p[4] >= 20]; spots[n]["year"] = s[n].get("year")
        cat.update({c["id"]: c for c in x["catalog"]}); more["years"] = x["more"].get("years")
    dump(w / "local.json", {"ids": ids, "catalog": [cat[i] for i in ids], "state": {}, "values": V, "more": more}); dump(w / "spots.json", spots)


if __name__ == "__main__":
    FA, BP, IR, AP, AM, PP = (part(n, f) for n, f in (("road deaths", crashes), ("building permits", permits), ("tax returns", income), ("airports", airports), ("stations", stations), ("power plants", plants)))
    with ThreadPoolExecutor(4) as ex: SC = dict(zip(STATES, ex.map(lambda s: part(f"schools {s}", schools, STATES[s]["fips"]), STATES)))
    for st in STATES: one(st, SC[st], FA, BP, IR, AP, AM, PP)
    west()
