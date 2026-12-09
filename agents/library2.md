Ты агент LIBRARY, раунд 2. Сначала git merge main. Свои файлы + новые .github/**, pyproject.toml, docs/**. Коммит после каждого пункта.
1) GitHub Actions .github/workflows/ci.yml: Python 3.12, pip install -r requirements.txt, playwright install --with-deps chromium, ruff check, python manage.py test. Бейдж CI в начало README.
2) pyproject.toml с конфигом ruff (разумный набор правил), прогнать ruff check. Ошибки в чужих файлах НЕ правь — список в agents/NOTES.md.
3) Скриншоты: Playwright снимает /editor/, PDF-лист, /m/ (390x844) в docs/img/, раздел README "Как это выглядит". На лендинге в блоке демо замени нарисованный экран на реальный скриншот редактора (тексты и картинки, JS не трогать). Добавь в навигацию лендинга ссылку /stats.
4) README: раздел "Для жюри: проверить за 2 минуты" (ссылка https://web-production-a909e215.up.railway.app, вход демо, 3 клика); раздел про контроль качества ценника и ИИ-генерацию по ROUND2.md (заполнишь фактами, когда core сольёт).
