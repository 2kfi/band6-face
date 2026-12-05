"""Headless Playwright check of the faceforge editor.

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
TMP = Path("/tmp/opencode")

sys.path.insert(0, str(PYTHON_DIR))
from faceforge import face, png  # noqa: E402


def wait_for_server(url, timeout=25):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url + "/api/samples", timeout=1)
            return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError(f"server at {url} did not start")


def shot(page, name):
    path = SHOTS / name
    page.screenshot(path=str(path), full_page=True)
    print(f"  screenshot {path.relative_to(PYTHON_DIR.parent)}")
    return path


def is_save(response):
    return response.url.endswith("/api/save") and response.request.method == "POST"


def open_sample(page, name):
    page.wait_for_function("document.querySelectorAll('#samples option').length > 1")
    with page.expect_response(lambda r: r.url.endswith("/api/open") and r.request.method == "POST"):
        page.select_option("#samples", name)
    page.locator("#workspace").wait_for(state="visible")
    page.wait_for_function("document.querySelector('#render').src.length > 1000")


def value(page, path):
    return float(page.locator(f'#props input[data-path="{path}"]').input_value())


def drag_selected(page, dx, dy):
    stage = page.locator("#stage").bounding_box()
    element = page.locator(".el.sel").bounding_box()
    x = element["x"] + element["width"] / 2
    y = element["y"] + element["height"] / 2
    with page.expect_response(is_save):
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + dx / 194 * stage["width"], y + dy / 368 * stage["height"], steps=8)
        page.mouse.up()
    page.wait_for_timeout(120)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8770")
    parser.add_argument("--serve", action="store_true", help="start the Python server for this run")
    args = parser.parse_args()
    SHOTS.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)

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
    dot_png = TMP / "e2e-dot.png"
    dot_png.write_bytes(png.encode(6, 6, bytes((255, 32, 32, 255)) * 36))
    export_path = TMP / "e2e-editor.hwt"

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, channel="chromium")
        context = browser.new_context(viewport={"width": 1440, "height": 1000})
        page = context.new_page()
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        print("1. empty state")
        page.goto(url, wait_until="networkidle")
        assert page.locator("#empty h1").inner_text().startswith("Build it, drag it")
        assert page.locator("#workspace").is_hidden()
        shot(page, "01-empty.png")

        print("2. open a bundled sample")
        open_sample(page, "blackred.hwt")
        assert page.locator("#face-name").inner_text() == "Reds"
        assert page.locator(".el").count() == 10
        page.click("#tab-images")
        assert page.locator("#image-grid .img-card").count() >= 8
        shot(page, "02-open.png")

        print("3. drag an element on the canvas")
        page.click("#tab-layers")
        assert page.locator(".layer").count() == 10
        page.locator("#layers .layer").nth(1).click()
        assert page.locator("#props .props-head .name").inner_text().startswith("textbox")
        before = value(page, "box.0")
        drag_selected(page, 20, 10)
        after = value(page, "box.0")
        print(f"   box.0 {before} -> {after}")
        assert after == before + 20, (before, after)
        assert value(page, "box.1") >= 29
        shot(page, "03-dragged.png")

        print("4. edit face details")
        page.click("#tab-design")
        page.fill('#meta [data-meta="title"]', "E2E Reds")
        page.wait_for_function("document.querySelector('#face-name').textContent === 'E2E Reds'")
        page.wait_for_timeout(50)
        shot(page, "04-meta.png")

        print("5. upload and add an image")
        count_before = page.locator("#image-grid .img-card").count()
        page.click("#tab-images")
        page.click("#add-png")
        page.set_input_files("#png", str(dot_png))
        page.wait_for_function(
            f"document.querySelectorAll('#image-grid .img-card').length > {count_before}")
        assert page.locator("#image-grid .img-card").count() == count_before + 1

        print("6. add an image layer")
        elements_before = page.locator(".el").count()
        page.click("#tab-design")
        with page.expect_response(is_save):
            page.click("#add-image")
        page.wait_for_function(f"document.querySelectorAll('.el').length > {elements_before}")
        assert page.locator(".el").count() == elements_before + 1
        shot(page, "05-added-layer.png")

        print("7. verify and export")
        page.click("#tab-verify")
        with page.expect_response(is_save):
            page.click("#verify-now")
        page.wait_for_timeout(120)
        dots = page.locator("#verify .dot").evaluate_all("els => els.map(e => e.className)")
        assert not any("bad" in c for c in dots), dots
        with page.expect_download() as download_info:
            page.click("#export3")
        download = download_info.value
        download.save_as(str(export_path))
        size = export_path.stat().st_size
        print(f"   exported {export_path} ({size} bytes)")
        assert size > 1000

        data = export_path.read_bytes()
        result = face.roundtrip(data)
        assert result["ok"], result
        assert face.inspect(data)["description"]["title"] == "E2E Reds"
        shot(page, "06-verify.png")

        print("8. new face from scratch, then drag")
        with page.expect_response(lambda r: r.url.endswith("/api/new") and r.request.method == "POST"):
            page.click("#new")
        page.wait_for_function("document.querySelector('#face-name').textContent === 'New face'")
        assert page.locator(".el").count() == 7
        page.click("#tab-layers")
        page.locator("#layers .layer").nth(1).click()
        start_x = value(page, "x")
        drag_selected(page, 12, 6)
        assert value(page, "x") == start_x + 12
        shot(page, "07-new-face.png")

        print("9. revert an opened file")
        page.click("#tab-design")
        open_sample(page, "blackred.hwt")
        page.fill('#meta [data-meta="title"]', "Temporary")
        page.wait_for_function("document.querySelector('#face-name').textContent === 'Temporary'")
        with page.expect_response(lambda r: r.url.endswith("/api/open") and r.request.method == "POST"):
            page.click("#revert")
        page.wait_for_function("document.querySelector('#face-name').textContent === 'Reds'")
        shot(page, "08-reverted.png")

        print("10. no browser errors")
        assert not page_errors, page_errors
        assert not console_errors, console_errors

        print("11. mobile width")
        mobile = browser.new_context(viewport={"width": 430, "height": 900})
        mpage = mobile.new_page()
        mpage.goto(url, wait_until="networkidle")
        open_sample(mpage, "blackred.hwt")
        mpage.wait_for_timeout(150)
        mpage.screenshot(path=str(SHOTS / "09-mobile.png"), full_page=True)
        print(f"  screenshot {(SHOTS / '09-mobile.png').relative_to(PYTHON_DIR.parent)}")
        assert mpage.locator("#stage").is_visible()
        scroll_width = mpage.evaluate("document.documentElement.scrollWidth")
        inner_width = mpage.evaluate("window.innerWidth")
        assert scroll_width <= inner_width, f"mobile overflows: {scroll_width} > {inner_width}"

        browser.close()

    print("\nPASS: all Playwright checks and screenshots succeeded")


if __name__ == "__main__":
    main()
