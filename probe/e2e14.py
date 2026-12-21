from playwright.sync_api import sync_playwright
import json, subprocess, time, datetime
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
    for l, sid in [("hitemp", "htSt"), ("aqf", "afSt"), ("fires", "fireCnt")]:
        pg.evaluate(f"document.querySelector('#layers input[data-l={l}]').click()"); pg.wait_for_timeout(12000); out[l] = txt(pg, "#" + sid); pg.screenshot(path=f"probe/e2e14_{l}.png"); print(l, out[l], flush=True)
        pg.evaluate(f"document.querySelector('#layers input[data-l={l}]').click()")
    pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.fill("#q", "85004"); pg.wait_for_timeout(500); out["zip hit"] = txt(pg, "#hits")[:200]; pg.keyboard.press("Enter")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('zipBody');return e && !/Looking up/.test(e.innerText)})()", timeout=60000)
    except Exception: pass
    out["zip"] = txt(pg, "#zipBody"); pg.screenshot(path="probe/e2e14_zip.png"); print("zip", out["zip hit"], "|", out["zip"][:600], flush=True)
    pg.fill("#q", "85142"); pg.wait_for_timeout(500); pg.keyboard.press("Enter")
    try: pg.wait_for_function("(()=>{const e=document.getElementById('zipBody');return e && !/Looking up/.test(e.innerText)})()", timeout=60000)
    except Exception: pass
    out["zip2"] = txt(pg, "#zipBody")[:500]; print("zip2", out["zip2"], flush=True); pg.close()
    pg = page(); pg.goto("http://localhost:8766/#ld-12~env"); ready(pg); pg.wait_for_timeout(15000)
    t = txt(pg, "#envBox"); i = t.find("Monsoon"); out["monsoon"] = t[i:i+400]; print("monsoon", out["monsoon"], flush=True); pg.close()
    # freeze with faked forecast
    tod = datetime.date.today(); ds = [(tod + datetime.timedelta(days=k)).isoformat() for k in range(4)]
    wx = {"current": {"temperature_2m": 40, "apparent_temperature": 35, "relative_humidity_2m": 40, "wind_speed_10m": 5, "wind_gusts_10m": 8}, "daily": {"time": ds, "temperature_2m_max": [50, 48, 55, 60], "temperature_2m_min": [30, 26, 35, 38], "apparent_temperature_max": [48, 45, 53, 58], "uv_index_max": [3, 3, 3, 3], "precipitation_probability_max": [0, 0, 0, 0]}}
    pg = page(); pg.route("**/api.open-meteo.com/v1/forecast?latitude=*current=*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(wx)))
    pg.goto("http://localhost:8766/#ld-7~env"); ready(pg); pg.wait_for_timeout(9000); out["freeze"] = txt(pg, ".frz"); print("freeze", out["freeze"][:300], flush=True)
    # recent tools
    pg.click("#toolsMenu > summary"); pg.evaluate("document.querySelectorAll('#toolsMenu .tgrp').forEach(d=>d.open=true)"); pg.click("[data-tool=fresh]"); pg.wait_for_timeout(800)
    pg.evaluate("document.querySelectorAll('.cmpwrap').forEach(x=>x.hidden=true)"); pg.click("#toolsMenu > summary"); pg.wait_for_timeout(500); out["recent tools"] = txt(pg, ".trecent"); pg.screenshot(path="probe/e2e14_recent.png"); print("recent tools", out["recent tools"], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e14.json", "w"), indent=1)
