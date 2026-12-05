"""Recent election results by Arizona legislative (LD) and congressional (CD) district, and by county.

Source: OpenElections precinct results (github.com/openelections/openelections-data-az), built from the
counties' official canvasses.  Each precinct is assigned to its LD and CD from the district on its own
State Senate / U.S. House contest rows (Arizona precincts nest inside the 2022 districts), then
statewide-race votes are summed by district.  Write-in, over- and under-vote rows are excluded.
"""
import json, re, glob
from collections import defaultdict
from pathlib import Path
import pandas as pd

OE = Path("/home/claude/oe")
OUT = Path("/home/claude/build/out/data")
SKIP = re.compile(r"^(total votes( cast)?|write[- ]?ins?( totals?)?|write in total|not assigned|under ?votes?|over ?votes?|times (cast|over ?voted|under ?voted)|registered voters|ballots cast)$", re.I)

def load(year):
    if year == 2024:
        fs = sorted(glob.glob(str(OE / "2024/General/*.csv")))
        d = pd.concat([pd.read_csv(f, dtype=str, low_memory=False) for f in fs], ignore_index=True)
    elif year == 2026:
        d = pd.read_csv(OE / "2026/20261103__az__general__precinct.csv", dtype=str, low_memory=False)
    else:
        d = pd.read_csv(OE / "2022/20221108__az__general__precinct.csv", dtype=str, low_memory=False)
    d["votes"] = pd.to_numeric(d["votes"].str.replace(",", "", regex=False), errors="coerce").fillna(0).astype(int)
    d["county"] = d["county"].str.strip().str.title()
    d["precinct"] = d["precinct"].str.strip()
    d["cand"] = d["candidate"].fillna("").str.strip()
    d = d[~d["cand"].str.match(SKIP) & (d["cand"] != "")]
    return d

def num(s):
    m = re.search(r"(\d+)", str(s)); return int(m.group(1)) if m else None

def precinct_districts(d):
    """(county, precinct) -> {'ld': n, 'cd': n}; fills blank U.S. House district from the candidate's district."""
    out = defaultdict(dict)
    for office, key in (("U.S. House", "cd"), ("State Senate", "ld"), ("State House", "ld"), ("State Representative", "ld")):
        x = d[d.office == office].copy()
        if x.empty: continue
        x["n"] = x["district"].map(num)
        cand_d = x.dropna(subset=["n"]).groupby("cand")["n"].agg(lambda s: s.mode().iat[0]).to_dict()
        x["n"] = x["n"].fillna(x["cand"].map(cand_d))
        for (c, p), g in x.dropna(subset=["n"]).groupby(["county", "precinct"]):
            vals = g["n"].astype(int)
            if key not in out[(c, p)]: out[(c, p)][key] = int(vals.mode().iat[0])
    return out

# race key -> (year, office, Dem-candidate pattern, Rep-candidate pattern, label)
RACES = [
 ("gov26", 2026, "Governor", r"hobbs", r"biggs", "Governor 2026", "Hobbs", "Biggs"),
 ("ag26", 2026, "Attorney General", r"mayes", r"petersen", "Attorney General 2026", "Mayes", "Petersen"),
 ("sos26", 2026, "Secretary of State", r"fontes", r"kolodin", "Secretary of State 2026", "Fontes", "Kolodin"),
 ("pres24", 2024, "President", r"harris", r"trump", "President 2024", "Harris", "Trump"),
 ("sen24", 2024, "U.S. Senate", r"gallego", r"lake", "U.S. Senate 2024", "Gallego", "Lake"),
 ("gov22", 2022, "Governor", r"hobbs", r"lake", "Governor 2022", "Hobbs", "Lake"),
 ("sen22", 2022, "U.S. Senate", r"kelly", r"masters", "U.S. Senate 2022", "Kelly", "Masters"),
]

res = {"ld": defaultdict(dict), "cd": defaultdict(dict), "co": defaultdict(dict)}
state = {}
unassigned = {}
data = {y: load(y) for y in (2022, 2024, 2026)}
pdist = {y: precinct_districts(data[y]) for y in data}

for key, y, office, dpat, rpat, label, dn_, rn_ in RACES:
    x = data[y][data[y].office == office].copy()
    x["side"] = x["cand"].str.lower().map(lambda c: "d" if re.search(dpat, c) else ("r" if re.search(rpat, c) else "o"))
    tot = {"d": 0, "r": 0, "o": 0}; miss = 0
    acc = {lv: defaultdict(lambda: {"d": 0, "r": 0, "o": 0}) for lv in ("ld", "cd", "co")}
    for (c, p, side), v in x.groupby(["county", "precinct", "side"])["votes"].sum().items():
        tot[side] += v
        acc["co"][c][side] += v                      # every precinct belongs to its county
        pd_ = pdist[y].get((c, p), {})
        for lv in ("ld", "cd"):
            if lv in pd_: acc[lv][pd_[lv]][side] += v
            elif lv == "ld": miss += v
    state[key] = {**tot, "label": label}
    unassigned[key] = miss
    for lv in ("ld", "cd", "co"):
        for dn, t in acc[lv].items():
            res[lv][dn][key] = [t["d"], t["r"], t["d"] + t["r"] + t["o"]]

# each district's own 2026 race (U.S. House for CDs, State Senate for LDs)
for lv, office in (("cd", "U.S. House"), ("ld", "State Senate")):
    x = data[2026][data[2026].office == office].copy()
    x["n"] = x["district"].map(num)
    for dn, g in x.dropna(subset=["n"]).groupby("n"):
        by = g.groupby(["cand", "party"], dropna=False)["votes"].sum().sort_values(ascending=False)
        tot = int(by.sum())
        res[lv][int(dn)]["own26"] = [{"n": c, "p": (p if isinstance(p, str) else ""), "v": int(v)} for (c, p), v in by.items()][:4] + [{"total": tot}]

meta = {"races": [{"k": k, "label": l, "d": dn, "r": rn} for k, _y, _o, _dp, _rp, l, dn, rn in RACES],
        "source": "OpenElections precinct results built from county official canvasses (2022, 2024, 2026 general elections), summed to districts by precinct",
        "url": "https://github.com/openelections/openelections-data-az",
        "statewide": state}
(OUT / "elections.json").write_text(json.dumps({"meta": meta, "ld": res["ld"], "cd": res["cd"], "co": res["co"]}, separators=(",", ":"), default=int))
for k, v in state.items():
    print(f"{v['label']:24s} D {v['d']:>10,}  R {v['r']:>10,}  other {v['o']:>8,}   not placed in an LD: {unassigned[k]:,}")
print("LDs:", len(res["ld"]), "CDs:", len(res["cd"]), "counties:", sorted(res["co"]))
for k in state: assert sum(res["co"][c][k][0] for c in res["co"]) == state[k]["d"] and sum(res["co"][c][k][1] for c in res["co"]) == state[k]["r"], k
