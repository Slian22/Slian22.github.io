"""Run with Python, Playwright and Chrome installed: python tests/check_layout.py."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]


def check_viewport(page, width):
    page.set_viewport_size({"width": width, "height": 850})
    for selector, minimum in (
        (".intro p", 17),
        ("article .paper p:not(.authors, .date)", 17),
        ("article h3 a", 21),
        ("h1", 34),
    ):
        sizes = page.locator(selector).evaluate_all(
            "els => els.map(e => parseFloat(getComputedStyle(e).fontSize))"
        )
        assert sizes and min(sizes) >= minimum, f"{width}px: {selector} {sizes}, expected ≥{minimum}px"

    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{width}px: overflow"
    portrait = page.locator(".portrait")
    box = portrait.bounding_box()
    assert box and abs(box["width"] - box["height"]) < 1, f"{width}px: portrait dimensions {box}"
    assert portrait.evaluate("e => getComputedStyle(e).borderRadius") == "50%", f"{width}px: portrait crop"
    backdrop = page.locator(".portrait-block").evaluate("e => getComputedStyle(e).backgroundImage")
    assert backdrop == "none", f"{width}px: unexpected image behind portrait: {backdrop}"
    assert portrait.evaluate("e => e.closest('a')?.href === e.currentSrc"), "Portrait must link to its original"
    titles = page.locator("article h3").all_inner_texts()
    assert titles[0].startswith("WorldEdge") and titles[-1].startswith("v-Means"), titles


if __name__ == "__main__":
    handler = partial(SimpleHTTPRequestHandler, directory=ROOT)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as playwright:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = playwright.chromium.launch(channel="chrome")
            page = browser.new_page(reduced_motion="reduce")
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.evaluate("document.fonts.ready")
            for width in (1280, 390, 320):
                check_viewport(page, width)
            browser.close()
        finally:
            server.shutdown()
