from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    ctx = b.new_context(viewport={"width": 1300, "height": 900}, service_workers="block")
    for l, sid in [("uv", "uvSt"), ("airdays", "adSt")]:
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.setItem('azmap-home','off')")
        pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
        pg.evaluate(f"document.querySelector('#layers input[data-l={l}]').click()"); pg.wait_for_timeout(15000)
        out[l] = pg.evaluate(f"document.getElementById('{sid}').textContent")
        pg.screenshot(path=f"probe/e2e12_{l}.png"); print(l, out[l], flush=True); pg.close()
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    fake = {"features": [{"properties": {"event": "Dust Storm Warning", "severity": "Severe", "ends": "2026-12-20T23:00:00-07:00", "areaDesc": "Test", "description": "test", "geocode": {"SAME": ["004013"]}}}]}
    pg.route("**/alerts/active**", lambda r: r.fulfill(status=200, content_type="application/geo+json", body=json.dumps(fake)))
    pg.goto("http://localhost:8766/#ld-2~env"); ready(pg); pg.wait_for_timeout(9000)
    out["dust"] = pg.evaluate("(()=>{const d=document.querySelector('.dustb');return d?d.innerText:'none'})()"); pg.screenshot(path="probe/e2e12_dust.png"); print(out["dust"]); pg.close()
    m = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, service_workers="block"); pg = m.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.setItem('azmap-home','off')"); pg.goto("http://localhost:8766/#ld-2~env"); ready(pg); pg.wait_for_timeout(12000); pg.screenshot(path="probe/e2e12_mob_env.png", full_page=False)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e12.json", "w"), indent=1)
