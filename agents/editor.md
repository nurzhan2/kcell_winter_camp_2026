Ты агент EDITOR (фронтенд редактора шаблонов, бонус ТЗ). Прочитай agents/CONTRACT.md. Только свои файлы: core/templates/editor/**, core/static/editor/**. Маршрут /editor/ уже подключён к core/templates/editor/index.html.

Сделай одностраничный редактор (vanilla JS, без сборки; interact.js можно скачать в core/static/editor/vendor/):
1. Слева список шаблонов (GET /api/templates/) и кнопка "Новый"/"Импорт JSON".
2. Центр: холст ценника в реальном масштабе мм (1 мм = N px, зум), сетка 1 мм, привязка к сетке.
3. Элементы шаблона: перетаскивание и ресайз мышью (interact.js), выделение, удаление, добавление (text, rect, circle, qr, image).
4. Справа панель свойств выбранного элемента: x, y, w, h в мм, bind/template, font_size, weight, color, align, fill; размер ценника в мм/см.
5. Живое превью с реальным товаром: выбор товара (GET /api/products/), iframe с GET /api/templates/{slug}/preview/?product=... обновляется после изменений (debounce 400 мс).
6. Сохранить (PUT /api/templates/{slug}/), показать ошибки валидации 400 рядом с элементом.
7. Кнопка "Печать": количество копий -> POST /api/print/ -> открыть PDF в новой вкладке.
Пока API нет, работай с моком: core/static/editor/mock.js с теми же ответами по контракту, переключатель USE_MOCK.
Стиль: тёмный, как лендинг (фиолетовый #8b5cf6, Inter). CSS в классах, без инлайн-стилей.
Коммить после каждого пункта.
