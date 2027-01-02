# Data pipelines

[← Back to the README](../README.md)

How each dataset is collected, which script builds it, and what to do by hand when a source blocks automated downloads. The README has the [schedule for every workflow](../README.md#automated-updates).
Run any workflow by hand from the repository's **Actions** tab → the workflow → **Run workflow**.

## Contents

- [Legislature and local government](#legislature-and-local-government)
- [Elections](#elections)
- [Population, economy and housing](#population-economy-and-housing)
- [Schools, health and safety](#schools-health-and-safety)
- [Water, energy and environment](#water-energy-and-environment)
- [Transportation, commuting and internet](#transportation-commuting-and-internet)

## Legislature and local government

- **Capitol hearings:** `.github/workflows/hearings.yml` runs `scripts/hearings.py` twice a day on GitHub's servers.
  It reads the committee agendas on azleg.gov, opens each agenda PDF, and ties the hearing to the districts of the
  legislators listed as members. Results go to `data/hearings.json` and show in each legislative district's panel.
  Run it by hand from the repo's **Actions** tab → **Capitol hearings** → **Run workflow**.
- **Bills and votes:** `.github/workflows/bills.yml` runs `scripts/bills.py` every Monday. It reads every bill in the
  57th Legislature (2025-26) from the Open States API, with sponsors, status (introduced, passed, became law, vetoed)
  and every House and Senate floor roll call, into `data/bills.json`. Each legislative district's "Bills & votes" tab shows
  its members' bills, key votes, every floor vote (searchable) and voting stats. **Setup:** get a free API key at
  https://open.pluralpolicy.com/accounts/profile/ and save it as the repository secret `OPENSTATES_API_KEY`
  (Settings → Secrets and variables → Actions → New repository secret), then run "Bills and votes" from the Actions tab.
- **Local government meetings:** `data/localgov.json` lists the official website of every county, city and town.
  On Mondays the workflow also runs `scripts/check_links.py` and reports websites that stopped answering in its log.
- **Local news:** `.github/workflows/news.yml` runs `scripts/news.py` three times a day. For each legislative district
  (its legislators), congressional district (its representative) and county, it searches Google News and GDELT and
  matches Arizona newsroom RSS feeds by name, keeping headlines, outlets, dates and links in `data/news.json`.
- **Officeholders kept by hand:** `data/officeholders.csv` lists officeholders the county and city maps don't carry
  (Maricopa supervisors; Phoenix, Glendale and some Mesa council members). Edit it on GitHub after an election: one row
  per seat with `county,kind,city,district,name,phone,link,as_of,source` (`kind` is `sup` or `council`; `district` is
  the number, or the name for Glendale and Peoria). Names from a county's own map take priority.

## Elections

- **Precinct results:** `scripts/precinct_results.py` matches the 2026 general election precinct results (OpenElections,
  from county canvasses) to the precinct map and writes `data/precinct_results.json`: governor, attorney general and
  secretary of state by precinct. The precinct layer can be coloured by the governor race, and the address card shows
  the precinct's results.
- **Every 2026 race and the 2024 shift by precinct:** `scripts/precinct_results.py` now also carries State Treasurer,
  Superintendent, Mine Inspector, Corporation Commission, all eight propositions (Yes/No), and the 2024 presidential
  result matched by precinct name, so the precinct layer can colour by any of them or by the shift since 2024 (left grey
  where the precinct's registered voters changed by more than a third, a sign its boundary changed).
- **Turnout by district:** `scripts/turnout.py` adds up 2026 ballots cast and registered voters by legislative district,
  congressional district and county (precincts placed by their own State Senate and U.S. House rows) into
  `data/turnout.json`. "Turnout 2026" is a colour option, and each profile's election section shows the turnout,
  each race's margin and its shift compared with the 2024 presidential margin.
- **Turnout over time:** `scripts/turnout.py` now covers 2022, 2024 and 2026 (`data/turnout.json` → `years`), with a
  coverage share for each figure; figures missing many precincts are hidden (Maricopa and La Paz in 2022 and Pinal in
  2024 have no turnout counts in the county files). Profiles show all three years; the Rank table has turnout 2026,
  turnout 2024, turnout change 2022→2026 and the 2024→2026 shift; "Shift since 2024" is also a colour option.
- **Turnout by precinct:** `data/precinct_results.json` also carries ballots cast and registered voters per precinct;
  the precinct layer's "Colour by" menu switches between the 2026 governor race and turnout.
- **Voter registration by party:** `scripts/registration.py` reads the Secretary of State's newest state voter
  registration report (its CSV) into `data/registration.json`: active voters by party for every county, legislative and
  congressional district. Profiles, the printed fact sheet, a "Voter registration by party" colour and four Rank measures
  use it.
- **Registration over time:** `scripts/registration.py` also reads the 2022, 2024 and 2026 general election reports
  (`years` in `data/registration.json`); profiles show the Republican-minus-Democratic registration edge at each, and the
  Rank table has its change since 2022.
- **Ballot measures by district:** `scripts/measures.py` adds up the 2026 propositions' Yes and No votes by legislative
  district, congressional district and county (`data/measures.json`, every county). Profiles list each measure's Yes
  share there and statewide and whether it passed; the Rank table has a Yes-share measure for each proposition.
- **City election results:** `scripts/city_results.py` adds up the precinct results inside each city's limits
  (precinct centres; 45 cities in the ten counties with precinct maps) into `data/city_results.json`. City profiles
  show every 2026 race, the ballot measures, turnout and the shift since 2024; the Rank table can rank cities by them.
- **City results by where people live:** `scripts/city_results.py` now splits each precinct's votes between cities by
  the 2020 Census population of the blocks inside each city (TIGERweb), so towns inside large rural precincts get their
  own share (72 cities and towns). If the Census service is down it falls back to precinct centres.
- **Voting precincts:** `scripts/local_districts.py` also writes `data/precincts.json` from the precinct maps of Maricopa,
  Pima, Yavapai, Coconino, Navajo, Mohave, Cochise, Gila, Greenlee and Graham counties. It feeds the address card, the
  address comparison and the "Voting precincts" layer. Supervisor and council officeholder names are shown where the
  county's or city's own map lists them (Pima, Pinal, Yavapai, Coconino, Cochise supervisors; Tucson council), labeled
  as such, since those maps can lag behind elections.

## Population, economy and housing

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

## Schools, health and safety

- **Schools:** the monthly housing job also runs `scripts/schools.py`: every public and charter school and school
  district from the NCES Common Core of Data (via the Urban Institute's Education Data API), Census school district
  boundaries to find which districts serve each place, and Arizona A-F letter grades (`data/schools.json`). The State
  Board of Education's site blocks GitHub's servers, so each fall download the newest "A-F Letter Grades" spreadsheet
  from https://azsbe.az.gov/parents/a-f-school-letter-grades and commit it as `data/letter_grades.xlsx`.
- **Health and safety:** the monthly housing job also runs `scripts/safety_health.py`: every fatal traffic crash from
  the newest five years of NHTSA FARS data, placed in its district, county and city (and a "Fatal crashes" map layer
  for the newest year), and CDC PLACES health estimates for adults by county, city and census tract, averaged up to
  each district by tract population (`data/safety_health.json`). Shown in each profile's Health & safety tab.
- **Heat:** `.github/workflows/heat.yml` runs `scripts/heat.py` monthly: ADHS heat death and heat-illness ER reports
  (statewide and by county), heat-illness ER visits for each ADHS community area, FEMA heat-wave risk added up by
  district, and cooling centers and water stations (ADHS Heat Preparedness Network, MAG Heat Relief Network).
  Writes `data/heat.json`.

## Water, energy and environment

- **Water:** `.github/workflows/water.yml` runs `scripts/water.py` every Friday: Arizona Department of Water Resources
  groundwater Active Management Areas and Irrigation Non-Expansion Areas (with the share of each district, county and
  city inside them, and a "Groundwater areas" map layer), Lake Mead and Lake Powell elevations from Reclamation, and
  drought by county from the U.S. Drought Monitor (`data/water.json`). The Colorado River operating rules are a short
  hand-written summary in the script (`COLORADO`), to update each August when Reclamation sets the next period.
- **Energy and water use:** `.github/workflows/energy.yml` runs monthly. `scripts/energy.py` builds `data/energy.json`:
  electric utilities and their ownership, customers, sales and prices (EIA Form 861), service areas (HIFLD outlines,
  trimmed to the counties EIA lists; county-level outlines are listed but not given an area share), power plants and
  the fuel mix of the plants each utility owns (EIA Forms 860 and 923), household energy spending (DOE LEAD) and the
  largest fuel-burning facilities (EPA GHGRP). `scripts/water_use.py` builds `data/water_use.json` from ADWR's AMA
  supply and demand data, USGS irrigation estimates and EIA power plant cooling water. ADWR's site blocks GitHub's
  servers, so each year download the newest "AMA Annual Supply and Demand" data from ADWR and commit it as
  `data/ama_supply_demand.csv`.
- **Environment (live):** each profile's Environment tab and each city profile load current conditions straight from
  free public services when opened, with no workflow or key: air quality index and a 4-day weather and heat outlook from
  Open-Meteo, National Weather Service alerts for the area's counties (heat, wind, dust, flood, fire weather), and active
  wildfires from the National Interagency Fire Center, which also feed the live "Active wildfires" map layer.

## Transportation, commuting and internet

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
- **More from the same files:** "County supervisor districts" and "City council districts" are also map layers.
  The schedules cover Valley Metro and Sun Tran directly plus a dozen smaller systems (Yuma, Flagstaff Mountain Line,
  Bullhead City, Cottonwood, Kingman, Coolidge, Bisbee, Sedona Shuttle, Show Low, Douglas and others) through the
  Mobility Database's copies of their feeds; when an agency's newest feed has expired, the route card says so.
- **Next departures:** `scripts/departures.py` (same monthly workflow) turns the Valley Metro and Sun Tran timetables
  into `data/departures/vm.json` and `st.json`. Clicking a bus stop or rail station shows the next scheduled departures
  for the next three hours, by route and direction, for a typical weekday, Saturday or Sunday (holidays and delays
  aren't included). The files load only when a stop is clicked.
- **Next departures for smaller agencies:** `scripts/departures.py` now covers every agency in `schedules.py`
  (`data/departures/index.json` lists them); expired timetables are labeled in the stop card.
- **Commuting:** `.github/workflows/commute.yml` runs `scripts/commute.py` monthly (the ACS updates each December):
  how people get to work and how long it takes, from Census ACS 5-year tables B08301 and B08303 via Esri Living Atlas
  (no API key), by county, district and city. Writes `data/commute.json`.
- **Broadband:** `.github/workflows/broadband.yml` runs `scripts/broadband.py` monthly. It reads the Arizona state
  broadband map (ConnectAllAZ): every home and business classed as served (100/20 Mbps+), underserved or unserved,
  as hexagons for the map and added up by district, county and city; FCC technology mix by census tract; and BEAD
  grant project areas. Writes `data/broadband.json`.

## The national map

`.github/workflows/us.yml` runs `scripts/us/build.py` on the 9th of each month (weekly in January), then `scripts/us/check.py`. Nothing is saved if a check fails. No source needs a key.

How it stays fast with more than 20,000 shapes:

| Part | File | When it's read |
|---|---|---|
| Outlines | `us/tiles/<level>.pmtiles` | A few kilobytes at a time, for the part of the map in view. Largest single tile: 66 KB |
| Names, centers, extents | `us/data/<level>/index.json` | When a level is opened |
| One statistic, every place | `us/data/<level>/<statistic>.bin` (32-bit floats in row order) | When it colors the map or is ranked |
| One state's places, every statistic | `us/data/<level>/rows/<ST>.json` | When a place is opened |
| Seat holders | `us/data/members/<ST>.json` | When a place is opened |

- **Tiles hold no data,** only a row number. New statistics never touch the outlines, and the large tile files are rewritten only when a line moves (`tiles/made-from.json` keeps their fingerprints).
- **The page** has three parts: `store.js` reads files once each, `view.js` draws the map with MapLibre GL, `app.js` runs the panels. `view.js` keeps at most three levels in memory.
- **To add a statistic,** add it to `CATALOG` in `scripts/states/stats.py` or fill it in `scripts/us/build.py`. **To add a level,** add a line to `LEVELS` in `scripts/us/common.py` and its outlines in `shapes.py`.
- **New lines.** Block-group centers are placed in today's districts and in the ones the Census survey uses. Where a state's lines have moved, its districts are added up from census tracts: usually within 0.4% on income, 1.1% at worst, on districts that didn't move. Sitting members aren't shown on new lines until the new terms begin.
- **2024 vote** by county comes from a public compilation of county results, checked against the certified totals of the 13 Western states. Alaska reports none by borough, and there's no national figure by district.
- **Not covered:** monthly unemployment by county (the source blocks automated downloads, so counties show the five-year figure), New Hampshire's floterial districts, Puerto Rico and the other territories.

## Other states

`.github/workflows/states.yml` runs `scripts/states/build.py` on the 6th of each month (and four more times in January, as new terms begin), then `scripts/states/check.py`. Nothing is saved if a check fails.
Files go to `states/<state>/data/`. None of the sources needs a key.

| What | Source |
|---|---|
| Boundaries | Census TIGER/Line 2026, clipped to the shoreline and simplified with mapshaper |
| Statistics | Census ACS five-year table files, population estimates, BLS unemployment and jobs, Zillow, CDC PLACES |
| Members, governors and other statewide officials | Open States people files; unitedstates/congress-legislators |
| Drought | U.S. Drought Monitor, weekly |
| Snow, reservoirs | USDA Natural Resources Conservation Service: SNOTEL stations (daily) and reservoirs (end of month) |
| Tribal lands | Census cartographic boundaries, 2025 |
| California elections | Secretary of State statement of vote (2026, 2024) and registration report; OpenElections precinct files for governor by district |
| Oregon elections | Secretary of State abstract of votes (2026, a PDF); OpenElections precinct file for 2024 by district |
| Alaska elections | Division of Elections precinct file, recounts and ranked-choice reports (2026) |
| Colorado, Hawaii, Idaho, Montana, New Mexico elections | Each state's own results files (2026) |
| Nevada elections | Wikipedia, citing the Secretary of State (2026) |
| Utah, Wyoming elections | OpenElections county and precinct files (2026), checked against state totals |
| President 2024 in those nine states | MIT Election Data and Science Lab precinct files; OpenElections for New Mexico |
| Washington elections | Secretary of State precinct export (2024); King County Elections precinct file; OpenElections county and precinct files (2026) |

- **Oregon** publishes governor and U.S. Senate by county only, so districts show the 2024 presidential vote. A 2024 precinct split between House districts is divided by its House votes.
- **Washington's** 2024 state file gives only a county total for King, so its precincts come from the county. District totals run about 0.1% under the certified ones, because small precincts are reported only in county totals.
- **New congressional lines.** The Census hasn't published figures for California's 2026 districts, so they are added up from census tracts, each weighted by the share of its people inside. Medians are interpolated from income, value and rent bands. The same method run on Assembly districts is within 2% on population and income; `stats.json` holds the result as `tract_check`.
- **Governor by district** in California comes from 51 counties' precinct files, plus official totals for counties that sit in a single district. Assembly Districts 1, 8 and 9 are blank because a county without a precinct file is split between them.
- **Nevada's** results site doesn't allow automated downloads, so its 2026 figures come from Wikipedia. Its two statewide ballot questions aren't included.
- **Alaska** counts votes by House district, so boroughs have no results. Governor and U.S. Senate figures are first choices.
- **State Senate gaps.** Colorado, Hawaii and Utah don't build Senate districts from House districts, so 2024 results show only for Senate seats that were on that ballot. Wyoming's Senate Districts 21 and 22 split two House districts and are blank.
- **Utah's congressional districts** are the court-ordered 2026 lines, handled like California's. The 2024 vote isn't shown on them.
- **Seat counts.** For seven states, `check.py` also compares the number of House seats each party won with published counts.
- **The whole West** is built by `scripts/states/region.py` from the finished state files, as one more "state" with the same file format. County and city keys carry the state (`Alameda, CA`). Arizona is built here too, in `states/az/`, only to feed it.
- **Drought, snow, reservoirs and tribal lands** come from `scripts/states/env.py`, run by `states-water.yml` on Mondays and Thursdays. A state's snow figure is the water held at its stations divided by the usual water for the date, using only stations that have a usual amount. California's reservoir figures cover the Lake Tahoe and eastern Sierra lakes only, because the state reports the rest elsewhere. Alaska has no reservoirs in this source and Hawaii has neither.
- **Schools, roads, homes, income, airports, stations and power plants** come from `scripts/states/local.py`, run by `states-local.yml` on the 14th of each month. It reads the national sources the Arizona map uses once for every state: NCES (through the Urban Institute), NHTSA FARS, Census building permits, IRS county tax returns, FAA and BTS, and EIA Form 860. Places are matched by position on the simplified outlines, so a school right on a line can land next door. Road death rates are left out for places under 5,000 people and permit rates for cities under 1,000. Reported income is by county only. School spending is the newest finance year NCES has posted, and is hidden above $60,000 a student, where an agency's costs aren't for its own pupils.
- **In-depth states.** `scripts/states/depth.py` writes two more files for a state: `depth.json` (voter registration, turnout, property taxes and their statistics) and `hearings.json` (upcoming hearings and committee seats). `states-depth.yml` updates hearings on weekday mornings and evenings and everything on the 8th of the month. If a source fails, that part keeps its last good copy. Colorado's reader is `depth_co.py`:
  - *Registered voters* are the Secretary of State's monthly count of active voters, by county and district. Inactive voters aren't included.
  - *Turnout* is ballots cast in November 2024 as a share of active voters, added up from precincts. It reads higher than the turnout figure used for all states, which is a share of adult citizens.
  - *Property taxes* come from the Division of Property Taxation's annual report. Rates are county averages in mills.
  - *Hearings and committees* come from the Colorado General Assembly's site. Members are matched by name.
- **To make another state in-depth,** write `depth_<state>.py` with `hearings(base)` and `depth(base)` returning the same fields as `depth_co.py`, set `"depth": True` in `config.py`, and add a line to `states-depth.yml`. The page needs no changes.
- **Wildfire smoke** for the West is saved twice a day by `smoke.yml`, next to Arizona's.
- **Officials.** Open States lists no lieutenant governor or secretary of state for some states; those posts are left out. One party is corrected by hand in `members.py` (`FIX`).
- **Spanish** is in `states/es.js`: whole phrases, then patterns. Text it doesn't know stays in English.
- **To add a state,** add it to `scripts/states/config.py`, write its reader in `west.py`, and add its certified totals to `check.py`.
