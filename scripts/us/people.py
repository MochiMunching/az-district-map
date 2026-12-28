"""Who holds each seat in the country: Congress from unitedstates/congress-legislators, the rest from Open States."""
import re, subprocess
from collections import defaultdict
import yaml
from common import *
from util import get
import members as MB

Y = getattr(yaml, "CSafeLoader", yaml.SafeLoader); ORD = {w: n + 1 for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split())}
TENS = {"twenty": 20, "thirty": 30}


def norm(s):
    """'Twenty-First Middlesex District' and '21st Middlesex' come out the same."""
    s = MB.fold(s).replace("&", " and ").replace("southeast", "south east"); s = re.sub(r"\b(twenty|thirty)[- ](\w+)\b", lambda m: str(TENS[m[1]] + ORD[m[2]]) if m[2] in ORD else m[0], s); s = re.sub(r"\b\w+\b", lambda m: str(ORD.get(m[0], m[0])), s)
    s = re.sub(r"\b(\d+)(st|nd|rd|th)\b", r"\1", s); s = re.sub(r"\b(state|house|senate|assembly|legislative|general|representative|senatorial|subdistrict|district|ward|and|no|delegate)\b", " ", s)
    return " ".join(sorted(re.sub(r"\b0+(?=\w)", "", re.sub(r"[^\w]+", " ", s)).split()))


def build(idx, changed):
    d = CACHE / "people"
    if not d.exists(): subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/openstates/people", str(d)], check=True)
    out = {}; bad = {}
    for f, (a, _) in STATES.items():
        o = out[a] = {"st": MB.officials(a.lower(), d), "cd": {}, "upper": {}, "lower": {}}
        if a == "DC": o["st"] = [{**m, "post": "Mayor"} for m in o["st"] if m["post"] == "Governor"]
        look = {lv: {} for lv in ("upper", "lower")}; miss = []
        for lv in look:
            for g, n in zip(idx[lv]["g"], idx[lv]["n"]):
                if g[:2] == f: look[lv][norm(n)] = g; look[lv].setdefault(norm(g[2:]), g)
        for p in sorted((d / f"data/{a.lower()}/legislature").glob("*.yml")):
            y = yaml.load(open(p), Loader=Y); r = next((r for r in y["roles"] if r["type"] in ("upper", "lower", "legislature") and str(r.get("start_date") or "0") <= MB.TODAY and str(r.get("end_date") or "9") > MB.TODAY), None)
            if not r: continue
            lv = "lower" if r["type"] == "lower" else "upper"; k = norm(str(r["district"])); g = look[lv].get(k) or look[lv].get(re.sub(r"(?<=\d)[ab]$", "", k)); of = y.get("offices") or []; c = next((x for x in of if x["classification"] == "capitol"), of[0] if of else {})
            if not g: miss.append(f"{lv} {r['district']}"); continue
            if g in changed[lv] and MB.TODAY < "2027-01-20": continue   # sitting members represent the old lines until the new terms start
            ps = y.get("party") or [{"name": ""}]; o[lv].setdefault(g, []).append({"name": y["name"], "party": MB.P(ps[-1]["name"]), "img": y.get("image") or "", "email": y.get("email") or "", "phone": c.get("voice") or "", "url": next((x["url"] for x in y.get("links") or []), "")})
        if miss: bad[a] = miss
        for lv in look:
            n = sum(1 for g in idx[lv]["g"] if g[:2] == f)
            if n and len(o[lv]) < .9 * n: print("  few members", a, lv, len(o[lv]), "of", n)
    print("  districts not found", {a: (len(m), m[:6]) for a, m in bad.items()}, flush=True)
    cds = {g for g in idx["cd"]["g"]}
    for y in yaml.load(get("https://raw.githubusercontent.com/unitedstates/congress-legislators/main/legislators-current.yaml").text, Loader=Y):
        t = y["terms"][-1]; a = t["state"]
        if a not in out or t["end"] <= MB.TODAY: continue
        m = {"name": y["name"].get("official_full") or f"{y['name']['first']} {y['name']['last']}", "party": MB.P(t["party"]), "img": f"https://unitedstates.github.io/images/congress/225x275/{y['id']['bioguide']}.jpg", "email": "", "phone": t.get("phone", ""), "office": t.get("address", ""), "url": t.get("url", "")}
        if t["type"] == "sen": out[a]["st"].append({**m, "post": "U.S. senator"}); continue
        g = ABBR[a] + str(t["district"]).zfill(2); g = g if g in cds else ABBR[a] + "98"
        if g in cds and not (g in changed["cd"] and MB.TODAY < MB.SEATED): out[a]["cd"][g] = [m]   # until January 3, 2027 members hold the old seats
    return out


def seats(M):
    n = lambda L: {p: sum(1 for m in L if (m["party"] if m["party"] in "DR" and m["party"] else "I") == p) for p in "DRI"}
    S = [m for o in M.values() for m in o["st"]]; o = {"Governors": n([m for m in S if m["post"] == "Governor"]), "U.S. senators": n([m for m in S if m["post"] == "U.S. senator"])}
    for lv, t in (("cd", "U.S. House seats"), ("upper", "State senators"), ("lower", "State representatives")): o[t] = n([m for x in M.values() for L in x[lv].values() for m in L])
    return o
