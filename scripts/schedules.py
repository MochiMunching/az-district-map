"""Bus and rail schedule summaries from the agencies' own GTFS feeds (Valley Metro and Sun Tran directly; smaller
agencies through the Mobility Database's mirror of their feeds).

For each route: trips on a typical weekday, Saturday and Sunday, first and last
departure, and the usual gap between buses at rush hour and midday.
Writes data/schedules.json. Matched to the map's routes by agency + route number.
"""
import csv, io, json, zipfile, datetime as dt, statistics, sys, requests

FEEDS = {
    # key: (agency key in data/transport.json, name, GTFS url)
    "vm": ("90032;90034;90131;90136;90209", "Valley Metro",
           "https://phoenixopendata.com/dataset/3eae9a4a-98b9-40c8-8df7-8c00c1756235/resource/28ccc0a5-49c8-495c-b91f-193de5ce2cb7/download/googletransit.zip"),
    "st": ("90033", "Sun Tran / Sun Link", "https://www.suntran.com/wp-content/uploads/SunTranGTFS.zip"),
}
MDB = "https://storage.googleapis.com/storage/v1/b/mdb-latest/o/{}.zip?alt=media"
SMALL = {  # Mobility Database mirror of each agency's own feed
    "yuma": ("90233", "Yuma County Area Transit", "us-arizona-yuma-county-intergovernmental-public-transportation-authority-ycipta-gtfs-17"),
    "flag": ("90219", "Mountain Line (Flagstaff)", "us-arizona-mountain-line-transit-gtfs-1979"),
    "bull": ("91037", "Bullhead Area Transit", "us-arizona-bullhead-area-transit-system-gtfs-109"),
    "cott": ("91010", "Cottonwood Area Transit", "us-arizona-cottonwood-area-transit-cat-gtfs-158"),
    "bens": ("91114", "Benson Area Transit", "us-arizona-benson-area-transit-gtfs-229"),
    "king": ("91075", "Kingman Area Regional Transit", "us-arizona-kingman-kingman-area-re-gtfs-2855"),
    "cool": ("91096", "Cotton Express / CART (Coolidge)", "us-arizona-coolidge-city-of-coolidg-gtfs-2856"),
    "bisb": ("91121", "Bisbee Bus", "us-arizona-bisbee-bisbee-bus-gtfs-2857"),
    "sedo": ("99455", "Sedona Shuttle", "us-arizona-sedona-sedona-shuttle-gtfs-2858"),
    "copp": ("99286", "Copper Mountain Transit", "us-arizona-town-of-miami-copper-mountain-gtfs-2860"),
    "show": ("91001", "Show Low transit", "us-arizona-show-low-city-of-show-lo-gtfs-2863"),
    "doug": ("91052", "Douglas transit", "us-arizona-douglas-city-of-douglas-gtfs-2864"),
}
FEEDS.update({k: (a, n, MDB.format(f)) for k, (a, n, f) in SMALL.items()})
UA = {"User-Agent": "Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"}


def rows(z, name):
    if name not in z.namelist(): return []
    return csv.DictReader(io.TextIOWrapper(z.open(name), "utf-8-sig"))


def secs(t):
    h, m, s = (int(x) for x in t.strip().split(":")); return h * 3600 + m * 60 + s


def hhmm(s):
    h, m = divmod(s // 60, 60); h %= 24
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def active_days(z):
    """service_id -> set of dates (YYYYMMDD) it runs, from calendar + calendar_dates."""
    on = {}
    for r in rows(z, "calendar.txt"):
        a, b = dt.datetime.strptime(r["start_date"], "%Y%m%d").date(), dt.datetime.strptime(r["end_date"], "%Y%m%d").date()
        days = [r[d] == "1" for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")]
        d = a
        while d <= b:
            if days[d.weekday()]: on.setdefault(r["service_id"], set()).add(d.strftime("%Y%m%d"))
            d += dt.timedelta(days=1)
    for r in rows(z, "calendar_dates.txt"):
        s = on.setdefault(r["service_id"], set())
        (s.add if r["exception_type"] == "1" else s.discard)(r["date"])
    return on


def pick_days(on):
    """A typical Wednesday, Saturday and Sunday: the date of each weekday with the most service running."""
    count = {}
    for ds in on.values():
        for d in ds: count[d] = count.get(d, 0) + 1
    today = dt.date.today().strftime("%Y%m%d")
    best = {}
    for d, n in count.items():
        wd = dt.datetime.strptime(d, "%Y%m%d").weekday()
        k = {2: "wkd", 5: "sat", 6: "sun"}.get(wd)
        if not k: continue
        score = (n, d >= today, -abs(int(d) - int(today)))
        if k not in best or score > best[k][0]: best[k] = (score, d)
    return {k: v[1] for k, v in best.items()}


def gap(starts, lo, hi):
    s = sorted(x for x in starts if lo <= x < hi)
    g = [b - a for a, b in zip(s, s[1:]) if b > a]
    return round(statistics.median(g) / 60) if len(g) >= 2 else None


def feed(key):
    agency, name, url = FEEDS[key]
    r = requests.get(url, headers=UA, timeout=300); r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    info = next(iter(rows(z, "feed_info.txt")), {}) or {}
    rmeta = {x["route_id"]: ((x.get("route_short_name") or "").strip(), (x.get("route_long_name") or "").strip()) for x in rows(z, "routes.txt")}
    routes = {k: (s or l or k) for k, (s, l) in rmeta.items()}
    trips = {x["trip_id"]: (x["route_id"], x["service_id"], x.get("direction_id") or "0") for x in rows(z, "trips.txt")}
    first = {}
    for x in rows(z, "stop_times.txt"):
        t = x.get("departure_time") or x.get("arrival_time")
        if not t: continue
        seq = int(x["stop_sequence"]); tid = x["trip_id"]
        if tid not in first or seq < first[tid][0]: first[tid] = (seq, secs(t))
    freq = {}
    for x in rows(z, "frequencies.txt"):
        a, b, h = secs(x["start_time"]), secs(x["end_time"]), int(x["headway_secs"])
        freq.setdefault(x["trip_id"], []).extend(range(a, b, h))
    on = active_days(z); days = pick_days(on)
    out = {}
    for tid, (rid, sid, d) in trips.items():
        if tid not in first and tid not in freq: continue
        starts = freq.get(tid) or [first[tid][1]]
        for k, date in days.items():
            if date in on.get(sid, ()):
                o = out.setdefault(routes.get(rid, rid), {}).setdefault(k, {})
                o.setdefault(d, []).extend(starts)
    res = {}
    for short, by in out.items():
        e = {}
        for k, dirs in by.items():
            allst = [s for v in dirs.values() for s in v]
            e[k] = len(allst)
            if k == "wkd":
                main = max(dirs.values(), key=len)   # the direction with more trips
                e["first"], e["last"] = hhmm(min(allst)), hhmm(max(allst))
                e["allday"] = max(allst) - min(allst) >= 23 * 3600
                e["peak"] = gap(main, 6 * 3600, 9 * 3600) or gap(main, 15 * 3600, 18 * 3600)
                e["mid"] = gap(main, 10 * 3600, 14 * 3600)
                e["eve"] = gap(main, 19 * 3600, 22 * 3600)
        res[short] = e
    for rid, (sn, ln) in rmeta.items():   # also findable by long name, for agencies whose routes have no number
        if ln and routes[rid] in res: res.setdefault("L:" + ln.lower(), res[routes[rid]])
    return {"agency": agency, "name": name, "source": url, "feed_version": info.get("feed_version"),
            "feed_start": info.get("feed_start_date"), "feed_end": info.get("feed_end_date"),
            "days": days, "stale": bool(days) and max(days.values()) < dt.date.today().strftime("%Y%m%d"), "routes": res}


def main():
    out = {"updated": dt.date.today().isoformat(), "feeds": {}}
    for k in FEEDS:
        try:
            out["feeds"][k] = feed(k); print(k, len(out["feeds"][k]["routes"]), "routes", out["feeds"][k]["days"])
        except Exception as e:
            print("feed failed", k, e, file=sys.stderr)
    if not out["feeds"]: sys.exit("no feeds")
    json.dump(out, open("data/schedules.json", "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
