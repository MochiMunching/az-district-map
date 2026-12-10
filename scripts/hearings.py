"""Capitol hearings for each legislative district, from azleg.gov. Writes data/hearings.json.

Runs on GitHub's servers twice a day (.github/workflows/hearings.yml); it can't run from the
Claude workspace, which can't reach azleg.gov.

How it works
1. Reads the agenda lists on azleg.gov: standing committees (during session) and interim /
   study committees (all year). Each row has a date, committee, time, room and an agenda PDF.
2. For hearings from 14 days ago to 45 days ahead, opens the agenda PDF and reads:
   - the chamber (Senate, House or joint),
   - the committee members listed at the top ("SENATORS: ..." / "REPRESENTATIVES: ..."),
   - the livestream link and the bills on the agenda.
3. Matches the listed members to legislators by last name, so each hearing is tied to the
   districts of the legislators who sit on that committee. From Jan 11, 2027 it matches against
   the members-elect (58th Legislature) instead of the 57th Legislature.
   If an agenda can't be read, it falls back to the committee assignments in data/ld.json.

Run:  pip install requests beautifulsoup4 pypdf && python scripts/hearings.py
"""
import io, json, re, sys, time, unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SOURCES = {"standing": "https://www.azleg.gov/standing-committees/",
           "interim": "https://www.azleg.gov/interim-committee-agendas/"}
NEW_LEGISLATURE = date(2027, 1, 11)      # 58th Legislature convenes; members-elect take their seats
PAST_DAYS, AHEAD_DAYS = 14, 45
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"}
AZ = timezone(timedelta(hours=-7))       # Arizona doesn't observe daylight saving time

S = requests.Session(); S.headers.update(HEADERS)


def get(url, tries=3):
    for i in range(tries):
        try:
            r = S.get(url, timeout=60)
            if r.status_code == 200 and b"sucuri" not in r.content[:3000].lower():
                return r
            print(f"  ! {url}: HTTP {r.status_code}" + (" (Sucuri firewall page)" if b"sucuri" in r.content[:3000].lower() else ""))
        except requests.RequestException as e:
            print(f"  ! {url}: {e}")
        time.sleep(5 * (i + 1))
    return None


def fold(s):
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def norm_committee(s):
    s = fold(s).lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# ---------- agenda lists ----------
DATE_RE = re.compile(r"(\d{1,2})\s*-\s*(\d{1,2})\s*-\s*(\d{4})")

def parse_list(html, kind):
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 7:
            continue
        m = DATE_RE.search(tds[0].get_text(" ", strip=True))
        if not m:
            continue
        mo, dy, yr = map(int, m.groups())
        com = tds[1].get_text(" ", strip=True)
        a = tds[1].find("a", href=True)
        cid = re.search(r"committeeId=(\d+)", a["href"]).group(1) if a and "committeeId=" in a["href"] else None
        t = tds[4].get_text(" ", strip=True)
        doc = tds[6].find("a", href=True)
        url = requests.compat.urljoin(SOURCES[kind], doc["href"]) if doc else None
        rows.append({"date": date(yr, mo, dy).isoformat(), "committee": com, "committee_id": cid, "kind": kind,
                     "time": t, "room": tds[5].get_text(" ", strip=True),
                     "revised": bool(tds[2].find("img")) or "revised" in tds[2].get_text(" ", strip=True).lower(),
                     "cancelled": bool(tds[3].find("img")) or "cancel" in (tds[3].get_text(" ", strip=True) + " " + t).lower(),
                     "agenda_url": url})
    return rows


# ---------- agenda PDFs ----------
def pdf_text(url):
    r = get(url)
    if not r or not r.content.startswith(b"%PDF"):
        return None
    from pypdf import PdfReader
    try:
        rd = PdfReader(io.BytesIO(r.content))
        return "\n".join((p.extract_text() or "") for p in rd.pages[:6])
    except Exception as e:                                   # a damaged PDF shouldn't stop the run
        print(f"  ! couldn't read {url}: {e}")
        return None


BLOCK_END = re.compile(r"\n\s*(?:1\s*\.|Call to Order|Roll Call|Approval of Minutes|\*\s*Meeting with)", re.I)

def member_blocks(text):
    """{'S': 'Epstein Ortiz Carroll, Vice-Chairman ...', 'H': '...'} from the agenda header."""
    out = {}
    for ch, label in (("S", r"SENATORS?"), ("H", r"REPRESENTATIVES?")):
        m = re.search(label + r"\s*:", text)
        if not m:
            continue
        rest = text[m.end():m.end() + 900]
        other = re.search(r"REPRESENTATIVES?\s*:|SENATORS?\s*:", rest)
        end = min([x for x in (other.start() if other else None, (BLOCK_END.search(rest).start() if BLOCK_END.search(rest) else None)) if x is not None] or [len(rest)])
        out[ch] = rest[:end]
    return out


def chamber_of(text, url, committee, room=""):
    t = (text or "")[:1500].upper()
    if "JOINT" in committee.upper() or "/JLBC/" in (url or "").upper():
        return "J"
    if "STATE SENATE" in t or "/SENATE/" in (url or "").upper():
        return "S"
    if "HOUSE OF REPRESENTATIVES" in t or "/HOUSE/" in (url or "").upper():
        return "H"
    r = (room or "").upper()                     # room as a last hint: SHR = Senate, HHR = House
    return "S" if r.startswith("SHR") or "SENATE" in r else "H" if r.startswith("HHR") or "HOUSE" in r else None


VIDEO_RE = re.compile(r"https?://(?:www\.)?azleg\.gov/videoplayer/\?[^\s)\"<>]+")
BILL_RE = re.compile(r"\b([HS](?:B|CR|JR|CM|M|R))\s?(\d{4})\b")


# ---------- legislators ----------
def roster(on):
    """Legislators serving on a given date: 57th Legislature before Jan 11 2027, members-elect after."""
    ld = json.loads((DATA / "ld.json").read_text(encoding="utf-8"))
    key = "elect" if on >= NEW_LEGISLATURE else "members"
    people = []
    for f in ld["features"]:
        info = json.loads(f["properties"]["info"])
        for m in info.get(key) or []:
            clean = fold(re.sub(r'["\u201c\u201d][^"\u201c\u201d]*["\u201c\u201d]', " ", m["name"])).replace(".", " ")
            parts = clean.split()
            # committees are only known for the current members
            cur = next((c for c in info["members"] if c["name"] == m["name"]), None)
            people.append({"name": m["name"], "chamber": m["chamber"], "district": f["properties"]["district"],
                           "last": parts[-1], "initial": parts[0][0],
                           "committees": {norm_committee(c) for c in (cur or {}).get("committees", [])}})
    dup = {}
    for p in people:
        dup[(p["chamber"], p["last"].lower())] = dup.get((p["chamber"], p["last"].lower()), 0) + 1
    for p in people:
        p["shared_last"] = dup[(p["chamber"], p["last"].lower())] > 1
    return people


def match_members(blocks, people):
    found = []
    for ch, block in blocks.items():
        b = fold(block)
        for p in (x for x in people if x["chamber"] == ch):
            pat = re.escape(p["last"]) + (r"\s+" + p["initial"] + r"\b" if p["shared_last"] else r"\b(?!\s+[A-Z]\b)")
            m = re.search(r"(?<![A-Za-z])" + pat, b)
            if not m:
                continue
            after = b[m.end():m.end() + 25]
            role = "Vice Chair" if re.match(r"\s*,\s*Vice", after) else "Chair" if re.match(r"\s*,\s*Chair", after) else None
            found.append({"name": p["name"], "chamber": ch, "district": p["district"], "role": role})
    return found


def match_by_assignment(committee, chamber, people):
    c = norm_committee(committee)
    return [{"name": p["name"], "chamber": p["chamber"], "district": p["district"], "role": None}
            for p in people if c in p["committees"] and (chamber in (None, "J") or p["chamber"] == chamber)]


# ---------- main ----------
def main():
    now = datetime.now(AZ)
    today = now.date()
    lo, hi = today - timedelta(days=PAST_DAYS), today + timedelta(days=AHEAD_DAYS)
    rows, errors = [], []
    for kind, url in SOURCES.items():
        r = get(url)
        if not r:
            errors.append(f"Couldn't read {url}")
            continue
        got = parse_list(r.text, kind)
        print(f"{kind}: {len(got)} agendas listed")
        rows += [x for x in got if lo.isoformat() <= x["date"] <= hi.isoformat()]

    old = {}
    p = DATA / "hearings.json"
    if p.exists():
        prev = json.loads(p.read_text(encoding="utf-8"))
        old = {h["agenda_url"]: h for h in prev.get("hearings", [])}
        if errors and not rows:                      # azleg.gov unreachable: keep the last good list
            prev["checked"], prev["errors"] = now.isoformat(timespec="minutes"), errors
            p.write_text(json.dumps(prev, ensure_ascii=False, indent=1), encoding="utf-8")
            print("No agendas could be read; kept the previous list.")
            return

    hearings, seen = [], set()
    for x in sorted(rows, key=lambda r: (r["date"], r["committee"])):
        if x["agenda_url"] in seen:
            continue
        seen.add(x["agenda_url"])
        people = roster(date.fromisoformat(x["date"]))
        prev = old.get(x["agenda_url"])
        past = x["date"] < today.isoformat()
        if past and prev and not x["revised"]:       # past agendas don't change: reuse what was read before
            text = None
            h = {**prev, **{k: x[k] for k in ("time", "room", "cancelled", "revised")}}
        else:
            text = pdf_text(x["agenda_url"]) if x["agenda_url"] else None
            ch = chamber_of(text, x["agenda_url"], x["committee"], x["room"])
            blocks = member_blocks(text) if text else {}
            members = match_members(blocks, people) if blocks else []
            how = "agenda"
            if not members:
                members, how = match_by_assignment(x["committee"], ch, people), "assignments"
            h = {**x, "chamber": ch, "members": members, "matched_by": how if members else None,
                 "livestream": (VIDEO_RE.search(text).group(0) if text and VIDEO_RE.search(text) else None),
                 "bills": sorted({a + b for a, b in BILL_RE.findall(text)}) if text else []}
            time.sleep(0.6)
        h["districts"] = sorted({m["district"] for m in h["members"]})
        hearings.append(h)
        print(f"  {h['date']} {h['committee'][:45]:45s} {h['chamber'] or '?'} districts={h['districts']}")

    by_ld = {}
    for i, h in enumerate(hearings):
        for d in h["districts"]:
            by_ld.setdefault(str(d), []).append(i)
    out = {"source": "azleg.gov committee agendas (standing and interim)", "sources": SOURCES,
           "updated": now.isoformat(timespec="minutes"), "checked": now.isoformat(timespec="minutes"),
           "window": {"from": lo.isoformat(), "to": hi.isoformat()},
           "note": "Hearings are tied to a district when one of its legislators is listed as a member on the agenda. "
                   "The 58th Legislature convenes January 11, 2027; agendas are usually posted a few days before each hearing.",
           "errors": errors, "hearings": hearings, "by_ld": by_ld}
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(hearings)} hearings written; {sum(1 for h in hearings if h['districts'])} tied to districts.")
    if errors and not hearings:
        sys.exit(1)


if __name__ == "__main__":
    main()
