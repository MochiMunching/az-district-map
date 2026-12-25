from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1); out = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_context(viewport={"width": 1300, "height": 900}, service_workers="block").new_page()
    pg.on("response", lambda r: out.append(["resp", r.status, r.url[-60:], round(time.time() - t0, 1)]) if "/nwis/dv" in r.url else None); pg.on("requestfailed", lambda r: out.append(["fail", r.failure, r.url[-60:], round(time.time() - t0, 1)]) if "/nwis/dv" in r.url else None)
    t0 = time.time(); pg.goto("http://localhost:8766/#?l=flow,labels"); pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000); pg.wait_for_timeout(15000)
    for i in (0, 60, 150):
        out.append(["open", i, round(time.time() - t0, 1)]); pg.evaluate("i=>{const c=[];azMap.eachLayer(l=>{const q=l.getPopup&&l.getPopup();if(q&&String(q.getContent()).includes('data-gchart'))c.push(l)});c[i].openPopup()}", i)
        for w in range(20):
            pg.wait_for_timeout(2000); t = pg.evaluate("(document.querySelector('.leaflet-popup-content')||{}).innerText||''")
            if "Loading" not in t: break
        out.append([round(time.time() - t0, 1), t[:160], pg.evaluate("!!document.querySelector('[data-gchart] svg')")])
    b.close()
srv.terminate(); json.dump(out, open("probe/e2e22.json", "w"), indent=0)
