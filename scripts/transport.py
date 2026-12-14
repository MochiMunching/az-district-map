"""Transportation layers for the map: airports, transit, rail and Amtrak, and highway traffic volumes.

Writes data/transport.json (airports, transit, rail, Amtrak) and data/traffic.json (traffic volumes, loaded only
when that layer is switched on). Runs on GitHub Actions (transport.yml); the Claude workspace can't reach these servers.

Sources
  - Airports: FAA airport records via the Bureau of Transportation Statistics NTAD "Aviation Facilities" layer,
    and FAA passenger boardings (enplanements) and all-cargo landed weight for the latest calendar year.
  - Transit: BTS National Transit Map (routes and rail stops, built from each agency's GTFS feed).
  - Rail: BTS North American Rail Network lines; Amtrak stations (BTS NTAD).
  - Traffic: ADOT Highway Performance Monitoring System, average annual daily traffic (AADT) by road segment.
A source that fails keeps its part of the last good file.
"""
import io, json, math, re, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
ENV = {"geometry": "-114.82,31.33,-109.04,37.01", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}
NTAD = "https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services"
ADOT = "https://services6.arcgis.com/clPWQMwZfdWn4MQZ/arcgis/rest/services"
FAA = "https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger/"

def query(url, where="1=1", fields="*", geom=True, offset=None, page=2000, env=True):
    """Every matching feature of an ArcGIS layer, in WGS84, paged."""
    out, off = [], 0
    while True:
        p = {"where": where, "outFields": fields, "returnGeometry": str(geom).lower(), "outSR": 4326, "f": "json", "resultOffset": off, "resultRecordCount": page}
        if env: p.update(ENV)
        if geom and offset: p.update(maxAllowableOffset=offset, geometryPrecision=5)
        for attempt in range(4):
            try:
                j = S.get(url + "/query", params=p, timeout=180).json(); break
            except Exception as e:
                if attempt == 3: raise
                print("  retry", e)
        if "error" in j: raise RuntimeError(f"{url}: {j['error']}")
        f = j.get("features", []); out += f
        if not f or (not j.get("exceededTransferLimit") and len(f) < page): return out
        off += len(f)

def paths(g, nd=4):
    return [[[round(x, nd), round(y, nd)] for x, y in p] for p in (g or {}).get("paths", []) if len(p) > 1]

def plen(p): return sum(math.hypot((b[0] - a[0]) * math.cos(math.radians(a[1])), b[1] - a[1]) for a, b in zip(p, p[1:])) * 69.0  # miles

# ---------- places, to name transit services by the cities they run in ----------
def ring_has(r, x, y):
    c = False; j = len(r) - 1
    for i in range(len(r)):
        (xi, yi), (xj, yj) = r[i], r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: c = not c
        j = i
    return c
CITIES = []
for f in json.loads((DATA / "cities.json").read_text())["features"]:
    g = f["geometry"]; polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    xs = [x for p in polys for x, _ in p[0]]; ys = [y for p in polys for _, y in p[0]]
    CITIES.append((f["properties"]["name"], polys, (min(xs), min(ys), max(xs), max(ys))))
TRIBAL = []
for f in json.loads((DATA / "tribal.json").read_text())["features"]:
    g = f["geometry"]; polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    xs = [x for p in polys for x, _ in p[0]]; ys = [y for p in polys for _, y in p[0]]
    TRIBAL.append((f["properties"]["name"], polys, (min(xs), min(ys), max(xs), max(ys))))
def tribal_at(x, y):
    for n, polys, (a, b, c, d) in TRIBAL:
        if a <= x <= c and b <= y <= d and any(ring_has(p[0], x, y) for p in polys): return n
    return None
def city_at(x, y):
    for n, polys, (a, b, c, d) in CITIES:
        if a <= x <= c and b <= y <= d and any(ring_has(p[0], x, y) for p in polys): return n
    return None

# ---------- airports ----------
def faa_sheet(name, key_cols):
    import openpyxl
    r = S.get(FAA + name, timeout=120); r.raise_for_status()
    ws = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True).worksheets[0]
    rows = [[c for c in row] for row in ws.iter_rows(values_only=True)]
    hi = next(i for i, row in enumerate(rows) if row and "Locid" in [str(c).strip() for c in row if c])
    head = [re.sub(r"\s+", " ", str(c or "")).strip() for c in rows[hi]]
    out = {}
    for row in rows[hi + 1:]:
        d = dict(zip(head, row))
        if str(d.get("ST", "")).strip() != "AZ": continue
        out[str(d["Locid"]).strip()] = [d.get(k) for k in key_cols(head)] + [str(d.get("Hub") or "").strip()]
    return out

def latest_faa(kind):
    """FAA's newest calendar-year file (CY2025 first, falling back a year at a time)."""
    y = datetime.now().year
    for cy in range(y, y - 4, -1):
        name = f"arp-cy{cy}-all-enplanements.xlsx" if kind == "enp" else f"ARP-CY{cy}-all-cargo-airports.xlsx"
        try:
            cols = (lambda h: [c for c in h if re.match(r"CY \d\d Enplanements", c)][:2]) if kind == "enp" else (lambda h: [c for c in h if "Landed Weight" in c][:2])
            return cy, faa_sheet(name, cols)
        except Exception as e:
            print(f"  FAA {name}: {e}")
    return None, {}

OWN = {"PU": "Public", "PR": "Private", "MA": "Air Force", "MN": "Navy", "MR": "Army", "CG": "Coast Guard"}
HUB = {"L": "Large hub", "M": "Medium hub", "S": "Small hub", "N": "Nonhub"}
def airports():
    fs = query(f"{NTAD}/NTAD_Aviation_Facilities/FeatureServer/0", where="SITE_TYPE_CODE='A' AND STATE_CODE='AZ'", geom=False, env=False)
    ecy, enp = latest_faa("enp"); ccy, cargo = latest_faa("cargo")
    out = []
    for f in fs:
        a = f["attributes"]; i = (a.get("ARPT_ID") or "").strip()
        if (a.get("ARPT_STATUS") or "O") != "O": continue
        if a.get("FACILITY_USE_CODE") != "PU" and i not in enp and not (a.get("OWNERSHIP_TYPE_CODE") or "").startswith("M"): continue
        e, c = enp.get(i), cargo.get(i)
        out.append({"id": i, "icao": (a.get("ICAO_ID") or "").strip() or None, "n": (a.get("ARPT_NAME") or "").title(), "city": (a.get("CITY") or "").title(),
                    "co": (a.get("COUNTY_NAME") or "").title(), "lat": round(a["LAT_DECIMAL"], 5), "lon": round(a["LONG_DECIMAL"], 5),
                    "own": OWN.get(a.get("OWNERSHIP_TYPE_CODE"), a.get("OWNERSHIP_TYPE_CODE")), "use": "Public use" if a.get("FACILITY_USE_CODE") == "PU" else "Private use",
                    "elev": a.get("ELEV"), "acres": a.get("ACREAGE"), "tower": (a.get("TWR_TYPE_CODE") or "").startswith("ATCT"),
                    "cert": bool((a.get("FAR_139_TYPE_CODE") or "").strip()), "joint": a.get("JOINT_USE_FLAG") == "Y", "fuel": (a.get("FUEL_TYPES") or "").strip() or None,
                    "enp": [int(float(e[0] or 0)), int(float(e[1] or 0))] if e else None, "hub": HUB.get(e[2]) if e and e[2] in HUB else ("General aviation" if e else None),
                    "cargo": [int(float(c[0] or 0)), int(float(c[1] or 0))] if c else None})
    out.sort(key=lambda x: -((x["enp"] or [0])[0]))
    print(f"airports: {len(out)} ({sum(1 for x in out if x['enp'])} with passenger counts, CY{ecy})")
    return out, {"enplanements_year": ecy, "cargo_year": ccy}

# ---------- transit ----------
AGENCY = {"90032;90034;90131;90136;90209": "Valley Metro", "90033": "Sun Tran / Sun Link (Tucson)", "90005": "Navajo Transit System"}
MODE = {"0": "Light rail / streetcar", "1": "Subway", "2": "Rail", "3": "Bus", "4": "Ferry", "5": "Cable car", "11": "Trolleybus"}
def transit():
    fs = query(f"{NTAD}/NTAD_National_Transit_Map_Routes/FeatureServer/0", offset=0.0003)
    routes, area, tarea = {}, defaultdict(Counter), defaultdict(Counter)
    for f in fs:
        a = f["attributes"]; ps = paths(f.get("geometry"))
        if not ps: continue
        k = (a["ntd_id"], a.get("route_short_name") or "", a.get("route_long_name") or "")
        r = routes.setdefault(k, {"a": a["ntd_id"], "s": (a.get("route_short_name") or "").strip(), "l": (a.get("route_long_name") or "").strip(),
                                  "m": MODE.get(str(a.get("route_type") or "").strip(), (a.get("route_type_text") or "Bus").strip() or "Bus"),
                                  "c": "#" + a["route_color"] if re.fullmatch(r"[0-9A-Fa-f]{6}", a.get("route_color") or "") else None, "g": []})
        for p in ps:
            if p not in r["g"]: r["g"].append(p)
        for p in ps[:1]:
            for x, y in p[:: max(1, len(p) // 6)]:
                c = city_at(x, y)
                if c: area[a["ntd_id"]][c] += 1
                else:
                    t = tribal_at(x, y)
                    if t: tarea[a["ntd_id"]][t] += 1
    agencies = {}
    for nid in {r["a"] for r in routes.values()}:
        top = [c for c, _ in area[nid].most_common(3)]
        trib = [t for t, _ in tarea[nid].most_common(1)]
        agencies[nid] = {"n": AGENCY.get(nid) or (f"{top[0]} area transit" if top else f"{trib[0]} transit" if trib else f"Rural transit (NTD {nid})"), "cities": top, "ntd": nid}
    for r in routes.values(): r["mi"] = round(max(plen(p) for p in r["g"]), 1)
    st = query(f"{NTAD}/NTAD_National_Transit_Map_Stops/FeatureServer/0", where="stop_type IN ('0','1','2')", fields="ntd_id,stop_name,stop_lat,stop_lon,location_type,parent_station")
    seen, stations = set(), []
    for f in st:
        a = f["attributes"]; nm = re.sub(r"\s*/\s*", " / ", (a.get("stop_name") or "").strip())
        key = (a["ntd_id"], re.sub(r"\W", "", nm.lower()))
        if not nm or key in seen: continue
        seen.add(key); stations.append({"n": nm, "a": a["ntd_id"], "lat": round(a["stop_lat"], 5), "lon": round(a["stop_lon"], 5)})
    print(f"transit: {len(routes)} routes from {len(agencies)} agencies, {len(stations)} rail stations")
    return {"agencies": agencies, "routes": sorted(routes.values(), key=lambda r: (r["a"], r["m"] != "Light rail / streetcar", r["s"].zfill(4))), "stations": stations}

# ---------- rail and Amtrak ----------
RR = {"UP": "Union Pacific", "BNSF": "BNSF Railway", "CBRY": "Copper Basin Railway", "USG": "U.S. Government", "AZER": "Arizona Eastern Railway",
      "ARZC": "Arizona & California Railroad", "GCRX": "Grand Canyon Railway", "APA": "Apache Railway", "KGTR": "Kingman Terminal Railroad",
      "SPV": "San Pedro & Southwestern Railroad", "AZCR": "Arizona Central Railroad (Verde Canyon)", "SMA": "San Manuel Arizona Railroad",
      "BMLP": "Black Mesa & Lake Powell Railroad", "PVTX": "Private track", "AMTK": "Amtrak"}
NET = {"M": "Main line", "I": "Industrial / branch", "O": "Other track"}
AMTRAK_ROUTES = {"KNG": "Southwest Chief", "WIP": "Southwest Chief", "FLG": "Southwest Chief", "WLO": "Southwest Chief",
                 "YUM": "Sunset Limited / Texas Eagle", "MRC": "Sunset Limited / Texas Eagle", "TUS": "Sunset Limited / Texas Eagle", "BEN": "Sunset Limited / Texas Eagle"}
def rail():
    fs = query(f"{NTAD}/NTAD_North_American_Rail_Network_Lines/FeatureServer/0", where="STATEAB='AZ' AND NET IN ('M','I','O')",
               fields="RROWNER1,TRKRGHTS1,NET,PASSNGR,SUBDIV,TRACKS,MILES", offset=0.0003)
    # merge pieces that share owner, class, subdivision and passenger service
    groups = defaultdict(lambda: {"g": [], "mi": 0.0, "tracks": 0})
    for f in fs:
        a = f["attributes"]; ps = paths(f.get("geometry"))
        if not ps: continue
        k = (a.get("RROWNER1") or "?", a.get("NET"), re.sub(r"\((\w+)\)", lambda m: "(" + m.group(1).upper() + ")", (a.get("SUBDIV") or "").title()), a.get("PASSNGR") or "")
        g = groups[k]; g["g"] += ps; g["mi"] += a.get("MILES") or 0; g["tracks"] = max(g["tracks"], a.get("TRACKS") or 0)
    lines = [{"o": k[0], "on": RR.get(k[0], k[0]), "net": NET.get(k[1], k[1]), "sub": k[2] or None, "amtrak": k[3] == "A", "tourist": k[3] == "T",
              "mi": round(v["mi"], 1), "tracks": v["tracks"] or None, "g": v["g"]} for k, v in groups.items()]
    am = query(f"{NTAD}/NTAD_Amtrak_Stations/FeatureServer/0", where="State='AZ'", geom=False, env=False)
    stations = [{"code": a["Code"], "n": a["StationName"].replace(", AZ", ""), "fac": (a.get("StationFacilityName") or "").strip() or None,
                 "addr": " ".join(x for x in [(a.get("Address1") or "").strip(), (a.get("City") or "").strip()] if x), "type": a.get("StnType"),
                 "kind": (a.get("StaType") or "").strip(), "route": AMTRAK_ROUTES.get(a["Code"]) or ("Thruway bus connection" if a.get("StnType") == "BUS" else None),
                 "lat": round(a["lat"], 5), "lon": round(a["lon"], 5)} for a in (f["attributes"] for f in am)]
    print(f"rail: {len(lines)} lines ({round(sum(l['mi'] for l in lines))} mi), {len(stations)} Amtrak stations")
    return {"lines": sorted(lines, key=lambda l: (l["net"] != "Main line", -l["mi"])), "amtrak": stations}

# ---------- traffic ----------
def route_name(rid):
    """ADOT route IDs: "I 010" -> I-10, "U 060" -> US 60, "S 087" -> SR 87, "07 BROADWAY RD" -> Broadway Rd."""
    r = re.sub(r"\s+", " ", (rid or "").strip())
    m = re.match(r"^(I|U|US|S|SR)\s*(\d{4,6})[A-Z]\d?$", r)   # ramps: route + milepost + ramp letter ("I 010153G1")
    if m:
        d = m.group(2); k = len(d) - 3; kind = {"I": "I-", "U": "US ", "US": "US ", "S": "SR ", "SR": "SR "}[m.group(1)]
        n = int(d[:k]); return f"{'Loop ' if n in (101, 202, 303) else kind}{n} ramp near milepost {int(d[k:])}"
    m = re.match(r"^S([AB])0*(\d+)", r)   # ADOT "SA089" = SR 89A, "SB040" = Business 40
    if m: return f"SR {m.group(2)}A" if m.group(1) == "A" else f"Business {m.group(2)}"
    m = re.match(r"^(I|U|US|S|SR|B|L)\s*0*(\d+)\s*([A-Z]?)\b", r)
    if m:
        kind = {"I": "I-", "U": "US ", "US": "US ", "S": "SR ", "SR": "SR ", "B": "Business ", "L": "Loop "}[m.group(1)]
        if m.group(2) in ("101", "202", "303"): return f"Loop {m.group(2)}"
        return f"{kind}{m.group(2)}{m.group(3)}".strip()
    r = re.sub(r"^\d{1,2}[NSEW]?\s+", "", r)
    r = re.sub(r"^\d+\s*[A-Z]?\s*-\s*", "", r)
    r = " ".join(w if re.fullmatch(r"\d+(st|nd|rd|th)", w, re.I) is None else w.lower() for w in r.title().split())
    r = re.sub(r"\bMc(\w)", lambda m: "Mc" + m.group(1).upper(), r)
    r = re.sub(r"\b(Nb|Sb|Eb|Wb)$", lambda m: m.group(1).upper(), r)
    return "Unnamed road" if r.lower() in ("unknown", "") else r
STATE_ROUTE = re.compile(r"^(I|U|US|S|SR|B|L|SA|SB)\s*0*\d")
def traffic():
    year, fs = None, []
    for y in range(datetime.now().year, datetime.now().year - 4, -1):
        svc = f"{ADOT}/ADOT_{y}_Highway_Performance_Monitoring_System_(HPMS)_Roadway_Data/FeatureServer/0" if y >= 2025 else f"{ADOT}/HPMS_{y}_Data/FeatureServer/0"
        try:
            fs = query(svc, where="AADT > 0", fields="RouteId,FromMeasure,ToMeasure,AADT,SourceDataset", offset=0.0004, env=False)
        except Exception as e:
            print(f"  AADT {y}: {e}"); continue
        if len(fs) > 1000: year = y; break
        print(f"  AADT {y}: only {len(fs)} segments")
    if not year: raise RuntimeError("no ADOT AADT layer with data")
    segs = []
    for f in fs:
        a = f["attributes"]; ps = paths(f.get("geometry"))
        if not ps: continue
        if not (STATE_ROUTE.match(a["RouteId"].strip()) or a["AADT"] >= 10000): continue   # state highways, plus any road carrying 10,000+ vehicles a day
        pm = re.search(r"Previous AADT\s*=\s*(\d+)", a.get("SourceDataset") or "")
        segs.append({"r": a["RouteId"].strip(), "m0": a.get("FromMeasure") or 0, "m1": a.get("ToMeasure") or 0, "v": int(a["AADT"]), "p": int(pm.group(1)) if pm else None, "g": ps})
    # join neighbouring pieces of the same road whose volume is within 10% (fewer, longer lines)
    segs.sort(key=lambda s: (s["r"], s["m0"])); out = []
    for s in segs:
        o = out[-1] if out else None
        if o and o["r"] == s["r"] and abs(o["m1"] - s["m0"]) < 0.02 and abs(s["v"] - o["v"]) <= 0.1 * max(o["v"], s["v"]) and len(o["g"]) == 1 and len(s["g"]) == 1 and o["g"][0][-1] == s["g"][0][0]:
            w0, w1 = o["m1"] - o["m0"], s["m1"] - s["m0"]
            o["v"] = round((o["v"] * w0 + s["v"] * w1) / max(w0 + w1, 1e-6)); o["p"] = round((o["p"] * w0 + s["p"] * w1) / max(w0 + w1, 1e-6)) if o["p"] and s["p"] else None
            o["g"][0] += s["g"][0][1:]; o["m1"] = s["m1"]; continue
        out.append(s)
    res = [{"r": route_name(s["r"]), "st": bool(STATE_ROUTE.match(s["r"])), "mp": [round(s["m0"], 1), round(s["m1"], 1)], "v": s["v"], "p": s["p"], "g": s["g"]} for s in out]
    print(f"traffic: {len(fs)} ADOT segments for {year} joined into {len(res)} lines")
    return {"year": year, "segments": res}

def bus_stops():
    """Every bus stop in Arizona from the BTS National Transit Map (agency GTFS feeds), for the address card."""
    st = query(f"{NTAD}/NTAD_National_Transit_Map_Stops/FeatureServer/0", where="stop_type='3'", fields="ntd_id,stop_name,stop_lat,stop_lon", geom=False)
    seen, ags, out = set(), [], []
    for f in st:
        a = f["attributes"]; nm = re.sub(r"\s+", " ", (a.get("stop_name") or "").strip())
        try: la, lo = round(float(a["stop_lat"]), 5), round(float(a["stop_lon"]), 5)
        except (TypeError, ValueError, KeyError): continue
        k = (nm.lower(), round(la, 4), round(lo, 4))
        if not nm or k in seen: continue
        seen.add(k); nid = a.get("ntd_id") or ""
        if nid not in ags: ags.append(nid)
        out.append([la, lo, nm, ags.index(nid)])
    print(f"bus stops: {len(out)} from {len(ags)} agencies")
    if len(out) < 3000: raise RuntimeError("too few bus stops")
    return {"agencies": ags, "stops": out}

def main():
    old = json.loads((DATA / "transport.json").read_text()) if (DATA / "transport.json").exists() else {}
    T = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
         "sources": {"airports": "FAA airport records (BTS NTAD Aviation Facilities); FAA CY passenger boardings and all-cargo landed weight",
                     "transit": "BTS National Transit Map (agency GTFS feeds)", "rail": "BTS North American Rail Network; Amtrak stations (BTS NTAD)",
                     "traffic": "ADOT Highway Performance Monitoring System, average annual daily traffic"}}
    ok = 0
    for key, fn in (("airports", airports), ("transit", transit), ("rail", rail)):
        try:
            r = fn()
            if key == "airports": T["airports"], T["faa"] = r
            else: T[key] = r
            ok += 1
        except Exception as e:
            print(f"{key} failed: {e}; keeping the previous data")
            if key in old: T[key] = old[key]
            if key == "airports" and "faa" in old: T["faa"] = old["faa"]
    (DATA / "transport.json").write_text(json.dumps(T, separators=(",", ":")))
    print(f"transport.json {(DATA / 'transport.json').stat().st_size // 1024} KB")
    try:
        tr = traffic(); tr["source"] = T["sources"]["traffic"]; tr["updated"] = T["updated"]
        (DATA / "traffic.json").write_text(json.dumps(tr, separators=(",", ":"))); ok += 1
        print(f"traffic.json {(DATA / 'traffic.json').stat().st_size // 1024} KB")
    except Exception as e:
        print("traffic failed:", e)
    try:
        bs = bus_stops(); bs["source"] = "BTS National Transit Map stops (agency GTFS feeds)"; bs["updated"] = T["updated"]
        (DATA / "stops.json").write_text(json.dumps(bs, separators=(",", ":"))); ok += 1
        print(f"stops.json {(DATA / 'stops.json').stat().st_size // 1024} KB")
    except Exception as e:
        print("bus stops failed:", e)
    if not ok: sys.exit("every source failed")

if __name__ == "__main__":
    main()
