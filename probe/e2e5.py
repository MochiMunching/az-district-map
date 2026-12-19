from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,1600):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block")
    errs = []
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')"); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#layers input[data-l=overlays]').click()"); pg.evaluate("azMap.setView([33.54,-112.36],11),0"); pg.wait_for_timeout(30000)
    out["ovSt"] = txt(pg, "#ovSt"); pg.screenshot(path="probe/e2e5_ov_luke.png"); print("ov", out["ovSt"], flush=True); pg.close()
    for nm, la, lo in [("Phoenix Roosevelt", 33.4590, -112.0790), ("Luke area", 33.5600, -112.3900), ("Tucson DM", 32.1900, -110.8700), ("Phoenix big lot", 33.6700, -112.0300), ("Unincorporated RU-43", 33.6000, -112.2800)]:
        pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
        pg.evaluate(f"(()=>{{const b=document.createElement('button'); b.dataset.bhere='{la},{lo},{nm}'; document.body.append(b); b.click();}})()")
        try: pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=60000)
        except Exception: pass
        t = txt(pg, "#bhBody"); i = t.find("2. The lot"); out["build " + nm] = t[i:i+900]
        if nm == "Luke area":
            pg.screenshot(path="probe/e2e5_build_luke.png")
        if nm == "Phoenix Roosevelt":
            pg.click("#bhSave"); pg.wait_for_timeout(500); out["notes"] = pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('azmap-notes')||'{}'))")
        print("build", nm, out["build " + nm][:600], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('[data-tool=notes]') ? document.querySelector('[data-tool=notes]').click() : 0"); pg.wait_for_timeout(1000); out["notes dlg"] = txt(pg, "#notes")[:300]; pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('[data-tool=historic]').click()")
    pg.wait_for_function("(()=>{const e=document.getElementById('hpR');return e && /of/.test(e.innerText)})()", timeout=90000)
    pg.fill("#hpQ", "brinley"); pg.wait_for_timeout(800); out["walk btn"] = pg.evaluate("!!document.getElementById('hpWalk')")
    if out["walk btn"]:
        pg.click("#hpWalk"); pg.wait_for_timeout(3000); out["walk"] = txt(pg, "#walkd")[:600]; pg.screenshot(path="probe/e2e5_walk.png")
    print("walk", out["walk btn"], out.get("walk", "")[:300], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg)
    pg.evaluate("localStorage.setItem('azmap-saved', JSON.stringify([{lat:33.4484,lon:-112.074,label:'Downtown test'}])); localStorage.setItem('azmap-zwatch', JSON.stringify(['Gilbert']))")
    pg.reload(); ready(pg); pg.wait_for_timeout(1500); pg.evaluate("document.querySelector('[data-tool=zalerts]').click()")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('zaBody');return e && !/Checking/.test(e.innerText)})()", timeout=90000)
    except Exception: pass
    out["zaAll"] = pg.evaluate("!!document.getElementById('zaAll')")
    if out["zaAll"]: pg.click("#zaAll"); pg.wait_for_timeout(3000); pg.screenshot(path="probe/e2e5_alertsmap.png")
    print("alerts map", out["zaAll"], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e5.json", "w"), indent=1)
