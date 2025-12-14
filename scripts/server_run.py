#!/usr/bin/env python3
"""
Серверный запуск YOLO Vision Sentinel
Оптимизирован для продакшена с поддержкой серверной обработки видео
"""

import os
import sys

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, init_database
from app.config import Config

def main():
    """Основная функция запуска сервера"""
    print("=" * 60)
    print("🚀 YOLO Vision Sentinel - Server Mode")
    print("=" * 60)
    
    # Создаем приложение
    app = create_app()
    
    # Инициализируем базу данных
    init_database(app)
    
    # Создаем папку для сохраненных изображений
    os.makedirs(Config.SAVED_IMAGES_DIR, exist_ok=True)
    
    print(f"📁 Папка для изображений: {Config.SAVED_IMAGES_DIR}")
    print(f"🤖 YOLO модель: {Config.YOLO_MODEL_PATH}")
    print(f"🎯 Порог уверенности: {Config.YOLO_CONFIDENCE_THRESHOLD}")
    print(f"⚠️  Порог подозрительности: {Config.SUSPICIOUS_THRESHOLD}")
    print(f"⏰ Интервал сохранения: {Config.SAVE_INTERVAL} сек")
    print(f"💾 Максимум изображений: {Config.MAX_SAVED_IMAGES}")
    print("=" * 60)
    
    # Запускаем сервер
    print(f"🌐 Запуск сервера на {Config.HOST}:{Config.PORT}")
    print("📊 Панель управления: http://localhost:5000")
    print("📷 Камеры: http://localhost:5000/cameras")
    print("🖼️  Сохраненные фото: http://localhost:5000/saved-images")
    print("🚨 Предупреждения: http://localhost:5000/alerts")
    print("=" * 60)
    print("💡 Для остановки нажмите Ctrl+C")
    print("=" * 60)
    
    try:
        app.run(
            host=Config.HOST,
            port=Config.PORT,
            debug=Config.DEBUG,
            threaded=True
        )
    except KeyboardInterrupt:
        print("\n🛑 Сервер остановлен пользователем")
    except Exception as e:
        print(f"\n❌ Ошибка запуска сервера: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()



