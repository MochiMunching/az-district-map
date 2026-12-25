from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1); out = {}
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []; pg = b.new_context(viewport={"width": 1300, "height": 900}, service_workers="block").new_page(); pg.on("pageerror", lambda e: errs.append((e.stack or str(e))[:300]))
    pg.goto("http://localhost:8766/#?l=reservoirs,flow,snowpack,drought,labels"); pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000); pg.wait_for_timeout(25000)
    out["key"] = pg.evaluate("document.getElementById('lkey').innerText")
    for k in ("rschart", "gchart", "rchart"):
        n = pg.evaluate("k=>{const c=[];azMap.eachLayer(l=>{const q=l.getPopup&&l.getPopup();if(q&&String(q.getContent()).includes('data-'+k))c.push(l)});if(c.length)c[0].openPopup();return c.length}", k); pg.wait_for_timeout(9000)
        out[k] = [n, pg.evaluate("(()=>{const e=document.querySelector('.leaflet-popup-content');if(!e)return null;const s=e.querySelector('svg');return [e.innerText, s&&s.getBoundingClientRect().right<=e.getBoundingClientRect().right+1]})()")]
        pg.screenshot(path=f"probe/e2e22_{k}.png")
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e22.json", "w"), indent=1)
