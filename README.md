# Arizona District Map

An interactive map of Arizona's 30 legislative districts, 9 congressional districts and 15 counties. Search an address or click a district to see who represents it, how it voted, and what is happening there, from the economy and housing to water, weather and zoning.

**[Open the live map](https://mochimunching.github.io/az-district-map/)** · [Data API](https://mochimunching.github.io/az-district-map/api/) · [Feature guide](docs/FEATURES.md) · [Data pipelines](docs/DATA_PIPELINES.md) · [Changelog](docs/CHANGELOG.md)

![The map with Legislative District 8 open](docs/images/desktop.png)

## Contents

- [Features](#features)
- [Run it locally](#run-it-locally)
- [Repository layout](#repository-layout)
- [Automated updates](#automated-updates)
- [API keys](#api-keys)
- [Manual updates](#manual-updates)
- [Data API](#data-api)
- [Deployment](#deployment)
- [Data sources](#data-sources)
- [Known limits](#known-limits)

## Features

**Find your representatives.** Look up an address for its districts, legislators, county supervisor, city council member, school districts and voting precinct, then print or share the result.

**District, county and city profiles.** Each profile covers demographics, elections, legislation, the economy, housing, taxes, schools, health and safety, transportation, energy, water, zoning and the environment.

**Elections.** Results from 2016 to 2026, down to the precinct for 2024 and 2026, with turnout, voter registration, ballot measures, candidates and campaign money.

**Map layers.** More than 50 layers in ten groups:

| Group | Examples |
|---|---|
| Boundaries & places | Counties, cities, tribal lands, ZIP codes, voting precincts, pre-2022 districts |
| Weather | Weather alerts, radar, today's weather, rain, UV |
| Air & smoke | Air quality forecast, unhealthy air days, wildfire smoke, pollen |
| Water & drought | Streamflow, reservoirs, snowpack, drought, groundwater areas |
| Hazards & safety | Wildfires, earthquakes, schools, fatal crashes |
| Energy | Electric utilities, power plants, large energy users |
| Land use & zoning | Zoning, general plans, rezoning cases, flood zones, lot lines |
| Transportation | Airports, transit, bus stops, rail, traffic volume |
| Internet | Broadband coverage |
| Heat | Cooling centers, heat illness, HeatRisk forecast |

**Other Western states.** [Alaska](https://mochimunching.github.io/az-district-map/states/?s=ak), [California](https://mochimunching.github.io/az-district-map/states/?s=ca), [Colorado](https://mochimunching.github.io/az-district-map/states/?s=co), [Hawaii](https://mochimunching.github.io/az-district-map/states/?s=hi), [Idaho](https://mochimunching.github.io/az-district-map/states/?s=id), [Montana](https://mochimunching.github.io/az-district-map/states/?s=mt), [Nevada](https://mochimunching.github.io/az-district-map/states/?s=nv), [New Mexico](https://mochimunching.github.io/az-district-map/states/?s=nm), [Oregon](https://mochimunching.github.io/az-district-map/states/?s=or), [Utah](https://mochimunching.github.io/az-district-map/states/?s=ut), [Washington](https://mochimunching.github.io/az-district-map/states/?s=wa) and [Wyoming](https://mochimunching.github.io/az-district-map/states/?s=wy) have their own maps with districts, members, results and statistics. [See them all](https://mochimunching.github.io/az-district-map/states/).

**What's nearby, in every Western state.** Each place's Local tab lists its public schools, school districts, road deaths, new homes, reported income, airports, train stations and power plants, and the same things can be switched on as map layers.

**Colorado in depth.** [Colorado's map](https://mochimunching.github.io/az-district-map/states/?s=co) goes further, with upcoming legislative hearings and agendas, committee seats, registered voters by party, turnout and property tax rates. Other states will follow the same pattern.

**The whole country.** [One map of the United States](https://mochimunching.github.io/az-district-map/us/) colors, ranks and compares every state, congressional district, county, state legislative district and city of 2,500 people or more, and shows who holds each seat. It reads only the outlines in view, so it stays quick on a phone.

**The whole West.** [One map of 13 states](https://mochimunching.github.io/az-district-map/states/?s=west) ranks and compares states, congressional districts, counties and cities across state lines, with drought, mountain snow, reservoirs and tribal lands. The state maps also work in Spanish.

**Statistics.** Color the map, rank places or build a spreadsheet with more than 100 statistics, each with its date and source.

**Tools.** A printable ballot, election calendar, precinct comparison, area drawing, "What can I build here?", saved-place checks, a water summary, embeds, QR codes and more.

**Accessible and portable.** The map works in English and Spanish, on phones, with a keyboard or screen reader, and offline as an installed app. Saved places and notes stay on the user's device.

The [feature guide](docs/FEATURES.md) describes these in detail.

<details>
<summary>Phone layout</summary>

<img src="docs/images/phone.png" alt="The phone layout with a district profile open" width="300">

</details>

## Run it locally

The site is static: there is no build step and nothing to install. It needs a local web server because the page loads its data files with `fetch`.

```bash
git clone https://github.com/MochiMunching/az-district-map.git
cd az-district-map
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

The data scripts use Python 3.12. Each workflow file in `.github/workflows/` lists the packages its scripts need.

## Repository layout

| Path | Contents |
|---|---|
| `index.html` | The whole app: markup, styles and script |
| `leaflet.js`, `qrcode.js` | Bundled libraries (Leaflet 1.9.4 and a QR code generator) |
| `sw.js`, `manifest.webmanifest`, `icons/` | Offline support and app installation |
| `data/` | The JSON and CSV files the map reads |
| `scripts/` | Python scripts that build the files in `data/` |
| `us/` | The national map: page, vector tiles and data files |
| `states/` | The map for other states: one page, with each state's files in its own folder |
| `api/` | The generated JSON API and its documentation page |
| `.github/workflows/` | Scheduled jobs that run the scripts |
| `docs/` | Feature guide, data pipelines, changelog and images |

Each script begins with a description of what it does.

## Automated updates

GitHub Actions refreshes the data and commits any changes. Times are Arizona time, and GitHub may start a job late. To run one by hand, open **Actions**, choose the workflow and select **Run workflow**.

| Workflow | Schedule | Updates |
|---|---|---|
| Local news | Three times a day | Headlines by district and county |
| Capitol hearings and council meetings | Daily, 6:23 AM and 3:23 PM | Committee hearings, city council meetings |
| Smoke map | Daily, 10:17 AM and 5:17 PM | Wildfire smoke plumes |
| Pollen | Daily, 4:37 AM | Pollen forecast and history |
| Bills and votes | Mondays | Bills, sponsors and floor votes |
| Zoning services check | Mondays | Status of the zoning map services |
| Drought map | Thursdays | Drought areas and the 12-week trend |
| Water | Fridays | Groundwater areas, Lake Mead and Lake Powell, county drought |
| In-depth states | Weekdays, 6:27 AM and 6:27 PM, and the 8th of the month | Colorado hearings and committees; voters, turnout and property taxes monthly |
| Population and economy | 1st of the month | Population estimates, city trends and jobs |
| Taxes | 3rd of the month | Income tax statistics, sales and property tax rates |
| ZIP census figures | 3rd of the month | Income, rent and other figures by ZIP code |
| Transportation | 9th of the month | Transit, traffic, precincts, elections and candidates |
| Broadband | 11th of the month | Broadband coverage |
| Heat | 13th of the month, plus Tuesdays from May to September | Heat illness, cooling centers |
| Commuting | 15th of the month | Commute mode and travel time |
| Housing and economy | 20th of the month | Home values, rents, county economy, health, schools |
| Energy and water use | 22nd of the month | Utilities, power plants, water use |

Live conditions such as weather, air quality, streamflow and earthquakes load directly from public services when a user opens them, so they need no workflow.

[Data pipelines](docs/DATA_PIPELINES.md) covers the source and method for each dataset.

## API keys

The map works without any keys. These optional repository secrets fill in more data. Add them under **Settings → Secrets and variables → Actions**, then run the workflow listed.

| Secret | Enables | Run afterward | Get a key |
|---|---|---|---|
| `CENSUS_API_KEY` | Income, rent and housing cost figures for cities, districts and ZIP codes | ZIP census figures; Population and economy; Housing and economy | [Census Bureau](https://api.census.gov/data/key_signup.html) |
| `OPENSTATES_API_KEY` | Bills, sponsors and floor votes | Bills and votes | [Open States](https://open.pluralpolicy.com/accounts/profile/) |
| `GOOGLE_POLLEN_KEY` | Pollen forecast, map layer and history | Pollen | Google Cloud key with the Pollen API enabled |

## Manual updates

Some sources block automated downloads or publish nothing machine-readable, so these files are kept by hand.

| What | How | When |
|---|---|---|
| School letter grades | Save the [State Board of Education spreadsheet](https://azsbe.az.gov/parents/a-f-school-letter-grades) as `data/letter_grades.xlsx` | Each fall |
| Groundwater supply and demand | Save ADWR's "AMA Annual Supply and Demand" data as `data/ama_supply_demand.csv` | Yearly |
| Colorado River operating rules | Edit `COLORADO` in `scripts/water.py` | Each August |
| Officeholders missing from public maps | Edit `data/officeholders.csv` | After elections |
| Property tax rates for some counties | Add rows to `data/property_rates_extra.csv` | Yearly |
| Taxpayers, employers and facilities | Edit the lists in `scripts/econ.py`, run it and commit `data/econ.json` | When new county and city reports come out |
| Legislators and members-elect | Run `scripts/build.py` with a fresh copy of the `az-legislature-directory` data; paths are set at the top of the script | After roster changes |

After changing a data file by hand, regenerate the API with `python3 scripts/api.py` and commit `api/`.

## Data API

The data behind the map is also available as a free, read-only JSON API, with no key or sign-up:

```
https://mochimunching.github.io/az-district-map/api/v1/
```

| To get | Fetch |
|---|---|
| The catalog of more than 100 indicators | `statistics/index.json` |
| One indicator for every place | `statistics/indicators/unemployment_rate.json` |
| Every indicator for one place | `statistics/legislative/8.json`, `statistics/cities/mesa.json` |
| Earlier values of an indicator | `statistics/history/home_value.json` |
| A spreadsheet of every indicator | `statistics/csv/counties.csv` |
| Full datasets and boundaries | Listed in `index.json` |

The [API documentation](https://mochimunching.github.io/az-district-map/api/) describes every endpoint with examples. Live conditions such as weather and streamflow come from their providers and aren't copied into the API.

`scripts/api.py` builds the API, and every workflow that changes published data runs it. To add an indicator, add one line to the catalog in `scripts/api_stats.py` and its Spanish name in `scripts/api_labels_es.py`, then run `python3 scripts/api.py` and `python3 scripts/check_api.py`.

## Deployment

GitHub Pages serves the site from the root of the `main` branch, so every push to `main` updates it within a few minutes. To host a copy:

1. Fork this repository.
2. Under **Settings → Pages**, choose **Deploy from a branch**, then `main` and `/ (root)`.
3. Enable workflows in the **Actions** tab to keep the data current.

The scheduled workflows commit as the repository owner. Change `user.name` and `user.email` in each workflow file if you run your own copy.

## Data sources

| Data | Source |
|---|---|
| District boundaries, population, demographics, competitiveness | Arizona Independent Redistricting Commission, Approved Official Maps (2022) |
| Legislators and hearings | Arizona State Legislature (azleg.gov) |
| Election results | OpenElections precinct results from county canvasses; MIT Election Data and Science Lab (2016 by county) |
| Voter registration, election calendar, campaign money | Arizona Secretary of State |
| Colorado voters, turnout, property taxes, hearings | Colorado Secretary of State; Division of Property Taxation; Colorado General Assembly |
| City boundaries; tribal lands | Arizona State Land Department (2017; 2015) |
| County and state outlines | Natural Earth |
| Population, income, commuting | U.S. Census Bureau |
| Jobs, pay and unemployment | Bureau of Labor Statistics; Census LEHD |
| Major taxpayers and employers | County and city annual financial reports, FY2023–FY2025 |
| Home values and rents | Zillow Research; U.S. Census Bureau |
| Taxes | Internal Revenue Service; Arizona Department of Revenue; county reports |
| Schools | NCES Common Core of Data, via the Urban Institute; State Board of Education |
| Weather, air quality and alerts | National Weather Service; Open-Meteo; Iowa Environmental Mesonet |
| Rivers, reservoirs, snowpack and drought | USGS; NOAA; NRCS; Bureau of Reclamation; U.S. Drought Monitor |
| Wildfires, smoke and earthquakes | National Interagency Fire Center; NOAA; USGS |
| Energy | Energy Information Administration; Department of Energy; EPA |
| Zoning, parcels and flood zones | City and county map services; FEMA |
| Street basemap | © OpenStreetMap contributors |

## Known limits

- **Precinct maps** cover 10 of the 15 counties.
- **Zoning** covers the cities and counties that publish a readable map service. Others show links to their codes only.
- **Building permits** cover Phoenix only.
- **Air quality and pollen** figures are modeled, not monitor readings.
- **City and ZIP figures** built from larger areas are estimates and are labeled that way in the map.

This is an independent project, not an official source. Confirm voting, zoning, tax and safety information with the responsible agency.
