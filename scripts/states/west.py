"""Election results for the nine Western states added after California, Oregon and Washington.

President 2024 comes from the MIT Election Data and Science Lab's precinct files (New Mexico: OpenElections, which names every
district). November 2026 comes from each state's own results files, except Nevada, whose results site doesn't allow automated
downloads: its figures are compiled by Wikipedia editors from the Secretary of State's results."""
import csv, html, io, json, re, subprocess, time, zipfile
from collections import Counter, defaultdict
import openpyxl
from util import S, get, cached, openelections, CACHE

PRES24 = [["Kamala Harris", "D"], ["Donald Trump", "R"], ["Others", ""]]
SKIP = re.compile(r"under ?votes?|over ?votes?|registered|ballots? cast|times cast|blank|^total (votes|ballots)|votes cast", re.I)
SMALL = {"Ii": "II", "Iii": "III", "Iv": "IV", "Jr": "Jr", "Sr": "Sr"}


def n(x):
    try: return int(float(re.sub(r"[^\d.-]", "", str(x)) or 0))
    except ValueError: return 0


def party(p):
    p = str(p or "").strip().lower()
    for k, v in (("dem", "D"), ("rep", "R"), ("libert", "L"), ("lib", "L"), ("green", "G"), ("independent american", "IAP"), ("iap", "IAP"), ("con", "CON"), ("forward", "FWD"), ("fwd", "FWD"), ("ctry", "CP"), ("country", "CP"), ("ind", "I"), ("una", "I"), ("non", "I"), ("no pol", "I"), ("und", "I"), ("npp", "I")):
        if p.startswith(k): return v
    return {"d": "D", "r": "R", "l": "L", "g": "G", "n": "I", "i": "I"}.get(p, "" if not p else "I")


def nice(s):
    """Names printed in capitals, or last name first, as people write them."""
    s = re.sub(r"\s+", " ", str(s)).strip()
    if s.isupper(): s = re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), re.sub(r"[A-Za-zÀ-ÿ]+", lambda m: SMALL.get(m.group().capitalize(), m.group().capitalize()), s)); s = re.sub(r"(?<=[A-Za-z])'([A-Z])(?= |$)", lambda m: "'" + m.group(1).lower(), s); s = re.sub(r'\b(O|D)\'([a-z])', lambda m: m.group(1) + "'" + m.group(2).upper(), s)
    return s
capword = lambda s: re.sub(r"[A-ZÀ-Þ][A-ZÀ-Þ'’]+", lambda m: m.group() if m.group() in ("II", "III", "IV") else nice(m.group()), s)
flip = lambda s: capword(re.sub(r"^([^,]+), (.*?)(,? (?:Jr|Sr|II|III)\.?)?$", r"\2 \1\3", re.sub(r"\s+", " ", s).strip()))
label = lambda k: str(int(k)) if str(k).isdigit() else k
AL = "At-large"


def contest(id_, name, year, V, note="", title=""):
    """V = {level: {place: Counter({(candidate, party): votes})}}. The first two columns are the top Democrat and Republican;
    if an independent finished ahead of either, the map uses the leader's share instead of the two-party margin."""
    V = {lv: d for lv, d in V.items() if d}; tot = sum((c for c in V.get("co", V.get("lower")).values()), Counter()); T = sum(tot.values())
    top = lambda p: next((k for k, _ in tot.most_common() if k[1] == p), None); D, R = top("D"), top("R"); rest = [k for k, v in tot.most_common() if k not in (D, R) and v >= .02 * T and "write" not in k[0].lower() and not k[0].startswith("None of")][:4]
    C = [k for k in (D, R) if k] + rest; two = bool(D and R) and all(tot[k] < min(tot[D], tot[R]) for k in rest)
    if not two: C.sort(key=lambda k: -tot[k])
    vec = lambda c: [c[k] for k in C] + [sum(c.values()) - sum(c[k] for k in C)]
    o = {"id": id_, "name": name, "year": year, "cands": [list(k) for k in C] + [["Others", ""]], "v": {lv: {k: vec(c) for k, c in d.items()} for lv, d in V.items()}, "total": vec(tot)}
    if not two: o["share"] = C[0][0]
    if two and any(k[1] in ("D", "R") and tot[k] >= .05 * T for k in rest): note = (note + " The margin compares the top Democrat with the top Republican, though others from the same party also ran.").strip()
    if note: o["note"] = note
    if title: o["title"] = title
    return o


def measure(id_, name, title, V, need=50, note=""):
    o = {"id": id_, "name": name, "title": title, "year": 2026, "yes": True, "v": {lv: {k: list(v) for k, v in d.items()} for lv, d in V.items() if d}}; first = o["v"].get("co") or o["v"]["lower"]; o["total"] = [sum(v[j] for v in first.values()) for j in (0, 1)]
    if need != 50: o["need"] = need
    if note: o["note"] = note
    return o


def finish(R):
    """{level: {district: {post: Counter}}} to the published list, winner first."""
    out = {}
    for lv, d in R.items():
        out[lv] = {}
        for k, P in d.items():
            for post, c in sorted(P.items()):
                L = [[a, p, v] for (a, p), v in c.most_common() if v]
                if L: out[lv].setdefault(k, []).append({"post": post, "c": L})
    return out
newraces = lambda *lv: {i: defaultdict(lambda: defaultdict(Counter)) for i in lv}


# ---------- president 2024 ----------
def rows24(st):
    if st == "nm":
        d = openelections("nm", ["2024"]) / "2024"; f = next(d.glob("*general*precinct.csv")); O = {"President": "P", "State House": "lower", "State Senate": "upper", "U.S. House": "cd"}
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            if r["office"] in O: yield r["county"], r["precinct"], O[r["office"]], r["district"], r["candidate"], n(r["votes"])
        return
    z = zipfile.ZipFile(cached(f"https://raw.githubusercontent.com/MEDSL/2024-elections-official/main/individual_states/{st}24.zip")); f = next(x for x in z.namelist() if x.endswith(".csv") and "__MACOSX" not in x); O = {"US PRESIDENT": "P", "STATE HOUSE": "lower", "STATE SENATE": "upper", "US HOUSE": "cd"}
    for r in csv.DictReader(io.TextIOWrapper(z.open(f), encoding="utf-8", errors="replace")):
        if r["office"] in O and r["special"] != "TRUE": yield r["county_fips"], r["precinct"], O[r["office"]], r["district"], r["candidate"], n(r["votes"])


def spread(prec, dist, levels, nest, co, size):
    """Add precinct votes up to districts. A precinct split between districts is divided by the votes cast there in each district's race."""
    out = {lv: defaultdict(lambda: [0.0] * size) for lv in ["co", *levels]}; lost = Counter()
    for k, v in prec.items():
        c = co(k)
        if c: out["co"][c] = [a + b for a, b in zip(out["co"][c], v)]
        for lv in levels:
            D = dist[lv].get(k) or {}; t = sum(D.values()); W = {a: b / t for a, b in D.items()} if t else {a: 1 / len(D) for a in D}
            if not W: lost[lv] += sum(v)
            for a, w in W.items(): out[lv][a] = [x + w * y for x, y in zip(out[lv][a], v)]
    if nest and "upper" in out:   # every Senate district is made of whole House districts
        out["upper"] = defaultdict(lambda: [0.0] * size); lost.pop("upper", None)
        for a, v in out["lower"].items():
            if nest[a]: out["upper"][nest[a]] = [x + y for x, y in zip(out["upper"][nest[a]], v)]
    return {lv: {k: [round(x) for x in v] for k, v in d.items()} for lv, d in out.items()}, lost


def nesting(geo, levels):
    """{House district: its Senate district} where the state builds Senate districts from pairs of House districts."""
    return geo.get("nest", {}) if "upper" in levels else {}


def president(st, cfg, geo):
    L = {l["id"]: l["n"] for l in cfg["levels"] if l["id"] != "co"}; nest = nesting(geo, L); prec = defaultdict(lambda: [0, 0, 0]); dist = {lv: defaultdict(lambda: Counter()) for lv in L}; nm = geo["fips_co"]
    for c, p, o, d, cand, v in rows24(st):
        if SKIP.search(cand): continue
        k = (c, p)
        if o == "P": prec[k][0 if "HARRIS" in cand.upper() else 1 if "TRUMP" in cand.upper() else 2] += v
        elif o in L:
            if cfg.get("both") and o == "lower": continue
            if L[o] > 1: dist[o][k][label(re.sub(r"^0+", "", str(d).strip()))] += v
        if o == "upper" and "upper" not in L: dist["lower"][k][label(re.sub(r"^0+", "", str(d).strip()))] += v
    for k in prec:
        if L["cd"] == 1: dist["cd"][k] = Counter({AL: 1})
        if st == "hi": dist["lower"][k] = Counter({str(int(k[1][:2])): 1})   # Hawaii's precinct numbers start with the House district
        m = st == "ak" and (re.match(r"0*(\d+)-", k[1]) or re.match(r"District (\d+)\b", k[1]))
        if m: dist["lower"][k] = Counter({m.group(1): 1})
    levels = [i for i in L if not (i == "cd" and cfg.get("cd_redrawn"))]
    co = (lambda k: None) if st == "ak" else (lambda k: names(geo)(k[0])) if st == "nm" else (lambda k: nm.get(k[0][-3:]))
    V, lost = spread(prec, dist, levels, nest, co, 3); T = [sum(v[j] for v in prec.values()) for j in range(3)]
    for lv in list(V):
        if not V[lv]: V.pop(lv)
    print("  president 2024", T, {i: len(V[i]) for i in V}, "nested" if nest else "", "not placed (%):", {k: round(100 * v / sum(T), 2) for k, v in lost.items()})
    note = "Precinct results added up to districts, so district figures are unofficial."; miss = [l["plural"] for l in cfg["levels"] if l["id"] in L and len(V.get(l["id"], {})) < l["n"]]
    if miss: note += f" {' and '.join(miss)} without a figure weren't on the 2024 ballot, have new lines or don't match precinct lines."
    if st == "nm":   # New Mexico hides small precinct counts, mostly for minor parties, so counties come from a compilation that matches the certified total
        for r in csv.DictReader(io.StringIO(get("https://raw.githubusercontent.com/tonmcg/US_County_Level_Election_Results_08-24/master/2024_US_County_Level_Presidential_Results.csv").text)):
            if r["county_fips"].zfill(5)[:2] == cfg["fips"]: d, g, t = (round(float(r[c])) for c in ("votes_dem", "votes_gop", "total_votes")); assert nm[r["county_fips"][-3:]] in V["co"]; V["co"][nm[r["county_fips"][-3:]]] = [d, g, t - d - g]
        T = [sum(v[j] for v in V["co"].values()) for j in range(3)]; note += " Counties use official totals. New Mexico hides small precinct counts, so other candidates are undercounted in districts."
    if st == "ak": note = "Alaska counts votes by House district, not by borough. Votes from overseas aren't tied to a district."
    if st == "hi": note += " Kalawao votes with Maui County."
    return {"id": "pres24", "name": "President", "year": 2024, "cands": PRES24, "v": V, "total": T, "note": note}


# ---------- the nine states ----------
def book(name, url=None, data=None):
    if url: data = cached(url, name).read_bytes()
    return openpyxl.load_workbook(io.BytesIO(data))


def totalvote(host, kind, by):
    """Montana and New Mexico run the same results site; its Export button returns a workbook with one sheet per contest."""
    p = CACHE / f"{host.split('.')[1]}_{host.split('.')[-2]}_{kind}.xlsx"
    if not p.exists():
        u = f"https://{host}/ResultsSW.aspx?type={kind}&map={by}"; f = {k: html.unescape(v) for k, v in re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', get(u).text)}
        f.update(__EVENTTARGET="ctl00$NavLinks$lnkbtnSWExport", __EVENTARGUMENT=""); r = S.post(u, data=f, timeout=180); assert r.content[:2] == b"PK", (host, kind); p.write_bytes(r.content)
    out = []
    for s in openpyxl.load_workbook(p).worksheets:
        R = list(s.iter_rows(values_only=True)); i = next(i for i, r in enumerate(R) if len(r) > 1 and r[1] == "County"); assert "2026" in str(R[0][0]) and "General" in str(R[0][0]), R[0]
        rows = {str(r[1]).strip(): [n(x) for x in r[2:]] for r in R[i + 1:] if r[1]}; tot = rows.pop("TOTALS"); assert [sum(c) for c in zip(*rows.values())] == tot, s.title
        out.append((s.title, re.sub(r"\s+", " ", str(R[i][0])).strip(), [str(x or "").strip() for x in R[i][2:]], rows, tot))
    return out


def fold(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower().replace(" county", "").replace("&", "and").strip()


def names(geo):
    m = {fold(k): k for k in geo["names"]["co"]}
    return lambda s: m[fold(str(s))]


def montana(cfg, geo):
    H = "electionresults.mt.gov"; co = names(geo); R = newraces("lower", "upper", "cd"); con = []; note = "From the state's results site."
    for _, t, C, rows, _ in totalvote(H, "FED", "CTY") + totalvote(H, "SENATE", "DIST") + totalvote(H, "HOUSE", "DIST"):
        K = [(nice(c.split("\n")[0]), party(c.split("\n")[1] if "\n" in c else "")) for c in C]; V = {co(k): Counter(dict(zip(K, v))) for k, v in rows.items()}; d = re.search(r"DISTRICT (\d+)|(\d)(?:ST|ND) CONG", t)
        if t == "UNITED STATES SENATOR": con.append(contest("sen26", "U.S. Senate", 2026, {"co": V}, note + " By county only."))
        elif d: R["cd" if d.group(2) else "upper" if "SENATOR" in t else "lower"][d.group(1) or d.group(2)]["Unexpired term" if re.search("UNEXPIRED|SPECIAL", t) else ""].update(sum(V.values(), Counter()))
    T = {"CI-132": "Keeps judicial elections nonpartisan", "CI-133": "Makes citizen initiatives and referendums a fundamental right", "I-194": "Bars corporations and other organizations from political spending"}
    for _, t, C, rows, _ in totalvote(H, "BQ", "CTY"): i = t.split()[0]; assert C == ["Yes", "No"]; con.append(measure(i.lower(), i, T[i], {"co": {co(k): v for k, v in rows.items()}}, note=note))
    return con, finish(R), [["Montana Secretary of State, November 2026 results", "https://electionresults.mt.gov/"]]


def newmexico(cfg, geo):
    H = "electionresults.sos.nm.gov"; co = names(geo); R = newraces("lower", "upper", "cd"); con = []
    q = "%7B%22global%22%3A%7B%22years%22%3A%7B%22from%22%3A2026%2C%22to%22%3A2026%7D%7D%2C%22contests%22%3A%7B%22candidates%22%3A%5B%5D%2C%22offices%22%3A%5B%5D%2C%22divisions%22%3A%5B%5D%7D%2C%22voterStats%22%3Afalse%2C%22stages%22%3A%5B%5D%2C%22specialElectionsOnly%22%3Afalse%7D"
    O = {"State Representative": "lower", "State Senate": "upper", "State Senator": "upper", "United States Representative": "cd"}; sw = {"Governor": Counter(), "United States Senator": Counter()}
    chan = defaultdict(lambda: defaultdict(int))
    for r in csv.DictReader(io.StringIO(cached(f"https://nm.elstats.civera.com/api/download_search.csv?search={q}&division_type=grand_total", "nm_2026.csv").read_text(encoding="utf-8-sig"))):
        if r["election_type"] != "General" or not r["candidate_name"] or SKIP.search(r["candidate_name"]): continue
        chan[r["office_name"], r["district_name"], r["contest_id"], r["candidate_name"], r["candidate_party_name"]][r["vote_channel"]] += n(r["votes"])
    for (off, dist, _, c, p), ch in chan.items():
        v = ch.get("Total") or ch.get("") or sum(ch.values()); K = (nice(c), party(p))
        if off in O: R[O[off]][label(re.search(r"\d+", dist).group())][""][K] += v
        elif off in sw: sw[off][K] += v
    for title, t, C, rows, tot in totalvote(H, "FED", "CTY") + totalvote(H, "SW", "CTY"):
        i = "Governor" if t.startswith("Governor") else t if t in sw else None
        if not i or not title.startswith("Total"): continue
        K = [next(k for k, v in sw[i].items() if v == x) for x in tot]   # the workbook has no parties, so candidates are matched by their exact totals
        con.append(contest("gov26" if i == "Governor" else "sen26", "Governor" if i == "Governor" else "U.S. Senate", 2026, {"co": {co(k): Counter(dict(zip(K, v))) for k, v in rows.items()}}, "From the Secretary of State. By county only."))
    return sorted(con, key=lambda c: c["id"]), finish(R), [["New Mexico Secretary of State, November 2026 results", "https://electionresults.sos.nm.gov/"], ["OpenElections precinct file, November 2024", "https://github.com/openelections/openelections-data-nm"]]


def colorado(cfg, geo):
    B = "https://www.sos.state.co.us/pubs/elections/Results/2026/"; co = names(geo); R = newraces("lower", "upper", "cd"); sw = defaultdict(lambda: defaultdict(Counter)); tot = Counter()
    for r in list(book("co26.xlsx", B + "2026GeneralCandidateResults.xlsx").worksheets[0].iter_rows(values_only=True))[1:]:
        off, c, p, k, v = str(r[0] or ""), str(r[1] or ""), r[2], str(r[3] or ""), n(r[4]); m = re.match(r"(State Representative|State Senate|United States Representative) - District (\d+)$", off)
        if not k or "total" in k.lower() or c == "Total Votes":
            if c and c != "Total Votes" and "total" in k.lower(): tot[off, c] = v
            continue
        K = (re.sub(r" / .*", "", c), party(p)); tot[off, c, "sum"] += v
        if m: R["lower" if "State Rep" in off else "upper" if off.startswith("State Sen") else "cd"][m.group(2)][""][K] += v
        elif off in ("United States Senator", "Governor/Lieutenant Governor", "Attorney General", "Secretary of State", "State Treasurer"): sw[off][co(k)][K] += v
    for k, v in tot.items():
        if len(k) == 2: assert tot[(*k, "sum")] == v, (k, v, tot[(*k, "sum")])
    con = [contest("gov26", "Governor", 2026, {"co": dict(sw["Governor/Lieutenant Governor"])}, "Certified results. By county only."), contest("sen26", "U.S. Senate", 2026, {"co": dict(sw["United States Senator"])}, "Certified results. By county only."), *(contest(i, t, 2026, {"co": dict(sw[o])}, "Certified results. By county only.") for i, t, o in (("ag26", "Attorney General", "Attorney General"), ("sos26", "Secretary of State", "Secretary of State"), ("treas26", "State Treasurer", "State Treasurer")))]; M = defaultdict(lambda: [None, {}])
    for r in list(book("co26m.xlsx", B + "2026GeneralBallotIssueResults.xlsx").worksheets[0].iter_rows(values_only=True))[1:]:
        if r[2] and "total" not in str(r[2]).lower() and not r[0].startswith("Ballot Issue"): M[r[0]][0] = r[1]; M[r[0]][1][co(r[2])] = [n(r[3]), n(r[5])]
    # 81 to 86 add to the constitution, which takes 55%; 87 only needed a majority because it removes language
    for i, (t, v) in M.items(): con.append(measure(i.lower().replace("proposition ", "prop").replace("amendment ", "amend"), i, t, {"co": v}, 55 if re.match(r"Amendment 8[1-6]$", i) else 50))
    return con, finish(R), [["Colorado Secretary of State, certified results, November 3, 2026", "https://www.sos.state.co.us/pubs/elections/Results/Archives.html"]]


def idaho(cfg, geo):
    U = "https://results.voteidaho.gov/results/public/api/elections/{}/nov2026/data"; tx = lambda x: x[0]["text"] if isinstance(x, list) and x else str(x or "")
    J = json.loads(cached(U.format("id"), "id26.json").read_text()); R = newraces("lower", "cd"); P = {}; sw = defaultdict(Counter); want = {"Governor": "gov26", "United States Senator": "sen26"}
    opts = lambda b: [(tx(o["name"]), party(tx((o.get("party") or {}).get("name")) if isinstance(o.get("party"), dict) else o.get("party")), n(o["voteCount"])) for o in b["summaryResults"]["ballotOptions"]]
    for b in J["ballotItems"]:
        t = tx(b["name"]); m = re.match(r"(United States Representative|State Senator|State Representative) District (\d+)(?: Seat ([AB]))?$", t)
        for c, p, v in opts(b):
            c = re.sub(r"\s*\(Write-in\)", " (write-in)", c)
            if m: R["cd" if m.group(1).startswith("U") else "lower"][m.group(2)]["" if m.group(1).startswith("U") else "Senate" if "Senator" in t else f"House, seat {m.group(3)}"][c, p] += v
            elif t in want: P[t, c] = p; sw[t][c] += v
    V = {t: defaultdict(Counter) for t in want}; T = {"House Joint Resolution 4": ("hjr4", "HJR 4", "Gives only the Legislature the power to legalize marijuana and other drugs"), "House Joint Resolution 6": ("hjr6", "HJR 6", "Makes English the state's official language"), "Proposition 1": ("prop1", "Proposition 1", "Reproductive Freedom and Privacy Act, creating a right to abortion before viability")}; M = {k: {} for k in T}
    for k in sorted(geo["names"]["co"]):
        s = k.lower().replace(" ", "-") + "-county-id"; j = json.loads(cached(U.format(s), f"id26_{s}.json").read_text())
        for b in j["ballotItems"]:
            t = tx(b["name"])
            if t in want:
                for c, _, v in opts(b): c = re.sub(r"\s*\(Write-in\)", " (write-in)", c); V[t][k][c, P.get((t, c), "")] += v
            for q in T:
                if re.search(rf"{q}\b", t):
                    o = {("yes" if re.match(r"yes|in favor|for", a, re.I) or p == "Yes" else "no"): v for a, p, v in opts(b)}; assert len(o) == 2, opts(b); M[q][k] = [o["yes"], o["no"]]
    con = []
    for t, i in want.items():
        a, b = sum(sum(c.values()) for c in V[t].values()), sum(sw[t].values()); print("  Idaho", t, a, "statewide", b); assert abs(a / b - 1) < .001; con.append(contest(i, "Governor" if i[0] == "g" else "U.S. Senate", 2026, {"co": dict(V[t])}, "From VoteIdaho's results site, last updated in December 2026."))
    con += [measure(i, a, b, {"co": M[q]}) for q, (i, a, b) in T.items()]
    return con, finish(R), [["VoteIdaho, Idaho Secretary of State, November 2026 results", "https://results.voteidaho.gov/results/public/id/elections/nov2026"]]


def utah(cfg, geo):
    co = names(geo); R = newraces("lower", "upper", "cd"); M = defaultdict(lambda: defaultdict(lambda: [0, 0])); d = openelections("ut", ["2026/counties"]) / "2026/counties"
    for f in sorted(d.glob("20261103__ut__general__*__county.csv")):
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            lv = {"State House": "lower", "State Senate": "upper", "U.S. House": "cd"}.get(r["office"]); c = r["candidate"]
            if lv and c and not SKIP.search(c): R[lv][label(r["district"])][""][("Write-ins", "") if "write" in c.lower() else (nice(c), party(r["party"]))] += n(r["votes"])
            elif r["office"].startswith("Constitutional Amendment") and re.match(r"for|yes|against|no", c or "", re.I): M[r["office"][-1]][co(r["county"])][bool(re.match("against|no", c, re.I))] += n(r["votes"])
    for d in R.values():   # one county lists some candidates on two rows, one of them without the party
        for P in d.values():
            for post, c in P.items():
                for (a, p), v in list(c.items()):
                    if p or a == "Write-ins": continue
                    q = next((k for k in c if k[0] == a and k[1]), None)
                    if q: c[q] += v; del c[a, p]
    # Weber County left some parties out altogether; the state's canvass names the party of each winner
    pdf = cached("https://vote.utah.gov/wp-content/uploads/2026/11/2026-General-Election-State-Canvass-Certification.pdf", "ut26.pdf"); txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    for w, k, p, name in re.findall(r"Utah (House|Senate) District (\d+) +(Republican|Democratic|Unaffiliated|Forward)\s{2,}(\S+(?: \S+)*)[ ]*$", txt, re.M):
        c = R["lower" if w == "House" else "upper"][k][""]; top = c.most_common(1)[0][0]; assert fold(top[0]).split()[-1] == fold(name).split()[-1], (w, k, name, top)
        if not top[1]: c[top[0], party(p)] = c.pop(top)
    T = {"A": "Drops the newspaper rule for publishing proposed amendments; they'd be published for 60 days as state law sets out", "B": "Requires 60% of the vote for initiatives that raise or create taxes"}
    return [measure(f"amend_{k.lower()}", f"Amendment {k}", T[k], {"co": M[k]}, note="Compiled from county canvasses by OpenElections.") for k in "AB"], finish(R), [["Utah Lieutenant Governor, statewide canvass, November 2026", "https://vote.utah.gov/historical-election-results/"], ["OpenElections, Utah results by county, November 2026", "https://github.com/openelections/openelections-data-ut"]]


def wyoming(cfg, geo):
    d = openelections("wy", ["2026"]) / "2026"; co = names(geo); R = newraces("lower", "upper", "cd"); C = {"Governor": defaultdict(Counter), "U.S. Senate": defaultdict(Counter)}; prop = {}
    K = lambda r: ("Write-ins", "") if "write" in r["candidate"].lower() else (r["candidate"], party(r["party"]))
    for r in csv.DictReader(open(d / "20261103__wy__general__county.csv", encoding="utf-8-sig")):
        lv = {"State House": "lower", "State Senate": "upper", "U.S. House": "cd"}.get(r["office"]); v = n(r["votes"])
        if "Proposition Number One" in r["office"] and r["candidate"] in ("For", "Against"): prop.setdefault(co(r["county"]), [0, 0])[r["candidate"] == "Against"] += v
        if SKIP.search(r["candidate"]): continue
        if lv: R[lv][label(r["district"]) if lv != "cd" else AL][""][K(r)] += v
        elif r["office"] in C: C[r["office"]][co(r["county"])][K(r)] += v
    prec = {o: defaultdict(Counter) for o in C}; dist = {"lower": defaultdict(Counter)}
    for r in csv.DictReader(open(d / "20261103__wy__general__precinct.csv", encoding="utf-8-sig")):
        k = (r["county"], r["precinct"])
        if SKIP.search(r["candidate"]) or re.search("total", r["precinct"], re.I): continue
        if r["office"] == "State House": dist["lower"][k][label(r["district"])] += n(r["votes"])
        elif r["office"] in prec: prec[r["office"]][k][K(r)] += n(r["votes"])
    nest = nesting(geo, {"lower": 1, "upper": 1}); con = []
    for o, i, nm in (("Governor", "gov26", "Governor"), ("U.S. Senate", "sen26", "U.S. Senate")):
        keys = sorted({c for p in prec[o].values() for c in p}); V, lost = spread({k: [p[c] for c in keys] for k, p in prec[o].items()}, dist, ["lower"], None, lambda k: co(k[0]), len(keys)); a, b = sum(map(sum, V["co"].values())), sum(sum(c.values()) for c in C[o].values()); print("  Wyoming", o, "precincts", a, "counties", b, "not placed", dict(lost)); assert abs(a / b - 1) < .005
        W = {k: Counter(dict(zip(keys, v))) for k, v in V["lower"].items()}; X = {"co": dict(C[o]), "lower": W}
        if nest:
            X["upper"] = defaultdict(Counter)
            for k, c in W.items():
                if nest[k]: X["upper"][nest[k]].update(c)
        con.append(contest(i, nm, 2026, X, "Compiled from county results by OpenElections. District figures add up precincts and are unofficial."))
    con.append(measure("prop1", "Proposition 1", "Exempts half of a primary home's value from property tax", {"co": prop}, note="Wyoming initiatives need a majority of everyone who voted in the election, so blank ballots count as no."))
    return con, finish(R), [["OpenElections, Wyoming results by county and precinct, November 2026", "https://github.com/openelections/openelections-data-wy"]]


def alaska(cfg, geo):
    B = "https://www.elections.alaska.gov/enr/26GENR/results/"; nest = nesting(geo, {"lower": 1, "upper": 1}); R = newraces("lower", "upper", "cd"); sw = {"Governor / Lieutenant Governor": defaultdict(Counter), "U.S. Senator": defaultdict(Counter), "U.S. Representative": defaultdict(Counter)}; bm = {"BM#2 24ESEG": {}, "BM#3 25USCV": {}}
    for r in csv.DictReader(open(cached(B + "GA_ENR_Precinct_State_of_Alaska.csv"), encoding="utf-8-sig")):
        t, c, v = r["Contest_title"], r["candidate_name"], n(r["total_votes"]); m = re.match(r"0*(\d+)-", r["Precinct_name"]) or re.match(r"(?:District|HD) ?0*(\d+)\b", r["Precinct_name"]); hd = m and m.group(1)
        K = ("Write-ins", "") if "write" in c.lower() else (nice(c) if "/" in c else flip(c), party(r["Party_Code"])); q = re.match(r"(House|Senate) District (\w+)$", t)
        if q: R["lower" if q.group(1) == "House" else "upper"][q.group(2)][""][K] += v
        elif t in sw: sw[t][hd if hd in nest else ""][K] += v
        elif t in bm and c.upper() in ("YES", "NO"): bm[t].setdefault(hd if hd in nest else "", [0, 0])[c.upper() == "NO"] += v
    R["cd"][AL][""] = sum(sw["U.S. Representative"].values(), Counter()); out = finish(R)
    def pdf(name):
        try: p = cached(B + name + ".pdf")
        except RuntimeError as e: print("  !", e); return ""
        return subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True, check=True).stdout
    # hand recounts of first choices, then the ranked-choice rounds for every race without a first-choice majority
    for k, f in (("6", "ElectionSummaryReportRPT%20HD6%20Recount"),):
        L = {flip(m.group(1)): n(m.group(2)) for m in re.finditer(r"^(\w[^\n]*?, [^\n]*?)\s{3,}[A-Z/]+\s+([\d,]+)\s+[\d.]+%", pdf(f), re.M)}
        for x in out["lower"][k][0]["c"]: x[2] = L.get(x[0], x[2])
        out["lower"][k][0]["c"].sort(key=lambda x: -x[2])
    todo = {(lv, k): r[0] for lv in out for k, r in out[lv].items() if r[0]["c"][0][2] * 2 <= sum(x[2] for x in r[0]["c"])}
    for (lv, k), r in todo.items():
        base = {"lower": f"RCV-HD{k}", "upper": f"RCV-Sen{k}", "cd": "RCV-USRep"}[lv]; t = pdf({"29": "RCV-HD29%20Recount", "30": "HD30%20Recount"}.get(k, base) if lv == "lower" else base); w = re.findall(r"^(.+?) is elected", t, re.M); assert len(w) == 1, (lv, k, w)
        rounds = re.split(r"^Round \d+$", t, flags=re.M)[1:]; get_ = lambda x: [[flip(m.group(1)), n(m.group(2))] for m in re.finditer(r"^(\w[^\n]*?, [^\n]*?)\s{3,}([\d,]+)\s+[\d.]+%", x, re.M)]; first = dict(get_(rounds[0]))
        for x in r["c"]: x[2] = first.get(x[0], x[2])
        r["c"].sort(key=lambda x: -x[2]); win = flip(w[0]); r["w"] = next(i for i, x in enumerate(r["c"]) if x[0] == win); r["final"] = sorted([x for x in get_(rounds[-1]) if x[1]], key=lambda x: -x[1]); assert r["final"][0][0] == win, (r["final"], win)
    print("  Alaska ranked-choice races:", sorted((lv, k, r["c"][r["w"]][0]) for (lv, k), r in todo.items()), "led but lost:", [(lv, k) for (lv, k), r in todo.items() if r["w"]])
    note = "First choices only. Alaska counts votes by House district, not by borough."; con = []
    for t, i, nm in (("Governor / Lieutenant Governor", "gov26", "Governor"), ("U.S. Senator", "sen26", "U.S. Senate")):
        lo = {k: c for k, c in sw[t].items() if k}; up = defaultdict(Counter)
        for k, c in lo.items(): up[nest[k]].update(c)
        o = contest(i, nm, 2026, {"lower": lo, "upper": dict(up)}, note); full = sum(sw[t].values(), Counter()); C = [tuple(x) for x in o["cands"][:-1]]; o["total"] = [full[k] for k in C] + [sum(full.values()) - sum(full[k] for k in C)]; print("  Alaska", nm, o["cands"], o["total"]); con.append(o)
    for t, i, nm, ti in (("BM#2 24ESEG", "bm2", "Ballot Measure 2", "Ends open primaries and ranked-choice voting, and repeals some campaign finance rules"), ("BM#3 25USCV", "bm3", "Ballot Measure 3", "Says only U.S. citizens can vote")):
        lo = {k: v for k, v in bm[t].items() if k}; up = defaultdict(lambda: [0, 0])
        for k, v in lo.items(): up[nest[k]] = [a + b for a, b in zip(up[nest[k]], v)]
        o = measure(i, nm, ti, {"lower": lo, "upper": dict(up)}); o["total"] = [sum(v[j] for v in bm[t].values()) for j in (0, 1)]; con.append(o)
    return con, out, [["Alaska Division of Elections, official results, recounts and ranked-choice reports, November 2026", "https://www.elections.alaska.gov/election-results/e/?id=26genr"]]


def hawaii(cfg, geo):
    U = "https://elections.hawaii.gov/wp-content/results/2026%20General/"; R = newraces("lower", "upper", "cd"); prec = defaultdict(Counter); cdp = defaultdict(Counter); home = {k: max(d["co"].items(), key=lambda z: z[1])[0] for k, d in geo["cross"]["lower"].items()}
    L = list(csv.reader(io.StringIO(cached(U + "media.txt", "hi26.txt").read_bytes().decode("utf-8-sig")), delimiter="\t")); h = next(i for i, r in enumerate(L) if len(r) > 5 and r[6] == "Contest_id")
    for r in L[h + 1:]:
        if len(r) < 15: continue
        t = r[7].strip(); m = re.match(r"\((\w+)\)\s*(.*)", r[10].split("\n")[0]); v = n(r[13]) + n(r[14]); d = re.search(r"Dist (\w+)", t)
        if not m: continue
        K = (flip(m.group(2)), party(m.group(1)))
        if t.startswith("Governor"): prec[r[0]][K] += v
        elif t.startswith("U.S. Rep"): k = {"I": "1", "II": "2"}[d.group(1)]; R["cd"][k][""][K] += v; cdp[r[0]][k] += v
        elif t.startswith(("State Rep", "State Sen")): R["lower" if "Rep" in t else "upper"][d.group(1)]["Unexpired term" if "Vacancy" in t else ""][K] += v
    V = {i: defaultdict(Counter) for i in ("co", "lower", "cd")}
    for p, c in prec.items():
        k = str(int(p[:2])); V["lower"][k].update(c); V["co"][home[k]].update(c); t = sum(cdp[p].values())
        if t: V["cd"][cdp[p].most_common(1)[0][0]].update(c)
    con = [contest("gov26", "Governor", 2026, {i: dict(d) for i, d in V.items()}, "State precinct results added up to districts. Kalawao votes with Maui County.")]; print("  Hawaii governor", con[0]["cands"], con[0]["total"])
    return con, finish(R), [["Hawaii Office of Elections, November 2026 results by precinct", "https://elections.hawaii.gov/election-results/"]]


def wiki(page):
    p = CACHE / f"wiki_{page}.json"
    if not p.exists():
        r = S.get("https://en.wikipedia.org/w/api.php", params={"action": "parse", "page": page, "prop": "wikitext|revid", "format": "json", "formatversion": 2, "redirects": 1}, headers={"User-Agent": "az-district-map/1.0 (https://github.com/MochiMunching/az-district-map)"}, timeout=60); r.raise_for_status(); p.write_text(r.text); time.sleep(2)
    return json.loads(p.read_text())["parse"]["wikitext"]


def unwiki(s):
    s = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", s, flags=re.S); s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s); return re.sub(r"\s*\(incumbent\)|'''?|&nbsp;", "", s, flags=re.I).strip()


def nevada(cfg, geo):
    co = names(geo); R = newraces("lower", "upper", "cd")
    for page, lv, w in (("2026_Nevada_Assembly_election", "lower", "Assembly"), ("2026_Nevada_Senate_election", "upper", "Senate")):
        for m in re.finditer(rf"title=General election results - Nevada {w} District (\d+)(.*?)\n\|\}}", wiki(page), re.S):
            for row in m.group(2).split("\n|-")[1:]:
                c = [unwiki(re.sub(r"^\|\s*(?:(?:style|colspan)=\"[^\"]*\"\s*)*\|?", "", x)) for x in row.strip().split("\n") if x.startswith("|")]; c = [x for x in c if x]
                if len(c) >= 3 and re.fullmatch(r"[\d,]+", c[2]): R[lv][m.group(1)][""][c[1], party(c[0])] += n(c[2])
    t = wiki("2026_United_States_House_of_Representatives_elections_in_Nevada")
    for m in re.finditer(r"title=2026 Nevada's (\d)\w\w congressional district election(.*?)\{\{Election box end", t, re.S):
        for x in re.finditer(r"\{\{Election box (?:winning )?candidate[^|]*\|(.*?)\}\}", unwiki(m.group(2)) if 0 else re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", m.group(2)), re.S):
            f = dict(re.findall(r"(\w+)\s*=\s*([^|]*)", x.group(1))); R["cd"][m.group(1)][""][unwiki(f["candidate"]), party(f["party"])] += n(f["votes"])
    t = wiki("2026_Nevada_gubernatorial_election"); t = t[t.index("=== By county ==="):]; t = t[:t.index("\n|}")]; H = [(unwiki(a), party(b)) for a, b in re.findall(r'! colspan="2" style="[^"]*" ?\|([^\n]+)\n([^\n!]+)', t)]; H[-1] = ("None of these candidates", ""); V = {}; assert len(H) == 4, H
    for row in t.split("\n|-")[2:]:
        c = [unwiki(re.sub(r"^\|\s*(?:style=\"[^\"]*\"\s*\|)?", "", x)) for x in row.strip().split("\n") if x.startswith("|")]
        if len(c) >= 11: k = c[0]; V[co(k)] = Counter(dict(zip(H, [n(c[i]) for i in (1, 3, 5, 7)]))); assert sum(V[co(k)].values()) == n(c[11]), c
    con = [contest("gov26", "Governor", 2026, {"co": V}, "Nevada's results site doesn't allow automated downloads, so 2026 figures were compiled by Wikipedia editors from the Secretary of State's results. Legislative counts are from November 13. By county only.")]; print("  Nevada governor", con[0]["cands"], con[0]["total"])
    return con, finish(R), [["Wikipedia, 2026 Nevada elections, citing the Nevada Secretary of State", "https://en.wikipedia.org/wiki/2026_Nevada_elections"]]


STATES = {"mt": montana, "nm": newmexico, "co": colorado, "id": idaho, "ut": utah, "wy": wyoming, "ak": alaska, "hi": hawaii, "nv": nevada, "az": lambda cfg, geo: ([], {}, [])}


def build(st, cfg, geo):
    con, races, src = STATES[st](cfg, geo); p = president(st, cfg, geo); i = next((i for i, c in enumerate(con) if c.get("yes")), len(con)); con.insert(i, p)
    n_ = {l["id"]: l["n"] for l in cfg["levels"]}; print("  2026 races:", {lv: f"{len(races[lv])} of {n_[lv]}" for lv in races}, "contests:", [c["id"] for c in con])
    if st != "nm": src.append(["MIT Election Data and Science Lab, 2024 precinct results", "https://github.com/MEDSL/2024-elections-official"])
    return con, races, {}, src
