# Конструктор ценников

Kcell Winter Camp 2026, Python backend. Ценники по настраиваемым шаблонам, выход: PDF на A4.

## Проблема

Ценники в салонах делают вручную: менеджер правит макет, двигает QR, печатает по одному. Новая акция или другой размер бумаги значат новый макет и новая работа. Опечатка в цене попадает на полку.

## Решение

Шаблон ценника это JSON-файл: размер в мм или см и список элементов с координатами. Товар это JSON с ценами, рассрочкой, тарифом и ссылкой для QR. Сервис подставляет товар в шаблон, раскладывает ценники по листам A4 и отдаёт PDF.

- Шаблонов сколько угодно, добавляются файлом или через API, код не меняется.
- Три образца (`mini-qr`, `full-installment`, `promo-bundle`) повторяют макеты из `samples/`, плюс `sale-red` и `shelf-label` как доказательство, что формат универсален.
- Превью это тот же HTML, который уходит в PDF, поэтому печатать вслепую не нужно.
- Любое число товаров и копий, перенос на следующие листы, метки реза.
- Для длинных названий шрифт уменьшается сам (`fit: shrink`).
- Шрифт со всеми казахскими буквами и символом ₸, деньги с пробелом между тысячами (414 996 ₸).

## Архитектура

```mermaid
flowchart LR
    U[Браузер / редактор / мобильное PWA] -->|HTTP| API[Django + DRF]
    API --> DB[(PostgreSQL)]
    API -->|малое задание| SVC
    API -->|большое задание| Q[(Redis)]
    Q --> W[Celery worker]
    W --> SVC
    subgraph SVC[core/services, чистый Python]
        F[formatting] --> R[render HTML]
        L[layout] --> R
        V[validation] --> R
        R --> P[pdf: Chromium]
    end
    P --> S[(PDF хранилище)]
    API --> S
```

Сервисный слой не зависит от Django, поэтому его можно запускать в отдельном воркере без изменений.

## Запуск

Одна команда, нужен только Docker:

```
docker compose up --build
```

Сервис на http://localhost:8000, Swagger на `/api/docs/`, редактор `/editor/`, мобильная версия `/m/`.

Локально без Docker (SQLite):

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
python manage.py migrate
python manage.py seed
python manage.py runserver
```

`seed` загружает товары из `samples/products.json` и шаблоны из `templates_library/`.

## Формат шаблона

```json
{
  "slug": "full-installment",
  "name": "Полный: рассрочка + тариф + QR",
  "version": 1,
  "width_mm": 85, "height_mm": 67,
  "background": "#ffffff",
  "border": {"color": "#b5b5b5", "style": "dashed", "radius_mm": 3},
  "elements": [
    {"id": "title", "type": "text", "x": 3, "y": 2, "w": 79, "h": 8, "bind": "name",
     "font_size": 8, "weight": 600, "align": "center", "fit": "shrink"},
    {"id": "plate", "type": "rect", "x": 3, "y": 12, "w": 48, "h": 11, "fill": "#8b2fc9", "radius_mm": 2},
    {"id": "installment", "type": "text", "x": 5, "y": 12, "w": 31, "h": 11,
     "template": "{installment.monthly_payment|money} x {installment.months}",
     "font_size": 15, "weight": 700, "color": "#ffffff", "align": "right", "valign": "middle"},
    {"id": "qr", "type": "qr", "x": 58, "y": 27, "w": 20, "h": 20, "bind": "qr_data", "color": "#5b2a86"}
  ]
}
```

| Поле | Значение |
|---|---|
| размеры, координаты | мм; допустимы строки `"8.5cm"`, `"85mm"` |
| `type` | `text`, `rect`, `circle`, `qr`, `image`, `line` |
| `bind` | путь до поля товара через точку: `installment.months` |
| `template` | строка с `{путь\|фильтр}`; без плейсхолдеров это статичный текст |
| фильтры | `money` (414 996), `symbol` (KZT в ₸), `upper` |
| `fit: "shrink"` | уменьшает шрифт, пока текст не влезет в рамку |
| `stroke`, `stroke_width` | контур у `rect` (рамка телефона) |

Поля товара: `id`, `name`, `currency`, `price_with_tariff`, `price_without_tariff`, `installment.{monthly_payment, months}`, `tariff.{minutes_to_other_networks, internet_gb}`, `qr_data`. Примеры в `samples/products.json` (15 товаров).

Добавить шаблон: положить JSON в `templates_library/` и выполнить `python manage.py seed`, либо загрузить через API.

## API

Полное описание в Swagger (`/api/docs/`). Основное:

```
# товары и шаблоны
curl localhost:8000/api/products/
curl localhost:8000/api/products/lookup/?qr=https://activ.kz/shop/shorturl/pdf8dn/
curl localhost:8000/api/templates/
curl -F file=@templates_library/sale-red.json localhost:8000/api/templates/import/

# превью одного ценника (HTML)
curl "localhost:8000/api/templates/full-installment/preview/?product=apple-airpods-5-white"

# PDF синхронно
curl -X POST localhost:8000/api/print/ -H "Content-Type: application/json" -o tags.pdf -d '{
  "template": "full-installment",
  "items": [{"product": "apple-airpods-5-white", "copies": 4}],
  "page": "A4", "margin_mm": 8, "gap_mm": 2, "cut_marks": true}'

# асинхронно: большое задание
curl -X POST localhost:8000/api/print-jobs/ -H "Content-Type: application/json" -d '{...то же тело...}'
curl localhost:8000/api/print-jobs/<id>/
curl -o big.pdf localhost:8000/api/print-jobs/<id>/download/

curl localhost:8000/healthz
```

Ошибки: `400 {"errors": [...]}` (шаблон не прошёл проверку, ценник не помещается на лист), `404`, `413` (ценников больше лимита).

## Масштабирование

Цель: 300 салонов и тысячи ценников в задании.

- **Очередь.** Большие задания идут через `POST /api/print-jobs/`: ответ 202 сразу, Celery рендерит в фоне, клиент опрашивает статус. Малые (до 200 ценников) делаются синхронно.
- **Воркеры.** Воркеры stateless, их число растёт горизонтально. Каждый держит один запущенный Chromium и переиспользует его.
- **Один вызов Chromium на задание.** Весь документ собирается в один HTML, а не по ценнику.
- **Stateless API.** Несколько реплик gunicorn за nginx, PDF лежат в общем хранилище (volume или S3/MinIO), а не в памяти процесса.
- **Кэш.** QR SVG и HTML ценника кэшируются по ключу `hash(версия шаблона, товар)`: повторная печать почти мгновенная.
- **Версии шаблонов.** При правке `version` растёт, задание запоминает версию, перепечатка воспроизводима.
- **База.** PostgreSQL, индексы на `slug` и `id`, пагинация, лимит на размер задания.
- **Наблюдаемость.** `/healthz` проверяет БД и Redis, в логах время рендера.
- **Дальше.** Мультитенантность по салонам и регионам, CDN для PDF, права на шаблоны по ролям.

Замер: `python bench.py 1000 full-installment` печатает число ценников, страниц и секунды (`--html` измеряет только сборку HTML). Прогон на ноутбуке разработчика (Windows, один Chromium, 1000 ценников, 15 товаров):

| Шаблон | Страниц | Секунд | Ценников/с | PDF |
|---|---|---|---|---|
| mini-qr | 16 | 2.2 | 462 | 3.1 МБ |
| shelf-label | 50 | 2.0 | 491 | 0.7 МБ |
| sale-red | 56 | 3.2 | 314 | 1.9 МБ |
| promo-bundle | 112 | 6.8 | 147 | 13.4 МБ |
| full-installment | 125 | 9.9 | 101 | 13.6 МБ |

Сборка HTML занимает около 0.1 с, всё остальное время уходит на Chromium. Поэтому большие задания уходят в очередь, а воркеров можно добавлять.

## Тесты

```
python manage.py test
```

Покрыто: раскладка (сколько на лист, перенос на следующую страницу, слишком большой ценник), валидация шаблонов, формат денег, `bind` по вложенным полям, API печати (PDF, число страниц через pypdf).

## Допущения

- Образцы в `samples/` сделаны на Letter, мы печатаем на A4.
- Размеры и позиции элементов в трёх образцах подобраны по PDF-образцам на глаз, не по пикселям.
- Товары берутся из JSON и БД, CRUD товаров не нужен по ТЗ.

## Чек-лист ТЗ

- [x] Шаблоны из JSON без изменения кода (`templates_library/`, `/api/templates/import/`)
- [x] Размеры в мм и см
- [x] Позиции текста, цены, характеристик, QR
- [x] Любое число товаров и копий, перенос на следующие листы
- [x] Товары из JSON и БД (`samples/products.json`)
- [x] Образцы данных и шаблонов
- [x] Docker Compose
- [x] Тесты
- [x] Бонус: превью без PDF, редактор шаблонов

## Что дальше

- Логин и роли для CRUD шаблонов, деплой с доменом.
- Мультитенантность: свои шаблоны и товары у каждого салона.
- Импорт товаров из CSV и 1С, массовый выбор по фильтру.
- Печать на рулонных принтерах и другие форматы бумаги.
