# APK из PWA через PWABuilder

Нужен публичный HTTPS-адрес (сертификат валидный, не самоподписанный). Подойдёт Railway, Render, Fly или VPS с Caddy.

## Проверка перед сборкой
1. Откройте `https://<домен>/m/` в Chrome на Android: должно предложить «Установить приложение».
2. DevTools -> Application: Manifest без ошибок, Service Worker `activated`, scope `/m/`.
   Если воркер не зарегистрировался, проверьте заголовок `Service-Worker-Allowed: /m/` на `/static/mobile/sw.js` (см. agents/NOTES.md).
3. Переключите приложение на реальный API: `https://<домен>/m/?mock=0` (один раз, значение запоминается).

## Сборка
1. Откройте https://www.pwabuilder.com, введите `https://<домен>/m/`, Start.
2. Дождитесь отчёта. Manifest и Service Worker должны быть зелёными. Иконки 192/512 уже есть.
3. Package for stores -> Android -> Generate Package.
4. Параметры: Package ID `kz.kcell.pricetags`, App name «Kcell Ценники», Start URL `/m/`, Display standalone, Theme `#8b5cf6`, Signing key: New (скачайте и сохраните keystore, без него обновления невозможны).
5. Скачайте архив. Внутри: `*.apk` (для установки напрямую), `*.aab` (для Google Play), `assetlinks.json` и `signing.keystore`.

## Установка
- APK: перекиньте файл на телефон, разрешите установку из неизвестных источников.
- Чтобы пропала адресная строка (Trusted Web Activity), положите `assetlinks.json` из архива по адресу `https://<домен>/.well-known/assetlinks.json`. Без него приложение откроется с полосой браузера, но работает.
- Google Play: загрузите `.aab` в Play Console.

## Заметки
- Камера и Web Share работают только по HTTPS.
- Для демо без деплоя достаточно «Установить приложение» в Chrome: тот же результат без APK.
