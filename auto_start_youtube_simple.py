#!/usr/bin/env python3
"""
Автоматический запуск YouTube детекции при старте приложения
"""

import sqlite3
import threading
import time
from app.detector.youtube_stream_detector import youtube_stream_detector

def auto_start_youtube_detection(app=None):
    """Автоматический запуск YouTube детекции в фоновом режиме"""
    def start_detection():
        try:
            # Используем контекст приложения Flask для доступа к БД
            if app:
                # Создаем контекст приложения для использования в потоке
                app_context = app.app_context()
                
                # Используем контекст внутри потока
                with app_context:
                    from app.models import db, Camera, Detection
                    
                    # Получаем все YouTube камеры через SQLAlchemy
                    youtube_cameras = Camera.query.filter(
                        Camera.stream_url.like('%youtube%') | Camera.stream_url.like('%youtu.be%')
                    ).all()
                    
                    print(f"[AUTO-START] Найдено {len(youtube_cameras)} YouTube камер")
                    
                    # Создаем новый контекст для каждого детектора (он будет использоваться в своем потоке)
                    for camera in youtube_cameras:
                        print(f"[AUTO-START] Запускаем детекцию для камеры {camera.id}: {camera.name}")
                        
                        try:
                            # Создаем отдельный контекст для детектора (он будет использоваться в потоке детектора)
                            detector_app_context = app.app_context()
                            
                            # Запускаем детекцию С БД для сохранения детекций
                            success = youtube_stream_detector.start_youtube_detection(
                                camera_id=camera.id,
                                youtube_url=camera.stream_url,
                                user_id=camera.user_id,
                                db=db,
                                Detection=Detection,
                                app_context=detector_app_context
                            )
                            
                            if success:
                                print(f"[AUTO-START] ✅ Детекция для камеры {camera.id} запущена с сохранением в БД")
                            else:
                                print(f"[AUTO-START] ❌ Ошибка запуска детекции для камеры {camera.id}")
                                
                        except Exception as e:
                            print(f"[AUTO-START] ❌ Ошибка при запуске детекции для камеры {camera.id}: {e}")
                            import traceback
                            traceback.print_exc()
            else:
                # Fallback: используем прямое подключение к SQLite (без сохранения в БД)
                conn = sqlite3.connect('instance/yolo_sentinel.db')
                cursor = conn.cursor()
                
                # Получаем все YouTube камеры
                cursor.execute("SELECT id, name, stream_url, user_id FROM camera WHERE stream_url LIKE '%youtube%' OR stream_url LIKE '%youtu.be%'")
                youtube_cameras = cursor.fetchall()
                
                print(f"[AUTO-START] Найдено {len(youtube_cameras)} YouTube камер (без сохранения в БД)")
                
                for camera_id, name, stream_url, user_id in youtube_cameras:
                    print(f"[AUTO-START] Запускаем детекцию для камеры {camera_id}: {name}")
                    
                    try:
                        success = youtube_stream_detector.start_youtube_detection(
                            camera_id=camera_id,
                            youtube_url=stream_url,
                            user_id=user_id or 1,
                            db=None,
                            Detection=None
                        )
                        
                        if success:
                            print(f"[AUTO-START] ✅ Детекция для камеры {camera_id} запущена (БЕЗ сохранения в БД)")
                        else:
                            print(f"[AUTO-START] ❌ Ошибка запуска детекции для камеры {camera_id}")
                            
                    except Exception as e:
                        print(f"[AUTO-START] ❌ Ошибка при запуске детекции для камеры {camera_id}: {e}")
                
                conn.close()
            
        except Exception as e:
            print(f"[AUTO-START] Ошибка: {e}")
            import traceback
            traceback.print_exc()
    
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
