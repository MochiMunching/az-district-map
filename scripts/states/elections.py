"""Election results from official state files where they exist, and OpenElections precinct files for district totals the states
haven't published. A contest holds votes per place in the order of its candidates; races hold the 2026 contests for each seat."""
import csv, io, re, subprocess
from collections import defaultdict
import openpyxl
from util import get, cached, openelections, CACHE

RAW = "https://raw.githubusercontent.com/tonmcg/US_County_Level_Election_Results_08-24/master/"
PRES24 = [["Kamala Harris", "D"], ["Donald Trump", "R"], ["Others", ""]]


def n(x):
    try: return int(float(str(x).replace(",", "")))
    except ValueError: return 0


def party(p):
    p = str(p or "").lower()
    return "D" if "democrat" in p or p == "d" else "R" if "republican" in p or "gop" in p or p == "r" else "I" if "independent" in p or "nonaffil" in p or "no party" in p or "nonpartisan" in p or p in ("i", "nav") else "L" if "libert" in p or p == "l" else "G" if "green" in p or p in ("pg", "g") else p[:3].upper()


def sheet(url): return list(openpyxl.load_workbook(io.BytesIO(cached(url).read_bytes()), read_only=True).worksheets[0].iter_rows(values_only=True))


def table(): return defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
plain = lambda d: {k: list(v) for k, v in d.items()}


def finish(races):
    """Merge write-ins, sort by votes and mark the winner."""
    out = {}
    for lv, R in races.items():
        out[lv] = {}
        for k, L in R.items():
            for post, C in sorted(L.items()):
                c = sorted(([a, p, v] for (a, p), v in C.items() if v), key=lambda z: -z[2])
                if c: out[lv].setdefault(k, []).append({"post": post, "c": c})
    return out


def california(cfg, geo):
    B = "https://elections.cdn.sos.ca.gov/"; sov = sheet(B + "statewide-elections/2026-general/sov/csv-voter-nominated.xlsx"); h = {str(c).strip(): i for i, c in enumerate(sov[0])}
    races = {i: defaultdict(lambda: defaultdict(lambda: defaultdict(int))) for i in ("lower", "upper", "cd")}; gov = table(); where = {"lower": defaultdict(set), "cd": defaultdict(set)}; names = set()
    for r in sov[1:]:
        co, con = str(r[h["County Name"]] or "").strip(), str(r[h["Contest Name"]] or "").strip(); names.add(con)
        if not co or "total" in co.lower(): continue
        co = co.title() if co.isupper() else co
        v, cand, p = n(r[h["Vote Total"]]), str(r[h["Candidate Name"]]).strip(), party(r[h["Party Name"]])
        if con.lower() == "governor": gov["co"][co][0 if "Becerra" in cand else 1 if "Hilton" in cand else 2] += v
        lv = "lower" if "Assembly" in con else "upper" if re.search(r"State Senat", con) else "cd" if re.search(r"United States Rep|Congress|U\.?S\.? House", con) else None
        m = re.search(r"District (\d+)|(\d+)\w* ", con + " ")
        if lv and m:
            k = str(int(m.group(1) or m.group(2))); races[lv][k]["Unexpired term" if re.search("unexpired|partial|short|special|vacan", con, re.I) else ""][cand, p] += v
            if lv in where: where[lv][co].add(k)
    print("  contests:", sorted(names)[:6], len(names))
    # governor by district: precinct files, then official county totals where a county without one sits in a single district
    d = openelections("ca", ["2026/counties"]); have = set(); ck = defaultdict(lambda: [0, 0, 0])
    for f in sorted((d / "2026/counties").glob("*general__*precinct.csv")):
        prec = defaultdict(lambda: [0, 0, 0]); dist = defaultdict(lambda: {"lower": defaultdict(int), "cd": defaultdict(int)}); co = None
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            o, p = r["office"], r["precinct"]; v = n(r["votes"] or 0)
            if re.fullmatch(r"\s*(grand |county )?totals?\s*", p or "", re.I) or re.search(r"under ?votes|over ?votes|ballots cast|registered", r["candidate"] or "", re.I): continue
            co = r["county"].strip()
            if o == "Governor": i = 0 if "ecerra" in r["candidate"].lower() else 1 if "hilton" in r["candidate"].lower() else 2; prec[p][i] += v; ck[co][i] += v
            elif o in ("State Assembly", "U.S. House") and re.search(r"\d", r["district"] or ""): dist[p]["lower" if o == "State Assembly" else "cd"][str(int(re.sub(r"\D", "", r["district"])))] += v
        if not co: continue
        have.add(co)
        for p, g in prec.items():
            for lv in ("lower", "cd"):
                D = dist[p][lv]; t = sum(D.values())
                w = {k: v / t for k, v in D.items()} if t else {next(iter(D)): 1} if len(D) == 1 else {}
                for k, s in w.items():
                    for i in range(3): gov[lv][k][i] += g[i] * s
    miss = {"lower": set(), "cd": set()}; bad = {}
    for co, g in gov["co"].items():
        if co not in have:
            for lv in miss:
                if len(where[lv][co]) == 1:
                    for i in range(3): gov[lv][next(iter(where[lv][co]))][i] += g[i]
                else: miss[lv] |= where[lv][co]
        elif abs(sum(ck[co]) / sum(g) - 1) > .02: bad[co] = round(100 * (sum(ck[co]) / sum(g) - 1), 1)
    print("  precinct files:", len(have), "off by >2%:", bad, "| no governor total:", {a: sorted(b) for a, b in miss.items()})
    for co in bad:
        for lv in miss: miss[lv] |= where[lv][co]
    for lv in miss:
        for k in miss[lv]: gov[lv].pop(k, None)
        gov[lv] = {k: [round(x) for x in v] for k, v in gov[lv].items()}
    # president 2024
    pres = table()
    for lv, f in (("co", "sov/2024-general/ssov/pres-summary-by-county"), ("lower", "sov/2024-general/ssov/pres-by-assembly"), ("upper", "sov/2024-general/ssov/pres-by-senate")):
        R = sheet(f"{B}{f}.xlsx"); hd = next(r for r in R if any("Harris" in str(c) for c in r)); ih, it = (next(i for i, c in enumerate(hd) if w in str(c)) for w in ("Harris", "Trump")); key = None
        for r in R[R.index(hd) + 1:]:
            a = " ".join(str(c).strip() for c in r[:min(ih, it)] if c not in (None, ""))
            if not a or "ercent" in a or re.search(r"total", a, re.I): continue
            m = re.match(r"(State Assembly|State Senate|Senate|Assembly)\D*(\d+)\s*$", a)
            if m: key = m.group(2); continue
            nums = [n(c) for c in r[min(ih, it):]]; k = a if lv == "co" else key
            if k and (lv != "co" or k in geo["names"]["co"]) and sum(nums): D, T = n(r[ih]), n(r[it]); q = pres[lv][k]; q[0] += D; q[1] += T; q[2] += max(0, sum(nums) - D - T)
    M = sheet(B + "statewide-elections/2026-general/sov/csv-ballot-measures.xlsx"); hm = [str(c).strip() for c in M[0]]; print("  measures header:", hm)
    ti = sheet(B + "statewide-elections/2026-general/sov/80-state-ballot-measures.xlsx"); title = {str(a).split()[-1]: str(b).strip() for a, b in zip(ti[0], ti[1]) if a and b}
    cc, cp, cy, cn = (next(i for i, c in enumerate(hm) if re.search(w, c, re.I)) for w in (r"^county( name)?$", r"measure name", r"yes", r"^no\b|no votes|\bno$"))
    mea = defaultdict(dict)
    for r in M[1:]:
        co = str(r[cc] or "").strip(); co = co.title() if co.isupper() else co
        if co in geo["names"]["co"]: mea[str(int(re.search(r"\d+", str(r[cp])).group()))][co] = [n(r[cy]), n(r[cn])]
    con = [{"id": "gov26", "name": "Governor", "year": 2026, "cands": [["Xavier Becerra", "D"], ["Steve Hilton", "R"], ["Others", ""]], "v": {"co": plain(gov["co"]), "lower": gov["lower"], "cd": gov["cd"]},
            "note": "County totals are the official statement of vote. Assembly and congressional totals add up precinct results and are unofficial; the state hasn't published them, or State Senate totals, yet."},
           {"id": "pres24", "name": "President", "year": 2024, "cands": PRES24, "v": {i: plain(pres[i]) for i in pres}, "note": "Not shown for congressional districts, because the 2024 results are on the old lines."}]
    con += [{"id": f"prop{p}", "name": f"Proposition {p}", "title": title.get(p, ""), "year": 2026, "yes": True, "v": {"co": v}} for p, v in sorted(mea.items(), key=lambda z: int(z[0]))]
    # voter registration, October 2026
    reg = {}; W = [i for i in ("co", "lower", "upper", "cd")]
    for lv, f in zip(W, ("county", "assembly", "senate", "congressional")):
        R = sheet(f"{B}ror/15day-gen-2026/{f}.xlsx"); hd = [str(c or "").strip() for c in R[0]]; ix = [hd.index(x) for x in ("Total Registered", "Democratic", "Republican", "No Party Preference")]; key = None; o = defaultdict(lambda: [0] * 4)
        for r in R[1:]:
            a = str(r[0] or "").strip(); b = str(r[1] or "").strip() if lv != "co" else ""
            if lv == "co":
                if a not in geo["names"]["co"]: continue
                k = a
            else:
                m = re.match(r"\D+(\d+)$", a)
                if m: key = m.group(1); continue
                if b not in geo["names"]["co"]: continue
                k = key
            o[k] = [x + n(r[i]) for x, i in zip(o[k], ix)]
        reg[lv] = dict(o)
    src = [["California Secretary of State, Statement of Vote, November 3, 2026", "https://www.sos.ca.gov/elections/prior-elections/statewide-election-results"], ["California Secretary of State, supplement to the 2024 Statement of Vote", "https://www.sos.ca.gov/elections/prior-elections/statewide-election-results"], ["California Secretary of State, Report of Registration, October 2026", "https://www.sos.ca.gov/elections/report-registration"], ["OpenElections precinct files, November 2026", "https://github.com/openelections/openelections-data-ca"]]
    return con, finish(races), reg, src


def abstract(txt):
    """Oregon's PDF abstract: every table is right-aligned, so each header word belongs to the column whose right edge is closest."""
    office = dist = None; head = []; out = []; cols = None
    for ln in txt.split("\n"):
        s = ln.replace("\f", "").rstrip(); t = s.strip()
        if re.fullmatch(r"(US Senator|US Representative|Governor|State Senator|State Representative)", t): office, dist, head = t, None, []; continue
        if re.search(r"Abstract of Votes|^Key \||^\*\* Elected|^\(R\) Rep", t) or not t:
            if not t and cols: cols = None; head = []
            continue
        m = re.match(r"(\d+)(st|nd|rd|th) District(.*)$", t)
        if m: dist, head = m.group(1), []; office = office if not m.group(3) else None; continue
        m = re.match(r"\s*(.+?)((?:\s{2,}[\d,]+)+)$", s)
        if m and office:
            v = [(q.end(), n(q.group())) for q in re.finditer(r"[\d,]+", s[len(m.group(1)) + (len(s) - len(s.lstrip())):])]; off = len(m.group(1)) + (len(s) - len(s.lstrip())); v = [(e + off, x) for e, x in v]
            if cols is None:
                cols = [""] * len(v)
                for hl in head:
                    for w in re.finditer(r"\S+(?: \S+)*", hl):
                        if w.group() == "County" or w.group().startswith("County "): continue
                        j = min(range(len(v)), key=lambda j: abs(v[j][0] - w.end())); cols[j] = (cols[j] + " " + w.group()).strip()
            assert len(v) == len(cols), (office, dist, s, cols); out.append((office, dist, m.group(1).strip(), list(zip(cols, [x for _, x in v]))))
        elif office: head.append(s)
    return out


def oregon(cfg, geo):
    pdf = cached("https://sos.oregon.gov/elections/Documents/statistics/2026-November-General-Election-Official-Results.pdf", "or26.pdf"); txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    stat = {"Governor": table(), "US Senator": table()}; cand = {"Governor": ("Kotek", "Drazan"), "US Senator": ("Merkley", "Smith")}; races = {i: defaultdict(lambda: defaultdict(lambda: defaultdict(int))) for i in ("lower", "upper", "cd")}; tot = {}; won = {}
    for off, d, co, row in abstract(txt):
        lv = {"US Representative": "cd", "State Senator": "upper", "State Representative": "lower"}.get(off)
        if co == "TOTALS": tot[off, d] = [x for _, x in row]; continue
        assert co in geo["names"]["co"], co
        for name, v in row:
            if off in stat: stat[off]["co"][co][0 if cand[off][0] in name else 1 if cand[off][1] in name and "(R)" in name else 2] += v
            else:
                m = re.match(r"(.*?)\s*\(([^)]+)\)$", name.replace("**", "").strip()); k = (m.group(1), party(m.group(2).split(",")[0])) if m else ("Write-ins and other", "")
                races[lv][d][""][k] += v
                if "**" in name: won[lv, d] = k[0]
    for (off, d), t in tot.items():
        have = sum(sum(v) for v in stat[off]["co"].values()) if off in stat else sum(races[{"US Representative": "cd", "State Senator": "upper", "State Representative": "lower"}[off]][d][""].values()); assert have == sum(t), (off, d, have, sum(t))
    R = finish(races)
    for (lv, d), w in won.items(): assert R[lv][d][0]["c"][0][0] == w, (lv, d, w, R[lv][d])
    print("  Oregon races:", {i: len(R[i]) for i in R}, "winners checked:", len(won))
    # president 2024 from precincts; a precinct split between House districts is divided by its House votes
    f = openelections("or", ["2024"]) / "2024/20241105__or__general__precinct.csv"; prec = defaultdict(lambda: [0, 0, 0]); hd = defaultdict(lambda: defaultdict(int)); cd = defaultdict(lambda: defaultdict(int))
    for r in csv.DictReader(open(f, encoding="utf-8-sig")):
        c, k, v = r["candidate"], (r["county"], r["precinct"]), n(r["votes"] or 0)
        if re.search(r"^total|under ?votes|over ?votes|ballots cast|registered", c, re.I): continue
        if r["office"] == "President": prec[k][0 if "Harris" in c else 1 if "Trump" in c else 2] += v
        elif r["office"] == "State House": hd[k][str(n(r["district"]))] += v
        elif r["office"] == "U.S. House": cd[k][str(n(r["district"]))] += v
    pres = table(); lost = defaultdict(int)
    for k, p in prec.items():
        for i in range(3): pres["co"][k[0]][i] += p[i]
        for lv, D in (("lower", hd[k]), ("cd", cd[k])):
            t = sum(D.values()); w = {a: b / t for a, b in D.items()} if t else {a: 1 / len(D) for a in D}
            if not w: lost[lv] += sum(p)
            for a, s in w.items():
                for i in range(3):
                    pres[lv][a][i] += p[i] * s
                    if lv == "lower": pres["upper"][str((int(a) + 1) // 2)][i] += p[i] * s
    print("  votes in precincts with no district:", dict(lost))
    con = [{"id": "gov26", "name": "Governor", "year": 2026, "cands": [["Tina Kotek", "D"], ["Christine Drazan", "R"], ["Others", ""]], "v": {"co": plain(stat["Governor"]["co"])}, "note": "Oregon publishes this by county. Totals by district aren't available yet."},
           {"id": "sen26", "name": "U.S. Senate", "year": 2026, "cands": [["Jeff Merkley", "D"], ["David Brock Smith", "R"], ["Others", ""]], "v": {"co": plain(stat["US Senator"]["co"])}, "note": "Oregon publishes this by county. Totals by district aren't available yet."},
           {"id": "pres24", "name": "President", "year": 2024, "cands": PRES24, "v": {i: {k: [round(x) for x in v] for k, v in pres[i].items()} for i in pres}, "note": "District totals add up precinct results and are unofficial."}]
    src = [["Oregon Secretary of State, official abstract of votes, November 3, 2026", "https://sos.oregon.gov/elections/Pages/electionsstatistics.aspx"], ["OpenElections precinct file, November 2024", "https://github.com/openelections/openelections-data-or"]]
    return con, R, {}, src


WA_CO = dict(zip("AD AS BE CH CM CR CU CZ DG FE FR GA GR GY IS JE KI KP KS KT LE LI MA OK PA PE PI SJ SK SM SN SP ST TH WK WL WM WT YA".split(), "Adams|Asotin|Benton|Chelan|Clallam|Clark|Columbia|Cowlitz|Douglas|Ferry|Franklin|Garfield|Grant|Grays Harbor|Island|Jefferson|King|Kitsap|Kittitas|Klickitat|Lewis|Lincoln|Mason|Okanogan|Pacific|Pend Oreille|Pierce|San Juan|Skagit|Skamania|Snohomish|Spokane|Stevens|Thurston|Wahkiakum|Walla Walla|Whatcom|Whitman|Yakima".split("|")))
WA_M = {"IP26-645": "Repeals the tax on household income over $1 million and bars income taxes", "IL26-001": "Rights of parents to review school materials, get notices and opt children out", "IL26-638": "Sex verification for girls' school sports"}


def king(year, like):
    """King County's final precinct results: rows of precinct, district, race, choice and votes, or [] if not published."""
    L = get("https://api.us.socrata.com/api/catalog/v1", params={"domains": "data.kingcounty.gov", "q": f"November {year} General Election Precinct Results", "limit": 100}).json()["results"]
    ids = [x["resource"]["id"] for x in L if re.search(rf"November {year} General.*Final Precinct Results", x["resource"]["name"])]; out = []; f = "precinct,race,legislativedistrict,congressionaldistrict,countertype"
    if not ids: print("  no King County precinct file for", year, [x["resource"]["name"] for x in L if str(year) in x["resource"]["name"]]); return out
    while True:
        r = get(f"https://data.kingcounty.gov/resource/{ids[0]}.json", params={"$select": f + ",sum(sumofcount) as v", "$where": "countergroup='Total' and (" + " or ".join(f"race like '%{x}%'" for x in like) + ")", "$group": f, "$order": f, "$limit": 50000, "$offset": len(out)}).json(); out += r
        if len(r) < 50000: return out


def washington(cfg, geo):
    where = lambda race: (("lower" if m.group(1).lower().startswith("leg") else "cd"), str(int(m.group(2)))) if (m := re.match(r"(Legislative|Congressional) District (\d+) - (State Rep|State Sen|U\.S\. Rep)", race, re.I)) else None
    def spread(prec, dist, k_of_co, size):
        o = {i: defaultdict(lambda: [0] * size) for i in ("co", "lower", "cd")}; lost = defaultdict(int)
        for k, v in prec.items():
            for i, a in [("co", k_of_co(k[0])), *((lv, next(iter(dist[k][lv])) if len(dist[k][lv]) == 1 else None) for lv in ("lower", "cd"))]:
                if a is None: lost[i] += sum(v); continue
                o[i][a] = [x + y for x, y in zip(o[i][a], v)]
        return {i: plain(d) for i, d in o.items()}, dict(lost)
    dist = defaultdict(lambda: {"lower": set(), "cd": set()}); pr, go = defaultdict(lambda: [0, 0, 0]), defaultdict(lambda: [0, 0, 0]); off = defaultdict(int)
    for r in csv.DictReader(io.StringIO(cached("https://results.vote.wa.gov/results/20241105/export/20241105_AllStatePrecincts.csv").read_text(encoding="utf-8-sig"))):
        k = (r["CountyCode"], r["PrecinctCode"]); c, v = r["Candidate"], n(r["Votes"])
        T = pr if r["Race"] == "President/Vice President" else go if r["Race"] == "Governor" else None; i = 0 if re.search("Harris|Ferguson", c) else 1 if re.search("Trump|Reichert", c) else 2
        if r["PrecinctCode"] == "-1":
            if T is not None: off[r["Race"], r["CountyCode"], i] += v
            continue
        w = where(r["Race"])
        if w: dist[k][w[0]].add(w[1])
        if T is not None and not c.startswith("Levy"): T[k][i] += v
    for (race, co, i), v in off.items():
        s = sum(x[i] for k, x in (pr if race[0] == "P" else go).items() if k[0] == co)
        if i < 2 and co != "KI" and abs(s / v - 1) > .02: print("  ! 2024", race, co, i, s, v)
    # the state file has only a county total for King; the county's own file names the districts of every precinct
    kd = {}
    for k in [k for k in [*pr, *go] if k[0] == "KI"]: pr.pop(k, None); go.pop(k, None)
    for r in king(2024, ("President", "Governor")):
        c, k = r["countertype"], ("KI", r["precinct"])
        if not r.get("legislativedistrict") or not r.get("congressionaldistrict"): continue   # the elections office's own handful of ballots
        kd[r["precinct"]] = dist[k] = {"lower": {str(n(r["legislativedistrict"]))}, "cd": {str(n(r["congressionaldistrict"]))}}
        if re.search(r"registered|times|lieutenant", c + r["race"], re.I): continue
        (pr if "President" in r["race"] else go)[k][0 if re.search("Harris|Ferguson", c) else 1 if re.search("Trump|Reichert", c) else 2] += n(r["v"])
    for t, race in ((pr, "President/Vice President"), (go, "Governor")): print("  King", race, [sum(x[i] for k, x in t.items() if k[0] == "KI") for i in range(3)], "state file", [off[race, "KI", i] for i in range(3)])
    P, l1 = spread(pr, dist, WA_CO.get, 3); G, l2 = spread(go, dist, WA_CO.get, 3); print("  2024 votes with no single district:", l1, l2)
    for o, race in ((P, "President/Vice President"), (G, "Governor")):   # county figures: the state's own totals
        for co, nm in WA_CO.items(): o["co"][nm] = [off[race, co, i] for i in range(3)]
    d = openelections("wa", ["2026"]) / "2026"; dist = defaultdict(lambda: {"lower": set(), "cd": set()}); mea = {m: defaultdict(lambda: [0, 0]) for m in WA_M}; races = {i: defaultdict(lambda: defaultdict(lambda: defaultdict(int))) for i in ("lower", "cd")}
    skip = re.compile(r"ballots cast|over ?votes|under ?votes|registered", re.I)
    for r in csv.DictReader(open(d / "20261103__wa__general__precinct.csv", encoding="utf-8-sig")):
        k = (r["county"], r["precinct_code"] or r["precinct"]); w = where(r["office"])
        if w and not re.search("total", r["precinct"], re.I): dist[k][w[0]].add(w[1])
        m = re.match(r"Initiative Measure No\. (\S+)", r["office"])
        if m and m.group(1) in mea and r["candidate"] in ("Yes", "No"): mea[m.group(1)][k][r["candidate"] == "No"] += n(r["votes"] or 0)
    k26 = king(2026, ("Initiative Measure",)); hidden = {"lower": set(), "cd": set()}
    for r in k26:
        m = re.search(r"I[PL]26-\d+", r["race"]); k = ("King", r["precinct"])
        if not m or not r.get("legislativedistrict") or r["countertype"] not in ("Yes", "No"): continue
        dist[k] = {"lower": {str(n(r["legislativedistrict"]))}, "cd": {str(n(r["congressionaldistrict"]))}}; mea[m.group()][k][r["countertype"] == "No"] += n(r["v"])
    if not any(sum(v) for k, v in mea["IL26-638"].items() if k[0] == "King"):   # no count by precinct for King: leave its districts blank
        for k in dist:
            if k[0] == "King":
                for lv in hidden: hidden[lv] |= dist[k][lv]
        print("  initiatives left blank in King County districts:", {a: len(b) for a, b in hidden.items()})
    miss = defaultdict(int)
    for k in {k for m in mea.values() for k in m}:   # precincts without a listed race: King's own district list
        for lv in ("lower", "cd"):
            if len(dist[k][lv]) != 1: miss[k[0], lv] += sum(mea["IL26-638"][k])
    print("  2026 votes with no district:", {k: v for k, v in miss.items() if v})
    offc = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for r in csv.DictReader(open(d / "20261103__wa__general__county.csv", encoding="utf-8-sig")):
        w = where(r["office"]); v = n(r["votes"] or 0)
        if w and not skip.search(r["candidate"]):
            post = re.sub(r"^.* - (State Representative Pos\. |State |U\.S\. Representative)", "", r["office"]); post = {"1": "House, position 1", "2": "House, position 2", "Senator": "Senate"}.get(post, "")
            races[w[0]][w[1]][post][("Write-ins", "") if "write" in r["candidate"].lower() else (r["candidate"], party(r["party"]))] += v
        m = re.match(r"Initiative Measure No\. (\S+)", r["office"])
        if m and m.group(1) in mea and r["candidate"] in ("Yes", "No"): offc[m.group(1)][r["county"]][r["candidate"] == "No"] += v
    con = [{"id": "pres24", "name": "President", "year": 2024, "cands": PRES24, "v": P}, {"id": "gov24", "name": "Governor", "year": 2024, "cands": [["Bob Ferguson", "D"], ["Dave Reichert", "R"], ["Others", ""]], "v": G}]
    for m, t in WA_M.items():
        o, lost = spread(mea[m], dist, lambda c: c, 2)
        for lv in hidden: o[lv] = {k: v for k, v in o[lv].items() if k not in hidden[lv]}
        diff = {c: (o["co"].get(c), offc[m][c]) for c in offc[m] if list(o["co"].get(c, [])) != offc[m][c]}
        print("  ", m, [sum(v[i] for v in offc[m].values()) for i in (0, 1)], "no district:", lost, "county/precinct differences:", dict(list(diff.items())[:4]), len(diff)); o["co"] = plain(offc[m])
        con.append({"id": m.lower(), "name": f"Initiative {m}", "title": t, "year": 2026, "yes": True, "v": o, "note": "Compiled from county results by OpenElections." + (" King County's count by precinct isn't available, so districts that reach into King County are left blank." if hidden["cd"] else "")})
    src = [["Washington Secretary of State, November 2024 results by precinct", "https://results.vote.wa.gov/results/20241105/export.html"], ["King County Elections, November 2024 final precinct results", "https://data.kingcounty.gov/d/uuda-pmuy"], ["OpenElections, Washington results by county and precinct, November 2026", "https://github.com/openelections/openelections-data-wa"]]
    return con, finish(races), {}, src


def history(st, cfg, geo, V, trends, contests):
    """Presidential margin by county, 2008 on. The 2024 point comes from the state's own results."""
    if "co" not in next(c for c in contests if c["id"] == "pres24")["v"]: return   # Alaska reports no votes by borough
    f = cfg["fips"]; H = defaultdict(dict); tot = defaultdict(lambda: [0, 0, 0]); nm = geo["fips_co"]
    for r in csv.DictReader(io.StringIO(get(RAW + "US_County_Level_Presidential_Results_08-16.csv").content.decode("latin-1"))):
        c = r["fips_code"].zfill(5)
        if c[:2] == f:
            for y in (2008, 2012, 2016): H[y][nm[c[2:]]] = [n(r[f"dem_{y}"]), n(r[f"gop_{y}"]), n(r[f"total_{y}"])]
    for r in csv.DictReader(io.StringIO(get(RAW + "2020_US_County_Level_Presidential_Results.csv").text)):
        c = r["county_fips"].zfill(5)
        if c[:2] == f: H[2020][nm[c[2:]]] = [n(r["votes_dem"]), n(r["votes_gop"]), n(r["total_votes"])]
    H[2024] = {k: [v[0], v[1], sum(v)] for k, v in next(c for c in contests if c["id"] == "pres24")["v"]["co"].items()}
    m = lambda v: round(100 * (v[0] - v[1]) / v[2], 1)
    for y in sorted(H):
        for k, v in H[y].items():
            trends["co"][k].setdefault("margin_pres24", []).append([str(y), m(v)]); tot[y] = [a + b for a, b in zip(tot[y], v)]
    trends["state"]["margin_pres24"] = [[str(y), m(tot[y])] for y in sorted(H)]; print("  counties per year:", {y: len(H[y]) for y in H})


def build(st, cfg, geo):
    if st in ("ca", "or", "wa"): return {"ca": california, "or": oregon, "wa": washington}[st](cfg, geo)
    import west
    return west.build(st, cfg, geo)
