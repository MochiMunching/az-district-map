"""Statistics endpoints for the JSON API: every indicator for every place, plus the datasets api.py doesn't cover.

Called by api.py. Writes, under api/v1/:
  statistics/index.json                    the catalog: id, label, topic, unit, period, source and coverage of each indicator
  statistics/indicators/{id}.json          one indicator for every district, county, city and the state
  statistics/{level}/{key}.json            every indicator for one place
  statistics/history/{id}.json             earlier values of an indicator, where a source has them
  statistics/csv/{level}.csv               one row per place, one column per indicator
and the dataset files listed in DATASETS below. A value is null where a source doesn't publish it; nothing is filled in.
"""
import csv, io, json, re
from pathlib import Path
from api_labels_es import LABELS as ES_LABELS, TOPICS as ES_TOPICS, UNITS as ES_UNITS

LEVELS = {"ld": "legislative", "cd": "congressional", "co": "counties", "city": "cities", "state": "arizona"}
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")
HEALTH = {"ACCESS2": "uninsured", "BINGE": "binge_drinking", "BPHIGH": "high_blood_pressure", "CASTHMA": "asthma", "CHD": "heart_disease", "CHECKUP": "routine_checkup", "CSMOKING": "smoking", "DENTAL": "dental_visit",
          "DEPRESSION": "depression", "DIABETES": "diabetes", "DISABILITY": "disability", "FOODINSECU": "food_insecurity", "HOUSINSECU": "housing_insecurity", "ISOLATION": "social_isolation", "LACKTRPT": "no_reliable_transportation",
          "LPA": "no_physical_activity", "MHLTH": "frequent_mental_distress", "OBESITY": "obesity", "PHLTH": "frequent_physical_distress", "SLEEP": "short_sleep"}   # CDC measure -> readable id
MID = [2.5, 7, 12, 17, 22, 27, 32, 37, 42, 52, 75, 105]   # middle of each commute-time band, as in api.py

DATASETS = {   # endpoint key -> (path, what it holds)
    "statistics": ("statistics/index.json", "Catalog of every indicator, with links to each one"),
    "population_estimates": ("population.json", "Newest Census population estimates for cities, counties and the state"),
    "election_history": ("election_history.json", "2016-2020 results by county and by the 2012-2022 districts, with turnout and legislative winners"),
    "district_crosswalk": ("district_crosswalk.json", "Share of each district's residents by the district they were in before 2022"),
    "precinct_population": ("precinct_population.json", "Residents and homes in each voting precinct, 2010 and 2020"),
    "candidates_2026": ("candidates_2026.json", "Every 2026 state and federal candidate, with votes by county and legislative district"),
    "campaign_finance": ("campaign_finance.json", "Campaign money raised, spent and outside spending, 2025-26"),
    "election_calendar": ("election_calendar.json", "Election dates and campaign finance deadlines"),
    "voting_locations": ("voting_locations.json", "2026 voting locations in the counties that publish them"),
    "school_district_trends": ("school_district_trends.json", "Enrollment by year and state test results for each school district"),
    "traffic": ("traffic.json", "Average daily vehicles on each road segment"),
    "zoning_sources": ("zoning_sources.json", "Zoning codes, map services and their latest status check"),
    "drought": ("drought.json", "Drought areas on this week's U.S. Drought Monitor map, and up to 12 weeks of history"),
    "smoke": ("smoke.json", "Wildfire smoke plumes near Arizona (NOAA)"),
    "zip_codes": ("zip_codes.json", "Census ACS income, age, housing and poverty by ZIP code"),
    "pollen": ("pollen.json", "Pollen forecast by city and county center"),
    "boundaries_cities": ("geo/cities.json", "City and town boundaries (GeoJSON)"),
    "boundaries_tribal_lands": ("geo/tribal_lands.json", "Tribal land boundaries (GeoJSON)"),
    "boundaries_legislative_2012": ("geo/legislative_2012.json", "2012-2022 legislative districts (GeoJSON)"),
    "boundaries_congressional_2012": ("geo/congressional_2012.json", "2012-2022 congressional districts (GeoJSON)"),
}

LIVE = [   # read by the map straight from the source when someone opens it; not copied into this API
    {"data": "Weather, air quality and UV forecast", "provider": "Open-Meteo", "docs": "https://open-meteo.com/en/docs"},
    {"data": "Weather alerts", "provider": "National Weather Service", "docs": "https://www.weather.gov/documentation/services-web-api"},
    {"data": "River stage and flood forecasts", "provider": "NOAA National Water Prediction Service", "docs": "https://api.water.noaa.gov/nwps/v1/docs/"},
    {"data": "Streamflow", "provider": "USGS Water Services", "docs": "https://waterservices.usgs.gov/"},
    {"data": "Reservoir storage and snowpack", "provider": "USDA NRCS", "docs": "https://wcc.sc.egov.usda.gov/awdbRestApi/swagger-ui/index.html"},
    {"data": "Earthquakes", "provider": "USGS", "docs": "https://earthquake.usgs.gov/fdsnws/event/1/"},
    {"data": "Active wildfires", "provider": "National Interagency Fire Center", "docs": "https://data-nifc.opendata.arcgis.com/"},
    {"data": "Zoning and parcels", "provider": "City and county map services", "docs": "https://mochimunching.github.io/az-district-map/api/v1/zoning_sources.json"},
]


def build(DATA, OUT, BASE, write):
    has = lambda n: (DATA / f"{n}.json").exists()
    load = lambda n: json.loads((DATA / f"{n}.json").read_text()) if has(n) else {}
    D = {n: load(n) for n in ("ld", "cd", "co", "cities", "population", "city_info", "elections", "turnout", "registration", "measures", "city_results",
                              "county_economy", "city_economy", "city_trends", "housing", "safety_health", "energy", "heat", "commute", "taxes",
                              "broadband", "water", "water_use", "schools", "transport", "money", "local_districts")}
    feats = {"ld": {str(f["properties"]["district"]): f for f in D["ld"]["features"]}, "cd": {str(f["properties"]["district"]): f for f in D["cd"]["features"]},
             "co": {f["properties"]["name"]: f for f in D["co"]["features"]}, "city": {f["properties"]["name"]: f for f in D["cities"]["features"]}}
    keys = {lv: sorted(feats[lv], key=(int if lv in ("ld", "cd") else str)) for lv in feats}
    keys["state"] = ["Arizona"]
    prop = lambda lv, k: feats[lv][k]["properties"] if lv in feats else {}
    name = lambda lv, k: {"ld": f"Legislative District {k}", "cd": f"Congressional District {k}", "co": f"{k} County"}.get(lv, k)

    def dig(o, *path):
        for p in path:
            if isinstance(o, list): o = o[p] if isinstance(p, int) and -len(o) <= p < len(o) else None
            elif isinstance(o, dict): o = o.get(p)
            else: return None
        return o
    last = lambda s: s[-1] if s else None
    dated = lambda r, *cols: (sum(r[c] for c in cols or (1,)), str(r[0])) if r else None   # a [period, value...] row
    ratio = lambda a, b, m=1: m * a / b if a is not None and b else None
    # how each data file names its levels: most use "city", several use "cities"
    at = lambda f, lv, k, *sub: dig(D[f], *sub, "cities" if lv == "city" and "cities" in (dig(D[f], *sub) or {}) else lv, k)

    # ---- population: the 2020 count is the base for rates, so every level is measured the same way
    AZ20 = sum(p["properties"]["pop"] for p in D["co"]["features"])
    def pop20(lv, k):
        if lv == "state": return AZ20
        if lv == "city": return dig(D["population"], "cities", k, "base2020") or prop(lv, k).get("pop")
        return prop(lv, k)["pop"]
    def popnow(lv, k):
        if lv == "state": return dig(D["population"], "arizona", "pop")
        return dig(D["population"], {"co": "counties", "city": "cities"}.get(lv, "-"), k, "pop")
    def growth(lv, k):   # against the Census Bureau's own 2020 base, which can differ a little from the 2020 count
        if lv == "state": return sub(ratio(popnow(lv, k), sum(c["base2020"] for c in D["population"]["counties"].values()), 100), 100) if popnow(lv, k) else None
        return dig(D["population"], {"co": "counties", "city": "cities"}.get(lv, "-"), k, "growth_pct")
    def sqmi(lv, k):
        if lv == "state": return sum(p["properties"]["sqmi"] for p in D["co"]["features"])
        return dig(D["city_info"], "cities", k, "sqmi") if lv == "city" else prop(lv, k)["sqmi"]

    # ---- elections
    def race(lv, k, r):   # [D, R, all votes]
        if lv == "city": return dig(D["city_results"], "cities", k, "p24") if r == "pres24" else dig(D["city_results"], "cities", k, "v", r)
        if lv == "state": s = dig(D["elections"], "meta", "statewide", r); return [s["d"], s["r"], s["d"] + s["r"] + s["o"]] if s else None
        return dig(D["elections"], lv, k, r)
    def margin(lv, k, r):
        v = race(lv, k, r); return ratio(v[0] - v[1], v[2], 100) if v else None
    def turnout(lv, k, y):
        if lv == "city": v = dig(D["city_results"], "cities", k, "t") if y == "2026" else None; return ratio(v[0], v[1], 100) if v else None
        v = dig(D["turnout"], "years", y, "state") if lv == "state" else dig(D["turnout"], "years", y, lv, k)
        return ratio(v[0], v[1], 100) if v and (v[2] is None or v[2] >= .95) else None   # the map also hides figures missing many precincts
    def reg(lv, k, y="2026"): return dig(D["registration"], "years", y, "state") if lv == "state" else dig(D["registration"], "years", y, lv, k)
    def regshare(p):
        def f(lv, k):
            r = reg(lv, k)
            if not r: return None
            return ratio(r["T"] - r["R"] - r["D"] if p == "O" else r[p], r["T"], 100)
        return f
    def reglead(lv, k, y="2026"):
        r = reg(lv, k, y); return ratio(r["R"] - r["D"], r["T"], 100) if r else None
    def yes(n):
        def f(lv, k):
            v = dig(D["city_results"], "cities", k, "v", "p" + n) if lv == "city" else dig(D["measures"], "state", n) if lv == "state" else dig(D["measures"], lv, k, n)
            return ratio(v[0], v[0] + v[1], 100) if v else None
        return f
    sub = lambda a, b: a - b if a is not None and b is not None else None

    # ---- everything else, one record per place
    econ = lambda lv, k: dig(D["county_economy"], "areas", k) if lv in ("co", "state") else None
    trend = lambda lv, k, s: dig(D["city_trends"], "cities", k, s) if lv == "city" else None
    hous = lambda lv, k, s: last(dig(D["housing"], {"city": "cities", "co": "counties", "state": "state"}.get(lv, lv), k, s))
    crash = lambda lv, k, f: (at("safety_health", lv, k, "crashes") or {}).get(f, 0) if D["safety_health"] else None   # every fatal crash is placed, so no record means none
    health = lambda lv, k, m: dig(D["safety_health"], "health", "state", m) if lv == "state" else dig(at("safety_health", lv, k, "health"), m)
    hh = lambda lv, k, f: dig(D["energy"], "household", "state", f) if lv == "state" else dig(at("energy", lv, k, "household"), f)
    fema = lambda lv, k, f: dig(at("heat", lv, k, "fema"), f)
    comm = lambda lv, k: at("commute", lv, k)
    cpct = lambda *fs: (lambda lv, k: ratio(sum(comm(lv, k)["m"].get(f, 0) for f in fs), comm(lv, k)["m"]["total"], 100) if comm(lv, k) else None)
    cmin = lambda lv, k: ratio(sum(v * m for v, m in zip(comm(lv, k)["t"][1:], MID)), comm(lv, k)["t"][0]) if comm(lv, k) else None
    clong = lambda lv, k: ratio(sum(comm(lv, k)["t"][10:13]), comm(lv, k)["t"][0], 100) if comm(lv, k) else None
    def irs(lv, k):
        r = dig(D["taxes"], "state") if lv == "state" else dig(D["taxes"], lv, k)
        return r if r and r.get("N1") and (r.get("cov") is None or r["cov"] >= .5) else None
    tax = lambda f: (lambda lv, k: f(irs(lv, k)) if irs(lv, k) else None)
    def bb(i):
        def f(lv, k):
            if lv == "state": rows = list((dig(D["broadband"], "areas", "co") or {}).values()); v = [sum(c) for c in zip(*rows)] if rows else None
            else: v = dig(D["broadband"], "areas", lv, k)
            return ratio(v[i], sum(v), 100) if v else None
        return f
    tech = lambda i: (lambda lv, k: ratio(dig(D["broadband"], "tech", lv, k, i), dig(D["broadband"], "tech", lv, k, 0), 100))
    def heat_er(t):
        def f(lv, k): return last(dig(D["heat"], "er", t, "rows", k)) if lv == "co" else None
        return f
    dr = lambda *c: (lambda lv, k: sum(D["water"]["drought"][k][x] for x in c) if lv == "co" and dig(D["water"], "drought", k) else None)
    def gw(lv, k):
        o = at("water", lv, k, "overlaps") if lv != "state" else None; return min(100, 100 * sum(x["share"] for x in o)) if o is not None else None
    use = lambda s: (lambda lv, k: (lambda d: (d[max(d)], max(d)) if d else None)(at("water_use", lv, k, "places") and at("water_use", lv, k, "places").get(s)))
    def schools(lv, k):
        if lv == "state": return D["schools"].get("schools")
        ids = at("schools", lv, k, "places"); return [D["schools"]["schools"][i] for i in ids] if ids is not None else ([] if D["schools"] else None)
    def enrolled(lv, k): s = schools(lv, k); return sum(x.get("enr") or 0 for x in s) if s is not None else None
    def charter(lv, k): s = schools(lv, k); return ratio(sum(x.get("enr") or 0 for x in s if x.get("ch")), enrolled(lv, k), 100) if s else None
    prate = lambda i: (lambda lv, k: dig(D["taxes"], "property", "abstract", "avg", k, i) if lv in ("co", "state") else None)
    def sales(kind):
        def f(lv, k):
            S = D["taxes"].get("sales") or {}
            if lv == "city":
                c = dig(S, "city", k); return ((dig(S, "co", c.get("county"), "retail") or S["state_rate"]) if kind == "total" else 0) + c["rates"].get("retail", 0) if c else None
            return (dig(S, "co", k, "retail") if lv == "co" else S.get("state_rate") if lv == "state" else None) if kind == "total" else None
        return f
    money = lambda f: (lambda lv, k: dig(D["money"], "ld", k, f) if lv == "ld" else None)

    # ---- points inside places (cooling sites, rail stations, airports), by the map's own outlines
    def rings(f):
        g = f["geometry"]; return [r for p in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]) for r in p]
    def hit(rs, x, y):
        c = False
        for r in rs:
            j = r[-1]
            for i in r:
                if (i[1] > y) != (j[1] > y) and x < (j[0] - i[0]) * (y - i[1]) / (j[1] - i[1]) + i[0]: c = not c
                j = i
        return c
    shp = {lv: {k: (lambda rs: (rs, min(p[0] for r in rs for p in r), min(p[1] for r in rs for p in r), max(p[0] for r in rs for p in r), max(p[1] for r in rs for p in r)))(rings(f)) for k, f in feats[lv].items()} for lv in feats}
    def places(pts):
        out = {lv: {k: [p for p in pts if b[1] <= p["lon"] <= b[3] and b[2] <= p["lat"] <= b[4] and hit(b[0], p["lon"], p["lat"])] for k, b in shp[lv].items()} for lv in shp}
        out["state"] = {"Arizona": pts}; return out
    cool = places(dig(D["heat"], "cooling") or []) if D["heat"] else None
    rail = places(dig(D["transport"], "transit", "stations") or []) if D["transport"] else None
    air = places([a for a in D["transport"].get("airports", []) if a.get("use") == "Public use" or a.get("enp")]) if D["transport"] else None

    # ---- the catalog: (id, label, unit, decimals, getter, extras)
    E, CE, H, HL, EN, HT, CM, TX, BB_, WA, WU, SC, TR = (D[n] for n in ("elections", "county_economy", "housing", "safety_health", "energy", "heat", "commute", "taxes", "broadband", "water", "water_use", "schools", "transport"))
    qp = str(dig(CE, "areas", "Arizona", "qcew", "period") or ""); mo = lambda n, a, b, s: (last(dig(D[n], a, b, s)) or [None])[0]
    yrs = dig(HL, "crashes", "years") or [0]; ncy = len(yrs); cy = f"{yrs[0]}-{yrs[-1]}"
    ery = last(dig(HT, "er", "ed", "years")); wuy = lambda s: max(dig(WU, "places", "state", "Arizona", s) or [None])
    enpy = str(dig(TR, "faa", "enplanements_year")); popd = str(D["population"].get("cities_as_of", ""))
    IRC, CEN, OE, SOS = "Arizona Independent Redistricting Commission", "U.S. Census Bureau", "OpenElections (county canvasses)", "Arizona Secretary of State"
    P = []
    def topic(t, source, period, rows):
        for r in rows:
            x = dict(r[5]) if len(r) > 5 else {}
            P.append({"id": r[0], "label": r[1], "unit": r[2], "dp": r[3], "get": r[4], "topic": t, "source": x.get("source", source), "period": x.get("period", period), "note": x.get("note"), "more": x.get("more")})

    topic("People", CEN, "2020", [
        ("population_2020", "Population, 2020 Census", "people", 0, pop20, {"note": "Cities use the Census Bureau's 2020 base for today's city limits."}),
        ("population_latest", "Population, newest estimate", "people", 0, popnow, {"period": popd, "more": "population.json"}),
        ("population_growth_pct", "Population growth since 2020", "percent", 1, growth, {"period": f"2020 to {popd}", "note": "Measured from the Census Bureau's April 2020 base."}),
        ("area_sq_mi", "Land and water area", "square miles", 1, sqmi, {"source": "Arizona district, county and city boundary files", "period": "current"}),
        ("people_per_sq_mi", "People per square mile (2020 Census population)", "people per square mile", 1, lambda lv, k: ratio(pop20(lv, k), sqmi(lv, k))),
        ("voting_age_population", "People 18 and over", "people", 0, lambda lv, k: prop(lv, k).get("vap"), {"source": IRC}),
        ("citizen_voting_age_population", "Citizens 18 and over", "people", 0, lambda lv, k: prop(lv, k).get("cvap"), {"source": IRC, "period": "2015-2019"}),
        *[(f"pct_{g}", f"{n} share of residents", "percent", 1, (lambda g: lambda lv, k: prop(lv, k).get(g) if lv in ("ld", "cd") else dig(D["population"], "counties", k, g) if lv == "co" else None)(g),
           {"source": f"{IRC} (districts); {CEN} (counties)", "period": f"2020 (districts); {str(D['population'].get('counties_as_of', ''))} (counties)"})
          for g, n in (("latino", "Latino"), ("white", "Non-Hispanic white"), ("black", "Black"), ("asian", "Asian"), ("native", "Native American"))]])
    rn = {"gov26": "Governor 2026", "ag26": "Attorney General 2026", "sos26": "Secretary of State 2026", "pres24": "President 2024", "sen24": "U.S. Senate 2024", "gov22": "Governor 2022", "sen22": "U.S. Senate 2022"}
    topic("Elections", OE, "2026", [
        *[(f"margin_{r}", f"{n}: Democratic minus Republican share of all votes", "percentage points", 2, (lambda r: lambda lv, k: margin(lv, k, r))(r), {"period": n[-4:], "note": "Positive means the Democrat led. City figures are estimated from precincts.", "more": "elections.json"}) for r, n in rn.items()],
        ("shift_2024_2026", "Shift from President 2024 to Governor 2026", "percentage points", 2, lambda lv, k: sub(margin(lv, k, "gov26"), margin(lv, k, "pres24")), {"period": "2024 to 2026", "note": "Positive means a shift toward the Democrat."}),
        *[(f"turnout_{y}", f"Turnout, {y} (ballots cast / registered voters)", "percent", 1, (lambda y: lambda lv, k: turnout(lv, k, y))(y), {"period": y, "note": "Null where under 95% of votes come from precincts reporting both counts.", "more": "turnout.json"}) for y in ("2022", "2024", "2026")],
        ("registered_voters", "Active registered voters", "people", 0, lambda lv, k: dig(reg(lv, k), "T"), {"source": SOS, "more": "voter_registration.json"}),
        *[(f"registered_{i}_pct", f"Registered {n}, share of active voters", "percent", 1, regshare(p), {"source": SOS, "more": "voter_registration.json"}) for p, i, n in (("R", "republican", "Republicans"), ("D", "democrat", "Democrats"), ("O", "other", "independents and other parties"))],
        ("registration_edge", "Registration edge: Republicans minus Democrats", "percentage points", 2, reglead, {"source": SOS, "note": "Positive means more Republicans."}),
        ("registration_edge_change", "Change in registration edge, 2022 to 2026", "percentage points", 2, lambda lv, k: sub(reglead(lv, k), reglead(lv, k, "2022")), {"source": SOS, "period": "2022 to 2026", "note": "Positive means a shift toward Republicans."}),
        *[(f"prop_{q['k']}_yes_pct", f"{q['label']} Yes share ({q['subject']})", "percent", 1, yes(q["k"]), {"more": "ballot_measures_2026.json"}) for q in D["measures"].get("props", [])],
        ("campaign_money_raised", "Raised by the district's state legislative campaigns", "dollars", 0, money("income"), {"source": f"{SOS}, See The Money", "period": "2025-2026", "more": "campaign_finance.json"}),
        ("campaign_money_spent", "Spent by the district's state legislative campaigns", "dollars", 0, money("expense"), {"source": f"{SOS}, See The Money", "period": "2025-2026", "more": "campaign_finance.json"}),
        ("campaign_outside_spending", "Outside spending on the district's state legislative races", "dollars", 0, money("ie"), {"source": f"{SOS}, See The Money", "period": "2025-2026", "more": "campaign_finance.json"})])
    q = lambda f: (lambda lv, k: dig(econ(lv, k), "qcew", f))
    topic("Economy", "Bureau of Labor Statistics, QCEW", qp, [
        ("jobs", "Jobs located in the area", "jobs", 0, lambda lv, k: dig(D["city_economy"], "cities", k, "jobs") if lv == "city" else q("jobs")(lv, k), {"source": "BLS QCEW (counties, state); Census LEHD (cities)", "period": f"{qp} (counties, state); {D['city_economy'].get('year')} (cities)", "note": "The two sources count jobs differently, so don't compare cities with counties.", "more": "county_economy.json"}),
        ("job_growth_pct", "Jobs, change from a year earlier", "percent", 1, q("jobs_chg"), {"more": "county_economy.json"}),
        ("average_weekly_wage", "Average weekly wage", "dollars", 0, q("weekly_wage"), {"more": "county_economy.json"}),
        ("wage_growth_pct", "Average weekly wage, change from a year earlier", "percent", 1, q("wage_chg")),
        ("business_locations", "Business locations", "locations", 0, q("establishments"), {"more": "county_economy.json"}),
        ("unemployment_rate", "Unemployment rate", "percent", 1, lambda lv, k: dated(last(trend(lv, k, "unemployment") if lv == "city" else dig(econ(lv, k), "unemployment"))), {"source": "Bureau of Labor Statistics, LAUS", "period": mo("county_economy", "areas", "Arizona", "unemployment"), "note": "Cities of about 25,000 or more.", "more": "city_trends.json"}),
        ("labor_force", "Labor force", "people", 0, lambda lv, k: dated(dig(econ(lv, k), "labor_force")), {"source": "Bureau of Labor Statistics, LAUS", "period": dig(CE, "areas", "Arizona", "labor_force", 0)}),
        ("business_applications", "Applications to start a business", "applications", 0, lambda lv, k: dated(last(dig(econ(lv, k), "business_applications"))), {"source": f"{CEN}, Business Formation Statistics", "period": (last(dig(CE, "areas", "Maricopa", "business_applications")) or [None])[0]})])
    topic("Housing", "Zillow Research", mo("housing", "state", "Arizona", "home_value"), [
        ("home_value", "Typical home value", "dollars", 0, lambda lv, k: dated(hous(lv, k, "home_value")), {"more": "housing.json"}),
        ("rent", "Typical monthly rent", "dollars", 0, lambda lv, k: dated(hous(lv, k, "rent")), {"period": mo("housing", "cities", "Phoenix", "rent"), "more": "housing.json"}),
        ("new_homes_permitted", "New homes permitted in the newest year", "homes", 0, lambda lv, k: dated(hous(lv, k, "permits"), 1, 2), {"source": f"{CEN}, Building Permits Survey", "period": mo("housing", "cities", "Phoenix", "permits"), "note": "Single-family homes plus homes in larger buildings.", "more": "housing.json"}),
        ("new_homes_per_1000", "New homes permitted per 1,000 residents", "homes per 1,000 people", 1, lambda lv, k: (lambda r: (ratio(r[1] + r[2], popnow(lv, k), 1000), str(r[0])) if r else None)(hous(lv, k, "permits")), {"source": f"{CEN}, Building Permits Survey", "period": mo("housing", "cities", "Phoenix", "permits")})])
    topic("Taxes", "Internal Revenue Service, Statistics of Income", str(TX.get("year")), [
        ("income_per_tax_return", "Average income per tax return (AGI)", "dollars", 0, tax(lambda r: 1000 * r["A00100"] / r["N1"]), {"more": "taxes.json", "note": "Null where the IRS covers under half of residents."}),
        ("federal_tax_per_return", "Average federal income tax per return", "dollars", 0, tax(lambda r: 1000 * r["A06500"] / r["N1"]), {"more": "taxes.json"}),
        ("federal_tax_rate_pct", "Average federal income tax rate", "percent", 1, tax(lambda r: ratio(r["A06500"], r["A00100"], 100)), {"more": "taxes.json"}),
        ("eitc_pct", "Returns claiming the Earned Income Tax Credit", "percent", 1, tax(lambda r: 100 * r["N59660"] / r["N1"]), {"more": "taxes.json"}),
        ("returns_200k_pct", "Returns with income of $200,000 or more", "percent", 1, tax(lambda r: ratio(r["b"][5], sum(r["b"]), 100)), {"more": "taxes.json"}),
        ("property_tax_rate", "Average property tax rate, per $100 of net assessed value", "dollars per $100", 2, prate(2), {"source": "Arizona Department of Revenue", "period": "newest abstract", "more": "taxes.json"}),
        ("sales_tax_rate", "Sales tax rate on retail purchases, state plus county plus city", "percent", 3, sales("total"), {"source": "Arizona Department of Revenue", "period": str(dig(TX, "sales", "as_of")), "note": "County figures are state plus county, without a city's tax.", "more": "taxes.json"}),
        ("city_sales_tax_rate", "City's own sales tax rate on retail purchases", "percent", 3, sales("city"), {"source": "Arizona Department of Revenue", "period": str(dig(TX, "sales", "as_of")), "more": "taxes.json"})])
    topic("Commuting", f"{CEN}, American Community Survey", str(CM.get("vintage", "")).replace("–", "-"), [
        ("commute_minutes", "Average commute (estimated from time bands)", "minutes", 1, cmin, {"more": "commute.json"}),
        ("commute_45_plus_pct", "Commuters traveling 45 minutes or more", "percent", 1, clong, {"more": "commute.json"}),
        ("drive_alone_pct", "Workers who drive alone", "percent", 1, cpct("alone"), {"more": "commute.json"}),
        ("transit_pct", "Workers who take public transit", "percent", 1, cpct("transit"), {"more": "commute.json"}),
        ("walk_bike_pct", "Workers who walk or bike", "percent", 1, cpct("walk", "bike"), {"more": "commute.json"}),
        ("work_from_home_pct", "Workers who work from home", "percent", 1, cpct("home"), {"more": "commute.json"})])
    topic("Internet", "Arizona Commerce Authority, state broadband map", str(BB_.get("as_of")), [
        ("broadband_served_pct", "Homes and businesses that can get 100/20 Mbps", "percent", 1, bb(0), {"more": "broadband.json"}),
        ("broadband_underserved_pct", "Homes and businesses with 25/3 up to 100/20 Mbps", "percent", 1, bb(1), {"more": "broadband.json"}),
        ("broadband_unserved_pct", "Homes and businesses below 25/3 Mbps", "percent", 1, bb(2), {"more": "broadband.json"}),
        ("fiber_pct", "Homes and businesses that can get fiber", "percent", 1, tech(4), {"source": "FCC Broadband Data Collection", "period": "newest FCC release", "more": "broadband.json"})])
    topic("Safety", "NHTSA, Fatality Analysis Reporting System", cy, [
        ("traffic_deaths", "Traffic deaths over the period", "deaths", 0, lambda lv, k: crash(lv, k, "deaths"), {"more": "safety_health.json"}),
        ("traffic_deaths_per_100k", "Traffic deaths per 100,000 residents per year", "deaths per 100,000 people", 1, lambda lv, k: ratio(crash(lv, k, "deaths"), pop20(lv, k), 1e5 / ncy), {"note": "Yearly average, using 2020 Census population. Rates swing widely in small towns.", "more": "safety_health.json"}),
        ("pedestrian_fatal_crashes", "Fatal crashes involving a pedestrian or cyclist", "crashes", 0, lambda lv, k: crash(lv, k, "ped_crashes"), {"more": "safety_health.json"})])
    topic("Health", "CDC PLACES (modeled estimates, share of adults)", "", [
        (f"health_{HEALTH.get(m, m.lower())}_pct", v["label"], "percent of adults", 1, (lambda m: lambda lv, k: health(lv, k, m))(m), {"period": v["year"], "more": "safety_health.json"})
        for m, v in sorted((dig(HL, "health", "measures") or {}).items())])
    topic("Heat", "FEMA National Risk Index", str(HT.get("fema_version") or ""), [
        ("heat_waves_per_year", "Heat waves per year", "events per year", 1, lambda lv, k: fema(lv, k, "per_year"), {"more": "heat.json"}),
        ("heat_wave_risk", "Heat-wave risk score", "score, 0-100", 1, lambda lv, k: fema(lv, k, "risk_score"), {"more": "heat.json"}),
        ("heat_er_visits", "Emergency visits for heat illness", "visits", 0, heat_er("ed"), {"source": "Arizona Department of Health Services", "period": ery, "note": "Null where the state withholds small counts.", "more": "heat.json"}),
        ("heat_er_visits_per_100k", "Emergency visits for heat illness per 100,000 residents", "visits per 100,000 people", 1, heat_er("ed_rate"), {"source": "Arizona Department of Health Services", "period": ery, "more": "heat.json"}),
        ("cooling_sites", "Cooling centers and water stations", "sites", 0, lambda lv, k: len(cool[lv][k]) if cool else None, {"source": "ADHS and MAG heat relief networks", "period": str(HT.get("updated")), "more": "heat.json"})])
    topic("Energy", "Department of Energy, LEAD", "2022", [
        ("household_income_average", "Average household income", "dollars", 0, lambda lv, k: hh(lv, k, "income"), {"note": "An average, not a median, so high incomes pull it up.", "more": "energy.json"}),
        ("household_electricity_cost", "Average household electricity cost per year", "dollars", 0, lambda lv, k: hh(lv, k, "elec"), {"more": "energy.json"}),
        ("household_gas_cost", "Average household gas cost per year", "dollars", 0, lambda lv, k: hh(lv, k, "gas"), {"more": "energy.json"}),
        ("energy_burden_pct", "Energy burden: home energy cost as a share of income", "percent", 1, lambda lv, k: hh(lv, k, "burden"), {"more": "energy.json"})])
    ddate = (dig(WA, "drought", "Maricopa", "date"))
    # counties come from the Drought Monitor's own table; other places are sampled from its weekly map (data/drought.json) on a 60 by 60 grid
    dm = load("drought") if has("drought") else None; dshare = {}
    if dm:
        from datetime import timedelta
        from email.utils import parsedate_to_datetime
        d0 = parsedate_to_datetime(dm["modified"]); dday = (d0 - timedelta(days=(d0.weekday() - 1) % 7)).strftime("%Y-%m-%d")   # published Thursday, describes conditions on Tuesday
        polys = [(a["dm"], pg, min(p[0] for p in pg[0]), min(p[1] for p in pg[0]), max(p[0] for p in pg[0]), max(p[1] for p in pg[0])) for a in dm["areas"] for pg in a["polys"]]
    def sampled(lv, k, lowest, N=60):
        if not dm or lv not in ("ld", "cd", "city"): return None
        if (lv, k) not in dshare:
            rs, x0, y0, x1, y1 = shp[lv][k]; n = 0; by = [0] * 5
            near = [q for q in polys if q[2] <= x1 and q[4] >= x0 and q[3] <= y1 and q[5] >= y0]
            for i in range(N):
                for j in range(N):
                    x, y = x0 + (i + .5) * (x1 - x0) / N, y0 + (j + .5) * (y1 - y0) / N
                    if not hit(rs, x, y): continue
                    n += 1; w = max((q[0] for q in near if hit(q[1], x, y)), default=-1)
                    if w >= 0: by[w] += 1
            dshare[lv, k] = (n, by)
        n, by = dshare[lv, k]
        return (100 * sum(by[lowest:]) / n, dday) if n else None
    topic("Water", "U.S. Drought Monitor", ddate, [
        ("drought_pct", "Area in moderate drought or worse", "percent", 1, lambda lv, k: sampled(lv, k, 1) or dr("d1", "d2", "d3", "d4")(lv, k), {"note": "Counties are the Drought Monitor's own figures. Districts and cities are estimated from its map.", "more": "water.json"}),
        ("drought_severe_pct", "Area in severe drought or worse", "percent", 1, lambda lv, k: sampled(lv, k, 2) or dr("d2", "d3", "d4")(lv, k), {"note": "Counties are the Drought Monitor's own figures. Districts and cities are estimated from its map.", "more": "water.json"}),
        ("groundwater_regulated_pct", "Area inside a groundwater management area", "percent", 1, gw, {"source": "Arizona Department of Water Resources", "period": str(WA.get("updated")), "note": "Active Management Areas and Irrigation Non-Expansion Areas.", "more": "water.json"}),
        ("irrigation_water_use", "Water consumed by irrigation", "acre-feet per year", 0, use("irr"), {"source": "USGS", "period": wuy("irr"), "note": "Null where no use is recorded.", "more": "water_use.json"}),
        ("power_plant_water_use", "Water consumed for power plant cooling", "acre-feet per year", 0, use("power_cu"), {"source": "Energy Information Administration", "period": wuy("power_cu"), "note": "Null where no use is recorded.", "more": "water_use.json"})])
    topic("Schools", "NCES Common Core of Data", str(dig(SC, "years", "schools")), [
        ("schools", "Public and charter schools", "schools", 0, lambda lv, k: len(schools(lv, k)) if schools(lv, k) is not None else None, {"more": "schools.json"}),
        ("students", "Students enrolled in schools located there", "students", 0, enrolled, {"more": "schools.json"}),
        ("charter_students_pct", "Students in charter schools", "percent", 1, charter, {"more": "schools.json"})])
    topic("Transportation", "Bureau of Transportation Statistics", str(TR.get("updated")), [
        ("public_airports", "Public airports", "airports", 0, lambda lv, k: len(air[lv][k]) if air else None, {"more": "transportation.json"}),
        ("airline_passengers", "Airline passengers boarded", "passengers", 0, lambda lv, k: sum((a.get("enp") or [0])[0] or 0 for a in air[lv][k]) if air else None, {"source": "Federal Aviation Administration", "period": enpy, "more": "transportation.json"}),
        ("rail_stations", "Light rail and streetcar stations", "stations", 0, lambda lv, k: len(rail[lv][k]) if rail else None, {"more": "transportation.json"})])

    # ---- earlier values, oldest first, for the indicators whose sources keep them on today's boundaries
    def quarterly(s):   # monthly series: keep each quarter's last month and the newest month
        return [r for i, r in enumerate(s) if i == len(s) - 1 or str(r[0])[5:7] in ("03", "06", "09", "12")]
    hs = lambda s: (lambda lv, k: dig(D["housing"], {"city": "cities", "co": "counties", "state": "state"}.get(lv, lv), k, s) or [])
    OLD = load("old_results") if has("old_results") else {}
    def oldrace(lv, k, r):
        v = dig(OLD, "co", k, r) if lv == "co" else dig(OLD, "statewide", r) if lv == "state" else None; return ratio(v[0] - v[1], v[2], 100) if v else None
    def oldturn(lv, k, y):
        v = dig(OLD, "turnout", y, "co", k) if lv == "co" else None; return ratio(v[0], v[1], 100) if v and v[1] and (v[2] or 0) >= .95 else None
    years = lambda *f: (lambda lv, k: [[y, g(lv, k)] for y, g in f])
    regy = lambda g: (lambda lv, k: [[y, g(reg(lv, k, y))] for y in ("2022", "2024", "2026") if (reg(lv, k, y) or {}).get("T")])
    ery_ = lambda t: (lambda lv, k: [list(x) for x in zip(dig(D["heat"], "er", t, "years") or [], dig(D["heat"], "er", t, "rows", k) or [])] if lv == "co" else [])
    newest = lambda i: (lambda lv, k: next(p for p in P if p["id"] == i)["get"](lv, k))
    HIST = {
        "population_latest": lambda lv, k: trend(lv, k, "population") or [],
        "unemployment_rate": lambda lv, k: quarterly((trend(lv, k, "unemployment") if lv == "city" else dig(econ(lv, k), "unemployment")) or []),
        "home_value": lambda lv, k: quarterly(hs("home_value")(lv, k)), "rent": lambda lv, k: quarterly(hs("rent")(lv, k)),
        "new_homes_permitted": lambda lv, k: [[r[0], r[1] + r[2]] for r in hs("permits")(lv, k)],
        "business_applications": lambda lv, k: dig(econ(lv, k), "business_applications") or [],
        "margin_gov26": years(("2018", lambda lv, k: oldrace(lv, k, "gov18")), ("2022", newest("margin_gov22")), ("2026", newest("margin_gov26"))),
        "margin_pres24": years(("2016", lambda lv, k: oldrace(lv, k, "pres16")), ("2020", lambda lv, k: oldrace(lv, k, "pres20")), ("2024", newest("margin_pres24"))),
        "turnout_2026": years(("2018", lambda lv, k: oldturn(lv, k, "2018")), ("2020", lambda lv, k: oldturn(lv, k, "2020")), *[(y, newest(f"turnout_{y}")) for y in ("2022", "2024", "2026")]),
        "registered_voters": regy(lambda r: r["T"]), "registration_edge": regy(lambda r: 100 * (r["R"] - r["D"]) / r["T"]),
        "registered_republican_pct": regy(lambda r: 100 * r["R"] / r["T"]), "registered_democrat_pct": regy(lambda r: 100 * r["D"] / r["T"]), "registered_other_pct": regy(lambda r: 100 * (r["T"] - r["R"] - r["D"]) / r["T"]),
        "heat_er_visits": ery_("ed"), "heat_er_visits_per_100k": ery_("ed_rate"),
    }
    HLABEL = {"margin_gov26": ("Governor: Democratic minus Republican share of all votes", "Gobernador: demócratas menos republicanos, porcentaje de todos los votos"), "margin_pres24": ("President: Democratic minus Republican share of all votes", "Presidente: demócratas menos republicanos, porcentaje de todos los votos"),
              "turnout_2026": ("Turnout (ballots cast / registered voters)", "Participación (boletas / votantes inscritos)"), "new_homes_permitted": ("New homes permitted each year", "Viviendas nuevas autorizadas por año"), "population_latest": ("Population", "Población")}

    # ---- write them out
    ids = [p["id"] for p in P]; assert len(ids) == len(set(ids)), "duplicate indicator id"
    url = lambda lv, k: f"{BASE}/statistics/arizona.json" if lv == "state" else f"{BASE}/statistics/{LEVELS[lv]}/{slug(k)}.json"
    val, own = {}, {}   # values, and the periods of places that differ from the indicator's usual one
    for p in P:
        val[p["id"]], own[p["id"]] = {lv: {} for lv in keys}, {lv: {} for lv in keys}
        for lv in keys:
            for k in keys[lv]:
                v = p["get"](lv, k)
                if isinstance(v, tuple):
                    if v[0] is not None and v[1] != p["period"]: own[p["id"]][lv][k] = v[1]
                    v = v[0]
                val[p["id"]][lv][k] = None if v is None else round(v, p["dp"]) if p["dp"] else round(v)
    P = [p for p in P if any(v is not None for lv in keys for v in val[p["id"]][lv].values())]   # skip what no data file fills yet
    missing = [p["id"] for p in P if p["id"] not in ES_LABELS]; assert not missing, f"add Spanish names in api_labels_es.py: {missing}"
    history = {}
    for p in P:
        if p["id"] not in HIST: continue
        out = {}
        for lv in keys:
            rows = {}
            for k in keys[lv]:
                s = [[str(t), round(v, p["dp"]) if p["dp"] else round(v)] for t, v in ((t, v[0] if isinstance(v, tuple) else v) for t, v in HIST[p["id"]](lv, k)) if v is not None]
                if len(s) > 1: rows[k] = s
            if rows: out[LEVELS[lv]] = rows["Arizona"] if lv == "state" else rows
        if out: history[p["id"]] = out
    # a county canvass can report more registered voters than the Secretary of State's active count, which lowers its turnout
    for p in P:
        y = p["id"][-4:]
        if not p["id"].startswith("turnout_"): continue
        off = {k: v[1] / reg("co", k, y)["T"] - 1 for k, v in (dig(D["turnout"], "years", y, "co") or {}).items() if reg("co", k, y) and v[1] and abs(v[1] / reg("co", k, y)["T"] - 1) > .05}
        if off:
            p["caution"] = {"counties": sorted(off)}
            p["note"] += " " + " ".join(f"{k} County's canvass lists {abs(100 * d):.0f}% {'more' if d > 0 else 'fewer'} registered voters than the Secretary of State's active count, so its turnout may be {'under' if d > 0 else 'over'}stated." for k, d in sorted(off.items()))
    meta = lambda p: {k: p[k] for k in ("id", "label")} | {"label_es": ES_LABELS[p["id"]]} | {k: p[k] for k in ("topic", "unit", "period", "source")} | ({"note": p["note"]} if p["note"] else {}) | ({"caution": p["caution"]} if p.get("caution") else {})
    for p in P:
        v = val[p["id"]]
        write(f"statistics/indicators/{p['id']}.json", meta(p) | ({"detail_url": f"{BASE}/{p['more']}"} if p["more"] else {}) |
              {"arizona": v["state"]["Arizona"]} | {LEVELS[lv]: v[lv] for lv in ("ld", "cd", "co", "city") if any(x is not None for x in v[lv].values())} |
              ({"other_periods": {LEVELS[lv]: o for lv, o in own[p["id"]].items() if o}} if any(own[p["id"]].values()) else {}))
        if p["id"] in history:
            en, es = HLABEL.get(p["id"], (p["label"], ES_LABELS[p["id"]]))
            write(f"statistics/history/{p['id']}.json", {"id": p["id"], "label": en, "label_es": es, "unit": p["unit"], "source": p["source"], "note": "Each point is [date, value], oldest first. Monthly figures are kept for the last month of each quarter and the newest month."} | history[p["id"]])
    for lv in keys:
        for k in keys[lv]:
            write(url(lv, k)[len(BASE) + 1:], {"level": LEVELS[lv], "key": int(k) if lv in ("ld", "cd") else k, "name": name(lv, k),
                  "statistics": {p["id"]: {"label": p["label"], "value": val[p["id"]][lv][k], "unit": p["unit"], "period": own[p["id"]][lv].get(k, p["period"])} for p in P if val[p["id"]][lv][k] is not None}})
        if lv == "state": continue
        cols = [p for p in P if any(x is not None for x in val[p["id"]][lv].values())]
        buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["key", "name"] + [p["id"] for p in cols])
        for k in keys[lv]: w.writerow([k, name(lv, k)] + ["" if val[p["id"]][lv][k] is None else val[p["id"]][lv][k] for p in cols])
        path = Path(OUT) / "statistics" / "csv" / f"{LEVELS[lv]}.csv"; path.parent.mkdir(parents=True, exist_ok=True); path.write_text(buf.getvalue())
    write("statistics/index.json", {
        "about": "Every indicator behind the map, in one shape for all places. Fetch one indicator for every place, or every indicator for one place. Null means the source doesn't publish that figure.",
        "count": len(P), "topics": list(dict.fromkeys(p["topic"] for p in P)), "topics_es": ES_TOPICS, "units_es": ES_UNITS,
        "by_place": {"arizona": f"{BASE}/statistics/arizona.json", "legislative": f"{BASE}/statistics/legislative/{{1-30}}.json", "congressional": f"{BASE}/statistics/congressional/{{1-9}}.json",
                     "counties": f"{BASE}/statistics/counties/{{slug}}.json", "cities": f"{BASE}/statistics/cities/{{slug}}.json"},
        "csv": {LEVELS[lv]: f"{BASE}/statistics/csv/{LEVELS[lv]}.csv" for lv in keys if lv != "state"},
        "city_slugs": {k: slug(k) for k in keys["city"]}, "county_slugs": {k: slug(k) for k in keys["co"]},
        "indicators": [meta(p) | {"places_with_data": {LEVELS[lv]: sum(x is not None for x in val[p["id"]][lv].values()) for lv in keys}, "url": f"{BASE}/statistics/indicators/{p['id']}.json"} | ({"history_url": f"{BASE}/statistics/history/{p['id']}.json", "history_places": [LEVELS[lv] for lv in keys if LEVELS[lv] in history[p["id"]]]} if p["id"] in history else {}) for p in P]})

    # ---- datasets the rest of the API doesn't cover
    three = lambda v: {"democrat": v[0], "republican": v[1], "total": v[2]}
    if has("population"): write("population.json", load("population"))
    if has("old_results"):
        o = load("old_results"); lvn = {"ld": "legislative_2012_2022", "cd": "congressional_2012_2022", "co": "counties"}
        write("election_history.json", {"source": o["source"], "races": [{"key": r["k"], "race": r["label"], "democrat": r["d"], "republican": r["r"]} for r in o["races"]] + [{"key": "pres16", "race": "President 2016", "democrat": "Clinton", "republican": "Trump"}],
            "note": "Legislative and congressional results are on the 2012-2022 district lines, which differ from today's; district_crosswalk.json relates the two. 2016 is by county and statewide only. coverage is the share of all votes that could be placed in a district.",
            "statewide": {r: three(v) for r, v in o["statewide"].items()}, **{n: {k: {r: three(v) for r, v in x.items()} for k, x in o[lv].items()} for lv, n in lvn.items()},
            "turnout": {y: {lvn.get(lv, "arizona"): {k: {"ballots": v[0] or None, "registered": v[1] or None, "coverage": v[2]} for k, v in x.items()} for lv, x in t.items()} for y, t in o["turnout"].items()},
            "winners": {lvn[lv]: x for lv, x in o["winners"].items()}, "coverage": {lvn[lv]: x for lv, x in o["coverage"].items()}})
    if has("crosswalk"):
        x = load("crosswalk")
        write("district_crosswalk.json", {"source": x["source"], "note": "Shares of residents (2020 Census). to_old: for each current district, the 2012-2022 districts its residents were in. to_new: for each 2012-2022 district, where its residents are now.",
            "to_old": {"legislative": x["ld"], "congressional": x["cd"]}, "to_new": {"legislative": x["back"]["ld"], "congressional": x["back"]["cd"]}})
    if has("precinct_change"):
        c = load("precinct_change")
        write("precinct_population.json", {"source": c["source"], "note": "2010 and 2020 counts are for the same area, today's precinct.",
            "counties": {co: {n: dict(zip(("population_2010", "population_2020", "homes_2010", "homes_2020"), v)) for n, v in x.items()} for co, x in c["c"].items()}})
    if has("candidates"):
        c = load("candidates"); cv = lambda d: {k: {"votes": v[0], "race_total": v[1]} for k, v in d.items()}
        write("candidates_2026.json", {"source": c["source"], "seats": c["seats"], "candidates": [{"id": x["id"], "name": x["n"], "party": x["p"], "office": x["office"], "race": x["race"], "district": x["d"], "votes": x["v"], "race_total": x["t"],
            "pct": round(100 * x["v"] / x["t"], 2) if x["t"] else None, "won": bool(x["won"]), "rank": x["rank"], "by_county": cv(x.get("co") or {}), "by_legislative_district": cv(x.get("ld") or {})} for x in c["candidates"]]})
    if has("money"):
        m = load("money"); f = lambda x: {"raised": x["income"], "spent": x["expense"]}
        write("campaign_finance.json", {"source": m["source"], "updated": m["updated"], "note": "Committee totals for the 2025-26 cycle, in dollars. outside_for and outside_against are independent expenditures.",
            "candidates": [{"name": x["n"], "party": x["party"], "office": x["office"], "legislative_district": x["ld"], "committee": x["committee"], **f(x), "cash_on_hand": x["cash"], "outside_for": x["ie_for"], "outside_against": x["ie_against"]} for x in m["candidates"]],
            "legislative": {k: {**f(x), "outside_spending": x["ie"], "campaigns": x["n"]} for k, x in sorted(m["ld"].items(), key=lambda z: int(z[0]))}})
    if has("calendar"): write("election_calendar.json", load("calendar"))
    if has("vote_centers"):
        v = load("vote_centers")
        write("voting_locations.json", {"updated": v["updated"], "sources": v["sources"], "counties": {c: [{"name": x["n"], "address": x.get("a"), "open_from": x.get("from"), "open_to": x.get("to"), "lat": x["lat"], "lon": x["lon"]} for x in r] for c, r in v["counties"].items()}})
    if has("school_trends"):
        s = load("school_trends"); nm = D["schools"].get("districts", {}); t = lambda x, g: {"reading_pct": x["g" + g][0], "math_pct": x["g" + g][1], "tested": x.get("n" + g)} if x.get("g" + g) else None
        write("school_district_trends.json", {"source": s["source"], "updated": s["updated"], "test_year": s["test_year"], "note": "Keyed by NCES district id. Test figures are the share of students proficient on state tests; small groups are midpoints of published ranges.",
            "districts": {i: {"name": dig(nm, i, "name"), "enrollment": e, "grade_3": t(s["tests"].get(i, {}), "3"), "grade_8": t(s["tests"].get(i, {}), "8")} for i, e in s["enr"].items()}})
    if has("traffic"):
        t = load("traffic")
        write("traffic.json", {"source": t["source"], "year": t["year"], "updated": t["updated"], "note": "Average vehicles a day on each segment. previous_year is null where that year has no count. Shapes are in https://mochimunching.github.io/az-district-map/data/traffic.json, in the same order.",
            "segments": [{"road": s["r"], "state_route": s["st"], "from_mile": s["mp"][0], "to_mile": s["mp"][1], "vehicles_per_day": s["v"], "previous_year": s["p"], "lat": s["g"][0][len(s["g"][0]) // 2][1], "lon": s["g"][0][len(s["g"][0]) // 2][0]} for s in t["segments"]]})
    if has("zoning"):
        z, zs = load("zoning"), load("zoning_status"); stt = zs.get("services", {})
        write("zoning_sources.json", {"updated": z["updated"], "status_checked": zs.get("checked"), "note": "Zoning itself is read live from each publisher's map service, so this lists where to find it.",
            "codes": {k: {"title": v.get("t"), "url": v.get("u")} for k, v in z["codes"].items()}, "state_laws": z["laws"],
            "map_services": [{"id": s["id"], "publisher": s["name"], "covers": s["juris"], "url": s["url"], "code_field": s.get("code"), "answering": dig(stt, s["id"], "ok")} for s in z["services"]]})
    if has("drought"):
        d, dh = load("drought"), load("drought_history"); cat = {"0": "Abnormally dry", "1": "Moderate drought", "2": "Severe drought", "3": "Extreme drought", "4": "Exceptional drought"}
        gj = lambda A: {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"category": f"D{a['dm']}", "label": cat[str(a["dm"])]}, "geometry": {"type": "MultiPolygon", "coordinates": a["polys"]}} for a in A]}
        write("drought.json", {"source": d["source"], "map_published": d["modified"], "note": "Areas are clipped to Arizona. County shares are in water.json.", "current": gj(d["areas"]), "weeks": [{"date": w["date"], "map": gj(w["areas"])} for w in dh.get("weeks", [])]})
    if has("smoke"):
        s = load("smoke"); cl = lambda r: r if r[0] == r[-1] else r + [r[0]]
        write("smoke.json", {"source": s["source"], "date": s["date"], "fetched": s["fetched"], "type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"density": p["d"]}, "geometry": {"type": "Polygon", "coordinates": [cl(p["r"])]}} for p in s["plumes"]]})
    if has("zip_acs"):
        z = load("zip_acs"); f = lambda a: {"median_household_income": a["inc"], "median_age": a["age"], "median_home_value": a["val"], "median_rent": a["rent"], "owner_occupied_pct": round(100 * a["own"], 1) if a["own"] is not None else None, "poverty_pct": round(100 * a["pov"], 1) if a["pov"] is not None else None}
        write("zip_codes.json", {"source": f"{CEN}, American Community Survey 5-year", "period": z["span"], "updated": z["updated"], "arizona": f(z["az"]), "zip_codes": {k: f(v) for k, v in z["zips"].items()}})
    if has("pollen"): write("pollen.json", load("pollen"))
    gc = lambda fc, f: {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": f(x["properties"]), "geometry": x["geometry"]} for x in fc["features"]]}
    write("geo/cities.json", gc(D["cities"], lambda p: {"name": p["name"], "population_2020": pop20("city", p["name"]), "statistics_url": url("city", p["name"])}))
    if has("tribal"): write("geo/tribal_lands.json", gc(load("tribal"), lambda p: {"name": p["name"], "area_sq_mi": p["sqmi"]}))
    if has("districts_2012"):
        o = load("districts_2012")
        for lv, n in (("ld", "legislative"), ("cd", "congressional")): write(f"geo/{n}_2012.json", o[lv])
    return {"endpoints": {k: f"{BASE}/{p}" for k, (p, _) in DATASETS.items() if (Path(OUT) / p).exists()}, "indicators": len(P)}
