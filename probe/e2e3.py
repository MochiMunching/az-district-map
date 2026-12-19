from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block")
    errs = []
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')"); pg.close()
    def layer(name, l, la, lo, z):
        pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
        pg.evaluate(f"(()=>{{const i=document.querySelector('#layers input[data-l={l}]'); if(!i.checked) i.click();}})()"); pg.evaluate(f"azMap.setView([{la},{lo}],{z}),0"); pg.wait_for_timeout(20000)
        out["layer " + name] = pg.evaluate("[...document.querySelectorAll('#ovSt,#pmSt')].map(e=>e.id+': '+e.textContent).join(' | ')")
        tips = []
        for x, y in [(650, 500), (500, 400), (800, 600), (600, 450), (700, 520), (560, 560), (760, 430)]:
            pg.mouse.move(x, y); pg.wait_for_timeout(500); t = pg.evaluate("(()=>{const t=document.querySelector('.leaflet-tooltip');return t?t.innerText:''})()")
            if t and t not in tips: tips.append(t)
        out["tip " + name] = tips[:3]
        pg.screenshot(path=f"probe/e2e3_{name}.png"); print(name, out["layer " + name], tips[:2], flush=True); pg.close()
    layer("overlays_phoenix", "overlays", 33.4600, -112.0700, 13)
    layer("overlays_tucson", "overlays", 32.2300, -110.9600, 13)
    layer("permits_phoenix", "permits", 33.4500, -112.0700, 15)
    layer("permits_phx_north", "permits", 33.6400, -112.1200, 15)
    for city in ["Tempe", "Mesa", "Tucson", "Flagstaff", "Gilbert", "Phoenix", "Pima"]:
        pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
        key = "co:Pima" if city == "Pima" else city
        lat = 32.23 if city in ("Tucson", "Pima") else 35.2 if city == "Flagstaff" else 33.42
        pg.evaluate(f"azMap.setView([{lat},-111.9],10),0")
        pg.evaluate(f"(()=>{{const b=document.createElement('button'); b.dataset.zbreak={json.dumps(key)}; document.body.append(b); b.click();}})()")
        try: pg.wait_for_function("(()=>{const e=document.getElementById('zbBody');return e && !/Adding up/.test(e.innerText)})()", timeout=60000)
        except Exception: pass
        out["break " + city] = pg.evaluate("(()=>{const e=document.getElementById('zbBody');return e?e.innerText.replace(/\\s+/g,' ').slice(0,700):'none'})()")
        if city == "Tempe": pg.screenshot(path="probe/e2e3_break_tempe.png")
        print(city, out["break " + city][:300], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg)
    pg.evaluate("localStorage.setItem('azmap-saved', JSON.stringify([{lat:33.4484,lon:-112.074,label:'Downtown test'},{lat:33.43,lon:-112.55,label:'Buckeye test'}])); localStorage.setItem('azmap-zwatch', JSON.stringify(['Tucson','Gilbert']))")
    pg.reload(); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("(()=>{const b=document.querySelector('[data-tool=zalerts]'); b.click();})()")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('zaBody');return e && !/Checking/.test(e.innerText)})()", timeout=90000)
    except Exception: pass
    out["alerts"] = pg.evaluate("(()=>{const e=document.getElementById('zaBody');return e?e.innerText.replace(/\\s+/g,' ').slice(0,1500):'none'})()")
    out["alerts n"] = pg.evaluate("document.querySelectorAll('#zaBody .zcase').length")
    pg.screenshot(path="probe/e2e3_alerts.png"); print("alerts", out["alerts n"], out["alerts"][:500], flush=True)
    pg.evaluate("(()=>{const b=document.querySelector('#zalerts [data-x]'); b&&b.click();})()"); pg.wait_for_timeout(1500)
    out["badge"] = pg.evaluate("(()=>{const b=document.getElementById('toolsNew');return b?[b.hidden,b.textContent]:null})()")
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e3.json", "w"), indent=1)
