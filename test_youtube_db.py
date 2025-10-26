#!/usr/bin/env python3
"""
Тест сохранения детекций YouTube камер
"""

import sqlite3
import time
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

def test_youtube_detection_with_db():
    """Тест YouTube детекции с сохранением в БД"""
    app = create_app()
    
    with app.app_context():
        try:
            # Подключаемся к базе данных
            conn = sqlite3.connect('instance/yolo_sentinel.db')
            cursor = conn.cursor()
            
            # Получаем первую YouTube камеру
            cursor.execute("SELECT id, name, stream_url FROM camera WHERE stream_url LIKE '%youtube%' OR stream_url LIKE '%youtu.be%' LIMIT 1")
            youtube_camera = cursor.fetchone()
            
            if not youtube_camera:
                print("YouTube камеры не найдены!")
                return
            
            camera_id, name, stream_url = youtube_camera
            print(f"Тестируем камеру {camera_id}: {name}")
            print(f"URL: {stream_url}")
            
            # Останавливаем существующую детекцию если есть
            youtube_stream_detector.stop_youtube_detection(camera_id)
            time.sleep(2)
            
            # Запускаем детекцию с БД
            success = youtube_stream_detector.start_youtube_detection(
                camera_id=camera_id,
                youtube_url=stream_url,
                user_id=1,
                db=db,
                Detection=Detection
            )
            
            if success:
                print("✅ YouTube детекция запущена с сохранением в БД")
                
                # Ждем и проверяем детекции
                for i in range(10):  # 10 проверок по 10 секунд
                    time.sleep(10)
                    
                    # Проверяем активные стримы
                    active_streams = youtube_stream_detector.get_all_active_streams()
                    if camera_id in active_streams:
                        status = active_streams[camera_id]
                        print(f"Статус: {status['status']}, детекций: {status.get('detection_count', 0)}")
                        
                        # Проверяем БД
                        cursor.execute('SELECT COUNT(*) FROM detection WHERE camera_id = ?', (camera_id,))
                        db_detections = cursor.fetchone()[0]
                        print(f"Детекций в БД: {db_detections}")
                        
                        if db_detections > 0:
                            print("✅ Детекции сохраняются в БД!")
                            break
                    else:
                        print("❌ Стрим не активен")
            else:
                print("❌ Ошибка запуска детекции")
            
            conn.close()
            
        except Exception as e:
            print(f"Ошибка: {e}")

if __name__ == "__main__":
    test_youtube_detection_with_db()
