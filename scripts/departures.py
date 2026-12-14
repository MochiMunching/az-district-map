"""Stop-by-stop timetables for every transit agency in schedules.py (Valley Metro, Sun Tran and smaller systems), so a bus stop card can show its next departures.

Each trip is stored once as a start time plus a "timing pattern" (its stops and the minutes after the start that it
reaches each one), for a typical weekday, Saturday and Sunday. Writes data/departures/<feed>.json.
"""
import csv, io, json, os, sys, zipfile, datetime as dt, requests
sys.path.insert(0, os.path.dirname(__file__))
from schedules import FEEDS, UA, rows, secs, active_days, pick_days

WANT = list(FEEDS)   # Valley Metro, Sun Tran and the smaller agencies in schedules.py


def build(key):
    agency, name, url = FEEDS[key]
    r = requests.get(url, headers=UA, timeout=300); r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    info = next(iter(rows(z, "feed_info.txt")), {}) or {}
    routes = {x["route_id"]: ((x.get("route_short_name") or "").strip() or (x.get("route_long_name") or "").strip()) for x in rows(z, "routes.txt")}
    trips = {x["trip_id"]: (x["route_id"], x["service_id"], (x.get("trip_headsign") or "").strip()) for x in rows(z, "trips.txt")}
    on = active_days(z); days = pick_days(on)
    keep = {tid for tid, (_, sid, _) in trips.items() if any(d in on.get(sid, ()) for d in days.values())}
    st = {}
    for x in rows(z, "stop_times.txt"):
        if x["trip_id"] not in keep: continue
        t = x.get("departure_time") or x.get("arrival_time")
        if t: st.setdefault(x["trip_id"], []).append((int(x["stop_sequence"]), x["stop_id"], secs(t) // 60))
    used = {s for l in st.values() for _, s, _ in l}
    stops, sidx = [], {}
    for x in rows(z, "stops.txt"):
        if x["stop_id"] in used:
            sidx[x["stop_id"]] = len(stops); stops.append([round(float(x["stop_lat"]), 5), round(float(x["stop_lon"]), 5), x.get("stop_name", "").strip()])
    pats, pidx, out = [], {}, {k: [] for k in days}
    for tid, l in st.items():
        l.sort(); start = l[0][2]; rid, sid, hs = trips[tid]
        # the last stop only drops off, so it is left out of departures
        k = (routes.get(rid, rid), hs, tuple(sidx[s] for _, s, _ in l[:-1]), tuple(m - start for _, _, m in l[:-1]))
        if not k[2]: continue
        if k not in pidx: pidx[k] = len(pats); pats.append([k[0], k[1], list(k[2]), list(k[3])])
        for dk, date in days.items():
            if date in on.get(sid, ()): out[dk].append([pidx[k], start])
    for v in out.values(): v.sort(key=lambda x: x[1])
    return {"feed": key, "agency": agency, "name": name, "source": url, "feed_end": info.get("feed_end_date"), "days": days,
            "stale": bool(days) and max(days.values()) < dt.date.today().strftime("%Y%m%d"),
            "updated": dt.date.today().isoformat(), "stops": stops, "pats": pats, "trips": out}


def main():
    os.makedirs("data/departures", exist_ok=True); ok = 0; index = {}
    for k in WANT:
        try:
            d = build(k); json.dump(d, open(f"data/departures/{k}.json", "w"), separators=(",", ":")); ok += 1
            index[d["agency"]] = k
            print(k, len(d["stops"]), "stops", len(d["pats"]), "patterns", {a: len(b) for a, b in d["trips"].items()}, os.path.getsize(f"data/departures/{k}.json"))
        except Exception as e:
            print("failed", k, e, file=sys.stderr)
    if not ok: sys.exit("no feeds")
    json.dump(index, open("data/departures/index.json", "w"), separators=(",", ":"))   # NTM agency key -> file


if __name__ == "__main__":
    main()
