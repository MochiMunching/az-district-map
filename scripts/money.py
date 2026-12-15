"""Campaign money in 2025-26 Arizona state races, from the Secretary of State's See The Money database.
Writes data/money.json: candidates [{id, n, party, office, race, ld, income, expense, cash, ie_for, ie_against}] and
per-legislative-district totals. Income and spending are the committee totals the site reports for the cycle.
"""
import json, re, datetime as dt, requests

URL = "https://seethemoney.az.gov/Reporting/GetNEWTableData/"
UA = {"User-Agent": "Mozilla/5.0 (az-district-map; +https://mochimunching.github.io/az-district-map/)", "X-Requested-With": "XMLHttpRequest"}

def page(start, n=500):
    form = {"Page": "1", "startYear": "2025", "endYear": "2026", "JurisdictionId": "0", "TablePage": "1", "TableLength": str(n), "Name": "1~",
            "ChartName": "1", "ShowAllYears": "false", "draw": "1", "start": str(start), "length": str(n)}
    return requests.post(URL, data=form, headers=UA, timeout=180).json()

def merge(rows):
    """The site lists a committee once per year of the cycle; add those rows up (cash on hand is the same in each)."""
    by = {}
    for c in rows:
        k = (c["id"], c["office"])
        if k not in by: by[k] = dict(c); continue
        b = by[k]
        for f in ("income", "expense", "ie_for", "ie_against"): b[f] += c[f]
        b["party"] = b["party"] or c["party"]; b["cash"] = max(b["cash"], c["cash"])
    return list(by.values())

def main():
    rows, start = [], 0
    while True:
        j = page(start); d = j.get("data") or []; rows += d; start += len(d)
        if not d or start >= int(j.get("recordsFiltered") or 0) or start > 20000: break
    print("rows:", len(rows), "of", j.get("recordsTotal"))
    out = []
    for r in rows:
        off = r.get("OfficeName") or ""
        if not re.search(r"Governor|Attorney General|Secretary of State|Treasurer|Superintendent|Mine Inspector|Corporation Comm|State Senator|State Representative", off): continue
        m = re.search(r"District(?: No\.?)? (\d+)", off); name = re.sub(r"\s*<br>.*", "", r.get("EntityLastName") or "").strip()
        if "," in name: last, first = [x.strip() for x in name.split(",", 1)]; name = f"{first} {last}"
        out.append({"id": r.get("EntityID"), "n": name, "party": r.get("PartyName") or "", "office": off, "ld": int(m.group(1)) if m else None,
                    "committee": r.get("CommitteeName") or "", "income": round(r.get("Income") or 0), "expense": round(r.get("Expense") or 0),
                    "cash": round(r.get("CashBalance") or 0), "ie_for": round(r.get("IESupport") or 0), "ie_against": round(r.get("IEOpposition") or 0)})
    out = merge(out)
    by_ld = {}
    for c in out:
        if c["ld"] and c["income"]:
            b = by_ld.setdefault(str(c["ld"]), {"income": 0, "expense": 0, "ie": 0, "n": 0})
            b["income"] += c["income"]; b["expense"] += c["expense"]; b["ie"] += c["ie_for"] + c["ie_against"]; b["n"] += 1
    json.dump({"source": "Arizona Secretary of State, See The Money (seethemoney.az.gov), 2025-2026 cycle", "updated": dt.date.today().isoformat(),
               "candidates": sorted(out, key=lambda c: -c["income"]), "ld": by_ld}, open("data/money.json", "w"), separators=(",", ":"))
    print(len(out), "state-office committees;", len(by_ld), "districts with money")

if __name__ == "__main__":
    main()
