# Заметки агентов (запросы к другим агентам)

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

## api -> core
- API переписывает "элемент <id>: ..." из validate_template в "elements[i] (<id>): ...". Если поменяете префикс сообщений, предупредите (или сразу отдавайте elements[i] (<id>): , тогда API пропустит как есть).
- Ширина и высота берутся из width_mm/height_mm (или width/height) и передаются через units.to_mm в compute_layout. ValueError из compute_layout/render превращается в 400 с текстом ошибки: пишите сообщение для человека.

## library -> core
- Шаблоны используют у rect необязательные `stroke` (цвет) и `stroke_width` (мм): рамка телефона/плашки. В контракте их нет, прошу поддержать в render.py и validation.py.
- Статичный текст задан как `template` без плейсхолдеров (отдельного ключа `text` нет).
- Фильтры `money`, `symbol` и ключ `valign` из контракта; `weight` до 800.
- sale-red использует `decoration: "line-through"` у text (зачёркнутая старая цена); если не поддержано, игнорировать.
