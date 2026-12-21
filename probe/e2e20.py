from playwright.sync_api import sync_playwright
import json, subprocess, time, os, shutil
subprocess.run(["python3", "scripts/smoke.py"], check=False)
if os.path.exists("data/smoke.json"): shutil.copy("data/smoke.json", "probe/smoke.json")
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,9000):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    ctx = b.new_context(viewport={"width": 1300, "height": 900}, service_workers="block")
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e) + " @ " + (e.stack or "")[:300]))
    pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')")
    pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(3000); pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
    out["groups"] = pg.evaluate("[...document.querySelectorAll('#layers .lgrp')].map(g=>g.querySelector('summary').innerText.replace(/\\s+/g,' ')+' :: '+[...g.querySelectorAll('input[data-l]')].map(i=>i.dataset.l).join(','))")
    out["ungrouped"] = pg.evaluate("[...document.querySelectorAll('#layers input[data-l]')].filter(i=>!i.closest('.lgrp')).map(i=>i.dataset.l)")
    pg.evaluate("document.querySelector('#layers input[data-l=smoke]').click()"); pg.wait_for_timeout(5000); out["smoke"] = txt(pg, "#smSt"); out["smoke legend"] = txt(pg, "#smLeg")
    pg.evaluate("document.querySelector('#layers input[data-l=smoke]').click()")
    pg.evaluate("document.querySelector('#layers input[data-l=flow]').click()"); pg.wait_for_timeout(18000); out["flow"] = txt(pg, "#fwSt")
    out["rchart n"] = pg.evaluate("(()=>{let c=[];azMap.eachLayer(l=>{const p=l.getPopup&&l.getPopup();if(p&&String(p.getContent()).includes('data-rchart'))c.push(l)});if(c.length)c[0].openPopup();return c.length})()")
    pg.wait_for_timeout(8000); out["rchart"] = txt(pg, ".leaflet-popup-content"); out["rchart svg"] = pg.evaluate("!!document.querySelector('.leaflet-popup-content [data-rchart] svg')")
    pg.screenshot(path="probe/e2e20_rchart.png")
    pg.evaluate("document.querySelector('#toolsMenu').open=true; document.querySelectorAll('#toolsMenu .tgrp').forEach(d=>d.open=true); document.querySelector('[data-tool=watersum]').click()"); pg.wait_for_timeout(15000)
    out["water summary"] = txt(pg, "#wsBody")[:1500]; pg.screenshot(path="probe/e2e20_ws.png"); pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
    for hsh in ["#ld-23~env", "#ld-6~env", "#co-Yuma~env"]:
        pg.goto("http://localhost:8766/" + hsh); ready(pg); pg.wait_for_timeout(18000); t = txt(pg, "#envBox")
        i = t.find("Drought this week"); j = t.find("🌵"); k = t.find("lit ·")
        out[hsh] = (t[i:i+260] if i >= 0 else t[j:j+200] if j >= 0 else "NO DROUGHT LINE") + " || " + (t[k-40:k+140] if k >= 0 else "NO MOON")
        print(hsh, out[hsh], flush=True)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e20.json", "w"), indent=1)
