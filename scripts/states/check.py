"""Check the built state files: counts, totals and names that should agree. python scripts/states/check.py [ca or wa]"""
import json, re, sys
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, str(Path(__file__).parent))
from config import STATES
ROOT = Path(__file__).resolve().parents[2]; bad = 0
OFFICIAL = {   # certified statewide totals, typed in from the states' own summaries. Precinct files hide a few votes in tiny precincts, so some get a wider margin
    "ca": {"pres24": [9276179, 6081697]}, "or": {"pres24": [1240600, 919480], "gov26": [1062797, 869594], "sen26": [1151954, 762718]},
    "az": {"pres24": [1582860, 1770242]}, "nv": {"pres24": [705197, 751205]}, "ut": {"pres24": [562566, 883818], "amend_a": [617899, 395129], "amend_b": [394112, 628133]}, "id": {"pres24": [274972, 605246], "hjr6": [449061, 262276]}, "mt": {"pres24": [231906, 352079]},
    "wy": {"pres24": [69527, 192633], "prop1": [80047, 105209]}, "co": {"pres24": [1728159, 1377441], "prop133": [1641894, 1000750]}, "nm": {"pres24": [478802, 423391]}, "ak": {"pres24": [140026, 184458], "bm2": [127090, 148104], "bm3": [188132, 87599]}, "hi": {"pres24": [313044, 193661], "gov26": [279445, 105258]},
    "wa": {"pres24": [2245849, 1530923], "gov24": [2143368, 1709818], "il26-638": [1784160, 1407284]}}


SEATS = {"mt": "56R 44D", "co": "49D 16R", "wy": "55R 7D", "nv": "32D 10R", "ut": "45R 28D 2I", "nm": "47D 23R", "id": "84R 21D"}   # House seats (Idaho: both chambers) won in November 2026, from news and MultiState counts


def ok(c, *m):
    global bad
    if not c: bad += 1
    print("ok  " if c else "BAD ", *m)


for st in sys.argv[1:] or [s for s in STATES if (ROOT / "states" / s / "data/stats.json").exists()]:
    cfg = STATES[st]; d = ROOT / "states" / st / "data"; J = lambda n: json.load(open(d / f"{n}.json", encoding="utf-8")); S, E, M, O, T = map(J, ("stats", "elections", "members", "overlap", "trends")); ids = [c["id"] for c in S["catalog"]]; ix = {i: n for n, i in enumerate(ids)}
    print("==", cfg["name"], len(ids), "statistics"); val = lambda lv, k, i: S["values"][lv][k][ix[i]]
    for l in cfg["levels"]:
        i = l["id"]; g = J(f"geo_{i}")["features"]; keys = {f["properties"]["k"] for f in g}
        ok(len(g) == l["n"] and keys == set(S["values"][i]), i, len(g)); tot = sum(val(i, k, "population") for k in keys)
        ok(abs(tot / S["state"]["population"] - 1) < .0005, i, "population adds up", round(tot), S["state"]["population"])
        if i != "co":
            gone = keys - set(M["districts"][i]); ok(set(M["districts"][i]) <= keys and len(gone) <= 1, i, "members, vacant:", gone or "none"); a = [val(i, k, "population") for k in keys]; lim = 2.2 if st == "hi" else 1.6; ok(max(a) / min(a) < lim, i, "district sizes", round(min(a)), round(max(a)))   # Hawaii leaves nonresident military and students out when it draws districts
            miss = [k for k in keys if k not in E["races"].get(i, {})]; ok(not miss or i == "upper" or st in ("hi", "az"), i, "2026 races", len(keys) - len(miss), "without:", miss[:8])
    for c in E["contests"]:
        co = [sum(v[j] for v in c["v"]["co"].values()) for j in range(2)] if "co" in c["v"] else c["total"][:2]; o = OFFICIAL[st].get(c["id"])
        if o: ok(all(abs(a - b) <= max(3, b * (.0006 if st in ("nv", "ut", "mt", "nm", "az") else .0001)) for a, b in zip(co, o)), c["id"], "county total against the certified total", co, o)
        for lv, v in c["v"].items():
            ok(set(v) <= set(S["values"][lv]), c["id"], lv, "known places", set(v) - set(S["values"][lv]))
            if lv == "co" or len(v) < next(l["n"] for l in cfg["levels"] if l["id"] == lv): continue
            t = [sum(x[j] for x in v.values()) for j in range(2)]; ok(all(abs(a / b - 1) < .006 for a, b in zip(t, co)), c["id"], lv, "adds up to the counties", t, co)
    if st == "ca":   # the Legislature elected in November is already seated, so names must agree
        last = lambda s: re.sub(r"[^a-z]", "", s.lower().split()[-1])
        for lv in ("lower", "upper"):
            miss = [(k, L[0]["c"][0][0], M["districts"][lv][k][0]["name"]) for k, L in E["races"][lv].items() if last(L[0]["c"][0][0]) != last(M["districts"][lv][k][0]["name"]) or L[0]["c"][0][1] != M["districts"][lv][k][0]["party"]]
            ok(len(miss) <= 3, lv, "winners who aren't the sitting member (names to look at):", miss)
    if st in SEATS:
        w = {}
        for r in [r for L in E["races"]["lower"].values() for r in L]: p = r["c"][r.get("w", 0)][1]; w[p] = w.get(p, 0) + 1
        ok(w == {x[-1]: int(x[:-1]) for x in SEATS[st].split()}, "House seats won", w, "reported", SEATS[st])
    junk = [(lv, k, x) for lv, d in E["races"].items() for k, L in d.items() for r in L for x in r["c"] if re.search(r"\b(total|cast|votes|blank)\b", x[0], re.I) or (not x[1] and x == r["c"][r.get("w", 0)])]; ok(not junk, "winners have names and parties", junk[:4])
    for i in range(len(ids)):   # percentages in range
        for lv, L in S["values"].items():
            for k, v in L.items():
                if S["catalog"][i]["unit"].startswith("percent") and "growth" not in ids[i] and v[i] is not None and not 0 <= v[i] <= 100: ok(ids[i] == "turnout_2024_pct" and v[i] < 110, lv, k, ids[i], v[i])
    for lv in ("lower", "cd"):
        w = [L for L in O[lv].items() if abs(sum(s for _, s in L[1]["co"]) - 1) > .02]; ok(not w, lv, "county shares add to 100%", w[:2])
w = ROOT / "states/west/data"
if (w / "stats.json").exists() and not sys.argv[1:]:   # the whole West against the states it's made of
    J = lambda n: json.load(open(w / f"{n}.json", encoding="utf-8")); S = J("stats"); ix = {c["id"]: i for i, c in enumerate(S["catalog"])}; p = ix["population_latest"]; tot = sum(v[p] for v in S["values"]["st"].values()); print("== The West", len(ix), "statistics", {l: len(v) for l, v in S["values"].items()})
    ok(len(S["values"]["st"]) == 13 and tot == S["state"]["population_latest"], "13 states, population", tot); ok(abs(sum(v[p] or 0 for v in S["values"]["co"].values()) - tot) < 50, "counties add up to the states"); ok(len(S["values"]["cd"]) == sum(l["n"] for c in STATES.values() for l in c["levels"] if l["id"] == "cd"), "congressional districts", len(S["values"]["cd"]))
    for l in S["values"]: ok({f["properties"]["k"] for f in J(f"geo_{l}")["features"]} == set(S["values"][l]), l, "outlines match")
for f in sorted(ROOT.glob("states/*/data/env.json")):
    e = json.load(open(f)); bad_ = [(l, k, v) for l, d in e["drought"]["places"].items() for k, v in d.items() if any(a < b - .2 for a, b in zip(v, v[1:])) or not 0 <= v[0] <= 100]; ok(not bad_, f.parts[-3], "drought shares", e["drought"]["date"], bad_[:2])
for f in sorted(ROOT.glob("states/*/data/local.json")):
    st = f.parts[-3]; e = json.load(open(f)); S = json.load(open(f.with_name("stats.json"))); g = e["ids"]; ok(len(g) == 6, st, "local figures", g)
    ok(all(set(e["values"][lv]) == set(S["values"][lv]) for lv in e["values"]) if st != "west" else len(e["values"]["st"]) == 13, st, "local places match")
    if st == "west": continue
    i = g.index("students"); t = e["state"]["students"]; c = sum(v[i] or 0 for v in e["values"]["co"].values()); ok(t > 5e4 and .985 < c / t <= 1.002, st, "students by county add up", c, t); r = e["state"]; ok(9 < r["students_per_teacher"] < 26 and 4 < r["road_death_rate"] < 30 and 4e4 < r["reported_income"] < 2.5e5, st, "state figures", r)
    ok(f.with_name("schools.json").stat().st_size < 1.6e6 and f.with_name("spots.json").stat().st_size < 6e5, st, "file sizes")
for f in sorted(ROOT.glob("states/*/data/depth.json")):
    st = f.parts[-3]; e = json.load(open(f)); S = json.load(open(f.with_name("stats.json"))); ok(all(set(e["values"][lv]) == set(S["values"][lv]) for lv in e["values"]), st, "in-depth places match")
    if "voters" in e: t = sum(e["voters"]["state"]); c = sum(map(sum, e["voters"]["co"].values())); ok(abs(c - t) < 50 and .6 < t / S["state"]["citizens_18_plus"] < 1.15, st, "registered voters", t, c, e["voters_as_of"])
    if "turnout" in e: ok(all(0 < a <= 1.05 * b for lv, L in e["turnout"].items() if lv != "state" for a, b in L.values()), st, "turnout", e["turnout"]["state"])
    h = json.load(open(f.with_name("hearings.json"))); ok(len(h["committees"]["lower"]) > 40 and all(len(x["d"]) == 10 and x["url"].startswith("https://") for x in h["list"]), st, "hearings", len(h["list"]), "committees", h["session"])
print("problems:", bad); sys.exit(bool(bad))
