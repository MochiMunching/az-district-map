"""What the national map covers. Everything else in scripts/us reads this."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "states"))
from util import ROOT, CACHE   # noqa
OUT = ROOT / "us/data"; TMP = CACHE / "us"; TMP.mkdir(exist_ok=True)
G = "https://www2.census.gov/geo/tiger/"
STATES = {f: (a, n) for f, a, n in (x.split("|") for x in """01|AL|Alabama
02|AK|Alaska
04|AZ|Arizona
05|AR|Arkansas
06|CA|California
08|CO|Colorado
09|CT|Connecticut
10|DE|Delaware
11|DC|District of Columbia
12|FL|Florida
13|GA|Georgia
15|HI|Hawaii
16|ID|Idaho
17|IL|Illinois
18|IN|Indiana
19|IA|Iowa
20|KS|Kansas
21|KY|Kentucky
22|LA|Louisiana
23|ME|Maine
24|MD|Maryland
25|MA|Massachusetts
26|MI|Michigan
27|MN|Minnesota
28|MS|Mississippi
29|MO|Missouri
30|MT|Montana
31|NE|Nebraska
32|NV|Nevada
33|NH|New Hampshire
34|NJ|New Jersey
35|NM|New Mexico
36|NY|New York
37|NC|North Carolina
38|ND|North Dakota
39|OH|Ohio
40|OK|Oklahoma
41|OR|Oregon
42|PA|Pennsylvania
44|RI|Rhode Island
45|SC|South Carolina
46|SD|South Dakota
47|TN|Tennessee
48|TX|Texas
49|UT|Utah
50|VT|Vermont
51|VA|Virginia
53|WA|Washington
54|WV|West Virginia
55|WI|Wisconsin
56|WY|Wyoming""".split("\n"))}
ABBR = {a: f for f, (a, _) in STATES.items()}
CITY_MIN = 2500   # smallest city or town on the map
# id, button, singular, plural, tile zooms, ground detail in meters
LEVELS = [("st", "States", "State", "States", (1, 8), 200), ("cd", "Congress", "Congressional District", "Congressional districts", (2, 9), 120), ("co", "Counties", "County", "Counties", (2, 9), 120),
          ("upper", "State senate", "State senate district", "State senate districts", (2, 10), 90), ("lower", "State house", "State house district", "State house districts", (2, 10), 70), ("city", "Cities", "City", "Cities and towns of 2,500 people or more", (3, 11), 50)]
tract = lambda g: g[:2] + ("" if g[:2] == "09" else g[2:5]) + g[5:]   # Connecticut's tracts changed county codes in 2022, not tract numbers
