"""Check the generated JSON API: every link opens a file, every value is a sane number, and totals agree with each other.

Run after api.py:  python3 scripts/check_api.py   (exits 1 and lists the problems if anything is wrong)
"""
import csv, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "api" / "v1"; BASE = "https://mochimunching.github.io/az-district-map/api/v1/"
bad = []; J = {}
for f in ROOT.rglob("*.json"):
    try: J[str(f.relative_to(ROOT))] = json.loads(f.read_text(), parse_constant=lambda c: bad.append(f"{f}: {c} is not valid JSON"))
    except Exception as e: bad.append(f"{f}: {e}")
fill = {"{1-30}": map(str, range(1, 31)), "{1-9}": map(str, range(1, 10)), "{slug}": None}
def links(o):
    if isinstance(o, dict): [links(v) for v in o.values()]
    elif isinstance(o, list): [links(v) for v in o]
    elif isinstance(o, str) and o.startswith(BASE):
        p = o[len(BASE):]
        t = re.sub(r"\{1-30\}|\{1-9\}", "1", p).replace("{slug}", "mesa" if "cities" in p else "pima")
        if t not in J and not (ROOT / t).exists(): bad.append(f"broken link: {o}")
[links(v) for v in J.values()]
S = J["statistics/index.json"]; I = {x["id"]: J[f"statistics/indicators/{x['id']}.json"] for x in S["indicators"]}
size = {"legislative": 30, "congressional": 9, "counties": 15, "cities": 91}
for i, x in I.items():
    for lv, n in size.items():
        if lv not in x: continue
        if len(x[lv]) != n: bad.append(f"{i} {lv}: {len(x[lv])} places, expected {n}")
        for k, v in x[lv].items():
            if v is None: continue
            if not isinstance(v, (int, float)): bad.append(f"{i} {lv} {k}: {v!r}"); continue
            if x["unit"].startswith("percent") and x["unit"] != "percentage points" and "growth" not in i and not 0 <= v <= 100: bad.append(f"{i} {lv} {k}: {v}%")
            rec = J[f"statistics/{lv}/{k if lv in ('legislative', 'congressional') else S[{'counties': 'county_slugs', 'cities': 'city_slugs'}[lv]][k]}.json"]
            if rec["statistics"][i]["value"] != v: bad.append(f"{i} {lv} {k}: place file disagrees")
for f, h in J.items():   # histories are in order and end at the value shown today
    if not f.startswith("statistics/history/"): continue
    for lv in size:
        for k, s in h.get(lv, {}).items():
            if [t for t, _ in s] != sorted(t for t, _ in s): bad.append(f"{f} {lv} {k}: dates out of order")
            now = I[h["id"]][lv].get(k)
            if now is not None and s[-1][1] != now and h["id"] != "population_latest": bad.append(f"{f} {lv} {k}: ends at {s[-1][1]}, today's value is {now}")
for i in ("population_2020",):   # these add up exactly to the state
    for lv in ("legislative", "congressional", "counties"):
        if sum(I[i][lv].values()) != I[i]["arizona"]: bad.append(f"{i}: {lv} total is not the state's")
for lv in size:
    rows = list(csv.DictReader((ROOT / f"statistics/csv/{lv}.csv").open()))
    if len(rows) != size[lv]: bad.append(f"{lv}.csv: {len(rows)} rows")
print(len(J), "files,", len(I), "indicators,", len(bad), "problems"); print("\n".join(bad[:40])); sys.exit(bool(bad))
