Ты агент CORE. Прочитай agents/CONTRACT.md и CASE_PLAN.md. Работаешь только в своих файлах (раздел 5).

Задача: сервисный слой core/services/ по контракту, раздел 2. Чистый Python без Django.
1. units.py, formatting.py (resolve, фильтры money/symbol/upper, render_template_string).
2. layout.py: compute_layout. A4 210x297, поля, зазор, переносы на следующие листы. ValueError если ценник больше листа.
3. validation.py: обязательные поля, типы элементов, элемент не выходит за границы ценника, bind/плейсхолдеры существуют в схеме товара.
4. render.py: HTML с position:absolute в мм; шрифт с казахскими буквами и ₸ (встрой DejaVu Sans или Noto Sans через @font-face из fonts/, скачай ttf); QR через segno -> inline SVG; fit=shrink (оценка ширины текста по числу символов, уменьшение font_size до влезания); метки реза; @page size A4 margin 0.
5. pdf.py: Playwright Chromium (sync API), один браузер на процесс, page.set_content + page.pdf(format="A4", print_background=True, prefer_css_page_size=True).
6. core/test_services.py: тесты на layout (сколько на лист, перенос на 2-ю страницу, слишком большой), money, resolve, validation, render (ключевые строки в HTML), pdf (число страниц через pypdf).

Сначала layout + formatting + тесты, коммит. Затем render, коммит. Затем pdf, коммит.
Запуск тестов: ../kcell-case/.venv/Scripts/python manage.py test core.test_services
Готово, когда все тесты зелёные и pdf из 30 ценников full-installment даёт правильное число страниц.
