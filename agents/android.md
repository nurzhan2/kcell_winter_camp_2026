Ты агент ANDROID. Прочитай agents/CONTRACT.md (API) и agents/DESIGN.md (дизайн, обязательно). Только свои файлы: android_app/**.

Задача: нативное Android-приложение на Flutter "Kcell Ценники" для сотрудника салона. Бэкенд уже работает (Django API по контракту).
Стек: Flutter 3.47 (C:\flutter), Material 3, go_router, flutter_bloc, dio, mobile_scanner (QR), share_plus, printing (системная печать Android + просмотр PDF), path_provider, shared_preferences. Без лишних пакетов.

Экраны:
1. Сканер (главный): камера mobile_scanner, рамка, фонарик. QR -> GET /api/products/lookup/?qr=... -> bottom sheet с товаром (название, цены, рассрочка) и кнопками "В печать" / "Сканировать ещё". Ручной ввод ссылки.
2. Товары: поиск, список (название, цена с тарифом, рассрочка), мультивыбор, копии -/+ у каждого, нижняя панель "Выбрано N · Печать".
3. Печать: выбор шаблона (горизонтальный список с превью: GET /api/templates/{slug}/preview/?product=... в WebView или PNG), размер листа A4, копии итого, кнопка "Сформировать PDF" -> POST /api/print-jobs/ -> живой прогресс (опрос GET /api/print-jobs/{id}/) -> экран результата: просмотр PDF (printing), "Печать" (системный диалог Android), "Поделиться" (share_plus), "Сохранить".
4. Задания: история (локально + GET /api/print-jobs/), статус, повторная печать.
5. Настройки: адрес сервера (по умолчанию http://10.0.2.2:8000 для эмулятора), проверка /healthz.

Архитектура: lib/app (router, theme), lib/data (api client, models), lib/features/<feature>/{bloc, view}. Тема строго по DESIGN.md (ColorScheme из бренда, без градиентов).
Android: applicationId kz.kcell.pricetags, имя "Kcell Ценники", иконка (адаптивная, из фиолетового и формы ценника), usesCleartextTraffic для dev, разрешение камеры.

Порядок: 1) flutter create android_app --org kz.kcell --platforms android, тема и роутер, коммит. 2) API-клиент + модели + товары, коммит. 3) Сканер, коммит. 4) Печать и задания, коммит. 5) Настройки, состояния загрузки/ошибок/пусто, коммит. 6) flutter analyze без ошибок, widget-тесты на 2-3 экрана, flutter build apk --release, путь к APK в agents/NOTES.md, коммит.
После каждого экрана: запусти на эмуляторе, сделай скриншот, сверь с DESIGN.md, поправь.
Python и сервер не трогай. Сервер для проверки: http://127.0.0.1:8000 на ПК (с эмулятора 10.0.2.2:8000).
