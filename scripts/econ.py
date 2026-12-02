"""Economic layer: principal property taxpayers + principal employers (county & city ACFRs),
plus major single-site facilities placed in their districts.  All values in dollars of assessed value
(converted from thousands where the source reports thousands).  Sources noted per list."""
import json
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Point, shape

OUT = Path("/home/claude/build/out/data")
AZA = "https://www.azauditor.gov/sites/default/files/"

def T(rows, k=1):  # (name, value, pct) -> list with rank, value scaled by k
    return [{"r": r, "n": n, "v": round(v * k) if v is not None else None, "p": p} for r, n, v, p in rows]

COUNTIES = {
 "Maricopa": {
  "tax": {"label": "Principal property taxpayers, FY 2024-25 (secondary assessed value)", "src": "Maricopa County ACFR FY2025",
          "url": AZA + "2025-12/Maricopa%20County%20Annual%20Comprehensive%20Financial%20Report%20June%2030%2C%202025.pdf",
          "rows": T([(1,"Arizona Public Service",1575309136,1.40),(2,"Salt River Project (T&D)",918628815,0.82),(3,"Southwest Gas Corp. (T&D)",260470970,0.23),
                     (4,"Smith's Food & Drug Centers",155533023,0.14),(5,"Southern California Edison (T&D)",143428382,0.13),(6,"Ross Dress for Less",139090835,0.12),
                     (7,"Mayo Clinic Arizona",138180530,0.12),(8,"TSMC Arizona",134852652,0.12),(9,"El Paso Electric (T&D)",117510886,0.10),(10,"Camden USA",110975613,0.10)])},
  "emp": {"label": "Principal employers, 2025", "src": "Maricopa County ACFR FY2025 (Phoenix Business Journal; azeconomy.org)",
          "url": AZA + "2025-12/Maricopa%20County%20Annual%20Comprehensive%20Financial%20Report%20June%2030%2C%202025.pdf",
          "rows": T([(1,"Banner Health",48869,2.00),(2,"Amazon.com",40000,1.64),(3,"State of Arizona",39733,1.63),(4,"Walmart",37979,1.56),(5,"Arizona State University",35754,1.46),
                     (6,"University of Arizona",22391,0.92),(7,"Fry's Food Stores",20000,0.82),(8,"HonorHealth",16969,0.69),(9,"Dignity Health Arizona",14676,0.60),(10,"City of Phoenix",14452,0.59)])}},
 "Pima": {
  "tax": {"label": "Principal property taxpayers, 2025 (estimated assessed value)", "src": "Pima County ACFR FY2025 (ranks 4 and 9 not legible in the extracted table)",
          "url": AZA + "2026-03/PimaCountyJune30_2025FinancialReport.pdf",
          "rows": T([(1,"UniSource / Tucson Electric Power",328066,2.0),(2,"Southwest Gas Corp.",148662,0.9),(3,"Freeport (Phelps Dodge) – Sierrita Mine",129643,0.8),
                     (5,"ASARCO – Mission Mine",54036,0.3),(6,"Sierrita Gas Pipeline",46560,0.3),(7,"Raytheon",41939,0.3),(8,"Northwest Hospital",41563,0.3),(10,"SMSJ Tucson Holdings",28000,0.2)], 1000)},
  "emp": {"label": "Principal employers, 2025", "src": "Pima County ACFR FY2025 (Pima Association of Governments; UA Eller College)",
          "url": AZA + "2026-03/PimaCountyJune30_2025FinancialReport.pdf",
          "rows": T([(1,"University of Arizona",16717,3.4),(2,"Raytheon",14033,2.8),(3,"Banner – UMC",8427,1.7),(4,"Tucson Unified School District",8125,1.6),(5,"Pima County",7295,1.5),
                     (6,"Tucson Medical Center",5919,1.2),(7,"Davis-Monthan AFB",5426,1.1),(8,"State of Arizona",4770,1.0),(9,"City of Tucson",4394,0.9),(10,"Walmart",4318,0.9)])}},
 "Pinal": {
  "tax": {"label": "Principal property taxpayers, 2025 (primary assessed value)", "src": "Pinal County ACFR FY2025 (County Treasurer tax records)",
          "url": AZA + "2026-08/PinalCountyJune30_2025AnnualComprehensiveFinancialReport.pdf",
          "rows": T([(1,"Arizona Public Service",109350,2.68),(2,"CoreCivic Western Operations",56274,1.38),(3,"Southwest Gas Corp. (T&D)",26261,0.64),(4,"ASARCO – Ray Copper Complex",23523,0.58),
                     (5,"Lucid USA",21071,0.52),(6,"Kinder Morgan (El Paso Natural Gas)",19943,0.49),(7,"UniSource Energy (EPF)",18384,0.45),(8,"Kohler Co.",18249,0.45),(9,"Arizona Water Co.",17995,0.44),(10,"Johnson Utilities",13472,0.33)], 1000)},
  "emp": {"label": "Principal employers, 2025 (FTE estimates)", "src": "Pinal County ACFR FY2025 (MAG Arizona Employment Map)",
          "url": AZA + "2026-08/PinalCountyJune30_2025AnnualComprehensiveFinancialReport.pdf",
          "rows": T([(1,"Pinal County",5120,6.72),(2,"CoreCivic",1980,2.60),(3,"State of Arizona",1800,2.36),(4,"Walmart",1690,2.22),(5,"Banner Health",1410,1.85),(6,"Lucid Motors",1140,1.50),
                     (7,"Casa Grande Union HSD",1060,1.39),(8,"Maricopa Unified SD",800,1.05),(9,"Harrah's Ak-Chin Casino",800,1.05),(10,"Fry's Food & Drug",720,0.95)])}},
 "Yavapai": {
  "tax": {"label": "Principal property taxpayers, 2025 (net assessed value)", "src": "Yavapai County ACFR FY2025 (County Assessor; ADOR)",
          "url": AZA + "2026-03/YavapaiCountyJune%2030_2025AnnualComprehensiveFinancialReport_0.pdf",
          "rows": T([(1,"Freeport-McMoRan (Bagdad)",146843521,3.86),(2,"Arizona Public Service",144578659,3.80),(3,"UniSource Energy",22147984,0.58),(4,"Drake Cement",16657311,0.44),
                     (5,"Transwestern Pipeline",15683049,0.41),(6,"Phoenix Cement / Salt River Materials",9977330,0.26),(7,"BNSF Railway",9665717,0.25),(8,"Kinder Morgan",7927547,0.21),(9,"Walmart",7868945,0.21),(10,"New Enchantment LLC",7746089,0.20)])},
  "emp": {"label": "Principal employers, 2025", "src": "Yavapai County ACFR FY2025 (Yavapai College; AZ Office of Economic Opportunity)",
          "url": AZA + "2026-03/YavapaiCountyJune%2030_2025AnnualComprehensiveFinancialReport_0.pdf",
          "rows": T([(1,"Yavapai Regional Medical Center",2081,2.03),(2,"Yavapai County",1730,1.69),(3,"Freeport-McMoRan",1222,1.19),(4,"Walmart",1221,1.19),(5,"VA Medical Center",1164,1.14),
                     (6,"Verde Valley Medical Center",874,0.85),(7,"Humboldt Unified SD",685,0.67),(8,"Embry-Riddle Aeronautical Univ.",620,0.60),(9,"State of Arizona",618,0.60),(10,"Yavapai College",689,0.67)])}},
 "Coconino": {
  "tax": {"label": "Principal property taxpayers, FY 2025 (primary assessed value)", "src": "Coconino County ACFR FY2025 (County Assessor)",
          "url": AZA + "2026-03/CoconinoCountyJune30_2025AnnualComprehensiveFinancialReport.pdf",
          "rows": T([(1,"Arizona Public Service",89752794,3.44),(2,"Transwestern Pipeline",19384814,0.74),(3,"W.L. Gore & Associates",17637014,0.68),(4,"El Paso Natural Gas",16319219,0.63),
                     (5,"BNSF Railway",15821626,0.61),(6,"UniSource Energy",10894431,0.42),(7,"Standard at Flagstaff",10157781,0.39),(8,"SO Fremont Station Owner",8839728,0.34),(9,"Nestlé Purina PetCare",8812948,0.34),(10,"Red Feather Properties",3700701,0.14)])},
  "emp": {"label": "Principal employers, FY 2024/25", "src": "Coconino County ACFR FY2025",
          "url": AZA + "2026-03/CoconinoCountyJune30_2025AnnualComprehensiveFinancialReport.pdf",
          "rows": T([(1,"Northern Arizona University",4583,6.05),(2,"Northern Arizona Healthcare",2200,2.90),(3,"W.L. Gore",1950,2.57),(4,"Flagstaff Unified SD",1375,1.81),(5,"Coconino County",1191,1.57),
                     (6,"City of Flagstaff",967,1.28),(7,"Walmart",630,0.83),(8,"Nestlé Purina PetCare",240,0.32),(9,"The Guidance Center",219,0.29),(10,"U.S. Forest Service",200,0.26)])}},
 "Yuma": {
  "tax": {"label": "Principal taxpayers, 2025 (assessed valuation)", "src": "Yuma County ACFR FY2025, Table B-4 (County Assessor)",
          "url": AZA + "2026-03/YumaCountyJune30_2025FinancialReport.pdf",
          "rows": T([(1,"Arizona Public Service",93802208,4.91),(2,"Agua Caliente Solar",27590720,1.45),(3,"Southwest Gas Corp. (T&D)",14224603,0.75),(4,"McFarland Solar A",11332480,0.59),
                     (5,"Arizona Public Service (REE)",6685509,0.35),(6,"Union Pacific Railroad",6437147,0.34),(7,"B33 Yuma Palms III",5955098,0.31),(8,"Walmart",5867253,0.31),(9,"Imperial Irrigation District (T&D)",5752134,0.30),(10,"Allo Communications",4784304,0.25)])},
  "emp": {"label": "Top employers, 2025", "src": "Yuma County ACFR FY2025, Table D-4 (4FRONT ED)",
          "url": AZA + "2026-03/YumaCountyJune30_2025FinancialReport.pdf",
          "rows": T([(1,"Onvida Health",3763,3.76),(2,"MCAS Yuma",3597,3.59),(3,"Yuma Proving Ground",2520,2.52),(4,"Yuma County",1355,1.35),(5,"City of Yuma",1270,1.27),
                     (6,"Yuma Elementary SD #1",1259,1.26),(7,"Yuma Union HSD #70",1059,1.06),(8,"AZ Dept. of Corrections",1022,1.02),(9,"Arizona Western College",949,0.95),(10,"Associated Materials",542,0.54)])}},
 "Mohave": {
  "emp": {"label": "Principal employers (year not stated)", "src": "Mohave Community College ACFR FY2025 (Mohave County Economic Development)",
          "url": AZA + "2026-05/MohaveCountyCommunityCollegeDistrictJune30_2025FinancialReport_1.pdf",
          "rows": T([(1,"Mohave County",2500,None),(2,"Kingman Regional Medical Center",1300,None),(3,"Kingman Unified SD",900,None),(4,"Walmart",700,None),(5,"FCA US (Chrysler)",670,None),
                     (6,"Home Depot",660,None),(7,"American Woodmark",700,None),(8,"Havasu Regional Medical Center",650,None),(9,"Hualapai Enterprises",650,None),(10,"U.S. Postal Service",600,None)])},
  "note": "Mohave County's financial reports don't include a principal-taxpayer table."},
 "Navajo": {
  "tax": {"label": "Principal taxpayers, 2024 (assessed valuation)", "src": "Northland Pioneer College ACFR FY2025 (from Navajo County 2024 ACFR)",
          "url": AZA + "2026-02/Navajo%20County%20Community%20College_ACFR_2-27-2026.pdf",
          "rows": T([(1,"Arizona Public Service",117558060,12.10),(2,"Transwestern Pipeline",9301381,0.96),(3,"Navopache Electric Co-op",7877898,0.81),(4,"UniSource Energy",7671344,0.79),
                     (5,"El Paso Natural Gas",6986901,0.72),(6,"BNSF Railway",6968506,0.72),(7,"Walmart",5164272,0.53),(8,"Smith Bagley Inc.",3860627,0.40),(9,"Citizens Telecom of White Mtns",3093148,0.32),(10,"APS (construction work in progress)",2670391,0.27)])}},
 "Cochise": {
  "tax": {"label": "Principal taxpayers, 2024 (primary assessed valuation)", "src": "Cochise College ACFR FY2024 (County Assessor; ADOR)",
          "url": AZA + "2024-12/CochiseCountyCommunityCollegeDistrictJune30_2024FinancialReport.pdf",
          "rows": T([(1,"Arizona Electric Power Co-op",26222683,2.35),(2,"Sulphur Springs Valley Electric Co-op",20655104,1.85),(3,"Kinder Morgan – El Paso Natural Gas",20491971,1.84),(4,"Arizona Public Service",18167037,1.63),
                     (5,"Riverview LLP (Coronado Farms)",17703318,1.59),(6,"Southwest Gas Corp.",15962764,1.43),(7,"Canyon Vista Medical Center",12407357,1.11),(8,"Riverview LLP",5959695,0.53),(9,"Union Pacific Railroad",5643248,0.51),(10,"Excelsior Mining (Gunnison Mine)",4908750,0.44)])},
  "note": "Cochise County's employer table in this report lists industries rather than named employers."},
 "Santa Cruz": {
  "tax": {"label": "Principal property taxpayers, FY 2023 (net assessed value)", "src": "Santa Cruz County ACFR FY2023 (latest filed)",
          "url": AZA + "2024-03/SantaCruzCountyJune30_2023FinancialReport.pdf",
          "rows": T([(1,"UniSource Energy",20627,5.29),(2,"Delta Properties",14277,3.66),(3,"Crisantes Properties",3737,0.96),(4,"Union Pacific Railroad",2702,0.69),(5,"Walmart",2582,0.66),
                     (6,"Alta Real Estate",2228,0.57),(7,"Mariposa Shopping Center",2190,0.56),(8,"Vatere LLC",1668,0.43),(9,"SOAC Properties",1641,0.42),(10,"Tubac Management Co.",1560,0.40)], 1000)},
  "emp": {"label": "Principal employers, FY 2023", "src": "Santa Cruz County ACFR FY2023 (azeconomy.org; local surveys)",
          "url": AZA + "2024-03/SantaCruzCountyJune30_2023FinancialReport.pdf",
          "rows": T([(1,"U.S. Border Patrol",797,4.2),(2,"Nogales Unified SD #1",545,2.9),(3,"Santa Cruz County",421,2.2),(4,"Mariposa Community Health Center",411,2.1),(5,"Santa Cruz Valley Unified SD #35",402,2.1),
                     (6,"Walmart Supercenter",357,1.9),(7,"City of Nogales",276,1.4),(8,"Tubac Golf Resort",172,0.9)])},
  "note": "Santa Cruz County has not yet filed audited FY2025 statements, so FY2023 is the latest."},
 "Greenlee": {"note": "No principal-taxpayer table is published. About 90% of the county's net assessed value ($374.9M of $415.7M) is centrally assessed property such as mines, utilities, pipelines and railroads, dominated by Freeport-McMoRan's Morenci mine.",
              "src": "Greenlee County FY2026-27 tentative budget", "url": "https://greenlee.az.gov/wp-content/uploads/2020/07/FY26-27-Tentative-Budget.pdf"},
}
for c in ("Apache", "Gila", "Graham", "La Paz"):
    COUNTIES[c] = {"note": "This county's audited financial report doesn't include principal-taxpayer or principal-employer tables, so no named list is shown."}

CITIES = {
 "Chandler": {
  "tax": {"label": "Major taxpayers, FY 2024-25 (net limited assessed value)", "src": "City of Chandler ACFR FY2025, Schedule 18 (Maricopa County Treasurer)",
          "url": "https://www.chandleraz.gov/sites/default/files/departments/management-services/City-of-Chandler-2024-25-Annual-Comprehensive-Financial-Report.pdf",
          "rows": T([(1,"Intel Corporation",310498354,7.56),(2,"CI Phoenix-Chandler I-VII",33294967,0.81),(3,"Wells Fargo Bank",25256009,0.61),(4,"Freescale Semiconductor (NXP)",18351079,0.45),(5,"CAZ 7, LLC",17248368,0.42),
                     (6,"TWC Chandler",15566599,0.38),(7,"Microchip Technology",13779610,0.34),(8,"Bank of America",12153072,0.30),(9,"CAZ 1 DE, LLC",12110407,0.29),(10,"LIPT West Frye Rd",11131692,0.27)])},
  "emp": {"label": "Principal employers, 2025", "src": "City of Chandler ACFR FY2025, Schedule 31",
          "url": "https://www.chandleraz.gov/sites/default/files/departments/management-services/City-of-Chandler-2024-25-Annual-Comprehensive-Financial-Report.pdf",
          "rows": T([(1,"Intel Corporation",12000,7.27),(2,"Wells Fargo",5500,3.33),(3,"Chandler Unified SD",4900,2.97),(4,"Bank of America",3600,2.18),(5,"Chandler Regional / Dignity Health",3000,1.82),
                     (6,"City of Chandler",2300,1.39),(7,"Northrop Grumman",1700,1.03),(7,"Microchip Technology",1700,1.03),(7,"NXP",1700,1.03),(8,"PayPal",1500,0.91),(9,"Insight Enterprises",1400,0.85),(10,"Bashas' (HQ and distribution)",1100,0.67)])}},
 "Mesa": {
  "emp": {"label": "Principal employers, 2025", "src": "City of Mesa ACFR FY2025, Table 13 (MAG)",
          "url": "https://www.mesaaz.gov/files/assets/public/v/1/government/accounting/fy2025-city-of-mesa-acfr-final.pdf",
          "rows": T([(1,"Mesa Public Schools",7977,4.67),(2,"Banner Health",6468,3.78),(3,"City of Mesa",4919,2.88),(4,"The Boeing Company",4353,2.55),(5,"Walmart",2988,1.75),
                     (6,"Maricopa Community Colleges",1889,1.10),(7,"Dexcom",1867,1.09),(8,"Fry's Food Stores",1232,0.72),(9,"Home Depot",1132,0.66),(10,"Maricopa County",1094,0.64)])}},
 "Tempe": {
  "emp": {"label": "Principal employers, FY 2025", "src": "City of Tempe ACFR FY2025, Exhibit S-24 (MAG employer database)",
          "url": "https://tempe4.prod-as.govaccess.org/home/showpublisheddocument/116187/639032894156970000",
          "rows": T([(1,"Arizona State University",8030,None),(2,"State Farm Insurance",6670,None),(4,"JPMorgan Chase",5310,None),(5,"Amazon",5050,None),(6,"SRP",2950,None),
                     (7,"City of Tempe",2259,None),(8,"Kyrene SD",2120,None),(9,"DoorDash",2060,None),(10,"ABM Industries",2000,None)])}},
 "Flagstaff": {
  "tax": {"label": "Principal property taxpayers, 2024-25 (assessed value)", "src": "City of Flagstaff ACFR FY2025 (Coconino County Assessor)",
          "url": "https://public.destinyhosted.com/flagsdocs/2026/CCMTG/20260421_4656/9952_FY_2024-25_ACFR_-_Final.pdf",
          "rows": T([(1,"Arizona Public Service",22136890,1.95),(2,"W.L. Gore & Associates",17637014,1.55),(3,"Standard at Flagstaff",10157781,0.89),(4,"SO Fremont Station Owner",8839728,0.78),(5,"Nestlé Purina PetCare",8812948,None),
                     (6,"CA Student Living Flagstaff",7110792,0.63),(7,"CORE Flagstaff Sawmill",6719738,0.59),(8,"MDL Flagstaff Owner",6294751,0.55),(9,"UniSource Energy",6389332,0.56),(10,"NNC VAP DE LLC",5688063,0.50)])},
  "emp": {"label": "Principal employers, 2024-25", "src": "City of Flagstaff ACFR FY2025",
          "url": "https://public.destinyhosted.com/flagsdocs/2026/CCMTG/20260421_4656/9952_FY_2024-25_ACFR_-_Final.pdf",
          "rows": T([(1,"Northern Arizona University",3436,4.22),(2,"Northern Arizona Healthcare",2928,3.59),(3,"W.L. Gore & Associates",2900,3.56),(4,"Flagstaff Unified SD",1189,1.46),(5,"Coconino County",931,1.14),
                     (6,"City of Flagstaff",972,1.19),(7,"BNSF Railway",650,0.80),(8,"Walmart",470,0.58),(9,"Nestlé Purina PetCare",356,0.44),(10,"Restoration Forest Products",275,0.34)])}},
}

# Major single-site facilities with published coordinates; "fact" ties each to a list above.
FAC = [
 ("Palo Verde Generating Station", "Arizona Public Service (operator)", "Power plant", 33.38917, -112.86500, "APS is Maricopa County's #1 property taxpayer ($1.58B secondary assessed value)."),
 ("Bagdad mine", "Freeport-McMoRan", "Copper mine", 34.59778, -113.29025, "Yavapai County's #1 property taxpayer ($146.8M) and #3 employer (1,222)."),
 ("Morenci mine", "Freeport-McMoRan", "Copper mine", 33.04972, -109.32778, "Dominates Greenlee County's tax base, where about 90% of assessed value is centrally assessed property."),
 ("Sierrita mine", "Freeport-McMoRan", "Copper mine", 31.87389, -111.13389, "Pima County's #3 property taxpayer ($129.6M)."),
 ("Mission mine complex", "ASARCO", "Copper mine", 32.00075, -111.04507, "Pima County's #5 property taxpayer ($54.0M)."),
 ("Ray mine", "ASARCO", "Copper mine", 33.14944, -110.98722, "Pinal County's #4 property taxpayer ($23.5M, Ray Copper Complex)."),
 ("Agua Caliente Solar Project", "Agua Caliente Solar LLC", "Solar plant", 32.96667, -113.50000, "Yuma County's #2 property taxpayer ($27.6M)."),
 ("Davis-Monthan Air Force Base", "U.S. Air Force", "Military base", 32.16361, -110.84944, "Pima County's #7 employer (5,426)."),
 ("Marine Corps Air Station Yuma", "U.S. Marine Corps", "Military base", 32.65667, -114.60611, "Yuma County's #2 employer (3,597)."),
 ("Yuma Proving Ground", "U.S. Army", "Military base", 32.86528, -114.43694, "Yuma County's #3 employer (2,520)."),
]

def district_of(fc, lon, lat):
    p = Point(lon, lat)
    for f in fc["features"]:
        if shape(f["geometry"]).contains(p): return f["properties"]["district"]
    return None

ld = json.loads((OUT / "ld.json").read_text()); cd = json.loads((OUT / "cd.json").read_text())
fac = []
for n, o, k, lat, lon, fact in FAC:
    fac.append({"n": n, "o": o, "k": k, "lat": lat, "lon": lon, "fact": fact, "ld": district_of(ld, lon, lat), "cd": district_of(cd, lon, lat)})
    print(f"{n:32s} LD {fac[-1]['ld']}  CD {fac[-1]['cd']}")
(OUT / "econ.json").write_text(json.dumps({"counties": COUNTIES, "cities": CITIES, "facilities": fac}, separators=(",", ":"), ensure_ascii=False))
print("econ.json", (OUT / "econ.json").stat().st_size, "bytes")
