# Раунд 2: дифференциация (контракт дополнений)

Заморозка фич в 16:00. Новые фичи живут в отдельных Django-приложениях, чтобы не пересекаться с api.

## Владение файлами (дополнение к CONTRACT.md)
| Агент | Ветка | Файлы |
|---|---|---|
| core | agent/core | core/services/lint.py, core/services/ai.py, smart/** (новое приложение), core/test_services.py |
| ops | agent/ops | ops/** (новое приложение), core/templates/ops/** |
| editor | agent/editor | core/templates/editor/**, core/static/editor/** |
Подключение нового приложения: ОДНА строка в INSTALLED_APPS и ОДНА строка include в config/urls.py — больше в config/** ничего не трогать.

## A. Контроль качества ценника (core)
core/services/lint.py — чистый Python:
```python
def lint_template(template: dict, product: dict | None = None) -> dict
# -> {"score": 0..100, "grade": "A|B|C|D", "issues": [
#      {"level": "error|warning|info", "code": "qr_too_small", "element_id": "qr",
#       "message": "QR 12 мм — со 30 см не сканируется, нужно от 15 мм",
#       "fix": {"op": "set", "element_id": "qr", "w": 15, "h": 15}}]}
def apply_fixes(template: dict, issues: list) -> dict
```
Правила (каждое = код + штраф + человеческое объяснение + авто-фикс где можно):
- qr_too_small (<15 мм), qr_quiet_zone (нет отступа вокруг QR ~1 мм)
- price_font_small (цена < 10 pt), text_font_small (< 6 pt)
- low_contrast (WCAG < 4.5 для мелкого, < 3 для крупного текста)
- overlap (пересечение текстовых элементов/QR), out_of_bounds, cut_margin (< 1.5 мм до края)
- no_kazakh_text (нет ни одного текста с казахскими буквами ӘҒҚҢӨҰҮҺІ) — level warning, "закон о языках РК: информация для потребителя на государственном языке"
- text_overflow (текст не влезает даже при fit=shrink, оценка по длине)
API (smart/): POST /api/templates/lint/ {"template": {...}, "product": "<id>"?} -> результат lint;
POST /api/templates/autofix/ {"template": {...}} -> {"template": исправленный, "lint": новый результат}.

## B. ИИ-генерация шаблона (core)
core/services/ai.py: generate_template(prompt: str | None, image_bytes: bytes | None) -> dict
- Anthropic Messages API (пакет anthropic), модель из env AI_MODEL (по умолчанию claude-sonnet-4-5 или актуальная — проверь через Context7), ключ из env PRICETAGS_AI_KEY (НЕ ANTHROPIC_API_KEY — его перехватывает Claude Code), передавать явно: anthropic.Anthropic(api_key=...); для локалки читать также из файла .env в корне (простым парсером, .env в .gitignore).
- System prompt: формат шаблона из CONTRACT.md + пример full-installment + поля товара; ответ строго JSON.
- Цикл самопроверки: validate_template + lint_template -> если errors, отправить их модели и попросить исправить, максимум 3 итерации. Вернуть {"template", "lint", "iterations", "log": [...]}.
- Нет ключа -> функция недоступна: GET /api/ai/status -> {"enabled": false}; POST отдаёт 503 с понятным текстом.
API (smart/): POST /api/templates/generate/ (JSON {"prompt"} или multipart image + prompt), GET /api/ai/status.
Тесты: мок клиента Anthropic (цикл исправления на фейковых ответах), без сети.

## C. Наблюдаемость и версии (ops)
- GET /metrics (Prometheus text format, без внешних пакетов или prometheus_client): pricetags_tags_printed_total, pricetags_jobs_total{status}, pricetags_render_seconds (summary/гистограмма), pricetags_queue_depth (если Redis есть), pricetags_stale_products.
- /stats — страница (Django template, стиль лендинга, CSS в классах): KPI-карточки и простые графики (SVG или Chart.js из static/vendor): ценники за день, время рендера p50/p95, топ шаблонов, устаревшие ценники.
- История версий: модель TemplateVersion (snapshot при каждом изменении шаблона через сигнал post_save, если version выросла). GET /api/templates/{slug}/versions/, GET .../versions/{n}/diff/?to=m (JSON diff элементов: added/removed/changed поля), POST .../versions/{n}/restore/ (требует входа, если логин уже есть).
- Тесты на всё.

## D. Редактор (editor) — после полировки
- Панель "Качество": бейдж оценки (A 92/100), список проблем, клик -> выделяет элемент, кнопка "Исправить" (autofix) и "Исправить всё". Обновляется вместе с превью (debounce).
- Кнопка "Сгенерировать ИИ": модалка с текстом и загрузкой фото, показывает итерации самопроверки (лог), результат открывается в редакторе как черновик. Если GET /api/ai/status enabled=false — кнопка скрыта.
- "История": список версий, diff, восстановить.
