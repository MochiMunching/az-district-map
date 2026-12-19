from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,4000):'none'}})()")
def sec(t, a, b): i = t.find(a); j = t.find(b, i + 1) if b else -1; return t[i:j if j > i else i + 700][:900]
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block")
    errs = []
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')"); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#layers input[data-l=fissures]').click()"); pg.evaluate("azMap.setView([33.33,-111.60],12),0"); pg.wait_for_timeout(25000)
    out["fissures"] = txt(pg, "#fzSt"); pg.screenshot(path="probe/e2e8_fiss.png"); print("fiss", out["fissures"], flush=True); pg.close()
    for nm, la, lo in [("Phoenix midtown", 33.4930, -112.0740), ("Phoenix Arcadia", 33.5030, -111.9740), ("Gilbert", 33.3350, -111.7890), ("Tucson", 32.2350, -110.9550), ("Marana", 32.4050, -111.1100), ("Mohave rural", 35.0500, -114.3000)]:
        pg = page(); pg.goto(f"http://localhost:8766/#build~{la},{lo},{nm.replace(' ','%20')}"); ready(pg)
        try: pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=80000)
        except Exception: pass
        t = txt(pg, "#bhBody")
        out["build " + nm] = {"lot": sec(t, "2. The lot", "3. Flood"), "water": sec(t, "💧", "4. Overlay"), "plan": sec(t, "5. General", "6. Zoning"), "cases": sec(t, "6. Zoning", "A starting point")}
        print("build", nm, json.dumps(out["build " + nm])[:1500], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg)
    pg.evaluate("localStorage.setItem('azmap-saved', JSON.stringify([{lat:32.2350,lon:-110.9550,label:'Tucson test'}]))")
    pg.goto("http://localhost:8766/#build~33.4930,-112.0740,Midtown"); ready(pg)
    try: pg.wait_for_function("(()=>{const e=document.getElementById('bhBody');return e && !/Checking/.test(e.innerText)})()", timeout=80000)
    except Exception: pass
    pg.click("#bhCmp"); pg.wait_for_timeout(500); pg.click("[data-bhp='0']")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('bhcB');return e && !/Checking/.test(e.innerText)})()", timeout=90000)
    except Exception: pass
    out["compare"] = txt(pg, "#bhcmp")[:500]; pg.screenshot(path="probe/e2e8_cmp.png"); print("cmp", out["compare"][:300], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e8.json", "w"), indent=1)
