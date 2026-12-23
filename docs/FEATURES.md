# Feature guide

[← Back to the README](../README.md)

Details on the address card, profiles, election views and the core tools. Later additions are described release by release in the [changelog](CHANGELOG.md).

## Contents

- [Addresses and saved places](#addresses-and-saved-places)
- [District, county and city profiles](#district-county-and-city-profiles)
- [Election views and downloads](#election-views-and-downloads)
- [Spanish](#spanish)
- [Tools menu](#tools-menu)

## Addresses and saved places

- **Address card extras (no data files):** "Where to vote" links to the official polling place lookups (Maricopa County,
  Pima County and the Secretary of State's statewide tool). "Save this place" keeps an address in this browser only;
  saved places appear when you click the search box, with "Compare saved places" to open up to four side by side.
  The layer menu has a "Find a layer" box and a "Turn all off" link in each group.
- **Live lookups in the address card:** the voting precinct comes from the county's own precinct map (Maricopa, Pima,
  Yavapai, Coconino, Navajo, Mohave, Cochise), asked for that one point. Cooling centers and water stations show
  "Open now", "Closed now" or "Closed for the season" from their hours and season dates, in Arizona time.
- **Who represents this address:** a button in the address card opens a printable, shareable summary (link form
  `#reps~lat,lon,label`): U.S. senators and House member, governor, attorney general, secretary of state, state
  legislators (and members-elect), county supervisor, city council, school districts, voting precinct with its 2026
  results and turnout, and where to vote. Federal and statewide names come from `data/officeholders.csv` (rows with
  `kind` `us_senate`, `us_house` with the district number, or `state` with the office in `district`).
- **My precinct:** "See my precinct" in the address card zooms to the precinct, outlines it, and opens every 2026 result
  there (all statewide races and the eight propositions), its turnout and its 2024 presidential result, ready to print.
- **Precincts in the address comparison:** each compared address shows its precinct's governor result, turnout and
  shift since 2024.
- **Saved places** can be copied as a link (open it on another device to add them there), downloaded as a file and
  imported again.
- **Full-day timetable:** the bus stop card's "Full day timetable" opens every scheduled departure at that stop for
  weekdays, Saturday and Sunday, grouped by route and hour, ready to print or save as a PDF.
- **Cooling sites:** "Open now only" under the cooling layer hides places that are closed at this moment.

## District, county and city profiles

- **Profile tabs switch map layers:** clicking Water, Health & safety, Transportation, Heat, Internet, Energy, Schools or
  Environment in a district profile turns on that section's map layers; clicking the same tab again turns them off.
  Moving to another tab hands the map over (the previous tab's layers go off). A small dot on the tab shows whether its
  layers are on.
- **City profiles:** a "Show on map" row near the top switches each section's map layers on and off.
- **City profiles:** click a city name on the map (or search for it) for its population, area, districts,
  legislators, Capitol hearings and council meetings. `scripts/cities.py` builds `data/city_info.json` (area and
  meeting links); `scripts/council.py` reads upcoming meetings from the public Legistar API for cities that use it
  (Phoenix and Mesa, plus any other Arizona city it can confirm) into `data/council_meetings.json`, in the same workflow.
- **Fact sheet:** the one-page printed summary of a district or county now adds the 2024→2026 shift, turnout by year,
  U.S. House member and senators (and supervisors for counties), and IRS income and tax figures.
- **District card:** clicking a district shows how each 2026 ballot measure went there, with a mark where it differs
  from the statewide result.
- **Cities in each county:** a county's election section lists its cities and towns with registration, turnout,
  Hobbs's share and the shift since 2024. Click one to open it.
- **What changed since 2024:** each district and county's election section opens with two sentences on the shift
  from the 2024 presidential vote to the 2026 governor's race, turnout and the registration edge.
- **What changed, for cities:** city profiles get the same summary, with registered voters in 2024 and 2026.
- **Small towns:** towns with no precinct centred inside their limits now get the results of the precincts covering at
  least a quarter of the town's area, marked "approximate" (71 cities and towns in all).

## Election views and downloads

- **2026 at a glance:** a button on the home panel opens a statewide summary: every statewide race, the eight ballot
  measures, turnout, registration by party for 2022–2026, and the legislative districts that stand out (link `#glance`).
- **Election spreadsheet:** the Print menu of every profile has "Election results (CSV)": races, measures, turnout and
  registration for that district, county or city.
- **Election recap:** the Print menu of a district or county has "Election recap": one page with every 2026 race and
  measure, turnout, registration and the members.
- **City election recap:** the Print menu of a city profile has "Election recap" too.
- **Ballot measures on the map:** each 2026 proposition is a colour option (Yes share) for districts and counties.
- **Precincts that cross a city line:** the city's 2026 election section has a button that outlines its precincts on
  the map. Solid outlines lie wholly inside; dashed orange ones cross the line and are shaded by the share of their
  residents inside the city, which is the share of their votes counted for it.
- **Precincts that cross a city line, statewide:** the precinct layer has a "crosses a city line" colour option.
  Purple precincts lie inside one city; orange ones are split, darker when more of their residents are in a city;
  blank ones are unincorporated. Hover a precinct for its residents' share in each city.
- **County cities as a spreadsheet:** the county's cities table has a CSV download with every 2026 race and measure.

## Spanish

- **Site in Spanish:** the "Español" button in the header switches the site's controls (header, colour menu, layer menu,
  profile tabs, legend, search suggestions) and the address and representatives cards to Spanish, remembered on this
  device. Profile text stays in English. Phrases live in `ES_EXACT`, `ES_SUB` and `ES_PH` in index.html.
- **Address card in Spanish:** the "Español / English" link at the top of the address card switches the whole card
  (districts, local representation, HeatRisk, property tax and bill, nearby cooling and transit, where to vote, precinct)
  using phrase rules in `ES_EXACT` and `ES_SUB` in index.html. Names of places, schools, taxing districts and people
  stay as published. The choice is shared with the representatives card and remembered on this device.
- **Spanish profiles:** with Español on, a district or county profile's overview and election results (including
  registration, turnout and ballot measures) are translated too.
- **Spanish city profiles:** with Español on, city profiles are translated too (headings, election results, notes
  and sources). Names of schools, employers and plants stay as published.
- **Spanish Heat and Taxes tabs:** with Español on, these two profile tabs are translated as well.
- **More Spanish:** Economy, Health & safety, Energy, Schools and Legislation tabs are translated too.
- **More Spanish:** the Transportation, Housing and Water tabs are translated as well when Español is on.
- **More Spanish:** the long notes and source lines in city and district profiles are translated too.

## Tools menu

- **My 2026 ballot:** from the representatives card (or Tools, after searching an address): one printable page with
  every contest on that address's ballot (U.S. House, State Senate, statewide offices, the eight measures) and how
  each went in the precinct, the legislative district and statewide. English or Spanish.
- **Election timeline:** a slider and play button under the legend step the map through Governor 2022, President 2024
  and Governor 2026.
- **Compare two precincts:** pick any two precincts (or press "Compare with another precinct" in a precinct box) for
  registration, turnout, 2024 and every 2026 race and measure side by side, then show both on the map.
- **Write or call:** each legislator in a district profile, city profile or representatives card has a button that
  drafts an email (opens in your mail app) and a short call script. Nothing is sent from the site.
- **Follow:** "☆ Follow" next to a legislator keeps them on this device; Tools › Following lists upcoming hearings of
  the committees they sit on, marking what's new since your last look (with a count on the Tools button). Bills and
  votes will join once the OpenStates key is added.
- **Display and accessibility:** larger text, high contrast and less motion, saved on the device, plus a table view of
  whatever the map is coloured by, for screen readers and keyboards.
- **Draw an area:** click corners on the map; the precincts whose centre falls inside are added up into registration,
  turnout, 2024 and every 2026 result.
- **Embed this view:** copy an iframe snippet. `?embed=1` shows only the map with a small card of key facts and a link
  to the full map.
- **What does this mean?:** plain-language explanations (English and Spanish) of turnout, margins, shift,
  registration edge, precincts, districts, offices, propositions, AMAs and property taxes; "?" buttons open them
  from the profiles.
- **Install as an app:** the site is a progressive web app (`manifest.webmanifest`, `sw.js`, `icons/`). Chrome and Edge
  offer "Install as an app" in Tools; on iPhone the same item shows the Add to Home Screen steps. The installed app
  reopens where you left off and works offline for anything already opened; map background tiles still need a
  connection. Data files are served from the device first and refreshed in the background, so after a data update
  the new figures show on the next visit, or straight away from the "New data is available · Reload" notice that
  appears when a data file has changed since the device cached it.
- **State House results:** each legislative district's profile, the ballot page and the API
  (`state_house_2026`) now list the 2026 State House candidates with the two winners marked. Voters could pick two,
  so shares are of all votes in the contest. Built by `scripts/state_house.py` from the same OpenElections file.
- **Precinct timeline:** precincts can be coloured by the 2024 president race, and the election timeline steps the
  precinct layer from 2024 to 2026 along with the districts (2022 precincts were drawn differently, so that step
  leaves them uncoloured).
- **Residents in drawn areas and precincts:** `data/precinct_pop.json` (made by `scripts/city_results.py`) has the 2020
  Census population of every mapped precinct, so a drawn area shows its residents and the precinct comparison
  shows both precincts' populations.
- **Embed options:** choose the size, a light or dark theme, and which facts the card shows (`?theme=dark`,
  `?card=gov,turn` or `?card=none`).
