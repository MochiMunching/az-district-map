"""Water use by place -> data/water_use.json

ADWR's own reported water-use data sits behind a bot check that GitHub's servers can't pass, so this uses the U.S.
Geological Survey's modeled estimates, which cover every 12-digit watershed (HUC12) for 2000-2020:
  Public supply (water delivered by city and private water systems): withdrawals by HUC12 and year.
  Irrigation: consumptive use (water used up by crops) by HUC12 and year.
  Power plants: water withdrawn and consumed for cooling, by plant (EIA thermoelectric cooling water data).
Each watershed is assigned to the groundwater area, district, county and city that contains its center.
Units: acre-feet a year (1 acre-foot = 325,851 gallons).
"""
import csv, io, json, re, time, zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path
import requests, openpyxl
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
from shapely.validation import make_valid

DATA = Path(__file__).resolve().parent.parent / "data"
OUT = DATA / "water_use.json"
TODAY = date.today()
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})
SB = "https://www.sciencebase.gov/catalog/items"
WBD = "https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer/6/query"
EIAW = "https://www.eia.gov/electricity/data/water/"
MGAL_AF = 1e6 / 325851.0


def get(url, **kw):
    for i in range(3):
        try:
            r = S.get(url, timeout=900, **kw)
            if r.status_code == 200:
                return r
            print(f"  ! {url}: HTTP {r.status_code}")
            if r.status_code in (400, 403, 404):
                return None
        except requests.RequestException as e:
            print(f"  ! {url}: {e}")
        time.sleep(5 * (i + 1))
    return None


def geom(f):
    g = make_valid(shape(f["geometry"]))
    return g if g.is_valid else g.buffer(0)


def regions():
    out = []
    for lv, path in (("ld", "ld.json"), ("cd", "cd.json"), ("co", "co.json"), ("cities", "cities.json")):
        for f in json.loads((DATA / path).read_text())["features"]:
            key = f["properties"]["name"] if lv in ("co", "cities") else str(f["properties"]["district"])
            out.append((lv, key, geom(f)))
    w = json.loads((DATA / "water.json").read_text())
    for f in w["outlines"]["features"]:
        out.append(("ama", f["properties"]["name"], geom(f)))
    return out, STRtree([g for _, _, g in out])


def locate(pt, regs, tree):
    hits = {}
    for i in tree.query(pt):
        lv, key, g = regs[int(i)]
        if lv not in hits and g.covers(pt):
            hits[lv] = key
    return hits


def huc12s():
    """{huc12: Point} for watersheds touching Arizona."""
    pts, off = {}, 0
    while True:
        r = get(WBD, params={"where": "states LIKE '%AZ%'", "outFields": "huc12", "returnGeometry": "true", "outSR": 4326,
                             "maxAllowableOffset": 0.01, "geometryPrecision": 4, "resultOffset": off, "resultRecordCount": 500, "f": "geojson"})
        fs = r.json().get("features", []) if r else []
        for f in fs:
            try:
                pts[f["properties"]["huc12"]] = geom(f).representative_point()
            except Exception:
                pass
        if len(fs) < 500:
            break
        off += 500
    print(f"  watersheds: {len(pts)} HUC12s touching Arizona")
    return pts


def sb_file(queries, pattern):
    """Download URL of the first ScienceBase file whose name matches pattern."""
    for q in queries:
        r = get(SB, params={"q": q, "format": "json", "fields": "title,files,distributionLinks,webLinks", "max": 20})
        for it in (r.json().get("items", []) if r else []):
            for f in it.get("files") or []:
                if re.search(pattern, f.get("name", ""), re.I):
                    print(f"  found {f['name']} ({f.get('size')} bytes) in '{it['title'][:80]}': {json.dumps(f)[:900]}")
                    url = f.get("url") if "/catalog/file/get/" in (f.get("url") or "") else (
                        f"https://{f['bucket']}.s3.amazonaws.com/{f['key']}" if f.get("bucket") and f.get("key") else f.get("downloadUri"))
                    return url, f["name"]
    print(f"  ! no ScienceBase file matching {pattern}")
    return None, None


def huc_table(url, name, keep):
    """Read a HUC12 x year table (wide or long) for the watersheds in keep -> {huc12: {year: value}}, unit note."""
    r = get(url)
    if not r:
        return {}, None
    rows = csv.reader(io.TextIOWrapper(io.BytesIO(r.content), encoding="utf-8", errors="replace"))
    head = next(rows); low = [h.lower() for h in head]
    if head and head[0].lstrip().startswith("<"):
        print(f"  ! {name}: got a web page instead of the file ({url})"); return {}, None
    print(f"  {name} columns: {head[:12]}{' …' if len(head) > 12 else ''}")
    out = defaultdict(dict); n = 0
    if re.fullmatch(r"\d{10,12}", head[1].strip()):      # one row per year (or month), one column per watershed
        yi = next(i for i, h in enumerate(low) if "year" in h); mi = next((i for i, h in enumerate(low) if "month" in h), None)
        cols = [(i, h.strip().zfill(12)) for i, h in enumerate(head) if re.fullmatch(r"\d{10,12}", h.strip()) and h.strip().zfill(12) in keep]
        for row in rows:
            try:
                y = int(float(row[yi]))
            except ValueError:
                continue
            n += 1
            for i, h in cols:
                try:
                    v = float(row[i] or 0)
                except ValueError:
                    continue
                if v < 0 or v in (999, 9999, -999):   # fill values for watersheds with no estimate
                    continue
                out[h][y] = out[h].get(y, 0) + v
        print(f"  {name}: wide by watershed, {len(cols)} Arizona columns{', monthly rows summed' if mi is not None else ''}")
    else:
        hi = next(i for i, h in enumerate(low) if "huc" in h)
        ycols = [(i, int(re.search(r"(19|20)\d\d", h).group())) for i, h in enumerate(head) if re.fullmatch(r"\D*(19|20)\d\d\D*", h)]
        yi = next((i for i, h in enumerate(low) if h in ("year", "yr")), None)
        vi = None
        if yi is not None:
            vi = next(i for i in range(len(head)) if i not in (hi, yi) and not re.search(r"huc|name|state|month", low[i]))
        for row in rows:
            h = row[hi].strip().zfill(12)
            if h not in keep:
                continue
            n += 1
            try:
                if ycols:
                    for i, y in ycols:
                        out[h][y] = out[h].get(y, 0) + float(row[i] or 0)
                elif yi is not None:
                    y = int(float(row[yi])); out[h][y] = out[h].get(y, 0) + float(row[vi] or 0)
            except ValueError:
                continue
    tot = defaultdict(float)
    for ys in out.values():
        for y, v in ys.items():
            tot[y] += v
    print(f"  {name}: Arizona totals by year (source units): {dict(sorted(tot.items())[-4:])}")
    print(f"  {name}: {n} Arizona rows, {len(out)} watersheds; sample {list(out.items())[:1]}")
    return out, head


def power_water(regs, tree):
    r = get(EIAW)
    if not r:
        return None
    links = sorted(set(re.findall(r'href="([^"]*Cooling[^"]*Summary[^"]*\.xlsx)"', r.text, re.I)) | set(re.findall(r'href="([^"]*cooling_summary[^"]*\.xlsx)"', r.text, re.I)),
                   key=lambda u: re.findall(r"20\d\d", u)[-1] if re.findall(r"20\d\d", u) else "0", reverse=True)
    for link in links[:2]:
        url = requests.compat.urljoin(EIAW, link)
        rr = get(url)
        if not rr:
            continue
        wb = openpyxl.load_workbook(io.BytesIO(rr.content), read_only=True, data_only=True)
        ws = wb.worksheets[0]; head = None; plants = defaultdict(lambda: [0.0, 0.0, None, None, None])
        for row in ws.iter_rows(values_only=True):
            cells = [str(c).replace("\n", " ").strip() if c is not None else "" for c in row]
            if head is None:
                if any(c.lower().startswith("plant") for c in cells) and any("withdrawal" in c.lower() for c in cells):
                    head = [c.lower() for c in cells]; print(f"  EIA cooling columns: {cells[:30]}")
                    st = next(i for i, c in enumerate(head) if c in ("state", "plant state"))
                    pc = next(i for i, c in enumerate(head) if "plant" in c and ("code" in c or "id" in c))
                    pn = next((i for i, c in enumerate(head) if "plant name" in c), None)
                    wd = next(i for i, c in enumerate(head) if "withdrawal" in c and "volume" in c or "withdrawal" in c and "gallon" in c)
                    cu = next(i for i, c in enumerate(head) if "consumption" in c and ("volume" in c or "gallon" in c))
                    la = next((i for i, c in enumerate(head) if "latitude" in c), None); lo = next((i for i, c in enumerate(head) if "longitude" in c), None)
                continue
            if row[st] != "AZ":
                continue
            p = plants[row[pc]]
            try:
                p[0] += float(row[wd] or 0); p[1] += float(row[cu] or 0)
            except (TypeError, ValueError):
                pass
            p[2] = row[pn] if pn is not None else p[2]
            if la is not None and row[la]:
                p[3], p[4] = float(row[la]), float(row[lo])
        yr = int(re.findall(r"20\d\d", link)[-1])
        print(f"  EIA cooling {yr}: {len(plants)} Arizona plants; units from header: {[h for h in head if 'withdrawal' in h][:2]}")
        return yr, plants, head[wd]
    return None


def main():
    regs, tree = regions()
    pts = huc12s()
    where = {h: locate(p, regs, tree) for h, p in pts.items()}
    where = {h: w for h, w in where.items() if w}
    out = {"updated": TODAY.isoformat(), "units": "acre-feet per year", "sectors": {}}
    sums = {lv: defaultdict(lambda: defaultdict(lambda: defaultdict(float))) for lv in ("ama", "ld", "cd", "co", "cities", "state")}
    for key, qs, pat, label, conv in [
        ("ps", ["Public supply water use reanalysis 2000-2020 HUC12", "PS_HUC12_Tot_2000_2020", "public supply water use estimates HUC12 WSA"], r"^PS_HUC12_Tot_2000_2020\.csv$", "Public water systems (withdrawals)", None),
        ("irr", ["Irrigation water use reanalysis for the 2000-20 period by HUC12"], r"^Irr_CU_HUC12_Tot_annual_2000_2020\.csv$", "Irrigation (water used up by crops)", None),
    ]:
        url, name = sb_file(qs, pat)
        if not url:
            continue
        tab, head = huc_table(url, name, set(where))
        if not tab:
            continue
        out["sectors"][key] = {"label": label, "file": name}
        for h, ys in tab.items():
            w = dict(where[h]); w["state"] = "Arizona"
            for lv, k in w.items():
                for y, v in ys.items():
                    sums[lv][k][key][y] += v
    pw = power_water(regs, tree)
    if pw:
        yr, plants, unit = pw
        out["sectors"]["power"] = {"label": "Power plant cooling (water used up)", "year": yr, "unit_header": unit}
        out["power_plants"] = []
        for code, (wd, cu, nm, la, lo) in plants.items():
            if la is None:
                continue
            out["power_plants"].append({"code": code, "n": nm, "wd": wd, "cu": cu})
            w = locate(Point(lo, la), regs, tree); w["state"] = "Arizona"
            for lv, k in w.items():
                sums[lv][k]["power_cu"][yr] += cu; sums[lv][k]["power_wd"][yr] += wd
    # raw sums (source units) -> keep as is for the first run; units confirmed from the printed headers
    out["raw"] = {lv: {k: {s: {str(y): round(v, 2) for y, v in sorted(ys.items())} for s, ys in d.items()} for k, d in dd.items()} for lv, dd in sums.items()}
    out["sources"] = {
        "ps": {"name": "USGS public supply water use reanalysis, 2000–2020", "url": "https://doi.org/10.5066/P9FUL880"},
        "irr": {"name": "USGS irrigation water use reanalysis, 2000–2020", "url": "https://www.sciencebase.gov/catalog/item/639a11b9d34e0de3a1f0ddde"},
        "power": {"name": "EIA thermoelectric cooling water data", "url": EIAW},
    }
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print(f"wrote water_use.json ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
