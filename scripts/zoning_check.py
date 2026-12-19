"""Weekly check of the zoning map services listed in data/zoning.json.

Each city's or county's zoning service is asked for its number of districts. The result goes to
data/zoning_status.json, which the map reads so it can skip a service that has stopped answering and
say so, instead of leaving a blank map. A service that fails is tried again three times before it's
marked down. Run: python scripts/zoning_check.py
"""
import json, time, pathlib, datetime, requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
Z = json.loads((ROOT / "data/zoning.json").read_text())
S = requests.Session(); S.headers["User-Agent"] = "az-district-map zoning check (github.com/MochiMunching/az-district-map)"
out = {"checked": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"), "services": {}}
for s in Z["services"] + ([Z["plan"]] if Z.get("plan") else []) + [dict(c, id="case_" + c["id"]) for c in Z.get("cases", [])] + [dict(o, id="ov_" + o["id"]) for o in Z.get("overlays", [])] + ([Z["permits"]] if Z.get("permits") else []) + [dict(x, id="parcel_" + x["id"]) for x in Z.get("parcels", [])] + [dict(x, id="sub_" + x["id"]) for x in Z.get("subdivisions", [])] + ([Z["flood"]] if Z.get("flood") else []) + [dict(x, id="haz_" + x["id"]) for x in Z.get("hazards", [])] + [dict(x, id="water_" + x["id"]) for x in Z.get("water", [])] + [dict(x, id="plan_" + x["id"]) for x in Z.get("plans2", [])]:
    res = {"ok": False}
    for attempt in range(3):
        t0 = time.time()
        try:
            r = S.get(s["url"] + "/query", params={"where": s.get("where", "1=1"), "returnCountOnly": "true", "f": "json"}, timeout=45)
            j = r.json()
            if "count" in j:
                res = {"ok": j["count"] > 0, "n": j["count"], "ms": int((time.time() - t0) * 1000)}
                if not res["ok"]: res["err"] = "no districts"
                break
            res = {"ok": False, "err": str(j.get("error", {}).get("message") or r.status_code)[:120]}
        except Exception as e:
            res = {"ok": False, "err": str(e)[:120]}
        time.sleep(5)
    out["services"][s["id"]] = res
    print(s["id"], res, flush=True)
(ROOT / "data/zoning_status.json").write_text(json.dumps(out, separators=(",", ":")))
bad = [k for k, v in out["services"].items() if not v["ok"]]
print(f"{len(out['services']) - len(bad)} of {len(out['services'])} services answering" + (f"; down: {', '.join(bad)}" if bad else ""))
