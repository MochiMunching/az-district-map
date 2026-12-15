"""2026 State House results by legislative district, added to data/elections.json as ld[n].house26.

Each district elects two representatives; voters can pick two candidates, so shares are of all votes cast in the
contest (they add up to about 100% across all candidates, and each voter counts up to twice).
Source: OpenElections precinct results built from the counties' official canvasses, same file as precinct_results.py.
Run after the elections data exists:  python scripts/state_house.py [local OpenElections folder]
"""
import csv, io, json, re, sys
from collections import defaultdict
from precinct_results import read, F26, SKIP, val

def main(local=None):
    by = defaultdict(lambda: defaultdict(int)); party = {}
    for row in csv.DictReader(io.StringIO(read(F26, local))):
        if (row.get("office") or "").strip() != "State Representative": continue
        m = re.search(r"\d+", row.get("district") or ""); cand = (row.get("candidate") or "").strip()
        if not m or not cand or SKIP.match(cand) or re.match(r"^(write[- ]?in|over|under)", cand, re.I): continue
        d = int(m.group()); by[d][cand] += val(row["votes"])
        if (row.get("party") or "").strip(): party[cand] = row["party"].strip()
    E = json.load(open("data/elections.json"))
    for d, cs in sorted(by.items()):
        tot = sum(cs.values()); rows = sorted(cs.items(), key=lambda x: -x[1])
        E["ld"].setdefault(str(d), {})["house26"] = [{"n": n, "p": party.get(n, ""), "v": v, **({"won": True} if i < 2 else {})} for i, (n, v) in enumerate(rows[:8])] + [{"total": tot}]
        print(f"LD {d:2d}: " + ", ".join(f"{n} {v:,}" for n, v in rows[:3]))
    json.dump(E, open("data/elections.json", "w"), separators=(",", ":"))
    print(len(by), "districts")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
