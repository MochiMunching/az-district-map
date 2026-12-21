from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,9000):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    ctx = b.new_context(viewport={"width": 1300, "height": 900}, service_workers="block")
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)+" @ "+(e.stack or "")[:400])); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')")
    pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    for l, sid in [("flow", "fwSt"), ("snowpack", "spSt")]:
        pg.evaluate(f"document.querySelector('#layers input[data-l={l}]').click()"); pg.wait_for_timeout(15000); out[l] = txt(pg, "#" + sid)
        out[l + " sample"] = pg.evaluate("(()=>{const m=[...document.querySelectorAll('.leaflet-interactive, .adn')];return m.length})()"); pg.screenshot(path=f"probe/e2e18_{l}.png"); print(l, out[l], flush=True)
        pg.evaluate(f"document.querySelector('#layers input[data-l={l}]').click()")
    pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld-7~env"); ready(pg); pg.wait_for_timeout(16000)
    t = txt(pg, "#envBox"); i = t.find("Earthquakes within"); out["quakes near"] = t[i:i+400] if i >= 0 else t[t.find("🌐"):t.find("🌐")+200]; j = t.find("Daylight"); out["daylight"] = t[j:j+60]
    pg.evaluate("document.querySelectorAll('.nrmd')[1].open=true"); pg.wait_for_timeout(500); out["daylight open"] = txt(pg, ".nrmd:nth-of-type(2)")[:300]
    print(out["quakes near"], "|", out["daylight open"], flush=True); pg.close()
    m = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, service_workers="block"); pg = m.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)+" @ "+(e.stack or "")[:400]))
    pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.setItem('azmap-home','off'); localStorage.setItem('azmap-saved', JSON.stringify([{lat:35.198,lon:-111.651,label:'Flagstaff'},{lat:34.25,lon:-110.03,label:'Show Low'}]))")
    pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(20000)
    out["dot"] = pg.evaluate("document.querySelector('#tabbar [data-tb=places]').className + ' | ' + document.querySelector('#tabbar [data-tb=places]').getAttribute('aria-label')")
    out["nws flag show low"] = pg.evaluate("fetch('https://api.weather.gov/alerts/active?point=34.25,-110.03').then(r=>r.json()).then(j=>j.features.map(f=>f.properties.event))")
    pg.screenshot(path="probe/e2e18_dot.png"); print("dot", out["dot"], out["nws flag show low"], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e18.json", "w"), indent=1)
