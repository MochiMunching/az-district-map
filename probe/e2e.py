from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
P = [] and [("Phoenix", 33.4810, -112.0740), ("Tucson", 32.2300, -110.9500), ("Scottsdale", 33.4950, -111.9200), ("Mesa", 33.4152, -111.8315), ("Flagstaff", 35.1983, -111.6513), ("Yuma", 32.6927, -114.6277),
     ("Gilbert", 33.3528, -111.7890), ("Tempe", 33.4255, -111.9400), ("Glendale", 33.5387, -112.1860), ("Sun City (unincorporated)", 33.6000, -112.2800), ("Chandler", 33.3062, -111.8413), ("Prescott", 34.5400, -112.4685)]
out = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1300, "height": 1000}, service_workers="block"); pg = ctx.new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.clear(); localStorage.setItem('azmap-home','off')")
    for i, (n, la, lo) in enumerate(P):
        pg.goto(f"http://localhost:8766/#addr~{la:.5f},{lo:.5f},{n.replace(' ', '%20')}"); pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000); pg.wait_for_timeout(9000)
        out[n] = pg.evaluate("(()=>{const e=document.querySelector('.adzon');return e?e.innerText.replace(/\\s+/g,' ').slice(0,400):'none'})()"); print(n, "->", out[n], flush=True)
    for n, la, lo, z in [("Scottsdale", 33.4950, -111.9200, 15), ("Mesa", 33.4152, -111.8315, 14), ("Flagstaff", 35.1983, -111.6513, 14), ("Sun City", 33.6000, -112.2800, 14), ("Kingman", 35.19, -114.05, 14)]:
        pg.goto("http://localhost:8766/?r=" + n.replace(" ", "") + "#ld"); pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000); pg.wait_for_timeout(2000)
        pg.evaluate("localStorage.removeItem('azmap-layers')")
        out["chk1 " + n] = pg.evaluate("document.querySelector('#layers input[data-l=zoning]').checked")
        pg.evaluate("(()=>{const i=document.querySelector('#layers input[data-l=zoning]'); if(!i.checked) i.click();})()")
        pg.evaluate("""(()=>{const i=document.querySelector('#layers input[data-l=zoning]');const d=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'checked');window._st=[];
          Object.defineProperty(i,'checked',{get(){return d.get.call(this)},set(v){if(!v)window._st.push(new Error().stack);d.set.call(this,v)},configurable:true});
          ['click','change','input'].forEach(t=>i.addEventListener(t,e=>window._st.push(t+' '+e.isTrusted+' '+i.checked+' '+new Error().stack.slice(0,600)),true));
          const ob=new MutationObserver(()=>{if(!document.contains(i))window._st.push('input removed from page')});ob.observe(document.body,{childList:true,subtree:true});})()""")
        out["chk2 " + n] = pg.evaluate("document.querySelector('#layers input[data-l=zoning]').checked")
        pg.evaluate("document.querySelector('#layers input[data-l=zoning]').click()"); pg.evaluate(f"azMap.setView([{la},{lo}],{z}),0"); pg.wait_for_timeout(12000)
        out["stack " + n] = pg.evaluate("window._st"); out["layer " + n] = pg.evaluate("document.getElementById('zonSt').textContent + ' | checked=' + document.querySelector('#layers input[data-l=zoning]').checked + ' z=' + azMap.getZoom() + ' data=' + !!document.getElementById('zonLeg').innerHTML"); print("layer", n, out["layer " + n], flush=True)
        pg.screenshot(path=f"probe/e2e_{n.replace(' ', '')}.png")
        pg.mouse.move(300, 450); pg.wait_for_timeout(600); out["tip " + n] = pg.evaluate("(()=>{const t=document.querySelector('.leaflet-tooltip');return t?t.innerText:'none'})()"); print("tip", out["tip " + n], flush=True)
    out["errors"] = errs
    b.close()
srv.terminate(); json.dump(out, open("probe/e2e.json", "w"), indent=1)
