"""2026 statewide ballot measure results (Yes / No) by legislative district, congressional district and county, from
OpenElections precinct results (county official canvasses). Precincts are placed in districts by their own State Senate
and U.S. House rows, as in turnout.py. Writes data/measures.json.
"""
import csv, io, json, re, sys
from collections import defaultdict, Counter
sys.path.insert(0, __import__("os").path.dirname(__file__))
from turnout import read, num, val

F26 = "2026/20261103__az__general__precinct.csv"
SUBJECT = {   # short subjects from the Secretary of State's ballot language and news coverage
    "141": "taxes on vehicle miles traveled", "142": "ban on preferential treatment (DEI)", "144": "voter ID and election rules",
    "316": "cap on food sales taxes", "317": "drug cartels as terrorist organizations", "318": "student athletics (transgender athletes)",
    "319": "photo enforcement (speed and red-light cameras)", "320": "school district classroom spending",
}


def main(local=None):
    raw = read(F26, local); votes = defaultdict(lambda: defaultdict(lambda: [0, 0])); dist = defaultdict(lambda: {"ld": Counter(), "cd": Counter()}); props = set()
    for r in csv.DictReader(io.StringIO(raw)):
        k = ((r.get("county") or "").strip().title(), (r.get("precinct") or "").strip()); off = (r.get("office") or "").strip()
        if off.startswith("Proposition"):
            n = re.sub(r"\D", "", off); props.add(n); c = (r.get("candidate") or "").strip().lower()
            if c.startswith("yes"): votes[k][n][0] += val(r["votes"])
            elif c.startswith("no"): votes[k][n][1] += val(r["votes"])
        elif off in ("State Senate", "U.S. House") and num(r.get("district")):
            dist[k]["ld" if off == "State Senate" else "cd"][num(r["district"])] += 1
    acc = {lv: defaultdict(lambda: defaultdict(lambda: [0, 0])) for lv in ("ld", "cd", "co", "state")}
    for k, by in votes.items():
        keys = [("co", k[0]), ("state", "AZ")] + [(lv, str(dist[k][lv].most_common(1)[0][0])) for lv in ("ld", "cd") if dist[k][lv]]
        for lv, key in keys:
            for n, (y, no) in by.items(): a = acc[lv][key][n]; a[0] += y; a[1] += no
    order = sorted(props, key=int)
    out = {"source": "OpenElections precinct results from county official canvasses, 2026 general election",
           "props": [{"k": n, "label": f"Proposition {n}", "subject": SUBJECT.get(n, "")} for n in order],
           **{lv: {key: {n: v[n] for n in order} for key, v in d.items()} for lv, d in acc.items() if lv != "state"}, "state": {n: acc["state"]["AZ"][n] for n in order}}
    json.dump(out, open("data/measures.json", "w"), separators=(",", ":"))
    for n in order: y, no = out["state"][n]; print(f"Prop {n}: Yes {100 * y / (y + no):.1f}% ({'passed' if y > no else 'failed'})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
