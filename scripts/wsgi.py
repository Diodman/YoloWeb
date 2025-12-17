#!/usr/bin/env python3
"""
WSGI entry point for Gunicorn
Flask приложение - только веб-сервер
Фоновая детекция запускается отдельным приложением
"""
import os
import sys

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, init_database

# Создаем приложение
app = create_app()

# Инициализируем базу данных
with app.app_context():
    init_database(app)
    
    # Создаем папку для сохраненных изображений
    from app.config import Config
    os.makedirs(Config.SAVED_IMAGES_DIR, exist_ok=True)
    
    print("[WSGI] Flask приложение инициализировано")
    print("[WSGI] Фоновая детекция запускается отдельным приложением")

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000)






