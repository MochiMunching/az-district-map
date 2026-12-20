from playwright.sync_api import sync_playwright
import json, subprocess, time
r = subprocess.run(["python3", "scripts/pollen.py"], capture_output=True, text=True); print("pollen script:", r.returncode, r.stdout.strip(), r.stderr.strip()[:200])
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {"pollen_script": [r.returncode, r.stdout.strip()]}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,4000):'none'}})()")
def sec(t, a, b): i = t.find(a); j = t.find(b, i + 1) if b else -1; return t[i:j if j > i else i + 700][:900] if i >= 0 else ""
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block")
    errs = []
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')"); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld-2~env"); ready(pg); pg.wait_for_timeout(12000); out["env no pollen file"] = txt(pg, "#envBox")[:500]; pg.close()
    for nm, la, lo in [("Queen Creek fissures", 33.2550, -111.6000), ("Phoenix midtown", 33.4930, -112.0740), ("Tucson airport", 32.1200, -110.9400), ("Pima riparian", 32.3000, -111.0500)]:
        pg = page(); pg.goto(f"http://localhost:8766/#build~{la},{lo},{nm.replace(' ','%20')}"); ready(pg)
        try: pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=80000)
        except Exception: pass
        t = txt(pg, "#bhBody"); out["build " + nm] = {"lot": sec(t, "2. The lot", "3. Flood"), "ground": sec(t, "3. Flood", "💧"), "overlays": sec(t, "4. Overlay", "5. General")}
        print("build", nm, json.dumps(out["build " + nm])[:1400], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg)
    pg.evaluate("localStorage.setItem('azmap-saved', JSON.stringify([{lat:33.4590,lon:-112.0790,label:'Roosevelt'},{lat:32.2350,lon:-110.9550,label:'Tucson U'},{lat:33.2550,lon:-111.6000,label:'Queen Creek'}]))")
    pg.reload(); ready(pg); pg.wait_for_timeout(1500); pg.evaluate("document.querySelector('[data-tool=placescheck]').click()")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('pcBody');return e && !/Checking/.test(e.innerText)})()", timeout=120000)
    except Exception: pass
    out["places"] = txt(pg, "#pcBody"); pg.screenshot(path="probe/e2e9_places.png"); print("places", out["places"][:700], flush=True)
    pg.evaluate("document.querySelector('#plcheck [data-pcb]').click()")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=80000)
    except Exception: pass
    pg.click("#bhCmp"); pg.wait_for_timeout(500); pg.click("[data-bhp='0']")
    try: pg.wait_for_function("(()=>!document.getElementById('bhcPrint').disabled)()", timeout=90000); out["cmp print ready"] = True
    except Exception: out["cmp print ready"] = False
    with pg.expect_popup(timeout=15000) as pop: pg.click("#bhcPrint")
    w = pop.value; w.wait_for_timeout(1500); out["print popup"] = w.evaluate("document.body.innerText.slice(0,300)"); print("print", out["print popup"][:200], flush=True)
    pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#layers input[data-l=overlays]').click()"); pg.evaluate("azMap.setView([32.13,-110.94],12),0"); pg.wait_for_timeout(25000)
    out["ovSt"] = txt(pg, "#ovSt"); print("ov", out["ovSt"]); pg.screenshot(path="probe/e2e9_ov_tucson.png"); pg.close()
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e9.json", "w"), indent=1)
