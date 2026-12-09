# КОНТРАКТ (общий для всех агентов, менять только через оркестратора)

Кейс: конструктор ценников -> PDF A4. ТЗ: CASE_PLAN.md. Стек: Django + DRF, Python 3.12.
Python: ../kcell-case/.venv/Scripts/python (общий venv, НЕ создавать свой).

## 1. Формат шаблона (JSON, файл = шаблон, грузится без изменения кода)
```json
{
  "slug": "full-installment",
  "name": "Полный: рассрочка + тариф + QR",
  "version": 1,
  "width_mm": 85, "height_mm": 67,
  "background": "#ffffff",
  "border": {"color": "#b5b5b5", "style": "dashed", "radius_mm": 3},
  "elements": [
    {"id": "title", "type": "text", "x": 2, "y": 1.5, "w": 81, "h": 4,
     "bind": "name", "font_size": 7, "weight": 400, "align": "center", "color": "#111", "fit": "shrink"},
    {"id": "plate", "type": "rect", "x": 20, "y": 6, "w": 45, "h": 9, "fill": "#8b2fc9", "radius_mm": 1.5},
    {"id": "installment", "type": "text", "x": 20, "y": 6, "w": 45, "h": 9,
     "template": "{installment.monthly_payment|money} x {installment.months}",
     "font_size": 16, "weight": 700, "color": "#fff", "align": "center", "valign": "middle"},
    {"id": "price", "type": "text", "x": 5, "y": 48, "w": 25, "h": 5,
     "template": "{price_with_tariff|money} {currency|symbol}", "font_size": 10, "weight": 700},
    {"id": "qr", "type": "qr", "x": 62, "y": 24, "w": 17, "h": 17, "bind": "qr_data", "color": "#000"},
    {"id": "dot", "type": "circle", "x": 0, "y": 0, "w": 4, "h": 4, "fill": "#f26f21"},
    {"id": "logo", "type": "image", "x": 0, "y": 0, "w": 10, "h": 5, "src": "kcell-text.svg"}
  ]
}
```
- Координаты и размеры в мм (можно "width": "8.5cm": парсер принимает число=мм или строку с "mm"/"cm").
- font_size в pt. type: text | rect | circle | qr | image | line.
- text: либо "bind" (путь через точку), либо "template" с плейсхолдерами {path|filter}.
- Фильтры: money (414 996, узкий неразрывный пробел), symbol (KZT -> ₸), upper.
- fit: "shrink" = уменьшать шрифт, пока текст не влезет в w x h.
- Библиотека шаблонов: templates_library/*.json (3 образца 1-в-1: mini-qr, full-installment, promo-bundle).

## 2. Сервисный слой (чистый Python, без Django) — core/services/
```python
# units.py
def to_mm(value) -> float                      # 85, "85mm", "8.5cm"
# formatting.py
def resolve(product: dict, path: str)           # "installment.months"
def render_template_string(tpl: str, product: dict) -> str
# layout.py
@dataclass
class Layout: cols: int; rows: int; per_page: int; pages: int; positions: list[tuple[int, float, float]]  # (page, x_mm, y_mm)
def compute_layout(tag_w, tag_h, count, page_w=210, page_h=297, margin=8, gap=2) -> Layout   # ValueError если не влезает
# validation.py
def validate_template(data: dict) -> list[str]  # пустой список = ок
# render.py
def render_tag_html(template: dict, product: dict) -> str          # один ценник (фрагмент)
def render_document_html(template: dict, items: list[tuple[dict, int]], page="A4", margin=8, gap=2, cut_marks=True) -> str
# pdf.py
def html_to_pdf(html: str) -> bytes            # Playwright Chromium, браузер переиспользуется
```

## 3. HTTP API (DRF)
| Метод | Путь | Что |
|---|---|---|
| GET | /api/products/ | список товаров (seed из samples/products.json) |
| GET | /api/products/lookup/?qr=<url> | товар по qr_data (для сканера в мобилке) |
| GET, POST | /api/templates/ | список / создать (JSON шаблона) |
| GET, PUT, PATCH, DELETE | /api/templates/{slug}/ | шаблон; при изменении version += 1 |
| POST | /api/templates/import/ | multipart file=*.json |
| GET | /api/templates/{slug}/preview/?product=<id> | text/html одного ценника |
| POST | /api/print/preview/ | text/html всех листов (тело как у /api/print/) |
| POST | /api/print/ | application/pdf синхронно (до 200 ценников) |
| POST | /api/print-jobs/ | 202 {"id","status":"queued"} асинхронно (Celery) |
| GET | /api/print-jobs/{id}/ | {"status","pages","tags","duration_ms","download_url"} |
| GET | /api/print-jobs/{id}/download/ | PDF |
| GET | /healthz | {"db":"ok","redis":"ok|skipped"} |

Тело печати:
```json
{"template": "full-installment", "items": [{"product": "apple-airpods-5-white", "copies": 4}],
 "page": "A4", "margin_mm": 8, "gap_mm": 2, "cut_marks": true}
```
Ошибки: 400 {"errors": [...]} (валидация), 404, 413 если ценников > лимита.

## 4. Страницы (UI)
- / лендинг (уже есть), /editor/ редактор, /m/ мобильное PWA, /api/docs/ Swagger.

## 5. Владение файлами (трогать ТОЛЬКО свои)
| Агент | Ветка | Файлы |
|---|---|---|
| core | agent/core | core/services/**, core/test_services.py, fonts/** |
| api | agent/api | core/models.py, serializers.py, views.py, tasks.py, admin.py, migrations/**, config/**, core/tests.py, core/management/**, Dockerfile, docker-compose.yml, requirements.txt |
| library | agent/library | templates_library/**, samples/**, README.md, docs/**, bench.py, landing.html (тексты) |
| editor | agent/editor | core/templates/editor/**, core/static/editor/** |
| mobile | agent/mobile | core/templates/mobile/**, core/static/mobile/** |

## 6. Правила
- Маленькие коммиты: feat:/fix:/test:/docs:, без AI-футеров.
- Перед каждым коммитом: тесты своей части зелёные.
- Чужие модули не править; нужен интерфейс, которого нет -> мок + заметка в agents/NOTES.md.
- Код как написанный человеком: короткие имена, комменты только где неочевидно, без лишних try/except.

| android | agent/android | android_app/** |
