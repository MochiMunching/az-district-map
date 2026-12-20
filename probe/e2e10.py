from playwright.sync_api import sync_playwright
import json, subprocess, time, requests
f = requests.get("https://gis.maricopa.gov/arcgis/rest/services/PND/PlanNet/MapServer/63/query", params={"where": "1=1", "outFields": "fisstype", "returnGeometry": "true", "outSR": "4326", "resultRecordCount": "1", "f": "json"}, timeout=40).json()
lo, la = f["features"][0]["geometry"]["paths"][0][0]; la2 = la + 0.0009   # about 100 m north of a fissure vertex
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {"fissure_vertex": [la, lo]}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,4000):'none'}})()")
def sec(t, a, b): i = t.find(a); j = t.find(b, i + 1) if b else -1; return t[i:j if j > i else i + 700][:900] if i >= 0 else ""
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block"); errs = []
    for nm, a, o in [("near fissure", la2, lo), ("Tucson airport", 32.1200, -110.9400), ("Tucson U", 32.2350, -110.9550)]:
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto(f"http://localhost:8766/#build~{a},{o},{nm.replace(' ','%20')}"); ready(pg)
        try: pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=80000)
        except Exception: pass
        t = txt(pg, "#bhBody"); out[nm] = {"ground": sec(t, "3. Flood", "💧"), "overlays": sec(t, "4. Overlay", "5. General")}; print(nm, json.dumps(out[nm])[:900], flush=True); pg.close()
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e10.json", "w"), indent=1)
