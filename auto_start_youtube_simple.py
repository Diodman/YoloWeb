#!/usr/bin/env python3
"""
Автоматический запуск YouTube детекции при старте приложения
"""

import sqlite3
import threading
import time
from app.detector.youtube_stream_detector import youtube_stream_detector

def auto_start_youtube_detection():
    """Автоматический запуск YouTube детекции в фоновом режиме"""
    def start_detection():
        try:
            # Подключаемся к базе данных
            conn = sqlite3.connect('instance/yolo_sentinel.db')
            cursor = conn.cursor()
            
            # Получаем все YouTube камеры
            cursor.execute("SELECT id, name, stream_url FROM camera WHERE stream_url LIKE '%youtube%' OR stream_url LIKE '%youtu.be%'")
            youtube_cameras = cursor.fetchall()
            
            print(f"[AUTO-START] Найдено {len(youtube_cameras)} YouTube камер")
            
            for camera_id, name, stream_url in youtube_cameras:
                print(f"[AUTO-START] Запускаем детекцию для камеры {camera_id}: {name}")
                
                try:
                    # Запускаем детекцию БЕЗ БД для избежания проблем с контекстом
                    success = youtube_stream_detector.start_youtube_detection(
                        camera_id=camera_id,
                        youtube_url=stream_url,
                        user_id=1,  # Используем user_id=1 по умолчанию
                        db=None,  # Не сохраняем в БД для простоты
                        Detection=None
                    )
                    
                    if success:
                        print(f"[AUTO-START] ✅ Детекция для камеры {camera_id} запущена")
                    else:
                        print(f"[AUTO-START] ❌ Ошибка запуска детекции для камеры {camera_id}")
                        
                except Exception as e:
                    print(f"[AUTO-START] ❌ Ошибка при запуске детекции для камеры {camera_id}: {e}")
            
            conn.close()
            
        except Exception as e:
            print(f"[AUTO-START] Ошибка: {e}")
    
    # Запускаем в отдельном потоке
    thread = threading.Thread(target=start_detection, daemon=True)
    thread.start()
    print("[AUTO-START] YouTube детекция запущена в фоновом режиме")

if __name__ == "__main__":
    auto_start_youtube_detection()
    
    # Ждем и показываем статус
    time.sleep(5)
    active_streams = youtube_stream_detector.get_all_active_streams()
    print(f"\nАктивные YouTube стримы: {len(active_streams)}")
    
    for camera_id, status in active_streams.items():
        print(f"Камера {camera_id}: статус={status['status']}, детекций={status.get('detection_count', 0)}")
