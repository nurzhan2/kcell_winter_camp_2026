"""Смоук-тест уже запущенного сервера. Запуск: python e2e/smoke.py [base_url]"""
import sys

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
results = []


def check(name, fn):
    try:
        detail = fn()
        results.append((name, True, detail or ""))
    except Exception as e:
        results.append((name, False, str(e).splitlines()[0][:150]))


def open_page(browser, path):
    page = browser.new_page()
    errors = []
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(str(e)))
    resp = page.goto(BASE + path, wait_until="networkidle")
    assert resp.status == 200, f"HTTP {resp.status}"
    return page, errors


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()

        def page_ok(path):
            page, _ = open_page(browser, path)
            page.close()

        def mobile():
            page, errors = open_page(browser, "/m/")
            page.close()
            assert not errors, "console: " + "; ".join(errors)[:140]

        check("/ открывается", lambda: page_ok("/"))
        check("/m/ без ошибок в консоли", mobile)
        check("/editor/ открывается", lambda: page_ok("/editor/"))

        api = p.request.new_context(base_url=BASE)

        def get_json(path):
            r = api.get(path)
            assert r.status == 200, f"HTTP {r.status}"
            data = r.json()
            return data if isinstance(data, list) else data.get("results", [])

        check("GET /api/products/ 200", lambda: f"{len(get_json('/api/products/'))} шт.")
        check("GET /api/templates/ 200", lambda: f"{len(get_json('/api/templates/'))} шт.")

        def print_pdf():
            ids = [x["id"] for x in get_json("/api/products/")][:3]
            assert len(ids) == 3, f"нужно 3 товара, есть {len(ids)}"
            r = api.post("/api/print/", data={
                "template": "full-installment",
                "items": [{"product": i, "copies": 1} for i in ids],
                "page": "A4", "margin_mm": 8, "gap_mm": 2, "cut_marks": True})
            assert r.status == 200, f"HTTP {r.status}: {r.text()[:100]}"
            assert "application/pdf" in r.headers.get("content-type", ""), r.headers.get("content-type")
            body = r.body()
            assert body.startswith(b"%PDF"), "нет сигнатуры %PDF"
            return f"{len(body) // 1024} КБ"

        check("POST /api/print/ -> PDF", print_pdf)
        browser.close()

    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    failed = sum(not ok for _, ok, _ in results)
    print(f"\n{len(results) - failed}/{len(results)} PASS")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
