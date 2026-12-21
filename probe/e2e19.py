from playwright.sync_api import sync_playwright
import json, subprocess, time, os
subprocess.run(["python3", "scripts/drought.py"], check=False)
os.makedirs("probe", exist_ok=True); import shutil
if os.path.exists("data/drought.json"): shutil.copy("data/drought.json", "probe/drought.json")
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {"drought_size": os.path.getsize("data/drought.json") if os.path.exists("data/drought.json") else None}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,3000):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    ctx = b.new_context(viewport={"width": 1300, "height": 900}, service_workers="block")
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e) + " @ " + (e.stack or "")[:300]))
    pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off'); localStorage.setItem('azmap-wn','r28'); localStorage.setItem('azmap-saved', JSON.stringify([{lat:35.198,lon:-111.651,label:'Flagstaff'},{lat:32.22,lon:-110.97,label:'Tucson'}]))")
    pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
    for l, sid, leg in [("reservoirs", "rsSt", "rsLeg"), ("drought", "dmSt", "dmLeg"), ("snowpack", "spSt", "spLeg"), ("flow", "fwSt", "fwLeg"), ("quakes", "eqSt", "eqLeg")]:
        pg.evaluate(f"document.querySelector('#layers input[data-l={l}]').click()"); pg.wait_for_timeout(16000)
        out[l] = txt(pg, "#" + sid); out[l + " legend"] = txt(pg, "#" + leg)[-500:]; print(l, out[l], flush=True)
        if l == "flow":
            pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
            pg.evaluate("(()=>{let c=[];azMap.eachLayer(l=>{const p=l.getPopup&&l.getPopup();if(p&&String(p.getContent()).includes('data-gchart'))c.push(l)});out=c.length;c[Math.floor(c.length/3)].openPopup();return out})()"); pg.wait_for_timeout(8000)
            out["gauge popup"] = txt(pg, ".leaflet-popup-content"); out["gauge svg"] = pg.evaluate("!!document.querySelector('.leaflet-popup-content [data-gchart] svg')")
        if l == "quakes":
            pg.evaluate("document.getElementById('eqYear').click()"); pg.wait_for_timeout(8000); out["quake year"] = txt(pg, "#qyBody")[:600]
            pg.evaluate("document.getElementById('qyMin').value='3'; document.getElementById('qyMin').dispatchEvent(new Event('change'))"); out["quake year m3"] = txt(pg, "#qyBody")[:200]
            pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
        pg.screenshot(path=f"probe/e2e19_{l}.png")
        if l in ("drought", "reservoirs"): pg.evaluate(f"document.querySelector('#layers input[data-l={l}]').click()")
    pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1000)
    pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
    pg.wait_for_timeout(3000); pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())"); pg.evaluate("document.querySelector('#toolsMenu').open=true; document.querySelectorAll('#toolsMenu .tgrp').forEach(d=>d.open=true); document.querySelector('[data-tool=placescheck]').click()"); pg.wait_for_timeout(25000)
    pg.evaluate("document.querySelectorAll('.dayl').forEach(d=>d.open=true)"); out["sun table"] = txt(pg, "#pcBody")[-700:]
    out["dot select"] = pg.evaluate("document.getElementById('pcDotLv') && document.getElementById('pcDotLv').value")
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e19.json", "w"), indent=1)
