"""Heat: deaths, emergency visits, heat-wave risk and cooling centers. Writes data/heat.json.

Runs on GitHub Actions (heat.yml); the Claude workspace can't reach these servers.

Sources
  - Arizona Department of Health Services (ADHS) Vital Statistics reports (PDF):
      "Heat-Caused and Heat-Related Deaths ... 2014-2025": deaths by year, by county of occurrence, and 2025 rates
      by county of residence;
      "Heat-Related Illness Emergency Department and Inpatient Admissions ... 2021-2025": visits by county.
  - ADHS Community Profiles: heat-related illness emergency visits for each of Arizona's 136 Community Health
    Analysis Areas (CHAAs/CSAs), with their populations, for the community map layer.
  - FEMA National Risk Index (census tracts): heat-wave frequency and risk, added up by district from tract centres.
  - Cooling centers, hydration stations and respite centers: ADHS Statewide Heat Preparedness Network and the
    Maricopa Association of Governments Heat Relief Network.
A source that fails keeps its part of the last good file.
"""
import io, json, os, re, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"
ADHS = "https://www.azdhs.gov/documents/preparedness/epidemiology-disease-control/extreme-weather/pubs/"
PAGE = "https://www.azdhs.gov/preparedness/epidemiology-disease-control/extreme-weather/heat-safety/index.php"
COUNTIES = ["Apache", "Cochise", "Coconino", "Gila", "Graham", "Greenlee", "La Paz", "Maricopa", "Mohave", "Navajo", "Pima", "Pinal", "Santa Cruz", "Yavapai", "Yuma"]
NUM = r"(?:\d[\d,]*\.?\d*|\*|<6\*?|--?|N/A)"

def query(url, where="1=1", fields="*", geom=False, centroid=False, offset=None, page=2000):
    out, off = [], 0
    while True:
        p = {"where": where, "outFields": fields, "returnGeometry": str(geom).lower(), "outSR": 4326, "f": "json", "resultOffset": off, "resultRecordCount": page}
        if centroid: p["returnCentroid"] = "true"
        if geom and offset: p.update(maxAllowableOffset=offset, geometryPrecision=5)
        j = S.get(url + "/query", params=p, timeout=180).json()
        if "error" in j: raise RuntimeError(f"{url}: {j['error']}")
        f = j.get("features", []); out += f
        if not f or (not j.get("exceededTransferLimit") and len(f) < page): return out
        off += len(f)

def val(t):
    t = t.replace(",", "")
    if t in ("*", "<6", "<6*"): return None        # suppressed: 1 to 5
    if t in ("-", "--", "N/A"): return None
    try: return float(t) if "." in t else int(t)
    except ValueError: return None

# ---------- ADHS PDF reports ----------
def pdf_pages(prefix):
    """Download the newest ADHS report whose file name starts with prefix (links are found on the heat page)."""
    from pypdf import PdfReader
    html = S.get(PAGE, timeout=60).text
    links = sorted(set(re.findall(r'href="([^"]*' + prefix + r'[^"]*\.pdf[^"]*)"', html, re.I)))
    if not links: raise RuntimeError(f"no {prefix} report linked from the ADHS heat page")
    url = links[-1] if links[-1].startswith("http") else "https://www.azdhs.gov" + links[-1]
    r = S.get(url, timeout=120); r.raise_for_status()
    pages = [p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages]
    if os.environ.get("HEAT_DEBUG"): (ROOT / "probe").mkdir(exist_ok=True); (ROOT / "probe" / f"{prefix}.txt").write_text("\n\n=====PAGE=====\n".join(pages))
    return url.split("?")[0], pages

def county_table(text, title):
    """Rows of a county-by-year table found under title: {county: [values...]}, with the header years."""
    i = text.find(title)
    if i < 0: return None, {}
    block = text[i:i + 6000]
    years = re.findall(r"\b(20\d\d)\b", block[:600])
    rows = {}
    for c in COUNTIES + ["Unknown", "Total", "Arizona"]:
        m = re.search(r"(?:^|\n)\s*" + re.escape(c) + r"\s+((?:" + NUM + r"\s*[†]?\s+){2,}" + NUM + r")", block)
        if m: rows[c] = [val(t) for t in re.findall(NUM, m.group(1))]
    return years, rows

def deaths():
    url, pages = pdf_pages("heat-related-mortality")
    text = "\n".join(pages)
    out = {"url": url, "by_year": {}}
    m = re.search(r"Year Heat-Caused Deaths Heat-Related Deaths\s+((?:20\d\d \d[\d,]* \d[\d,]*\s+)+)", text)
    if m:
        for y, a, b in re.findall(r"(20\d\d) (\d[\d,]*) (\d[\d,]*)", m.group(1)): out["by_year"][y] = [val(a), val(b)]
    for key, title in (("caused_by_county", "Heat-Caused Deaths by County of Occurrence"), ("related_by_county", "Heat-Related Deaths by County of Occurrence")):
        # the table, not the table of contents line: take the last occurrence of the title
        idx = [mm.start() for mm in re.finditer(re.escape(title), text)]
        yrs, rows = county_table(text[idx[-1]:] if idx else "", title)
        out[key] = {"years": yrs, "rows": rows}
    i = text.rfind("by County of Residence, Arizona Residents")
    blk = text[i:i + 4000] if i >= 0 else ""
    res = {}
    for c in COUNTIES:
        mm = re.search(r"(?:^|\n)\s*" + re.escape(c) + r"\s+((?:" + NUM + r"\s+){1,7}" + NUM + r")", blk)
        if mm: res[c] = [val(t) for t in re.findall(NUM, mm.group(1))]
    out["residence_2025"] = {"rows": res, "header": re.sub(r"\s+", " ", blk[:500])}
    print(f"deaths: {len(out['by_year'])} years, {len(out['related_by_county']['rows'])} county rows, {len(res)} residence rows")
    return out

def er_visits():
    url, pages = pdf_pages("heat-related-illness-emergency")
    text = "\n".join(pages)
    out = {"url": url, "by_year": {}}
    for y, ed, ip in re.findall(r"(20\d\d) (\d[\d,]*)\s+Of those, [\d,]+ were heat-caused.*?\n(\d[\d,]*)", text, re.S):
        out["by_year"][y] = [val(ed), val(ip)]
    for key, title in (("ed_by_county", "Emergency Department Visits by County"), ("ed_rate_by_county", "Emergency Department Visits Rates by County"),
                       ("ip_by_county", "Inpatient Admissions by County"), ("ip_rate_by_county", "Inpatient Admissions Rates by County")):
        idx = [mm.start() for mm in re.finditer(re.escape(title), text)]
        yrs, rows = county_table(text[idx[-1]:] if idx else "", title)
        out[key] = {"years": yrs, "rows": rows}
    print(f"ER visits: {len(out['by_year'])} years, {len(out['ed_by_county']['rows'])} county rows")
    return out

# ---------- community heat illness (CSAs) ----------
def communities():
    env = "https://services1.arcgis.com/mpVYz37anSdrK4d8/arcgis/rest/services/Community_Profiles_Environmental/FeatureServer/1"
    dem = "https://services1.arcgis.com/mpVYz37anSdrK4d8/arcgis/rest/services/CSAs_Infographic_Data/FeatureServer/1"
    fs = query(env, fields="CSA_ID,CSA_NAME,County,Urbanicity,Tribal,CSA_HeatRelatedIllness_txt,CSA_HeatRelatedIllness_INT", geom=True, offset=0.002)
    pop = {str(f["attributes"]["CSA_ID"]): f["attributes"].get("TotalPop") for f in query(dem, fields="CSA_ID,TotalPop")}
    out = []
    for f in fs:
        a = f["attributes"]; n = a.get("CSA_HeatRelatedIllness_INT"); p = pop.get(str(a["CSA_ID"]))
        out.append({"id": str(a["CSA_ID"]), "n": a["CSA_NAME"], "co": (a.get("County") or "").replace(" County", ""), "urban": a.get("Urbanicity"), "tribal": a.get("Tribal") == "Tribal",
                    "visits": n, "label": a.get("CSA_HeatRelatedIllness_txt"), "pop": p, "rate": round(1e5 * n / p, 1) if n and p else None,
                    "g": [[[round(x, 4), round(y, 4)] for x, y in r] for r in f["geometry"]["rings"]]})
    print(f"communities: {len(out)}")
    return out

# ---------- FEMA heat-wave risk by district ----------
def ring_has(r, x, y):
    c = False; j = len(r) - 1
    for i in range(len(r)):
        (xi, yi), (xj, yj) = r[i], r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: c = not c
        j = i
    return c
def shapes(fname, key):
    out = []
    for f in json.loads((DATA / fname).read_text())["features"]:
        g = f["geometry"]; polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        xs = [x for p in polys for x, _ in p[0]]; ys = [y for p in polys for _, y in p[0]]
        out.append((key(f["properties"]), polys, (min(xs), min(ys), max(xs), max(ys))))
    return out
AREAS = {"ld": shapes("ld.json", lambda p: str(p["district"])), "cd": shapes("cd.json", lambda p: str(p["district"])),
         "co": shapes("co.json", lambda p: p["name"]), "city": shapes("cities.json", lambda p: p["name"])}
def where(x, y):
    hit = {}
    for lv, sh in AREAS.items():
        for k, polys, (a, b, c, d) in sh:
            if a <= x <= c and b <= y <= d and any(ring_has(p[0], x, y) for p in polys): hit[lv] = k; break
    return hit

def fema():
    url = "https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Census_Tracts/FeatureServer/0"
    fs = query(url, where="STATEABBRV='AZ'", fields="POPULATION,HWAV_AFREQ,HWAV_EALP,HWAV_RISKS,HWAV_ALR_NPCTL,NRI_VER", centroid=True)
    if fs and not fs[0].get("centroid"): fs = query(url, where="STATEABBRV='AZ'", fields="POPULATION,HWAV_AFREQ,HWAV_EALP,HWAV_RISKS,HWAV_ALR_NPCTL,NRI_VER", geom=True, offset=0.003)
    agg = {lv: defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0]) for lv in AREAS}   # pop, pop*freq, pop*score, expected deaths/yr, pop*percentile
    ver = None
    for f in fs:
        a = f["attributes"]; ver = ver or a.get("NRI_VER")
        c = f.get("centroid") or {}
        if not c:
            r = f["geometry"]["rings"][0]; c = {"x": sum(p[0] for p in r) / len(r), "y": sum(p[1] for p in r) / len(r)}
        pop = a.get("POPULATION") or 0
        for lv, k in where(c["x"], c["y"]).items():
            t = agg[lv][k]; t[0] += pop; t[1] += pop * (a.get("HWAV_AFREQ") or 0); t[2] += pop * (a.get("HWAV_RISKS") or 0)
            t[3] += a.get("HWAV_EALP") or 0; t[4] += pop * (a.get("HWAV_ALR_NPCTL") or 0)
    out = {lv: {k: {"pop": int(v[0]), "per_year": round(v[1] / v[0], 2) if v[0] else None, "risk_score": round(v[2] / v[0], 1) if v[0] else None,
                    "expected_deaths": round(v[3], 3), "loss_pctl": round(v[4] / v[0], 1) if v[0] else None} for k, v in d.items()} for lv, d in agg.items()}
    print(f"FEMA: {len(fs)} tracts ({ver})")
    return out, ver

# ---------- cooling centers ----------
DAYS = [("Mo", "Monday"), ("Tu", "Tuesday"), ("We", "Wednesday"), ("Th", "Thursday"), ("Fr", "Friday"), ("Sa", "Saturday"), ("Su", "Sunday")]
KIND = {"cooling_center": "Cooling center", "cooling center": "Cooling center", "hydration_station": "Hydration station", "hydration station": "Hydration station",
        "respite_center": "Respite center", "respite center": "Respite center"}
def hours(a):
    if str(a.get("Open24seven") or "").lower() in ("yes", "true", "1"): return "Open 24/7"
    if a.get("Hours"): return a["Hours"]
    parts = []
    for short, day in DAYS:
        o, c = a.get(f"{day}Open"), a.get(f"{day}Close")
        if o and c: parts.append(f"{short} {o}–{c}")
    return "; ".join(parts) or None
def norm_addr(s): return re.sub(r"[^a-z0-9]", "", (s or "").lower())[:24]
def cooling():
    sites, seen = [], set()
    mag = "https://services1.arcgis.com/MdyCMZnX1raZ7TS3/arcgis/rest/services/HRN_Public_view/FeatureServer/0"
    for f in query(mag, where="1=1", geom=True):
        a = f["attributes"]; g = f.get("geometry") or {}
        if not g or str(a.get("Active") or "Yes").lower() != "yes": continue
        k = norm_addr(a.get("Address"))
        if k in seen: continue
        seen.add(k)
        sites.append({"n": (a.get("Location") or a.get("Organization") or "").strip(), "org": (a.get("Organization") or "").strip() or None,
                      "kind": KIND.get((a.get("HeatRelief_Type") or "").lower(), a.get("HeatRelief_Type") or "Heat relief site"), "addr": (a.get("Address") or "").strip(),
                      "city": a.get("City"), "phone": a.get("PrimaryPhone"), "hours": hours(a), "season": " to ".join(x for x in [a.get("Start_Date"), a.get("End_Date")] if x) or None,
                      "pets": a.get("Pets"), "ada": a.get("ADA_accessible") or a.get("Wheelchair_access"), "year": a.get("Year"), "src": "MAG Heat Relief Network",
                      "lat": round(g["y"], 5), "lon": round(g["x"], 5)})
    adhs = "https://services1.arcgis.com/mpVYz37anSdrK4d8/arcgis/rest/services/AZCoolingandHydration/FeatureServer/19"
    rows = query(adhs, where="1=1", geom=True)
    newest = max((r["attributes"].get("Year") or 0) for r in rows) if rows else 0
    for f in rows:
        a = f["attributes"]; g = f.get("geometry") or {}
        if not g or (a.get("Year") or 0) < newest: continue
        k = norm_addr(a.get("Address"))
        if k in seen: continue
        seen.add(k)
        ts = lambda v: datetime.fromtimestamp(v / 1000, timezone.utc).strftime("%Y-%m-%d") if isinstance(v, (int, float)) else v
        sites.append({"n": (a.get("Facility") or a.get("LUT_Facility") or a.get("Organization") or a.get("LUT_Organization") or "Heat relief site").strip(),
                      "org": (a.get("Organization") or a.get("LUT_Organization") or "").strip() or None, "kind": KIND.get((a.get("HydrationActivities") or "").lower(), "Heat relief site"),
                      "addr": (a.get("Address") or "").strip(), "city": a.get("City"), "phone": a.get("PrimaryPhone"), "hours": hours(a),
                      "season": " to ".join(x for x in [ts(a.get("Start_Date")), ts(a.get("End_Date"))] if x) or None, "pets": a.get("Pets"),
                      "ada": a.get("ADA_accessible") or a.get("Wheelchair_access"), "year": a.get("Year"), "src": "ADHS Heat Preparedness Network", "lat": round(g["y"], 5), "lon": round(g["x"], 5)})
    print(f"cooling sites: {len(sites)} (ADHS {newest})")
    return sites

def main():
    old = json.loads((DATA / "heat.json").read_text()) if (DATA / "heat.json").exists() else {}
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
           "sources": {"deaths": "ADHS Vital Statistics, heat-caused and heat-related deaths", "er": "ADHS Vital Statistics, heat-related illness ED visits and hospitalizations",
                       "communities": "ADHS Community Profiles (heat-related illness ED visits by community)", "fema": "FEMA National Risk Index, heat wave (census tracts)",
                       "cooling": "ADHS Statewide Heat Preparedness Network; MAG Heat Relief Network"}}
    ok = 0
    for key, fn in (("deaths", deaths), ("er", er_visits), ("communities", communities), ("cooling", cooling)):
        try: out[key] = fn(); ok += 1
        except Exception as e:
            print(f"{key} failed: {e}")
            if key in old: out[key] = old[key]
    try: out["fema"], out["fema_version"] = fema(); ok += 1
    except Exception as e:
        print("fema failed:", e)
        if "fema" in old: out["fema"], out["fema_version"] = old["fema"], old.get("fema_version")
    if not ok: sys.exit("every heat source failed")
    (DATA / "heat.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"heat.json {(DATA / 'heat.json').stat().st_size // 1024} KB")

if __name__ == "__main__":
    main()
