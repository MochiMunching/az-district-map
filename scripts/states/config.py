"""What differs between the states covered by the multi-state map (states/). Arizona has its own app at the site root."""
STATES = {
    "ca": {
        "name": "California", "fips": "06", "tz": "America/Los_Angeles",
        "levels": [
            {"id": "lower", "name": "Assembly District", "plural": "Assembly districts", "short": "AD", "n": 80, "tiger": "sldl", "chamber": "Assembly", "title": "Assembly member"},
            {"id": "upper", "name": "Senate District", "plural": "Senate districts", "short": "SD", "n": 40, "tiger": "sldu", "chamber": "Senate", "title": "State senator"},
            {"id": "cd", "name": "Congressional District", "plural": "Congressional districts", "short": "CD", "n": 52, "tiger": "cd120", "chamber": "U.S. House", "title": "U.S. representative"},
            {"id": "co", "name": "County", "plural": "Counties", "short": "", "n": 58}],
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
