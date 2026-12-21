import requests, json
H={"Origin":"https://mochimunching.github.io","User-Agent":"azmap-probe"}
U={
"nwps_gauges":"https://api.water.noaa.gov/nwps/v1/gauges?bbox.xmin=-114.8&bbox.ymin=31.3&bbox.xmax=-109&bbox.ymax=37&srid=EPSG_4326",
"usdm_json":"https://droughtmonitor.unl.edu/data/json/usdm_current.json",
"usdm_shp_geojson":"https://usdmdataservices.unl.edu/api/USStatistics/GetDroughtSeverityStatisticsByAreaPercent?aoi=04&startdate=12/1/2026&enddate=12/21/2026&statisticsType=1",
"hms_smoke":"https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Smoke_Polygons/KML/2026/12/hms_smoke20261220.kml",
"hms_smoke_arcgis":"https://services9.arcgis.com/RHVPKKiFTONKtxq3/arcgis/rest/services/Satellite_Smoke_Plumes_v1/FeatureServer/0/query?where=1%3D1&outFields=*&f=geojson&resultRecordCount=5",
"nwis_dv":"https://waterservices.usgs.gov/nwis/dv/?format=json&sites=09498500&parameterCd=00060&period=P30D",
"awdb_bor_stations":"https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations?stationTriplets=*:AZ:BOR&returnForecastPointMetadata=false&returnReservoirMetadata=true",
"awdb_bor_data":"https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets=*:AZ:BOR&elements=RESC&duration=DAILY&beginDate=2026-12-15&endDate=2026-12-21&centralTendencyType=MEDIAN",
"awdb_sntl_huc":"https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations?stationTriplets=*:AZ:SNTL&returnForecastPointMetadata=false",
"fdsn_year":"https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&starttime=2025-12-21&minlatitude=31.3&maxlatitude=37&minlongitude=-114.8&maxlongitude=-109&minmagnitude=2.5&orderby=time",
"usdm_arcgis":"https://services5.arcgis.com/0OTVzJS4K09zlixn/arcgis/rest/services/US_Drought_Intensity_v1/FeatureServer/3/query?where=1%3D1&outFields=*&f=geojson&geometry=-114.8,31.3,-109,37&geometryType=esriGeometryEnvelope&inSR=4326&outSR=4326&resultRecordCount=3",
}
out={}
for k,u in U.items():
    try:
        r=requests.get(u,headers=H,timeout=40); t=r.text
        out[k]={"status":r.status_code,"cors":r.headers.get("access-control-allow-origin"),"len":len(t),"head":t[:900]}
    except Exception as e: out[k]={"err":str(e)[:200]}
    print(k,out[k].get("status"),out[k].get("cors"),out[k].get("len"),flush=True)
json.dump(out,open("probe/zprobe23.json","w"),indent=1)
