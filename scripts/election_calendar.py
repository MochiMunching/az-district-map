"""Upcoming Arizona election dates and campaign-finance report deadlines from the Secretary of State's calendar page.
Writes data/calendar.json: events [{date, title, kind, election}] (past events dropped by the app, not here).

Only dates the Secretary of State has published are included; 2027 local election dates appear once the office posts them.
"""
import re, html, json, datetime as dt, requests

URL = "https://azsos.gov/elections/calendar-dates"
UA = {"User-Agent": "Mozilla/5.0 (az-district-map; +https://mochimunching.github.io/az-district-map/)"}
DATE = r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}), (\d{4})"
d = lambda s: dt.datetime.strptime(re.sub(r"\s+", " ", s).strip().replace(",", ""), "%B %d %Y").date().isoformat()

def main():
    t = requests.get(URL, headers=UA, timeout=120).text
    t = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", "", t, flags=re.S)
    L = [x.strip() for x in html.unescape(re.sub(r"<[^>]+>", "\n", t)).split("\n") if x.strip()]
    ev = []
    # election dates: a heading "<date> ... Election", then pairs of (date, what happens)
    cur = None
    for i, x in enumerate(L):
        m = re.fullmatch(DATE + r"\s+(.*Election)", x)
        if m: cur = x; continue
        if cur and re.fullmatch(DATE, x) and i + 1 < len(L) and not re.fullmatch(DATE, L[i + 1]):
            what = L[i + 1]; kind = "election" if re.search(r"Election Day", what) else "register" if "register" in what.lower() else "early" if "Early voting" in what else "uoc" if "UOCAVA" in what else "canvass"
            ev.append({"date": d(x), "title": what.replace(" at 11:59 p.m.", " (11:59 p.m.)"), "kind": kind, "election": re.sub(r"\s+", " ", cur)})
        if x.startswith("Category"): cur = None
    # campaign finance: "<year> Quarter n" / "<year> Pre-General Election" rows followed by period and filing window
    for i, x in enumerate(L):
        if re.fullmatch(r"\d{4} (Quarter \d|Pre-Primary Election|Post-Primary Election|Pre-General Election|Post-General Election)( ?\(Quarter \d\))?", x) and i + 4 < len(L):
            m = re.match(r"\w{3}, " + DATE + r" -", L[i + 3]); n = re.match(r"\w{3}, " + DATE, L[i + 4])
            if m and n: ev.append({"date": d(" ".join(n.groups()[:2]) + " " + n.group(3)), "title": f"Campaign finance report due: {x}", "kind": "finance", "election": "Candidate committees"})
    for i, x in enumerate(L):
        if x == "General Election Date" and i + 1 < len(L) and re.fullmatch(DATE, L[i + 1]):
            ev.append({"date": d(L[i + 1]), "title": "General Election Day", "kind": "election", "election": f"{L[i + 1]} General Election"})
        if x == "Initiative Filings Due Date" and i + 1 < len(L) and re.fullmatch(DATE, L[i + 1]):
            ev.append({"date": d(L[i + 1]), "title": "Initiative petitions due", "kind": "measure", "election": "Ballot measures"})
    seen, out = set(), []
    for e in sorted(ev, key=lambda e: (e["date"], e["title"])):
        k = (e["date"], e["title"])
        if k not in seen: seen.add(k); out.append(e)
    json.dump({"source": URL, "updated": dt.date.today().isoformat(), "events": out}, open("data/calendar.json", "w"), separators=(",", ":"), indent=None)
    print(len(out), "events;", sum(e["date"] >= dt.date.today().isoformat() for e in out), "upcoming")

if __name__ == "__main__":
    main()
