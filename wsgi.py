#!/usr/bin/env python3
"""
WSGI entry point for Gunicorn
"""
from app import create_app, init_database
import os

# Создаем приложение
app = create_app()

# Инициализируем базу данных
with app.app_context():
    init_database(app)
    
    # Создаем папку для сохраненных изображений
    from app.config import Config
    os.makedirs(Config.SAVED_IMAGES_DIR, exist_ok=True)

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000)












