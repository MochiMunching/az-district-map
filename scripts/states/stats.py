"""Statistics for every district, county and city from public files that need no key: Census ACS and population estimates, BLS,
Zillow and CDC PLACES. Returns the catalog, the values and a few series over time."""
import csv, io, re, unicodedata
from collections import defaultdict
from util import cached, get, S, num

ACS = "https://www2.census.gov/programs-surveys/acs/summary_file/{y}/table-based-SF/data/5YRData/acsdt5y{y}-{t}.dat"
TABLES = "b01003 b01002 b09001 b09020 b03002 b05002 b29001 b16003 c16001 b15003 b17001 b19013 b19001 b25077 b25075 b25064 b25063 b25003 b25002 b25070 b27010 b28002 b08301 b08303 b08201 b23025 b21001 b22010".split()
MEDIAN = {"b01002", "b19013", "b25077", "b25064"}
MID = [2.5, 7, 12, 17, 22, 27, 32, 37, 42, 52, 75, 105]
SRC = "U.S. Census Bureau, American Community Survey"
INC = [0, 1e4, 1.5e4, 2e4, 2.5e4, 3e4, 3.5e4, 4e4, 4.5e4, 5e4, 6e4, 7.5e4, 1e5, 1.25e5, 1.5e5, 2e5]
VAL = [0, 1e4, 1.5e4, 2e4, 2.5e4, 3e4, 3.5e4, 4e4, 5e4, 6e4, 7e4, 8e4, 9e4, 1e5, 1.25e5, 1.5e5, 1.75e5, 2e5, 2.5e5, 3e5, 4e5, 5e5, 7.5e5, 1e6, 1.5e6, 2e6]
RENT = [0, 100, 150, 200, 250, 300, 350, 400, 450, 500, 550, 600, 650, 700, 750, 800, 900, 1000, 1250, 1500, 2000, 2500, 3000, 3500]


def acs_year():
    for y in (2026, 2025, 2024):   # the newest release that is out
        try: cached(ACS.format(y=y, t="b01003")); return y
        except RuntimeError: pass
    raise RuntimeError("no ACS release found")


def acs(fips):
    """{table: {geo id: [None, e1, e2, ...]}} for the wanted states; geo ids are shortened to (kind, code).
    The "00" skips geographic components, such as the rural part of a state."""
    y = acs_year(); T = {}; rx = re.compile(r"^(040|050|500|610|620|160|140)\w{2}00US(" + "|".join(fips) + r")(\w*)$")
    for t in TABLES:
        d = T[t] = {}
        with open(cached(ACS.format(y=y, t=t)), encoding="latin-1") as f:
            head = f.readline().strip().split("|"); e = [i for i, h in enumerate(head) if re.search(r"_E\d+$", h)]
            for line in f:
                g = line[:line.index("|")]; m = rx.match(g)
                if not m: continue
                c = line.rstrip("\n").split("|"); d[m.group(1), m.group(2), m.group(3)] = [None] + [None if c[i] == "" or c[i].startswith("-") else float(c[i]) for i in e]
        print(t, len(d), flush=True)
    return y, T


def interp(bins, counts):
    """Median from grouped counts, assuming people are spread evenly inside the middle group."""
    tot = sum(counts)
    if not tot: return None
    run = 0
    for i, c in enumerate(counts):
        if run + c >= tot / 2:
            if i + 1 >= len(bins): return bins[-1]
            return bins[i] + (tot / 2 - run) / c * (bins[i + 1] - bins[i])
        run += c


def person(E):
    """Statistics for one place, from a function returning a table's estimates."""
    r = lambda a, b, m=100: m * a / b if a is not None and b else None
    def s(t, *n):
        v = E(t)
        if not v or any(v[i] is None for i in n): return None
        return sum(v[i] for i in n)
    o = {}; pop = s("b01003", 1); o["population"] = pop; o["median_age"] = (E("b01002") or [None, None])[1]
    o["under_18_pct"] = r(s("b09001", 1), pop); o["over_65_pct"] = r(s("b09020", 1), pop)
    race = s("b03002", 1)
    for k, n in (("pct_latino", (12,)), ("pct_white", (3,)), ("pct_black", (4,)), ("pct_asian", (6, 7)), ("pct_native", (5,)), ("pct_multiracial", (9,))): o[k] = r(s("b03002", *n), race)
    o["foreign_born_pct"] = r(s("b05002", 13), s("b05002", 1))
    lang = s("c16001", 1); en = s("c16001", 2); o["other_language_pct"] = r(lang - en, lang) if lang and en is not None else None
    o["citizens_18_plus"] = s("b29001", 1); o["veterans_pct"] = r(s("b21001", 2), s("b21001", 1))
    o["bachelors_pct"] = r(s("b15003", 22, 23, 24, 25), s("b15003", 1))
    o["median_household_income"] = (E("b19013") or [None, None])[1] or None; o["poverty_pct"] = r(s("b17001", 2), s("b17001", 1)); o["snap_pct"] = r(s("b22010", 2), s("b22010", 1))
    o["unemployment_5yr"] = r(s("b23025", 5), s("b23025", 3))
    o["median_home_value"] = (E("b25077") or [None, None])[1] or None; o["median_rent"] = (E("b25064") or [None, None])[1] or None
    o["homeowners_pct"] = r(s("b25003", 2), s("b25003", 1)); o["vacant_pct"] = r(s("b25002", 3), s("b25002", 1))
    rb, nc = s("b25070", 1), s("b25070", 11); o["rent_burden_pct"] = r(s("b25070", 7, 8, 9, 10), rb - nc) if rb and nc is not None else None
    o["uninsured_pct"] = r(s("b27010", 17, 33, 50, 66), s("b27010", 1))
    o["home_broadband_pct"] = r(s("b28002", 4), s("b28002", 1)); o["no_internet_pct"] = r(s("b28002", 13), s("b28002", 1))
    w = s("b08301", 1)
    for k, n in (("drive_alone_pct", (3,)), ("carpool_pct", (4,)), ("transit_pct", (10,)), ("walk_bike_pct", (18, 19)), ("work_from_home_pct", (21,))): o[k] = r(s("b08301", *n), w)
    b = E("b08303")
    if b and b[1] and None not in b[1:]: o["commute_minutes"] = sum(v * m for v, m in zip(b[2:], MID)) / b[1]; o["commute_45_plus_pct"] = r(sum(b[11:14]), b[1])
    o["no_vehicle_pct"] = r(s("b08201", 2), s("b08201", 1))
    return o


CATALOG = [   # id, label, topic, unit, decimals
    ("population", "Population", "People", "people", 0), ("population_latest", "Population, newest estimate", "People", "people", 0), ("population_growth_pct", "Population growth since 2020", "People", "percent", 1),
    ("people_per_sq_mi", "People per square mile", "People", "people per square mile", 1), ("median_age", "Median age", "People", "years", 1), ("under_18_pct", "Under 18", "People", "percent", 1), ("over_65_pct", "65 and over", "People", "percent", 1),
    ("pct_latino", "Latino", "People", "percent", 1), ("pct_white", "Non-Hispanic white", "People", "percent", 1), ("pct_black", "Black", "People", "percent", 1), ("pct_asian", "Asian and Pacific Islander", "People", "percent", 1), ("pct_native", "Native American", "People", "percent", 1), ("pct_multiracial", "Two or more races", "People", "percent", 1),
    ("foreign_born_pct", "Born outside the U.S.", "People", "percent", 1), ("other_language_pct", "Speak a language other than English at home (age 5+)", "People", "percent", 1), ("citizens_18_plus", "Citizens 18 and over", "People", "people", 0), ("veterans_pct", "Veterans (adults)", "People", "percent", 1), ("bachelors_pct", "Bachelor's degree or higher (age 25+)", "People", "percent", 1),
    ("median_household_income", "Median household income", "Economy", "dollars", 0), ("poverty_pct", "People below the poverty line", "Economy", "percent", 1), ("snap_pct", "Households using food assistance (SNAP)", "Economy", "percent", 1), ("unemployment_5yr", "Unemployment, five-year average", "Economy", "percent", 1),
    ("unemployment_rate", "Unemployment rate, newest month", "Economy", "percent", 1), ("jobs", "Jobs located in the county", "Economy", "jobs", 0), ("job_growth_pct", "Jobs, change from a year earlier", "Economy", "percent", 1), ("average_weekly_wage", "Average weekly wage", "Economy", "dollars", 0),
    ("home_value", "Typical home value, newest month", "Housing", "dollars", 0), ("rent", "Typical asking rent, newest month", "Housing", "dollars", 0), ("median_home_value", "Median home value (owner estimate)", "Housing", "dollars", 0), ("median_rent", "Median rent paid, with utilities", "Housing", "dollars", 0),
    ("homeowners_pct", "Homes occupied by their owner", "Housing", "percent", 1), ("rent_burden_pct", "Renters paying 30% or more of income", "Housing", "percent", 1), ("vacant_pct", "Homes vacant", "Housing", "percent", 1),
    ("commute_minutes", "Average commute (estimated from time bands)", "Commuting", "minutes", 1), ("commute_45_plus_pct", "Commutes of 45 minutes or more", "Commuting", "percent", 1), ("drive_alone_pct", "Workers who drive alone", "Commuting", "percent", 1), ("carpool_pct", "Workers who carpool", "Commuting", "percent", 1), ("transit_pct", "Workers who take public transit", "Commuting", "percent", 1),
    ("walk_bike_pct", "Workers who walk or bike", "Commuting", "percent", 1), ("work_from_home_pct", "Workers who work from home", "Commuting", "percent", 1), ("no_vehicle_pct", "Households without a car", "Commuting", "percent", 1),
    ("home_broadband_pct", "Households with broadband", "Internet", "percent", 1), ("no_internet_pct", "Households without internet", "Internet", "percent", 1), ("uninsured_pct", "People without health insurance", "Health", "percent", 1),
]
PLACES = {"obesity": "Obesity", "diabetes": "Diabetes", "csmoking": "Current smoking", "depression": "Depression", "casthma": "Asthma", "chd": "Coronary heart disease", "bphigh": "High blood pressure", "disability": "Any disability", "mhlth": "Frequent mental distress", "foodinsecu": "Food insecurity", "checkup": "Routine checkup in the past year", "dental": "Dental visit in the past year"}


def places(abbr):
    cat = get("https://api.us.socrata.com/api/catalog/v1", params={"domains": "data.cdc.gov", "q": "PLACES Census Tract Data GIS Friendly Format", "limit": 60}).json()["results"]
    best = max((int(m.group(1)), x["resource"]["id"]) for x in cat for m in [re.match(r"PLACES: Census Tract Data \(GIS Friendly Format\), (\d{4}) release", x["resource"]["name"])] if m)
    cols = ["tractfips", "totalpopulation", *[f"{k}_crudeprev" for k in PLACES]]; rows = []
    while True:
        r = get(f"https://data.cdc.gov/resource/{best[1]}.json", params={"$select": ",".join(cols), "stateabbr": abbr.upper(), "$limit": 20000, "$offset": len(rows), "$order": "tractfips"}).json(); rows += r
        if len(r) < 20000: break
    print("PLACES", best, len(rows)); return best[0], {r["tractfips"]: r for r in rows}


def bls(series, y0, y1):
    out = {}
    for i in range(0, len(series), 25):
        r = S.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", json={"seriesid": series[i:i + 25], "startyear": str(y0), "endyear": str(y1)}, timeout=90).json()
        if r.get("status") != "REQUEST_SUCCEEDED": print("  ! BLS:", r.get("message")); break
        for s in r["Results"]["series"]: out[s["seriesID"]] = sorted([f"{d['year']}-{d['period'][1:]}", float(d["value"])] for d in s["data"] if d["period"] != "M13" and re.match(r"^-?[\d.]+$", d["value"]))
    return out


quarterly = lambda s: [r for i, r in enumerate(s) if i == len(s) - 1 or r[0][5:7] in ("03", "06", "09", "12")]


key = lambda c: re.sub(r"^0+", "", c) or "At-large"
def plainname(s): return re.sub(r" (County|Municipality|City and Borough|Borough|Census Area)$", "", "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)))


def build(st, cfg, geo, Y, T):
    f = cfg["fips"]; lvls = [l["id"] for l in cfg["levels"]]; V = {i: {x["properties"]["k"]: {} for x in geo["layers"][i]} for i in geo["layers"]}; state = {}; trends = {"co": defaultdict(dict), "city": defaultdict(dict), "state": {}}; period = {}; src = {}; check = {}
    co = {x[2]: None for x in T["b01003"] if x[0] == "050" and x[1] == f}
    fips_co = geo["fips_co"]
    assert set(fips_co) == set(co) and set(fips_co.values()) == set(V["co"]), "county names differ"
    code = {i: "500" if i == "cd" else next(l for l in cfg["levels"] if l["id"] == i)["tiger"] == "sldl" and "620" or "610" for i in lvls if i != "co"}
    geoid = {}
    for i in code:
        for g in T["b01003"]:
            if g[0] == code[i] and g[1] == f and not re.match("Z+$", g[2]): geoid[i, key(g[2])] = g
    tractsum = {}
    def from_tracts(i, k):
        """Add up a district's tracts, weighted by the share of each tract's people living in the district."""
        def E(t):
            if t in MEDIAN:
                if t == "b01002": return None
                c = E({"b19013": "b19001", "b25077": "b25075", "b25064": "b25063"}[t])
                return [None, interp(*{"b19013": (INC, c[2:]), "b25077": (VAL, c[2:]), "b25064": (RENT, c[3:27])}[t])]
            if (i, k, t) not in tractsum:
                tot = None
                for tr, w in geo["tract"][i][k].items():
                    v = T[t].get(("140", f, tr[2:]))
                    if v: tot = [a + w * (b or 0) for a, b in zip(tot, [0] + v[1:])] if tot else [w * (b or 0) for b in [0] + v[1:]]
                tractsum[i, k, t] = tot
            return tractsum[i, k, t]
        return E
    for i in V:
        for x in geo["layers"][i]:
            k = x["properties"]["k"]
            if i == "co": g = ("050", f, next(c for c, n in fips_co.items() if n == k))
            elif i == "city": g = ("160", f, x["properties"]["g"][2:])
            else: g = geoid.get((i, k))
            redrawn = i == "cd" and cfg.get("cd_redrawn")
            V[i][k] = person(from_tracts(i, k) if redrawn else lambda t: T[t].get(g))
            if not redrawn and i not in ("co", "city"): assert V[i][k]["population"], (i, k, g)
            if V[i][k]["population"]: V[i][k]["people_per_sq_mi"] = V[i][k]["population"] / x["properties"]["sqmi"]
    # how close the tract method comes, measured on districts the Census does publish
    test = next(i for i in lvls if i not in ("co", "cd"))
    for m in ("population", "median_household_income", "pct_latino", "poverty_pct", "median_home_value", "median_rent"):
        d = []
        for k in V[test]:
            a, b = person(from_tracts(test, k)).get(m), V[test][k].get(m)
            if a and b: d.append(abs(a - b) if m.endswith("pct") or m.startswith("pct") else 100 * abs(a / b - 1))
        d.sort(); check[m] = [round(d[len(d) // 2], 2), round(d[-1], 2)]
    state.update(person(lambda t: T[t].get(("040", f, "")))); state["people_per_sq_mi"] = state["population"] / sum(x["properties"]["sqmi"] for x in geo["layers"]["co"])
    for id_, *_ in CATALOG: period[id_] = f"{Y - 4}-{Y}"; src[id_] = SRC

    # population estimates
    rows = list(csv.DictReader(io.StringIO(get("https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/counties/totals/co-est2025-alldata.csv").content.decode("latin-1"))))
    sub = list(csv.DictReader(io.StringIO(get(f"https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/cities/totals/sub-est2025_{int(f)}.csv").content.decode("latin-1"))))
    def pep(rec, r, tr):
        rec["population_latest"] = num(r["POPESTIMATE2025"]); rec["population_growth_pct"] = 100 * (num(r["POPESTIMATE2025"]) / num(r["ESTIMATESBASE2020"]) - 1) if num(r["ESTIMATESBASE2020"]) else None
        tr["population_latest"] = [[str(y), num(r[f"POPESTIMATE{y}"])] for y in range(2020, 2026)]
    for r in rows:
        if r["STATE"].zfill(2) == f:
            if r["SUMLEV"] in ("40", "040"): pep(state, r, trends["state"])
            elif r["COUNTY"].zfill(3) in fips_co: n = fips_co[r["COUNTY"].zfill(3)]; pep(V["co"][n], r, trends["co"][n])
    pg = {x["properties"]["g"][2:]: x["properties"]["k"] for x in geo["layers"]["city"]}
    for r in sub:
        if r["SUMLEV"] in ("162", "0162") and r["PLACE"].zfill(5) in pg: n = pg[r["PLACE"].zfill(5)]; pep(V["city"][n], r, trends["city"][n])
    for i in ("population_latest", "population_growth_pct"): period[i] = "July 2025" if i.endswith("latest") else "April 2020 to July 2025"; src[i] = "U.S. Census Bureau, Population Estimates"

    # unemployment and jobs
    ids = {f"LAUCN{f}{c}0000000003": n for c, n in fips_co.items()}; L = bls([f"LASST{f}0000000000003", *ids], 2017, 2026)
    if L:
        for s, d in L.items():
            if not d: continue
            rec, tr = (V["co"][ids[s]], trends["co"][ids[s]]) if s in ids else (state, trends["state"]); rec["unemployment_rate"] = d[-1][1]; tr["unemployment_rate"] = quarterly(d)
        period["unemployment_rate"] = max(d[-1][0] for s, d in L.items() if d and s in ids); src["unemployment_rate"] = "Bureau of Labor Statistics, Local Area Unemployment Statistics"
    q = None
    for y, qq in ((2026, 3), (2026, 2), (2026, 1), (2025, 4)):
        try: get(f"https://data.bls.gov/cew/data/api/{y}/{qq}/area/{f}000.csv", tries=1); q = (y, qq); break
        except RuntimeError: pass
    if q:
        for c, n in [("000", None), *fips_co.items()]:
            try: r = next(r for r in csv.DictReader(io.StringIO(get(f"https://data.bls.gov/cew/data/api/{q[0]}/{q[1]}/area/{f}{c}.csv").text)) if r["own_code"] == "0" and r["industry_code"] == "10")
            except (RuntimeError, StopIteration): continue
            rec = V["co"][n] if n else state
            if num(r["month3_emplvl"]): rec.update(jobs=num(r["month3_emplvl"]), average_weekly_wage=num(r["avg_wkly_wage"]), job_growth_pct=float(r["oty_month3_emplvl_pct_chg"]))
        for i in ("jobs", "average_weekly_wage", "job_growth_pct"): period[i] = f"{q[0]} Q{q[1]}"; src[i] = "Bureau of Labor Statistics, QCEW"

    # Zillow
    abbr = st.upper(); plain = {lv: {plainname(k): k for k in V[lv]} for lv in ("co", "city")}
    for i, kind, file in (("home_value", "zhvi", "zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month"), ("rent", "zori", "zori_uc_sfrcondomfr_sm_month")):
        for lv, area in (("co", "County"), ("city", "City"), ("state", "State")):
            try: p = cached(f"https://files.zillowstatic.com/research/public_csvs/{kind}/{area}_{file}.csv")
            except RuntimeError as e: print("  !", e); continue
            for r in csv.DictReader(open(p, encoding="utf-8")):
                if lv == "state": n = r["RegionName"] if r["RegionName"] == cfg["name"] else None
                else: n = plain[lv].get(plainname(r["RegionName"])) if r.get("State") == abbr else None
                if not n or (lv != "state" and n not in V[lv]) or (lv == "city" and i in V[lv][n]): continue
                s = [[c[:7], round(float(v))] for c, v in r.items() if re.match(r"\d{4}-\d\d-\d\d$", c) and v and c >= "2015"]
                if not s: continue
                rec, tr = (state, trends["state"]) if lv == "state" else (V[lv][n], trends[lv][n]); rec[i] = s[-1][1]; tr[i] = quarterly(s); period[i] = max(period[i] if re.match(r"20\d\d-\d\d$", period[i]) and len(period[i]) == 7 else "", s[-1][0])
        src[i] = "Zillow Research"

    # CDC PLACES, from tracts
    cat = list(CATALOG); rel, P = places(st)
    for m, lab in PLACES.items():
        id_ = f"health_{ {'csmoking': 'smoking', 'casthma': 'asthma', 'chd': 'heart_disease', 'bphigh': 'high_blood_pressure', 'mhlth': 'mental_distress', 'foodinsecu': 'food_insecurity'}.get(m, m)}_pct"; got = False
        def avg(ws):
            a = b = 0
            for tr, w in ws:
                r = P.get(tr); v = r and r.get(f"{m}_crudeprev")
                if v: n = w * float(r["totalpopulation"]); a += n * float(v); b += n
            return a / b if b else None
        for i in lvls:
            for k in V[i]:
                v = avg(geo["tract"][i][k].items()); V[i][k][id_] = v; got = got or v is not None
        state[id_] = avg((t, 1) for t in P)
        if got: cat.append((id_, lab, "Health", "percent of adults", 1)); period[id_] = f"{rel} release"; src[id_] = "CDC PLACES, modeled estimates"
    return cat, V, state, trends, period, src, check
