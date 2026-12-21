import requests, json
H={"User-Agent":"az-district-map probe"}; O={"Origin":"https://mochimunching.github.io"}; out={}
def t(name,url,params=None):
    try:
        r=requests.get(url,params=params,headers={**H,**O},timeout=60); out[name]=(r.status_code,r.headers.get("Access-Control-Allow-Origin"),r.headers.get("Content-Type"),len(r.content),r.text[:300])
    except Exception as e: out[name]=str(e)[:200]
t("nwis_iv","https://waterservices.usgs.gov/nwis/iv/",{"format":"json","stateCd":"az","parameterCd":"00060","siteStatus":"active"})
t("ogc_latest","https://api.waterdata.usgs.gov/ogcapi/v0/collections/latest-continuous/items",{"f":"json","state_name":"Arizona","parameter_code":"00060","limit":"5"})
t("ogc_latest2","https://api.waterdata.usgs.gov/ogcapi/v0/collections/latest-continuous/items",{"f":"json","bbox":"-114.8,31.3,-109,37","parameter_code":"00060","limit":"5"})
t("awdb_stations","https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations",{"stationTriplets":"*:AZ:SNTL","returnForecastPointMetadata":"false"})
t("awdb_data","https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data",{"stationTriplets":"*:AZ:SNTL","elements":"WTEQ","duration":"DAILY","beginDate":"2026-12-15","endDate":"2026-12-20"})
json.dump(out,open("probe/zoning_probe22.json","w"),indent=1,default=str)
