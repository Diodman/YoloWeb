#!/usr/bin/env python3
"""
Главная точка входа для запуска приложения
"""

import os
import sys
from app import create_app, init_database
from app.config import Config

def main():
    """Основная функция запуска приложения"""
    print("=" * 60)
    print("YOLO Vision Sentinel")
    print("=" * 60)
    
    # Создаем приложение
    app = create_app()
    
    # Инициализируем базу данных
    init_database(app)
    
    # Создаем папку для сохраненных изображений
    os.makedirs(Config.SAVED_IMAGES_DIR, exist_ok=True)
    
    print(f"Папка для изображений: {Config.SAVED_IMAGES_DIR}")
    print(f"YOLO модель: {Config.YOLO_MODEL_PATH}")
    print(f"Порог уверенности: {Config.YOLO_CONFIDENCE_THRESHOLD}")
    print(f"Порог подозрительности: {Config.SUSPICIOUS_THRESHOLD}")
    print(f"Интервал сохранения: {Config.SAVE_INTERVAL} сек")
    print(f"Максимум изображений: {Config.MAX_SAVED_IMAGES}")
    print("=" * 60)
    
    # Автоматический запуск YouTube детекции
    try:
        from auto_start_youtube_simple import auto_start_youtube_detection
        auto_start_youtube_detection()
        print("[OK] YouTube детекция автоматически запущена")
    except Exception as e:
        print(f"[WARNING] Не удалось запустить YouTube детекцию: {e}")
    
    print("[START] Starting YOLO Vision Sentinel...")
    print("[INFO] YOLO object detection: ENABLED")
    print("[INFO] Dashboard: http://localhost:5000")
    print("[INFO] Cameras: http://localhost:5000/cameras")
    print("[INFO] Detections: http://localhost:5000/detections")
    print("[INFO] Supported objects: people, cars, animals and 80+ COCO classes")
    print("[INFO] Press Ctrl+C to stop")
    print("=" * 60)
    
    try:
        app.run(
            host=Config.HOST,
            port=Config.PORT,
            debug=Config.DEBUG,
            threaded=True
        )
    except KeyboardInterrupt:
        print("\nСервер остановлен пользователем")
    except Exception as e:
        print(f"\nОшибка запуска сервера: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()

