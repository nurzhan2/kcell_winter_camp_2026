"""ИИ-генерация шаблона ценника: текст и/или фото -> JSON шаблона, с циклом самопроверки через validation + lint."""
import base64
import json
import os
import re
from pathlib import Path

from .lint import autofix, lint_template
from .validation import PRODUCT_FIELDS, validate_template

MODEL = os.getenv("AI_MODEL", "claude-opus-5-5")
MAX_ITER = 3
EXAMPLE = Path(__file__).resolve().parents[2] / "templates_library" / "full-installment.json"

SYSTEM = """Ты дизайнер ценников для салонов связи Kcell в Казахстане. Отвечай ТОЛЬКО JSON-объектом шаблона, без пояснений и без markdown.

Формат шаблона:
- slug (латиница, цифры, дефис), name, version: 1, width_mm, height_mm, background (#rrggbb), border {color, style: solid|dashed|dotted|none, radius_mm}.
- elements: список, рисуются по порядку (первый внизу). Координаты x, y, w, h в мм от левого верхнего угла.
- type: text | rect | circle | qr | image | line.
- text: "bind" (путь к полю товара) ИЛИ "template" (строка с плейсхолдерами {path|filter}; статичный текст тоже через template).
  font_size в pt, weight 400..800, color, align left|center|right, valign top|middle|bottom, fit: "shrink" (ужимать шрифт под рамку),
  decoration: line-through (зачёркнутая старая цена) | underline, background (заливка под текстом).
- rect/circle: fill, radius_mm, stroke, stroke_width. line: color, stroke_width, h: 0. qr: bind "qr_data", color.
- Фильтры: money (414 996), symbol (KZT -> ₸), upper.
- Поля товара: FIELDS.

Правила качества (их проверяет автоматический контроль, нарушения вернутся тебе на исправление):
- Все элементы внутри ценника и не ближе 1.5 мм к краю (кроме фоновых rect).
- QR не меньше 15x15 мм, вокруг него 1 мм пустого светлого поля; если фон тёмный, подложи белый rect на 1 мм больше QR со всех сторон.
- Цена не мельче 10 pt, остальной текст не мельче 6 pt. Длинные тексты (name) с fit: "shrink" и запасом по высоте.
- Контраст текста к фону по WCAG: от 4.5:1 для мелкого, от 3:1 для крупного (от 14 pt bold).
- Текстовые элементы и QR не перекрываются (текст поверх rect можно).
- Обязательно есть текст на казахском (закон о языках РК), обычно пара «Бағасы / Цена».

Пример готового шаблона:
EXAMPLE"""


class AIUnavailable(Exception):
    pass


class AIError(Exception):
    pass


def enabled():
    return bool(os.getenv("PRICETAGS_AI_KEY"))


def status():
    return {"enabled": enabled(), "model": MODEL if enabled() else None, "max_iterations": MAX_ITER}


def system_prompt():
    return SYSTEM.replace("FIELDS", ", ".join(sorted(PRODUCT_FIELDS))).replace("EXAMPLE", EXAMPLE.read_text("utf-8"))


def _client():
    if not enabled():
        raise AIUnavailable("ИИ-генерация выключена: не задан PRICETAGS_AI_KEY")
    import anthropic
    # ключ только явно: без api_key SDK сам взял бы ANTHROPIC_API_KEY, а он у Claude Code свой
    return anthropic.Anthropic(api_key=os.environ["PRICETAGS_AI_KEY"], timeout=180, max_retries=2)


def _media(data):
    if data.startswith(b"%PDF"):
        return "document", "application/pdf"
    for sig, mime in ((b"\x89PNG", "image/png"), (b"\xff\xd8", "image/jpeg"), (b"GIF8", "image/gif")):
        if data.startswith(sig):
            return "image", mime
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image", "image/webp"
    raise ValueError("фото должно быть PNG, JPEG, GIF, WEBP или PDF")


def parse_json(text):
    """Модель иногда оборачивает JSON в ```json ... ```: берём от первой { до последней }."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("в ответе нет JSON-объекта")
    data = json.loads(m[0])
    if not isinstance(data, dict):
        raise ValueError("ответ должен быть JSON-объектом")
    return data


def _problems(errors, lint):
    out = [f"[валидация] {e}" for e in errors]
    if lint:
        out += [f"[{i['level']}] {i['code']} ({i['element_id'] or 'шаблон'}): {i['message']}"
                for i in lint["issues"] if i["level"] != "info"]
    return out


def generate_template(prompt=None, image_bytes=None, client=None, max_iter=MAX_ITER):
    """-> {"template", "lint", "iterations", "log": [строки для показа], "steps": [по итерации]}.
    client подменяется в тестах."""
    if not prompt and not image_bytes:
        raise ValueError("нужен prompt или фото")
    client = client or _client()
    content = []
    if image_bytes:
        kind, mime = _media(image_bytes)
        content.append({"type": kind, "source": {"type": "base64", "media_type": mime,
                                                  "data": base64.standard_b64encode(image_bytes).decode()}})
    ask = prompt or "Сделай шаблон по этому образцу ценника."
    if image_bytes:
        ask += "\nНа фото образец: повтори его компоновку, размеры и цвета, но тексты и цены привяжи к полям товара."
    content.append({"type": "text", "text": ask})
    messages = [{"role": "user", "content": content}]

    steps, log, tpl, lint, errors = [], [], None, None, ["нет ответа"]
    for it in range(1, max_iter + 1):
        resp = client.messages.create(model=MODEL, max_tokens=16000, system=system_prompt(), messages=messages)
        if resp.stop_reason == "refusal":
            raise AIError("модель отказалась генерировать шаблон")
        text = "".join(b.text for b in resp.content if b.type == "text")
        try:
            tpl = parse_json(text)
            errors = validate_template(tpl)
        except ValueError as e:  # json.JSONDecodeError тоже ValueError
            tpl, errors = None, [f"ответ не разобрать как JSON: {e}"]
        lint = lint_template(tpl) if tpl and not errors else None
        problems = _problems(errors, lint)
        steps.append({"iteration": it, "errors": errors, "score": lint and lint["score"],
                      "grade": lint and lint["grade"], "issues": [i["code"] for i in lint["issues"]] if lint else [],
                      "tokens": {"in": resp.usage.input_tokens, "out": resp.usage.output_tokens}})
        log.append(f"Итерация {it}: модель прислала шаблон" if tpl else f"Итерация {it}: ответ не JSON")
        if errors:
            log.append(f"Самопроверка {it}: {len(errors)} ошиб. валидации ({errors[0]})")
        elif lint:
            codes = ", ".join(sorted({i["code"] for i in lint["issues"] if i["level"] != "info"})) or "замечаний нет"
            log.append(f"Самопроверка {it}: {lint['grade']} {lint['score']}/100, {codes}")
        if not problems or it == max_iter:
            break
        log.append(f"Отправляю модели {len(problems)} замеч. на исправление")
        messages += [
            {"role": "assistant", "content": text},
            {"role": "user", "content": "Автоматическая проверка нашла проблемы, исправь их и пришли весь шаблон "
                                        "заново, только JSON:\n" + "\n".join(f"- {p}" for p in problems)},
        ]

    if errors:
        raise AIError("шаблон так и не прошёл валидацию: " + "; ".join(errors))
    # то, что модель не дочинила, но чинится механически (размер QR, контраст), доделываем сами
    fixed, after = autofix(tpl)
    if after["score"] > lint["score"]:
        steps.append({"iteration": "autofix", "errors": [], "score": after["score"], "grade": after["grade"],
                      "issues": [i["code"] for i in after["issues"]]})
        log.append(f"Автоисправление: {lint['score']} -> {after['score']}/100")
        tpl, lint = fixed, after
    return {"template": tpl, "lint": lint, "iterations": len(steps) - (steps[-1]["iteration"] == "autofix"),
            "log": log, "steps": steps}
