"""Public schools for every Arizona district, county and city. Writes data/schools.json.

Runs on GitHub's servers once a month (.github/workflows/housing.yml, "Housing and economy"). Free public
sources, no keys:

  NCES Common Core of Data (via the Urban Institute Education Data API): every public and charter school with its
  location, grades, enrollment and teachers, and every school district with enrollment and spending.
  Census TIGER school district boundaries: which school districts cover each legislative and congressional
  district, county and city, and how much of its area.
  Arizona A-F letter grades: the State Board of Education spreadsheet, matched to schools by their Arizona Department
  of Education entity ID. The Board's site blocks GitHub's servers, so once a year (grades come out in the fall)
  download the newest "A-F Letter Grades" spreadsheet from https://azsbe.az.gov/parents/a-f-school-letter-grades
  and commit it as data/letter_grades.xlsx; the script reads it from there.

Each part is optional: a source that can't be reached keeps its last good copy.

Run:  pip install requests shapely pyshp openpyxl && python scripts/schools.py
"""
import io, json, re, time, zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path
import requests
import shapefile
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
from shapely.validation import make_valid

DATA = Path(__file__).resolve().parent.parent / "data"
OUT = DATA / "schools.json"
TODAY = date.today()
S = requests.Session(); S.headers.update({"User-Agent": "az-district-map (github.com/MochiMunching/az-district-map)"})
URBAN = "https://educationdata.urban.org/api/v1/{path}/?fips=4"
TIGER = "https://www2.census.gov/geo/tiger/TIGER{y}/{t}/tl_{y}_04_{tl}.zip"
GRADES_PAGES = ["https://azsbe.az.gov/parents/a-f-school-letter-grades", "https://azsbe.az.gov/f-school-letter-grades"]
LEVEL = {1: "Elementary", 2: "Middle", 3: "High", 4: "Other"}


def get(url, **kw):
    for i in range(3):
        try:
            r = S.get(url, timeout=180, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (400, 403, 404):
                print(f"  ! {r.status_code} {url}"); return None
        except requests.RequestException as e:
            print(f"  ! {url}: {e}")
        time.sleep(4 * (i + 1))
    return None


def urban(path):
    out, url = [], URBAN.format(path=path)
    while url:
        r = get(url)
        if not r:
            return out or None
        j = r.json()
        out += j.get("results", [])
        url = j.get("next")
    return out


def geom(g):
    g = make_valid(shape(g))
    return g if g.is_valid else g.buffer(0)


def regions():
    out = []
    for lv, path in (("ld", "ld.json"), ("cd", "cd.json"), ("co", "co.json"), ("cities", "cities.json")):
        for f in json.loads((DATA / path).read_text())["features"]:
            key = f["properties"]["name"] if lv in ("co", "cities") else str(f["properties"]["district"])
            out.append((lv, key, geom(f["geometry"])))
    return out, STRtree([g for _, _, g in out])


# ---------- districts and schools (NCES) ----------
def nces():
    d = None
    for y in range(TODAY.year - 1, TODAY.year - 5, -1):
        d = urban(f"school-districts/ccd/directory/{y}")
        if d:
            dy = y; break
    sc = None
    for y in range(TODAY.year - 1, TODAY.year - 5, -1):
        sc = urban(f"schools/ccd/directory/{y}")
        if sc and sum(bool(r.get("latitude")) for r in sc) > .5 * len(sc):   # a new year is posted before its map positions are
            sy = y; break
        sc = None
    fin, fy = None, None
    for y in range(TODAY.year - 2, TODAY.year - 9, -1):
        fin = urban(f"school-districts/ccd/finance/{y}")
        if fin:
            fy = y; break
    print(f"  nces: {len(d or [])} districts ({dy if d else '-'}), {len(sc or [])} schools ({sy if sc else '-'}), finance {fy}")
    if not d or not sc:
        return None
    fmap = {r["leaid"]: r for r in fin or []}
    districts = {}
    for r in d:
        if (r.get("enrollment") or 0) <= 0:
            continue
        name = re.sub(r"\s*\(\d+\)\s*$", "", r["lea_name"]).strip()
        f = fmap.get(r["leaid"]) or {}
        spend = f.get("exp_current_elsec_total"); enr_f = f.get("enrollment_fall_responsible") or f.get("enrollment_fall_school")
        districts[r["leaid"]] = {
            "name": name, "charter": r.get("agency_type") == 7 or bool(r.get("agency_charter_indicator") == 1),
            "enrollment": r.get("enrollment"), "schools": r.get("number_of_schools"),
            "teachers": r.get("teachers_total_fte"),
            "ratio": round(r["enrollment"] / r["teachers_total_fte"], 1) if r.get("teachers_total_fte") else None,
            "per_pupil": round(spend / enr_f) if spend and enr_f and spend > 0 and enr_f > 0 else None,
            "city": (r.get("city_location") or "").title(),
        }
    schools = []
    for r in sc:
        if r.get("school_status") not in (1, 3, 4, 5, 8) or not r.get("latitude") or (r.get("enrollment") or 0) <= 0:
            continue
        ent = (r.get("seasch") or "").split("-")[-1]
        schools.append({"id": ent, "nces": r["ncessch"], "n": r["school_name"], "lea": r["leaid"],
                        "lat": round(r["latitude"], 5), "lon": round(r["longitude"], 5), "enr": r["enrollment"],
                        "lvl": LEVEL.get(r.get("school_level"), "Other"), "ch": 1 if r.get("charter") == 1 else 0,
                        "v": 1 if r.get("virtual") == 1 else 0, "lo": r.get("lowest_grade_offered"), "hi": r.get("highest_grade_offered"),
                        "frl": r.get("free_or_reduced_price_lunch") if (r.get("free_or_reduced_price_lunch") or -1) >= 0 else None})
    return {"districts": districts, "schools": schools, "years": {"directory": dy, "schools": sy, "finance": fy}}


# ---------- A-F letter grades ----------
def read_grades(content, label):
    import openpyxl
    try:
        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as e:
        print(f"  ! {label}: {e}"); return {}
    out = {}
    for ws in wb.worksheets:
        head = None
        for row in ws.iter_rows(values_only=True):
            cells = [("" if c is None else str(c).strip()) for c in row]
            low = [c.lower() for c in cells]
            if head is None:
                if any("entity" in c for c in low) and any("grade" in c for c in low):
                    head = low
                    ents = [i for i, c in enumerate(low) if "entity" in c]
                    ent_i = next((i for i in ents if "school" in low[i]), ents[-1])
                    gr_i = next(i for i, c in enumerate(low) if "letter grade" in c or c in ("grade", "overall grade", "letter_grade", "lettergrade"))
                    print(f"  grades sheet '{ws.title}': entity col '{cells[ent_i]}', grade col '{cells[gr_i]}'")
                continue
            if len(cells) <= max(ent_i, gr_i):
                continue
            ent = re.sub(r"\D", "", cells[ent_i].split(".")[0]); g = cells[gr_i].upper().strip()
            if ent and re.fullmatch(r"[ABCDF]", g):
                out[ent] = g
    return out


def grades():
    local = sorted(DATA.glob("letter_grades*.xls*"))
    for f in reversed(local):
        out = read_grades(f.read_bytes(), f.name)
        if out:
            yrs = [int(y) for y in re.findall(r"20\d\d", f.name)]
            print(f"  grades: {len(out)} schools graded, from {f.name}")
            return {"grades": out, "year": f"{yrs[-1] - 1}–{str(yrs[-1])[2:]}" if yrs else "", "source": "https://azsbe.az.gov/parents/a-f-school-letter-grades", "label": f.name}
    links = []
    for page in GRADES_PAGES:
        r = get(page)
        if not r:
            continue
        for m in re.finditer(r'href="([^"]+\.xlsx?)"[^>]*>([^<]*)', r.text, re.I):
            href, text = m.group(1), m.group(2)
            if re.search(r"letter|grade|a-f", href + text, re.I):
                yrs = [int(y) for y in re.findall(r"20\d\d", href + " " + text)]
                links.append((max(yrs) if yrs else 0, requests.compat.urljoin(page, href), text.strip()))
    links.sort(reverse=True)
    for y, url, text in links[:4]:
        r = get(url)
        out = read_grades(r.content, url) if r else {}
        if out:
            print(f"  grades: {len(out)} schools graded, from {text or url}")
            return {"grades": out, "year": f"{y - 1}–{str(y)[2:]}" if y else "", "source": url, "label": text}
    print("  grades: none read (add data/letter_grades.xlsx; see the note at the top of this script)")
    return None


# ---------- school district boundaries (TIGER) ----------
def boundaries(regs, tree):
    over = {lv: defaultdict(list) for lv in ("ld", "cd", "co", "cities")}
    found = 0
    for t in ("UNSD", "ELSD", "SCSD"):
        r = None
        for y in range(TODAY.year, TODAY.year - 4, -1):
            r = get(TIGER.format(y=y, t=t, tl=t.lower()))
            if r:
                break
        if not r:
            continue
        z = zipfile.ZipFile(io.BytesIO(r.content))
        base = next(n[:-4] for n in z.namelist() if n.endswith(".shp"))
        sf = shapefile.Reader(shp=io.BytesIO(z.read(base + ".shp")), dbf=io.BytesIO(z.read(base + ".dbf")), shx=io.BytesIO(z.read(base + ".shx")))
        fields = [f[0] for f in sf.fields[1:]]
        for rec, shp in zip(sf.records(), sf.shapes()):
            a = dict(zip(fields, rec))
            leaid = str(a.get("GEOID", "")); g = geom(shp.__geo_interface__)
            if not leaid or leaid.endswith("99997") or g.is_empty:
                continue
            found += 1
            for i in tree.query(g):
                lv, key, rg = regs[int(i)]
                if not rg.intersects(g):
                    continue
                share = rg.intersection(g).area / rg.area if rg.area else 0
                if share >= 0.01:
                    over[lv][key].append([leaid, t[0], round(share, 3)])
    print(f"  boundaries: {found} school districts")
    return {lv: {k: sorted(v, key=lambda x: -x[2]) for k, v in d.items()} for lv, d in over.items()} if found else None


def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    regs, tree = regions()
    print("NCES schools and districts"); n = nces()
    print("A-F letter grades"); gr = grades()
    print("School district boundaries"); bd = boundaries(regs, tree)
    if not n:
        print("no NCES data; keeping the last copy"); return
    G = (gr or {}).get("grades") or {}
    for s in n["schools"]:
        if s["id"] in G:
            s["g"] = G[s["id"]]
    if not gr and old.get("grades_meta"):   # keep last grades if this run couldn't read them
        oldg = {s["nces"]: s.get("g") for s in old.get("schools", []) if s.get("g")}
        for s in n["schools"]:
            if s["nces"] in oldg:
                s["g"] = oldg[s["nces"]]
    # schools in each place
    places = {lv: defaultdict(list) for lv in ("ld", "cd", "co", "cities")}
    for j, s in enumerate(n["schools"]):
        pt = Point(s["lon"], s["lat"])
        for i in tree.query(pt):
            lv, key, g = regs[int(i)]
            if g.covers(pt) and j not in places[lv][key][-1:]:
                places[lv][key].append(j)
    # district grades, enrollment-weighted from their schools
    gsum = defaultdict(lambda: defaultdict(int))
    for s in n["schools"]:
        if s.get("g"):
            gsum[s["lea"]][s["g"]] += s["enr"]
    for leaid, d in n["districts"].items():
        if gsum.get(leaid):
            d["grades"] = dict(gsum[leaid])
    out = {"updated": TODAY.isoformat(), "years": n["years"], "districts": n["districts"], "schools": n["schools"],
           "places": {lv: dict(v) for lv, v in places.items()},
           "boundaries": bd or old.get("boundaries"),
           "grades_meta": ({k: gr[k] for k in ("year", "source", "label")} if gr else old.get("grades_meta")),
           "sources": {"nces": {"name": "NCES Common Core of Data, via the Urban Institute Education Data Portal", "url": "https://educationdata.urban.org/"},
                       "boundaries": {"name": "Census Bureau TIGER/Line school district boundaries", "url": "https://www.census.gov/programs-surveys/saipe/guidance-geographies/school-districts.html"},
                       "grades": {"name": "Arizona State Board of Education A-F letter grades", "url": "https://azsbe.az.gov/parents/a-f-school-letter-grades"}}}
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    graded = sum(1 for s in n["schools"] if s.get("g"))
    print(f"wrote {OUT.name} ({OUT.stat().st_size // 1024} KB): {len(n['schools'])} schools ({graded} with a letter grade), {len(n['districts'])} districts")


if __name__ == "__main__":
    main()
