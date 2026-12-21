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
    if False: pg.evaluate("document.querySelector('#layers input[data-l=radar]').click()"); pg.wait_for_timeout(6000); out["radar"] = txt(pg, "#rdSt"); out["radar tiles"] = pg.evaluate("[...document.querySelectorAll('img.leaflet-tile')].filter(i=>i.src.includes('mesonet')&&i.complete&&i.naturalWidth).length"); pg.screenshot(path="probe/e2e15_radar.png"); print("radar", out["radar"], out["radar tiles"], flush=True)
    pg.evaluate("document.querySelector('#layers input[data-l=radar]').click()")
    pg.evaluate("document.querySelector('#layers input[data-l=hitemp]').click()"); pg.wait_for_timeout(8000); pg.evaluate("(()=>{const m=document.getElementById('wxMode');m.value='gust';m.dispatchEvent(new Event('change'))})()"); pg.wait_for_timeout(8000); out["wx gust"] = txt(pg, "#htLeg") + " | " + txt(pg, "#htSt"); pg.screenshot(path="probe/e2e15_gust.png"); print("gust", out["wx gust"], flush=True)
    pg.evaluate("(()=>{const m=document.getElementById('wxMode');m.value='lo';m.dispatchEvent(new Event('change'))})()"); pg.wait_for_timeout(6000); out["wx lo"] = txt(pg, "#htSt"); pg.evaluate("document.querySelector('#layers input[data-l=hitemp]').click()")
    pg.evaluate("document.querySelector('#layers input[data-l=zips]').click()"); pg.evaluate("azMap.setView([33.45,-112.05],12),0"); pg.wait_for_timeout(15000); out["zips"] = txt(pg, "#zpSt"); pg.screenshot(path="probe/e2e15_zips.png"); print("zips", out["zips"], flush=True)
    pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld-2~env"); ready(pg); pg.wait_for_timeout(14000)
    t = txt(pg, "#envBox"); i = t.find("☀"); out["sun"] = t[i:i+160]; print("sun", out["sun"], flush=True)
    pg.evaluate("document.querySelector('.nrmd').open=true"); t0=time.time()
    try: pg.wait_for_function("(()=>!/Loading 30/.test(document.querySelector('.nrmd').innerText))()", timeout=90000)
    except Exception: pass
    out["normals secs"]=round(time.time()-t0,1); out["normals"] = txt(pg, ".nrmd")[:700]; print("normals", out["normals"][:500], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg)
    pg.evaluate("localStorage.setItem('azmap-saved', JSON.stringify([{lat:33.459,lon:-112.079,label:'Roosevelt'},{lat:32.235,lon:-110.955,label:'Tucson U'}]))")
    pg.reload(); ready(pg); pg.wait_for_timeout(1500); pg.click("#toolsMenu > summary"); pg.evaluate("document.querySelectorAll('#toolsMenu .tgrp').forEach(d=>d.open=true)"); pg.click("[data-tool=placescheck]")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('pcBody');return e && !/Checking/.test(e.innerText)})()", timeout=120000)
    except Exception: pass
    out["places"] = txt(pg, "#pcBody")[:500]; print("places", out["places"][:400], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e15.json", "w"), indent=1)
