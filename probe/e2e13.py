from playwright.sync_api import sync_playwright
import json, subprocess, time, datetime
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    ctx = b.new_context(viewport={"width": 1300, "height": 900}, service_workers="block")
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.setItem('azmap-home','off')")
    pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#layers input[data-l=rain]').click()"); pg.wait_for_timeout(12000)
    out["rain"] = pg.evaluate("document.getElementById('rnSt').textContent")
    pg.mouse.move(470, 610); pg.wait_for_timeout(600); out["rain tip"] = pg.evaluate("(()=>{const t=document.querySelector('.leaflet-tooltip');return t?t.innerText:''})()")
    pg.screenshot(path="probe/e2e13_rain.png"); print("rain", out["rain"], out["rain tip"], flush=True)
    pg.evaluate("document.querySelector('#layers input[data-l=rain]').click()"); pg.evaluate("document.querySelector('#layers input[data-l=airdays]').click()"); pg.wait_for_timeout(12000)
    out["air ld"] = pg.evaluate("document.getElementById('adSt').textContent")
    pg.click("#bCO"); pg.wait_for_timeout(12000); out["air co"] = pg.evaluate("document.getElementById('adSt').textContent"); pg.screenshot(path="probe/e2e13_airco.png"); print("air", out["air ld"], "|", out["air co"], flush=True); pg.close()
    # recent searches
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto("http://localhost:8766/#addr~33.45900,-112.07900,Roosevelt%20test"); ready(pg); pg.wait_for_timeout(3000)
    pg.goto("http://localhost:8766/#ld"); pg.wait_for_timeout(1500); pg.click("#q"); pg.wait_for_timeout(500)
    out["recent"] = pg.evaluate("document.getElementById('hits')?.innerText.slice(0,300)"); print("recent", out["recent"], flush=True); pg.close()
    # heat + bad air (faked responses)
    today = datetime.date.today().isoformat(); tom = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
    aq = {"current": {"us_aqi": 120, "pm2_5": 20, "pm10": 30, "ozone": 150, "dust": 5}, "hourly": {"time": [f"{today}T{h:02d}:00" for h in range(24)] + [f"{tom}T{h:02d}:00" for h in range(24)], "us_aqi": [60] * 15 + [130] * 9 + [50] * 24}}
    wx = {"current": {"temperature_2m": 108, "apparent_temperature": 110, "relative_humidity_2m": 10, "wind_speed_10m": 5, "wind_gusts_10m": 8}, "daily": {"time": [today, tom, "2099-01-01", "2099-01-02"], "temperature_2m_max": [112, 100, 99, 98], "temperature_2m_min": [85, 80, 80, 80], "apparent_temperature_max": [113, 101, 99, 98], "uv_index_max": [10, 10, 10, 10], "precipitation_probability_max": [0, 0, 0, 0]}}
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/air-quality-api.open-meteo.com/**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(aq)) if "current=" in r.request.url else r.continue_())
    pg.route("**/api.open-meteo.com/v1/forecast?latitude=*current=*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(wx)))
    pg.goto("http://localhost:8766/#ld-2~env"); ready(pg); pg.wait_for_timeout(10000)
    out["heatair"] = pg.evaluate("(()=>{const d=[...document.querySelectorAll('.dustb')].map(x=>x.innerText);return d.join(' || ')||'none'})()"); print("heatair", out["heatair"][:300], flush=True); pg.close()
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e13.json", "w"), indent=1)
