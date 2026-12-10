"""Upcoming city council (and board) meetings for cities on Legistar. Writes data/council_meetings.json.

Runs on GitHub's servers with the Capitol hearings job (.github/workflows/hearings.yml).

Legistar's public Web API (https://webapi.legistar.com/v1/{client}/events) needs no key for most cities.
1. Cities listed with a "legistar" client in data/city_info.json are always read.
2. It also tries likely client names for other large cities (e.g. "chandler"), and keeps one only if
   its meetings are clearly in Arizona: the meeting location mentions AZ/Arizona or the city's name.
   This guards against a same-named city in another state.

Run:  pip install requests && python scripts/council.py
"""
import json, re, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import requests

DATA = Path(__file__).resolve().parent.parent / "data"
API = "https://webapi.legistar.com/v1/{client}/events"
AZ = timezone(timedelta(hours=-7))
AHEAD, PAST = 45, 14
MIN_POP_TO_PROBE = 40000           # only guess client names for larger cities

S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})


def events(client, lo, hi):
    q = {"$filter": f"EventDate ge datetime'{lo}' and EventDate lt datetime'{hi}'", "$orderby": "EventDate", "$top": "200"}
    try:
        r = S.get(API.format(client=client), params=q, timeout=40)
    except requests.RequestException as e:
        print(f"  ! {client}: {e}")
        return None
    if r.status_code != 200:
        return None
    try:
        data = r.json()
    except ValueError:
        return None
    return data if isinstance(data, list) else None


def looks_arizona(evs, city):
    locs = " ".join((e.get("EventLocation") or "") for e in evs[:60])
    bodies = " ".join((e.get("EventBodyName") or "") for e in evs[:60])
    if "supervisors" in bodies.lower():                        # a county (e.g. Maricopa or Yuma County), not the city
        return False
    if re.search(r",?\s\b(?!AZ\b)[A-Z]{2}\b\s*\d{0,5}\s*$", locs.strip()) and not re.search(r"\bAZ\b|Arizona", locs):
        return False                                           # an address in another state
    return bool(re.search(r"\bAZ\b|Arizona", locs))


def candidates(city):
    base = re.sub(r"[^a-z]", "", city.lower())
    return [base, base + "az", "cityof" + base, "townof" + base]


def tidy(e, client):
    t = (e.get("EventTime") or "").strip()
    return {"date": (e.get("EventDate") or "")[:10], "time": t or None, "body": (e.get("EventBodyName") or "").strip(),
            "location": (e.get("EventLocation") or "").strip() or None,
            "agenda_url": e.get("EventAgendaFile") or None, "agenda_status": e.get("EventAgendaStatusName"),
            "details_url": e.get("EventInSiteURL") or f"https://{client}.legistar.com/Calendar.aspx",
            "video_url": e.get("EventVideoPath") or None,
            "cancelled": "cancel" in ((e.get("EventAgendaStatusName") or "") + " " + (e.get("EventComment") or "")).lower()}


def main():
    now = datetime.now(AZ); today = now.date()
    lo, hi = (today - timedelta(days=PAST)).isoformat(), (today + timedelta(days=AHEAD)).isoformat()
    info = json.loads((DATA / "city_info.json").read_text())["cities"]
    pops = {f["properties"]["name"]: f["properties"]["pop"] for f in json.loads((DATA / "cities.json").read_text())["features"]}
    prev = {}
    p = DATA / "council_meetings.json"
    if p.exists():
        prev = json.loads(p.read_text()).get("cities", {})

    out, errors = {}, []
    for city in sorted(info, key=lambda c: -pops.get(c, 0)):
        known = info[city].get("legistar")
        tries = [known] if known else (candidates(city) if pops.get(city, 0) >= MIN_POP_TO_PROBE else [])
        for client in tries:
            evs = events(client, lo, hi)
            time.sleep(0.4)
            if evs is None:
                if known:
                    errors.append(f"{city}: couldn't read the Legistar API")
                    if city in prev:
                        out[city] = prev[city]                 # keep the last good list
                continue
            if not known and not (evs and looks_arizona(evs, city)):
                continue                                       # empty, or a same-named city elsewhere
            out[city] = {"client": client, "calendar": f"https://{client}.legistar.com/Calendar.aspx",
                         "meetings": [tidy(e, client) for e in evs]}
            print(f"{city}: {client} — {len(evs)} meetings")
            break
    p.write_text(json.dumps({"source": "Legistar Web API (webapi.legistar.com)", "checked": now.isoformat(timespec="minutes"),
                             "window": {"from": lo, "to": hi}, "errors": errors, "cities": out}, indent=1))
    print(f"{len(out)} cities with meetings; errors: {errors or 'none'}")


if __name__ == "__main__":
    main()
