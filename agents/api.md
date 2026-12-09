Ты агент API. Прочитай agents/CONTRACT.md и CASE_PLAN.md. Работаешь только в своих файлах (раздел 5).

Задача: Django/DRF слой по контракту, раздел 3. Сервисы core/services/ пишет агент CORE: импортируй функции по контракту, в тестах мокай их (unittest.mock.patch), не реализуй сам.
1. Удали демо-модели Subscriber/Ticket, их views/serializers/admin/тесты и /dashboard/. Оставь маршруты /, /editor/, /m/, /api/docs/.
2. Модели: Product (id slug PK, data JSONField + поля name, currency, qr_data для поиска), Template (slug, name, version, data JSONField, updated_at), PrintJob (uuid, template, template_version, request JSON, status, pages, tags, duration_ms, file, created_at).
3. Команда manage.py seed: products из samples/products.json, шаблоны из templates_library/*.json (если папки нет, пропусти).
4. ViewSets и эндпоинты из таблицы контракта, валидация шаблона через validate_template -> 400 {"errors": [...]}, version += 1 при изменении, лимит ценников 413.
5. Celery: config/celery.py, core/tasks.py render_print_job. Настройка CELERY_TASK_ALWAYS_EAGER из env (по умолчанию True локально). PDF сохраняй в MEDIA_ROOT/jobs/.
6. /healthz. Логи с duration_ms.
7. Dockerfile (python:3.12-slim + playwright install --with-deps chromium) и docker-compose.yml: web (gunicorn), worker (celery), db (postgres:16), redis. DATABASE через env.
8. drf-spectacular: описания и примеры для /api/print/ и шаблонов.
9. core/tests.py: API тесты (CRUD шаблонов, 400 на кривой шаблон, print с моком html_to_pdf возвращает application/pdf, print-jobs eager -> done, lookup по qr).

Коммить после каждого пункта. Запуск: ../kcell-case/.venv/Scripts/python manage.py test core.tests
