"""Build the national map's data: python scripts/us/build.py

us/tiles/<level>.pmtiles        outlines, read a few kilobytes at a time
us/data/<level>/index.json      names, centers, extents (one row per place; the row number is the shape's id in the tiles)
us/data/<level>/<stat>.bin      one statistic for every place: little-endian 32-bit floats in row order, NaN where there is no figure
us/data/<level>/rows/<ST>.json  every statistic for one state's places, with national ranks, read when a place is opened
us/data/members/<ST>.json       who holds each seat
us/data/catalog.json            levels, states, statistics and national figures"""
import csv, datetime, io, json, math, re, shutil, struct, sys
from collections import defaultdict
sys.dont_write_bytecode = True
from common import *
from util import cached, get, num, S
import stats as ST, shapes, people

KIND = {"010": "us", "040": "st", "050": "co", "500": "cd", "610": "upper", "620": "lower", "160": "city", "140": "tract"}


def acs():
    y = ST.acs_year(); T = {}; rx = re.compile(r"^(010|040|050|500|610|620|160|140)(?:\w{2}00)US(\w*)$")
    for t in ST.TABLES:
        d = T[t] = {}
        with open(cached(ST.ACS.format(y=y, t=t)), encoding="latin-1") as f:
            head = f.readline().strip().split("|"); e = [i for i, h in enumerate(head) if re.search(r"_E\d+$", h)]
            for line in f:
                m = rx.match(line[:line.index("|")])
                if not m or m.group(2)[:2] not in STATES and m.group(1) != "010": continue
                c = line.rstrip("\n").split("|"); k = KIND[m.group(1)]; g = m.group(2)
                d[k, tract(g) if k == "tract" else g] = [None] + [None if c[i] == "" or c[i].startswith("-") else float(c[i]) for i in e]
    return y, T


def main():
    Y, T = acs(); print("ACS", Y, flush=True)
    idx, w, over, changed = shapes.build(lambda lv, g: (T["b01003"].get((lv, g)) or [0, 0])[1])
    lv_ = [l[0] for l in LEVELS]; V = {lv: {g: {} for g in idx[lv]["g"]} for lv in lv_}; us = ST.person(lambda t: T[t].get(("us", ""))); period = {}; src = {}
    def tracts(lv, k):
        memo = {}
        def E(t):
            if t in ST.MEDIAN:
                if t == "b01002": return None
                c = E({"b19013": "b19001", "b25077": "b25075", "b25064": "b25063"}[t]); return [None, ST.interp(*{"b19013": (ST.INC, c[2:]), "b25077": (ST.VAL, c[2:]), "b25064": (ST.RENT, c[3:27])}[t])] if c else None
            if t not in memo:
                tot = None
                for tr, x in w[lv][k].items():
                    v = T[t].get(("tract", tr))
                    if v: tot = [a + x * (b or 0) for a, b in zip(tot, [0] + v[1:])] if tot else [x * (b or 0) for b in [0] + v[1:]]
                memo[t] = tot
            return memo[t]
        return E
    # the tract method, tested on districts that kept their lines
    chk = defaultdict(list)
    for k in list(V["cd"])[::6]:
        if k not in changed["cd"]:
            a, b = ST.person(tracts("cd", k)), ST.person(lambda t: T[t].get(("cd", k)))
            for m in ("population", "median_household_income"): chk[m].append(100 * abs(a[m] / b[m] - 1))
    print("tract method, median and worst % off", {m: (round(sorted(L)[len(L) // 2], 2), round(max(L), 2)) for m, L in chk.items()}, flush=True)
    for lv in lv_:
        for i, g in enumerate(idx[lv]["g"]):
            r = V[lv][g] = ST.person(tracts(lv, g) if g in changed.get(lv, ()) or lv in changed and ("b01003" and (lv, g) not in T["b01003"]) else lambda t: T[t].get((lv, g)))
            if r.get("population") and idx[lv]["sqmi"][i]: r["people_per_sq_mi"] = r["population"] / idx[lv]["sqmi"][i]
    us["people_per_sq_mi"] = us["population"] / sum(idx["st"]["sqmi"]); cat = {c[0]: c for c in ST.CATALOG}
    for i in cat: period[i] = f"{Y - 4}-{Y}"; src[i] = ST.SRC

    B = "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/"
    def pep(r, o): o["population_latest"] = num(r["POPESTIMATE2025"]); o["_base"] = num(r["ESTIMATESBASE2020"]); o["population_growth_pct"] = 100 * (o["population_latest"] / o["_base"] - 1) if o["_base"] else None
    for r in csv.DictReader(io.StringIO(cached(B + "counties/totals/co-est2025-alldata.csv").read_bytes().decode("latin-1"))):
        g = r["STATE"].zfill(2) + ("" if r["SUMLEV"].lstrip("0") == "40" else r["COUNTY"].zfill(3)); lv = "st" if len(g) == 2 else "co"
        if g in V[lv]: pep(r, V[lv][g])
    for r in csv.DictReader(io.StringIO(cached(B + "cities/totals/sub-est2025.csv").read_bytes().decode("latin-1"))):
        g = r["STATE"].zfill(2) + r["PLACE"].zfill(5)
        if r["SUMLEV"].lstrip("0") == "162" and g in V["city"]: pep(r, V["city"][g])
    us["population_latest"] = sum(r["population_latest"] for r in V["st"].values()); us["population_growth_pct"] = 100 * (us["population_latest"] / sum(r["_base"] for r in V["st"].values()) - 1)
    period.update(population_latest="July 2025", population_growth_pct="April 2020 to July 2025"); src.update(population_latest="U.S. Census Bureau, Population Estimates", population_growth_pct="U.S. Census Bureau, Population Estimates")

    L = ST.bls(["LNS14000000"] + [f"LASST{f}0000000000003" for f in STATES], 2026, 2026)   # counties would take more requests than the service allows
    for s, d in L.items():
        if d: (us if s == "LNS14000000" else V["st"][s[5:7]])["unemployment_rate"] = d[-1][1]
    if L: period["unemployment_rate"] = max(d[-1][0] for s, d in L.items() if d and s != "LNS14000000"); src["unemployment_rate"] = "Bureau of Labor Statistics, Local Area Unemployment Statistics"
    for y, q in ((2026, 4), (2026, 3), (2026, 2), (2026, 1), (2025, 4)):
        try: t = get(f"https://data.bls.gov/cew/data/api/{y}/{q}/industry/10.csv", tries=1).text
        except RuntimeError: continue
        for r in csv.DictReader(io.StringIO(t)):
            a = r["area_fips"]; o = us if a == "US000" else V["st"].get(a[:2]) if a[2:] == "000" else V["co"].get(a)
            if r["own_code"] == "0" and o is not None and num(r["month3_emplvl"]): o.update(jobs=num(r["month3_emplvl"]), average_weekly_wage=num(r["avg_wkly_wage"]), job_growth_pct=float(r["oty_month3_emplvl_pct_chg"]))
        for i in ("jobs", "average_weekly_wage", "job_growth_pct"): period[i] = f"{y} Q{q}"; src[i] = "Bureau of Labor Statistics, QCEW"
        break
    byname = {(STATES[g[:2]][0], ST.plainname(re.sub(r" \(.*\)$", "", n))): g for g, n in zip(idx["city"]["g"], idx["city"]["n"])}; stname = {n: f for f, (_, n) in STATES.items()}
    for i, kind, file in (("home_value", "zhvi", "zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month"), ("rent", "zori", "zori_uc_sfrcondomfr_sm_month")):
        last = ""
        for lv, area in (("us", "Metro"), ("st", "State"), ("co", "County"), ("city", "City")):
            try: p = cached(f"https://files.zillowstatic.com/research/public_csvs/{kind}/{area}_{file}.csv")
            except RuntimeError as e: print("  !", e); continue
            for r in csv.DictReader(open(p, encoding="utf-8")):
                o = us if lv == "us" and r["RegionName"] == "United States" else V["st"].get(stname.get(r["RegionName"])) if lv == "st" else V["co"].get(r["StateCodeFIPS"].zfill(2) + r["MunicipalCodeFIPS"].zfill(3)) if lv == "co" else V["city"].get(byname.get((r["State"], ST.plainname(r["RegionName"])))) if lv == "city" else None
                if o is None or i in o: continue
                m = max(c for c in r if re.match(r"\d{4}-\d\d-\d\d$", c))
                if r[m]: o[i] = float(r[m]); last = max(last, m[:7])
        period[i] = last; src[i] = "Zillow Research"

    cs = get("https://api.us.socrata.com/api/catalog/v1", params={"domains": "data.cdc.gov", "q": "PLACES Census Tract Data GIS Friendly Format", "limit": 60}).json()["results"]
    rel, ds = max((int(m.group(1)), x["resource"]["id"]) for x in cs for m in [re.match(r"PLACES: Census Tract Data \(GIS Friendly Format\), (\d{4}) release", x["resource"]["name"])] if m); P = {}; off = 0
    while True:
        R = get(f"https://data.cdc.gov/resource/{ds}.json", params={"$select": ",".join(["tractfips", "totalpopulation", *[f"{k}_crudeprev" for k in ST.PLACES]]), "$limit": 20000, "$offset": off, "$order": "tractfips"}).json(); off += len(R); P.update({tract(r["tractfips"].zfill(11)): r for r in R if r["tractfips"].zfill(11)[:2] in STATES})
        if len(R) < 20000: break
    bs = defaultdict(list); [bs[t[:2]].append((t, 1)) for t in P]
    for m, lab in ST.PLACES.items():
        i = f"health_{ {'csmoking': 'smoking', 'casthma': 'asthma', 'chd': 'heart_disease', 'bphigh': 'high_blood_pressure', 'mhlth': 'mental_distress', 'foodinsecu': 'food_insecurity'}.get(m, m)}_pct"
        val = {t: (int(float(r["totalpopulation"])), float(r[f"{m}_crudeprev"])) for t, r in P.items() if r.get(f"{m}_crudeprev")}
        def avg(L):   # shown only where most of the people live in tracts with a figure
            a = b = c = 0
            for t, x in L:
                if t in P: c += x * float(P[t]["totalpopulation"])
                if t in val: a += x * val[t][0] * val[t][1]; b += x * val[t][0]
            return a / b if b and b > .6 * c else None
        for f in STATES: V["st"][f][i] = avg(bs[f])
        for lv in w:
            for k in V[lv]: V[lv][k][i] = avg(w[lv][k].items())
        us[i] = avg((t, 1) for t in P)
        if any(V[lv][k][i] is not None for lv in w for k in V[lv]): cat[i] = (i, lab, "Health", "percent of adults", 1); period[i] = f"{rel} release"; src[i] = "CDC PLACES, modeled estimates"

    votes = {"st": {}, "co": {}}; tot = [0, 0, 0]
    for r in csv.DictReader(io.StringIO(get("https://raw.githubusercontent.com/tonmcg/US_County_Level_Election_Results_08-24/master/2024_US_County_Level_Presidential_Results.csv").text)):
        g = r["county_fips"].zfill(5); d, p, t = (round(float(r[c])) for c in ("votes_dem", "votes_gop", "total_votes")); v = [d, p, t - d - p]; o = votes["st"].setdefault(g[:2], [0, 0, 0])
        if g[:2] not in STATES: continue
        for j in range(3): o[j] += v[j]; tot[j] += v[j]
        if g in V["co"] and g[:2] != "02": votes["co"][g] = v
    for d in sorted((ROOT / "states").glob("*/data/elections.json")):   # certified figures where this project has them
        c = json.load(open(d.parent / "config.json")); e = next((x for x in json.load(open(d))["contests"] if x["id"] == "pres24"), None)
        if "fips" not in c or not e: continue
        f = c["fips"]
        if c["id"] in ("az", "nv", "ut", "mt", "nm"): continue   # there the county file already matches the certified count, and precinct files leave out a few hidden votes
        a = [e["total"][0], e["total"][1], sum(e["total"][2:])]; b = votes["st"][f]; print(f"  2024 votes {c['id']}: ours {a} county file {b} largest gap {max(abs(x - y) for x, y in zip(a, b)) / sum(a):.2%}")
        for j in range(3): tot[j] += a[j] - b[j]
        votes["st"][f] = a; full = {v: k for k, v in c.get("full", {}).items()}
        for g, n in zip(idx["co"]["g"], idx["co"]["n"]):
            if g[:2] == f: k = full.get(n, re.sub(r" County$", "", n)); x = e["v"].get("co", {}).get(k); votes["co"][g] = [x[0], x[1], sum(x[2:])] if x else votes["co"].get(g)
    for lv in votes:
        for g, v in votes[lv].items():
            if v and sum(v) and g in V[lv]: V[lv][g]["margin_pres24"] = 100 * (v[0] - v[1]) / sum(v); V[lv][g]["_votes"] = v
    us["margin_pres24"] = 100 * (tot[0] - tot[1]) / sum(tot); cat["margin_pres24"] = ("margin_pres24", "President 2024, margin", "Voting", "margin", 1); period["margin_pres24"] = "November 2024"; src["margin_pres24"] = "County results compiled by Tony McGovern; certified state results in the West"

    M = people.build(idx, changed)
    for lv in ("cd", "upper", "lower"):   # the party holding each seat; districts that elect several members count the majority
        for g in V[lv]:
            L = [m["party"] for m in M[STATES[g[:2]][0]][lv].get(g, [])]; d, r = L.count("D"), L.count("R")
            if L: V[lv][g]["seat"] = 1 if d > len(L) / 2 else 0 if r > len(L) / 2 else 2
    cat["seat"] = ("seat", "Party holding the seat", "Voting", "party", 0); period["seat"] = "Members listed " + datetime.date.today().strftime("%B %-d, %Y"); src["seat"] = "Open States; congress-legislators project"
    # write
    shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True); dump = lambda p, d: (p.parent.mkdir(parents=True, exist_ok=True), json.dump(d, open(p, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False))
    ids = [i for i in cat if i in us or any(r.get(i) is not None for lv in lv_ for r in V[lv].values())]; rnd = lambda v, i: None if v is None or not math.isfinite(v) else round(v, cat[i][4]) if cat[i][4] else round(v); has = defaultdict(list)
    for lv in lv_:
        K = idx[lv]["g"]; C = {i: [rnd(V[lv][g].get(i), i) for g in K] for i in ids}; rank = {}; (OUT / lv).mkdir()
        for i, c in C.items():
            s = sorted((v for v in c if v is not None), reverse=True)
            if not s: continue
            has[i].append(lv); first = {}; [first.setdefault(v, n + 1) for n, v in enumerate(s)]; rank[i] = ([first.get(v) for v in c], len(s))
            (OUT / lv / f"{i}.bin").write_bytes(struct.pack(f"<{len(c)}f", *(math.nan if v is None else v for v in c)))
        dump(OUT / lv / "index.json", {**{k: idx[lv][k] for k in ("g", "n", "lon", "lat", "box", "sqmi")}, **({"new": [n for n, g in enumerate(K) if g in changed[lv]]} if lv in changed else {})})
        cols = [i for i in ids if i in rank]
        for f, (a, _) in STATES.items():
            R = {g: {"v": [C[i][n] for i in cols], "r": [rank[i][0][n] for i in cols], **({"votes": V[lv][g]["_votes"]} if "_votes" in V[lv][g] else {}), **({"in": over[lv][g]} if lv in over else {})} for n, g in enumerate(K) if g[:2] == f}
            if R: dump(OUT / lv / "rows" / f"{a}.json", {"cols": cols, "of": [rank[i][1] for i in cols], "rows": R})
    [dump(OUT / "members" / f"{a}.json", m) for a, m in M.items()]
    dump(OUT / "catalog.json", {"generated": datetime.date.today().isoformat(), "levels": [{"id": l[0], "button": l[1], "name": l[2], "plural": l[3], "z": l[4], "n": len(idx[l[0]]["g"])} for l in LEVELS], "states": {f: list(x) for f, x in STATES.items()}, "us": {i: rnd(us.get(i), i) for i in ids}, "votes": tot,
         "stats": [{"id": i, "label": cat[i][1], "topic": cat[i][2], "unit": cat[i][3], "dec": cat[i][4], "period": period[i], "source": src[i], "in": has[i]} for i in ids if has[i]], "seats": people.seats(M)})
    print("places", {lv: len(V[lv]) for lv in lv_}, "statistics", len(ids))


if __name__ == "__main__": main()
