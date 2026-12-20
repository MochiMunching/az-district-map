"""Daily pollen forecast for Arizona's cities and county centers -> data/pollen.json.

Uses Google's Pollen API (forecast:lookup), 3 days per point. Needs a GOOGLE_POLLEN_KEY repository secret; without
one it does nothing, so the Environment tab simply leaves pollen out. About 106 calls a day.
"""
import json, os, sys, time, datetime, pathlib
import requests

KEY = os.environ.get("GOOGLE_POLLEN_KEY", "").strip()
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "pollen.json"
URL = "https://pollen.googleapis.com/v1/forecast:lookup"

def points():
    pts = []
    for f in json.load(open(ROOT / "data" / "cities.json"))["features"]:
        la, lo = json.loads(f["properties"]["lbl"]) if isinstance(f["properties"]["lbl"], str) else f["properties"]["lbl"]
        pts.append({"name": f["properties"]["name"], "kind": "city", "lat": la, "lon": lo})
    for f in json.load(open(ROOT / "data" / "co.json"))["features"]:
        la, lo = json.loads(f["properties"]["lbl"]) if isinstance(f["properties"]["lbl"], str) else f["properties"]["lbl"]
        pts.append({"name": f["properties"]["name"] + " County", "kind": "county", "lat": la, "lon": lo})
    return pts

def idx(info):
    i = info.get("indexInfo") or {}
    return {"v": i.get("value"), "c": i.get("category")} if i else None

def lookup(p):
    for attempt in range(3):
        try:
            r = requests.get(URL, params={"key": KEY, "location.latitude": round(p["lat"], 4), "location.longitude": round(p["lon"], 4), "days": 3, "languageCode": "en", "plantsDescription": "false"}, timeout=40)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 403, 404):
                print(f"  {p['name']}: HTTP {r.status_code} {r.text[:200]}", file=sys.stderr); return None
        except requests.RequestException as e:
            print(f"  {p['name']}: {e}", file=sys.stderr)
        time.sleep(2 + attempt * 3)
    return None

def main():
    if not KEY:
        print("No GOOGLE_POLLEN_KEY secret: skipping the pollen forecast."); return 0
    out, ok = [], 0
    for p in points():
        j = lookup(p)
        if not j: continue
        days = []
        for d in j.get("dailyInfo", []):
            dt = d.get("date") or {}
            types = {t.get("code"): idx(t) for t in d.get("pollenTypeInfo", []) if t.get("code")}
            recs = next((t.get("healthRecommendations") for t in d.get("pollenTypeInfo", []) if t.get("healthRecommendations")), None)
            plants = [{"n": pl.get("displayName"), "t": (pl.get("plantDescription") or {}).get("type"), **(idx(pl) or {})}
                      for pl in d.get("plantInfo", []) if pl.get("inSeason") and (pl.get("indexInfo") or {}).get("value")]
            days.append({"d": f"{dt.get('year')}-{dt.get('month', 0):02d}-{dt.get('day', 0):02d}", "types": types,
                         "plants": sorted(plants, key=lambda x: -(x.get("v") or 0))[:6], "rec": (recs or [None])[0]})
        if days:
            out.append({**p, "days": days}); ok += 1
        time.sleep(0.2)
    if not ok:
        print("No pollen data came back; leaving the old file in place.", file=sys.stderr); return 1
    OUT.write_text(json.dumps({"updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
                               "source": "Google Pollen API", "points": out}, separators=(",", ":")))
    print(f"Pollen forecast for {ok} places written to {OUT}")
    # keep a rolling year of each place's levels for today (tree, grass, weed) so the app can show history
    hist_path = ROOT / "data" / "pollen_history.json"
    try: hist = json.loads(hist_path.read_text())
    except Exception: hist = {"days": {}}
    day = out[0]["days"][0]["d"] if out and out[0]["days"] else datetime.date.today().isoformat()
    hist["days"][day] = {p["name"]: [((p["days"][0]["types"].get(k) or {}).get("v")) for k in ("TREE", "GRASS", "WEED")] for p in out if p["days"]}
    hist["days"] = dict(sorted(hist["days"].items())[-400:])
    hist_path.write_text(json.dumps(hist, separators=(",", ":")))
    return 0

if __name__ == "__main__":
    sys.exit(main())
