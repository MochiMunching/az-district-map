"""List the built states for the menu and the opening page: states/states.json, plus a short link for each (states/ca/)."""
import json, sys
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, str(Path(__file__).parent))
from config import STATES
D = Path(__file__).resolve().parents[2] / "states"; out = []
for s, c in sorted(STATES.items(), key=lambda z: z[1]["name"]):
    d = D / s / "data"
    if c.get("hidden") or not (d / "stats.json").exists(): continue
    S, M = (json.load(open(d / f"{n}.json", encoding="utf-8")) for n in ("stats", "members")); L = [m for lv, x in M["districts"].items() if lv != "cd" for v in x.values() for m in v]
    out.append({"id": s, "name": c["name"], "governor": next(({"name": m["name"], "party": m["party"]} for m in M.get("officials", []) if m["post"] == "Governor"), None), "population": S["state"]["population_latest"], "income": S["state"]["median_household_income"], "margin": S["state"].get("margin_pres24"), "districts": [f"{l['n']} {l['plural' if l['n'] > 1 else 'name'].lower()}" for l in c["levels"]], "legislature": {p: sum((m["party"] if m["party"] in "DR" else "O") == p for m in L) for p in "DRO"}, "built": S["generated"]})
    (D / s / "index.html").write_text(f'<!DOCTYPE html><meta charset="utf-8"><title>{c["name"]} district map</title><link rel="canonical" href="../?s={s}"><meta http-equiv="refresh" content="0;url=../?s={s}"><script>location.replace("../?s={s}" + location.hash)</script><a href="../?s={s}">{c["name"]} district map</a>\n')
if (D / "west/data/stats.json").exists():
    out.append({"id": "west", "name": "The West", "region": True}); (D / "west/index.html").write_text('<!DOCTYPE html><meta charset="utf-8"><title>The West: district map</title><link rel="canonical" href="../?s=west"><meta http-equiv="refresh" content="0;url=../?s=west"><script>location.replace("../?s=west" + location.hash)</script><a href="../?s=west">The West: district map</a>\n')
(D / "states.json").write_text("[\n" + ",\n".join(json.dumps(o, ensure_ascii=False) for o in out) + "\n]\n"); print([o["id"] for o in out])
