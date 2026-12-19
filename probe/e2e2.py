from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
out = {}
def ready(pg): pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block")
    errs = []
    def page():
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return pg
    pg = page(); pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')"); pg.close()
    for n, la, lo in [("Phoenix", 33.4810, -112.0740), ("Tucson", 32.2300, -110.9500), ("Tempe", 33.4150, -111.9200), ("Unincorporated Maricopa", 33.6000, -112.2800)]:
        pg = page(); pg.goto(f"http://localhost:8766/#addr~{la:.5f},{lo:.5f},{n.replace(' ', '%20')}"); ready(pg); pg.wait_for_timeout(12000)
        out["addr " + n] = pg.evaluate("(()=>{const e=document.querySelector('.adzon');return e?e.innerText.replace(/\\s+/g,' ').slice(0,900):'none'})()"); print(n, out["addr " + n][:300], flush=True); pg.close()
    def layer(name, l, la, lo, z, extra=""):
        pg = page(); pg.goto("http://localhost:8766/#ld"); ready(pg); pg.wait_for_timeout(1500)
        if extra: pg.evaluate(extra)
        pg.evaluate(f"(()=>{{const i=document.querySelector('#layers input[data-l={l}]'); if(!i.checked) i.click();}})()"); pg.evaluate(f"azMap.setView([{la},{lo}],{z}),0"); pg.wait_for_timeout(15000)
        out["layer " + name] = pg.evaluate("[...document.querySelectorAll('#gpSt,#zcSt,#zonSt')].map(e=>e.id+': '+e.textContent).join(' | ') + ' tiles=' + document.querySelector('#layers input[data-l=tiles]').checked")
        pg.mouse.move(420, 520); pg.wait_for_timeout(700); out["tip " + name] = pg.evaluate("(()=>{const t=document.querySelector('.leaflet-tooltip');return t?t.innerText:'none'})()")
        pg.screenshot(path=f"probe/e2e2_{name}.png"); print(name, out["layer " + name], out["tip " + name], flush=True); pg.close()
    layer("genplan_phoenix", "genplan", 33.4810, -112.0740, 13)
    layer("genplan_tucson", "genplan", 32.2300, -110.9500, 13)
    layer("cases_phoenix", "zcases", 33.45, -112.07, 11)
    layer("cases_tucson", "zcases", 32.23, -110.95, 12)
    layer("homes_mesa", "zoning", 33.4152, -111.8315, 14, "localStorage.setItem('azmap-zonmode','homes')")
    out["errors"] = errs; b.close()
srv.terminate(); json.dump(out, open("probe/e2e2.json", "w"), indent=1)
