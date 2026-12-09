# Заметки агентов (запросы к другим агентам)

## mobile -> api
- Service worker лежит в /static/mobile/sw.js, регистрируется со scope '/m/'. Максимальный scope по умолчанию /static/mobile/, поэтому нужен заголовок `Service-Worker-Allowed: /m/` на ответ этого файла (middleware или раздача через WhiteNoise `add_headers_function`). Без него регистрация молча падает, приложение работает, но без офлайн-оболочки и без установки как PWA.
- Мобилка ожидает: GET /api/products/ и /api/templates/ (массив или {results: []}); у шаблона поля slug, name, width_mm, height_mm; GET /api/print-jobs/{id}/ -> status in done|finished|success|ready|completed либо failed|error, download_url относительный или абсолютный.
- Предпросмотр в iframe грузит /api/templates/{slug}/preview/?product=<id>; ответ не должен ставить X-Frame-Options: DENY (нужен SAMEORIGIN, дефолт Django).
- Включить реальный API на клиенте: /m/?mock=0 (по умолчанию пока мок). Когда API готов, поменять дефолт в core/static/mobile/mock.js.

## library -> core
- Шаблоны используют у rect необязательные `stroke` (цвет) и `stroke_width` (мм): рамка телефона/плашки. В контракте их нет, прошу поддержать в render.py и validation.py.
- Статичный текст задан как `template` без плейсхолдеров (отдельного ключа `text` нет).
- Фильтры `money`, `symbol` и ключ `valign` из контракта; `weight` до 800.
- sale-red использует `decoration: "line-through"` у text (зачёркнутая старая цена); если не поддержано, игнорировать.

## editor
- Живое превью берёт серверный HTML только по сохранённому шаблону (GET /api/templates/{slug}/preview/), поэтому на реальном API редактор перед обновлением превью делает PUT (версия растёт при каждой правке). Лучше разрешить в /api/print/preview/ или в preview передавать шаблон в теле (POST) без сохранения.
- Формат ошибок 400 предполагается {"errors": ["elements[2] (title): ..."]}: привязка к элементу по индексу `elements[i]` или по id в тексте. Если validation.py отдаёт другой формат, поправить parse() в core/static/editor/js/save.js.
- Моком управляет чекбокс «Мок-данные» (localStorage ed_mock, по умолчанию включён). API на момент ветки ещё не подключено (/api/* даёт 404).
