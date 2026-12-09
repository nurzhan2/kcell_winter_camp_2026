from .formatting import FILTERS, placeholders, resolve
from .layout import compute_layout
from .render import COLOR, DECORATIONS
from .units import to_mm

TYPES = {"text", "rect", "circle", "qr", "image", "line"}
# поля товара из samples/products.json
PRODUCT_FIELDS = {
    "id", "name", "currency", "price_without_tariff", "price_with_tariff",
    "installment.monthly_payment", "installment.months",
    "tariff.minutes_to_other_networks", "tariff.internet_gb", "qr_data",
}
EPS = 0.01


def _size(data, key, errors, where):
    if key not in data:
        errors.append(f"{where}: нет поля {key}")
        return None
    try:
        return to_mm(data[key])
    except ValueError:
        errors.append(f"{where}: {key} не размер: {data[key]!r}")
        return None


def _path_ok(path, product):
    if product is None:
        return path in PRODUCT_FIELDS
    try:
        resolve(product, path)
        return True
    except KeyError:
        return False


def validate_template(data, product=None):
    """Пустой список = шаблон годный. product: сверять bind с конкретным товаром, иначе со схемой."""
    if not isinstance(data, dict):
        return ["шаблон должен быть JSON-объектом"]
    errors = []
    for key in ("slug", "name"):
        if not data.get(key):
            errors.append(f"шаблон: нет поля {key}")

    width = _size(data, "width_mm", errors, "шаблон")
    height = _size(data, "height_mm", errors, "шаблон")
    if width is not None and height is not None:
        if width <= 0 or height <= 0:
            errors.append("шаблон: размеры должны быть больше 0")
        else:
            try:
                compute_layout(width, height, 1)
            except ValueError as e:
                errors.append(f"шаблон: {e}")

    elements = data.get("elements")
    if not isinstance(elements, list):
        errors.append("шаблон: elements должен быть списком")
        return errors

    seen = set()
    for i, el in enumerate(elements):
        if not isinstance(el, dict):
            errors.append(f"элемент #{i}: должен быть объектом")
            continue
        eid = el.get("id") or f"#{i}"
        where = f"элемент {eid}"
        if eid in seen:
            errors.append(f"{where}: id повторяется")
        seen.add(eid)

        kind = el.get("type")
        if kind not in TYPES:
            errors.append(f"{where}: неизвестный type {kind!r}, допустимы: {', '.join(sorted(TYPES))}")
            continue

        box = [_size(el, k, errors, where) for k in ("x", "y", "w", "h")]
        if None not in box:
            x, y, w, h = box
            if x < 0 or y < 0 or w <= 0 or h < 0 or (kind != "line" and h <= 0):
                errors.append(f"{where}: координаты не могут быть отрицательными, w/h больше 0")
            elif width and height and (x + w > width + EPS or y + h > height + EPS):
                errors.append(
                    f"{where}: выходит за границы ценника ({x:g}+{w:g} x {y:g}+{h:g} при {width:g}x{height:g} мм)")

        if kind == "text":
            if not el.get("bind") and "template" not in el:
                errors.append(f"{where}: у текста нужен bind или template")
            if "template" in el and not isinstance(el["template"], str):
                errors.append(f"{where}: template должен быть строкой")
            if "decoration" in el and el["decoration"] not in DECORATIONS:
                errors.append(f"{where}: decoration может быть: {', '.join(sorted(DECORATIONS))}")
            if "font_size" in el and not (isinstance(el["font_size"], (int, float)) and el["font_size"] > 0):
                errors.append(f"{where}: font_size должен быть числом больше 0")
            weight = el.get("weight", 400)
            if not (isinstance(weight, int) and not isinstance(weight, bool) and 100 <= weight <= 900):
                errors.append(f"{where}: weight должен быть числом от 100 до 900, например 400 или 700")
            if el.get("fit") not in (None, "shrink"):
                errors.append(f"{where}: fit может быть только shrink")
        elif kind in ("rect", "circle"):
            if "stroke" in el and not (isinstance(el["stroke"], str) and COLOR.fullmatch(el["stroke"].strip())):
                errors.append(f"{where}: stroke должен быть цветом, например #8b2fc9")
            if "stroke_width" in el:
                sw = _size(el, "stroke_width", errors, where)
                if sw is not None and sw <= 0:
                    errors.append(f"{where}: stroke_width должен быть больше 0")
        elif kind == "qr" and not el.get("bind") and not el.get("value"):
            errors.append(f"{where}: у QR нужен bind или value")
        elif kind == "image" and not el.get("src"):
            errors.append(f"{where}: у картинки нужен src")

        if el.get("bind") and not _path_ok(el["bind"], product):
            errors.append(f"{where}: поле товара {el['bind']!r} не существует")
        if isinstance(el.get("template"), str):
            for path, names in placeholders(el["template"]):
                if not _path_ok(path, product):
                    errors.append(f"{where}: плейсхолдер {{{path}}}: поле товара не существует")
                for n in names:
                    if n not in FILTERS:
                        errors.append(f"{where}: неизвестный фильтр {n!r}, допустимы: {', '.join(FILTERS)}")
    return errors
