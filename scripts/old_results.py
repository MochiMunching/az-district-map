"""2018 and 2020 general-election results on the districts in use then (the 2012-2022 lines), for the election
timeline before redistricting. Writes data/old_results.json: races, statewide totals, ld[n][race] and cd[n][race] = [D, R, total].

A precinct's old district comes from its own State Senate / State Representative and U.S. House rows. Source: OpenElections
precinct results built from the counties' official canvasses. Run: python scripts/old_results.py [local OpenElections folder]
"""
import csv, io, json, re, sys
from collections import defaultdict
from precinct_results import read, val

FILES = {2018: "2018/20181106__az__general__precinct.csv", 2020: "2020/20201103__az__general__precinct.csv"}
# the statewide 2020 file lacks Pinal's and Yuma's presidential and Senate rows; their county files have them under other office names
EXTRA = {2020: {"Pinal": "2020/counties/20201103__az__general__pinal__precinct.csv", "Yuma": "2020/counties/20201103__az__general__yuma__precinct.csv"}}

def norm(r):
    o = (r.get("office") or "").strip().lower(); d = r.get("district") or ""
    m = re.match(r"(state representative|state senator|state senate|u\.s\. representative|u\.s\. house)(?: of representatives)?(?: district)?\s*(\d+)?$", o)
    if m:
        if m.group(2) and not re.search(r"\d", d): r["district"] = m.group(2)
        o = {"state senator": "state senate", "u.s. representative": "u.s. house"}.get(m.group(1), m.group(1))
    o = {"presidential electors": "president", "u.s. senator": "u.s. senate"}.get(o, o)
    r["office"] = o; return r

def rows_for(y, local):
    rows = [norm(r) for r in csv.DictReader(io.StringIO(read(FILES[y], local))) if r.get("county", "").strip().title() not in EXTRA.get(y, {})]
    for c, f in EXTRA.get(y, {}).items(): rows += [norm(r) for r in csv.DictReader(io.StringIO(read(f, local)))]
    return rows
RACES = [("gov18", 2018, "governor", r"garcia", r"ducey", "Governor 2018", "Garcia", "Ducey"),
         ("sen18", 2018, "u.s. senate", r"sinema", r"mcsally", "U.S. Senate 2018", "Sinema", "McSally"),
         ("pres20", 2020, "president", r"biden", r"trump", "President 2020", "Biden", "Trump"),
         ("sen20", 2020, "u.s. senate", r"kelly", r"mcsally", "U.S. Senate 2020", "Kelly", "McSally")]
JUNK = re.compile(r"^(write[- ]?ins?|over ?votes?|under ?votes?|total|times )", re.I)

def main(local=None):
    out = {"races": [{"k": k, "label": l, "d": dn, "r": rn} for k, _, _, _, _, l, dn, rn in RACES], "ld": defaultdict(dict), "cd": defaultdict(dict), "statewide": {},
           "source": "OpenElections precinct results (county official canvasses), 2018 and 2020 general elections, summed to the districts used then"}
    for y, f in FILES.items():
        rows = rows_for(y, local)
        dist = defaultdict(dict)
        for r in rows:
            o = (r.get("office") or "").strip().lower(); m = re.search(r"\d+", r.get("district") or "")
            if not m: continue
            k = (r["county"].strip().title(), r["precinct"].strip())
            if o in ("state senate", "state representative") and "ld" not in dist[k]: dist[k]["ld"] = int(m.group())
            if o == "u.s. house" and "cd" not in dist[k]: dist[k]["cd"] = int(m.group())
        for key, ry, office, dp, rp, *_ in RACES:
            if ry != y: continue
            acc = {"ld": defaultdict(lambda: [0, 0, 0]), "cd": defaultdict(lambda: [0, 0, 0])}; tot = [0, 0, 0]
            for r in rows:
                if (r.get("office") or "").strip().lower() != office: continue
                c = (r.get("candidate") or "").strip()
                if not c or JUNK.match(c): continue
                v = val(r["votes"]); side = 0 if re.search(dp, c, re.I) else 1 if re.search(rp, c, re.I) else None
                k = (r["county"].strip().title(), r["precinct"].strip())
                for lv in ("ld", "cd"):
                    n = dist[k].get(lv)
                    if n is None: continue
                    a = acc[lv][n]; a[2] += v
                    if side is not None: a[side] += v
                tot[2] += v
                if side is not None: tot[side] += v
            out["statewide"][key] = tot
            for lv in ("ld", "cd"):
                for n, a in acc[lv].items(): out[lv][str(n)][key] = a
            print(key, "statewide D", tot[0], "R", tot[1], "total", tot[2], "| LDs", len(acc["ld"]), "CDs", len(acc["cd"]))
    out["coverage"] = {lv: {k: round(sum(v[k][2] for v in out[lv].values() if k in v) / out["statewide"][k][2], 3) for k in out["statewide"]} for lv in ("ld", "cd")}
    print("share of votes placed in a district:", out["coverage"])
    json.dump(out, open("data/old_results.json", "w"), separators=(",", ":"))

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
