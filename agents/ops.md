Ты агент OPS. Сначала git merge main. Прочитай agents/ROUND2.md (раздел C) и agents/CONTRACT.md. Только свои файлы: ops/**, core/templates/ops/**, плюс одна строка в INSTALLED_APPS и один include в config/urls.py.
1) Модель TemplateVersion + сигнал снапшота, миграция, эндпоинты versions / diff / restore, тесты. Коммит.
2) GET /metrics в формате Prometheus (без новых зависимостей), тесты. Коммит.
3) Страница /stats: KPI (ценников всего и за сегодня, заданий по статусам, p50/p95 рендера, длина очереди, устаревшие ценники — если эндпоинт /api/products/stale/ уже есть в main, иначе прочерк), график ценников по часам (SVG без библиотек), топ шаблонов. Стиль как лендинг. Коммит.
4) Ссылка на /stats в навигации лендинга — НЕ правь landing.html сам, напиши в agents/NOTES.md для library.
Проверяй на http://127.0.0.1:8000 (seed + несколько /api/print/).
