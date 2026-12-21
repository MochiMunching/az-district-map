from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,1500):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    ctx = b.new_context(viewport={"width": 1300, "height": 900}, service_workers="block")
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')")
    for d in ("7", "6", "2"):
        pg.goto(f"http://localhost:8766/#ld-{d}"); ready(pg); pg.wait_for_timeout(5000); out["strip ld" + d] = txt(pg, ".alslot")
    pg.click(".alstrip") if pg.query_selector(".alstrip") else None; pg.wait_for_timeout(9000)
    t = txt(pg, "#envBox"); i = t.find("Next 24"); out["hourly"] = t[i:i+120]; j = t.find("AZ 511"); out["511"] = t[max(0, j-80):j+20]
    el = pg.query_selector("#envBox"); el.screenshot(path="probe/e2e17_env.png"); print(out, flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#layers input[data-l=quakes]').click()"); pg.wait_for_timeout(8000); out["quakes"] = txt(pg, "#eqSt"); print("quakes", out["quakes"], flush=True)
    pg.evaluate("document.querySelector('#layers input[data-l=quakes]').click()")
    pg.evaluate("localStorage.setItem('azmap-wxmode','snow')"); pg.evaluate("document.querySelector('#layers input[data-l=hitemp]').click()"); pg.wait_for_timeout(9000)
    out["snow"] = pg.evaluate("[...document.querySelectorAll('.adn span')].map(s=>s.textContent).filter(t=>t!=='0').slice(0,12)"); pg.evaluate("azMap.setView([35.2,-111.7],8),0"); pg.wait_for_timeout(1000); pg.screenshot(path="probe/e2e17_snow.png")
    pg.evaluate("(()=>{const m=document.getElementById('wxMode');m.value='gust';m.dispatchEvent(new Event('change'))})()"); pg.wait_for_timeout(8000); out["arrows"] = pg.evaluate("document.querySelectorAll('.wda').length"); pg.screenshot(path="probe/e2e17_gust.png"); print("snow", out["snow"], "arrows", out["arrows"], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg)
    pg.evaluate("localStorage.setItem('azmap-saved', JSON.stringify([{lat:35.198,lon:-111.651,label:'Flagstaff'},{lat:34.25,lon:-110.03,label:'Show Low'}]))")
    pg.reload(); ready(pg); pg.wait_for_timeout(12000); out["auto toast"] = pg.evaluate("document.getElementById('toast')?.textContent || ''"); print("toast", out["auto toast"], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e17.json", "w"), indent=1)
