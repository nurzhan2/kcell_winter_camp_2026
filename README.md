# <название сервиса>

## Запуск
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
API: http://127.0.0.1:8000/api/  · админка: /admin/  · HTML: /

Тесты: `python manage.py test`

Docker: `docker compose up --build`

## Эндпоинты
| Метод | Путь | Что делает |
|---|---|---|

## Требования ТЗ
- [ ] ...

## Допущения
- ...

## Что бы добавил дальше
- ...
