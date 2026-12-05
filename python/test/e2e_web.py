"""Headless Playwright check of the Python web workbench.

Run from the repo root, with the server already running:

    python3 -m faceforge serve --port 8770        # from python/
    /tmp/opencode/pw-venv/bin/python python/test/e2e_web.py

Or let this script start the server itself:

    /tmp/opencode/pw-venv/bin/python python/test/e2e_web.py --serve
"""

import argparse
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PYTHON_DIR = HERE.parent
FIXTURES = HERE.parent.parent / "app" / "test" / "fixtures"
SHOTS = PYTHON_DIR / "screenshots"


def wait_for_server(url, timeout=25):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url + "/api/samples", timeout=1)
            return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError(f"server at {url} did not start")


def shot(page, name, errors):
    path = SHOTS / name
    page.screenshot(path=str(path), full_page=True)
    print(f"  screenshot {path.relative_to(PYTHON_DIR.parent)}")
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8770")
    parser.add_argument("--serve", action="store_true", help="start the Python server for this run")
    args = parser.parse_args()
    SHOTS.mkdir(parents=True, exist_ok=True)

    server = None
    if args.serve:
        server = subprocess.Popen([sys.executable, "-m", "faceforge", "serve", "--port", "8770"],
                                  cwd=PYTHON_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True)
    try:
        wait_for_server(args.url)
        run(args.url)
    finally:
        if server:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()


def run(url):
    console_errors = []
    page_errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, channel="chromium")
        context = browser.new_context(viewport={"width": 1440, "height": 1000})
        page = context.new_page()
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        print("1. empty state")
        page.goto(url, wait_until="networkidle")
        assert page.locator("#empty h1").inner_text().startswith("Look inside a watch face.")
        assert page.locator("#workspace").is_hidden()
        shot(page, "01-empty.png", console_errors)

        print("2. load a bundled sample")
        page.wait_for_function("document.querySelectorAll('#samples option').length > 1")
        samples = page.locator("#samples option").all_inner_texts()
        print("   samples:", ", ".join(s for s in samples if s))
        with page.expect_response(lambda r: r.url.endswith("/api/analyze") and r.request.method == "POST"):
            page.select_option("#samples", "beloved-IA19E-FULL.hwt")
        page.locator("#workspace").wait_for(state="visible")
        page.wait_for_function("document.querySelector('#preview').src.length > 1000")
        assert page.locator("#face-name").inner_text() == "Info Active"
        chips = page.locator("#chips .chip").all_inner_texts()
        print("   chips:", " | ".join(chips))
        assert any("payload byte-exact" in c for c in chips)
        assert any("screen · HWHD07" in c for c in chips)
        assert page.locator("#preview-meta").inner_text() == "194×368"
        assert page.locator("#images .thumb").count() >= 90
        assert page.locator("#header tr").count() >= 6
        assert page.locator("#groups tr").count() >= 2
        assert page.locator("#fields tr").count() >= 4
        shot(page, "02-overview.png", console_errors)

        print("3. 3x preview")
        page.click('[data-scale="3"]')
        assert page.locator("#preview-meta").inner_text() == "582×1104"
        assert page.locator('[data-scale="3"]').get_attribute("aria-pressed") == "true"
        page.wait_for_timeout(150)
        shot(page, "03-preview-3x.png", console_errors)

        print("4. images tab")
        page.click("#tab-images")
        assert page.locator("#tab-images").get_attribute("aria-selected") == "true"
        assert page.locator("#panel-images").is_visible()
        assert page.locator("#images img").count() >= 90
        shot(page, "04-images.png", console_errors)

        print("5. scene graph tab")
        page.click("#tab-scene")
        tree = page.locator("#tree").inner_text()
        assert tree.strip()
        assert ":" in tree
        shot(page, "05-scene.png", console_errors)

        print("6. verify tab")
        page.click("#tab-verify")
        rows = page.locator("#verify .verify-row").count()
        assert rows == 4, rows
        dots = page.locator("#verify .dot").evaluate_all(
            "els => els.map(e => e.className)")
        assert not any("bad" in c for c in dots), dots
        shot(page, "06-verify.png", console_errors)

        print("7. rebuild with a title and clock position")
        page.click("#tab-build")
        page.fill("#title", "E2E Midnight")
        page.fill("#time-y", "300")
        with page.expect_response(lambda r: r.url.endswith("/api/build") and r.request.method == "POST"):
            page.click("#build")
        page.wait_for_function("document.querySelector('#build-note').textContent.includes('Built')")
        page.wait_for_function("!document.querySelector('#download').disabled")
        assert page.locator("#face-name").inner_text() == "E2E Midnight"
        note = page.locator("#build-note").inner_text()
        print("   ", note)
        assert "Built" in note
        shot(page, "07-rebuilt.png", console_errors)

        print("8. download the rebuilt face")
        download_dir = Path("/tmp/opencode")
        download_dir.mkdir(parents=True, exist_ok=True)
        with page.expect_download() as download_info:
            page.click("#download")
        download = download_info.value
        target = download_dir / "e2e-rebuilt.hwt"
        download.save_as(str(target))
        assert target.stat().st_size > 1000
        print(f"   downloaded {target} ({target.stat().st_size} bytes)")

        print("9. upload a different example")
        with page.expect_response(lambda r: r.url.endswith("/api/analyze") and r.request.method == "POST"):
            page.set_input_files("#file", str(FIXTURES / "blackred.hwt"))
        page.wait_for_function("document.querySelector('#face-name').textContent === 'Reds'")
        assert page.locator("#face-name").inner_text() == "Reds"
        assert page.locator("#download").is_disabled()
        shot(page, "08-upload.png", console_errors)

        print("10. no browser errors")
        assert not page_errors, page_errors
        assert not console_errors, console_errors

        print("11. mobile width")
        mobile = browser.new_context(viewport={"width": 430, "height": 900})
        mpage = mobile.new_page()
        mpage.goto(url, wait_until="networkidle")
        mpage.wait_for_function("document.querySelectorAll('#samples option').length > 1")
        with mpage.expect_response(lambda r: r.url.endswith("/api/analyze")):
            mpage.select_option("#samples", "blackred.hwt")
        mpage.locator("#workspace").wait_for(state="visible")
        mpage.wait_for_timeout(150)
        mobile.screenshot_path = SHOTS / "09-mobile.png"
        mpage.screenshot(path=str(mobile.screenshot_path), full_page=True)
        print(f"  screenshot {mobile.screenshot_path.relative_to(PYTHON_DIR.parent)}")
        assert mpage.locator("#preview").is_visible()
        scroll_width = mpage.evaluate("document.documentElement.scrollWidth")
        inner_width = mpage.evaluate("window.innerWidth")
        assert scroll_width <= inner_width, f"mobile overflows: {scroll_width} > {inner_width}"

        browser.close()

    print("\nPASS: all Playwright checks and screenshots succeeded")


if __name__ == "__main__":
    main()
