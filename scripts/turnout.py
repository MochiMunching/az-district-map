"""General election turnout (ballots cast ÷ registered voters) for 2022, 2024 and 2026, by legislative district,
congressional district and county, from OpenElections precinct results (county official canvasses).

Each precinct is placed in its LD and CD from the district on its own State Senate and U.S. House rows (Arizona's 2022
maps apply to all three elections). Precincts missing either count are left out, and each figure records the share of
registered voters it covers. Writes data/turnout.json: {"years": {year: {"state", "ld", "cd", "co"}}} with values
[ballots, registered, coverage] (coverage = share of top-of-ticket votes from precincts with both counts); the top-level ld/cd/co/state keep the 2026 figures.
"""
import csv, glob, io, json, os, re, sys, urllib.parse, urllib.request
from collections import defaultdict, Counter

RAW = "https://raw.githubusercontent.com/openelections/openelections-data-az/master/"
FILES = {
    "2022": ["2022/20221108__az__general__precinct.csv"],
    "2024": [f"2024/General/20241105__az__general__{c}__precinct.csv" for c in
             ["apache", "cochise", "coconino", "gila", "graham", "greenlee", "la paz", "maricopa", "mohave", "navajo", "pima", "pinal", "santa_cruz", "yavapai", "yuma"]],
    "2026": ["2026/20261103__az__general__precinct.csv"],
}
num = lambda s: (lambda m: int(m.group(1)) if m else None)(re.search(r"(\d+)", str(s or "")))
val = lambda s: (lambda v: int(float(v)) if v else 0)(re.sub(r"[^\d.]", "", s or ""))


def read(rel, local):
    if local and os.path.exists(os.path.join(local, rel)): return open(os.path.join(local, rel), encoding="utf-8-sig").read()
    return urllib.request.urlopen(RAW + urllib.parse.quote(rel), timeout=300).read().decode("utf-8-sig")


def year(files, local):
    t = defaultdict(lambda: [0, 0]); dist = defaultdict(lambda: {"ld": Counter(), "cd": Counter()})
    top = defaultdict(lambda: defaultdict(int))   # precinct -> votes in each top-of-ticket race, to measure coverage
    TOP = ("President", "Governor", "U.S. Senate")
    for rel in files:
        for r in csv.DictReader(io.StringIO(read(rel, local))):
            k = ((r.get("county") or "").strip().title(), (r.get("precinct") or "").strip()); off = (r.get("office") or "").strip()
            if off == "Ballots Cast": t[k][0] += val(r["votes"])
            elif off == "Registered Voters": t[k][1] += val(r["votes"])
            elif off in TOP and (r.get("candidate") or "").strip() and not re.match(r"(?i)(total|under|over|write)", r.get("candidate") or ""):
                top[k][off] += val(r["votes"])
            if off in ("State Senate", "U.S. House") and num(r.get("district")):
                dist[k]["ld" if off == "State Senate" else "cd"][num(r["district"])] += 1
    acc = {lv: defaultdict(lambda: [0, 0, 0, 0, 0]) for lv in ("ld", "cd", "co", "state")}
    for k in set(t) | set(top):
        b, reg = t.get(k, (0, 0)); tv = max(top[k].values()) if top.get(k) else 0
        ok = b > 0 and reg > 0   # precincts missing either count are left out of the rate
        keys = [("co", k[0]), ("state", "AZ")] + [(lv, str(dist[k][lv].most_common(1)[0][0])) for lv in ("ld", "cd") if dist[k][lv]]
        for lv, key in keys:
            a = acc[lv][key]
            a[3] += tv
            if ok: a[0] += b; a[1] += reg; a[4] += tv
    # coverage: share of the top-of-ticket votes that come from precincts with both counts
    out = {lv: {k: [v[0], v[1], round(v[4] / v[3], 3) if v[3] else 0] for k, v in d.items()} for lv, d in acc.items()}
    out["state"] = out["state"].get("AZ", [0, 0, 0])
    return out


def main(local=None):
    res = {"source": "OpenElections precinct results from county official canvasses (2022, 2024, 2026 general elections)", "url": RAW, "years": {}}
    for y, files in FILES.items():
        try:
            res["years"][y] = year(files, local); s = res["years"][y]["state"]
            print(y, f"statewide {100 * s[0] / s[1]:.1f}% (coverage {s[2]:.3f})", "low-coverage counties:", {k: v[2] for k, v in res["years"][y]["co"].items() if v[2] < .97})
        except Exception as e:
            print("failed", y, e, file=sys.stderr)
    if "2026" in res["years"]: res.update({k: res["years"]["2026"][k] for k in ("ld", "cd", "co", "state")})
    json.dump(res, open("data/turnout.json", "w"), separators=(",", ":"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
