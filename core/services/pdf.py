from concurrent.futures import ThreadPoolExecutor

from playwright.sync_api import sync_playwright

# Playwright держит в своём потоке asyncio-цикл, а Django в таком потоке
# отказывается ходить в БД. Поэтому браузер живёт в отдельном потоке,
# один на процесс, а html_to_pdf лишь отдаёт ему задачи.
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pdf")
_state = {}


def _browser():
    b = _state.get("browser")
    if b is None or not b.is_connected():
        _state["pw"] = _state.get("pw") or sync_playwright().start()
        b = _state["browser"] = _state["pw"].chromium.launch()
    return b


def _render(html):
    page = _browser().new_page()
    try:
        # всё нужное встроено data: URI, в сеть ничего не пускаем (SSRF через шаблон)
        page.route("**/*", lambda route: route.abort())
        page.set_content(html, wait_until="load")
        return page.pdf(format="A4", print_background=True, prefer_css_page_size=True)
    finally:
        page.close()


def html_to_pdf(html):
    return _pool.submit(_render, html).result()
