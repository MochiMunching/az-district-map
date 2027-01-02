"""What differs between the states covered by the multi-state map (states/). Arizona has its own app at the site root."""
STATES = {
    "ca": {
        "name": "California", "fips": "06", "tz": "America/Los_Angeles",
        "levels": [
            {"id": "lower", "name": "Assembly District", "plural": "Assembly districts", "short": "AD", "n": 80, "tiger": "sldl", "chamber": "Assembly", "title": "Assembly member"},
            {"id": "upper", "name": "Senate District", "plural": "Senate districts", "short": "SD", "n": 40, "tiger": "sldu", "chamber": "Senate", "title": "State senator"},
            {"id": "cd", "name": "Congressional District", "plural": "Congressional districts", "short": "CD", "n": 52, "tiger": "cd120", "chamber": "U.S. House", "title": "U.S. representative"},
            {"id": "co", "name": "County", "plural": "Counties", "short": "", "n": 58}],
        "seated": True,   # legislators elected in November 2026 are already in office
        "cd_redrawn": True,   # Census figures aren't published yet for the new congressional lines, so they are added up from census tracts
        "notes": ["Congressional districts are the lines voters approved with Proposition 50, first used in the November 2026 election. Members elected on them take office January 3, 2027."],
    },
    "or": {
        "name": "Oregon", "fips": "41", "tz": "America/Los_Angeles",
        "levels": [
            {"id": "lower", "name": "House District", "plural": "House districts", "short": "HD", "n": 60, "tiger": "sldl", "chamber": "House", "title": "State representative"},
            {"id": "upper", "name": "Senate District", "plural": "Senate districts", "short": "SD", "n": 30, "tiger": "sldu", "chamber": "Senate", "title": "State senator"},
            {"id": "cd", "name": "Congressional District", "plural": "Congressional districts", "short": "CD", "n": 6, "tiger": "cd120", "chamber": "U.S. House", "title": "U.S. representative"},
            {"id": "co", "name": "County", "plural": "Counties", "short": "", "n": 36}],
        "notes": ["Each Senate district is made of two House districts.", "Legislators elected in November 2026 take office in January 2027."],
    },
    "wa": {
        "name": "Washington", "fips": "53", "tz": "America/Los_Angeles",
        "levels": [
            {"id": "lower", "name": "Legislative District", "plural": "Legislative districts", "short": "LD", "n": 49, "tiger": "sldu", "chamber": "Legislature", "title": "Legislator", "both": True},
            {"id": "cd", "name": "Congressional District", "plural": "Congressional districts", "short": "CD", "n": 10, "tiger": "cd120", "chamber": "U.S. House", "title": "U.S. representative"},
            {"id": "co", "name": "County", "plural": "Counties", "short": "", "n": 39}],
        "notes": ["Each legislative district elects one senator and two representatives.", "Legislators elected in November 2026 take office in January 2027."],
    },
}


def house(n): return {"id": "lower", "name": "House District", "plural": "House districts", "short": "HD", "n": n, "tiger": "sldl", "chamber": "House", "title": "State representative"}
def senate(n): return {"id": "upper", "name": "Senate District", "plural": "Senate districts", "short": "SD", "n": n, "tiger": "sldu", "chamber": "Senate", "title": "State senator"}
def congress(n): return {"id": "cd", "name": "Congressional District", "plural": "Congressional districts", "short": "CD", "n": n, "tiger": "cd120", "chamber": "U.S. House", "title": "U.S. representative"}
def counties(n): return {"id": "co", "name": "County", "plural": "Counties", "short": "", "n": n}


JAN = "Legislators elected in November 2026 take office in January 2027."
# "lsad": the kinds of Census places to map. The others leave out census-designated places, which aren't incorporated.
STATES.update({
    "nv": {"nested": True, "name": "Nevada", "fips": "32", "tz": "America/Los_Angeles", "seated": True,
           "levels": [{**house(42), "name": "Assembly District", "plural": "Assembly districts", "short": "AD", "chamber": "Assembly", "title": "Assembly member"}, senate(21), congress(4), counties(17)],
           "notes": ["Each Senate district is made of two Assembly districts. Senators serve four years, so about half were on the 2026 ballot.", "Carson City is an independent city and is shown with the counties."]},
    "ut": {"name": "Utah", "fips": "49", "tz": "America/Denver", "cd_redrawn": True, "levels": [house(75), senate(29), congress(4), counties(29)],
           "notes": ["Congressional districts are the lines a court ordered in November 2025, first used in the November 2026 election. Members elected on them take office January 3, 2027.", JAN]},
    "id": {"name": "Idaho", "fips": "16", "tz": "America/Boise", "seated": True, "both": True,
           "levels": [{"id": "lower", "name": "Legislative District", "plural": "Legislative districts", "short": "LD", "n": 35, "tiger": "sldu", "chamber": "Legislature", "title": "Legislator", "both": True}, congress(2), counties(44)],
           "notes": ["Each legislative district elects one senator and two representatives, for seats A and B."]},
    "mt": {"nested": True, "name": "Montana", "fips": "30", "tz": "America/Denver", "levels": [house(100), senate(50), congress(2), counties(56)],
           "notes": ["Each Senate district is made of two House districts. Senators serve four years, so about half were on the 2026 ballot.", JAN]},
    "wy": {"nested": True, "nest_skip": ("21", "22"),   # these two split House Districts 29 and 30
           "name": "Wyoming", "fips": "56", "tz": "America/Denver", "levels": [house(62), senate(31), congress(1), counties(23)],
           "notes": ["Wyoming has one U.S. representative for the whole state.", "Almost every Senate district is made of two House districts. Districts 21 and 22, around Sheridan, split two House districts, so statewide results aren't shown for them. Senators serve four years, so about half were on the 2026 ballot.", JAN]},
    "co": {"name": "Colorado", "fips": "08", "tz": "America/Denver", "depth": True, "levels": [house(65), senate(35), congress(8), counties(64)],
           "notes": ["Senators serve four years, so about half were on the 2026 ballot.", JAN]},
    "nm": {"name": "New Mexico", "fips": "35", "tz": "America/Denver", "levels": [house(70), senate(42), congress(3), counties(33)],
           "notes": ["State senators are next elected in 2028, apart from seats filled early.", JAN]},
    "ak": {"nested": True, "name": "Alaska", "fips": "02", "tz": "America/Anchorage", "wrap": True, "view": [[51.2, -188], [71.5, -129.9]],
           "levels": [house(40), senate(20), congress(1), {"id": "co", "name": "Borough", "plural": "Boroughs and census areas", "button": "Boroughs", "short": "", "n": 30}],
           "notes": ["Alaska has one U.S. representative for the whole state.", "Senate districts have letters, and each is made of two House districts.", "Voters rank up to four candidates. If nobody gets a majority of first choices, the last-place candidate is dropped and those ballots move to their next choice.", "The Unorganized Borough is shown as census areas.", JAN]},
    "hi": {"name": "Hawaii", "fips": "15", "tz": "Pacific/Honolulu", "seated": True, "lsad": ["57"], "view": [[18.8, -160.4], [22.3, -154.7]], "interval": 60,
           "city": {"name": "Community", "plural": "Communities", "button": "Communities"},
           "levels": [house(51), senate(25), congress(2), counties(5)],
           "notes": ["Hawaii has no incorporated cities below the county level, so the map shows census-designated places.", "The Northwestern Hawaiian Islands are part of Honolulu County and lie outside the opening view."],
           "norace": "This seat wasn't on the November 2026 ballot. In Hawaii that can mean it was decided in the primary."},
})
for s in ("nv", "ut", "mt", "wy", "co", "nm", "ak"): STATES[s]["lsad"] = None
# Arizona has its own app at the site root. It's built here only so the map of the whole West can include it.
STATES["az"] = {"name": "Arizona", "fips": "04", "tz": "America/Phoenix", "hidden": True, "both": True,
                "levels": [{"id": "lower", "name": "Legislative District", "plural": "Legislative districts", "short": "LD", "n": 30, "tiger": "sldu", "chamber": "Legislature", "title": "Legislator", "both": True}, congress(9), counties(15)], "notes": []}
