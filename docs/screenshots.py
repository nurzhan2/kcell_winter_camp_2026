"""Скриншоты для README и лендинга. Сервер должен работать: python docs/screenshots.py [base_url]"""
import json
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
OUT = Path(__file__).parent / "img"
PRINT = {"template": "full-installment", "page": "A4", "margin_mm": 8, "gap_mm": 2, "cut_marks": True,
         "items": [{"product": "apple-airpods-5-white", "copies": 8}]}


def sheet_html():
    req = urllib.request.Request(BASE + "/api/print/preview/", json.dumps(PRINT).encode(),
                                 {"Content-Type": "application/json"})
    return urllib.request.urlopen(req).read().decode()


with sync_playwright() as p:
    b = p.chromium.launch()

    page = b.new_page(viewport={"width": 1440, "height": 900})
    page.goto(BASE + "/editor/", wait_until="networkidle")
    page.locator("#tpl-list li").nth(1).click()
    page.wait_for_timeout(2000)
    page.screenshot(path=OUT / "editor.png")

    page = b.new_page(viewport={"width": 794, "height": 1123})
    page.set_content(sheet_html(), wait_until="networkidle")
    page.screenshot(path=OUT / "pdf-sheet.png", clip={"x": 0, "y": 38, "width": 794, "height": 1085})

    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.goto(BASE + "/m/?mock=0", wait_until="networkidle")
    page.click("[data-tab=products]")
    page.wait_for_timeout(1500)
    page.screenshot(path=OUT / "mobile.png")
    b.close()
