"""Headless check: draw digits and letters with the mouse, read predictions, take screenshots.

Run (with server.py running): uv run --with playwright python test_demo.py
Against a hosted URL:         DEMO_URL=https://... uv run --with playwright python test_demo.py
"""
import math
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("DEMO_URL", "http://localhost:8008").rstrip("/")
SHOTS = Path(__file__).resolve().parent / "shots"
SHOTS.mkdir(exist_ok=True)


def ellipse(cx, cy, rx, ry, a0=0, a1=360, n=36):
    return [(cx + rx * math.sin(math.radians(a0 + (a1 - a0) * t / n)), cy - ry * math.cos(math.radians(a0 + (a1 - a0) * t / n))) for t in range(n + 1)]


DIGITS = {  # points in 0..1 canvas coordinates; each inner list is one mouse stroke
    "0": [ellipse(0.5, 0.5, 0.22, 0.33)],
    "1": [[(0.42, 0.25), (0.52, 0.15), (0.52, 0.85)]],
    "2": [ellipse(0.5, 0.33, 0.2, 0.17, -70, 120) + [(0.3, 0.82), (0.72, 0.82)]],
    "3": [ellipse(0.48, 0.32, 0.18, 0.16, -60, 180) + ellipse(0.48, 0.66, 0.2, 0.18, 0, 230)],
    "4": [[(0.55, 0.15), (0.28, 0.6), (0.75, 0.6)], [(0.6, 0.35), (0.6, 0.87)]],
    "5": [[(0.7, 0.17), (0.35, 0.17), (0.33, 0.47)] + ellipse(0.48, 0.65, 0.2, 0.19, -40, 220)],
    "6": [[(0.65, 0.15), (0.4, 0.4)] + ellipse(0.5, 0.65, 0.18, 0.2, -110, 260)],
    "7": [[(0.28, 0.18), (0.72, 0.18), (0.45, 0.85)]],
    "8": [ellipse(0.5, 0.32, 0.15, 0.16, 180, 540), ellipse(0.5, 0.66, 0.19, 0.18)],  # the shape from the screenshot
    "9": [ellipse(0.5, 0.33, 0.18, 0.17, 90, 450), [(0.68, 0.33), (0.62, 0.85)]],
}
LETTERS = {
    "A": [[(0.25, 0.85), (0.5, 0.15), (0.75, 0.85)], [(0.35, 0.58), (0.65, 0.58)]],
    "B": [[(0.32, 0.15), (0.32, 0.85)], [(0.32, 0.15)] + ellipse(0.32, 0.32, 0.25, 0.17, 0, 180), [(0.32, 0.5)] + ellipse(0.32, 0.67, 0.3, 0.18, 0, 180)],
    "C": [ellipse(0.52, 0.5, 0.25, 0.33, 135, 405)],
    "E": [[(0.7, 0.15), (0.3, 0.15), (0.3, 0.85), (0.7, 0.85)], [(0.3, 0.5), (0.62, 0.5)]],
    "H": [[(0.3, 0.15), (0.3, 0.85)], [(0.7, 0.15), (0.7, 0.85)], [(0.3, 0.5), (0.7, 0.5)]],
    "L": [[(0.33, 0.15), (0.33, 0.85), (0.72, 0.85)]],
    "M": [[(0.22, 0.85), (0.25, 0.15), (0.5, 0.6), (0.75, 0.15), (0.78, 0.85)]],
    "O": [ellipse(0.5, 0.5, 0.25, 0.33)],
    "T": [[(0.25, 0.17), (0.75, 0.17)], [(0.5, 0.17), (0.5, 0.85)]],
    "X": [[(0.27, 0.15), (0.73, 0.85)], [(0.73, 0.15), (0.27, 0.85)]],
}


def draw(page, strokes):
    page.click("#clear")
    box = page.locator("#pad").bounding_box()
    for stroke in strokes:
        pts = [(box["x"] + x * box["width"], box["y"] + y * box["height"]) for x, y in stroke]
        page.mouse.move(*pts[0])
        page.mouse.down()
        for p in pts[1:]:
            page.mouse.move(*p, steps=4)
        with page.expect_response("**/api/predict"):
            page.mouse.up()
    page.wait_for_timeout(200)
    return page.inner_text("#big")


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE_URL)
    page.wait_for_selector("#trainInfo b")
    total = hits = 0
    for mode, cases in (("digits", DIGITS), ("letters", LETTERS)):
        with page.expect_response(lambda r: "/api/model" in r.url and r.ok):
            page.click(f".modes button[data-mode={mode}]")
        page.wait_for_timeout(200)
        print(mode, "|", page.inner_text("#trainInfo"))
        wrong = []
        for want, strokes in cases.items():
            got = draw(page, strokes)
            total += 1
            hits += got == want
            if got != want:
                wrong.append(f"{want}->{got}")
            if want in ("8", "A"):
                page.screenshot(path=str(SHOTS / f"{mode}-{want}.png"), full_page=True)
        print(f"  {len(cases) - len(wrong)}/{len(cases)} right; wrong: {wrong or 'none'}")
    page.fill("#slider", "0")
    with page.expect_response("**/api/train"):
        page.click("#retrain")
    page.wait_for_timeout(300)
    print("retrained letters small:", page.inner_text("#trainInfo"))
    page.fill("#slider", "3")
    with page.expect_response("**/api/train"):
        page.click("#retrain")  # leave the server on the full model
    print(f"total {hits}/{total}; console errors: {errors or 'none'}")
    browser.close()
