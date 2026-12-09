[![CI](https://github.com/nurzhan2/kcell_winter_camp_2026/actions/workflows/ci.yml/badge.svg)](https://github.com/nurzhan2/kcell_winter_camp_2026/actions/workflows/ci.yml)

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

## Для жюри: как проверить за 2 минуты

Живая версия: https://web-production-a909e215.up.railway.app (Railway: web, PostgreSQL, Redis). Логин не нужен, всё открыто.

1. Откройте `/editor/` и выберите слева шаблон «Полный: рассрочка + тариф + QR». Двигайте элементы мышью, внизу серверное превью обновится.
2. Нажмите «Печать»: в новой вкладке откроется PDF на A4 с ценниками и метками реза.
3. Откройте `/api/docs/` (Swagger), выполните `POST /api/print-jobs/` с телом из примера: большое задание уйдёт в очередь Celery, статус смотрите в `GET /api/print-jobs/{id}/`.

Дополнительно: `/m/` мобильное PWA со сканером QR, `/` лендинг. Метрики 1 и 3 воркеров ниже, в разделе «Масштабирование».

## Как это выглядит

Редактор шаблонов (`/editor/`):

![Редактор](docs/img/editor.png)

Лист A4 с ценниками, тот же HTML, который уходит в PDF:

![Лист A4](docs/img/pdf-sheet.png)

Мобильная версия (`/m/`):

<img src="docs/img/mobile.png" alt="Мобильная версия" width="300">

Скриншоты снимает `python docs/screenshots.py http://127.0.0.1:8000` (нужен запущенный сервер).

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
docker compose up --build -d
```

Поднимаются web (gunicorn), worker (Celery), postgres и redis. Миграции и `seed` выполняются при старте web. Сервис на http://localhost:8080 (порт меняется через `WEB_PORT`, например `WEB_PORT=9000 docker compose up -d`), Swagger на `/api/docs/`, редактор `/editor/`, мобильная версия `/m/`. Postgres и redis наружу не публикуются. Больше воркеров: `docker compose up -d --scale worker=3`.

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

Полное описание в Swagger (`/api/docs/`). Примеры для compose (порт 8080), для `runserver` замените на 8000:

```
# товары и шаблоны
curl localhost:8080/api/products/
curl localhost:8080/api/products/lookup/?qr=https://activ.kz/shop/shorturl/pdf8dn/
curl localhost:8080/api/templates/
curl -F file=@templates_library/sale-red.json localhost:8080/api/templates/import/

# превью одного ценника (HTML)
curl "localhost:8080/api/templates/full-installment/preview/?product=apple-airpods-5-white"

# превью черновика из редактора, без сохранения и без роста version
curl -X POST localhost:8080/api/templates/preview/ -H "Content-Type: application/json"   -d '{"template": {"width_mm": 25, "height_mm": 28, "elements": []}, "product": "apple-airpods-5-white"}'

# PDF синхронно
curl -X POST localhost:8080/api/print/ -H "Content-Type: application/json" -o tags.pdf -d '{
  "template": "full-installment",
  "items": [{"product": "apple-airpods-5-white", "copies": 4}],
  "page": "A4", "margin_mm": 8, "gap_mm": 2, "cut_marks": true}'

# асинхронно: большое задание
curl -X POST localhost:8080/api/print-jobs/ -H "Content-Type: application/json" -d '{...то же тело...}'
curl localhost:8080/api/print-jobs/<id>/
curl -o big.pdf localhost:8080/api/print-jobs/<id>/download/

curl localhost:8080/healthz
```

Ошибки: `400 {"errors": [...]}` (шаблон не прошёл проверку, ценник не помещается на лист), `404`, `413` (ценников больше лимита).

## Масштабирование

Цель: 300 салонов и тысячи ценников в задании.

- **Очередь.** Большие задания идут через `POST /api/print-jobs/`: ответ 202 сразу, Celery рендерит в фоне, клиент опрашивает статус. Малые (до 200 ценников) делаются синхронно.
- **Воркеры.** Воркеры stateless, их число растёт горизонтально (`--scale worker=N`). Каждый держит один запущенный Chromium и переиспользует его. Пул Celery `threads`, не prefork: браузер живёт в отдельном потоке, а поток не переживает fork. `acks_late`: если воркер упал посреди рендера, задание вернётся в очередь.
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

Сборка HTML занимает около 0.1 с, всё остальное время уходит на Chromium. Для больших заданий сервис режет документ на части и рендерит их параллельно: **1000 ценников за 3.1 с**.

Нагрузка на очередь (`python e2e/load.py`, 10 заданий по 50 ценников, 5 параллельно, dev-сервер Django, не gunicorn): **500 ценников, 70 страниц за 10.6 с** (47 ценников/с), p50 4.7 с, p95 5.8 с, ошибок 0. Результат лежит в `e2e/load_result.json`.

Очередь в Docker Compose (gunicorn, 3 процесса; Celery на Redis, у каждого воркера 2 потока; PostgreSQL 16). `python e2e/load.py --base http://localhost:8080 --jobs 20 --tags 50 --concurrency 5`, шаблон full-installment, 1000 ценников и 140 страниц за прогон, Chromium прогрет, ошибок 0. Docker Desktop на Windows, 12 vCPU и 6 ГБ памяти у VM:

| Воркеров | Клиентов | Заданий | Время, с | Ценников/с | p50, с | p95, с |
|---|---|---|---|---|---|---|
| 1 | 5 | 20 x 50 | 17.3 | 57.9 | 3.9 | 5.2 |
| 3 | 5 | 20 x 50 | 16.1 | 62.2 | 3.8 | 5.1 |
| 1 | 15 | 30 x 50 | 38.0 | 39.5 | 16.4 | 20.4 |
| 3 | 15 | 30 x 50 | 23.2 | 64.5 | 10.0 | 13.5 |

Как читать:
- **5 клиентов.** Три воркера почти не дают прироста. В работе не больше 5 заданий: одному воркеру (2 потока) хватает очереди, а при трёх воркерах 5 параллельных Chromium мешают друг другу, и рендер задания растёт с 1.7 до 3.4 с.
- **15 клиентов.** Здесь воркеры решают: с тремя пропускная способность в 1.6 раза выше, p50 падает с 16 до 10 с. Один воркер при 15 клиентах обрабатывает меньше, чем при 5: задания стоят в очереди к двум потокам.

Потолок одной машины задаёт CPU под Chromium, поэтому дальше масштабируемся воркерами на других машинах.

Проверка на живом API (одно задание из 200 ценников через `/api/print-jobs/`, SQLite, без Redis): promo-bundle готов за 3.1 с (23 страницы), full-installment за 4.3 с (25 страниц), `download` отдаёт валидный PDF.

## Тесты

```
python manage.py test
```

Покрыто: раскладка (сколько на лист, перенос на следующую страницу, слишком большой ценник), валидация шаблонов, формат денег, `bind` по вложенным полям, API печати (PDF, число страниц через pypdf).

## Как работала команда агентов

Проект собран за один день пятью параллельными агентами Claude Code. У каждого свой git worktree, своя ветка и список файлов, который он не должен выходить за пределы:

| Агент | Ветка | Что делал |
|---|---|---|
| core | `agent/core` | сервисный слой: единицы, форматирование, раскладка, валидация, HTML-рендер, PDF через Chromium |
| api | `agent/api` | модели, DRF, очередь Celery, seed, Docker Compose, healthz |
| library | `agent/library` | пять шаблонов, 15 товаров, README, bench, тексты лендинга |
| editor | `agent/editor` | drag-and-drop редактор шаблонов |
| mobile | `agent/mobile` | мобильное PWA со сканером QR |

Что делало это возможным:

- `agents/CONTRACT.md` фиксирует формат шаблона, сигнатуры сервисов, таблицу API и владение файлами. Агенты не ломали друг друга, потому что договаривались по контракту, а не по коду друг друга.
- У каждого агента свой файл задания (`agents/<имя>.md`). Запрос к другому агенту оставлялся в `agents/NOTES.md`. Например, library попросил у core поддержку `stroke` у `rect`.
- Оркестратор по очереди сливал ветки в `main` (`agents/merge.ps1`: core, api, library, editor, mobile), гонял тесты и раздавал свежий `main` обратно агентам.
- Маленькие коммиты `feat:`/`fix:`/`docs:`, тесты своей части перед каждым коммитом.
- Баги находили сверкой отрендеренных PDF с образцами. Так нашлись наложение цены на телефон в promo-bundle и обрезанный QR в shelf-label. Сначала агент library проверял только синтаксис JSON, пока рендер был заглушкой.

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
- [x] Docker Compose: web + worker + postgres + redis, `e2e/smoke.py http://localhost:8080` 6/6, нагрузка через настоящий Celery (таблица выше)
- [x] Тесты
- [x] Бонус: превью без PDF, редактор шаблонов

## Что дальше

- Логин и роли для CRUD шаблонов, деплой с доменом.
- Мультитенантность: свои шаблоны и товары у каждого салона.
- Импорт товаров из CSV и 1С, массовый выбор по фильтру.
- Печать на рулонных принтерах и другие форматы бумаги.
