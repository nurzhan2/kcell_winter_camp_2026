"""Контроль качества ценника: печатные правила, которые валидация не ловит (шаблон годный, но плохой)."""
import copy
import math
import re

from .formatting import render_template_string, resolve
from .render import LINE, MIN_FONT, PT, fit_font
from .units import to_mm

QR_MIN = 15  # мм: со 30 см телефон уверенно читает от ~15 мм
QUIET = 1  # мм свободного поля вокруг QR
CUT = 1.5  # мм до линии реза
PRICE_MIN = 10  # pt
TEXT_MIN = 6  # pt
KAZAKH = re.compile(r"[ӘҒҚҢӨҰҮҺІәғқңөұүһі]")
PENALTY = {"error": 15, "warning": 6, "info": 1}
GRADES = ((90, "A"), (75, "B"), (60, "C"), (0, "D"))
# худший случай по длине среди samples/products.json: если влезает он, влезут и остальные
SAMPLE = {
    "id": "apple-airpods-5-white",
    "name": "Apple AirPods 5 with Wireless Charging Case White",
    "currency": "KZT",
    "price_without_tariff": 909990,
    "price_with_tariff": 910008,
    "installment": {"monthly_payment": 75834, "months": 12},
    "tariff": {"minutes_to_other_networks": 120, "internet_gb": 30},
    "qr_data": "https://activ.kz/shop/shorturl/yvFZiX/",
}
NAMED = {"white": "#ffffff", "black": "#000000", "red": "#ff0000", "green": "#008000", "blue": "#0000ff",
         "yellow": "#ffff00", "orange": "#ffa500", "gray": "#808080", "grey": "#808080", "purple": "#800080"}


def _mm(v, default=0.0):
    try:
        return to_mm(v)
    except ValueError:
        return default


def _box(el):
    return tuple(_mm(el.get(k)) for k in ("x", "y", "w", "h"))


def rgb(color):
    """'#8b2fc9' -> (139, 47, 201); None, если цвет не разобрать или он прозрачный."""
    if not isinstance(color, str):
        return None
    c = NAMED.get(color.strip().lower(), color.strip())
    if m := re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)", c):
        return None if m[4] is not None and float(m[4]) < 0.5 else tuple(int(m[i]) for i in (1, 2, 3))
    if not re.fullmatch(r"#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})", c):
        return None
    h = c[1:]
    if len(h) in (3, 4):
        h = "".join(ch * 2 for ch in h)
    if len(h) == 8 and int(h[6:], 16) < 128:
        return None
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def contrast(a, b):
    def lum(c):
        ch = [v / 255 for v in c]
        ch = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in ch]
        return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _hex(c):
    return "#%02x%02x%02x" % c


def _text(el, product):
    try:
        if "template" in el:
            return render_template_string(str(el["template"]), product)
        v = resolve(product, el.get("bind", ""))
        return "" if v is None else str(v)
    except (KeyError, ValueError):
        return ""


def _fits(text, size, w, h, weight):
    em = size * PT
    k = 0.62 if weight >= 600 else 0.58
    lines = max(1, math.ceil(len(text) * em * k / w)) if w > 0 else 99
    return lines * em * LINE <= h + 0.01


def _effective_size(el, text, w, h):
    size = float(el.get("font_size", 8))
    if el.get("fit") == "shrink" and w > 0 and h > 0:
        return fit_font(text, size, w, h, int(el.get("weight", 400)))
    return size


def _is_price(el):
    src = str(el.get("template", "")) + str(el.get("bind", ""))
    old = "old" in str(el.get("id", "")) or el.get("decoration") == "line-through"
    return "price_" in src and not old


def _plate_at(elements, idx, px, py):
    """Верхний непрозрачный rect/circle под точкой среди элементов ниже idx по порядку отрисовки."""
    for other in reversed(elements[:idx]):
        if other.get("type") not in ("rect", "circle"):
            continue
        x, y, w, h = _box(other)
        if x <= px <= x + w and y <= py <= y + h and rgb(other.get("fill")) is not None:
            return other
    return None


def _color_at(template, elements, idx, px, py):
    plate = _plate_at(elements, idx, px, py)
    return rgb(plate["fill"]) if plate else rgb(template.get("background")) or (255, 255, 255)


def _bg_under(template, elements, idx, box):
    if (c := rgb(elements[idx].get("background"))) is not None:
        return c
    return _color_at(template, elements, idx, box[0] + box[2] / 2, box[1] + box[3] / 2)


def _overlap(a, b):
    dx = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    dy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return dx > 0.05 and dy > 0.05


def _clamp(x, y, w, h, W, H, pad=0.0):
    w, h = min(w, W - 2 * pad), min(h, H - 2 * pad)
    x = min(max(x, pad), W - pad - w)
    y = min(max(y, pad), H - pad - h)
    return round(x, 2), round(y, 2), round(w, 2), round(h, 2)


def _untangle(a, b, gap):
    """Подрезать текстовый блок так, чтобы он отступил от соседа на gap по оси с меньшим нахлёстом."""
    t, o = (a, b) if a.get("type") == "text" else (b, a)
    if t.get("type") != "text":
        return None
    tx, ty, tw, th = _box(t)
    ox, oy, ow, oh = _box(o)
    dx = min(tx + tw, ox + ow) - max(tx, ox)
    dy = min(ty + th, oy + oh) - max(ty, oy)
    if dx <= dy:
        if tx < ox:
            box = dict(w=round(ox - gap - tx, 2))
        else:
            nx = ox + ow + gap
            box = dict(x=round(nx, 2), w=round(tx + tw - nx, 2))
        size = box["w"]
    else:
        if ty < oy:
            box = dict(h=round(oy - gap - ty, 2))
        else:
            ny = oy + oh + gap
            box = dict(y=round(ny, 2), h=round(ty + th - ny, 2))
        size = box["h"]
    if size < 3:
        return None
    return _set(t.get("id"), **box, **({} if t.get("fit") == "shrink" else {"fit": "shrink"}))


def _issue(level, code, eid, message, fix=None):
    return {"level": level, "code": code, "element_id": eid, "message": message, "fix": fix}


def _set(eid, **kw):
    return {"op": "set", "element_id": eid, **kw}


def lint_template(template, product=None):
    product = product or SAMPLE
    W, H = _mm(template.get("width_mm")), _mm(template.get("height_mm"))
    elements = [e for e in template.get("elements") or [] if isinstance(e, dict)]
    issues = []
    has_kazakh = False

    for i, el in enumerate(elements):
        kind, eid = el.get("type"), el.get("id") or f"#{i}"
        x, y, w, h = box = _box(el)

        if x < -0.01 or y < -0.01 or x + w > W + 0.01 or y + h > H + 0.01:
            nx, ny, nw, nh = _clamp(x, y, w, h, W, H)
            issues.append(_issue("error", "out_of_bounds", eid,
                                 f"Элемент выходит за край ценника {W:g}x{H:g} мм: при резке его обрежет",
                                 _set(eid, x=nx, y=ny, w=nw, h=nh)))
        elif kind in ("text", "qr", "image") and w > 0 and h > 0 and (
                x < CUT or y < CUT or x + w > W - CUT or y + h > H - CUT):
            nx, ny = max(x, CUT), max(y, CUT)
            nw, nh = round(min(x + w, W - CUT) - nx, 2), round(min(y + h, H - CUT) - ny, 2)
            issues.append(_issue("warning", "cut_margin", eid,
                                 f"Меньше {CUT:g} мм до края: нож гильотины гуляет на 1 мм и может задеть элемент",
                                 _set(eid, x=nx, y=ny, w=nw, h=nh)))

        if kind == "qr":
            side = min(w, h)
            if side < QR_MIN:
                cx, cy = x + w / 2, y + h / 2
                nx, ny, nw, nh = _clamp(cx - QR_MIN / 2, cy - QR_MIN / 2, QR_MIN, QR_MIN, W, H, CUT)
                issues.append(_issue("error", "qr_too_small", eid,
                                     f"QR {side:g} мм: со 30 см камера телефона его не возьмёт, нужно от {QR_MIN} мм",
                                     _set(eid, x=nx, y=ny, w=nw, h=nh)))
            qcolor = rgb(el.get("color")) or (0, 0, 0)
            bg = _bg_under(template, elements, i, box)
            d = QUIET / 2
            ring = [(x - d, y + h / 2), (x + w + d, y + h / 2), (x + w / 2, y - d), (x + w / 2, y + h + d)]
            under = _plate_at(elements, i, x + w / 2, y + h / 2)
            # поле вокруг должно быть тем же светлым фоном, что под кодом: плашка впритык к QR не считается
            dark_ring = any(_plate_at(elements, i, *p) is not under
                            or contrast(qcolor, _color_at(template, elements, i, *p)) < 3 for p in ring)
            zone = (x - QUIET, y - QUIET, w + 2 * QUIET, h + 2 * QUIET)
            near = [o.get("id") or "?" for o in elements
                    if o is not el and o.get("type") in ("text", "qr", "image", "line") and _overlap(zone, _box(o))]
            if contrast(qcolor, bg) < 3:
                issues.append(_issue("error", "qr_quiet_zone", eid,
                                     f"QR на фоне {_hex(bg)}: сканеру нужен светлый фон вокруг тёмных модулей",
                                     _set(eid, color="#000000") if contrast((0, 0, 0), bg) >= 3 else None))
            elif dark_ring:
                plate, fix = under, None
                if plate:
                    px, py, pw, ph = _clamp(x - QUIET, y - QUIET, w + 2 * QUIET, h + 2 * QUIET, W, H)
                    fix = _set(plate.get("id"), x=px, y=py, w=pw, h=ph)
                issues.append(_issue("error", "qr_quiet_zone", eid,
                                     f"Вокруг QR нет светлого поля ~{QUIET} мм: сканер не находит границу кода", fix))
            elif near:
                issues.append(_issue("warning", "qr_quiet_zone", eid,
                                     f"Вплотную к QR ({', '.join(near)}): нужно ~{QUIET} мм пустого поля, иначе сканер путает края"))
            elif x < QUIET or y < QUIET or x + w > W - QUIET or y + h > H - QUIET:
                nx, ny, nw, nh = _clamp(x, y, w, h, W, H, QUIET)
                issues.append(_issue("warning", "qr_quiet_zone", eid,
                                     f"QR у самого края: нужно ~{QUIET} мм пустого поля", _set(eid, x=nx, y=ny, w=nw, h=nh)))

        if kind != "text":
            continue
        text = _text(el, product)
        if KAZAKH.search(text):
            has_kazakh = True
        if not text or w <= 0 or h <= 0:
            continue
        size = float(el.get("font_size", 8))
        weight = int(el.get("weight", 400))
        eff = _effective_size(el, text, w, h)
        shrunk = f" (после ужатия под рамку {eff:g} pt)" if eff < size else ""

        if _is_price(el) and eff < PRICE_MIN:
            fix = _set(eid, font_size=PRICE_MIN) if size < PRICE_MIN and _fits(text, PRICE_MIN, w, h, weight) else None
            issues.append(_issue("warning", "price_font_small", eid,
                                 f"Цена {size:g} pt{shrunk}: покупатель ищет её глазами первой, нужно от {PRICE_MIN} pt",
                                 fix))
        elif eff < TEXT_MIN:
            fix = _set(eid, font_size=TEXT_MIN) if size < TEXT_MIN and _fits(text, TEXT_MIN, w, h, weight) else None
            issues.append(_issue("info" if eff >= 4.5 else "warning", "text_font_small", eid,
                                 f"Текст {size:g} pt{shrunk}: мельче {TEXT_MIN} pt читается только вплотную", fix))

        if not _fits(text, eff, w, h, weight):
            can_shrink = el.get("fit") != "shrink" and _fits(text, MIN_FONT, w, h, weight)
            issues.append(_issue("warning", "text_overflow", eid,
                                 f"«{text[:40]}» ({len(text)} симв.) не влезает в {w:g}x{h:g} мм при {eff:g} pt: хвост обрежется",
                                 _set(eid, fit="shrink") if can_shrink else None))

        fg = rgb(el.get("color", "#000")) or (0, 0, 0)
        bg = _bg_under(template, elements, i, box)
        ratio = contrast(fg, bg)
        large = eff >= 18 or (eff >= 14 and weight >= 700)
        need = 3 if large else 4.5
        if ratio < need:
            # из прошедших порог берём ближайший к задуманному цвету: светлый текст остаётся светлым
            ok = [c for c in ((255, 255, 255), (0, 0, 0)) if contrast(c, bg) >= need]
            best = min(ok, key=lambda c: contrast(c, fg)) if ok else max(
                ((0, 0, 0), (255, 255, 255)), key=lambda c: contrast(c, bg))
            issues.append(_issue("warning", "low_contrast", eid,
                                 f"Контраст {_hex(fg)} на {_hex(bg)} = {ratio:.1f}:1, нужно от {need:g}:1 (WCAG): "
                                 f"под лампами магазина текст сольётся", _set(eid, color=_hex(best))))

    solid = [e for e in elements if e.get("type") in ("text", "qr")]
    for a_i, a in enumerate(solid):
        for b in solid[a_i + 1:]:
            if _overlap(_box(a), _box(b)):
                qr = "qr" in (a.get("type"), b.get("type"))
                issues.append(_issue("error" if qr else "warning", "overlap", b.get("id"),
                                     f"{a.get('id')} и {b.get('id')} налезают друг на друга"
                                     + (": QR перестанет читаться" if qr else ""),
                                     _untangle(a, b, QUIET if qr else 0.5)))

    if not has_kazakh and any(e.get("type") == "text" for e in elements):
        issues.append(_issue("warning", "no_kazakh_text", None,
                             "Нет текста на казахском: закон о языках РК требует информацию для потребителя "
                             "на государственном языке (добавьте, например, «Бағасы» рядом с ценой)"))

    score = max(0, 100 - sum(PENALTY[i["level"]] for i in issues))
    grade = next(g for limit, g in GRADES if score >= limit)
    return {"score": score, "grade": grade, "issues": issues}


def apply_fixes(template, issues):
    """Копия шаблона с применёнными fix. Проблемы без fix пропускаются."""
    out = copy.deepcopy(template)
    by_id = {e.get("id"): e for e in out.get("elements") or [] if isinstance(e, dict)}
    for issue in issues:
        fix = issue.get("fix")
        if not fix or fix.get("op") != "set" or fix.get("element_id") not in by_id:
            continue
        by_id[fix["element_id"]].update({k: v for k, v in fix.items() if k not in ("op", "element_id")})
    return out


def autofix(template, product=None, rounds=3):
    """Чиним, пока есть что чинить: одна правка может открыть другую (увеличили QR -> упёрлись в край)."""
    result = lint_template(template, product)
    for _ in range(rounds):
        fixable = [i for i in result["issues"] if i["fix"]]
        if not fixable:
            break
        template = apply_fixes(template, fixable)
        result = lint_template(template, product)
    return template, result
