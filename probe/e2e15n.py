from playwright.sync_api import sync_playwright
import json, subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1); out = {}
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_context(service_workers="block").new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.setItem('azmap-home','off')"); pg.goto("http://localhost:8766/#ld-2~env")
    pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000); pg.wait_for_selector(".nrmd", timeout=60000)
    pg.evaluate("document.querySelector('.nrmd').open=true"); t0 = time.time()
    try: pg.wait_for_function("(()=>!/Loading 30/.test(document.querySelector('.nrmd').innerText))()", timeout=120000)
    except Exception: pass
    out["secs"] = round(time.time() - t0, 1); out["normals"] = pg.evaluate("document.querySelector('.nrmd').innerText.replace(/\\s+/g,' ').slice(0,900)"); out["errors"] = errs; print(out); b.close()
srv.terminate(); json.dump(out, open("probe/e2e15n.json", "w"), indent=1)
