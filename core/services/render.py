import base64
import hashlib
import json
import math
import mimetypes
import re
import threading
from collections import OrderedDict
from functools import lru_cache
from html import escape
from pathlib import Path

import segno

from .formatting import render_template_string, resolve
from .layout import compute_layout
from .units import to_mm

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "fonts"
ASSET_DIRS = [ROOT / "templates_library" / "assets", Path(__file__).parent / "assets"]
PAGES = {"A4": (210, 297), "A5": (148, 210), "Letter": (215.9, 279.4)}
PT = 0.3528  # мм в одном pt
LINE = 1.15  # line-height
MIN_FONT = 4

COLOR = re.compile(r"#[0-9a-fA-F]{3,8}|[a-zA-Z]+|rgba?\([\d.,\s%]+\)")
DATA_IMAGE = re.compile(r"data:image/(png|jpeg|gif|webp|svg\+xml);base64,[A-Za-z0-9+/=]+$")
DECORATIONS = {"none", "line-through", "underline"}
BORDER_STYLES = {"solid", "dashed", "dotted", "none"}
JUSTIFY = {"left": "flex-start", "center": "center", "right": "flex-end"}
ALIGN = {"top": "flex-start", "middle": "center", "bottom": "flex-end"}


def _color(v, default="transparent"):
    # шаблоны грузят пользователи: в style пускаем только похожее на цвет
    return v if isinstance(v, str) and COLOR.fullmatch(v.strip()) else default


def _num(v, default=0.0):
    try:
        return to_mm(v)
    except ValueError:
        return default


def _f(v):
    return f"{v:.3f}".rstrip("0").rstrip(".")


@lru_cache(maxsize=1)
def font_css():
    out = []
    for name, weight in (("DejaVuSans.ttf", 400), ("DejaVuSans-Bold.ttf", 700)):
        data = base64.b64encode((FONTS / name).read_bytes()).decode()
        out.append(
            "@font-face{font-family:'TagSans';font-weight:%d;"
            "src:url(data:font/ttf;base64,%s) format('truetype')}" % (weight, data))
    return "\n".join(out)


@lru_cache(maxsize=4096)
def qr_svg(data, color="#000"):
    return segno.make(data, error="m").svg_inline(dark=color, border=0, omitsize=True)


@lru_cache(maxsize=64)
def _asset(src):
    for d in ASSET_DIRS:
        p = (d / src).resolve()
        if p.is_file() and p.parent == d.resolve():
            mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"
    return None


def fit_font(text, size, w, h, weight=400):
    """Грубая оценка: средняя ширина символа ~0.58em (жирный 0.62em). Уменьшаем, пока не влезет."""
    k = 0.62 if weight >= 600 else 0.58
    while size > MIN_FONT:
        em = size * PT
        lines = max(1, math.ceil(len(text) * em * k / w))
        if lines * em * LINE <= h:
            break
        size -= 0.5
    return max(size, MIN_FONT)


def _text(el, product):
    if "template" in el:
        try:
            return render_template_string(el["template"], product)
        except KeyError:
            return ""
    try:
        v = resolve(product, el["bind"])
    except KeyError:
        return ""
    return "" if v is None else str(v)


def _element(el, product):
    kind = el.get("type")
    x, y, w, h = (_num(el.get(k)) for k in ("x", "y", "w", "h"))
    box = f"left:{_f(x)}mm;top:{_f(y)}mm;width:{_f(w)}mm;height:{_f(h)}mm"
    radius = _f(_num(el.get("radius_mm")))

    if kind == "text":
        text = _text(el, product)
        size = float(el.get("font_size", 8))
        weight = int(el.get("weight", 400))
        if el.get("fit") == "shrink":
            size = fit_font(text, size, w, h, weight)
        align = el.get("align", "left")
        style = (
            f"{box};font-size:{_f(size)}pt;font-weight:{weight};color:{_color(el.get('color'), '#000')};"
            f"justify-content:{JUSTIFY.get(align, 'flex-start')};text-align:{align if align in JUSTIFY else 'left'};"
            f"align-items:{ALIGN.get(el.get('valign', 'top'), 'flex-start')}"
        )
        if el.get("background"):
            style += f";background:{_color(el['background'])};border-radius:{radius}mm"
        if el.get("italic"):
            style += ";font-style:italic"
        if el.get("decoration") in DECORATIONS:
            style += f";text-decoration:{el['decoration']}"
        return f'<div class="el text" data-id="{escape(str(el.get("id", "")))}" style="{style}"><span>{escape(text)}</span></div>'

    if kind in ("rect", "circle"):
        r = "50%" if kind == "circle" else f"{radius}mm"
        style = f"{box};background:{_color(el.get('fill'))};border-radius:{r}"
        if el.get("stroke"):
            style += f";border:{_f(_num(el.get('stroke_width'), 0.3))}mm solid {_color(el['stroke'])}"
        return f'<div class="el" style="{style}"></div>'

    if kind == "line":
        return (f'<div class="el" style="{box};height:0;border-top:{_f(_num(el.get("stroke_width"), 0.3))}mm '
                f'{el.get("style") if el.get("style") in BORDER_STYLES else "solid"} {_color(el.get("color"), "#000")}"></div>')

    if kind == "qr":
        data = el.get("value") or _text({"bind": el.get("bind", "")}, product)
        svg = qr_svg(data, _color(el.get("color"), "#000")) if data else ""
        return f'<div class="el qr" style="{box}">{svg}</div>'

    if kind == "image":
        src = str(el.get("src", ""))
        # внешние URL не пускаем: Chromium пошёл бы за ними во внутреннюю сеть
        url = src if DATA_IMAGE.match(src) else _asset(src)
        img = f'<img src="{escape(url)}" alt="">' if url else ""
        return f'<div class="el img" style="{box}">{img}</div>'

    return ""


class TagCache:
    """LRU: hash(шаблон с версией, товар) -> HTML ценника. Повторная печать не рендерит заново."""

    def __init__(self, limit=4096):
        self.limit = limit
        self.data = OrderedDict()
        self.lock = threading.Lock()
        self.hits = self.misses = 0

    @staticmethod
    def key(template, product):
        # version входит в JSON шаблона, но явно добавляем: правка без смены JSON всё равно новая версия
        raw = json.dumps([template.get("version"), template, product], sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(raw.encode()).hexdigest()

    def get(self, key):
        with self.lock:
            html = self.data.get(key)
            if html is None:
                self.misses += 1
            else:
                self.hits += 1
                self.data.move_to_end(key)
            return html

    def put(self, key, html):
        with self.lock:
            self.data[key] = html
            self.data.move_to_end(key)
            while len(self.data) > self.limit:
                self.data.popitem(last=False)

    def clear(self):
        with self.lock:
            self.data.clear()
            self.hits = self.misses = 0


tag_cache = TagCache()


def render_tag_html(template, product):
    key = TagCache.key(template, product)
    html = tag_cache.get(key)
    if html is None:
        html = _render_tag(template, product)
        tag_cache.put(key, html)
    return html


def _render_tag(template, product):
    w, h = to_mm(template["width_mm"]), to_mm(template["height_mm"])
    b = template.get("border") or {}
    style = f"width:{_f(w)}mm;height:{_f(h)}mm;background:{_color(template.get('background'), '#fff')}"
    if b:
        bstyle = b.get("style") if b.get("style") in BORDER_STYLES else "solid"
        style += (f";border:{_f(_num(b.get('width_mm'), 0.2))}mm {bstyle} {_color(b.get('color'), '#b5b5b5')}"
                  f";border-radius:{_f(_num(b.get('radius_mm')))}mm")
    inner = "".join(_element(el, product) for el in template.get("elements", []))
    return f'<div class="tag" data-template="{escape(str(template.get("slug", "")))}" style="{style}">{inner}</div>'


CSS = """
@page { size: %(pw)smm %(ph)smm; margin: 0 }
* { box-sizing: border-box }
html, body { margin: 0; padding: 0 }
body { font-family: 'TagSans', 'DejaVu Sans', sans-serif; line-height: %(line)s;
       -webkit-print-color-adjust: exact; print-color-adjust: exact }
.sheet { position: relative; width: %(pw)smm; height: %(ph)smm; overflow: hidden; background: #fff;
         break-after: page; page-break-after: always }
.sheet:last-child { break-after: auto; page-break-after: auto }
.slot { position: absolute }
.tag { position: relative; overflow: hidden }
.el { position: absolute; display: flex; overflow: hidden }
.text span { overflow-wrap: anywhere }
.qr svg, .img img { width: 100%%; height: 100%%; object-fit: contain }
.cut { position: absolute; background: #000 }
@media screen {
  body { background: #e4e4e7 }
  .sheet { margin: 10mm auto; box-shadow: 0 2px 12px rgba(0,0,0,.15) }
}
"""


def _cut_marks(lay, w, h, pw, ph):
    """Метки реза в полях листа по линиям сетки: внутрь ценников не заходят."""
    first = lay.positions[: lay.per_page]
    xs = sorted({x for _, x, _ in first} | {x + w for _, x, _ in first})
    ys = sorted({y for _, _, y in first} | {y + h for _, _, y in first})
    top, bottom, left, right = ys[0], ph - ys[-1], xs[0], pw - xs[-1]
    t = 0.2
    marks = []

    def mark(x, y, mw, mh):
        marks.append(f'<div class="cut" style="left:{_f(x)}mm;top:{_f(y)}mm;width:{_f(mw)}mm;height:{_f(mh)}mm"></div>')

    for x in xs:
        if (n := min(4, top - 2)) > 0:
            mark(x - t / 2, top - 1 - n, t, n)
        if (n := min(4, bottom - 2)) > 0:
            mark(x - t / 2, ph - bottom + 1, t, n)
    for y in ys:
        if (n := min(4, left - 2)) > 0:
            mark(left - 1 - n, y - t / 2, n, t)
        if (n := min(4, right - 2)) > 0:
            mark(pw - right + 1, y - t / 2, n, t)
    return "".join(marks)


def render_document_html(template, items, page="A4", margin=8, gap=2, cut_marks=True):
    """items: [(product, copies)]. Все листы одним HTML: и превью в браузере, и вход для PDF."""
    if page not in PAGES:
        raise ValueError(f"неизвестный формат листа: {page}, допустимы: {', '.join(PAGES)}")
    pw, ph = PAGES[page]
    w, h = to_mm(template["width_mm"]), to_mm(template["height_mm"])
    tags = []
    for product, copies in items:
        html = render_tag_html(template, product)
        tags += [html] * int(copies)
    lay = compute_layout(w, h, len(tags), pw, ph, margin, gap)

    marks = _cut_marks(lay, w, h, pw, ph) if cut_marks and tags else ""
    sheets = [[] for _ in range(lay.pages)]
    for html, (p, x, y) in zip(tags, lay.positions):
        sheets[p].append(f'<div class="slot" style="left:{_f(x)}mm;top:{_f(y)}mm">{html}</div>')
    body = "".join(f'<section class="sheet">{marks}{"".join(s)}</section>' for s in sheets)

    css = CSS % {"pw": _f(pw), "ph": _f(ph), "line": LINE}
    title = escape(str(template.get("name", "Ценники")))
    return (f'<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><title>{title}</title>'
            f'<style>{font_css()}{css}</style></head><body>{body}</body></html>')
