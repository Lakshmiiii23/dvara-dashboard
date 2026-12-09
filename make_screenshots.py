"""Save a screenshot of each dashboard tab to docs/screenshots (needs: playwright install chromium)."""
import subprocess, sys, time
from playwright.sync_api import sync_playwright

proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "dashboard.py", "--server.port", "8598", "--server.headless", "true"])
try:
    time.sleep(8)
    with sync_playwright() as p:
        pg = p.chromium.launch().new_page(viewport={"width": 1500, "height": 1000})
        pg.goto("http://localhost:8598")
        pg.wait_for_selector("text=Portfolio health", timeout=60000)
        for i, n in enumerate(["1_portfolio_health", "2_collection_efficiency", "3_vintage_curves", "4_digital_collections", "5_data_quality"]):
            pg.get_by_role("tab").nth(i).click()
            time.sleep(4)
            pg.screenshot(path=f"docs/screenshots/{n}.png", full_page=True)
finally:
    proc.terminate()
