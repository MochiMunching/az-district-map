import requests, json
H={"User-Agent":"Mozilla/5.0 az-district-map probe"}
L={
"mesa_hd":"https://services2.arcgis.com/1gVyYKfYgW5Nxb1V/arcgis/rest/services/HistoricDistricts/FeatureServer/0",
"mesa_hp":"https://services2.arcgis.com/1gVyYKfYgW5Nxb1V/arcgis/rest/services/Historic_Properties/FeatureServer/0",
"tempe_hd":"https://services.arcgis.com/lQySeXwbBg53XWDi/arcgis/rest/services/Historic_District/FeatureServer/0",
"cg_hd":"https://gis.casagrandeaz.gov/arcgis/rest/services/Planning/Evergreen_Historic_District/FeatureServer/0",
"peo_7":"https://gis.peoriaaz.gov/arcgis/rest/services/CD/Peoria_Zoning/MapServer/7",
"peo_8":"https://gis.peoriaaz.gov/arcgis/rest/services/CD/Peoria_Zoning/MapServer/8",
"peo_13":"https://gis.peoriaaz.gov/arcgis/rest/services/CD/Peoria_Zoning/MapServer/13",
"peo_14":"https://gis.peoriaaz.gov/arcgis/rest/services/CD/Peoria_Zoning/MapServer/14",
"peo_15":"https://gis.peoriaaz.gov/arcgis/rest/services/CD/Peoria_Zoning/MapServer/15",
"buck_ov":"https://services1.arcgis.com/sixrqw8b8BHDvWq2/arcgis/rest/services/ZoningOverlay/FeatureServer/0",
"buck_di":"https://services1.arcgis.com/sixrqw8b8BHDvWq2/arcgis/rest/services/DowntownIncentiveDistrict/FeatureServer/0",
"sur_rr":"https://services.arcgis.com/rAkRDX3xCHZjZTGW/arcgis/rest/services/Rural_Residential_Overlay/FeatureServer/0",
"flag_hp":"https://services6.arcgis.com/CNNo1rxoi1NqCYkY/arcgis/rest/services/Historic_Property_(GIS_Data)/FeatureServer/0",
"yuma_hb":"https://services1.arcgis.com/tzW2OKwR84ufoH3y/arcgis/rest/services/HistoricBuildings_AGOL/FeatureServer/0",
"yuma_nhl":"https://services1.arcgis.com/tzW2OKwR84ufoH3y/arcgis/rest/services/Natonal_Historic_Landmarks/FeatureServer/0"}
out={}
for k,u in L.items():
    r={}
    try:
        m=requests.get(u,params={"f":"json"},headers=H,timeout=40).json()
        r["fields"]=[(f["name"],f["type"][13:]) for f in m.get("fields",[])]; r["geom"]=m.get("geometryType"); r["oid"]=m.get("objectIdField")
        e=m.get("extent") or {}
        g=requests.get(u+"/query",params={"where":"1=1","outFields":"*","returnGeometry":"false","resultRecordCount":"3","f":"json"},headers=H,timeout=40).json()
        r["sample"]=[f["attributes"] for f in g.get("features",[])]
        r["count"]=requests.get(u+"/query",params={"where":"1=1","returnCountOnly":"true","f":"json"},headers=H,timeout=40).json().get("count")
        gj=requests.get(u+"/query",params={"where":"1=1","outFields":"*","returnGeometry":"true","outSR":"4326","resultRecordCount":"2","f":"geojson"},headers=H,timeout=40)
        r["geojson_ok"]=gj.ok and '"FeatureCollection"' in gj.text; 
        try:
            fc=gj.json(); c=fc["features"][0]["geometry"]["coordinates"]
            while isinstance(c[0],list): c=c[0]
            r["pt"]=c
        except Exception as ex: r["pt"]=str(ex)[:80]
        cors=requests.get(u+"/query",params={"where":"1=1","returnCountOnly":"true","f":"json"},headers={**H,"Origin":"https://mochimunching.github.io"},timeout=40)
        r["cors"]=cors.headers.get("Access-Control-Allow-Origin")
    except Exception as ex: r["err"]=str(ex)
    out[k]=r; print(k,r.get("count"),r.get("geojson_ok"),r.get("cors"),r.get("pt"),flush=True)
json.dump(out,open("probe/zoning_probe10.json","w"),indent=1,default=str)
