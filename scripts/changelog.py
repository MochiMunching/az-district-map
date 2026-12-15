"""What changed in the data since the last run: each run summarises the files (hearing and calendar keys, money and
registration totals, a fingerprint of the rest), compares that with the summary kept from the previous run, and appends a
dated entry to data/changelog.json (last 60 days). Runs at the end of the daily workflow, so it also sees what the other
workflows (hearings, news, bills...) committed in between."""
import json, hashlib, datetime as dt

def load(f):
    try: return json.load(open(f"data/{f}", encoding="utf-8"))
    except Exception: return None

GENERIC = ["precinct_results", "elections", "turnout", "measures", "schools", "population", "housing", "taxes", "heat", "broadband", "transport", "schedules", "bills", "energy", "water", "commute", "city_economy", "council_meetings"]
LABEL = {"precinct_results": "Precinct results", "elections": "Election results by district", "turnout": "Turnout", "measures": "Ballot measure results", "schools": "School data", "population": "Population estimates",
         "housing": "Housing prices and rents", "taxes": "Tax data", "heat": "Heat data", "broadband": "Broadband coverage", "transport": "Transportation data", "schedules": "Transit schedules", "bills": "Bills and votes",
         "energy": "Energy data", "water": "Water data", "commute": "Commute data", "city_economy": "City economies", "council_meetings": "City council meetings"}

def summary():
    s = {}
    h = load("hearings.json"); s["hearings"] = sorted({x.get("agenda_url") or x["date"] + x["committee"] for x in (h or {}).get("hearings", [])})
    s["hearing_dates"] = {(x.get("agenda_url") or x["date"] + x["committee"]): x["date"] for x in (h or {}).get("hearings", [])}
    c = load("calendar.json"); s["calendar"] = sorted(f"{e['date']}|{e['title']}" for e in (c or {}).get("events", []))
    m = load("money.json"); s["money"] = sum(x["income"] for x in (m or {}).get("candidates", []))
    r = load("registration.json"); st = (r or {}).get("state"); s["reg"] = st.get("T") if isinstance(st, dict) else None
    n = load("news.json"); s["news"] = sorted({i.get("url") or i.get("u") or i.get("t", "") for lv in ("ld", "cd", "co") for v in ((n or {}).get(lv) or {}).values() for i in (v or [])})
    v = load("vote_centers.json"); s["vote_centers"] = {k: len(l) for k, l in ((v or {}).get("counties") or {}).items()}
    k = load("candidates.json"); s["candidates"] = len((k or {}).get("candidates", []))
    for f in GENERIC:
        d = load(f + ".json")
        if d is not None:
            for x in ("updated", "checked"): d.pop(x, None) if isinstance(d, dict) else None   # a new timestamp alone isn't a change
            s["fp_" + f] = hashlib.md5(json.dumps(d, sort_keys=True).encode()).hexdigest()
    return s

def diff(a, b):
    out = []
    nh = [x for x in b["hearings"] if x not in set(a.get("hearings", []))]
    if nh: out.append(("hearings.json", f"{len(nh)} new Capitol hearing{'s' if len(nh) > 1 else ''} posted, the first on {min(b['hearing_dates'][x] for x in nh)}"))
    for e in [x for x in b["calendar"] if x not in set(a.get("calendar", []))][:6]: d, t = e.split("|", 1); out.append(("calendar.json", f"New date: {t} ({d})"))
    if a.get("money") is not None and b["money"] != a["money"]: out.append(("money.json", f"Campaign money reported: ${b['money']:,} raised in all ({b['money'] - a['money']:+,})"))
    if a.get("reg") and b["reg"] and a["reg"] != b["reg"]: out.append(("registration.json", f"Active registered voters statewide: {b['reg']:,} ({b['reg'] - a['reg']:+,})"))
    nn = len([x for x in b["news"] if x not in set(a.get("news", []))])
    if nn: out.append(("news.json", f"{nn} new local news headline{'s' if nn > 1 else ''}"))
    for c, n in b["vote_centers"].items():
        if a.get("vote_centers", {}).get(c) not in (None, n): out.append(("vote_centers.json", f"{c} County voting locations: {n} (was {a['vote_centers'][c]})"))
    if a.get("candidates") not in (None, b["candidates"]): out.append(("candidates.json", f"Candidates: {b['candidates']} (was {a['candidates']})"))
    for f in GENERIC:
        k = "fp_" + f
        if a.get(k) and b.get(k) and a[k] != b[k]: out.append((f + ".json", LABEL[f] + " updated"))
    return out

def main():
    log = load("changelog.json") or {"entries": []}
    now = summary(); prev = load("changelog_state.json")   # the previous run's summary, kept out of the file the app loads
    items = [{"file": f, "what": w} for f, w in diff(prev, now)] if prev else []
    today = dt.date.today().isoformat()
    if items:
        e = next((e for e in log["entries"] if e["date"] == today), None)
        if e: e["items"] += [i for i in items if i not in e["items"]]
        else: log["entries"].append({"date": today, "items": items})
    cut = (dt.date.today() - dt.timedelta(days=60)).isoformat()
    log["entries"] = [e for e in log["entries"] if e["date"] >= cut]; log.pop("state", None)
    json.dump(log, open("data/changelog.json", "w"), separators=(",", ":")); json.dump(now, open("data/changelog_state.json", "w"), separators=(",", ":"))
    print(len(items), "changes recorded" + ("" if prev else " (first run: summary saved, changes start next run)"))

if __name__ == "__main__":
    main()
