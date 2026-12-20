from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,3000):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block"); errs = []
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')"); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld-2~env"); ready(pg); pg.wait_for_timeout(15000)
    t = txt(pg, "#envBox"); i = t.find("Air quality, last 90"); out["env"] = t[i:i+700]; el = pg.query_selector("#envBox"); el.screenshot(path="probe/e2e11_env.png"); print("env", out["env"], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#city-tucson"); ready(pg); pg.wait_for_timeout(4000)
    out["city env tab"] = pg.evaluate("!!document.getElementById('envCity')"); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#layers input[data-l=pollen]').click()"); pg.evaluate("azMap.setView([33.45,-112.0],9),0"); pg.wait_for_timeout(4000)
    out["polSt"] = txt(pg, "#polSt"); pg.screenshot(path="probe/e2e11_pollen.png"); print("pol", out["polSt"], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#build~32.30,-111.05,Pima%20riparian"); ready(pg)
    try: pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=80000)
    except Exception: pass
    t = txt(pg, "#bhBody"); i = t.find("3. Flood"); out["pima ground"] = t[i:i+900]; print("pima", out["pima ground"][:600], flush=True)
    pg.evaluate("localStorage.setItem('azmap-saved', JSON.stringify([{lat:33.4590,lon:-112.0790,label:'Roosevelt'},{lat:32.2350,lon:-110.9550,label:'Tucson U'}]))"); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500); pg.evaluate("document.querySelector('[data-tool=placescheck]').click()")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('pcBody');return e && !/Checking/.test(e.innerText)})()", timeout=120000)
    except Exception: pass
    out["places"] = txt(pg, "#pcBody")[:600]
    with pg.expect_download(timeout=10000) as dl: pg.click("#pcCsv")
    out["csv"] = open(dl.value.path()).read()[:500]; print("places", out["places"][:400], "\ncsv", out["csv"], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e11.json", "w"), indent=1)
