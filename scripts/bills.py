"""Bills and floor votes for every Arizona legislator, 57th Legislature (2025-26). Writes data/bills.json.

Runs on GitHub Actions (bills.yml), because the Claude workspace can't reach the Open States API.

Sources
  - Open States API v3 (https://v3.openstates.org): every bill in the 57th Legislature's sessions, with its
    sponsors, actions and roll-call votes. Needs a free API key in the OPENSTATES_API_KEY secret.
  - openstates/people on GitHub: each legislator's Open States ID, the names used for them in vote records,
    and their azleg.gov member IDs, which is how the map ties a record to the legislators it already lists.

Output (data/bills.json), kept compact because the page loads it when the "Bills & votes" tab opens:
  sessions  [[identifier, name, start, end], ...]
  people    [{id, n, p, ch, d, az: [azleg ids], alt: [other names]}]          (index = person number)
  bills     [[identifier, session#, title, status, url, [primary sponsors], [cosponsors], last action date, last action]]
            status: 0 introduced, 1 passed one chamber, 2 passed both chambers, 3 became law, 4 vetoed
  votes     [[bill#, date, "H"|"S", motion, passed 0/1, yes, no, other, roll, key 0/1]]
            roll: one letter per person on that chamber's roster (rosters.H / rosters.S):
            Y yes, N no, A absent, E excused, V not voting / other, . not in this vote
  rosters   {H: [person#...], S: [person#...]}
  stats     {person#: {...}}  bill and voting summaries (see member_stats)

A failure (no key, API down, rate limit) leaves the last good file in place.
"""
import json, os, re, sys, time, subprocess, tempfile
from collections import defaultdict, Counter
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "bills.json"
API = "https://v3.openstates.org"
JUR = "ocd-jurisdiction/country:us/state:az/government"
LEGISLATURE = os.environ.get("LEGISLATURE", "57th")          # which legislature's sessions to read
KEY = os.environ.get("OPENSTATES_API_KEY", "").strip()
GAP = float(os.environ.get("OPENSTATES_GAP", "1.1"))          # seconds between requests (free keys are rate limited)
FIXTURE = os.environ.get("BILLS_FIXTURE")                      # test mode: read API pages from a folder instead

S = requests.Session(); S.headers["X-API-KEY"] = KEY; S.headers["User-Agent"] = "az-district-map (github.com/MochiMunching/az-district-map)"
last = [0.0]; calls = [0]

def get(path, params):
    """One API call, spaced out and retried on rate limits and server errors."""
    if FIXTURE:
        name = path.strip("/").replace("/", "_") + "_" + "_".join(f"{k}-{v}" for k, v in params if k in ("session", "page")) + ".json"
        return json.loads((Path(FIXTURE) / name).read_text())
    for attempt in range(8):
        wait = GAP - (time.time() - last[0])
        if wait > 0: time.sleep(wait)
        last[0] = time.time(); calls[0] += 1
        try: r = S.get(API + path, params=params, timeout=60)
        except requests.RequestException as e:
            print("  network error:", e); time.sleep(5 * (attempt + 1)); continue
        if r.status_code == 429:
            ra = r.headers.get("Retry-After"); w = int(ra) if ra and ra.isdigit() else 30 * (attempt + 1)
            print(f"  rate limited; waiting {w}s ({r.text[:120]})"); time.sleep(min(w, 600)); continue
        if r.status_code >= 500: print("  server error", r.status_code); time.sleep(10 * (attempt + 1)); continue
        if r.status_code in (401, 403): sys.exit(f"Open States refused the API key ({r.status_code}): {r.text[:200]}")
        r.raise_for_status(); return r.json()
    raise RuntimeError(f"gave up on {path} {params}")

# ---------- legislators: Open States IDs, names and azleg.gov IDs ----------
def people_repo():
    """Arizona legislators (current and retired) from the openstates/people repository."""
    import yaml
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", "https://github.com/openstates/people.git", str(tmp / "p")], check=True)
    subprocess.run(["git", "-C", str(tmp / "p"), "sparse-checkout", "set", "data/az/legislature", "data/az/retired"], check=True)
    out = {}
    for f in list((tmp / "p/data/az/legislature").glob("*.yml")) + list((tmp / "p/data/az/retired").glob("*.yml")):
        y = yaml.safe_load(f.read_text())
        roles = [{"type": r["type"], "district": str(r.get("district", "")), "start_date": str(r.get("start_date") or ""), "end_date": str(r.get("end_date") or "")}
                 for r in y.get("roles", []) if r.get("type") in ("upper", "lower")]
        if not roles: continue
        az = sorted({m for l in y.get("links", []) + y.get("sources", []) for m in re.findall(r"legislator=(\d+)", l.get("url", ""))})
        party = (y.get("party") or [{}])[-1].get("name", "")
        out[y["id"]] = {"id": y["id"], "n": y["name"], "fam": y.get("family_name") or y["name"].split()[-1],
                        "alt": sorted({o["name"] for o in y.get("other_names", [])}), "az": az,
                        "p": "D" if party.startswith("Dem") else "R" if party.startswith("Rep") else party[:1] or "?",
                        "roles": roles}
    print(f"openstates/people: {len(out)} Arizona legislators")
    return out

def norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", re.sub(r"[.,-]", " ", s)).split()

# ---------- bills ----------
def sessions():
    j = get(f"/jurisdictions/{JUR}", [("include", "legislative_sessions")])
    ss = [s for s in j.get("legislative_sessions", []) if s["identifier"].startswith(LEGISLATURE) or LEGISLATURE in s.get("name", "")]
    ss.sort(key=lambda s: (s.get("start_date") or "", s["identifier"]))
    print("sessions:", [s["identifier"] for s in ss])
    return ss

def all_bills(sess):
    out, page = [], 1
    while True:
        params = [("jurisdiction", JUR), ("session", sess), ("per_page", 20), ("page", page),
                  ("include", "sponsorships"), ("include", "actions"), ("include", "votes")]
        j = get("/bills", params)
        out += j["results"]; mp = j["pagination"]["max_page"]
        if page == 1 or page % 20 == 0 or page == mp: print(f"  {sess}: page {page}/{mp}, {len(out)} bills")
        if page >= mp: return out
        page += 1

def status(b):
    """0 introduced, 1 passed one chamber, 2 passed both, 3 became law, 4 vetoed."""
    acts = [((a.get("organization") or {}).get("classification"), set(a.get("classification") or []), a.get("description", "")) for a in b.get("actions", [])]
    if any("executive-veto" in c or re.search(r"\bvetoed\b", d, re.I) for _, c, d in acts):
        # a veto the legislature overrode still became law
        if not any("veto-override-passage" in c for _, c, _ in acts): return 4
    if any(c & {"executive-signature", "became-law"} or re.search(r"\bchapter(ed)? \d|signed by governor", d, re.I) for _, c, d in acts): return 3
    passed = {o for o, c, _ in acts if "passage" in c and o in ("upper", "lower")}
    return 2 if len(passed) == 2 else 1 if passed else 0

OPT = {"yes": "Y", "no": "N", "absent": "A", "excused": "E", "not voting": "V", "other": "V", "abstain": "V", "paired": "V"}

def main():
    if not KEY and not FIXTURE: sys.exit("OPENSTATES_API_KEY isn't set; add it as a repository secret (free key: https://open.pluralpolicy.com/accounts/profile/).")
    import yaml  # noqa: F401  (fail early if the workflow forgot to install it)
    repo = people_repo() if not FIXTURE else json.loads((Path(FIXTURE) / "people.json").read_text())
    ss = sessions()
    if not ss: sys.exit(f"no {LEGISLATURE} sessions listed by Open States")

    people, pidx = [], {}                     # person number <- Open States id
    def person(pid, name, ch, party=None):
        if pid in pidx: return pidx[pid]
        r = repo.get(pid, {})
        pidx[pid] = len(people)
        people.append({"id": pid, "n": r.get("n") or name, "p": r.get("p") or (party or "?")[:1], "ch": ch, "d": None,
                       "az": r.get("az", []), "alt": r.get("alt", [])})
        return pidx[pid]
    # vote records sometimes carry only a surname ("Hernandez A"); resolve those within the chamber
    by_name = defaultdict(set)
    for pid, r in repo.items():
        for nm in [r["n"], r["fam"], *r["alt"]]: by_name[" ".join(norm(nm))].add(pid)
    def serving(pid, ch, date):
        t = "lower" if ch == "H" else "upper"
        return any(r["type"] == t and r["start_date"][:10] <= (date or "9999") and (not r["end_date"] or r["end_date"][:10] >= (date or "0000"))
                   for r in repo[pid]["roles"])
    def resolve(v, ch, date=None):
        if v.get("voter") and v["voter"].get("id"): return v["voter"]["id"]
        nm = " ".join(norm(v.get("voter_name")))
        ids = by_name.get(nm, set())
        if len(ids) > 1:   # same surname in both chambers or across terms: keep whoever served in this chamber on that date
            ids = {i for i in ids if serving(i, ch, date)} or ids
        if not ids and len(nm.split()) > 1:   # "Hernandez A" / "A. Hernandez": surname plus an initial
            w = nm.split(); fam, ini = (w[0], w[1][0]) if len(w[1]) == 1 else (w[-1], w[0][0])
            ids = {i for i in by_name.get(fam, set()) if repo[i]["n"].lower().startswith(ini) and serving(i, ch, date)}
        return next(iter(ids)) if len(ids) == 1 else None

    bills, votes, unresolved = [], [], Counter()
    rolls = []                                 # (bill#, date, ch, motion, passed, counts, {person#: letter}, is_passage)
    for si, s in enumerate(ss):
        for b in all_bills(s["identifier"]):
            spon = b.get("sponsorships", [])
            def pnum(x):
                pr = x.get("person") or {}
                if pr.get("id"): return person(pr["id"], pr.get("name") or x.get("name"), None, pr.get("party"))
                pid = resolve({"voter_name": x.get("name")}, "H" if b["identifier"].startswith("H") else "S", (b.get("first_action_date") or "")[:10] or None)
                return person(pid, x.get("name"), None) if pid else None
            prim = [n for n in (pnum(x) for x in spon if x.get("primary") and x.get("entity_type") == "person") if n is not None]
            co = [n for n in (pnum(x) for x in spon if not x.get("primary") and x.get("entity_type") == "person") if n is not None]
            bi = len(bills)
            bills.append([b["identifier"], si, (b.get("title") or "").strip()[:220], status(b), b.get("openstates_url"),
                          prim, [c for c in co if c not in prim], b.get("latest_action_date", "")[:10], (b.get("latest_action_description") or "")[:120]])
            for v in b.get("votes", []):
                org = (v.get("organization") or {}).get("classification")
                if org not in ("upper", "lower"): continue           # floor votes only (committee votes have the committee as organization)
                ch = "H" if org == "lower" else "S"
                roll = {}
                for x in v.get("votes", []):
                    pid = resolve(x, ch, (v.get("start_date") or "")[:10])
                    if not pid: unresolved[x.get("voter_name")] += 1; continue
                    n = person(pid, (x.get("voter") or {}).get("name") or x.get("voter_name"), ch)
                    people[n]["ch"] = people[n]["ch"] or ch
                    roll[n] = OPT.get((x.get("option") or "").lower(), "V")
                cnt = {c["option"]: c["value"] for c in v.get("counts", [])}
                y, nn = cnt.get("yes", sum(1 for l in roll.values() if l == "Y")), cnt.get("no", sum(1 for l in roll.values() if l == "N"))
                other = sum(val for k, val in cnt.items() if k not in ("yes", "no")) if cnt else sum(1 for l in roll.values() if l not in "YN")
                res = (v.get("result") or "").lower()
                rolls.append([bi, (v.get("start_date") or "")[:10], ch, (v.get("motion_text") or "").strip()[:80],
                              1 if res.startswith("pass") or res == "adopted" else 0, y, nn, other, roll,
                              "passage" in (v.get("motion_classification") or []) or bool(re.search(r"third read|final read|final passage", v.get("motion_text") or "", re.I))])

    # chamber rosters: everyone who cast a floor vote in that chamber, ordered by name
    seat = defaultdict(Counter)
    for r in rolls:
        for n in r[8]: seat[n][r[2]] += 1
    for n, c in seat.items(): people[n]["ch"] = c.most_common(1)[0][0]
    rosters = {ch: sorted([n for n in seat if people[n]["ch"] == ch or seat[n][ch]], key=lambda n: people[n]["n"].split()[-1] + people[n]["n"]) for ch in "HS"}
    pos = {ch: {n: i for i, n in enumerate(rosters[ch])} for ch in "HS"}
    # district: the newest legislative role in openstates/people
    for p in people:
        roles = sorted(repo.get(p["id"], {}).get("roles", []), key=lambda r: r.get("start_date", ""))
        if roles: p["d"] = int(roles[-1]["district"]) if str(roles[-1].get("district", "")).isdigit() else roles[-1].get("district")

    # key votes: the closest passage votes in each chamber and session (one per bill, its last such vote)
    latest = {}
    for i, r in enumerate(rolls):
        if r[9]: latest[(r[0], r[2])] = i
    KEYN = int(os.environ.get("KEY_VOTES", "25"))
    key = set()
    for si in range(len(ss)):
        for ch in "HS":
            cand = [i for (bi, c), i in latest.items() if c == ch and bills[bi][1] == si and rolls[i][5] + rolls[i][6] > 0]
            cand.sort(key=lambda i: (abs(rolls[i][5] - rolls[i][6]) / (rolls[i][5] + rolls[i][6]), -(rolls[i][5] + rolls[i][6])))
            key |= set(cand[:KEYN])
    for i, r in enumerate(rolls):
        roster = rosters[r[2]]; s = ["."] * len(roster)
        for n, l in r[8].items():
            if n in pos[r[2]]: s[pos[r[2]][n]] = l
        votes.append([r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], "".join(s), 1 if i in key else 0])
    votes.sort(key=lambda v: (v[1], v[0]))

    stats = member_stats(people, bills, votes, rosters)
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "legislature": LEGISLATURE,
           "source": "Open States (Plural Policy) API v3; legislator IDs from github.com/openstates/people",
           "sessions": [[s["identifier"], s.get("name"), s.get("start_date"), s.get("end_date")] for s in ss],
           "people": [{k: p[k] for k in ("id", "n", "p", "ch", "d", "az")} for p in people],
           "bills": bills, "votes": votes, "rosters": rosters, "stats": stats}
    if not FIXTURE and len(bills) < 200: sys.exit(f"only {len(bills)} bills came back; keeping the last good file")
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(f"{len(bills)} bills, {len(votes)} floor votes, {len(people)} people, {calls[0]} API calls; {OUT.stat().st_size // 1024} KB")
    if unresolved: print("unmatched voter names:", unresolved.most_common(15))

def member_stats(people, bills, votes, rosters):
    """Per legislator: bills they led and how those fared; floor votes cast, missed, and loyalty to party."""
    st = {}
    for n, p in enumerate(people):
        mine = [b for b in bills if n in b[5]]
        st[n] = {"primary": len(mine), "cosponsored": sum(1 for b in bills if n in b[6]),
                 "law": sum(1 for b in mine if b[3] == 3), "vetoed": sum(1 for b in mine if b[3] == 4),
                 "passed_both": sum(1 for b in mine if b[3] >= 2), "passed_one": sum(1 for b in mine if b[3] == 1),
                 "votes": 0, "cast": 0, "missed": 0, "yes": 0, "no": 0, "party_line_votes": 0, "with_party": 0, "crossed": 0, "with_party_all": 0}
    for v in votes:
        roster, roll = rosters[v[2]], v[8]
        # each party's majority position on this vote
        tally = {"D": Counter(), "R": Counter()}
        for i, l in enumerate(roll):
            pp = people[roster[i]]["p"]
            if l in "YN" and pp in tally: tally[pp][l] += 1
        maj = {pp: (c.most_common(1)[0][0] if c and (len(c) == 1 or c["Y"] != c["N"]) else None) for pp, c in tally.items()}
        split = maj["D"] and maj["R"] and maj["D"] != maj["R"]
        for i, l in enumerate(roll):
            if l == ".": continue
            n = roster[i]; s = st[n]; s["votes"] += 1
            if l in "YN":
                s["cast"] += 1; s["yes" if l == "Y" else "no"] += 1
                m = maj.get(people[n]["p"])
                if m: s["with_party_all"] += (l == m)
                if split and m:
                    s["party_line_votes"] += 1
                    if l == m: s["with_party"] += 1
                    else: s["crossed"] += 1
            else: s["missed"] += 1
    return {str(n): s for n, s in st.items() if s["primary"] or s["votes"] or s["cosponsored"]}

if __name__ == "__main__":
    main()
