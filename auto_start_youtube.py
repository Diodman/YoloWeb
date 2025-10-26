#!/usr/bin/env python3
"""
Автоматический запуск YouTube детекции для всех YouTube камер
"""

import sqlite3
from youtube_stream_detector import youtube_stream_detector
from models import db, Detection
from flask import Flask
from config import Config

def create_app():
    """Создание Flask приложения"""
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    return app

def auto_start_youtube_detection():
    """Автоматический запуск YouTube детекции"""
    app = create_app()
    
    with app.app_context():
        try:
            # Подключаемся к базе данных
            conn = sqlite3.connect('instance/yolo_sentinel.db')
            cursor = conn.cursor()
            
            # Получаем все YouTube камеры
            cursor.execute("SELECT id, name, stream_url FROM camera WHERE stream_url LIKE '%youtube%' OR stream_url LIKE '%youtu.be%'")
            youtube_cameras = cursor.fetchall()
            
            print(f"Найдено {len(youtube_cameras)} YouTube камер")
            
            for camera_id, name, stream_url in youtube_cameras:
                print(f"\nПроверяем камеру {camera_id}: {name}")
                print(f"URL: {stream_url}")
                
                # Проверяем, активна ли уже детекция
                active_streams = youtube_stream_detector.get_all_active_streams()
                if camera_id in active_streams:
                    print(f"✅ Детекция для камеры {camera_id} уже активна")
                    continue
                
                try:
                    # Запускаем детекцию
                    success = youtube_stream_detector.start_youtube_detection(
                        camera_id=camera_id,
                        youtube_url=stream_url,
                        user_id=1,  # Используем user_id=1 по умолчанию
                        db=db,
                        Detection=Detection
                    )
                    
                    if success:
                        print(f"✅ Детекция для камеры {camera_id} запущена успешно")
                    else:
                        print(f"❌ Ошибка запуска детекции для камеры {camera_id}")
                        
                except Exception as e:
                    print(f"❌ Ошибка при запуске детекции для камеры {camera_id}: {e}")
            
            # Проверяем активные стримы
            active_streams = youtube_stream_detector.get_all_active_streams()
            print(f"\nАктивные YouTube стримы: {len(active_streams)}")
            
            for camera_id, status in active_streams.items():
                print(f"Камера {camera_id}: статус={status['status']}, детекций={status.get('detection_count', 0)}")
            
            conn.close()
            
        except Exception as e:
            print(f"Ошибка: {e}")

if __name__ == "__main__":
    auto_start_youtube_detection()
