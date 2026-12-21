"""NOAA Hazard Mapping System smoke plumes for the day, near Arizona -> data/smoke.json.

HMS analysts draw smoke seen on satellite images (light, medium, heavy). The KML has no CORS header, so this
workflow saves the plumes that reach the Arizona area as a small JSON file the map can load.
"""
import json, re, datetime, requests

BOX = (-118.5, 29.0, -105.5, 39.5)   # Arizona plus a margin, lon/lat
out, used = [], None
for back in range(0, 3):
    d = datetime.datetime.utcnow().date() - datetime.timedelta(days=back)
    u = f"https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Smoke_Polygons/KML/{d:%Y/%m}/hms_smoke{d:%Y%m%d}.kml"
    r = requests.get(u, timeout=60, headers={"User-Agent": "az-district-map"})
    if r.status_code != 200 or "<Placemark" not in r.text:
        continue
    used = d
    for pm in re.findall(r"<Placemark>(.*?)</Placemark>", r.text, re.S):
        dens = re.search(r"(Light|Medium|Heavy)", pm)
        for coords in re.findall(r"<coordinates>(.*?)</coordinates>", pm, re.S):
            pts = []
            for t in coords.split():
                parts = t.split(",")
                if len(parts) >= 2:
                    pts.append([round(float(parts[0]), 3), round(float(parts[1]), 3)])
            if len(pts) < 3:
                continue
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            if max(xs) < BOX[0] or min(xs) > BOX[2] or max(ys) < BOX[1] or min(ys) > BOX[3]:
                continue
            out.append({"d": dens.group(1) if dens else "Light", "r": pts})
    break
json.dump({"date": used.isoformat() if used else None, "fetched": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ"), "source": "NOAA Hazard Mapping System", "plumes": out}, open("data/smoke.json", "w"), separators=(",", ":"))
print(used, len(out), "plumes near Arizona")
