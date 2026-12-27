from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"
PAGES = {
    "landing": "/",
    "login": "/accounts/login/",
    "register": "/accounts/register/",
    "features": "/features/",
    "markets": "/markets/",
    "technology": "/technology/",
    "access": "/access/",
    "calculator": "/risk-calculator/",
    "faq": "/faq/",
    "contact": "/contact/",
}
SIZES = {"desktop": (1440, 900), "mobile": (390, 844)}

out = Path("screenshots")
out.mkdir(exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch()
    for size_name, (w, h) in SIZES.items():
        page = browser.new_page(viewport={"width": w, "height": h})
        for name, path in PAGES.items():
            page.goto(BASE + path, wait_until="networkidle")
            page.wait_for_timeout(2500)  # let entrance animations finish
            page.evaluate("document.querySelectorAll('.reveal').forEach(e => e.classList.add('visible'))")
            page.wait_for_timeout(600)
            target = out / f"{name}_{size_name}.png"
            page.screenshot(path=str(target), full_page=True)
            print("saved", target)
        page.close()
    browser.close()
