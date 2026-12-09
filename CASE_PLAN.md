# Кейс: конструктор ценников (Kcell Winter Camp 2026)

## ТЗ коротко
- Python backend: ценники по настраиваемым шаблонам -> PDF на A4.
- Шаблоны загружаются без изменения кода, их сколько угодно.
- Размер ценника в мм/см; позиции текста, цены, характеристик, QR.
- Любое число товаров и копий, перенос на следующие листы.
- Товары: JSON / моки / локальная БД (CRUD товаров не обязателен).
- Обязательно: Docker Compose, примеры данных и шаблонов, инструкция, тесты.
- Бонус: drag-and-drop редактор шаблонов; превью без скачивания PDF; деплой с логином и CRUD шаблонов.

## Образцы (samples/)
- qr (19): мини, только название + QR (фиолетовый), ~25x28 мм, 3 в ряд.
- qr (21): полный: название, плашка рассрочки "69 166 x 6 ай/мес", тариф (мин + ГБ, каз/рус),
  цены с тарифом / без тарифа с ₸, бейджи Trade-In и 0-0-6, телефон с QR "Барлық бөліп төлеу нұсқалары / Все варианты рассрочки". ~85x67 мм, 2 в ряд.
- qr (23): промо "смартфон + тариф, В КОМПЛЕКТЕ ДЕШЕВЛЕ", KCELL, зелёный круг, телефон с QR. ~60x85 мм, 3 в ряд.
- Образцы на Letter (612x792pt), а по ТЗ нужен A4: делаем A4, упомянуть на защите.
- Шрифт должен поддерживать казахские буквы и ₸ (Ә, Ғ, Қ, Ң, Ө, Ұ, Ү, Һ, І): встраиваем DejaVu Sans / Inter / Roboto.
- Деньги: пробел между тысячами (414 996 ₸).

## Архитектура
- Django + DRF, PostgreSQL в compose (SQLite локально).
- Модели: Template(name, slug, width_mm, height_mm, elements JSON, is_active), Product (seed из products.json), PrintJob (опц. история).
- Шаблон = JSON: размер + список элементов с координатами в мм:
  text / price / qr / rect / circle / image / badge; поля: x, y, w, h, font_size, weight, color, align, bind="installment.monthly_payment", format="money|template", text="{months} ай".
- Рендер: шаблон + товар -> HTML с абсолютным позиционированием в мм -> PDF.
  Один и тот же HTML = превью в браузере (бонус 2 бесплатно).
- Раскладка: чистый Python-модуль layout.py: из размера ценника, полей и отступов считает колонки/строки и страницы. Легко тестировать.
- QR: segno или qrcode -> SVG inline.
- PDF: WeasyPrint (в Docker) или Playwright Chromium (образцы сделаны HeadlessChrome). На Windows проще Playwright.

## API
- GET/POST /api/templates/, GET/PUT/DELETE /api/templates/{id}/
- POST /api/templates/import/ (загрузка JSON-файла шаблона)
- GET /api/products/
- POST /api/print/ {template, items:[{product, copies}], page:"A4", margin_mm, gap_mm, cut_marks} -> application/pdf
- GET /api/templates/{id}/preview/?product=... -> HTML
- Валидация шаблона: элемент не выходит за границы, bind существует, ценник помещается на A4 -> понятная 400.

## Тесты
- layout: сколько ценников на лист, перенос на 2-ю страницу, слишком большой ценник -> ошибка.
- template validation, money format, bind по вложенным полям.
- API: /api/print возвращает PDF, число страниц правильное (pypdf).

## Wow для жюри
1. Drag-and-drop редактор (interact.js) с сеткой в мм + live preview.
2. 3 шаблона 1-в-1 как образцы, загружены как JSON без кода.
3. Метки реза (cut marks) и экономия бумаги: показываем «ценников на лист».
4. Авто-уменьшение шрифта для длинных названий.
5. Деплой на Railway с логином.
6. Лендинг на / объясняет продукт, /api/docs/ Swagger.
