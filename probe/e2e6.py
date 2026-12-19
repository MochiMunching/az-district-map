from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,1800):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block")
    errs = []
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')"); pg.close()
    for nm, l, la, lo, z in [("flood_phx", "flood", 33.4900, -112.1700, 14), ("flood_tucson", "flood", 32.2600, -110.9900, 14), ("parcels_phx", "parcels", 33.4590, -112.0790, 17), ("parcels_tucson", "parcels", 32.2350, -110.9550, 17)]:
        pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
        pg.evaluate(f"document.querySelector('#layers input[data-l={l}]').click()"); pg.evaluate(f"azMap.setView([{la},{lo}],{z}),0"); pg.wait_for_timeout(25000)
        out[nm] = txt(pg, "#flSt" if l == "flood" else "#plSt")
        tips = []
        for x, y in [(650, 500), (500, 400), (300, 600), (420, 520)]:
            pg.mouse.move(x, y); pg.wait_for_timeout(500); t = pg.evaluate("(()=>{const t=document.querySelector('.leaflet-tooltip');return t?t.innerText:''})()")
            if t and t not in tips: tips.append(t)
        out[nm + " tips"] = tips; pg.screenshot(path=f"probe/e2e6_{nm}.png"); print(nm, out[nm], tips[:2], flush=True); pg.close()
    for nm, la, lo in [("Phoenix Roosevelt", 33.4590, -112.0790), ("Tucson", 32.2350, -110.9550), ("Prescott", 34.5400, -112.4685), ("Phoenix wash", 33.4900, -112.1700)]:
        pg = page(); pg.goto(f"http://localhost:8766/#build~{la},{lo},{nm.replace(' ','%20')}"); ready(pg)
        try: pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=70000)
        except Exception: pass
        t = txt(pg, "#bhBody"); i = t.find("2. The lot"); out["build " + nm] = t[i:i+800]
        if nm == "Phoenix Roosevelt": pg.screenshot(path="probe/e2e6_build.png")
        print("build", nm, out["build " + nm][:600], flush=True); pg.close()
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e6.json", "w"), indent=1)
