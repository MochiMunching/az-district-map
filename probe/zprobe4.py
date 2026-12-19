import requests, json, math, urllib.parse as up
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 az-district-map zoning check", "Origin": "https://mochimunching.github.io"})
Z = json.load(open("probe/zoning.json")); out = {}
def tile(lo, la, z):
    x = math.floor((lo + 180) / 360 * 2 ** z); y = math.floor((1 - math.log(math.tan(la * math.pi / 180) + 1 / math.cos(la * math.pi / 180)) / math.pi) / 2 * 2 ** z)
    x2lo = lambda x: x / 2 ** z * 360 - 180
    def y2la(y): n = math.pi - 2 * math.pi * y / 2 ** z; return 180 / math.pi * math.atan(.5 * (math.exp(n) - math.exp(-n)))
    return [x2lo(x), y2la(y + 1), x2lo(x + 1), y2la(y)]
for s in Z["services"]:
    r = {}
    try:
        e = s["ext"]; zz = max(13, s.get("minZ", 13))
        # a point inside: ask the service for one feature's label point / first vertex
        q = S.get(s["url"] + "/query", params={"where": s.get("where", "1=1"), "outFields": "*", "returnGeometry": "true", "outSR": "4326", "resultRecordCount": 1, "f": "json"}, timeout=40).json()
        g = q["features"][0]["geometry"]["rings"][0]; lo = sum(p[0] for p in g) / len(g); la = sum(p[1] for p in g) / len(g)
        r["pt"] = [la, lo]
        fl = ",".join(dict.fromkeys([x for x in [s.get("code"), s.get("desc"), s.get("gen"), s.get("label"), s.get("under"), s.get("jfield")] if x]))
        bb = tile(lo, la, zz); off = 180 / 256 / 2 ** zz
        u = f"{s['url']}/query?where={up.quote(s.get('where', '1=1'))}&geometry={','.join(f'{v:.6f}' for v in bb)}&geometryType=esriGeometryEnvelope&inSR=4326&spatialRel=esriSpatialRelIntersects&outFields={up.quote(fl)}&returnGeometry=true&outSR=4326&geometryPrecision=6&maxAllowableOffset={off:.8f}&f=geojson"
        t = S.get(u, timeout=60); j = t.json()
        r["tile_n"] = len(j.get("features", [])); r["tile_err"] = j.get("error"); r["exceeded"] = j.get("exceededTransferLimit") or (j.get("properties") or {}).get("exceededTransferLimit"); r["cors"] = t.headers.get("Access-Control-Allow-Origin"); r["kb"] = len(t.content) // 1024
        r["props"] = (j.get("features") or [{}])[0].get("properties"); r["has_id"] = "id" in (j.get("features") or [{}])[0]
        u2 = f"{s['url']}/query?where={up.quote(s.get('where', '1=1'))}&geometry={lo},{la}&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects&outFields=*&returnGeometry=false&f=json"
        p = S.get(u2, timeout=40); pj = p.json(); r["pt_n"] = len(pj.get("features", [])); r["pt_attr"] = {k: v for k, v in ((pj.get("features") or [{}])[0].get("attributes") or {}).items() if k in (s.get("code"), s.get("desc"), s.get("gen"), s.get("label"), s.get("under"), s.get("jfield"))}; r["pt_cors"] = p.headers.get("Access-Control-Allow-Origin")
    except Exception as ex: r["err"] = str(ex)[:300]
    out[s["id"]] = r; print(s["id"], {k: r.get(k) for k in ("tile_n", "kb", "cors", "pt_n", "err", "tile_err", "exceeded")}, flush=True)
json.dump(out, open("probe/zoning_probe4.json", "w"), indent=1, default=str)
