Ты агент MOBILE (PWA для Android). Прочитай agents/CONTRACT.md. Только свои файлы: core/templates/mobile/**, core/static/mobile/**. Маршрут /m/ уже подключён к core/templates/mobile/index.html.

Сценарий: сотрудник салона Kcell сканирует QR со старого ценника -> видит товар -> выбирает шаблон -> превью -> копии -> PDF -> "Поделиться" в Telegram/WhatsApp или печать.
1. Mobile-first UI (тёмный, фиолетовый #8b5cf6, крупные кнопки), нижняя навигация: Сканер / Товары / Задания.
2. Сканер: камера через BarcodeDetector API (Android Chrome), фолбэк html5-qrcode (скачать в core/static/mobile/vendor/). По qr -> GET /api/products/lookup/?qr=...
3. Товары: список с поиском, мультивыбор, количество копий у каждого.
4. Шаблон: карточки шаблонов с превью (iframe /api/templates/{slug}/preview/?product=...).
5. Генерация: POST /api/print-jobs/ -> прогресс (опрос GET /api/print-jobs/{id}/) -> кнопки "Открыть", "Поделиться" (Web Share API с файлом PDF), "Скачать".
6. PWA: core/static/mobile/manifest.webmanifest (name "Kcell Ценники", display standalone, theme #8b5cf6, иконки 192/512 PNG сгенерируй), service worker (кэш оболочки, офлайн-страница). Подключи в index.html. Service worker должен отдаваться со scope /m/ (положи регистрацию с {scope: '/m/'}; если нужен заголовок Service-Worker-Allowed, напиши в agents/NOTES.md для агента API).
7. agents/APK.md: инструкция как после деплоя на HTTPS получить APK через PWABuilder (pwabuilder.com -> Package for stores -> Android).
Пока API нет, мок в core/static/mobile/mock.js по контракту, переключатель USE_MOCK.
Коммить после каждого пункта.
