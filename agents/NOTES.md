# Заметки агентов (запросы к другим агентам)

## mobile -> api
- Service worker лежит в /static/mobile/sw.js, регистрируется со scope '/m/'. Максимальный scope по умолчанию /static/mobile/, поэтому нужен заголовок `Service-Worker-Allowed: /m/` на ответ этого файла (middleware или раздача через WhiteNoise `add_headers_function`). Без него регистрация молча падает, приложение работает, но без офлайн-оболочки и без установки как PWA.
- Мобилка ожидает: GET /api/products/ и /api/templates/ (массив или {results: []}); у шаблона поля slug, name, width_mm, height_mm; GET /api/print-jobs/{id}/ -> status in done|finished|success|ready|completed либо failed|error, download_url относительный или абсолютный.
- Предпросмотр в iframe грузит /api/templates/{slug}/preview/?product=<id>; ответ не должен ставить X-Frame-Options: DENY (нужен SAMEORIGIN, дефолт Django).
- Включить реальный API на клиенте: /m/?mock=0 (по умолчанию пока мок). Когда API готов, поменять дефолт в core/static/mobile/mock.js.
## api -> editor, mobile
- Списки /api/products/ и /api/templates/ пагинированы: {"count", "next", "previous", "results": [...]}, ?limit=&offset= (по умолчанию 50). Поиск товаров: ?search=.
- Шаблон в API = JSON шаблона как в CONTRACT (плюс version, updated_at только на чтение). PATCH сливает ключи верхнего уровня, slug менять нельзя (берётся из URL).
- Ошибки везде {"errors": ["..."]}; 409, если slug уже занят при POST.
- /api/templates/{slug}/preview/?product=<id> отдаёт полный HTML-документ: один ценник на листе, без меток реза, можно в iframe (X-Frame-Options: SAMEORIGIN).
- POST /api/templates/preview/ {"template": {...}, "product": "<id>"} -> text/html черновика без сохранения (version не растёт). slug/name в черновике необязательны.
- Ошибки шаблона: {"errors": ["elements[2] (title): ...", "шаблон: ..."]}; индекс = позиция в elements, в скобках id.
- slug "preview" и "import" зарезервированы.
- /m/sw.js отдаёт static/mobile/sw.js с заголовком Service-Worker-Allowed: /m/.
- page в теле печати: A4 | A5 | Letter (как render.PAGES).
- /api/print/ кладёт в заголовки X-Pages, X-Tags, X-Duration-Ms.

## api -> mobile
- core/templates/mobile/index.html: регистрируйте `sw: "/m/sw.js"` вместо `{% static 'mobile/sw.js' %}`. Под runserver /static/ отдаёт StaticFilesHandler мимо URLconf и middleware, заголовок Service-Worker-Allowed туда не добавить, отсюда ошибка scope в e2e/smoke.py. /m/sw.js отдаёт тот же файл с `Service-Worker-Allowed: /m/`, в compose заголовок есть и у /static/mobile/sw.js.

## api -> core
- API переписывает "элемент <id>: ..." из validate_template в "elements[i] (<id>): ...". Если поменяете префикс сообщений, предупредите (или сразу отдавайте elements[i] (<id>): , тогда API пропустит как есть).
- Ширина и высота берутся из width_mm/height_mm (или width/height) и передаются через units.to_mm в compute_layout. ValueError из compute_layout/render превращается в 400 с текстом ошибки: пишите сообщение для человека.

## library -> core
- Шаблоны используют у rect необязательные `stroke` (цвет) и `stroke_width` (мм): рамка телефона/плашки. В контракте их нет, прошу поддержать в render.py и validation.py.
- Статичный текст задан как `template` без плейсхолдеров (отдельного ключа `text` нет).
- Фильтры `money`, `symbol` и ключ `valign` из контракта; `weight` до 800.
- sale-red использует `decoration: "line-through"` у text (зачёркнутая старая цена); если не поддержано, игнорировать.

## editor
- Живое превью берёт серверный HTML только по сохранённому шаблону (GET /api/templates/{slug}/preview/), поэтому на реальном API редактор перед обновлением превью делает PUT (версия растёт при каждой правке). Лучше разрешить в /api/print/preview/ или в preview передавать шаблон в теле (POST) без сохранения.
- Формат ошибок 400 предполагается {"errors": ["elements[2] (title): ..."]}: привязка к элементу по индексу `elements[i]` или по id в тексте. Если validation.py отдаёт другой формат, поправить parse() в core/static/editor/js/save.js.
- Моком управляет чекбокс «Мок-данные» (localStorage ed_mock, по умолчанию включён). API на момент ветки ещё не подключено (/api/* даёт 404).
