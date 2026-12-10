"""Local news for each legislative district, congressional district and county. Writes data/news.json.

Runs on GitHub's servers three times a day (.github/workflows/news.yml).

Sources
1. GDELT DOC 2.0 API (https://api.gdeltproject.org/api/v2/doc/doc), a free news search over
   thousands of outlets, and Google News search RSS; no keys. One query per area on each:
     legislative district  the district's state senator and representatives by full name, plus "Arizona"
                           (from Jan 11, 2027 the members-elect of the 58th Legislature)
     congressional district  the district's U.S. representative and the 2026 race's top vote-getter
     county                "<Name> County" plus "Arizona"
2. RSS feeds of Arizona newsrooms, matched against the same names, plus each county's cities and
   towns for county feeds.
Only headlines, outlets, dates and links are kept; the map links to the original article.

Run:  pip install requests && python scripts/news.py
"""
import email.utils, json, re, time, unicodedata, xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
import requests

DATA = Path(__file__).resolve().parent.parent / "data"
GDELT = "https://api.gdeltproject.org/api/v2/doc/doc"
GNEWS = "https://news.google.com/rss/search"
TIME_BUDGET = 13 * 60                     # stop querying after this many seconds and keep earlier results for the rest
START = time.monotonic()
GDELT_OK = [True]                         # turned off for the rest of the run after repeated failures
DAYS, PER_AREA = 21, 15
NEW_LEGISLATURE = date(2027, 1, 11)
FEEDS = {  # Arizona newsrooms with public RSS feeds
    "Arizona Mirror": "https://azmirror.com/feed/",
    "Arizona Capitol Times": "https://azcapitoltimes.com/feed/",
    "Arizona Luminaria": "https://azluminaria.org/feed/",
    "Cronkite News": "https://cronkitenews.azpbs.org/feed/",
    "Arizona Agenda": "https://www.arizonaagenda.com/feed",
}
# U.S. House members serving now (119th Congress), by district
HOUSE_NOW = {1: "David Schweikert", 2: "Eli Crane", 3: "Yassamin Ansari", 4: "Greg Stanton", 5: "Andy Biggs",
             6: "Juan Ciscomani", 7: "Adelita Grijalva", 8: "Abraham Hamadeh", 9: "Paul Gosar"}
# city names that are also common words or other places' names: county feeds don't match on these
AMBIGUOUS = {"Page", "Globe", "Douglas", "Surprise", "Maricopa", "Florence", "Peoria", "Glendale", "Kingman", "Pima"}
SOCIAL = {"facebook", "instagram", "x", "x.com", "twitter", "youtube", "tiktok", "linkedin", "reddit", "threads"}
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})
NOW = datetime.now(timezone.utc)


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn")


def clean_name(n):
    n = re.sub(r'["“”][^"“”]*["“”]', " ", n)          # drop nicknames
    n = re.sub(r"\b(Jr|Sr|II|III|IV)\.?$", "", n.strip()).strip(" ,")
    return re.sub(r"\s+", " ", n)


def areas():
    ld = json.loads((DATA / "ld.json").read_text(encoding="utf-8"))
    cd = json.loads((DATA / "cd.json").read_text(encoding="utf-8"))
    co = json.loads((DATA / "co.json").read_text(encoding="utf-8"))
    el = json.loads((DATA / "elections.json").read_text(encoding="utf-8"))
    out = []
    key = "elect" if date.today() >= NEW_LEGISLATURE else None
    for f in ld["features"]:
        i = json.loads(f["properties"]["info"]); d = f["properties"]["district"]
        people = (i.get(key) if key else None) or i["members"]
        if not key:                                   # until January: current members plus the members-elect
            people = people + [m for m in i.get("elect", []) if m["name"] not in {p["name"] for p in people}]
        out.append(("ld", str(d), sorted({clean_name(m["name"]) for m in people}), ["Arizona"]))
    for f in cd["features"]:
        d = f["properties"]["district"]; names = {HOUSE_NOW[d]}
        own = (el["cd"].get(str(d)) or {}).get("own26") or []
        cands = [c for c in own if "n" in c]
        if cands: names.add(clean_name(max(cands, key=lambda c: c["v"])["n"]))
        out.append(("cd", str(d), sorted(names), ["Arizona"]))
    for f in co["features"]:
        n = f["properties"]["name"]; i = json.loads(f["properties"]["info"])
        out.append(("co", n, [f"{n} County"], ["Arizona"], [c["name"] for c in i["cities"] if c["pop"] >= 5000 and c["name"] not in AMBIGUOUS]))
    return out


def gnews(names, extra):
    """Google News search RSS: same query, as a second source."""
    q = "(" + " OR ".join(f'"{n}"' for n in names) + ")" + " " + " ".join(extra) + f" when:{DAYS}d"
    try:
        r = S.get(GNEWS, params={"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"}, timeout=30)
        root = ET.fromstring(r.content)
    except Exception as e:
        print(f"  ! Google News: {type(e).__name__}"); return None
    out = []
    for it in root.iter("item"):
        t = (it.findtext("title") or "").strip(); link = (it.findtext("link") or "").strip()
        src = (it.findtext("source") or "").strip()
        if src and t.endswith(" - " + src): t = t[: -len(src) - 3]
        try: when = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "")
        except (TypeError, ValueError): continue
        if t and link and NOW - when <= timedelta(days=DAYS):
            out.append({"title": t, "url": link, "source": src or "Google News", "date": when.astimezone(timezone.utc).isoformat(timespec="minutes"), "via": "Google News"})
    return out


def gdelt(names, extra):
    if not GDELT_OK[0]:
        return None
    q = "(" + " OR ".join(f'"{n}"' for n in names) + ")" if len(names) > 1 else f'"{names[0]}"'
    q += " " + " ".join(extra) + " sourcelang:english"
    params = {"query": q, "mode": "artlist", "maxrecords": "75", "format": "json", "timespan": f"{DAYS}d", "sort": "datedesc"}
    for attempt in range(2):
        try:
            r = S.get(GDELT, params=params, timeout=25)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                GDELT_FAILS[0] = 0
                return r.json().get("articles", [])
            print(f"  ! GDELT {r.status_code}: {r.text[:100]!r}")
        except (requests.RequestException, ValueError) as e:
            print(f"  ! GDELT: {type(e).__name__}")
        time.sleep(6)
    GDELT_FAILS[0] += 1
    if GDELT_FAILS[0] >= 3:
        GDELT_OK[0] = False; print("  ! GDELT keeps failing; using the other sources for the rest of this run")
    return None


GDELT_FAILS = [0]


def gdelt_date(s):
    try: return datetime.strptime(s, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError): return None


def feeds():
    items = []
    for name, url in FEEDS.items():
        try:
            r = S.get(url, timeout=40)
            root = ET.fromstring(r.content)
        except Exception as e:
            print(f"  ! feed {name}: {type(e).__name__}"); continue
        n = 0
        for it in root.iter("item"):
            t = (it.findtext("title") or "").strip(); link = (it.findtext("link") or "").strip()
            desc = re.sub(r"<[^>]+>", " ", it.findtext("description") or "")
            cats = " ".join(c.text or "" for c in it.findall("category"))
            when = None
            try: when = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "")
            except (TypeError, ValueError): pass
            if t and link and when and NOW - when <= timedelta(days=DAYS):
                items.append({"title": t, "url": link, "source": name, "date": when.astimezone(timezone.utc).isoformat(timespec="minutes"),
                              "_text": fold(" ".join([t, desc, cats]))}); n += 1
        print(f"feed {name}: {n} recent items")
    return items


def mentions(text, term, case=False):
    return re.search(r"(?<![A-Za-z])" + re.escape(fold(term)) + r"(?![A-Za-z])", text, 0 if case else re.I) is not None


def main():
    prev = json.loads((DATA / "news.json").read_text()) if (DATA / "news.json").exists() else {}
    rss = feeds()
    out, errors = {"ld": {}, "cd": {}, "co": {}}, []
    for a in areas():
        lv, key, names, extra = a[:4]; cities = a[4] if len(a) > 4 else []
        got = {}
        if time.monotonic() - START > TIME_BUDGET:
            for x in (prev.get(lv, {}).get(key) or []): got[x["url"]] = x
            arts = gn = []; errors.append(f"{lv} {key}: out of time, kept earlier results")
        else:
            arts = gdelt(names, extra)
            gn = gnews(names, extra) or []
            for x in gn: got.setdefault(x["url"], x)
        if arts is None:
            if not gn:
                errors.append(f"{lv} {key}: news search unavailable")
                for x in (prev.get(lv, {}).get(key) or []):       # keep the last good items for this area
                    got.setdefault(x["url"], x)
        else:
            for x in arts:
                d = gdelt_date(x.get("seendate"))
                if not d or not x.get("url") or not x.get("title"): continue
                got[x["url"]] = {"title": x["title"].strip(), "url": x["url"], "source": x.get("domain") or urlparse(x["url"]).netloc,
                                 "date": d.isoformat(timespec="minutes"), "via": "GDELT"}
        for it in rss:
            hit = next((t for t in names if mentions(it["_text"], t)), None) or \
                  next((c for c in cities if mentions(it["_text"], c, case=True)), None)
            if hit:
                got.setdefault(it["url"], {k: it[k] for k in ("title", "url", "source", "date")} | {"via": "RSS", "match": hit})
        seen, items = set(), []
        for x in got.values():
            x["title"] = re.sub(r"\s+", " ", x["title"]).strip()[:220]
        for x in sorted(got.values(), key=lambda x: x["date"], reverse=True):
            if x["source"].lower() in SOCIAL or not x["title"]: continue
            t = re.sub(r"\W+", " ", x["title"].lower()).strip()
            if t in seen: continue
            seen.add(t); items.append(x)
        out[lv][key] = items[:PER_AREA]
        print(f"{lv} {key}: {len(items[:PER_AREA])} items")
        if GDELT_OK[0]: time.sleep(5.5)                            # GDELT asks for one request every 5 seconds
    res = {"checked": NOW.isoformat(timespec="minutes"), "days": DAYS, "errors": errors[:10],
           "sources": {"search": ["GDELT DOC 2.0 API", "Google News search RSS"], "feeds": FEEDS},
           "note": "Headlines that mention a district's legislators or U.S. representative, or a county by name (or, in Arizona newsroom feeds, "
                   "one of its cities). Links go to the original articles.", **out}
    (DATA / "news.json").write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
    print(f"done; {len(errors)} areas fell back to earlier results")


if __name__ == "__main__":
    main()
