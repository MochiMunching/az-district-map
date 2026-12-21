from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,2000):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    ctx = b.new_context(viewport={"width": 1300, "height": 900}, service_workers="block")
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')")
    pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#layers input[data-l=nws]').click()"); pg.wait_for_timeout(20000); out["nws"] = txt(pg, "#nwSt") + " | " + txt(pg, "#nwLeg"); pg.screenshot(path="probe/e2e16_nws.png"); print("nws", out["nws"], flush=True)
    pg.evaluate("document.querySelector('#layers input[data-l=nws]').click()")
    pg.evaluate("document.querySelector('#layers input[data-l=radar]').click()"); pg.wait_for_timeout(2000); pg.evaluate("document.getElementById('rdPlay').click()"); pg.wait_for_timeout(6000)
    out["radar anim"] = [txt(pg, "#rdSt"), pg.evaluate("[...document.querySelectorAll('img.leaflet-tile')].filter(i=>i.src.includes('-m')).length")]; pg.wait_for_timeout(1500); out["radar anim2"] = txt(pg, "#rdSt")
    pg.evaluate("document.getElementById('rdPlay').click()"); pg.wait_for_timeout(1000); out["radar stop"] = txt(pg, "#rdSt") + " | " + txt(pg, "#rdPlay"); print("radar", out["radar anim"], out["radar anim2"], out["radar stop"], flush=True)
    pg.evaluate("document.querySelector('#layers input[data-l=radar]').click()")
    pg.evaluate("document.querySelector('#layers input[data-l=hitemp]').click()"); pg.wait_for_timeout(5000); pg.evaluate("document.getElementById('wxRank').click()"); pg.wait_for_timeout(5000); out["rank"] = txt(pg, "#wrBody")[:600]; print("rank", out["rank"][:400], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg)
    pg.evaluate("localStorage.setItem('azmap-saved', JSON.stringify([{lat:33.459,lon:-112.079,label:'Roosevelt'},{lat:35.198,lon:-111.651,label:'Flagstaff'}]))")
    pg.reload(); ready(pg); pg.wait_for_timeout(1500); pg.click("#toolsMenu > summary"); pg.evaluate("document.querySelectorAll('#toolsMenu .tgrp').forEach(d=>d.open=true)"); pg.click("[data-tool=placescheck]")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('pcBody');return e && !/Checking/.test(e.innerText)})()", timeout=120000)
    except Exception: pass
    out["places"] = txt(pg, "#pcBody")[:600]; print("places", out["places"][:500], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e16.json", "w"), indent=1)
