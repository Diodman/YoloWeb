#!/usr/bin/env python3
"""
Автоматический запуск фоновой детекции для всех активных камер при старте приложения
"""

import os
import sys
import sqlite3
import threading
import time

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.detector.youtube_stream_detector import youtube_stream_detector
from app.detector.background_detector import background_detector

def auto_start_all_cameras_detection(app=None):
    """Автоматический запуск фоновой детекции для всех активных камер"""
    def start_detection():
        try:
            # Используем контекст приложения Flask для доступа к БД
            if app:
                # Создаем контекст приложения для использования в потоке
                app_context = app.app_context()
                
                # Используем контекст внутри потока
                with app_context:
                    from app.models import db, Camera, Detection
                    
                    # Получаем все активные камеры через SQLAlchemy
                    active_cameras = Camera.query.filter(
                        Camera.status == 'active'
                    ).all()
                    
                    print(f"[AUTO-START] Найдено {len(active_cameras)} активных камер для автозапуска")
                    
                    youtube_count = 0
                    regular_count = 0
                    
                    # Создаем новый контекст для каждого детектора (он будет использоваться в своем потоке)
                    for camera in active_cameras:
                        print(f"[AUTO-START] Запускаем детекцию для камеры {camera.id}: {camera.name} (URL: {camera.stream_url})")
                        
                        try:
                            # Создаем отдельный контекст для детектора (он будет использоваться в потоке детектора)
                            detector_app_context = app.app_context()
                            
                            # Определяем тип камеры
                            is_youtube = camera.stream_url and ('youtube.com' in camera.stream_url or 'youtu.be' in camera.stream_url)
                            
                            if is_youtube:
                                # Для YouTube используем youtube_stream_detector
                                success = youtube_stream_detector.start_youtube_detection(
                                    camera_id=camera.id,
                                    youtube_url=camera.stream_url,
                                    user_id=camera.user_id,
                                    db=db,
                                    Detection=Detection,
                                    app_context=detector_app_context
                                )
                                if success:
                                    youtube_count += 1
                                    print(f"[AUTO-START] ✅ YouTube детекция для камеры {camera.id} запущена")
                                else:
                                    print(f"[AUTO-START] ❌ Ошибка запуска YouTube детекции для камеры {camera.id}")
                            else:
                                # Для обычных камер используем background_detector
                                success = background_detector.start_background_detection(
                                    camera_id=camera.id,
                                    camera_url=camera.stream_url or 0,
                                    user_id=camera.user_id,
                                    db=db,
                                    Detection=Detection,
                                    Camera=Camera,
                                    app_context=detector_app_context
                                )
                                if success:
                                    regular_count += 1
                                    print(f"[AUTO-START] ✅ Фоновая детекция для камеры {camera.id} запущена")
                                else:
                                    print(f"[AUTO-START] ❌ Ошибка запуска фоновой детекции для камеры {camera.id}")
                                
                        except Exception as e:
                            print(f"[AUTO-START] ❌ Ошибка при запуске детекции для камеры {camera.id}: {e}")
                            import traceback
                            traceback.print_exc()
                    
                    print(f"[AUTO-START] Итого запущено: {youtube_count} YouTube камер, {regular_count} обычных камер")
            else:
                # Fallback: используем прямое подключение к SQLite (без сохранения в БД)
                project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                db_path = os.path.join(project_root, 'instance', 'yolo_sentinel.db')
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # Получаем все активные камеры
                cursor.execute("SELECT id, name, stream_url, user_id FROM camera WHERE status = 'active'")
                active_cameras = cursor.fetchall()
                
                print(f"[AUTO-START] Найдено {len(active_cameras)} активных камер (без сохранения в БД)")
                
                youtube_count = 0
                regular_count = 0
                
                for camera_id, name, stream_url, user_id in active_cameras:
                    print(f"[AUTO-START] Запускаем детекцию для камеры {camera_id}: {name}")
                    
                    try:
                        # Определяем тип камеры
                        is_youtube = stream_url and ('youtube.com' in stream_url or 'youtu.be' in stream_url)
                        
                        if is_youtube:
                            success = youtube_stream_detector.start_youtube_detection(
                                camera_id=camera_id,
                                youtube_url=stream_url,
                                user_id=user_id or 1,
                                db=None,
                                Detection=None
                            )
                            if success:
                                youtube_count += 1
                                print(f"[AUTO-START] ✅ YouTube детекция для камеры {camera_id} запущена (БЕЗ сохранения в БД)")
                            else:
                                print(f"[AUTO-START] ❌ Ошибка запуска YouTube детекции для камеры {camera_id}")
                        else:
                            # Для обычных камер нужен app_context, поэтому пропускаем в fallback режиме
                            print(f"[AUTO-START] ⚠️ Пропускаем камеру {camera_id} (требуется Flask app context для обычных камер)")
                            
                    except Exception as e:
                        print(f"[AUTO-START] ❌ Ошибка при запуске детекции для камеры {camera_id}: {e}")
                
                print(f"[AUTO-START] Итого запущено: {youtube_count} YouTube камер (fallback режим)")
                conn.close()
            
        except Exception as e:
            print(f"[AUTO-START] Ошибка: {e}")
            import traceback
            traceback.print_exc()
    
    # Запускаем в отдельном потоке
    thread = threading.Thread(target=start_detection, daemon=True)
    thread.start()
    print("[AUTO-START] Фоновая детекция для всех активных камер запущена")

# Оставляем старую функцию для обратной совместимости
def auto_start_youtube_detection(app=None):
    """Автоматический запуск YouTube детекции в фоновом режиме (устаревшая функция, используйте auto_start_all_cameras_detection)"""
    print("[AUTO-START] ВНИМАНИЕ: auto_start_youtube_detection устарела, используйте auto_start_all_cameras_detection")
    auto_start_all_cameras_detection(app)

if __name__ == "__main__":
    auto_start_all_cameras_detection()
    
    # Ждем и показываем статус
    time.sleep(5)
    youtube_streams = youtube_stream_detector.get_all_active_streams()
    background_cameras = background_detector.get_all_active_cameras()
    
    print(f"\nАктивные YouTube стримы: {len(youtube_streams)}")
    for camera_id, status in youtube_streams.items():
        print(f"  Камера {camera_id}: статус={status['status']}, детекций={status.get('detection_count', 0)}")
    
    print(f"\nАктивные фоновые камеры: {len(background_cameras)}")
    for camera_id, status in background_cameras.items():
        print(f"  Камера {camera_id}: статус={status['status']}, детекций={status.get('detection_count', 0)}")











