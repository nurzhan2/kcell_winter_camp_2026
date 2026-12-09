import asyncio
import io
import math
import os
import re
import threading

from playwright.async_api import async_playwright
from pypdf import PdfWriter

# Playwright держит asyncio-цикл в своём потоке, а Django в таком потоке
# отказывается ходить в БД. Поэтому браузер живёт в отдельном потоке со своим
# циклом, один на процесс; html_to_pdf лишь отдаёт туда задачи.
CHUNK_FROM = 200  # с какого числа ценников резать документ на части
MAX_PARALLEL = min(4, os.cpu_count() or 1)
SHEET = re.compile(r'<section class="sheet">.*?</section>', re.S)

_loop = asyncio.new_event_loop()
threading.Thread(target=_loop.run_forever, name="pdf", daemon=True).start()
_state = {}


async def _browser():
    b = _state.get("browser")
    if b is None or not b.is_connected():
        _state["pw"] = _state.get("pw") or await async_playwright().start()
        b = _state["browser"] = await _state["pw"].chromium.launch()
    return b


async def _render(html):
    page = await (await _browser()).new_page()
    try:
        # всё нужное встроено data: URI, в сеть ничего не пускаем (SSRF через шаблон)
        await page.route("**/*", lambda route: route.abort())
        await page.set_content(html, wait_until="load")
        return await page.pdf(format="A4", print_background=True, prefer_css_page_size=True)
    finally:
        await page.close()


def split_document(html, parts):
    """Режем документ по листам на parts кусков, у каждого те же <head> и стили."""
    sheets = SHEET.findall(html)
    head, tail = html.split("<body>", 1)[0] + "<body>", "</body></html>"
    size = math.ceil(len(sheets) / parts)
    return [head + "".join(sheets[i:i + size]) + tail for i in range(0, len(sheets), size)]


async def _render_parallel(html, parts):
    chunks = await asyncio.gather(*(_render(c) for c in split_document(html, parts)))
    out = PdfWriter()
    for c in chunks:
        out.append(io.BytesIO(c))
    buf = io.BytesIO()
    out.write(buf)
    return buf.getvalue()


def html_to_pdf(html):
    tags = html.count('class="slot"')
    parts = min(MAX_PARALLEL, math.ceil(tags / CHUNK_FROM)) if tags > CHUNK_FROM else 1
    coro = _render_parallel(html, parts) if parts > 1 else _render(html)
    return asyncio.run_coroutine_threadsafe(coro, _loop).result()
