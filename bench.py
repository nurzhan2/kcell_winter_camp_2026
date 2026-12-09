"""Замер генерации ценников: python bench.py [N] [template] [--html]

Без --html рендерит PDF через Chromium, с --html только собирает HTML.
"""
import json
import sys
import time
from pathlib import Path

from core.services.layout import compute_layout
from core.services.pdf import html_to_pdf
from core.services.render import render_document_html
from core.services.units import to_mm

ROOT = Path(__file__).parent


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = int(args[0]) if args else 1000
    slug = args[1] if len(args) > 1 else "full-installment"
    html_only = "--html" in sys.argv

    tpl = json.loads((ROOT / "templates_library" / f"{slug}.json").read_text(encoding="utf-8"))
    products = json.loads((ROOT / "samples" / "products.json").read_text(encoding="utf-8"))
    base, rest = divmod(n, len(products))
    items = [(p, base + (i < rest)) for i, p in enumerate(products)]
    items = [it for it in items if it[1]]

    pages = compute_layout(to_mm(tpl["width_mm"]), to_mm(tpl["height_mm"]), n).pages

    t0 = time.perf_counter()
    html = render_document_html(tpl, items)
    t_html = time.perf_counter() - t0
    if html_only:
        print(f"шаблон={slug} ценников={n} страниц={pages} html={t_html:.2f}с")
        return

    t1 = time.perf_counter()
    pdf = html_to_pdf(html)
    t_pdf = time.perf_counter() - t1
    total = t_html + t_pdf
    print(f"шаблон={slug} ценников={n} страниц={pages} html={t_html:.2f}с pdf={t_pdf:.2f}с "
          f"всего={total:.2f}с ({n / total:.0f} ценников/с) размер={len(pdf) / 1024:.0f} КБ")


if __name__ == "__main__":
    main()
