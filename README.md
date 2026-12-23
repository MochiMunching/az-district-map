# Arizona District Map

Interactive map of Arizona's 30 legislative districts, 9 congressional districts and 15 counties, with:

- full-resolution IRC boundaries
- legislators and members-elect
- demographics and competitiveness
- recent election results (2022, 2024 and 2026) by district and county
- cities, counties, tribal lands and US state outlines
- an economy layer: top property taxpayers, employers and major facilities

## Capitol hearings and local government

- **Capitol hearings:** `.github/workflows/hearings.yml` runs `scripts/hearings.py` twice a day on GitHub's servers.
  It reads the committee agendas on azleg.gov, opens each agenda PDF, and ties the hearing to the districts of the
  legislators listed as members. Results go to `data/hearings.json` and show in each legislative district's panel.
  Run it by hand from the repo's **Actions** tab → **Capitol hearings** → **Run workflow**.
- **Population estimates:** `.github/workflows/population.yml` runs `scripts/population.py` on the 1st of each month.
  It downloads the newest Census Bureau estimates for every city, town and county (`data/population.json`): current
  population, growth since 2020, and a race and ethnicity breakdown for counties. District populations stay on the
  2020 Census, which the districts were drawn from.
- **City trends:** the same monthly job runs `scripts/city_trends.py` for the charts in each city profile
  (population, jobs, unemployment, median household income; 1-, 5- and 10-year views). Income comes from the
  Census API, which needs a free key: add it as the repository secret `CENSUS_API_KEY`
  (Settings → Secrets and variables → Actions). Sign up at https://api.census.gov/data/key_signup.html.
- **City economy:** `scripts/city_economy.py` (same monthly job) counts the jobs located in each city by industry
  from Census LEHD (LODES) data, flags industries the city specialises in compared with Arizona, and finds the areas
  with the most jobs overall and in each top industry. The city profile shows them as bars.
- **Housing and cost of living:** `.github/workflows/housing.yml` runs `scripts/housing.py` on the 20th of each month.
  It downloads Zillow Research's typical home values and rents for cities and counties, new housing units permitted each
  year from the Census Building Permits Survey, and, with the `CENSUS_API_KEY` secret, Census ACS rents, home values and
  the share of renters paying 30% or more of income, down to each legislative and congressional district
  (`data/housing.json`). Shown in each district's Housing tab, and as Home value and Rent in the city trend chart.
- **Local economy:** the same monthly job runs `scripts/county_economy.py` for every county and the state: jobs at
  employers, business locations and average pay overall and by industry (BLS QCEW), the monthly unemployment rate
  (BLS LAUS) and applications to start a business each year (Census Business Formation Statistics), in
  `data/county_economy.json`. Shown at the top of each district's and county's Economy tab.
- **Water:** `.github/workflows/water.yml` runs `scripts/water.py` every Friday: Arizona Department of Water Resources
  groundwater Active Management Areas and Irrigation Non-Expansion Areas (with the share of each district, county and
  city inside them, and a "Groundwater areas" map layer), Lake Mead and Lake Powell elevations from Reclamation, and
  drought by county from the U.S. Drought Monitor (`data/water.json`). The Colorado River operating rules are a short
  hand-written summary in the script (`COLORADO`), to update each August when Reclamation sets the next period.
- **Health and safety:** the monthly housing job also runs `scripts/safety_health.py`: every fatal traffic crash from
  the newest five years of NHTSA FARS data, placed in its district, county and city (and a "Fatal crashes" map layer
  for the newest year), and CDC PLACES health estimates for adults by county, city and census tract, averaged up to
  each district by tract population (`data/safety_health.json`). Shown in each profile's Health & safety tab.
- **Environment (live):** each profile's Environment tab and each city profile load current conditions straight from
  free public services when opened, with no workflow or key: air quality index and a 4-day weather and heat outlook from
  Open-Meteo, National Weather Service alerts for the area's counties (heat, wind, dust, flood, fire weather), and active
  wildfires from the National Interagency Fire Center, which also feed the live "Active wildfires" map layer.
- **Schools:** the monthly housing job also runs `scripts/schools.py`: every public and charter school and school
  district from the NCES Common Core of Data (via the Urban Institute's Education Data API), Census school district
  boundaries to find which districts serve each place, and Arizona A-F letter grades (`data/schools.json`). The State
  Board of Education's site blocks GitHub's servers, so each fall download the newest "A-F Letter Grades" spreadsheet
  from https://azsbe.az.gov/parents/a-f-school-letter-grades and commit it as `data/letter_grades.xlsx`.
- **Energy and water use:** `.github/workflows/energy.yml` runs monthly. `scripts/energy.py` builds `data/energy.json`:
  electric utilities and their ownership, customers, sales and prices (EIA Form 861), service areas (HIFLD outlines,
  trimmed to the counties EIA lists; county-level outlines are listed but not given an area share), power plants and
  the fuel mix of the plants each utility owns (EIA Forms 860 and 923), household energy spending (DOE LEAD) and the
  largest fuel-burning facilities (EPA GHGRP). `scripts/water_use.py` builds `data/water_use.json` from ADWR's AMA
  supply and demand data, USGS irrigation estimates and EIA power plant cooling water. ADWR's site blocks GitHub's
  servers, so each year download the newest "AMA Annual Supply and Demand" data from ADWR and commit it as
  `data/ama_supply_demand.csv`.
- **Bills and votes:** `.github/workflows/bills.yml` runs `scripts/bills.py` every Monday. It reads every bill in the
  57th Legislature (2025-26) from the Open States API, with sponsors, status (introduced, passed, became law, vetoed)
  and every House and Senate floor roll call, into `data/bills.json`. Each legislative district's "Bills & votes" tab shows
  its members' bills, key votes, every floor vote (searchable) and voting stats. **Setup:** get a free API key at
  https://open.pluralpolicy.com/accounts/profile/ and save it as the repository secret `OPENSTATES_API_KEY`
  (Settings → Secrets and variables → Actions → New repository secret), then run "Bills and votes" from the Actions tab.
- **Transportation:** `.github/workflows/transport.yml` runs `scripts/transport.py` monthly: airports with FAA passenger
  and cargo counts, transit routes and rail stations (BTS National Transit Map), railroads and Amtrak stations (BTS), and
  ADOT average daily traffic on state highways and busy roads, and every bus stop (BTS National Transit Map) for the
  address card. Writes `data/transport.json`, `data/traffic.json` and `data/stops.json` (the traffic and stops files
  load only when needed). The bus stops also draw as a map layer once you zoom to street level.
  The same workflow runs `scripts/schedules.py`, which reads the Valley Metro and Sun Tran / Sun Link GTFS schedule feeds
  and writes `data/schedules.json`: for each route, trips on a typical weekday, Saturday and Sunday, the first and last
  departure, and the usual wait between trips at rush hour, midday and evening. Route cards and the route picker show it.
  It also runs `scripts/local_districts.py`, which downloads county supervisor districts (Maricopa, Pima, Pinal, Navajo,
  Mohave, Yavapai, Coconino, Cochise) and city council districts (Phoenix, Mesa, Glendale, Peoria, Buckeye and Tucson's
  wards) from each county's or city's own map service into `data/local_districts.json`. The address card names the
  supervisor and council district for the address; counties or cities without a published map are labeled as such.
- **Address card extras (no data files):** "Where to vote" links to the official polling place lookups (Maricopa County,
  Pima County and the Secretary of State's statewide tool). "Save this place" keeps an address in this browser only;
  saved places appear when you click the search box, with "Compare saved places" to open up to four side by side.
  The layer menu has a "Find a layer" box and a "Turn all off" link in each group.
- **More from the same files:** "County supervisor districts" and "City council districts" are also map layers.
  The schedules cover Valley Metro and Sun Tran directly plus a dozen smaller systems (Yuma, Flagstaff Mountain Line,
  Bullhead City, Cottonwood, Kingman, Coolidge, Bisbee, Sedona Shuttle, Show Low, Douglas and others) through the
  Mobility Database's copies of their feeds; when an agency's newest feed has expired, the route card says so.
- **Live lookups in the address card:** the voting precinct comes from the county's own precinct map (Maricopa, Pima,
  Yavapai, Coconino, Navajo, Mohave, Cochise), asked for that one point. Cooling centers and water stations show
  "Open now", "Closed now" or "Closed for the season" from their hours and season dates, in Arizona time.
- **Next departures:** `scripts/departures.py` (same monthly workflow) turns the Valley Metro and Sun Tran timetables
  into `data/departures/vm.json` and `st.json`. Clicking a bus stop or rail station shows the next scheduled departures
  for the next three hours, by route and direction, for a typical weekday, Saturday or Sunday (holidays and delays
  aren't included). The files load only when a stop is clicked.
- **Voting precincts:** `scripts/local_districts.py` also writes `data/precincts.json` from the precinct maps of Maricopa,
  Pima, Yavapai, Coconino, Navajo, Mohave, Cochise, Gila, Greenlee and Graham counties. It feeds the address card, the
  address comparison and the "Voting precincts" layer. Supervisor and council officeholder names are shown where the
  county's or city's own map lists them (Pima, Pinal, Yavapai, Coconino, Cochise supervisors; Tucson council), labeled
  as such, since those maps can lag behind elections.
- **Profile tabs switch map layers:** clicking Water, Health & safety, Transportation, Heat, Internet, Energy, Schools or
  Environment in a district profile turns on that section's map layers; clicking the same tab again turns them off.
  Moving to another tab hands the map over (the previous tab's layers go off). A small dot on the tab shows whether its
  layers are on.
- **Precinct results:** `scripts/precinct_results.py` matches the 2026 general election precinct results (OpenElections,
  from county canvasses) to the precinct map and writes `data/precinct_results.json`: governor, attorney general and
  secretary of state by precinct. The precinct layer can be coloured by the governor race, and the address card shows
  the precinct's results.
- **Officeholders kept by hand:** `data/officeholders.csv` lists officeholders the county and city maps don't carry
  (Maricopa supervisors; Phoenix, Glendale and some Mesa council members). Edit it on GitHub after an election: one row
  per seat with `county,kind,city,district,name,phone,link,as_of,source` (`kind` is `sup` or `council`; `district` is
  the number, or the name for Glendale and Peoria). Names from a county's own map take priority.
- **Who represents this address:** a button in the address card opens a printable, shareable summary (link form
  `#reps~lat,lon,label`): U.S. senators and House member, governor, attorney general, secretary of state, state
  legislators (and members-elect), county supervisor, city council, school districts, voting precinct with its 2026
  results and turnout, and where to vote. Federal and statewide names come from `data/officeholders.csv` (rows with
  `kind` `us_senate`, `us_house` with the district number, or `state` with the office in `district`).
- **Turnout by district:** `scripts/turnout.py` adds up 2026 ballots cast and registered voters by legislative district,
  congressional district and county (precincts placed by their own State Senate and U.S. House rows) into
  `data/turnout.json`. "Turnout 2026" is a colour option, and each profile's election section shows the turnout,
  each race's margin and its shift compared with the 2024 presidential margin.
- **Address card in Spanish:** the "Español / English" link at the top of the address card switches the whole card
  (districts, local representation, HeatRisk, property tax and bill, nearby cooling and transit, where to vote, precinct)
  using phrase rules in `ES_EXACT` and `ES_SUB` in index.html. Names of places, schools, taxing districts and people
  stay as published. The choice is shared with the representatives card and remembered on this device.
- **Turnout over time:** `scripts/turnout.py` now covers 2022, 2024 and 2026 (`data/turnout.json` → `years`), with a
  coverage share for each figure; figures missing many precincts are hidden (Maricopa and La Paz in 2022 and Pinal in
  2024 have no turnout counts in the county files). Profiles show all three years; the Rank table has turnout 2026,
  turnout 2024, turnout change 2022→2026 and the 2024→2026 shift; "Shift since 2024" is also a colour option.
- **Fact sheet:** the one-page printed summary of a district or county now adds the 2024→2026 shift, turnout by year,
  U.S. House member and senators (and supervisors for counties), and IRS income and tax figures.
- **Site in Spanish:** the "Español" button in the header switches the site's controls (header, colour menu, layer menu,
  profile tabs, legend, search suggestions) and the address and representatives cards to Spanish, remembered on this
  device. Profile text stays in English. Phrases live in `ES_EXACT`, `ES_SUB` and `ES_PH` in index.html.
- **Voter registration by party:** `scripts/registration.py` reads the Secretary of State's newest state voter
  registration report (its CSV) into `data/registration.json`: active voters by party for every county, legislative and
  congressional district. Profiles, the printed fact sheet, a "Voter registration by party" colour and four Rank measures
  use it.
- **Every 2026 race and the 2024 shift by precinct:** `scripts/precinct_results.py` now also carries State Treasurer,
  Superintendent, Mine Inspector, Corporation Commission, all eight propositions (Yes/No), and the 2024 presidential
  result matched by precinct name, so the precinct layer can colour by any of them or by the shift since 2024 (left grey
  where the precinct's registered voters changed by more than a third, a sign its boundary changed).
- **Registration over time:** `scripts/registration.py` also reads the 2022, 2024 and 2026 general election reports
  (`years` in `data/registration.json`); profiles show the Republican-minus-Democratic registration edge at each, and the
  Rank table has its change since 2022.
- **Ballot measures by district:** `scripts/measures.py` adds up the 2026 propositions' Yes and No votes by legislative
  district, congressional district and county (`data/measures.json`, every county). Profiles list each measure's Yes
  share there and statewide and whether it passed; the Rank table has a Yes-share measure for each proposition.
- **My precinct:** "See my precinct" in the address card zooms to the precinct, outlines it, and opens every 2026 result
  there (all statewide races and the eight propositions), its turnout and its 2024 presidential result, ready to print.
- **Spanish profiles:** with Español on, a district or county profile's overview and election results (including
  registration, turnout and ballot measures) are translated too.
- **City election results:** `scripts/city_results.py` adds up the precinct results inside each city's limits
  (precinct centres; 45 cities in the ten counties with precinct maps) into `data/city_results.json`. City profiles
  show every 2026 race, the ballot measures, turnout and the shift since 2024; the Rank table can rank cities by them.
- **City results by where people live:** `scripts/city_results.py` now splits each precinct's votes between cities by
  the 2020 Census population of the blocks inside each city (TIGERweb), so towns inside large rural precincts get their
  own share (72 cities and towns). If the Census service is down it falls back to precinct centres.
- **2026 at a glance:** a button on the home panel opens a statewide summary: every statewide race, the eight ballot
  measures, turnout, registration by party for 2022–2026, and the legislative districts that stand out (link `#glance`).
- **Election spreadsheet:** the Print menu of every profile has "Election results (CSV)": races, measures, turnout and
  registration for that district, county or city.
- **More Spanish:** Economy, Health & safety, Energy, Schools and Legislation tabs are translated too.
- **Small towns:** towns with no precinct centred inside their limits now get the results of the precincts covering at
  least a quarter of the town's area, marked "approximate" (71 cities and towns in all).
- **District card:** clicking a district shows how each 2026 ballot measure went there, with a mark where it differs
  from the statewide result.
- **City election recap:** the Print menu of a city profile has "Election recap" too.
- **More Spanish:** the Transportation, Housing and Water tabs are translated as well when Español is on.
- **Ballot measures on the map:** each 2026 proposition is a colour option (Yes share) for districts and counties.
- **Election recap:** the Print menu of a district or county has "Election recap": one page with every 2026 race and
  measure, turnout, registration and the members.
- **Precincts in the address comparison:** each compared address shows its precinct's governor result, turnout and
  shift since 2024.
- **Spanish Heat and Taxes tabs:** with Español on, these two profile tabs are translated as well.
- **Spanish city profiles:** with Español on, city profiles are translated too (headings, election results, notes
  and sources). Names of schools, employers and plants stay as published.
- **Precincts that cross a city line:** the city's 2026 election section has a button that outlines its precincts on
  the map. Solid outlines lie wholly inside; dashed orange ones cross the line and are shaded by the share of their
  residents inside the city, which is the share of their votes counted for it.
- **Cities in each county:** a county's election section lists its cities and towns with registration, turnout,
  Hobbs's share and the shift since 2024. Click one to open it.
- **What changed since 2024:** each district and county's election section opens with two sentences on the shift
  from the 2024 presidential vote to the 2026 governor's race, turnout and the registration edge.
- **What changed, for cities:** city profiles get the same summary, with registered voters in 2024 and 2026.
- **Precincts that cross a city line, statewide:** the precinct layer has a "crosses a city line" colour option.
  Purple precincts lie inside one city; orange ones are split, darker when more of their residents are in a city;
  blank ones are unincorporated. Hover a precinct for its residents' share in each city.
- **County cities as a spreadsheet:** the county's cities table has a CSV download with every 2026 race and measure.
- **More Spanish:** the long notes and source lines in city and district profiles are translated too.

### Tools menu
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

### Round 3 (Tools menu and profiles)
- **Where to vote:** voting locations nearest an address with distances, the dates each was open and directions
  links. Maricopa County's vote centers and Navajo County's polling locations come from their open map layers
  (`scripts/vote_centers.py` → `data/vote_centers.json`); other counties link to their lookup tools.
- **Election calendar:** upcoming dates from the Secretary of State's calendar (`scripts/election_calendar.py` →
  `data/calendar.json`, checked daily), downloadable as calendar files with a two-day alert, and "Remind me" reminders
  that show when the app is opened within a week of the date (as a notification if allowed). 2027 local election
  dates appear once the office posts them.
- **Candidate pages:** every 2026 candidate for state and federal office (`#cand-…` links) with the whole race,
  results by county and by legislative district, and campaign money. Names in district profiles open them; Tools ›
  2026 candidates searches all 216. Built by `scripts/candidates.py`.
- **Campaign money:** 2025–26 committee totals from See The Money (`scripts/money.py` → `data/money.json`): a
  "Campaign money raised" map colour for legislative districts, a table in each district's election section, and
  raised, spent and outside spending on candidate pages. Top donors stay on See The Money.
- **School district reports:** click a district in a Schools tab for enrollment since 2012, grade 3 and 8 state test
  proficiency against the average district, staffing and spending (`scripts/school_trends.py`, Urban Institute
  Education Data Portal). Bond and override results aren't in the statewide data.
- **Transit from an address:** direct (one-seat) bus and rail rides from stops within half a mile to downtowns,
  universities and the airport, with door-to-door minutes and the next scheduled departures from the GTFS
  timetables.
- **Neighbourhood change:** residents and homes in 2010 and 2020 for every mapped precinct (`scripts/precinct_change.py`,
  Census block counts assigned to today's precincts): a "growth 2010–2020" precinct colour, and the change in the
  precinct box, the precinct comparison and drawn areas.
- **Comment on a public meeting:** upcoming Capitol hearings for an address's legislators and its city's meetings,
  with how to comment (the Legislature's Request to Speak system, the city clerk) and an editable draft.
- **Share image:** a 1080 × 1080 card of the open district or city (governor result, residents, turnout, shift, its
  outline) to download or share.
- **Saved places: what changed:** each saved address's legislators, members-elect, U.S. House member and upcoming
  hearings, compared with the last look; changes add to the count on the Tools button.

### Round 4 (navigation, phones, accessibility)
- **Home:** a start screen (header › Home, or `#home`) with saved places, followed legislators and their next
  hearing, the next calendar dates and quick links. It opens when the map loads without a link to a specific view;
  untick "Show this page when the map opens" to skip it.
- **Phones:** below 860 px wide the side panel is a bottom sheet over a full-height map. Drag the handle, or tap it to
  cycle peek, half and full height; opening a district raises it to half.
- **Jump to anything:** press `/` or Ctrl+K (⌘K) for a command palette: districts (try "LD 8"), counties, cities,
  candidates, legislators, saved places, tools, map colours and layers. Arrow keys and Enter.
- **Compare two map colourings:** Tools › Compare two map colourings draws a second colouring on the right of a
  draggable divider (arrow keys work on it), for example President 2024 against Governor 2026.
- **Transfers and any destination:** the transit tool plans trips with up to one transfer (within a fifth of a mile,
  10 minutes' wait assumed) to any searched address or saved place.
- **Guided tours:** three short walkthroughs (Who represents me?, How did my district vote?, Find your way around the
  map) that highlight each control in turn.
- **Notes:** 📝 Note on districts, cities, candidates and saved places, kept on the device, listed under Tools › My
  notes (with a CSV download) and added to that place's CSV downloads and booklet.
- **Booklet:** Print › Booklet makes a cover with the share image, a contents list and your note, then every tab on its
  own page; choose "Save as PDF" in the print dialog.
- **Colour-blind-safe colours and patterns:** in Display and accessibility, orange-and-blue in place of red-and-blue
  (and blue in place of green), and hatching where the Republican won on the election maps and precincts.
- **Top donors** are not included: See The Money's transaction tables didn't return data to automated requests, so
  candidate pages still link there for donors.

### Round 5
- **Precinct swipe and playing the years:** with the precinct layer on, the map-colouring divider also splits the
  precincts (choose the right side's colouring). "Play the years on the right" steps the right side through Governor
  2022, President 2024 and Governor 2026 (precincts from 2024) while the left stays put.
- **District lines before 2022:** a Map layers outline of the 2012–2022 legislative or congressional districts
  (`scripts/districts_2012.py` → `data/districts_2012.json`, Census TIGERweb), for seeing how redistricting moved them.
- **Share a collection:** Tools › Share a collection packs chosen saved places, districts and (optionally) notes into
  one `#col~` link; opening it shows them on the map and offers "Save to this device". Nothing is uploaded.
- **Annotate the map:** labels, arrows and highlight circles in four colours, kept on the device, shown on the map,
  drawn on the share image and listed in the booklet.
- **Accessibility:** Tools › Accessibility check lists controls without names, unlabelled fields, images without alt
  text, positive tab orders, untitled dialogs and duplicate ids on the current screen, with "Show"; "Text-only view"
  opens the profile as plain headings, text and tables. Every dialog now has a title for screen readers, keeps focus
  inside while open and returns it on close; map markers carry names.
- **Faster first load:** the map draws after the files it needs (with a progress bar); city trends, city economies
  and news load right after, and the optional monthly files load in parallel instead of one by one.
- **In brief:** each district and county overview opens with a plain-language paragraph built from its figures
  (population, groups, 2026 vote and shift, turnout, registration, income, heat risk, broadband), each number linked
  to the tab it comes from. English and Spanish.
- **Spanish:** the home screen, palette, tours, notes, collections, display options, embed and the new explainers are
  translated.
- **Offline pack:** Tools › Offline pack downloads every data file (about 16 MB) plus the bus and rail timetables for
  the counties you pick into a separate cache the app uses without a signal, kept current when online
  (`scripts/data_index.py` → `data/files.json`).

### Round 6
- **Before the 2022 redistricting:** each legislative and congressional district's election section shows which
  2012–2022 districts its residents lived in (2020 Census blocks placed in both maps, `scripts/crosswalk.py` →
  `data/crosswalk.json`), with the old district's 2020 vote and where the old district's residents live now.
- **2018 and 2020 on the old lines:** "Governor 2018 (old lines)" and "President 2020 (old lines)" colour the
  2012–2022 districts by those results (`scripts/old_results.py` → `data/old_results.json`, county canvasses via
  OpenElections; statewide totals match the certified results). The election timeline now runs 2018, 2020, 2022,
  2024, 2026. Hovering today's districts in those modes shows the IRC's recount of the same races on today's lines.
- **Collection maps:** a collection opens as a map with numbered pins (Open as a map, `?embed=1#col~…`) or prints as
  a one-page map with its list (Print map).
- **Shared annotations:** collections and embed codes can carry your map annotations, so everyone sees the same
  marked-up map; "Save to this device" adds them to yours.
- **Keyboard map navigation:** with the map focused, the arrow keys move between districts (each announced for screen
  readers with what the map's colour shows), Enter opens one, Shift plus arrows pans and + / − zoom.
- **High-contrast map:** Display and accessibility › High-contrast map draws thicker, darker outlines, stronger fills
  and bolder labels.
- **This week:** a weekly digest of hearings for followed legislators, the next two weeks' dates and changes at saved
  places, shown once a week when there's something new, with an optional notification (the installed app can also
  remind weekly through the browser's periodic background sync where supported).
- **Compare my places:** pick two to four saved addresses for the side-by-side address comparison, which now also
  shows how each precinct voted on the ballot measures.
- **Data freshness:** Tools › Data freshness (`#sources`, linked from every profile's sources note) lists each data
  file's own last-updated date, flags ones older than usual and shows the latest automatic update runs from GitHub.
- **Simpler wording:** Display and accessibility › Simpler wording gives short, rounded "In brief" summaries and
  one-sentence explanations, in English and Spanish.

### Round 7
- **Counties in 2018 and 2020:** the Governor 2018 and President 2020 colourings work for counties too (county lines
  didn't change), so the election timeline runs 2018–2026 at every level.
- **Who won the old districts:** each district lists the 2018 State House and 2020 State Senate (or U.S. House)
  winners in the old districts its residents came from, starring anyone who represents it now. The 2020 statewide
  results file has no State House rows, so 2018 is used for the House.
- **Turnout, 2018–2026:** a chart of turnout against the state in each district's and county's election section, with
  the gap in the latest year. 2018 and 2020 come from the old districts (estimated for today's lines through the
  crosswalk, shown hollow); years whose counted precincts cover under 90% of the votes are left out.
- **Collection editing:** the collection maker lists every place and area with an include box, a name field, a note and
  up/down buttons; a received collection has "Edit and reshare".
- **Annotation styles:** text size for labels, dashed arrows and circles, filled circles, and a Select tool to drag an
  annotation to a new spot or delete it.
- **Questions and voice:** typing a question ("Who is my state senator in Tempe?", "Who represents Flagstaff?") offers
  a plain spoken-style answer with Read aloud; browsers with speech recognition get a 🎤 button in the search box.
- **Describe the map:** a "Describe the map" link under the legend reads out what the colouring shows, the highest and
  lowest areas and where the top and bottom quarters are; screen readers hear it whenever the colouring changes.
- **Email the digest:** "This week" can be emailed to yourself (your mail app opens with it filled in) or copied, and
  can come weekly or monthly.
- **What changed in the data:** the daily update records what changed in each run (new hearings and dates, money and
  registration totals, updated datasets) in `data/changelog.json` (`scripts/changelog.py`), shown under Tools and
  `#changes`. It starts recording from the next run.
- **Walk sheets:** a precinct box's "Walk sheet (print)" prints the precinct outline over the street map with its
  registered voters, turnout and governor result, and a checklist of its named streets (from OpenStreetMap).

### Round 8
- **2016 on the timeline:** "President 2016 (today's lines)" colours legislative and congressional districts by the
  IRC's recount of the 2016 presidential vote, so the timeline runs 2016–2026. 2016 isn't drawn on the old lines or
  for counties: the OpenElections 2016 precinct file double-counts some counties and is missing others, so its totals
  are far from the certified canvass.
- **Turnout by age and party:** not added. The Secretary of State doesn't publish turnout broken down by age or party
  for districts or counties, so there's nothing reliable to map.
- **Walk sheet routes:** the street list comes in a suggested walking order (nearest street next, starting from the
  middle of the precinct) with each street's length inside the precinct and the total walking distance and time.
- **Questions about results:** "How did Tempe vote on Prop 316?", "What was turnout in LD 8?", "What was turnout in
  Pima County in 2020?", "Who won the governor race in Yavapai County?" get plain spoken-style answers.
- **Table view:** opens with the spoken description of the map and sorts by name or value.
- **QR codes:** for collection links, embed links and the current view (Tools › QR code for this view), as SVG or PNG
  or printed, made in the browser with the bundled `qrcode.js` (Kazuhiko Arase, MIT licence).
- **Change alerts:** in What changed in the data, tick the datasets to follow; their changes add to the count on the
  Tools button until you open the log.
- **Spanish questions and voice:** a question asked in Spanish is answered in Spanish (whatever the page language) and
  read aloud with a Spanish voice where the device has one; English questions are answered in English.
- **Precinct notes:** 📝 Note on a precinct box; the note shows in the box and on its walk sheet, and precinct notes can
  go into collections, whose links open the precinct (`#pct~County~number`).
- **Turnout vs. the state:** a map colouring of each area's turnout minus Arizona's, with a year picker (2018–2026).
- **Dialogs:** every box opened from Tools now opens over the map as a proper overlay (before, some opened below the
  page), and the newest one is always on top.

### Round 9
- **2016 by county:** "President 2016" now colours counties too, from the MIT Election Data and Science Lab's county
  returns, which match the certified state canvass (Clinton 1,161,167, Trump 1,252,401). Old-line legislative and
  congressional results for 2016 are still left out (no reliable precinct file).
- **More questions:** "Who ran for state senate in Tempe?" / "Who ran in LD 8?" (2026 general results by race), "When is
  the next election?" (from the Secretary of State's calendar, with the registration deadline), "Where do I vote in
  Flagstaff?", and "How did Pima County vote for president in 2016?" (2016 and 2020 by county and statewide).
- **Shareable answers:** every answer has 🔗 Share and QR code buttons; the link (`#ask~question`) asks the same question
  again, so the answer is always the current one.
- **Offline answers:** the files questions use are now cached with the app, so questions about cities, districts,
  counties and saved places work without a signal; street addresses need a connection and the answer says so.
- **Walk sheet teams:** pick 1, 2 or 3 teams on the precinct box; the walking order is split into stretches of about the
  same length, each on its own page with a small map of that team's streets and a start point.
- **Notes on the map:** Tools › My notes on the map (or 📍 in My notes) pins every note that has a place (saved places,
  cities, districts, counties, precincts), with a filter by kind.
- **Printing in dark mode:** printing switches to the light colours for the printout and back afterwards.
- **Turnout vs. the state, by year:** the turnout chart in a profile now has bars for each year's gap with Arizona.
- **All precincts table:** Tools › All precincts table — search, filter by county, sort, download, click through; only
  the visible rows are drawn, so it scrolls smoothly.
- **What's new:** a card on the Home page lists recent features until dismissed (also Tools › What's new in the app).

### Round 10: zoning
- **Zoning map layer** (Map layers › Land use & zoning › Zoning): zoom in to street level and each property's zoning
  district is drawn, coloured by kind (single-family, multifamily, rural, planned, mixed use, commercial, industrial, public
  and open space), with the code on hover and a summary on click. Polygons come live from the public zoning map services
  of 39 publishers covering 44 cities, towns and counties (Phoenix, Tucson and the rest of Pima County, Mesa, Gilbert,
  Tempe, Scottsdale, Glendale, Peoria, Surprise, Buckeye, Avondale, Queen Creek, Flagstaff, Yuma, Prescott, Prescott Valley,
  Kingman, Casa Grande and more, plus unincorporated Maricopa, Pima, Yavapai, Coconino, Navajo and Cochise counties),
  listed in `data/zoning.json`.
- **Zoning at an address:** the address card shows the district (e.g. R1-6), what it allows in plain language, the usual
  minimum lot size the code implies, the state casita (ADU) and middle-housing rules that apply there, and a link to the
  zoning code.
- **Zoning codes:** every city profile and a new Zoning tab on districts and counties link to the zoning ordinance of
  each city, town and county (or the city's website and the Municode / American Legal libraries where no direct link was
  found), say whether a zoning map is available, and summarise the state housing laws: A.R.S. 9-461.18 (casitas in cities
  over 75,000), HB 2721 (middle housing, from January 1, 2026) and A.R.S. 11-810.01 (county casitas, from January 1, 2026).
- **Questions:** "Can I build a casita in Tempe?" and "What's the zoning at 123 Main St, Mesa?" are answered.
- Chandler, Goodyear, Lake Havasu City, Bullhead City, Apache Junction, Maricopa (city), Pinal County and others don't
  publish a zoning map service this map can read; they get code links only.

### Round 26: warning strip, saved-place alerts, 24-hour chart, earthquakes, snow and wind
- **Warning strip:** a district, county or congressional profile opens with a strip naming any weather warning, watch or
  advisory covering part of its counties; tap it for the Environment tab.
- **Saved-place alerts:** while the page is open it checks the National Weather Service every 15 minutes (and shortly
  after loading) for new warnings and watches at up to 10 saved places, and shows a message. My places check has
  "Check now" and an opt-in for browser notifications.
- **Next 24 hours** chart in the Environment tab: temperature line with the high and low marked, and hourly rain chances.
- **AZ 511** link for road closures, crashes, snow and dust, in the Environment tab.
- **Earthquakes** (Safety & services): magnitude 2.5+ in and near Arizona over 30 days from the USGS, colored by age.
- **Today's weather** adds "Snow on the ground", and wind-direction arrows when showing gusts.

### Round 30: layer sets, smoke and rivers at saved places, drought trend

- Map layers menu: **Quick sets** (Water, Air, Storms, Hazards) turn on a themed group in one tap; **Save current as My set** keeps your own; **All off** clears everything except boundaries.
- My places check lists saved places under satellite-mapped smoke, or within 5 miles of a river gauge near flood stage. The red dot on My places also lights for a flooding river within a mile.
- District profiles: a smoke note when a plume is over the area, and a week-by-week bar chart of the share in moderate drought or worse. `scripts/drought.py` now keeps the last 12 weekly maps in `data/drought_history.json`.

### Round 29: layers reorganized, smoke, district drought, river forecasts, moon, water summary

- Map layers regrouped: **Weather** (alerts, radar, high temperature, rain, UV), **Air & smoke** (air forecast, unhealthy-air days, smoke, pollen), **Water & drought** (streamflow, reservoirs, snowpack, drought, water providers), **Hazards & safety**, and **Energy**.
- **Wildfire smoke** layer from NOAA's Hazard Mapping System. `scripts/smoke.py` (workflow "Smoke map", twice a day) saves plumes near Arizona to `data/smoke.json`.
- Environment tab: the share of the district in each drought level this week, and the moon phase with the next full and new moon.
- Flood-stage gauges: the popup charts the last two days of river stage, the NWS forecast, and the action and flood stages.
- New tool **Water summary** (Tools > Weather & water): reservoirs, snowpack by basin, drought and river flood status on one printable page.

### Round 28: reservoirs, drought, flood stage, gauge charts, snowpack by basin, quakes this year, sun times

- **Reservoirs** map layer: water stored as a share of capacity (NRCS / Bureau of Reclamation daily reports), with the typical level for the date.
- **Drought** map layer from the U.S. Drought Monitor. `scripts/drought.py` (workflow "Drought map", Thursdays) clips the national map to Arizona into `data/drought.json`.
- Streamflow layer: gauges at or near flood stage are ringed (NOAA National Water Prediction Service), and each gauge's popup draws its last 30 days of daily flow.
- Snowpack legend sums stations by river basin (Little Colorado, Verde, Salt, Upper Gila).
- Earthquakes legend: "Past year list" with a magnitude filter (USGS catalog).
- My places check: sunrise and sunset at each saved place, and a choice of which weather alerts light the red dot.

### Round 27: streamflow, snowpack, nearby earthquakes, daylight, heat tips

- **Streamflow (live)** map layer: latest discharge at about 200 USGS stream gauges, sized and coloured by flow, with gauge height and a link to each gauge's history.
- **Snowpack** map layer: snow water at Arizona's NRCS SNOTEL stations as a share of the 1991-2020 median for the date.
- Environment tab: earthquakes of magnitude 2.5+ within 150 miles in the last 30 days, a daylight-through-the-year chart (computed in the browser), and extreme heat advice when the forecast reaches 110°F.
- Phones: a red dot on **My places** in the bottom bar while a weather warning or watch covers a saved place (checked every 15 minutes).

 alert areas, radar loop, weather rankings, saved-place weather
- **Weather alerts** (Weather & air): every active National Weather Service alert for Arizona drawn as its forecast
  zones (warnings solid, watches dashed, advisories purple), with the headline and instructions on click and a legend
  counting each kind. Refreshes every 15 minutes while on.
- **Radar loop:** "Play last 50 minutes" in the radar legend animates eleven 5-minute frames; "Stop" goes back to live.
- **Hottest, coldest and windiest places:** a link in the Today's weather legend ranks 91 cities by today's high,
  tonight's low and strongest gust.
- **My places check** adds each place's ZIP code (tap it for the ZIP card), today's high and low, rain chance, and flags
  for 110°F+ or freezing in the next three days (also in the CSV).
- **NOAA 3-month outlook** link under the climate normals.

### Round 24: radar, weather by high/low/gusts, ZIP outlines, sunrise, climate normals
- **Weather & air** is a new layer group (radar, today's weather, air quality forecast, unhealthy air days, UV, pollen,
  rain); Safety & services keeps fires, schools and crashes.
- **Weather radar:** NEXRAD composite tiles from the Iowa Environmental Mesonet, refreshed every five minutes.
- **Today's weather** (was Today's high temperature) has a picker: high today, low tonight, or strongest wind gust.
- **ZIP codes** (Boundaries & places): Census ZIP code outlines and numbers at city zoom; click one for its districts.
- **Environment tab:** sunrise, sunset and day length; and a "Climate normals, 1991–2020" table (high, low, rain,
  100°+ days and frost nights by month, ERA5 via Open-Meteo), loaded when opened.
- **My places check** adds tomorrow's worst forecast air quality hour for each place (also in the CSV).
- **ZIP census figures:** the new **ZIP census figures** workflow (`scripts/zip_acs.py`, monthly) saves American
  Community Survey 5-year income, age, home ownership, home value, rent and poverty for every Arizona ZIP code into
  `data/zip_acs.json`; the ZIP card shows them beside Arizona's. It needs the `CENSUS_API_KEY` secret (the Census API
  now refuses requests without a key).

### Round 23: ZIP codes, recent tools, freezes, monsoon, high temperatures, air forecast, fire perimeters
- **ZIP codes:** type an Arizona ZIP code in search for "ZIP code 85004": its 2020 population and homes, and the
  legislative and congressional districts, county and cities it covers with each one's share of the area (Census ZIP
  code tabulation areas). The ZIP outline is drawn on the map; tap a district to open it.
- **Recent tools:** the last four tools you opened appear as chips at the top of the Tools menu.
- **Freeze warnings** in the Environment tab for nights at or below 32°F in the next four days, with plant, pipe and pet
  steps (a "hard freeze" at 28°F or below).
- **Monsoon rain** in the Environment tab: this season (June 15 to September 30) against each of the ten seasons before,
  as a bar chart, from ERA5 reanalysis via Open-Meteo.
- **Today's high temperature** and **Air quality forecast** (worst hour of today and tomorrow, following the district
  level) map layers under Safety & services.
- **Wildfire perimeters:** the Active wildfires layer also draws current fire perimeters from the National Interagency
  Fire Center when Arizona has any.

### Tools menu in sections
- The 37 tools are grouped into six collapsible sections: **Elections & voting**, **Follow & stay informed**,
  **My places & notes**, **Zoning & land**, **Maps & sharing**, and **Help, data & settings**, each with a count.
  Elections & voting and My places & notes start open; whichever sections you open or close are remembered on this
  device.
- A **Find a tool** box at the top filters every section as you type (Enter opens the first match, Escape clears it).
- The menu scrolls within the screen on desktop; on phones it stays a bottom sheet. Section names follow the
  English/Spanish switch. A tool added later without a section lands in a "More" section automatically.

### Round 21: recent searches, rain, heat-and-air days, air days by county, haptics
- **Recent searches:** the search box lists the last five addresses you looked up (kept on this device), with a
  "Clear recent searches" item.
- **Rain, last 30 days** (Map layers › Safety & services): total rain for 91 cities, with wet days and the wettest day
  on hover. One Open-Meteo request.
- **Heat and unhealthy air on the same day:** the Environment tab warns when the next two days bring 105°F or more and an
  air quality index over 100 together, with advice for people at higher risk.
- **Unhealthy air days follow the level:** the layer shows legislative districts, congressional districts or counties,
  whichever is selected; tapping one opens its Environment tab.
- **A light vibration** on Android phones when you save a place, use the bottom bar or swipe tabs (off with Less motion).
- The phone share sheet for links already existed, so no change there.

### Round 20: phone tab bar, swipes, locate, UV and air-days layers, dust warnings, pollen history
- **Bottom tab bar on phones:** Map (lowers the panel), Search, Layers, Tools and My places. Tools and Layers leave the
  header on phones, so the header is about 195 px on a 390 px phone.
- **Swipe between profile tabs** left and right on phones (tables, charts and the tab row itself still scroll normally).
- **Locate button** on the map (all screens): finds you and opens your districts.
- **Easier tapping:** on touch screens, district shapes, lines and dots accept taps up to 8 px away.
- **UV index today** (Map layers › Safety & services): today's peak UV for 91 cities, colored on the World Health
  Organization scale, with sun advice at 8+. One Open-Meteo request.
- **Unhealthy air days (90 days)** (same group): each legislative district's count of days with any hour at 101+ on the
  EPA scale, modeled; tap a district to open its Environment tab.
- **Dust storm warnings** in the Environment tab come first, with ADOT's “Pull Aside, Stay Alive” driving steps.
- **Pollen history:** the Pollen workflow also keeps a rolling year in `data/pollen_history.json`; once a week of
  history exists, the Environment tab shows a 30-day strip.

### Mobile layout pass
- **Compact header on phones:** the title shares a row with icon-only Home, theme and Share buttons; ES/EN, Tools and
  Layers sit on the next row; the district level, colour and search follow. About 234 px tall on a 390 px phone
  (was about 600 px). Phones held sideways get a two-row header (about 110 px).
- **Map layers and Tools open as bottom sheets** that fit the screen instead of dropdowns running off the right edge.
- **Dialogs are full screen on phones**, with a fixed ✕ in the corner and the action buttons in one swipeable row;
  wide tables scroll sideways instead of breaking words; card text is a consistent 14 px.
- **Panel buttons** (note, compare, print, hide) fit on one row; search and form fields use 16 px text so iPhones
  don't zoom in when you tap them; the zoom buttons are hidden on touch screens (pinch to zoom).
- Desktop and tablet layouts are unchanged.

### Round 19: air history, pollen on the map, places export
- **Air quality, last 90 days (Environment tab):** a strip of each day's worst hour on the EPA scale, the number of days
  at 101+ (unhealthy for sensitive groups or worse) and 151+, moderate days, the worst day, and heavy-dust days. Modeled
  (Copernicus via Open-Meteo), with a pointer to ADEQ and AirNow for official counts.
- **Pollen today (map layer, Safety & services):** each city and county center colored by today's highest pollen level,
  with tree, grass and weed levels and the top plants on hover. Shows once the Pollen workflow has run with its key.
- **My places check:** a pollen column (⚠ at high or very high) and a CSV download.
- **Pima County shallow groundwater areas** in "What can I build here?".
- Repeated airport zones from the city and county maps are merged in "What can I build here?".

### Round 18: pollen, my places check, fissure distance, Pima airport and conservation lands
- **Pollen (Environment tab):** a 3-day tree, grass and weed pollen forecast (Universal Pollen Index, 0 none to 5 very
  high) and the plants in season, for the nearest city or county center. The new **Pollen** workflow
  (`scripts/pollen.py`, daily at 4:37 AM Arizona time) fetches Google's Pollen API for 91 cities and 15 county centers
  into `data/pollen.json`. It needs a `GOOGLE_POLLEN_KEY` repository secret (a Google Cloud API key with the Pollen API
  enabled); without one it does nothing and the tab leaves pollen out. Open-Meteo, used for air quality, only forecasts
  pollen for Europe.
- **My places check:** Tools › My places check lists every saved place's zoning, flood risk, ground hazards and zoning
  cases within a mile, with a link to each full card.
- **Earth fissure distance:** "What can I build here?" gives the distance to the nearest mapped fissure.
- **Building activity nearby:** for Phoenix addresses, permits issued within a quarter mile in the last year, by kind.
- **Pima County:** airport height, land use and noise zones as overlays, and the Conservation Lands System categories
  (Sonoran Desert Conservation Plan) in "What can I build here?".
- **Print a comparison:** the two-place comparison has a Print button.

### Round 17: fissure lines, permits on the lot, nearby cases, comparing two places
- **Earth fissures:** Map layers › Land use & zoning › Earth fissures draws continuous (solid) and discontinuous (dashed)
  fissures from the Maricopa County and Pinal County maps at city zoom.
- **Permits on the lot:** for Phoenix addresses, "What can I build here?" lists City of Phoenix permits issued on the lot
  in the last five years.
- **Nearby zoning cases:** zoning cases within half a mile from the last three years (in review from the last five).
- **More water and plan coverage:** Pima County's water provider map (every provider except Tucson Water, so other spots
  read "Tucson Water or a private well"), and the Mohave County General Plan's land use for unincorporated Mohave.
- **Compare two places:** "Compare…" in "What can I build here?" puts it side by side with a saved place.

### Round 16: ground, water, value, and two more cities' zoning
- **Ground hazards:** "What can I build here?" flags mapped earth fissures within about 250 m and steep slopes of 15% or
  more (Maricopa County and Pinal County maps), and ADWR's land subsidence areas statewide (also drawn in the overlay
  layer), with what each means for building.
- **Water:** the water provider (ADWR service areas in Maricopa County, Pinal County's provider map) and the
  groundwater basin or Active Management Area, with a plain note on assured or adequate water supply rules.
- **FEMA map changes:** letters of map amendment or revision on record within about 60 m, with case numbers.
- **Value and sale:** the assessor's full cash value (Maricopa and Pima) and the last recorded sale price and date
  (Maricopa), with a note that the assessor's value is for taxes. Still no owner names.
- **Zoning for Lake Havasu City and Bullhead City** from Mohave County's map server: on the zoning layer, at addresses,
  and in the zoning breakdown and comparison.

### Round 15: flood zones, lot lines, subdivisions, shareable lookups
- **Flood zones (FEMA):** Map layers › Land use & zoning › Flood zones draws FEMA's National Flood Hazard Layer statewide
  at neighbourhood zoom: regulatory floodways, high-risk (1% a year) and moderate-risk (0.2% a year) areas. "What can I
  build here?" adds the flood zone, what it means for insurance and building, and any base flood elevation.
- **Lot lines:** Map layers › Land use & zoning › Lot lines draws parcel outlines from the Maricopa County Assessor and
  Pima County parcel maps at street zoom (the map can zoom closer while it's on). Hover a lot for its parcel number, size,
  year built and subdivision; owner names are never shown.
- **Subdivision and HOA reminder:** "What can I build here?" names the subdivision (Maricopa, Pima and Yavapai, with a
  link to Yavapai's recorded plat) and reminds that HOA rules and CC&Rs can be stricter than zoning.
- **Shareable lookups:** "Copy link" makes a `#build~lat,lon,label` link that opens the address and its "What can I
  build here?" card.
- Lot size for Pinal, Yavapai, Coconino, Mohave and Cochise was checked and left out: their public parcel maps either
  returned nothing at test addresses or reported areas in units that couldn't be confirmed.

### Round 14: lots, military and airport areas, walking tours
- **The lot:** "What can I build here?" now shows the lot's size, year built and parcel number from the Maricopa County
  Assessor or Pima County parcel maps (no owner names), and for single-family and rural districts compares it with the
  district's minimum lot size: whether it meets it, is an older smaller lot, or is big enough on paper to split.
- **Military base and airport areas:** the overlay layer adds Luke AFB, its Auxiliary Field 1 and Gila Bend vicinity,
  noise contours and accident potential zones, Phoenix-Mesa Gateway's planning area and noise contours (Maricopa County),
  and Davis-Monthan AFB's vicinity, noise and accident zones and approach corridors (Tucson, Pima County). "What can I
  build here?" flags them, since state casita law lets cities and counties restrict casitas there.
- **Character areas:** Tempe, Gilbert and Surprise general plan character areas as dashed outlines.
- **Historic walking tours:** when a Historic places search finds buildings within a few miles of each other, "Walking
  tour" orders up to 25 into a walk, draws it with numbered stops, links walking directions for the first 10 and prints.
- **Save to notes:** "What can I build here?" can be saved to My notes and shows as a pin on the notes map.
- **Rezoning alerts map:** "Show all on the map" rings every alert case and zooms to them.
- **Printed pages in Spanish:** printed sheets follow the language switch (heading, date and page language).
- The weekly zoning check covers 39 overlay sources and both parcel maps.

### Round 13: what can I build here, historic places, permit trends, zoning comparisons
- **What can I build here?** The address card's zoning section has a "What can I build here?" button. It gathers, for that
  spot, the zoning district and a plain summary of what it is generally for, any overlay districts, the general plan's
  future land use (and whether it differs from today's zoning), zoning cases on record, and state casita and duplex law,
  with a Print button for a one-page sheet.
- **Overlays in more cities:** historic districts in Mesa, Tempe and Casa Grande (Evergreen), Peoria's specific and
  redevelopment plans, Buckeye's zoning overlay and downtown incentive districts, and Surprise's rural residential overlay;
  historic buildings in Mesa, Flagstaff and Yuma appear as dots. 22 sources in all.
- **Historic places:** Tools › Historic places searches about 1,950 historic districts and buildings in 7 cities by name,
  street or district and shows any on the map with its description.
- **Permit trends:** Tools › Permit trends charts Phoenix permits issued each month for two years (all permits, new
  buildings, solar and batteries), for the whole city or the area on screen, with a table and CSV. The note warns that
  the city's map can lag by months, so a recent drop may be a reporting delay.
- **Compare zoning:** Tools › Compare zoning (or "Compare…" in a city's zoning breakdown) puts two or three cities'
  shares of each kind of zoning side by side, with a CSV.

### Round 12: overlays, permits, zoning tables and rezoning alerts
- **Overlay districts:** Map layers › Land use & zoning › Overlay districts outlines historic preservation districts and
  properties, neighborhood preservation zones, hillside protection, infill incentive districts and special planning
  districts or overlays (Phoenix and Tucson publish these). Clicking one explains in plain words what it changes, and
  for Phoenix says whether its rules are binding or only a policy guide.
- **Building permits:** permits issued in the last 12 months (City of Phoenix, the only Arizona city that publishes them
  as a map service) appear as dots at street zoom: new homes, new commercial and industrial buildings, additions and
  remodels, solar and batteries, and other work. Hover a dot for the scope, address, date and contractor.
- **Zoning breakdown:** a city's or county's Zoning section has "Zoning breakdown (table)": the share and acres of land
  in each kind of district and the 25 largest districts, with a CSV download. It works where the zoning map reports
  areas (every source except Phoenix and Scottsdale).
- **Rezoning alerts:** Tools › Rezoning alerts lists zoning cases filed or decided in the last four months, or in review
  from the last two years, within a mile of saved places or in cities you watch ("🔕 Watch rezonings here" in a city's
  Zoning section). New cases add to the Tools badge; checked at most every 12 hours on this device.
- **Hearing dates:** not added. Phoenix and Tucson post hearing agendas as PDFs and calendar pages with no data feed,
  so the case links go to each case's own page, which lists its hearings.
- The weekly zoning check also covers the overlay and permit services.

### Round 11: zoning add-ons
- **Future land use (general plans):** Map layers › Land use & zoning › Future land use draws what each general plan
  intends for the land (dashed outlines in the zoning colours), from the AZGeo Sun Cloud compilation of general plans
  (Phoenix-area cities, Tucson, Pima County and others). The address card adds the planned use and flags when it differs
  from today's zoning.
- **Rezoning cases:** pending and last-three-years zoning cases from Phoenix (proposed zoning), Tucson, Gilbert and
  unincorporated Maricopa County, coloured in review / approved / denied or withdrawn, with case numbers, requested
  zoning and links; the address card lists any case on that spot.
- **Colour by homes allowed:** the zoning legend can switch to show where state law guarantees casitas (cities over
  75,000 and county land), where towns set their own rules, where apartments are allowed and where homes aren't.
- **Streets underneath:** turning zoning on also turns on the street basemap (and off again with it).
- **Weekly check:** `.github/workflows/zoning.yml` runs `scripts/zoning_check.py` every Monday and writes
  `data/zoning_status.json`; the map skips any zoning service that stopped answering and says so.
- **Rank summary:** "Copy summary" in the Rank table copies a short written summary (top three, bottom three, middle
  value) with a link to that ranking.
- **Representatives in Spanish, and for all saved places:** the representatives card has an Español / English switch
  (remembered on this device), legislators' azleg.gov profiles, county and city website links, and a county board agenda
  search. "Who represents my saved places" (in the search box list) prints one page for every saved place.
- **Turnout by precinct:** `data/precinct_results.json` also carries ballots cast and registered voters per precinct;
  the precinct layer's "Colour by" menu switches between the 2026 governor race and turnout.
- **Full-day timetable:** the bus stop card's "Full day timetable" opens every scheduled departure at that stop for
  weekdays, Saturday and Sunday, grouped by route and hour, ready to print or save as a PDF.
- **City profiles:** a "Show on map" row near the top switches each section's map layers on and off.
- **Next departures for smaller agencies:** `scripts/departures.py` now covers every agency in `schedules.py`
  (`data/departures/index.json` lists them); expired timetables are labeled in the stop card.
- **Cooling sites:** "Open now only" under the cooling layer hides places that are closed at this moment.
- **Saved places** can be copied as a link (open it on another device to add them there), downloaded as a file and
  imported again.
- **Broadband:** `.github/workflows/broadband.yml` runs `scripts/broadband.py` monthly. It reads the Arizona state
  broadband map (ConnectAllAZ): every home and business classed as served (100/20 Mbps+), underserved or unserved,
  as hexagons for the map and added up by district, county and city; FCC technology mix by census tract; and BEAD
  grant project areas. Writes `data/broadband.json`.
- **Heat:** `.github/workflows/heat.yml` runs `scripts/heat.py` monthly: ADHS heat death and heat-illness ER reports
  (statewide and by county), heat-illness ER visits for each ADHS community area, FEMA heat-wave risk added up by
  district, and cooling centers and water stations (ADHS Heat Preparedness Network, MAG Heat Relief Network).
  Writes `data/heat.json`.
- **Commuting:** `.github/workflows/commute.yml` runs `scripts/commute.py` monthly (the ACS updates each December):
  how people get to work and how long it takes, from Census ACS 5-year tables B08301 and B08303 via Esri Living Atlas
  (no API key), by county, district and city. Writes `data/commute.json`.
- **Taxes:** `.github/workflows/taxes.yml` runs `scripts/taxes.py` monthly: IRS Statistics of Income individual income
  tax data (Form 1040, newest tax year) and the Arizona Department of Revenue's sales tax (TPT) rate table. Counties come
  straight from the IRS county file. The IRS's own congressional district file uses the pre-2022 districts, so
  legislative and congressional districts and cities are built from the IRS ZIP code file, splitting each ZIP between
  areas by 2020 Census block population (TIGERweb). Each area records the share of its residents the IRS figures cover
  (the IRS doesn't publish small or mostly P.O.-box ZIP codes); areas under 50% are shown as not published.
  The same job adds IRS trends back to tax year 2018; property tax from the ADOR State and County Abstract of the
  Assessment Roll (county average rates and limited values for every county, city and school district) and Maricopa
  County's adopted levies and rates (every jurisdiction, used for the combined rate at a Maricopa County address, with
  school districts looked up live from the Census geocoder); and city sales tax collections by fiscal year (ADOR figures
  compiled by NAU's Arizona Hospitality Research and Resource Center). Pima County rates (county-wide, college, Tucson,
  South Tucson and every school district) come from the statistical section of Pima County's annual financial report on
  the Auditor General's site, because the county posts no current levy report; update `PIMA_ACFR` in the script if the
  Auditor General's page doesn't link a newer one. Fire district rates for unincorporated Maricopa County addresses are
  matched to the Arizona Department of Forestry and Fire Management's fire service areas, looked up live. CPI-U annual
  averages (BLS) adjust dollar trends for inflation. Writes `data/taxes.json`.
- **Hand-entered property tax rates:** counties that publish no machine-readable rate list (Pinal, Yavapai and the
  rest) and Pima County fire districts can be filled in from the county's own rate sheet in
  `data/property_rates_extra.csv`, one row per rate: `county,kind,name,primary,secondary,tax_year,source`, where
  `kind` is `countywide`, `college`, `city`, `school` or `fire` and rates are per $100 of assessed value. School and
  fire names only need to match the Census school district name or the state fire district name loosely (for example
  `Florence Unified` or `Golder Ranch Fire District`). The next run of the Taxes workflow picks them up, and addresses
  in that county then get the exact combined rate.
- **Local news:** `.github/workflows/news.yml` runs `scripts/news.py` three times a day. For each legislative district
  (its legislators), congressional district (its representative) and county, it searches Google News and GDELT and
  matches Arizona newsroom RSS feeds by name, keeping headlines, outlets, dates and links in `data/news.json`.
- **City profiles:** click a city name on the map (or search for it) for its population, area, districts,
  legislators, Capitol hearings and council meetings. `scripts/cities.py` builds `data/city_info.json` (area and
  meeting links); `scripts/council.py` reads upcoming meetings from the public Legistar API for cities that use it
  (Phoenix and Mesa, plus any other Arizona city it can confirm) into `data/council_meetings.json`, in the same workflow.
- **Local government meetings:** `data/localgov.json` lists the official website of every county, city and town.
  On Mondays the workflow also runs `scripts/check_links.py` and reports websites that stopped answering in its log.

## Data API

All of the map's data is also published as a free, read-only JSON API at
`https://mochimunching.github.io/az-district-map/api/v1/`. See the docs page at
[`/api/`](https://mochimunching.github.io/az-district-map/api/) for every endpoint and examples.
After updating any data file, run `python3 scripts/api.py` to regenerate the API, then commit `api/`.

## Why host it on GitHub Pages

The **Street basemap** toggle loads OpenStreetMap tiles. The Claude artifact viewer blocks outside images, so the toggle can't work there. On GitHub Pages it works with no changes.

## Publish on GitHub Pages

1. Create a new **public** repository on GitHub, e.g. `az-district-map`. Leave "Add a README" unchecked.
2. Push this folder. From a terminal in this folder:

   ```bash
   git init
   git add -A
   git commit -m "Arizona district map"
   git branch -M main
   git remote add origin https://github.com/MochiMunching/az-district-map.git
   git push -u origin main
   ```

   If you don't want to use the command line, you can drag the folder's contents into the new repo's **Add file → Upload files** page instead. Include the `data` folder.
3. In the repo go to **Settings → Pages**. Under **Source** choose **Deploy from a branch**, set the branch to `main` and the folder to `/ (root)`, then **Save**.
4. After a minute or two the site is live at `https://mochimunching.github.io/az-district-map/`.

Turn on **Street basemap** in the layer row to see the streets. District fills turn more see-through so the streets show through.

## Files

| Path | What it is |
|---|---|
| `index.html` | The map page (Leaflet CSS inlined) |
| `leaflet.js` | Leaflet 1.9.4, bundled locally |
| `data/ld.json`, `data/cd.json` | Legislative / congressional districts with all district data |
| `data/co.json` | Counties as a clickable level: population, overlapping districts, cities, tribal lands |
| `data/counties.json`, `cities.json`, `tribal.json`, `states.json` | Context layers |
| `data/elections.json` | Election results by district and county |
| `data/econ.json` | Economy layer: taxpayer/employer lists and facilities, with sources |
| `data/meta.json` | Data dates |
| `scripts/build.py` | Rebuilds the district and context layers from the IRC KMZ files and the legislature-directory repo data |
| `scripts/econ.py` | Rebuilds `econ.json`. Edit the lists when new ACFRs come out |
| `scripts/elections.py` | Rebuilds `elections.json` from OpenElections precinct results |
| `scripts/county.py` | Rebuilds `co.json` (run after `build.py`) |
| `scripts/states.py` | Rebuilds `states.json` |
| `scripts/hearings.py` | Builds `data/hearings.json` from azleg.gov agendas (runs on GitHub) |
| `scripts/population.py` | Downloads the newest Census population estimates (runs on GitHub) |
| `scripts/city_trends.py` | Builds `data/city_trends.json` for the city charts (runs on GitHub) |
| `scripts/city_economy.py` | Builds `data/city_economy.json`: jobs by industry and job hubs (runs on GitHub) |
| `scripts/bills.py` | Bills, sponsors and floor votes for each legislator from Open States (runs on GitHub) |
| `scripts/transport.py` | Airports, transit, rail, Amtrak and traffic volumes (runs on GitHub) |
| `scripts/schedules.py` | Route schedule summaries from the Valley Metro and Sun Tran GTFS feeds (runs on GitHub) |
| `scripts/local_districts.py` | County supervisor and city council district boundaries (runs on GitHub) |
| `scripts/broadband.py` | Broadband coverage by area and district (runs on GitHub) |
| `scripts/heat.py` | Heat deaths, ER visits, heat-wave risk and cooling centers (runs on GitHub) |
| `scripts/commute.py` | Commuting mode and travel time by area (runs on GitHub) |
| `scripts/taxes.py` | IRS income tax statistics and sales tax rates by area (runs on GitHub) |
| `scripts/news.py` | Collects local headlines for districts and counties (runs on GitHub) |
| `scripts/cities.py` | Builds `data/city_info.json`: city areas and council meeting links |
| `scripts/council.py` | Reads upcoming council meetings from Legistar (runs on GitHub) |
| `scripts/check_links.py` | Reports city and county websites that stopped answering |
| `scripts/api.py` | Regenerates the JSON API in `api/v1/` from the files in `data/` |
| `api/` | The JSON API and its docs page |
| `.nojekyll` | Tells GitHub Pages to serve files as-is |

## Updating the data

- **Legislators / members-elect:** run `scripts/build.py` against a fresh copy of the `az-legislature-directory` repo's `data/` folder. Paths are set at the top of the script.
- **Economy:** edit the lists in `scripts/econ.py`, run it, and commit the new `data/econ.json`.

## Data sources

- **Boundaries, population, demographics and competitiveness:** Arizona Independent Redistricting Commission, Approved Official Maps (2022).
- **Legislators:** azleg.gov roster.
- **Cities:** AZ State Land Dept incorporated boundaries (2017).
- **Tribal lands:** AZ State Land Dept land ownership (2015).
- **Counties and state outlines:** Natural Earth.
- **County population:** 2020 Census.
- **Election results:** OpenElections precinct results from the counties' official canvasses.
- **Economy:** county and city Annual Comprehensive Financial Reports, FY2023–FY2025. Each list links to its report.
- **Street basemap:** © OpenStreetMap contributors.
