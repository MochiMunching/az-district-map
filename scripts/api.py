"""Static JSON API for the Arizona District Map.

Reads the map's own data files (out/data/*.json) and writes plain, documented JSON endpoints to out/api/v1/.
GitHub Pages serves them as files (with CORS open to any site), so anyone can fetch them from code:

    https://mochimunching.github.io/az-district-map/api/v1/index.json

Run after build.py, county.py, elections.py and econ.py:  python3 scripts/api.py
"""
import json, re, shutil, datetime, unicodedata
from pathlib import Path
import api_stats

DATA = Path(__file__).resolve().parent.parent / "data"
if not DATA.exists(): DATA = Path("/home/claude/build/out/data")          # build-machine layout
OUT = DATA.parent / "api" / "v1"
BASE = "https://mochimunching.github.io/az-district-map/api/v1"

load = lambda n: json.loads((DATA / f"{n}.json").read_text())
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
ld, cd, co, cities, tribal = load("ld"), load("cd"), load("co"), load("cities"), load("tribal")
el, econ, meta = load("elections"), load("econ"), load("meta")
hear = load("hearings") if (DATA / "hearings.json").exists() else {"hearings": [], "by_ld": {}}
cinfo = load("city_info")["cities"] if (DATA / "city_info.json").exists() else {}
popest = load("population") if (DATA / "population.json").exists() else {}
council = load("council_meetings")["cities"] if (DATA / "council_meetings.json").exists() else {}
lgov = load("localgov") if (DATA / "localgov.json").exists() else {"cities": {}, "counties": {}}
TODAY = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=7)).date().isoformat()   # Arizona time
RACES = el["meta"]["races"]
CO_SLUG = {f["properties"]["name"]: slug(f["properties"]["name"]) for f in co["features"]}
LEVEL = {"ld": ("legislative", "Legislative District"), "cd": ("congressional", "Congressional District"), "co": ("counties", "County")}

def write(path, obj):
    p = OUT / path; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))

def ref(lv, key):
    """A small pointer to another record, with its API URL."""
    if lv == "co": return {"county": key, "url": f"{BASE}/counties/{CO_SLUG[key]}.json"}
    return {"district": key, "url": f"{BASE}/{LEVEL[lv][0]}/{key}.json"}

def elections(rec):
    out = {}
    for r in RACES:
        v = rec.get(r["k"])
        if not v: continue
        d, rp, tot = v
        out[r["k"]] = {"race": r["label"], "total_votes": tot,
                       "democrat": {"name": r["d"], "votes": d, "pct": round(100 * d / tot, 2)},
                       "republican": {"name": r["r"], "votes": rp, "pct": round(100 * rp / tot, 2)},
                       "other_votes": tot - d - rp}
    if rec.get("own26"):
        tot = rec["own26"][-1]["total"]
        out["own_race_2026"] = {"total_votes": tot, "candidates": [{"name": c["n"], "party": c["p"] or None, "votes": c["v"], "pct": round(100 * c["v"] / tot, 2)} for c in rec["own26"][:-1]]}
    if rec.get("house26"):
        tot = rec["house26"][-1]["total"]
        out["state_house_2026"] = {"total_votes": tot, "seats": 2, "candidates": [{"name": c["n"], "party": c["p"] or None, "votes": c["v"], "pct": round(100 * c["v"] / tot, 2), "won": bool(c.get("won"))} for c in rec["house26"][:-1]]}
    return out

def econ_for(counties, city_rows, facilities):
    lists = lambda C: {k: {"label": C[k]["label"], "source": C[k]["src"], "source_url": C[k]["url"],
                           "rows": [{"rank": r["r"], "name": r["n"], "value": r["v"], "pct": r["p"]} for r in C[k]["rows"]]}
                       for k in ("tax", "emp") if C.get(k)}
    rename = lambda d: {("top_property_taxpayers" if k == "tax" else "top_employers"): v for k, v in d.items()}
    return {"facilities": [{"name": f["n"], "operator": f["o"], "kind": f["k"], "lat": f["lat"], "lon": f["lon"], "note": f["fact"]} for f in facilities],
            "counties": {c: rename(lists(econ["counties"][c])) for c in counties if econ["counties"].get(c) and lists(econ["counties"][c])},
            "cities": {c: rename(lists(econ["cities"][c])) for c in city_rows if econ["cities"].get(c)}}

# which county each facility sits in (from the county records' own geometry is overkill: use LD/CD + county shares)
def fac_in(lv, key):
    if lv == "co":
        names = {c for c in [key]}
        return [f for f in econ["facilities"] if f.get("county") in names]
    return [f for f in econ["facilities"] if f[lv] == key]

# tag facilities with their county using a point-in-polygon test on the county shapes
def inside(x, y, ring):
    c = False; j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: c = not c
        j = i
    return c
for f in econ["facilities"]:
    for c in co["features"]:
        g = c["geometry"]; polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        if any(inside(f["lon"], f["lat"], p[0]) for p in polys): f["county"] = c["properties"]["name"]

def hearing(h, d=None):
    return {"date": h["date"], "time": h["time"], "committee": h["committee"], "chamber": {"S": "Senate", "H": "House", "J": "Joint"}.get(h.get("chamber")),
            "room": h["room"], "cancelled": h["cancelled"], "revised": h["revised"], "agenda_url": h["agenda_url"], "livestream_url": h.get("livestream"),
            "bills": h.get("bills", []), "members": [m for m in h["members"] if d is None or m["district"] == d],
            **({} if d is not None else {"legislative_districts": h.get("districts", [])})}

def local_gov(counties, city_names):
    return {"counties": [{"county": c, "body": "Board of Supervisors", "website": (lgov["counties"].get(c) or {}).get("website")} for c in counties],
            "cities": [{"name": c, "website": (lgov["cities"].get(c) or {}).get("website")} for c in city_names]}

DEMO = ["latino", "white", "black", "asian", "native"]
CVAP = ["cvap_latino", "cvap_white", "cvap_black", "cvap_asian", "cvap_native"]

def stats_url(rec):
    return f"{BASE}/statistics/{rec['level']}/{rec.get('slug', rec.get('district'))}.json"

def district_record(lv, f):
    p = f["properties"]; i = json.loads(p["info"]); d = p["district"]
    olv = "cd" if lv == "ld" else "ld"
    rec = {"id": f"{lv}-{d}", "level": LEVEL[lv][0], "district": d, "name": f"{LEVEL[lv][1]} {d}",
           "population_2020": p["pop"], "ideal_population": p["pop"] - p["dev"], "deviation": p["dev"], "deviation_pct": p["dev_p"],
           "voting_age_population": p["vap"], "citizen_voting_age_population": p["cvap"],
           "area_sq_mi": p["sqmi"], "people_per_sq_mi": round(p["pop"] / p["sqmi"], 1),
           "demographics_pct": {k: p[k] for k in DEMO}, "cvap_demographics_pct": {k.replace("cvap_", ""): p[k] for k in CVAP},
           "irc_competitiveness": {"dem_pct": p["comp_d"], "rep_pct": p["comp_r"],
                                   "races_dem_pct": {"president_2020": p["pres20"], "senate_2020": p["sen20"], "governor_2018": p["gov18"], "senate_2018": p["sen18"], "president_2016": p["pres16"]}},
           "label_point": {"lat": p["lbl"][0], "lon": p["lbl"][1]}}
    if lv == "ld":
        rec["legislators"] = [{"name": m["name"], "chamber": "Senate" if m["chamber"] == "S" else "House", "party": m["party"], "leadership_title": m["leadership_title"],
                               "email": m["email"], "phone": m["phone"], "profile_url": m["profile_url"], "committees": m["committees"]} for m in i["members"]]
        rec["members_elect_2027"] = [{"name": m["name"], "chamber": "Senate" if m["chamber"] == "S" else "House", "party": m["party"], "status": m["status"]} for m in i["elect"]]
    rec["counties"] = [{**ref("co", c["name"]), "share_of_district_area": c["share"]} for c in i["counties"]]
    rec["cities"] = [{"name": c["name"], "population": c["pop"], "share_of_city_area_in_district": c["share"]} for c in i["cities"]]
    rec["tribal_lands"] = [{"name": t["name"], "area_sq_mi": t["sqmi"]} for t in i["tribal"]]
    rec["overlapping_" + LEVEL[olv][0] + "_districts"] = [{**ref(olv, o["district"]), "share_of_area": o["share"]} for o in i["overlap"]]
    rec["elections"] = elections(el[lv].get(str(d), {}))
    rec["economy"] = econ_for([c["name"] for c in i["counties"]], [c["name"] for c in i["cities"]], fac_in(lv, d))
    if lv == "ld":
        rec["capitol_hearings"] = [hearing(hear["hearings"][k], d) for k in hear["by_ld"].get(str(d), []) if hear["hearings"][k]["date"] >= TODAY]
    rec["local_government"] = local_gov([c["name"] for c in i["counties"]], [c["name"] for c in i["cities"]])
    rec["statistics_url"] = stats_url(rec)
    return rec, i

def county_est(n):
    e = (popest.get("counties") or {}).get(n)
    if not e or not e.get("pop"): return None
    out = {"population": e["pop"], "as_of": popest.get("counties_as_of") or popest.get("cities_as_of"), "growth_since_2020_pct": e.get("growth_pct")}
    if e.get("latino") is not None:
        out["demographics_pct"] = {k: e[k] for k in ("latino", "white", "black", "asian", "native")}; out["demographics_note"] = popest.get("race_note")
    return out

def county_record(f):
    p = f["properties"]; i = json.loads(p["info"]); n = p["name"]
    rec = {"id": "co-" + CO_SLUG[n], "level": "counties", "county": n, "name": f"{n} County", "slug": CO_SLUG[n], "county_seat": i["seat"],
           "population_2020": p["pop"], "area_sq_mi": p["sqmi"], "people_per_sq_mi": round(p["pop"] / p["sqmi"], 1),
           "population_estimate": county_est(n),
           "label_point": {"lat": p["lbl"][0], "lon": p["lbl"][1]},
           "legislative_districts": [{**ref("ld", o["district"]), "share_of_district_inside_county": o["share"]} for o in i["ld"]],
           "congressional_districts": [{**ref("cd", o["district"]), "share_of_district_inside_county": o["share"]} for o in i["cd"]],
           "cities": [{"name": c["name"], "population": c["pop"], "share_of_city_area_in_county": c["share"]} for c in sorted(i["cities"], key=lambda c: -c["pop"])],
           "tribal_lands": [{"name": t["name"], "area_sq_mi": t["sqmi"]} for t in i["tribal"]],
           "elections": elections(el["co"].get(n, {})),
           "local_government": local_gov([n], [c["name"] for c in sorted(i["cities"], key=lambda c: -c["pop"])]),
           "economy": econ_for([n], [c["name"] for c in i["cities"]], fac_in("co", n))}
    rec["statistics_url"] = stats_url(rec)
    return rec

for p in (OUT.iterdir() if OUT.exists() else ()):   # states/ is written by scripts/states/region.py, so it stays
    if p.name != "states": shutil.rmtree(p) if p.is_dir() else p.unlink()
summary = lambda r, extra: {k: r[k] for k in ("id", "name", "population_2020", "area_sq_mi")} | extra | {"url": f"{BASE}/{r['level']}/{r.get('slug', r.get('district'))}.json"}
gov = lambda r: ({"governor_2026": {"democrat_pct": r["elections"]["gov26"]["democrat"]["pct"], "republican_pct": r["elections"]["gov26"]["republican"]["pct"]}} if "gov26" in r["elections"] else {})

legislators = []; city_index = {}
for lv, fc in (("ld", ld), ("cd", cd)):
    rows = []
    for f in sorted(fc["features"], key=lambda f: f["properties"]["district"]):
        rec, i = district_record(lv, f)
        write(f"{LEVEL[lv][0]}/{rec['district']}.json", rec)
        rows.append(summary(rec, {"district": rec["district"]} | gov(rec) | ({"legislators": [m["name"] for m in rec["legislators"]]} if lv == "ld" else {})))
        if lv == "ld":
            legislators += [{**m, "district": rec["district"], "district_url": f"{BASE}/legislative/{rec['district']}.json"} for m in rec["legislators"]]
        for c in i["cities"]:
            city_index.setdefault(c["name"], {"name": c["name"], "population": c["pop"], "legislative": [], "congressional": [], "counties": []})[LEVEL[lv][0]].append({"district": rec["district"], "share_of_city_area": c["share"]})
    write(f"{LEVEL[lv][0]}/index.json", {"level": LEVEL[lv][0], "count": len(rows), "districts": rows})

rows = []
for f in sorted(co["features"], key=lambda f: f["properties"]["name"]):
    rec = county_record(f)
    write(f"counties/{rec['slug']}.json", rec)
    rows.append(summary(rec, {"county": rec["county"], "slug": rec["slug"], "county_seat": rec["county_seat"]} | gov(rec)))
    for c in json.loads(f["properties"]["info"])["cities"]:
        city_index.setdefault(c["name"], {"name": c["name"], "population": c["pop"], "legislative": [], "congressional": [], "counties": []})["counties"].append({"county": rec["county"], "share_of_city_area": c["share"]})
write("counties/index.json", {"level": "counties", "count": len(rows), "counties": rows})

write("legislators.json", {"session": meta["legislators"]["session"], "retrieved": meta["legislators"]["retrieved"], "count": len(legislators),
                           "legislators": sorted(legislators, key=lambda m: (m["district"], m["chamber"] != "Senate", m["name"]))})
for c in city_index.values():
    n, ci, cm = c["name"], cinfo.get(c["name"], {}), council.get(c["name"])
    c["area_sq_mi"] = ci.get("sqmi")
    c["statistics_url"] = f"{BASE}/statistics/cities/{slug(n)}.json"
    e = (popest.get("cities") or {}).get(n)
    c["population_estimate"] = {"population": e["pop"], "as_of": popest.get("cities_as_of"), "population_2020_base": e["base2020"], "growth_since_2020_pct": e["growth_pct"]} if e else None
    c["website"] = (lgov["cities"].get(n) or {}).get("website")
    c["meetings_calendar"] = (cm or {}).get("calendar") or ci.get("calendar")
    c["upcoming_meetings"] = [m for m in (cm or {}).get("meetings", []) if m["date"] >= TODAY] if cm else None
write("cities.json", {"count": len(city_index), "note": "Shares are of each city's area, by district and county. "
                      "upcoming_meetings is filled for cities whose meetings are on Legistar, otherwise null.",
                      "cities": sorted(city_index.values(), key=lambda c: -c["population"])})
write("elections.json", {"source": el["meta"]["source"], "source_url": el["meta"]["url"],
                         "races": [{"key": r["k"], "race": r["label"], "democrat": r["d"], "republican": r["r"]} for r in RACES],
                         "statewide": {k: {"race": v["label"], "democrat_votes": v["d"], "republican_votes": v["r"], "other_votes": v["o"]} for k, v in el["meta"]["statewide"].items()},
                         "by_legislative_district": {d: elections(v) for d, v in sorted(el["ld"].items(), key=lambda x: int(x[0]))},
                         "by_congressional_district": {d: elections(v) for d, v in sorted(el["cd"].items(), key=lambda x: int(x[0]))},
                         "by_county": {c: elections(v) for c, v in sorted(el["co"].items())}})
write("hearings.json", {"source": hear.get("source"), "checked": hear.get("checked"), "note": hear.get("note"),
                        "upcoming": [hearing(h) for h in hear["hearings"] if h["date"] >= TODAY],
                        "past_two_weeks": [hearing(h) for h in hear["hearings"] if h["date"] < TODAY]})
if (DATA / "city_trends.json").exists():
    tr = load("city_trends")
    write("city_trends.json", {"updated": tr.get("updated"), "sources": tr.get("sources"),
                               "note": "Each series is a list of [period, value], oldest first. Periods are years (population, income) or YYYY-MM (jobs, unemployment).",
                               "cities": tr.get("cities", {})})
if (DATA / "city_economy.json").exists():
    ce = load("city_economy")
    write("city_economy.json", {"year": ce.get("year"), "source": ce.get("source"), "note": ce.get("note") + " lq = location quotient: the sector's share of the city's jobs divided by its share statewide.",
                                "state_jobs": ce.get("state_jobs"), "state_share_pct": ce.get("state_share"), "sectors": ce.get("sectors"), "cities": ce.get("cities")})
if (DATA / "housing.json").exists():
    hz = load("housing")
    write("housing.json", {**hz, "note": "home_value and rent: Zillow typical values, [YYYY-MM, dollars] monthly. permits: [year, single-family units, units in 2+ unit buildings]. "
                           "acs: Census 5-year estimates (rent and value in dollars; burden = % of renters paying 30%+ of income; owner = % owner-occupied; rent_share = median rent x 12 / median household income). "
                           "ld and cd are keyed by district number."})
if (DATA / "county_economy.json").exists():
    ce2 = load("county_economy")
    write("county_economy.json", {**ce2, "note": "By county and statewide. qcew: BLS jobs at employers located in the area (third month of the quarter), establishments, average weekly wage, "
                                  "*_chg = % change from the same quarter a year earlier, industries = private NAICS sectors. unemployment: [YYYY-MM, rate %] monthly. "
                                  "labor_force: [YYYY-MM, people]. business_applications: [year, applications for an employer ID number]."})
if (DATA / "water.json").exists():
    wt = load("water")
    write("water.json", {k: v for k, v in wt.items() if k != "outlines"} | {"note": "overlaps: share of each district, county and city (by area) inside each groundwater Active Management Area (AMA) or Irrigation Non-Expansion Area (INA). "
                         "lakes: elevation in feet, monthly last reading. drought: % of each county in each U.S. Drought Monitor category (categorical, not cumulative)."})
    write("geo/groundwater_areas.json", wt.get("outlines") or {})
if (DATA / "safety_health.json").exists():
    sh = load("safety_health")
    write("safety_health.json", {**sh, "note": "crashes: NHTSA FARS fatal crashes placed by location (ld and cd by district number, co and cities by name); deaths, crashes, "
                                 "ped_crashes (a pedestrian, cyclist or other non-occupant involved), night (6 p.m.-6 a.m.), by_year; points = [lat, lon, deaths, pedestrian 0/1] for points_year. "
                                 "health: CDC PLACES crude prevalence (% of adults) by measure id; districts are population-weighted averages of census tracts."})
if (DATA / "schools.json").exists():
    sc = load("schools")
    write("schools.json", {**sc, "note": "schools: NCES directory (id = Arizona entity id, nces = NCES school id, lea = NCES district id, enr = enrollment, lvl = level, ch = charter, v = online, lo/hi = grades offered, g = A-F letter grade). "
                           "districts: keyed by NCES district id (ratio = students per teacher; per_pupil = current spending per student in the finance year; grades = students in schools with each letter grade). "
                           "places: indexes into schools for the schools located in each district, county and city. boundaries: [district id, U/E/S, share of the place's area] for the school districts covering each place."})
if (DATA / "energy.json").exists():
    en = load("energy")
    write("energy.json", {**en, "note": "utilities: keyed by EIA utility number (kind = private/public/coop; cust, mwh = customers and megawatt-hours sold in Arizona by sector res/com/ind/tot; price = cents per kWh; "
                          "mix = megawatt-hours from plants it owns, by fuel, scaled by its ownership share; self = owned generation / sales; plants = [EIA plant code, ownership share]). "
                          "overlaps: [utility number, share of the place's area] from detailed service-area outlines; also_<level>: utilities with only county-level outlines or listed by EIA for the place's counties. "
                          "plants: EIA plants (mw = nameplate capacity, gen = megawatt-hours by fuel); plants_in: plant codes located in each place. household: DOE LEAD average yearly spending per household "
                          "(dollars) and energy burden (% of income). facilities: EPA GHGRP facilities (t = tons CO2e)."})
if (DATA / "utility_territories.json").exists():
    write("geo/utility_territories.json", load("utility_territories"))
if (DATA / "water_use.json").exists():
    write("water_use.json", {**load("water_use"), "note": "acre-feet a year. ama: ADWR reported demand by sector and supply by source for each Active Management Area (newest year, plus trend = [year, total demand, groundwater]). "
                             "places: USGS irrigation consumptive use (irr) by year and EIA power plant cooling water consumed (power_cu) and withdrawn (power_wd), by district, county and city."})
if (DATA / "news.json").exists():
    nw = load("news")
    write("news.json", {"checked": nw.get("checked"), "days": nw.get("days"), "note": nw.get("note"), "sources": nw.get("sources"),
                        "legislative": nw.get("ld", {}), "congressional": nw.get("cd", {}), "counties": nw.get("co", {})})
write("local_government.json", {"note": lgov.get("note"), "source": lgov.get("source"),
                                "counties": [{"county": k, **v} for k, v in sorted(lgov["counties"].items())],
                                "cities": [{"name": k, **v} for k, v in sorted(lgov["cities"].items())]})
write("economy.json", {"note": "Arizona keeps each company's tax payments confidential, so taxpayer lists rank assessed property value. Each list links to its source report.",
                       **econ_for(sorted(econ["counties"]), sorted(econ["cities"]), econ["facilities"])})

# bills and floor votes per legislator (57th Legislature, Open States)
if (DATA / "bills.json").exists():
    BV = load("bills"); BST = ["introduced", "passed_one_chamber", "passed_both_chambers", "became_law", "vetoed"]
    VOTE = {"Y": "yes", "N": "no", "A": "absent", "E": "excused", "V": "not_voting"}
    sess = lambda si: BV["sessions"][si][0]
    bill = lambda b: {"bill": b[0], "session": sess(b[1]), "title": b[2], "status": BST[b[3]], "url": b[4], "last_action": b[8], "last_action_date": b[7]}
    rows = []
    for k, st in BV["stats"].items():
        k = int(k); pp = BV["people"][k]; sl = slug(unicodedata.normalize("NFKD", pp["n"]).encode("ascii", "ignore").decode())
        ch = pp["ch"]; j = BV["rosters"].get(ch, []).index(k) if k in BV["rosters"].get(ch, []) else -1
        vs = [{"bill": BV["bills"][v[0]][0], "date": v[1], "motion": v[3], "vote": VOTE[v[8][j]], "result": "passed" if v[4] else "failed",
               "yes": v[5], "no": v[6], "key_vote": bool(v[9])} for v in BV["votes"] if j >= 0 and v[2] == ch and v[8][j] != "."]
        rec = {"name": pp["n"], "party": pp["p"], "chamber": "Senate" if ch == "S" else "House", "district": pp["d"], "openstates_id": pp["id"],
               "azleg_member_ids": pp["az"], "legislature": BV["legislature"], "stats": st,
               "sponsored": [bill(b) for b in BV["bills"] if k in b[5]], "cosponsored": [bill(b) for b in BV["bills"] if k in b[6]], "floor_votes": vs}
        write(f"bills/{sl}.json", rec)
        rows.append({"name": pp["n"], "party": pp["p"], "chamber": rec["chamber"], "district": pp["d"], "stats": st, "url": f"{BASE}/bills/{sl}.json"})
    write("bills/index.json", {"legislature": BV["legislature"], "updated": BV["updated"], "source": BV["source"], "sessions": BV["sessions"],
                               "note": "Floor votes only. with_party / crossed count party-line votes, where most Democrats and most Republicans voted opposite ways.",
                               "count": len(rows), "legislators": sorted(rows, key=lambda r: r["name"])})

# transportation: airports, transit, rail and Amtrak (geometry stays in data/transport.json and data/traffic.json)
if (DATA / "transport.json").exists():
    TR = load("transport")
    write("transportation.json", {"updated": TR.get("updated"), "sources": TR.get("sources"), "faa_years": TR.get("faa"),
        "note": "Airport passengers are FAA enplanements (people boarding). Route and line shapes, and highway traffic volumes by segment, are in "
                "https://mochimunching.github.io/az-district-map/data/transport.json and data/traffic.json.",
        "airports": TR.get("airports", []),
        "transit_agencies": list((TR.get("transit") or {}).get("agencies", {}).values()),
        "transit_routes": [{k: r[k] for k in ("a", "s", "l", "m", "mi")} | {"agency_ntd_id": r["a"]} for r in (TR.get("transit") or {}).get("routes", [])],
        "rail_stations": (TR.get("transit") or {}).get("stations", []),
        "railroads": [{k: l[k] for k in ("o", "on", "net", "sub", "amtrak", "tourist", "mi", "tracks")} for l in (TR.get("rail") or {}).get("lines", [])],
        "amtrak_stations": (TR.get("rail") or {}).get("amtrak", [])})

# broadband coverage by district, county and city (hexagon shapes stay in data/broadband.json)
if (DATA / "broadband.json").exists():
    BB = load("broadband")
    row = lambda v: {"served": v[0], "underserved": v[1], "unserved": v[2], "total": sum(v), "percent_served": round(100 * v[0] / sum(v), 2) if sum(v) else None}
    write("broadband.json", {"as_of": BB.get("as_of"), "classes": BB.get("classes"), "sources": BB.get("sources"),
        "note": "Counts of broadband serviceable locations (homes and businesses) by the fastest reliable service offered, added up from the state map's small hexagons.",
        "legislative": {k: row(v) for k, v in sorted(BB["areas"]["ld"].items(), key=lambda kv: int(kv[0]))},
        "congressional": {k: row(v) for k, v in sorted(BB["areas"]["cd"].items(), key=lambda kv: int(kv[0]))},
        "counties": {k: row(v) for k, v in sorted(BB["areas"]["co"].items())}, "cities": {k: row(v) for k, v in sorted(BB["areas"]["city"].items())},
        "technology": {"note": "Locations by the technology offered there (FCC); one location can count under several.", "fields": BB.get("tech_fields"), "legislative": BB["tech"].get("ld"), "congressional": BB["tech"].get("cd"),
                       "counties": BB["tech"].get("co"), "cities": BB["tech"].get("city")} if BB.get("tech") else None,
        "state_map_totals": BB.get("state_summaries"), "bead_project_areas": [b["id"] for b in BB.get("bead", [])]})

# heat: deaths and ER visits by county, FEMA heat-wave risk by district, cooling centers
if (DATA / "heat.json").exists():
    HT = load("heat")
    write("heat.json", {"updated": HT.get("updated"), "sources": HT.get("sources"), "fema_version": HT.get("fema_version"),
        "deaths_by_year": HT.get("deaths", {}).get("by_year"), "deaths_by_county": {k: HT.get("deaths", {}).get(k) for k in ("related_by_county", "caused_by_county", "residence")},
        "er_by_year": HT.get("er", {}).get("by_year"), "er_by_county": {k: HT.get("er", {}).get(k) for k in ("ed", "ed_rate", "ip", "ip_rate")},
        "note": "Deaths: [heat-caused, heat-related] by year. County tables list values by year (null = suppressed 1-5). fema: heat waves per year and risk score (0-100), population-weighted by census tract.",
        "fema": HT.get("fema"), "communities": [{k: v for k, v in c.items() if k != "g"} for c in HT.get("communities", [])], "cooling_sites": HT.get("cooling", [])})

# commuting: means of transportation and travel time to work (ACS)
if (DATA / "commute.json").exists():
    CM = load("commute"); mids = [2.5, 7, 12, 17, 22, 27, 32, 37, 42, 52, 75, 105]
    def cm(r):
        m, t = r["m"], r["t"]; W = m.get("total") or 1; T = t[0] or 1
        return {"workers": m.get("total"), "counts": m, "travel_time_bands": dict(zip(["commuters"] + [f"{a}-{b or 'up'}" for a, b in CM["bands"]], t)),
                "pct_drove_alone": round(100 * m.get("alone", 0) / W, 1), "pct_transit": round(100 * m.get("transit", 0) / W, 1),
                "pct_work_from_home": round(100 * m.get("home", 0) / W, 1), "avg_minutes_estimated": round(sum(v * mids[i] for i, v in enumerate(t[1:])) / T, 1)}
    write("commute.json", {"vintage": CM.get("vintage"), "source": CM.get("source"), "note": "Districts and cities are added up from census tracts by tract centre.",
                           "arizona": cm(CM["state"]["Arizona"]), "counties": {k: cm(v) for k, v in sorted(CM["co"].items())},
                           "legislative": {k: cm(v) for k, v in sorted(CM["ld"].items(), key=lambda kv: int(kv[0]))},
                           "congressional": {k: cm(v) for k, v in sorted(CM["cd"].items(), key=lambda kv: int(kv[0]))},
                           "cities": {k: cm(v) for k, v in sorted(CM["city"].items())}})

# taxes: IRS individual income tax statistics and ADOR sales tax rates
if (DATA / "taxes.json").exists():
    TX = load("taxes")
    def tx(r):
        n = r.get("N1") or 0
        if not n: return None
        if r.get("cov") is not None and r["cov"] < .5: return {"not_published": True, "share_of_residents_covered": r["cov"]}
        k = lambda v: round(1000 * v)
        o = {"returns": round(n), "avg_agi": k(r["A00100"] / n), "avg_federal_income_tax": k(r["A06500"] / n),
             "avg_federal_income_tax_rate_pct": round(100 * r["A06500"] / r["A00100"], 2) if r["A00100"] > 0 else None,
             "pct_eitc": round(100 * r["N59660"] / n, 1), "pct_child_dependent_credit": round(100 * r["N07225"] / n, 1), "pct_itemize": round(100 * r["N04470"] / n, 1),
             "returns_by_agi": dict(zip(["under_25k", "25k_50k", "50k_75k", "75k_100k", "100k_200k", "200k_plus"], [round(x) for x in r["b"]])),
             "irs_fields": {kk: v for kk, v in r.items() if kk not in ("b", "cov")}}
        if r.get("cov") is not None: o["share_of_residents_covered"] = r["cov"]
        return o
    def sales(name, c):
        S_ = TX["sales"]; co = S_["co"].get(c.get("county"), {}); base = co.get("retail", S_["state_rate"]); r = c["rates"]
        return {"county": c.get("county"), "city_rates": r, "combined_retail": round(base + r.get("retail", 0), 3)}
    write("taxes.json", {"tax_year": TX.get("year"), "zip_tax_year": TX.get("zip_year"), "source": TX.get("source"),
        "note": "IRS figures: counties from the IRS county file; districts and cities built from the ZIP code file, each ZIP split by 2020 Census block population. share_of_residents_covered < 1 means the IRS doesn't publish some ZIP codes there. irs_fields keeps the IRS field names: N = number of returns, A = amount in thousands of dollars. Where less than half of an area's residents are covered, figures are left out (not_published).",
        "arizona": tx(TX["state"]), "counties": {k: tx(v) for k, v in sorted(TX["co"].items())},
        "legislative": {k: tx(v) for k, v in sorted(TX["ld"].items(), key=lambda kv: int(kv[0]))},
        "congressional": {k: tx(v) for k, v in sorted(TX["cd"].items(), key=lambda kv: int(kv[0]))},
        "cities": {k: tx(v) for k, v in sorted(TX["city"].items())},
        "trend": TX.get("trend") and {"years": TX["trend"]["years"], "fields": "[returns, AGI $ thousands, income tax after credits $ thousands, EITC returns] per year",
                  "arizona": TX["trend"]["state"], "counties": TX["trend"]["co"], "legislative": TX["trend"].get("ld"), "congressional": TX["trend"].get("cd"),
                  "cities": {k: v for k, v in (TX["trend"].get("city") or {}).items() if (TX["city"].get(k) or {}).get("cov", 1) >= .5}},
        "property_tax": TX.get("property") and {"note": "abstract: ADOR State and County Abstract of the Assessment Roll (lpv = limited property values; net = net assessed value; res = owner-occupied class 03; rent = class 04). avg: county average [primary, secondary, total] per $100. maricopa: Maricopa County adopted rates by jurisdiction (p = primary, s = secondary per $100).",
                         "abstract": TX["property"].get("abstract"), "maricopa": TX["property"].get("maricopa")},
        "cpi": TX.get("cpi"),
        "sales_tax_collections": TX.get("collections") and {"note": "City retail (business code 017) sales tax collected, ADOR figures compiled by NAU AHRRC. Per city and fiscal year: [collected $, months reported, estimated taxable sales $, rate %]. restaurant/hotel: totals for full_fy.", **TX["collections"]},
        "sales_tax": {"as_of": (TX.get("sales") or {}).get("as_of"), "state_rate": (TX.get("sales") or {}).get("state_rate"),
                      "counties": (TX.get("sales") or {}).get("co"), "cities": {k: sales(k, v) for k, v in sorted(((TX.get("sales") or {}).get("city") or {}).items())}}})

# bus stops (BTS National Transit Map): [lat, lon, name, agency index]
if (DATA / "schedules.json").exists():
    write("transit_schedules.json", json.loads((DATA / "schedules.json").read_text()))
if (DATA / "local_districts.json").exists():
    LDD = json.loads((DATA / "local_districts.json").read_text())
    write("geo/local_districts.json", {"type": "FeatureCollection", "updated": LDD.get("updated"), "sources": LDD.get("sources"),
        "features": [{"type": "Feature", "properties": {k: d.get(k) for k in ("county", "kind", "city", "n", "rep", "phone", "link")},
                      "geometry": {"type": "MultiPolygon", "coordinates": d["r"] if isinstance(d["r"][0][0][0], list) else [[r] for r in d["r"]]}} for d in LDD["d"]]})
if (DATA / "precincts.json").exists():
    PRC = json.loads((DATA / "precincts.json").read_text())
    write("geo/voting_precincts.json", {"type": "FeatureCollection", "updated": PRC.get("updated"), "sources": PRC.get("sources"),
        "features": [{"type": "Feature", "properties": {k: d[k] for k in ("county", "n", "name")}, "geometry": {"type": "MultiPolygon", "coordinates": d["r"]}} for d in PRC["d"]]})
if (DATA / "city_results.json").exists():
    write("city_results_2026.json", {**load("city_results"), "note": "v: votes by race as [Democrat or Yes, Republican or No, all votes]. t: [ballots cast, registered voters]. p24: 2024 president in the same precincts as [Democrat, Republican, all votes, registered voters]. "
                                     "pcts: [precinct number, share of its residents inside the city]. split: precincts that cross the city line."})
if (DATA / "measures.json").exists():
    write("ballot_measures_2026.json", {**load("measures"), "note": "Votes as [Yes, No] for each proposition."})
if (DATA / "registration.json").exists():
    write("voter_registration.json", {**load("registration"), "note": "Active registered voters. D = Democratic, R = Republican, L = Libertarian, G = Green, NL = No Labels, O = other and no party, T = total."})
if (DATA / "turnout.json").exists():
    write("turnout.json", {**load("turnout"), "note": "Each figure is [ballots cast, registered voters, coverage]. Coverage is the share of votes from precincts reporting both counts; treat anything under 0.95 as incomplete. The top-level ld, cd, co and state are 2026."})
if (DATA / "precinct_results.json").exists():
    write("precinct_results.json", {**load("precinct_results"), "note": "c: county, then precinct number. v: votes by race as [Democrat or Yes, Republican or No, all votes]. t: [ballots cast, registered voters]. p24: 2024 president as [Democrat, Republican, all votes, registered voters]."})
if (DATA / "stops.json").exists():
    BS = load("stops")
    write("bus_stops.json", {"source": BS.get("source"), "updated": BS.get("updated"), "fields": ["lat", "lon", "name", "agency (index into agencies; NTD ids)"], "agencies": BS["agencies"], "stops": BS["stops"]})

# boundaries as GeoJSON with clean properties
def geo(fc, props):
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": props(f["properties"]), "geometry": f["geometry"]} for f in fc["features"]]}
write("geo/legislative.json", geo(ld, lambda p: {"district": p["district"], "name": f"Legislative District {p['district']}", "population_2020": p["pop"], "url": f"{BASE}/legislative/{p['district']}.json"}))
write("geo/congressional.json", geo(cd, lambda p: {"district": p["district"], "name": f"Congressional District {p['district']}", "population_2020": p["pop"], "url": f"{BASE}/congressional/{p['district']}.json"}))
write("geo/counties.json", geo(co, lambda p: {"county": p["name"], "name": p["name"] + " County", "population_2020": p["pop"], "url": f"{BASE}/counties/{CO_SLUG[p['name']]}.json"}))

# every indicator for every place, and the datasets not covered above
stats = api_stats.build(DATA, OUT, BASE, write)

ENDPOINTS = {
    "legislative_districts": f"{BASE}/legislative/index.json", "legislative_district": f"{BASE}/legislative/{{1-30}}.json",
    "congressional_districts": f"{BASE}/congressional/index.json", "congressional_district": f"{BASE}/congressional/{{1-9}}.json",
    "counties": f"{BASE}/counties/index.json", "county": f"{BASE}/counties/{{slug}}.json",
    "legislators": f"{BASE}/legislators.json", "bills_and_votes": f"{BASE}/bills/index.json", "transportation": f"{BASE}/transportation.json", "broadband": f"{BASE}/broadband.json", "heat": f"{BASE}/heat.json", "commute": f"{BASE}/commute.json", "taxes": f"{BASE}/taxes.json", "bus_stops": f"{BASE}/bus_stops.json", "transit_schedules": f"{BASE}/transit_schedules.json", "boundaries_supervisor_and_council_districts": f"{BASE}/geo/local_districts.json", "boundaries_voting_precincts": f"{BASE}/geo/voting_precincts.json", "precinct_results_2026": f"{BASE}/precinct_results.json", "turnout_2026": f"{BASE}/turnout.json", "voter_registration": f"{BASE}/voter_registration.json", "ballot_measures_2026": f"{BASE}/ballot_measures_2026.json", "city_results_2026": f"{BASE}/city_results_2026.json", "capitol_hearings": f"{BASE}/hearings.json", "city_trends": f"{BASE}/city_trends.json", "city_economy": f"{BASE}/city_economy.json", "housing": f"{BASE}/housing.json", "county_economy": f"{BASE}/county_economy.json", "water": f"{BASE}/water.json", "safety_health": f"{BASE}/safety_health.json", "schools": f"{BASE}/schools.json", "energy": f"{BASE}/energy.json", "water_use": f"{BASE}/water_use.json", "boundaries_electric_utilities": f"{BASE}/geo/utility_territories.json", "boundaries_groundwater_areas": f"{BASE}/geo/groundwater_areas.json", "news": f"{BASE}/news.json", "local_government": f"{BASE}/local_government.json", "cities": f"{BASE}/cities.json", "elections": f"{BASE}/elections.json", "economy": f"{BASE}/economy.json",
    "boundaries_legislative": f"{BASE}/geo/legislative.json", "boundaries_congressional": f"{BASE}/geo/congressional.json", "boundaries_counties": f"{BASE}/geo/counties.json"} | stats["endpoints"]
ENDPOINTS = {k: u for k, u in ENDPOINTS.items() if "{" in u or (OUT / u[len(BASE) + 1:]).exists()}   # list only what has been written

write("index.json", {
    "name": "Arizona District Map API", "version": "v1", "generated": datetime.date.today().isoformat(),
    "docs": "https://mochimunching.github.io/az-district-map/api/",
    "about": "Read-only JSON for Arizona's 30 legislative districts, 9 congressional districts and 15 counties: population, demographics, legislators, elections, economy, housing, health, water and more. Every endpoint is a static file; fetch it with GET from any site or script.",
    "endpoints": ENDPOINTS,
    "statistics_indicators": stats["indicators"], "live_sources": api_stats.LIVE,
    "county_slugs": sorted(CO_SLUG.values()),
    "data_dates": {"legislators_retrieved": meta["legislators"]["retrieved"], "members_elect_status": meta["members_elect"]["status"]},
    "sources": {"boundaries_population_demographics": "Arizona Independent Redistricting Commission, Approved Official Maps (2022)",
                "county_population": "2020 Census", "legislators": "azleg.gov", "elections": el["meta"]["source"],
                "capitol_hearings": "azleg.gov committee agendas, checked twice a day", "local_government_websites": "ASU Library government guides", "economy": "County and city Annual Comprehensive Financial Reports (FY2023-FY2025)", "cities": "AZ State Land Dept (2017)",
                "tribal_lands": "AZ State Land Dept (2015)", "county_boundaries": "Natural Earth"}})

files = sorted(OUT.rglob("*.json"))
print(len(files), "files,", round(sum(f.stat().st_size for f in files) / 1024), "KB")
