"""City and town details for the city profiles. Writes data/city_info.json.

- Area (square miles) of each incorporated city and town, from data/cities.json.
- Where each one posts its council meetings:
  * "legistar": the client name on webapi.legistar.com, for cities whose council calendar runs on
    Legistar. scripts/council.py reads upcoming meetings from that public API.
  * "calendar": a direct link to the meeting calendar or agendas page, where known.
  Other cities fall back to their website (data/localgov.json) in the map.

Run:  python scripts/cities.py   (needs geopandas)
"""
import json
from pathlib import Path
import geopandas as gpd

DATA = Path(__file__).resolve().parent.parent / "data"

# Confirmed from each city's own website (see comments).
MEETINGS = {
    # phoenix.legistar.com: "Phoenix City Council formal meetings, policy sessions and subcommittee meetings"
    "Phoenix": {"legistar": "phoenix", "calendar": "https://phoenix.legistar.com/Calendar.aspx"},
    # mesaaz.gov: "The agenda will be available ... at http://mesa.legistar.com/Calendar.aspx"
    "Mesa": {"legistar": "mesa", "calendar": "https://mesa.legistar.com/Calendar.aspx"},
    "Chandler": {"calendar": "https://www.chandleraz.gov/government/departments/city-clerks-office/city-council-meetings"},
    "Scottsdale": {"calendar": "https://www.scottsdaleaz.gov/council/meeting-information/agendas-minutes"},
    "Tucson": {"calendar": "https://www.tucsonaz.gov/clerks/mayorcouncil"},
    "Tempe": {"calendar": "https://www.tempe.gov/government/city-clerk-s-office/boards-and-commissions/calendar-of-all-board-committee-and-commission-meetings"},
    "Glendale": {"calendar": "https://www.glendaleaz.gov/Your-Government/City-Council/Council-Calendar"},
    "Goodyear": {"calendar": "https://public.destinyhosted.com/agenda_publish.cfm?id=46639"},
}

ci = gpd.read_file(DATA / "cities.json").set_crs("EPSG:4326", allow_override=True)
ci["sqmi"] = ci.to_crs("EPSG:5070").area / 2_589_988.11
out = {"note": "Areas from AZ State Land Dept incorporated boundaries. Meeting links confirmed on each city's website; "
               "'legistar' marks cities whose meetings are read automatically from the public Legistar API.",
       "cities": {r["name"]: {"sqmi": round(float(r.sqmi), 1), **MEETINGS.get(r["name"], {})} for _, r in ci.sort_values("name").iterrows()}}
(DATA / "city_info.json").write_text(json.dumps(out, indent=1))
print(len(out["cities"]), "cities;", sum(1 for v in out["cities"].values() if "legistar" in v), "on Legistar")
