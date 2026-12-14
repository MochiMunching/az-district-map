"""2026 general election results for each voting precinct, matched to the precinct map (data/precincts.json).

Source: OpenElections precinct results (built from the counties' official canvasses). Results are matched to the map by
precinct number, or by name where a county's results list only names (Maricopa, Navajo, Gila). Writes
data/precinct_results.json, keyed by county and the map's precinct number.
"""
import csv, io, json, re, sys, urllib.request
from collections import defaultdict

URL = "https://raw.githubusercontent.com/openelections/openelections-data-az/master/2026/20261103__az__general__precinct.csv"
RACES = [("gov26", "Governor", r"hobbs", r"biggs"), ("ag26", "Attorney General", r"mayes", r"petersen"), ("sos26", "Secretary of State", r"fontes", r"kolodin")]
SKIP = re.compile(r"^(total votes|write[- ]?ins?|under ?votes?|over ?votes?|registered|ballots cast)", re.I)
norm = lambda s: re.sub(r"[^A-Z0-9]", "", str(s).upper().replace("NUMBER", "NO").replace("#", "NO"))


def main(path=None):
    raw = open(path, encoding="utf-8-sig").read() if path else urllib.request.urlopen(URL, timeout=300).read().decode("utf-8-sig")
    P = json.load(open("data/precincts.json"))
    maps = defaultdict(dict)   # county -> {num: name}
    for x in P["d"]: maps[x["county"]][x["n"]] = x.get("name") or ""
    acc = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0, 0])))   # county -> precinct label -> race -> [d, r, total]
    turn = defaultdict(lambda: defaultdict(lambda: [0, 0]))   # county -> precinct -> [ballots cast, registered]
    for row in csv.DictReader(io.StringIO(raw)):
        off = (row.get("office") or "").strip()
        if off in ("Ballots Cast", "Registered Voters"):
            vv = re.sub(r"[^\d.]", "", row["votes"] or "")
            turn[row["county"].strip().title()][row["precinct"].strip()][0 if off == "Ballots Cast" else 1] += int(float(vv)) if vv else 0
            continue
        cand = (row.get("candidate") or "").strip()
        if not cand or SKIP.match(cand): continue
        for k, office, dp, rp in RACES:
            if row["office"] != office: continue
            vv = re.sub(r"[^\d.]", "", row["votes"] or "")   # suppressed counts ("****") count as 0
            v = int(float(vv)) if vv else 0; t = acc[row["county"].strip().title()][row["precinct"].strip()][k]
            if re.search(dp, cand, re.I): t[0] += v
            elif re.search(rp, cand, re.I): t[1] += v
            t[2] += v
    out, report = {"source": "OpenElections precinct results from county official canvasses, 2026 general election", "url": URL, "races": [r[0] for r in RACES], "fields": "per precinct: [d, r, total] for each race, then [ballots cast, registered voters]", "c": {}}, {}
    for county, precs in acc.items():
        M = maps.get(county)
        if not M: continue
        by_name = {norm(nm): n for n, nm in M.items() if nm}
        got = {}
        for label in set(precs) | set(turn.get(county, {})):
            r = precs.get(label, {})
            n = None
            m = re.search(r"\((\d+)(?:\.\d+)?\)", label) or re.match(r"^\s*(\d+)", label) or re.search(r"#\s*(\d+)\s*$", label) or re.search(r"(\d+)\s*$", label)
            if norm(label) in by_name: n = by_name[norm(label)]
            elif m and int(m.group(1)) in M: n = int(m.group(1))
            if n is None: continue
            g = got.setdefault(n, {**{k: [0, 0, 0] for k, *_ in RACES}, "t": [0, 0]})
            for k in r: g[k] = [a + b for a, b in zip(g[k], r[k])]
            tv = turn.get(county, {}).get(label)
            if tv: g["t"] = [a + b for a, b in zip(g["t"], tv)]
        out["c"][county] = {str(n): [g[k] for k, *_ in RACES] + [g["t"]] for n, g in got.items()}
        report[county] = f"{len(got)}/{len(M)} map precincts matched, {len(precs)} result precincts"
    json.dump(out, open("data/precinct_results.json", "w"), separators=(",", ":"))
    for k, v in report.items(): print(k, v)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
