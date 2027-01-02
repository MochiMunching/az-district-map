# Changelog

[← Back to the README](../README.md)

Newest first. Each entry describes the app as it was when that round shipped, so later rounds may have moved or renamed something (map layer groups were reorganized in Round 29).

## Round 40: Colorado in depth

- **Colorado is the first state after Arizona with an in-depth map.** Its districts, counties and state page now show upcoming legislative hearings with agendas, each legislator's committees, registered voters by party, 2024 turnout, and property tax rates by county.
- **Seven new statistics** for Colorado to color, rank and compare by: registered voters, the share in each major party or unaffiliated, 2024 turnout of active voters, the average property tax rate, and property tax per person.
- **Three more statewide results by county** from November 2026: attorney general, secretary of state and treasurer.
- **Fixed:** on every state map, a link straight to a small district could open on the whole state, or with part of the map blank.

## Round 39: What's in each place, for 12 more states

- **A Local tab** on every Western state map, modeled on the Arizona map: public schools and districts, road deaths over five years, new homes permitted, average reported income, airports, Amtrak stations and power plants.
- **Six new layers:** public schools, airports, train stations, power plants, fatal crashes and wildfire smoke.
- **Six new statistics** to color, rank and compare by, on the state maps and the map of the West.
- Arizona's school update now waits for a school year's map positions before switching to it.

## Round 38: The whole country

- **A map of the United States** (`us/`): 50 states and D.C., 436 congressional districts, 3,144 counties, 1,950 state senate and 4,833 state house districts, and 10,203 cities and towns.
- **Color by** 58 statistics, the 2024 presidential margin, or the party holding each seat.
- **Profiles** with members of Congress, governors and state legislators, national and in-state ranks, and overlapping districts. Rankings, comparisons, address lookup, CSV downloads and Spanish work as they do on the state maps.
- **Built for speed:** outlines are vector tiles drawn by the graphics card, and each statistic is a small file read when it's chosen. `scripts/us/check.py` fails the update if any file grows past its limit.

## Round 37: The West on one map

- **The whole West** (`states/?s=west`): 13 states, 104 congressional districts, 449 counties and 1,048 cities of 5,000 people or more on one map. Color, rank, compare and chart any of them together, and move between a place's own state map and the West.
- **Governors and other statewide officials** on every state map, with a card for governors elected in November who haven't taken office.
- **Drought, mountain snow and reservoirs** for each state, updated twice a week: map layers, a summary, the share of each place in drought, and drought as a statistic to rank and color by.
- **Tribal lands** as a map layer, and listed on each place's Inside tab.
- **Spanish** on all the state maps. It shares its setting with the Arizona map. Ballot titles and source names stay in English.
- **API:** `states/index.json` and a file for each state list its statistics, spreadsheets, results, members and outlines.
- **January:** member lists update five times that month while new terms begin, and notes about the change remove themselves.
- **Phones:** language and theme moved into Tools, so the header is one row shorter.

## Round 36: The rest of the West

- **Nine more states:** Alaska, Colorado, Hawaii, Idaho, Montana, Nevada, New Mexico, Utah and Wyoming. With Arizona, California, Oregon and Washington, that covers all 13 states in the Census Bureau's West region.
- **An opening page** at `states/` lists every state with its population, income, 2024 margin and legislature.
- **Alaska:** lettered Senate districts, boroughs and census areas, results by House district, and ranked-choice outcomes with the final round.
- **Colorado:** constitutional amendments show the 55% they needed.
- **Vacant seats** are marked, and races with one candidate say so.
- **Updates** now run one state at a time, so a problem in one doesn't hold up the others.

## Round 35: Oregon and Washington

- **Oregon** (`states/?s=or`): 60 House, 30 Senate and 6 congressional districts, 36 counties and 241 cities, with the November 2026 results for governor, U.S. Senate, Congress and the Legislature.
- **Washington** (`states/?s=wa`): 49 legislative districts, each with one senator and two representatives, 10 congressional districts, 39 counties and 281 cities, with the 2026 legislative and congressional races, three initiatives, and the 2024 races for president and governor.
- **Changing in January** cards name November winners who aren't in the seat yet.

## Round 34: California

- **A map for California** at `states/?s=ca`, reached from Tools > Other states: 80 Assembly, 40 Senate and 52 congressional districts (the Proposition 50 lines), 58 counties and 483 cities.
- **Profiles** with members, 77 statistics and where each place ranks, November 2026 and 2024 results, all 14 ballot measures, overlapping districts, and live weather, air quality, wildfires and earthquakes.
- **Tools:** address lookup, rankings, comparisons of up to four places, change over time, two-statistic charts, and CSV and GeoJSON downloads.
- **Built to be reused:** one page serves every state, with data from `scripts/states/`. `check.py` compares the files with certified totals before anything is saved.

## Round 33: Rankings on profiles, similar places, trends and comparisons

- **How it ranks:** each district, county and city profile lists the statistics where the place stands out most.
- **Most similar places:** the closest matches on size, income, health, commuting, internet and energy costs, with a Compare button. Votes and party registration aren't used.
- **Change over time** (Tools > Statistics): chart 16 statistics, some back to 2010, for up to three places beside Arizona.
- **Compare two statistics** (Tools > Statistics): one dot per place, with the strength of the relationship in words.
- **Color cities by a statistic**, from the Cities & towns layer.
- **Links** now save trend, comparison and spreadsheet setups.
- **Smoke and rivers:** the district table notes smoke overhead, Environment tabs list rivers near flood stage, and alerts for saved places cover heavier smoke and flooding rivers.
- **Spanish** names for every statistic, in the map and the API.
- **API:** `statistics/history/{id}.json` holds earlier values. Turnout now carries a caution where a county's registered voter count doesn't match the Secretary of State's.
- **Fixed:** the drought share and trend were missing from the Environment tab of county and city profiles.

## Round 32: Every statistic on the map, spreadsheet builder, layer key and memory

- **Color the map and rank places** by any statistic in the catalog. The extra choices sit under "More:" headings in the color menu and the ranking tool, and load from the statistics API when chosen.
- **Build a spreadsheet** (Tools > Maps & sharing): choose places and statistics, preview them and download a CSV with units, dates and sources.
- **All statistics (CSV)** in each profile's Print menu, with Arizona alongside.
- **Layers on the map:** an on-map key for each data layer that is on, with a button to turn it off.
- **Layer memory:** the map opens with the layers you last had on. "Remember my layers" in the Map layers menu turns this off, and shared links are never overridden.
- **Copy link to these layers** in the Map layers menu shares a set of layers.
- **Reservoirs:** tap one for its last 30 days of storage.
- **API:** drought shares now cover legislative and congressional districts and cities, estimated from the weekly drought map.
- **Fixed:** river and gauge charts no longer spill out of their popups.

## Round 31: Statistics API

- **Statistics endpoints:** 113 indicators in 14 topics for every legislative and congressional district, county, city and the state, by place, by indicator or as CSV (`api/v1/statistics/`). Built by `scripts/api_stats.py`.
- **New datasets in the API:** 2016–2020 election history, district crosswalk, precinct population, candidates, campaign finance, election calendar, voting locations, school district trends, traffic, zoning sources, drought, smoke, population estimates, and boundaries for cities, tribal lands and the 2012–2022 districts.
- **Checks:** `scripts/check_api.py` tests every link, value range and total in the generated files.
- The drought, smoke, pollen, ZIP and zoning workflows now refresh the API too.
- **Fixed in the map:** the city ranking and comparison counted only homes in multi-unit buildings as "New homes permitted" and now include single-family homes. "Median household income" there was an average and is now labeled that way. Links straight to a ranking no longer fail while the data loads.

## Round 30: Layer sets, smoke and rivers at saved places, drought trend

- Map layers menu: **Quick sets** (Water, Air, Storms, Hazards) turn on a themed group in one tap; **Save current as My set** keeps your own; **All off** clears everything except boundaries.
- My places check lists saved places under satellite-mapped smoke, or within 5 miles of a river gauge near flood stage. The red dot on My places also lights for a flooding river within a mile.
- District profiles: a smoke note when a plume is over the area, and a week-by-week bar chart of the share in moderate drought or worse. `scripts/drought.py` now keeps the last 12 weekly maps in `data/drought_history.json`.

## Round 29: Layer groups, smoke, district drought, river forecasts, water summary

- Map layers regrouped: **Weather** (alerts, radar, high temperature, rain, UV), **Air & smoke** (air forecast, unhealthy-air days, smoke, pollen), **Water & drought** (streamflow, reservoirs, snowpack, drought, groundwater areas), **Hazards & safety**, and **Energy**.
- **Wildfire smoke** layer from NOAA's Hazard Mapping System. `scripts/smoke.py` (workflow "Smoke map", twice a day) saves plumes near Arizona to `data/smoke.json`.
- Environment tab: the share of the district in each drought level this week, and the moon phase with the next full and new moon.
- Flood-stage gauges: the popup charts the last two days of river stage, the NWS forecast, and the action and flood stages.
- New tool **Water summary** (Tools > Weather & water): reservoirs, snowpack by basin, drought and river flood status on one printable page.

## Round 28: Reservoirs, drought, flood stage, gauge charts, snowpack by basin

- **Reservoirs** map layer: water stored as a share of capacity (NRCS / Bureau of Reclamation daily reports), with the typical level for the date.
- **Drought** map layer from the U.S. Drought Monitor. `scripts/drought.py` (workflow "Drought map", Thursdays) clips the national map to Arizona into `data/drought.json`.
- Streamflow layer: gauges at or near flood stage are ringed (NOAA National Water Prediction Service), and each gauge's popup draws its last 30 days of daily flow.
- Snowpack legend sums stations by river basin (Little Colorado, Verde, Salt, Upper Gila).
- Earthquakes legend: "Past year list" with a magnitude filter (USGS catalog).
- My places check: sunrise and sunset at each saved place, and a choice of which weather alerts light the red dot.

## Round 27: Streamflow, snowpack, nearby earthquakes, daylight, heat tips

- **Streamflow (live)** map layer: latest discharge at about 200 USGS stream gauges, sized and coloured by flow, with gauge height and a link to each gauge's history.
- **Snowpack** map layer: snow water at Arizona's NRCS SNOTEL stations as a share of the 1991-2020 median for the date.
- Environment tab: earthquakes of magnitude 2.5+ within 150 miles in the last 30 days, a daylight-through-the-year chart (computed in the browser), and extreme heat advice when the forecast reaches 110°F.
- Phones: a red dot on **My places** in the bottom bar while a weather warning or watch covers a saved place (checked every 15 minutes).

## Round 26: Warning strip, saved-place alerts, 24-hour chart, earthquakes, snow and wind

- **Warning strip:** a district, county or congressional profile opens with a strip naming any weather warning, watch or
  advisory covering part of its counties; tap it for the Environment tab.
- **Saved-place alerts:** while the page is open it checks the National Weather Service every 15 minutes (and shortly
  after loading) for new warnings and watches at up to 10 saved places, and shows a message. My places check has
  "Check now" and an opt-in for browser notifications.
- **Next 24 hours** chart in the Environment tab: temperature line with the high and low marked, and hourly rain chances.
- **AZ 511** link for road closures, crashes, snow and dust, in the Environment tab.
- **Earthquakes** (Safety & services): magnitude 2.5+ in and near Arizona over 30 days from the USGS, colored by age.
- **Today's weather** adds "Snow on the ground", and wind-direction arrows when showing gusts.

## Round 25: Weather alert areas, radar loop, weather rankings, saved-place weather

- **Weather alerts** (Weather & air): every active National Weather Service alert for Arizona drawn as its forecast
  zones (warnings solid, watches dashed, advisories purple), with the headline and instructions on click and a legend
  counting each kind. Refreshes every 15 minutes while on.
- **Radar loop:** "Play last 50 minutes" in the radar legend animates eleven 5-minute frames; "Stop" goes back to live.
- **Hottest, coldest and windiest places:** a link in the Today's weather legend ranks 91 cities by today's high,
  tonight's low and strongest gust.
- **My places check** adds each place's ZIP code (tap it for the ZIP card), today's high and low, rain chance, and flags
  for 110°F+ or freezing in the next three days (also in the CSV).
- **NOAA 3-month outlook** link under the climate normals.

## Round 24: Radar, weather by high/low/gusts, ZIP outlines, sunrise, climate normals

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

## Round 23: ZIP codes, recent tools, freezes, monsoon, air forecast, fire perimeters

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

## Round 22: Tools menu in sections

- The 37 tools are grouped into six collapsible sections: **Elections & voting**, **Follow & stay informed**,
  **My places & notes**, **Zoning & land**, **Maps & sharing**, and **Help, data & settings**, each with a count.
  Elections & voting and My places & notes start open; whichever sections you open or close are remembered on this
  device.
- A **Find a tool** box at the top filters every section as you type (Enter opens the first match, Escape clears it).
- The menu scrolls within the screen on desktop; on phones it stays a bottom sheet. Section names follow the
  English/Spanish switch. A tool added later without a section lands in a "More" section automatically.

## Round 21: Recent searches, rain, heat-and-air days, haptics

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

## Round 20: Phone tab bar, swipes, locate, UV and air-days layers, dust warnings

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

## Mobile layout pass

- **Compact header on phones:** the title shares a row with icon-only Home, theme and Share buttons; ES/EN, Tools and
  Layers sit on the next row; the district level, colour and search follow. About 234 px tall on a 390 px phone
  (was about 600 px). Phones held sideways get a two-row header (about 110 px).
- **Map layers and Tools open as bottom sheets** that fit the screen instead of dropdowns running off the right edge.
- **Dialogs are full screen on phones**, with a fixed ✕ in the corner and the action buttons in one swipeable row;
  wide tables scroll sideways instead of breaking words; card text is a consistent 14 px.
- **Panel buttons** (note, compare, print, hide) fit on one row; search and form fields use 16 px text so iPhones
  don't zoom in when you tap them; the zoom buttons are hidden on touch screens (pinch to zoom).
- Desktop and tablet layouts are unchanged.

## Round 19: Air history, pollen on the map, places export

- **Air quality, last 90 days (Environment tab):** a strip of each day's worst hour on the EPA scale, the number of days
  at 101+ (unhealthy for sensitive groups or worse) and 151+, moderate days, the worst day, and heavy-dust days. Modeled
  (Copernicus via Open-Meteo), with a pointer to ADEQ and AirNow for official counts.
- **Pollen today (map layer, Safety & services):** each city and county center colored by today's highest pollen level,
  with tree, grass and weed levels and the top plants on hover. Shows once the Pollen workflow has run with its key.
- **My places check:** a pollen column (⚠ at high or very high) and a CSV download.
- **Pima County shallow groundwater areas** in "What can I build here?".
- Repeated airport zones from the city and county maps are merged in "What can I build here?".

## Round 18: Pollen, My places check, fissure distance, Pima County overlays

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

## Round 17: Fissure lines, permits on the lot, nearby cases, comparing two places

- **Earth fissures:** Map layers › Land use & zoning › Earth fissures draws continuous (solid) and discontinuous (dashed)
  fissures from the Maricopa County and Pinal County maps at city zoom.
- **Permits on the lot:** for Phoenix addresses, "What can I build here?" lists City of Phoenix permits issued on the lot
  in the last five years.
- **Nearby zoning cases:** zoning cases within half a mile from the last three years (in review from the last five).
- **More water and plan coverage:** Pima County's water provider map (every provider except Tucson Water, so other spots
  read "Tucson Water or a private well"), and the Mohave County General Plan's land use for unincorporated Mohave.
- **Compare two places:** "Compare…" in "What can I build here?" puts it side by side with a saved place.

## Round 16: Ground hazards, water, value, and two more cities' zoning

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

## Round 15: Flood zones, lot lines, subdivisions, shareable lookups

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

## Round 14: Lots, military and airport areas, walking tours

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

## Round 13: What can I build here, historic places, permit trends, zoning comparisons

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

## Round 12: Overlays, permits, zoning tables and rezoning alerts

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

## Round 11: Future land use, rezoning cases, homes allowed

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

## Round 10: Zoning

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

## Round 9: Shareable answers, notes on the map, walk sheet teams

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

## Round 8: 2016 results, walk sheet routes, QR codes, more questions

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

## Round 7: 2018–2020 by county, questions and voice, walk sheets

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

## Round 6: Old district lines, collections, weekly digest, data freshness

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

## Round 5: Swipe comparison, annotations, offline pack, accessibility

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

## Round 4: Home screen, phones, command palette, booklet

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

## Round 3: Tools menu and profiles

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
