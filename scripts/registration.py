"""Active registered voters by party for each county, legislative district and congressional district, from the
Arizona Secretary of State's newest state voter registration report (the CSV beside each PDF on azsos.gov).

Writes data/registration.json: {as_of, source, ld|cd|co: {key: {D, R, L, G, NL, O, T}}, state: {...}}.
"""
import csv, io, json, re, sys, requests

PAGE = "https://azsos.gov/node/130"
UA = {"User-Agent": "Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"}
MON = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"], 1)}
COLS = {"Democratic": "D", "Republican": "R", "Libertarian": "L", "Green": "G", "No Labels": "NL", "Other": "O", "Total": "T"}
num = lambda s: int(re.sub(r"[^\d]", "", s) or 0)


def newest():
    html = requests.get(PAGE, headers=UA, timeout=60).text
    links = set(re.findall(r'https?://apps\.azsos\.gov/election/VoterReg/\d{4}/State[-_]Voter[-_]Registration[^"\'<> ]*?\.csv', html, re.I))
    links |= {"https://apps.azsos.gov" + x for x in re.findall(r'"(/election/VoterReg/\d{4}/State[-_]Voter[-_]Registration[^"]*?\.csv)"', html, re.I)}
    def key(u):
        y = int(re.search(r"/(\d{4})/", u).group(1)); m = max([v for k, v in MON.items() if k in u.lower()] or [0]); return (y, m)
    return max(links, key=key)


def parse(text):
    rows = list(csv.reader(io.StringIO(text)))
    as_of = next((r[0] for r in rows[:6] if r and re.search(r"\d{4}", r[0]) and "REGISTRATION REPORT" not in r[0]), "")
    out = {"ld": {}, "cd": {}, "co": {}}; idx = None; section = None; cur = None; active = 0
    for r in rows:
        first = (r[0] if r else "").strip()
        if first in ("Active", "Inactive"):
            active += first == "Active"; section = first; continue
        if section != "Active" or active > 2: continue   # the report repeats its tables for inactive voters; keep active
        cells = [c.strip() for c in r]
        if "Democratic" in cells and "Total" in cells: idx = {COLS[c]: i for i, c in enumerate(cells) if c in COLS}; continue
        if not idx: continue
        m = re.match(r"^(Legislative|Congressional) District (\d+)$", first)
        if m: cur = ("ld" if m.group(1) == "Legislative" else "cd", m.group(2)); continue
        vals = {k: num(cells[i]) if i < len(cells) else 0 for k, i in idx.items()}
        if first == "Total:" and cur: out[cur[0]][cur[1]] = vals; cur = None
        elif first == "State Total:": out["state"] = vals
        elif first and not cur and cells[0] and len(cells) > 3 and re.match(r"^[A-Z][a-z]", first) and not first.endswith(":") and first not in ("County", "District"):
            out["co"][first] = vals; out["_last_co"] = first     # county table: first row (oldest period)
        elif first.endswith(":") and not cur: out["_last_co"] = None
        elif not first and not cur and out.get("_last_co") and any(cells): out["co"][out["_last_co"]] = vals   # later periods overwrite: keep the newest
    out.pop("_last_co", None)
    return as_of, out


def main(path=None):
    url = None
    if path: text = open(path, encoding="utf-8-sig").read()
    else: url = newest(); text = requests.get(url, headers=UA, timeout=60).content.decode("utf-8-sig")
    as_of, out = parse(text)
    res = {"as_of": as_of, "source": "Arizona Secretary of State, state voter registration report (active voters)", "url": url or "", **out}
    print(as_of, url, {k: len(v) for k, v in out.items() if isinstance(v, dict)}, out.get("state"))
    if len(out["ld"]) == 30 and len(out["cd"]) == 9: json.dump(res, open("data/registration.json", "w"), separators=(",", ":"))
    else: sys.exit("unexpected report layout")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
