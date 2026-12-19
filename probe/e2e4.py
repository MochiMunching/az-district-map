from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,1500):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block")
    errs = []
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')"); pg.close()
    # overlays everywhere
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#layers input[data-l=overlays]').click()"); pg.evaluate("azMap.setView([33.41,-111.83],14),0"); pg.wait_for_timeout(25000)
    out["ovSt"] = txt(pg, "#ovSt"); pg.screenshot(path="probe/e2e4_ov_mesa.png"); print("ov", out["ovSt"], flush=True); pg.close()
    # historic search
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('[data-tool=historic]').click()")
    pg.wait_for_function("(()=>{const e=document.getElementById('hpR');return e && /of/.test(e.innerText)})()", timeout=90000)
    out["hist all"] = txt(pg, "#hpR")[:300]
    pg.fill("#hpQ", "brinley"); pg.wait_for_timeout(600); out["hist brinley"] = txt(pg, "#hpR")[:500]
    pg.fill("#hpQ", "alhambra"); pg.wait_for_timeout(600); out["hist alhambra"] = txt(pg, "#hpR")[:400]
    pg.click("#hpR [data-hpi]"); pg.wait_for_timeout(2500); out["hist popup"] = txt(pg, ".leaflet-popup-content"); pg.screenshot(path="probe/e2e4_hist.png")
    print("hist", out["hist all"], out["hist brinley"][:200], out["hist popup"][:200], flush=True); pg.close()
    # permit trends citywide + area
    for nm, view in [("city", None), ("area", "azMap.setView([33.45,-112.07],14),0")]:
        pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
        if view: pg.evaluate(view); pg.wait_for_timeout(1000)
        pg.evaluate("document.querySelector('[data-tool=permtrend]').click()")
        try: pg.wait_for_function("(()=>{const e=document.getElementById('ptBody');return e && !/Counting/.test(e.innerText)})()", timeout=90000)
        except Exception: pass
        out["trend " + nm] = txt(pg, "#ptBody")[:600]; pg.screenshot(path=f"probe/e2e4_trend_{nm}.png"); print("trend", nm, out["trend " + nm][:300], flush=True); pg.close()
    # build here
    for nm, la, lo in [("Phoenix Roosevelt", 33.4590, -112.0790), ("Mesa Temple", 33.4120, -111.8180), ("Tucson", 32.2300, -110.9500), ("Unincorporated", 33.6000, -112.2800)]:
        pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
        pg.evaluate(f"(()=>{{const b=document.createElement('button'); b.dataset.bhere='{la},{lo},{nm}'; document.body.append(b); b.click();}})()")
        try: pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=60000)
        except Exception: pass
        out["build " + nm] = txt(pg, "#bhBody"); 
        if nm.startswith("Phoenix"): pg.screenshot(path="probe/e2e4_build.png")
        print("build", nm, out["build " + nm][:500], flush=True); pg.close()
    # address card button
    pg = page(); pg.goto("http://localhost:8766/#addr~33.45900,-112.07900,Test"); ready(pg); pg.wait_for_timeout(15000)
    out["addr button"] = pg.evaluate("!!document.querySelector('.adzon [data-bhere]')")
    try:
        pg.click(".adzon [data-bhere]"); pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=60000); out["addr opens"] = txt(pg, "#bhBody")[:200]
    except Exception as e: out["addr opens"] = str(e)[:200]
    print("addr", out["addr button"], out["addr opens"], flush=True); pg.close()
    # compare
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('[data-tool=zcompare]').click()")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('zcBody');return e && !/Adding/.test(e.innerText)})()", timeout=90000)
    except Exception: pass
    out["compare"] = txt(pg, "#zcBody"); pg.select_option("[data-zci='2']", "Flagstaff")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('zcBody');return e && !/Adding/.test(e.innerText) && /Flagstaff/.test(document.querySelector('#zcomp thead').innerText)})()", timeout=90000)
    except Exception: pass
    out["compare3"] = txt(pg, "#zcBody"); pg.screenshot(path="probe/e2e4_compare.png"); print("compare", out["compare3"][:500], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e4.json", "w"), indent=1)
