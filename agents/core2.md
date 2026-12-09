Ты агент CORE, раунд 2. Сначала git merge main. Прочитай agents/ROUND2.md (разделы A и B), agents/CONTRACT.md.
1) core/services/lint.py + тесты на каждое правило и apply_fixes. Коммит.
2) Новое Django-приложение smart/ (подключи одной строкой в INSTALLED_APPS и одним include в config/urls.py): POST /api/templates/lint/, POST /api/templates/autofix/. Тесты API. Коммит.
3) Прогони lint по 5 шаблонам из templates_library/: запиши оценки в agents/NOTES.md. Шаблоны НЕ правь (это library), только отчёт.
4) core/services/ai.py + POST /api/templates/generate/ + GET /api/ai/status, пакет anthropic в requirements.txt (одна строка). Актуальную модель и API сверь через Context7. Цикл самопроверки до 3 итераций. Тесты с моком. Коммит.
5) Если PRICETAGS_AI_KEY есть в окружении или в .env — один живой прогон с промптом "красный ценник распродажи 60x40 мм со старой зачёркнутой ценой, новой ценой и QR, текст на казахском и русском" и с фото samples (растеризуй qr (21).pdf в png), результат сохрани в templates_library/ai-*.json и запиши итерации в NOTES.
