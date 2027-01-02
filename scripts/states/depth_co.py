"""Colorado: voter registration and turnout (Secretary of State), property taxes (Division of Property Taxation), committees and hearings (General Assembly).

Colorado's ten-digit precinct numbers hold the districts: congressional 1, Senate 2, House 2, county 2 and precinct 3 digits."""
import io, re, subprocess, time, unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta
from html import unescape
from urllib.parse import urljoin
import openpyxl
from util import CACHE, get, num

SOS = "https://www.sos.state.co.us/pubs/elections/"; LEG = "https://leg.colorado.gov"
ORDER = ["registered_voters", "registered_dem_pct", "registered_rep_pct", "registered_npp_pct", "turnout_2024_active_pct", "property_tax_mills", "property_tax_per_person"]
LV = {"Congressional Districts": "cd", "State Senate Districts": "upper", "State House Districts": "lower"}
book = lambda u: openpyxl.load_workbook(io.BytesIO(get(u).content), read_only=True, data_only=True)
fold = lambda s: re.sub(r"[^a-z ]", "", unicodedata.normalize("NFD", s.lower().replace("-", " ")).encode("ascii", "ignore").decode())


def part(name, f, *a):
    try: return f(*a)
    except Exception as e: print(f"  ! {name}: {type(e).__name__} {str(e)[:200]}", flush=True)


def voters():
    page = get(SOS + "VoterRegNumbers/VoterRegNumbers.html").text; L = re.findall(r'href="([^"]*?/(\d{4})/([A-Z][a-z]+)Statistics\d{4}\.xlsx)"', page) or re.findall(r'href="([^"]*?(\d{4})/([A-Z][a-z]+)Statistics\d{4}\.xlsx)"', page)
    u, _, _ = max(L, key=lambda x: (int(x[1]), datetime.strptime(x[2], "%B").month)); wb = book(urljoin(SOS + "VoterRegNumbers/VoterRegNumbers.html", u)); out = {"co": {}}; asof = None
    def parties(h, r):
        i = h.index("ACN"); j = h.index("Active Total"); c = dict(zip(h[i:j], r[i:j])); a = [num(c["DEM"]), num(c["REP"]), num(c["UAF"])]; t = num(r[j]); return [*a, t - sum(a)]
    for s, lv in [("Party & Status", "co"), *LV.items()]:
        R = [[c if c is not None else "" for c in r] for r in wb[s].iter_rows(values_only=True)]; hi = next(i for i, r in enumerate(R) if "ACN" in r); h = R[hi]; d = out.setdefault(lv, {}); asof = asof or re.search(r"(\d\d)/(\d\d)/(\d{4})", str(R[0][0]))
        for r in R[hi + 1:]:
            a, b = str(r[0]).strip(), str(r[1]).strip()
            if lv == "co" and a and not re.search(r"total|worksheet", a, re.I): d[a] = parties(h, r)
            elif lv == "co" and "total" in a.lower(): out["state"] = parties(h, r)
            elif lv != "co" and (m := re.match(r"[CSH]D\s*(\d+)$", a)) and b in out["co"]: q = m.group(1); d[q] = [x + y for x, y in zip(d.get(q, [0] * 4), parties(h, r))]   # county rows; the total rows are labeled unevenly
    for lv in LV.values(): assert abs(sum(map(sum, out[lv].values())) - sum(out["state"])) < 50, (lv, sum(map(sum, out[lv].values())), sum(out["state"]), sorted(out[lv]))
    return out, f"{asof.group(3)}-{asof.group(1)}-{asof.group(2)}"


def turnout():
    out = {lv: defaultdict(lambda: [0, 0]) for lv in ("co", "cd", "upper", "lower")}; tot = [0, 0]
    for r in book(SOS + "Results/2024/2024GeneralPrecinctVoterTurnout.xlsx").worksheets[0].iter_rows(min_row=2, max_col=7, values_only=True):
        if r[0] is None: break
        if not re.fullmatch(r"\d{10}", str(r[1])): continue
        p = str(r[1]); v = (num(r[5]), num(r[2]))
        for lv, k in (("co", r[0].strip()), ("cd", p[0]), ("upper", str(int(p[1:3]))), ("lower", str(int(p[3:5])))): out[lv][k][0] += v[0]; out[lv][k][1] += v[1]
        tot[0] += v[0]; tot[1] += v[1]
    return {**{lv: dict(d) for lv, d in out.items()}, "state": tot}


def taxes(names):
    page = get("https://dpt.colorado.gov/annual-reports").text; y, i = max((int(b), a) for a, b in re.findall(r'drive\.google\.com/file/d/([\w-]+)[^>]*>(?:<[^>]+>)*\s*Annual Report (\d{4})', page))
    p = CACHE / f"co-tax-{y}.pdf"; p.write_bytes(get(f"https://drive.google.com/uc?export=download&id={i}").content); assert p.read_bytes()[:4] == b"%PDF"
    pg = [x for x in subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True).stdout.split("\f") if "Assessed Valuation, Revenue And Average Levies by County" in x]; out = {}
    for l in "\n".join(pg).split("\n"):
        m = re.match(r"\s*([A-Z][A-Za-z ]+?)\*?\s+\$([\d,]+)\s+\$([\d,]+)\s+([\d.]+)\s+(?:([\d.]+)\s+)?([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$", l)
        if m: out[m.group(1)] = (num(m.group(3)), [float(x) if x else None for x in m.groups()[3:]])
    assert set(out) == set(names) | {"Total"}, set(out) ^ set(names); return y, out


def depth(base):
    D = {"catalog": [], "state": {}, "values": {lv: defaultdict(dict) for lv in ("co", "cd", "upper", "lower")}}; S = base["stats"]; pop = next(i for i, c in enumerate(S["catalog"]) if c["id"] == "population_latest"); V = part("voters", voters); T = part("turnout", turnout); P = part("property taxes", taxes, S["values"]["co"])
    def add(i, label, topic, unit, dec, per, src, vals, state): D["catalog"].append((i, label, topic, unit, dec, per, src)); D["state"][i] = state; [D["values"][lv][k].__setitem__(i, v) for lv, d in vals.items() for k, v in d.items()]
    if V:
        R, day = V; per = datetime.strptime(day, "%Y-%m-%d").strftime("%B %-d, %Y"); s = "Colorado Secretary of State, active voters"; L = {lv: d for lv, d in R.items() if lv != "state"}
        for lv, d in L.items(): assert set(d) == set(S["values"][lv]), (lv, set(d) ^ set(S["values"][lv]))
        add("registered_voters", "Registered voters", "Voting", "voters", 0, per, s, {lv: {k: sum(v) for k, v in d.items()} for lv, d in L.items()}, sum(R["state"]))
        for j, (a, b) in enumerate((("dem", "Registered Democratic"), ("rep", "Registered Republican"), ("npp", "Registered unaffiliated"))): add(f"registered_{a}_pct", b, "Voting", "percent of voters", 1, per, s, {lv: {k: 100 * v[j] / sum(v) for k, v in d.items()} for lv, d in L.items()}, 100 * R["state"][j] / sum(R["state"]))
        D["voters"] = R; D["voters_as_of"] = day
    if T:
        add("turnout_2024_active_pct", "Ballots cast in 2024, as a share of active voters", "Voting", "percent", 1, "November 2024", "Colorado Secretary of State", {lv: {k: 100 * a / b for k, (a, b) in d.items() if b} for lv, d in T.items() if lv != "state"}, 100 * T["state"][0] / T["state"][1]); D["turnout"] = T; D["turnout_of"] = "November 2024"
    if P:
        y, X = P; s = "Colorado Division of Property Taxation"; people = {k: v[pop] for k, v in S["values"]["co"].items()}
        add("property_tax_mills", "Average property tax rate, in mills", "Taxes", "mills", 1, str(y), s, {"co": {k: v[1][4] for k, v in X.items() if k != "Total"}}, X["Total"][1][4])
        add("property_tax_per_person", "Property tax collected per person", "Taxes", "dollars", 0, str(y), s, {"co": {k: v[0] / people[k] for k, v in X.items() if k != "Total"}}, X["Total"][0] / S["state"]["population_latest"])
        D["taxes"] = {k or "state": [[a, b] for a, b in zip(("Schools", "County", "Cities and towns", "Special districts", "Total"), (v[1][2], v[1][0], v[1][1], v[1][3], v[1][4])) if b is not None] for k, v in X.items()}; D["taxes"]["state"] = D["taxes"].pop("Total")
        D["taxes_about"] = {"year": y, "source": s, "url": "https://dpt.colorado.gov/annual-reports", "note": "A mill is $1 of tax for every $1,000 of assessed value, which is a small share of what a home is worth. Each line is an average over the places that charge it, so the lines don't add up to the total."}
    return D


def hearings(base):
    txt = lambda h: re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", h))).strip(); page = lambda u: get(urljoin(LEG, u)).text; seat = {}
    for lv, t in (("lower", "Representative"), ("upper", "Senator")):
        for k, M in base["members"]["districts"][lv].items():
            for m in M: f = fold(m["name"]).split(); seat[t, f[-1], f[0][0]] = [lv, k]; seat.setdefault((t, f[-1]), []).append([lv, k])
    def find(title, name):
        f = [w for w in fold(name).split() if w not in ("jr", "sr", "ii", "iii")]; a = seat.get((title, f[-1], f[0][0])); b = seat.get((title, f[-1]), []); return a or (b[0] if len(b) == 1 else None)
    L = sorted(set(re.findall(r'href="(/committees/\d{4}[A-Za-z]/(?:house|senate|year-round|interim)/\w+)"', page("/committees")))); year = max(int(x.split("/")[2][:4]) for x in L); C = defaultdict(lambda: defaultdict(list)); who = {}; miss = set()
    for u in L:
        if int(u.split("/")[2][:4]) != year: continue
        try: h = page(u)
        except RuntimeError as e: print("  !", u, e); continue
        kind = u.split("/")[3]; n = txt(re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S).group(1)); n = f"{kind.title()} {n}" if kind in ("house", "senate") and not n.startswith(kind.title()) else n; W = who[u.split("/")[-1].lower(), kind] = who[fold(n)] = []
        for m in re.finditer(r'class="cm-link" aria-label="View profile of (Representative|Senator) ([^",]+?)(?:, ([^"]+))?"', h):
            s = find(m.group(1), unescape(m.group(2)))
            if not s: miss.add(unescape(m.group(2))); continue
            C[s[0]][s[1]].append([n, m.group(3) or "", urljoin(LEG, u)]); W.append(s)
        time.sleep(.3)
    print("  committee members no longer in office, or not matched:", sorted(miss))
    out = []; today = date.today(); h = page("/session-schedule")
    for day, body in re.findall(r'<h3 class="text-center">\s*(\w{3} \w{3}\s+\d+, \d{4})\s*</h3>(.*?)(?=<h3 class="text-center">|</main>)', h, re.S):
        d = datetime.strptime(re.sub(r"\s+", " ", day), "%a %b %d, %Y").date()
        if not today - timedelta(days=1) <= d <= today + timedelta(days=60): continue
        for row in re.findall(r"<tr>(.*?)</tr>", body, re.S):
            g = {a: b for a, b in re.findall(r'data-label="(\w+)">(.*?)</td>', row, re.S)}
            if "Activity" not in g: continue
            lk = re.search(r'href="(/committees/[^"]+)"', g["Activity"]); ag = re.search(r'href="(/agenda/committee/\d+)"', g.get("Agenda", "")); au = re.search(r'href="(https://[^"]+)"', g.get("Audio", "")); x = {"d": d.isoformat(), "t": txt(g.get("Time", "")), "c": txt(re.sub(r"<!--.*?-->", "", g["Activity"], flags=re.S)), "room": txt(g.get("Location", "")), "url": urljoin(LEG, (ag or lk).group(1)) if ag or lk else LEG + "/session-schedule", "listen": au.group(1) if au else "", "items": [], "who": []}
            if lk:
                p = lk.group(1).split("/"); x["who"] = [w for q in dict.fromkeys(re.findall(r'href="(/committees/[^"]+)"', g["Activity"])) for w in who.get((q.split("/")[-1].lower(), q.split("/")[3].lower()), [])]
                x["who"] += [w for q in x["c"].split(";") for w in who.get(fold(q.strip()), []) if w not in x["who"]]   # joint hearings link to one committee and name both
                if p[3] in ("house", "senate") and not re.search(r"\b(House|Senate)\b", x["c"]): x["c"] = f"{p[3].title()} {x['c']}"
            if ag and len(out) < 60:
                try: a = page(ag.group(1)); a = a[a.find("Scheduled Items"):].split("<footer")[0]; T = [(txt(i), txt(j)) for i, j in re.findall(r'<th scope="row">(.*?)</th>\s*<td>(.*?)</td>', a, re.S)]; T = [(j if i in ("Hearing Item", "") else f"{i}: {j}")[:220] for i, j in T if j]; x["items"] = list(dict.fromkeys(T))[:8]; x["more"] = max(0, len(set(T)) - 8); time.sleep(.3)
                except RuntimeError as e: print("  !", ag.group(1), e)
            out.append(x)
    return {"list": out, "committees": {lv: dict(d) for lv, d in C.items()}, "session": str(year), "about": {"name": "Colorado General Assembly", "url": LEG + "/session-schedule"}}
