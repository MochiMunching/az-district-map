from playwright.sync_api import sync_playwright
import json, subprocess, time, copy
# test-only data: a second drought week and a smoke plume over Yuma/LD 23, so the new pieces render
H = json.load(open("data/drought_history.json")); w = copy.deepcopy(H["weeks"][0]); w["date"] = "2026-12-10"; w["areas"] = [a for a in w["areas"] if a["dm"] == 0]; H["weeks"].insert(0, w)
json.dump(H, open("data/drought_history.json", "w"))
json.dump({"date": "2026-12-23", "plumes": [{"d": "Medium", "r": [[-115, 32], [-113, 32], [-113, 33.5], [-115, 33.5], [-115, 32]]}]}, open("data/smoke.json", "w"))
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
def txt(pg, sel): return pg.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e?e.innerText.replace(/\\s+/g,' ').slice(0,9000):'none'}})()")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    ctx = b.new_context(viewport={"width": 1300, "height": 900}, service_workers="block")
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e) + " @ " + (e.stack or "")[:300]))
    pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off'); localStorage.setItem('azmap-saved', JSON.stringify([{lat:32.69,lon:-114.62,label:'Yuma'},{lat:36.13,lon:-111.24,label:'Tuba City'},{lat:33.45,lon:-112.07,label:'Phoenix'}]))")
    pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(3000); pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
    out["sets"] = txt(pg, "#layers .lsets")
    pg.evaluate("document.querySelector('#layers .lsc[data-ls=water]').click()"); pg.wait_for_timeout(1500)
    out["after water"] = pg.evaluate("[...document.querySelectorAll('#layers input[data-l]:checked')].map(i=>i.dataset.l)")
    pg.evaluate("document.querySelector('#layers [data-ls=save]').click()"); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#layers [data-ls=off]').click()"); pg.wait_for_timeout(800)
    out["after off"] = pg.evaluate("[...document.querySelectorAll('#layers input[data-l]:checked')].map(i=>i.dataset.l)")
    pg.evaluate("document.querySelector('#layers [data-ls=mine]').click()"); pg.wait_for_timeout(800)
    out["after mine"] = pg.evaluate("[...document.querySelectorAll('#layers input[data-l]:checked')].map(i=>i.dataset.l)")
    pg.evaluate("document.querySelector('#layers [data-ls=off]').click()"); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#layersMenu, details:has(#layers)') && (document.querySelector('details:has(#layers)').open=true)"); pg.wait_for_timeout(300)
    pg.screenshot(path="probe/e2e21_sets.png")
    pg.evaluate("document.querySelectorAll('details[open]').forEach(d=>{if(d.querySelector('#layers'))d.open=false})")
    pg.evaluate("document.querySelector('#toolsMenu').open=true; document.querySelectorAll('#toolsMenu .tgrp').forEach(d=>d.open=true); document.querySelector('[data-tool=placescheck]').click()"); pg.wait_for_timeout(30000)
    t = txt(pg, "#pcBody"); i = t.find("🌫"); out["places smoke/river"] = t[max(0, i - 400):i + 300] if i >= 0 else t[-800:]
    pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
    pg.goto("http://localhost:8766/#ld-23~env"); ready(pg); pg.wait_for_timeout(20000); t = txt(pg, "#envBox")
    i = t.find("Medium smoke"); out["smoke note"] = t[i:i+200] if i >= 0 else "NONE"
    i = t.find("Drought this week"); out["drought + trend"] = t[i:i+400] if i >= 0 else "NONE"
    out["trend svg"] = pg.evaluate("[...document.querySelectorAll('#envBox svg')].map(s=>s.getAttribute('aria-label')).filter(a=>a&&a.includes('drought')).join(' | ')")
    pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())"); pg.screenshot(path="probe/e2e21_env.png", full_page=False)
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e21.json", "w"), indent=1)
