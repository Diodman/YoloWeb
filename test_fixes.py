#!/usr/bin/env python3
"""
Тест исправлений YouTube детекции
"""

import sqlite3
import time
from youtube_stream_detector import youtube_stream_detector

def test_youtube_detection_fixes():
    """Тест исправлений YouTube детекции"""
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
        
        # Останавливаем существующую детекцию если есть
        youtube_stream_detector.stop_youtube_detection(camera_id)
        time.sleep(2)
        
        # Запускаем детекцию БЕЗ БД для избежания проблем с контекстом
        success = youtube_stream_detector.start_youtube_detection(
            camera_id=camera_id,
            youtube_url=stream_url,
            user_id=1,
            db=None,  # Не сохраняем в БД для простоты
            Detection=None
        )
        
        if success:
            print("✅ YouTube детекция запущена успешно")
            
            # Ждем и проверяем статус
            for i in range(5):  # 5 проверок по 10 секунд
                time.sleep(10)
                
                # Проверяем активные стримы
                active_streams = youtube_stream_detector.get_all_active_streams()
                if camera_id in active_streams:
                    status = active_streams[camera_id]
                    print(f"Статус: {status['status']}, детекций: {status.get('detection_count', 0)}")
                    
                    if status.get('detection_count', 0) > 0:
                        print("✅ Детекция работает без ошибок!")
                        break
                else:
                    print("❌ Стрим не активен")
        else:
            print("❌ Ошибка запуска детекции")
        
        conn.close()
        
    except Exception as e:
        print(f"Ошибка: {e}")

if __name__ == "__main__":
    test_youtube_detection_fixes()
