from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,2500):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block")
    errs = []
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')"); pg.close()
    for nm, la, lo in [("Phoenix Roosevelt", 33.4590, -112.0790), ("Queen Creek fissure area", 33.2700, -111.5500), ("Apache Junction", 33.4150, -111.5500), ("Lake Havasu", 34.4850, -114.3250), ("Bullhead", 35.1400, -114.5650), ("Tucson", 32.2350, -110.9550), ("Rural Pinal", 32.70, -111.55)]:
        pg = page(); pg.goto(f"http://localhost:8766/#build~{la},{lo},{nm.replace(' ','%20')}"); ready(pg)
        try: pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=80000)
        except Exception: pass
        t = txt(pg, "#bhBody"); out["build " + nm] = t[:300] + " ||| " + t[t.find("3. Flood"):t.find("4. Overlay")][:1100] + " ||| " + t[t.find("2. The lot"):t.find("3. Flood")][:500]
        if nm.startswith("Queen"): pg.screenshot(path="probe/e2e7_build.png")
        print("build", nm, out["build " + nm][:900], flush=True); pg.close()
    for nm, la, lo in [("Lake Havasu", 34.4850, -114.3250), ("Bullhead", 35.1400, -114.5650)]:
        pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
        pg.evaluate("document.querySelector('#layers input[data-l=zoning]').click()"); pg.evaluate(f"azMap.setView([{la},{lo}],15),0"); pg.wait_for_timeout(20000)
        out["zlayer " + nm] = txt(pg, "#zonSt"); pg.screenshot(path=f"probe/e2e7_z_{nm.replace(' ','')}.png"); print(nm, out["zlayer " + nm], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("(()=>{const b=document.createElement('button'); b.dataset.zbreak='Lake Havasu City'; document.body.append(b); b.click();})()")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('zbBody');return e && !/Adding up/.test(e.innerText)})()", timeout=60000)
    except Exception: pass
    out["break LHC"] = txt(pg, "#zbBody")[:400]; print(out["break LHC"], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e7.json", "w"), indent=1)
