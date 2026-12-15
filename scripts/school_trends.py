"""Enrollment trend and state test results for each Arizona school district, from the Urban Institute's Education
Data Portal (federal Common Core of Data and EDFacts). Writes data/school_trends.json:
  enr: {leaid: {year: enrollment}}   tests: {leaid: {"g3": [read %, math %], "g8": [...], "n": students tested}}, test_year
Proficiency is the share of students scoring proficient on Arizona's state tests, as reported to EDFacts (midpoints of
the ranges the Education Department publishes for small groups).
"""
import json, datetime as dt, requests

API = "https://educationdata.urban.org/api/v1/school-districts"
UA = {"User-Agent": "Mozilla/5.0 (az-district-map; +https://mochimunching.github.io/az-district-map/)"}

def get(path):
    out, url = [], f"{API}/{path}"
    while url:
        r = requests.get(url, headers=UA, timeout=180)
        if r.status_code != 200: return None
        j = r.json(); out += j.get("results", []); url = j.get("next")
    return out

def main():
    enr = {}
    for y in range(2012, dt.date.today().year):
        rows = get(f"ccd/directory/{y}/?fips=4")
        if not rows: continue
        for x in rows:
            if x.get("enrollment") and x["enrollment"] > 0: enr.setdefault(str(x["leaid"]).zfill(7), {})[y] = x["enrollment"]
        print("enrollment", y, len(rows))
    tests, ty = {}, None
    for y in range(dt.date.today().year - 1, 2014, -1):
        g = {gr: get(f"edfacts/assessments/{y}/grade-{gr}/?fips=4") for gr in (3, 8)}
        if not g[3] and not g[8]: continue
        ty = y
        for gr, rows in g.items():
            for x in rows or []:
                if x.get("race") != 99 or x.get("sex") != 99 or x.get("econ_disadvantaged") != 99 or x.get("disability") != 99: continue
                t = tests.setdefault(str(x["leaid"]).zfill(7), {})
                t[f"g{gr}"] = [x.get("read_test_pct_prof_midpt"), x.get("math_test_pct_prof_midpt")]; t[f"n{gr}"] = x.get("math_test_num_valid")
        print("tests", y, len(tests)); break
    json.dump({"source": "Urban Institute Education Data Portal (NCES Common Core of Data; EDFacts state assessments)", "updated": dt.date.today().isoformat(),
               "enr": enr, "tests": tests, "test_year": ty}, open("data/school_trends.json", "w"), separators=(",", ":"))

if __name__ == "__main__":
    main()
