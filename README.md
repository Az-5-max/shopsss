# Backend для автоматизации закупок

Backend-сервис заказа товаров для розничных сетей на Django REST Framework.

## Стек
- Python 3.14
- Django 6.1
- Django REST Framework
- SimpleJWT (аутентификация)
- drf-spectacular (Swagger)
- SQLite (разработка)
- Celery + Redis (продвинутая часть, опционально)

## Установка и запуск

```bash
python -m venv .venv
source .venv/bin/activate        # Linux/MacOS
# или
.\.venv\Scripts\Activate.ps1     # Windows PowerShell

pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser
python manage.py import_products data/shop1.yaml data/shop2.yaml
python manage.py runserver