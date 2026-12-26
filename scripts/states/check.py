"""Check the built state files: counts, totals and names that should agree. python scripts/states/check.py [ca or wa]"""
import json, re, sys
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, str(Path(__file__).parent))
from config import STATES
ROOT = Path(__file__).resolve().parents[2]; bad = 0
OFFICIAL = {   # certified statewide totals, typed in from the states' own summaries
    "ca": {"pres24": [9276179, 6081697]}, "or": {"pres24": [1240600, 919480], "gov26": [1062797, 869594], "sen26": [1151954, 762718]},
    "wa": {"pres24": [2245849, 1530923], "gov24": [2143368, 1709818], "il26-638": [1784160, 1407284]}}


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
            ok(keys == set(M["districts"][i]), i, "every district has a member"); a = [val(i, k, "population") for k in keys]; ok(max(a) / min(a) < 1.25, i, "district sizes", round(min(a)), round(max(a)))
            ok(all(k in E["races"][i] for k in keys) or i == "upper", i, "2026 races", len(E["races"][i]))
    for c in E["contests"]:
        co = [sum(v[j] for v in c["v"]["co"].values()) for j in range(2)]; o = OFFICIAL[st].get(c["id"])
        if o: ok(all(abs(a - b) <= max(3, b * .0001) for a, b in zip(co, o)), c["id"], "county total against the certified total", co, o)
        for lv, v in c["v"].items():
            if lv == "co" or len(v) < next(l["n"] for l in cfg["levels"] if l["id"] == lv): continue
            t = [sum(x[j] for x in v.values()) for j in range(2)]; ok(all(abs(a / b - 1) < .006 for a, b in zip(t, co)), c["id"], lv, "adds up to the counties", t, co)
    if st == "ca":   # the Legislature elected in November is already seated, so names must agree
        last = lambda s: re.sub(r"[^a-z]", "", s.lower().split()[-1])
        for lv in ("lower", "upper"):
            miss = [(k, L[0]["c"][0][0], M["districts"][lv][k][0]["name"]) for k, L in E["races"][lv].items() if last(L[0]["c"][0][0]) != last(M["districts"][lv][k][0]["name"]) or L[0]["c"][0][1] != M["districts"][lv][k][0]["party"]]
            ok(len(miss) <= 3, lv, "winners who aren't the sitting member (names to look at):", miss)
    for i in range(len(ids)):   # percentages in range
        for lv, L in S["values"].items():
            for k, v in L.items():
                if S["catalog"][i]["unit"].startswith("percent") and "growth" not in ids[i] and v[i] is not None and not 0 <= v[i] <= 100: ok(ids[i] == "turnout_2024_pct" and v[i] < 110, lv, k, ids[i], v[i])
    for lv in ("lower", "cd"):
        w = [L for L in O[lv].items() if abs(sum(s for _, s in L[1]["co"]) - 1) > .02]; ok(not w, lv, "county shares add to 100%", w[:2])
print("problems:", bad); sys.exit(bool(bad))
