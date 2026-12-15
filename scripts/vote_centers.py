"""Voting locations published by Arizona counties as open map layers. Writes data/vote_centers.json.

Maricopa County Elections' vote centers (open to any Maricopa voter, with the dates each is used) and Navajo County's
polling locations. Other counties don't publish a machine-readable list; the app links to their lookup tools instead.
"""
import json, sys, os, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from taxes import query

SOURCES = [
    ("Maricopa", "https://services.arcgis.com/ykpntM6e3tHvzKRJ/arcgis/rest/services/Maricopa_County_Vote_Centers/FeatureServer/0",
     lambda a: {"n": tidy(a.get("FACNAME")), "a": " ".join(x for x in [tidy(a.get("ADDRESS")), tidy(a.get("CITY")), a.get("RZIP") or ""] if x),
                "from": a.get("UseDate"), "to": a.get("UseEndDate")}),
    ("Navajo", "https://services.arcgis.com/cghC2lEIpJ2TRrs5/arcgis/rest/services/PollingLocationsView/FeatureServer/0",
     lambda a: {"n": a.get("LOCATION") or "", "a": a.get("ADDRESS") or ""}),
]
ACRO = {"Asu": "ASU", "Ymca": "YMCA", "Lds": "LDS", "Vfw": "VFW", "Hoa": "HOA", "Us": "US", "Ame": "AME", "Gcu": "GCU", "Mcc": "MCC", "Pv": "PV", "Cvs": "CVS", "Ii": "II", "Iii": "III"}
def tidy(s):
    """County layers are in capitals: title-case them, keeping ordinals (15th) and common acronyms."""
    import re
    s = (s or "").title()
    s = re.sub(r"(\d)(St|Nd|Rd|Th)\b", lambda m: m.group(1) + m.group(2).lower(), s)
    return re.sub(r"\b[A-Z][a-z]+\b", lambda m: ACRO.get(m.group(), m.group()), s)
day = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).date().isoformat() if ms else None

def main():
    out = {"updated": dt.date.today().isoformat(), "counties": {}, "sources": {}}
    for county, url, f in SOURCES:
        try:
            feats = query(url, {"where": "1=1", "outFields": "*", "returnGeometry": "true", "outSR": "4326"})
        except Exception as e:
            print(county, "unavailable:", e); continue
        rows = []
        for x in feats:
            g = x.get("geometry") or {}; a = x["attributes"]; r = f(a)
            if not g.get("x") or not r["n"]: continue
            r.update(lat=round(g["y"], 5), lon=round(g["x"], 5))
            if "from" in r: r["from"], r["to"] = day(r["from"]), day(r["to"])
            rows.append({k: v for k, v in r.items() if v not in (None, "")})
        out["counties"][county] = sorted(rows, key=lambda r: r["n"]); out["sources"][county] = url
        print(county, len(rows), "locations")
    json.dump(out, open("data/vote_centers.json", "w"), separators=(",", ":"))

if __name__ == "__main__":
    main()
