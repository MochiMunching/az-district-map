"""In-depth data that each state publishes in its own way: python scripts/states/depth.py co [hearings]

Each state has a module, depth_<state>.py, with up to two functions. Both return plain data in the same shape for every state,
so the page needs no code of its own for a new state; add "depth": True to the state in config.py to switch it on.

  depth(base)     states/<state>/data/depth.json
                  catalog   [(id, label, topic, unit, decimals, period, source)]
                  state     {id: figure},  values {level: {place: {id: figure}}}
                  voters    {level: {place: [Democrats, Republicans, no party, others]}} and "state", with the date in voters_as_of
                  turnout   {level: {place: [ballots, active voters]}} and "state", with the election in turnout_of
                  taxes     {county: [[label, mills]]} with its year and source in taxes_about
                  A part that fails is left out of the result and keeps its last good copy.
  hearings(base)  states/<state>/data/hearings.json
                  list      [{d, t, c: committee, room, url, listen, items: [text], who: [[level, district]]}] from today on
                  committees {level: {district: [[committee, role, url]]}} with the session in session"""
import importlib, json, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from util import ROOT

dump = lambda p, d: json.dump(d, open(p, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
PARTS = {"voters": ("voters", "voters_as_of"), "turnout": ("turnout", "turnout_of"), "taxes": ("taxes", "taxes_about")}


def main(st, what):
    m = importlib.import_module(f"depth_{st}"); d = ROOT / "states" / st / "data"; J = lambda n: json.load(open(d / f"{n}.json", encoding="utf-8")) if (d / f"{n}.json").exists() else {}
    base = {n: J(n) for n in ("config", "stats", "members")}
    if what in ("all", "hearings"):
        H = m.hearings(base); assert H["committees"] and (H["list"] or not J("hearings").get("list")), "nothing found"
        H["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"); dump(d / "hearings.json", H); print("hearings", len(H["list"]), "committees", {lv: len(x) for lv, x in H["committees"].items()})
    if what in ("all", "depth"):
        D, old = m.depth(base), J("depth"); C = {c[0]: c for c in D["catalog"]}; was = {c["id"]: (n, c) for n, c in enumerate(old.get("catalog", []))}
        for a, b in PARTS.values():
            if a not in D and a in old: D[a], D[b] = old[a], old[b]
        order = [i for i in m.ORDER if i in C or i in was]; cat = [dict(zip(("id", "label", "topic", "unit", "dec", "period", "source"), C[i])) if i in C else was[i][1] for i in order]; rnd = lambda v, n: None if v is None else round(v, n) if n else round(v)
        def row(lv, k):
            new = D["values"].get(lv, {}).get(k, {}); o = old.get("values", {}).get(lv, {}).get(k); return [rnd(new.get(c["id"]), c["dec"]) if c["id"] in C else o[was[c["id"]][0]] if o else None for c in cat]
        out = {"catalog": cat, "state": {c["id"]: rnd(D["state"].get(c["id"]), c["dec"]) if c["id"] in C else old["state"].get(c["id"]) for c in cat}, "values": {lv: {k: row(lv, k) for k in base["stats"]["values"][lv]} for lv in D["values"]}, **{x: D[x] for p in PARTS.values() for x in p if x in D}}
        dump(d / "depth.json", out); print("depth", st, order, "kept from before", [i for i in order if i not in C])


if __name__ == "__main__": main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "all")
