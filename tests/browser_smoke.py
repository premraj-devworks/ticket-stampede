"""Optional browser smoke test: pip install playwright; playwright install chromium."""
import os
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

def wait_for(url):
    for _ in range(100):
        try:
            urlopen(url, timeout=1).close()
            return
        except OSError:
            time.sleep(.2)
    raise RuntimeError(f"Server not ready: {url}")

def main():
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, DATABASE_URL="sqlite:///" + tmp + "/browser.db",
                   SEED_DEMO="true", ADMIN_EMAIL="admin@example.com",
                   ADMIN_PASSWORD="browser-admin-password", JWT_SECRET="browser-test-secret-32-characters")
        backend = subprocess.Popen([sys.executable, "-m", "uvicorn", "seller.main:app", "--port", "8000"], env=env)
        frontend = subprocess.Popen(["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1",
                                     "--port", "5173", "--strictPort"], cwd="frontend")
        try:
            wait_for("http://127.0.0.1:8000/api/health")
            wait_for("http://127.0.0.1:5173")
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(viewport={"width":1440,"height":900})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto("http://127.0.0.1:5173")
                page.get_by_text("After Hours: Live Sessions").wait_for()
                page.get_by_role("button", name="Sign in", exact=True).click()
                page.get_by_role("button", name="Create account", exact=True).click()
                page.get_by_label("Name", exact=True).fill("Browser Test")
                page.get_by_label("Email").fill("browser@example.com")
                page.get_by_label("Password").fill("browser-password")
                page.get_by_role("button", name="Create account", exact=True).click()
                page.get_by_text("You are signed in.").wait_for()
                page.get_by_role("button", name="Reserve ↗").first.click()
                page.get_by_label("Quantity").select_option("2")
                page.get_by_role("button", name="Reserve tickets", exact=True).click()
                page.get_by_text("Tickets held!", exact=False).wait_for()
                page.get_by_role("button", name="Confirm demo payment").click()
                page.get_by_text("Booking confirmed.", exact=False).wait_for()
                page.get_by_role("button", name="Cancel booking").click()
                page.get_by_text("Booking cancelled.", exact=False).wait_for()
                page.get_by_role("button", name="Discover").click()
                page.set_viewport_size({"width":390,"height":844})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.get_by_role("button", name="Sign out").click()
                page.get_by_role("button", name="Sign in", exact=True).click()
                page.get_by_label("Email").fill("admin@example.com")
                page.get_by_label("Password").fill("browser-admin-password")
                page.get_by_role("dialog").get_by_role("button", name="Sign in", exact=True).click()
                page.get_by_role("button", name="Admin", exact=True).click()
                page.get_by_text("Event control").wait_for()
                assert not errors, errors
                browser.close()
                print("Browser flow passed")
        finally:
            frontend.terminate()
            backend.terminate()
            frontend.wait(timeout=10)
            backend.wait(timeout=10)

if __name__ == "__main__":
    main()
