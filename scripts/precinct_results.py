"""2026 general election results for each voting precinct, matched to the precinct map (data/precincts.json), plus
turnout and the 2024 presidential result in the same precinct for the shift between the two elections.

Source: OpenElections precinct results (built from the counties' official canvasses). Results are matched to the map by
precinct number, or by name where a county's results list only names. Writes data/precinct_results.json:
  races: [{k, label, d, r}] for two-party contests and [{k, label, yesno: true}] for ballot measures
  c: {county: {precinct number: {"v": {race: [d or yes, r or no, total]}, "t": [ballots, registered], "p24": [d, r, total, registered]}}}
"""
import csv, io, json, re, sys, urllib.parse, urllib.request
from collections import defaultdict

RAW = "https://raw.githubusercontent.com/openelections/openelections-data-az/master/"
F26 = "2026/20261103__az__general__precinct.csv"
F24 = [f"2024/General/20241105__az__general__{c}__precinct.csv" for c in
       ["apache", "cochise", "coconino", "gila", "graham", "greenlee", "la paz", "maricopa", "mohave", "navajo", "pima", "pinal", "santa_cruz", "yavapai", "yuma"]]
RACES = [  # key, office, label (two-party races sum the DEM and REP candidates; measures sum Yes and No)
    ("gov26", "Governor", "Governor"), ("ag26", "Attorney General", "Attorney General"), ("sos26", "Secretary of State", "Secretary of State"),
    ("tre26", "State Treasurer", "State Treasurer"), ("spi26", "Superintendent of Public Instruction", "Superintendent of Public Instruction"),
    ("mine26", "State Mine Inspector", "State Mine Inspector"), ("cc26", "Corporation Commissioner", "Corporation Commission (two seats, all votes)"),
]
SKIP = re.compile(r"^(total votes|write[- ]?ins?|under ?votes?|over ?votes?|registered|ballots cast)", re.I)
norm = lambda s: re.sub(r"[^A-Z0-9]", "", str(s).upper().replace("NUMBER", "NO").replace("#", "NO"))
val = lambda s: (lambda v: int(float(v)) if v else 0)(re.sub(r"[^\d.]", "", s or ""))


def read(rel, local):
    import os
    if local and os.path.exists(os.path.join(local, rel)): return open(os.path.join(local, rel), encoding="utf-8-sig").read()
    return urllib.request.urlopen(RAW + urllib.parse.quote(rel), timeout=300).read().decode("utf-8-sig")


def tally(texts, races, props):
    """county -> precinct label -> {"v": {race: [d, r, total]}, "t": [ballots, registered]}"""
    acc = defaultdict(lambda: defaultdict(lambda: {"v": defaultdict(lambda: [0, 0, 0]), "t": [0, 0]}))
    cand_party = {}
    for raw in texts:
        for row in csv.DictReader(io.StringIO(raw)):
            off = (row.get("office") or "").strip(); c = (row.get("county") or "").strip().title(); p = (row.get("precinct") or "").strip()
            if off in ("Ballots Cast", "Registered Voters"):
                acc[c][p]["t"][0 if off == "Ballots Cast" else 1] += val(row["votes"]); continue
            cand = (row.get("candidate") or "").strip()
            if not cand or SKIP.match(cand): continue
            v = val(row["votes"])
            if off in races:
                t = acc[c][p]["v"][races[off]]; party = (row.get("party") or "").strip().upper()[:3]
                if party in ("DEM", "REP"): cand_party[(off, cand)] = party
                party = party or cand_party.get((off, cand), "")
                if party == "DEM": t[0] += v
                elif party == "REP": t[1] += v
                t[2] += v
            elif off in props:
                t = acc[c][p]["v"][props[off]]
                if cand.lower().startswith("yes"): t[0] += v
                elif cand.lower().startswith("no"): t[1] += v
                t[2] += v
    return acc


def matcher(M):
    by_name = {norm(nm): n for n, nm in M.items() if nm}
    def find(label):
        bare = re.sub(r"^\s*\d+\s*[-.]?\s*", "", label)   # "0001 ACACIA" -> "ACACIA"
        for cand in (label, bare):
            if norm(cand) in by_name: return by_name[norm(cand)]
        m = re.search(r"\((\d+)(?:\.\d+)?\)", label) or re.match(r"^\s*(\d+)", label) or re.search(r"#\s*(\d+)\s*$", label) or re.search(r"(\d+)\s*$", label)
        return int(m.group(1)) if m and int(m.group(1)) in M else None
    return find


def main(local=None):
    P = json.load(open("data/precincts.json"))
    maps = defaultdict(dict)
    for x in P["d"]: maps[x["county"]][x["n"]] = x.get("name") or ""
    raw26 = read(F26, local)
    props = sorted({r["office"].strip() for r in csv.DictReader(io.StringIO(raw26)) if (r.get("office") or "").startswith("Proposition")}, key=lambda s: int(re.sub(r"\D", "", s) or 0))
    pk = {o: "p" + re.sub(r"\D", "", o) for o in props}
    a26 = tally([raw26], {o: k for k, o, _ in RACES}, pk)
    a24 = tally([read(f, local) for f in F24], {"President": "pres24"}, {})
    out = {"source": "OpenElections precinct results from county official canvasses (2026 and 2024 general elections)", "url": RAW,
           "races": [{"k": k, "label": l} for k, _, l in RACES] + [{"k": pk[o], "label": o, "yesno": True} for o in props], "c": {}}
    for county, M in maps.items():
        find = matcher(M); got = {}
        for label, r in a26.get(county, {}).items():
            n = find(label)
            if n is None: continue
            g = got.setdefault(n, {"v": defaultdict(lambda: [0, 0, 0]), "t": [0, 0]})
            for k, v in r["v"].items(): g["v"][k] = [a + b for a, b in zip(g["v"][k], v)]
            g["t"] = [a + b for a, b in zip(g["t"], r["t"])]
        p24 = {}
        for label, r in a24.get(county, {}).items():
            n = find(label)
            if n is None or n not in got: continue
            q = p24.setdefault(n, [0, 0, 0, 0]); v = r["v"].get("pres24", [0, 0, 0])
            p24[n] = [q[0] + v[0], q[1] + v[1], q[2] + v[2], q[3] + r["t"][1]]
        out["c"][county] = {str(n): {"v": dict(g["v"]), "t": g["t"], **({"p24": p24[n]} if n in p24 and p24[n][2] else {})} for n, g in got.items()}
        print(county, f"{len(got)}/{len(M)} matched to 2026 results, {len(p24)} with 2024 results")
    json.dump(out, open("data/precinct_results.json", "w"), separators=(",", ":"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
