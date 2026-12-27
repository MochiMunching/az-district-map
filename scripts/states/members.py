"""Who represents each district: state legislators from Open States, Congress from unitedstates/congress-legislators."""
import datetime, re, subprocess, unicodedata
import requests, yaml
from util import get, CACHE

TODAY = datetime.date.today().isoformat(); SEATED = "2027-01-03"   # the 120th Congress
fold = lambda s: "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()
P = lambda s: "D" if s.startswith("Democrat") else "R" if s.startswith("Republican") else "G" if s.startswith("Green") else "FWD" if s.startswith("Forward") else "L" if s.startswith("Libertarian") else "I"


POST = {"governor": "Governor", "lt_governor": "Lieutenant governor", "attorney general": "Attorney general", "secretary of state": "Secretary of State"}
FIX = {("nv", "Francisco V. Aguilar"): "D"}   # Open States has the wrong party (checked against Ballotpedia and the November 2026 results)


def officials(st, d):
    """Governor, lieutenant governor, attorney general and Secretary of State, as far as Open States lists them."""
    out = []
    for f in sorted((d / f"data/{st}/executive").glob("*.yml")):
        y = yaml.safe_load(open(f)); r = next((r for r in y["roles"] if r["type"] in POST and str(r.get("start_date") or "0") <= TODAY and str(r.get("end_date") or "9") > TODAY), None)
        if not r: continue
        of = (y.get("offices") or [{}])[0]; ps = y.get("party") or []
        out.append({"name": y["name"], "party": FIX.get((st, y["name"])) or (P(ps[-1]["name"]) if ps else ""), "post": POST[r["type"]], "until": str(r.get("end_date") or ""), "img": y.get("image") or "", "email": "" if re.search(r"legislature|@le\.", y.get("email") or "") else y.get("email") or "", "phone": of.get("voice") or "", "office": "", "url": next((l["url"] for l in y.get("links") or []), "")})
    return sorted(out, key=lambda m: list(POST.values()).index(m["post"]))


def build(st, cfg, races):
    d = CACHE / "people"
    if not d.exists(): subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", "https://github.com/openstates/people", str(d)], check=True)
    subprocess.run(["git", "-C", str(d), "checkout", "-q", "HEAD", "--", f"data/{st}/legislature", f"data/{st}/executive"], check=True)
    out = {l["id"]: {} for l in cfg["levels"] if l["id"] != "co"}; both = any(l.get("both") for l in cfg["levels"])
    for f in sorted((d / f"data/{st}/legislature").glob("*.yml")):
        y = yaml.safe_load(open(f)); r = next((r for r in y["roles"] if r["type"] in ("upper", "lower") and str(r.get("start_date") or "0") <= TODAY and str(r.get("end_date") or "9") > TODAY), None)
        if not r: continue
        q = re.search(r"\d+", str(r["district"])); k = str(int(q.group())) if q else str(r["district"]).strip().upper(); of = y.get("offices") or []; cap = next((o for o in of if o["classification"] == "capitol"), {}); dis = next((o for o in of if o["classification"] == "district"), {})
        m = {"name": y["name"], "party": P(y["party"][-1]["name"]), "img": y.get("image") or "", "email": y.get("email") or "", "phone": cap.get("voice") or dis.get("voice") or "", "office": dis.get("address") or cap.get("address") or "", "url": next((l["url"] for l in y.get("links") or []), "")}
        if both: m["post"] = "Senator" if r["type"] == "upper" else "Representative"
        out["lower" if both else r["type"]].setdefault(k, []).append(m)
    for L in out.values():
        for v in L.values(): v.sort(key=lambda m: (m.get("post") != "Senator", m["name"]))
    leg = yaml.load(get("https://raw.githubusercontent.com/unitedstates/congress-legislators/main/legislators-current.yaml").text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)); sen = []; reps = {}; one = next(l["n"] for l in cfg["levels"] if l["id"] == "cd") == 1
    for y in leg:
        t = y["terms"][-1]
        if t["state"] != st.upper() or t["end"] <= TODAY: continue
        b = y["id"]["bioguide"]; m = {"name": y["name"].get("official_full") or f"{y['name']['first']} {y['name']['last']}", "party": P(t["party"]), "img": f"https://unitedstates.github.io/images/congress/225x275/{b}.jpg", "email": "", "phone": t.get("phone", ""), "office": t.get("address", ""), "url": t.get("url", "")}
        if t["type"] == "sen": sen.append(m)
        else: reps["At-large" if one else str(t["district"])] = [m]; m["_last"] = y["name"]["last"]; m["_first"] = [y["name"].get(x) or "" for x in ("first", "nickname", "official_full")] + [y["id"].get("wikipedia") or ""]
    seated = TODAY >= SEATED
    if cfg.get("cd_redrawn") and not seated:   # today's members sit on the old lines, so show who was elected on the new ones
        by = {fold(m[0]["_last"]): m[0] for m in reps.values()}; new = {}
        for k, L in races["cd"].items():
            r = next((r for r in L if not r["post"]), L[0]); w = r["c"][r.get("w", 0)]; hit = next((m for l, m in by.items() if re.search(rf"\b{re.escape(l)}\b", fold(w[0])) and m["party"] == w[1] and any(fold(f)[:3] == fold(w[0])[:3] for f in m["_first"])), None)
            new[k] = [{**({a: b for a, b in hit.items()} if hit else {"img": "", "email": "", "phone": "", "office": "", "url": ""}), "name": hit["name"] if hit else w[0], "party": w[1], "since": "Elected November 2026, takes office January 3, 2027" + ("" if not hit else " (in the House now)")}]
        reps = new
    for m in [x for L in reps.values() for x in L]: m.pop("_last", None); m.pop("_first", None)
    out["cd"] = reps
    print("  officials", [(m["post"], m["name"], m["party"]) for m in officials(st, d)])
    for l in cfg["levels"]:
        if l["id"] != "co": print("  members", l["id"], sum(len(v) for v in out[l["id"]].values()), "vacant or missing:", l["n"] - len(out[l["id"]]))
    return {"districts": out, "senators": sen, "officials": officials(st, d), "as_of": TODAY}
