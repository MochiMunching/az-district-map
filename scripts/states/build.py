"""Build the data files for the multi-state map: python scripts/states/build.py ca or wa

Writes states/<state>/data/: geo_*.json, overlap.json, stats.json, trends.json, elections.json, members.json and csv/*.csv."""
import csv, datetime, json, shutil, sys
from pathlib import Path
import requests, io
sys.path.insert(0, str(Path(__file__).parent))
import elections, geo, members, stats
from config import STATES
from util import ROOT

dump = lambda p, d: json.dump(d, open(p, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)


def one(st, Y, T):
    cfg = STATES[st]; out = ROOT / "states" / st / "data"; out.mkdir(parents=True, exist_ok=True); print("==", cfg["name"], flush=True)
    G = geo.build(st, cfg, out); G["names"] = {i: {x["properties"]["k"] for x in L} for i, L in G["layers"].items()}
    cat, V, state, trends, period, src, check = stats.build(st, cfg, G, Y, T); 
    print("  tract method against published figures (median, worst):", check, flush=True)
    con, races, reg, esrc = elections.build(st, cfg, G); elections.history(st, cfg, G, V, trends, con)
    def add(id_, label, unit, per, s, vals, dec=1):
        cat.append((id_, label, "Voting", unit, dec)); period[id_] = per; src[id_] = s
        for i, d in vals.items():
            for k, v in d.items():
                if i == "state": state[id_] = v
                else: V[i][k][id_] = v
    tot = lambda d: [sum(x) for x in zip(*d.values())]
    for c in con:
        w = {**c["v"]}; both = {**w, "state": {"": c.get("total") or tot(c["v"]["co"])}}; s = esrc[0][0] if c["year"] == 2026 or st == "wa" else esrc[1][0] if st in ("ca", "or") else esrc[-1][0]; per = f"November {c['year']}"
        c["total"] = both["state"][""]
        if c.get("yes"): add(f"yes_{c['id'].replace('-', '_')}", f"Yes on {c['name']}, {c['year']}", "percent of votes", per, s, {i: {k: 100 * v[0] / sum(v) for k, v in d.items() if sum(v)} for i, d in both.items()})
        elif c.get("share"): add(f"share_{c['id']}", f"{c['share']}'s share, {c['name']} {c['year']}", "percent of votes", per, s, {i: {k: 100 * v[0] / sum(v) for k, v in d.items() if sum(v)} for i, d in both.items()})
        else: add(f"margin_{c['id']}", f"{c['name']} {c['year']}, margin", "margin", per, s, {i: {k: 100 * (v[0] - v[1]) / sum(v) for k, v in d.items() if sum(v)} for i, d in both.items()})
        if c["id"] == "pres24":
            # tiny places can come out over 100%, because the Census count of citizens there is a rough survey estimate
            share = lambda i, k, v: (V[i][k].get("citizens_18_plus") or 0) > 200 and 100 * sum(v) / V[i][k]["citizens_18_plus"]
            t = {i: {k: x for k, v in d.items() if (x := share(i, k, v)) and x < 110} for i, d in w.items()}; t["state"] = {"": 100 * sum(c["total"]) / state["citizens_18_plus"]}
            add("turnout_2024_pct", "Votes for president in 2024, as a share of adult citizens", "percent", per, s + "; adult citizens from the Census", t)
    if reg:
        reg["state"] = {"": tot(reg["co"])}; per, s = "October 2026", esrc[2][0]
        add("registered_voters", "Registered voters", "voters", per, s, {i: {k: v[0] for k, v in d.items()} for i, d in reg.items()}, 0)
        for j, (a, b) in enumerate((("dem", "Registered Democratic"), ("rep", "Registered Republican"), ("npp", "Registered with no party preference")), 1): add(f"registered_{a}_pct", b, "percent of voters", per, s, {i: {k: 100 * v[j] / v[0] for k, v in d.items() if v[0]} for i, d in reg.items()})
    M = members.build(st, cfg, races)
    dec = {c[0]: c[4] for c in cat}; r = lambda i, v: None if v is None else round(v) if not dec[i] else round(v, dec[i])
    ids = [c[0] for c in cat]
    S = {"generated": datetime.date.today().isoformat(), "catalog": [{"id": i, "label": l, "topic": t, "unit": u, "dec": d, "period": period[i], "source": src[i]} for i, l, t, u, d in cat], "state": {i: r(i, state.get(i)) for i in ids}, "values": {lv: {k: [r(i, d.get(i)) for i in ids] for k, d in V[lv].items()} for lv in V}, "tract_check": check}
    dump(out / "stats.json", S); dump(out / "trends.json", trends); dump(out / "elections.json", {"contests": con, "races": races, "sources": esrc}); dump(out / "members.json", M)
    notes = [n for n in cfg["notes"] if datetime.date.today().isoformat() < "2027-01-25" or not ("January 2027" in n or "January 3, 2027" in n)]   # these are old news once the winners are seated
    dump(out / "config.json", {"id": st, **cfg, "notes": notes, "full": G["full"]})
    c = out / "csv"; shutil.rmtree(c, ignore_errors=True); c.mkdir(); nm = {"lower": "legislative" if len(cfg["levels"]) == 3 else "lower_house", "upper": "senate", "cd": "congressional", "co": "counties", "city": "cities"}
    for lv in V:
        with open(c / f"{nm[lv]}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["place", *ids]); w.writerows([k, *v] for k, v in S["values"][lv].items())
    print("  coverage:", {lv: {i: n for j, i in enumerate(ids) if (n := sum(v[j] is not None for v in S["values"][lv].values())) < len(V[lv])} for lv in V}, flush=True)


if __name__ == "__main__":
    which = sys.argv[1:] or list(STATES); Y, T = stats.acs([STATES[s]["fips"] for s in which])
    for s in which: one(s, Y, T)
