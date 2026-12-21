from playwright.sync_api import sync_playwright
import subprocess, time
srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900})
    pg.goto("http://localhost:8766/"); pg.evaluate("localStorage.setItem('azmap-home','off')"); pg.goto("http://localhost:8766/#ld"); pg.wait_for_function("window.azMap && !document.getElementById('status')", timeout=60000)
    pg.wait_for_timeout(2000); pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close()); document.querySelector('#layers input[data-l=reservoirs]').click()"); pg.wait_for_timeout(15000)
    pg.screenshot(path="probe/e2e19s.png", clip={"x": 150, "y": 200, "width": 600, "height": 500}); b.close()
srv.terminate()
