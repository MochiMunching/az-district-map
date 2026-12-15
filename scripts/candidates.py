"""Every 2026 general-election candidate for state and federal office in Arizona, with results by county and by
legislative district. Writes data/candidates.json.

Statewide and U.S. House results are summed from precinct rows; a precinct's legislative district comes from its own
State Senate row (Arizona's precincts nest inside the 2022 districts). Write-ins, over- and under-votes are left out.
Source: OpenElections precinct results built from the counties' official canvasses (same file as precinct_results.py).
Run:  python scripts/candidates.py [local OpenElections folder]
"""
import csv, io, json, re, sys
from collections import defaultdict
from precinct_results import read, F26, val

OFFICES = {"Governor": ("gov", 1), "Attorney General": ("ag", 1), "Secretary of State": ("sos", 1), "State Treasurer": ("tre", 1),
           "Superintendent of Public Instruction": ("spi", 1), "State Mine Inspector": ("mine", 1), "Corporation Commissioner": ("cc", 2),
           "U.S. House": ("ush", 1), "State Senate": ("sen", 1), "State Representative": ("rep", 2)}
JUNK = re.compile(r"^(write[- ]?ins?|over ?votes?|under ?votes?|total votes|times )", re.I)
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def main(local=None):
    rows = list(csv.DictReader(io.StringIO(read(F26, local))))
    ld_of = {}
    for r in rows:
        if r["office"] == "State Senate" and (m := re.search(r"\d+", r.get("district") or "")): ld_of[(r["county"].strip().title(), r["precinct"].strip())] = int(m.group())
    C = {}; tot = defaultdict(int); tot_co = defaultdict(int); tot_ld = defaultdict(int)
    for r in rows:
        off = r["office"].strip()
        if off not in OFFICES: continue
        cand = (r.get("candidate") or "").strip()
        if not cand or JUNK.match(cand): continue
        k, _ = OFFICES[off]; dm = re.search(r"\d+", r.get("district") or ""); dist = int(dm.group()) if dm and k in ("ush", "sen", "rep") else None
        race = k + (str(dist) if dist else ""); co = r["county"].strip().title(); v = val(r["votes"]); ld = ld_of.get((co, r["precinct"].strip()))
        c = C.setdefault((race, cand), {"id": slug(f"{cand}-{race}"), "n": cand, "p": (r.get("party") or "").strip(), "office": off, "race": race, "d": dist, "v": 0, "co": defaultdict(int), "ld": defaultdict(int)})
        if not c["p"] and (r.get("party") or "").strip(): c["p"] = r["party"].strip()
        c["v"] += v; c["co"][co] += v; tot[race] += v; tot_co[(race, co)] += v
        if ld: c["ld"][ld] += v; tot_ld[(race, ld)] += v
    out = []
    for race in sorted({k[0] for k in C}):
        cs = sorted([c for (r, _), c in C.items() if r == race and c["v"] > 0], key=lambda c: -c["v"]); seats = OFFICES[cs[0]["office"]][1]
        for i, c in enumerate(cs):
            c["won"] = i < seats; c["t"] = tot[race]; c["rank"] = i + 1
            c["co"] = {co: [v, tot_co[(race, co)]] for co, v in sorted(c["co"].items())}
            c["ld"] = {str(d): [v, tot_ld[(race, d)]] for d, v in sorted(c["ld"].items())} if not c["d"] or c["office"] == "U.S. House" else {}
            out.append(c)
    json.dump({"source": "OpenElections precinct results from county official canvasses, 2026 general election", "seats": {OFFICES[o][0]: OFFICES[o][1] for o in OFFICES},
               "candidates": out}, open("data/candidates.json", "w"), separators=(",", ":"))
    print(len(out), "candidates in", len({c["race"] for c in out}), "races")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
