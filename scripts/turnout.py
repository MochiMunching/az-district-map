"""2026 general election turnout (ballots cast ÷ registered voters) by legislative district, congressional district and
county, from OpenElections precinct results (county official canvasses).

Each precinct is placed in its LD and CD from the district on its own State Senate and U.S. House rows, the same way
elections.py does it. Writes data/turnout.json: {ld|cd|co: {key: [ballots, registered]}, state: [ballots, registered]}.
"""
import csv, io, json, re, sys, urllib.request
from collections import defaultdict, Counter

URL = "https://raw.githubusercontent.com/openelections/openelections-data-az/master/2026/20261103__az__general__precinct.csv"
num = lambda s: (lambda m: int(m.group(1)) if m else None)(re.search(r"(\d+)", str(s or "")))
val = lambda s: (lambda v: int(float(v)) if v else 0)(re.sub(r"[^\d.]", "", s or ""))


def main(path=None):
    raw = open(path, encoding="utf-8-sig").read() if path else urllib.request.urlopen(URL, timeout=300).read().decode("utf-8-sig")
    t = defaultdict(lambda: [0, 0]); dist = defaultdict(lambda: {"ld": Counter(), "cd": Counter()})
    for r in csv.DictReader(io.StringIO(raw)):
        k = (r["county"].strip().title(), r["precinct"].strip()); off = (r["office"] or "").strip()
        if off == "Ballots Cast": t[k][0] += val(r["votes"])
        elif off == "Registered Voters": t[k][1] += val(r["votes"])
        elif off in ("State Senate", "U.S. House") and num(r.get("district")):
            dist[k]["ld" if off == "State Senate" else "cd"][num(r["district"])] += 1
    out = {"ld": defaultdict(lambda: [0, 0]), "cd": defaultdict(lambda: [0, 0]), "co": defaultdict(lambda: [0, 0])}; state = [0, 0]; miss = 0
    for k, (b, reg) in t.items():
        if not reg: continue   # precincts without a registration count are left out so the rates stay comparable
        state[0] += b; state[1] += reg
        out["co"][k[0]][0] += b; out["co"][k[0]][1] += reg
        for lv in ("ld", "cd"):
            c = dist[k][lv]
            if c: d = c.most_common(1)[0][0]; out[lv][str(d)][0] += b; out[lv][str(d)][1] += reg
            else: miss += b
    res = {"source": "OpenElections precinct results from county official canvasses, 2026 general election", "url": URL,
           "state": state, **{lv: dict(v) for lv, v in out.items()}}
    json.dump(res, open("data/turnout.json", "w"), separators=(",", ":"))
    print("statewide", state, f"{100 * state[0] / state[1]:.1f}%", "ballots not placed in a district:", miss)
    for lv in ("ld", "cd", "co"): print(lv, len(out[lv]), sorted((k, round(100 * v[0] / v[1], 1)) for k, v in out[lv].items())[:6])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
