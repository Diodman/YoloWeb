#!/usr/bin/env python3
"""
Отдельное приложение для фоновой детекции
Работает независимо от Flask приложения
"""
import os
import sys
import time
import signal
import sqlite3

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, init_database
from app.config import Config

# Глобальная переменная для корректного завершения
running = True

def signal_handler(sig, frame):
    """Обработчик сигналов для корректного завершения"""
    global running
    print("\n[BACKGROUND-DETECTION] Получен сигнал завершения, останавливаем детекцию...")
    running = False

def main():
    """Основная функция приложения фоновой детекции"""
    global running
    
    # Регистрируем обработчики сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    print("=" * 60)
    print("YOLO Vision Sentinel - Background Detection Service")
    print("=" * 60)
    
    # Создаем Flask приложение только для доступа к БД
    app = create_app()
    
    # Инициализируем базу данных
    with app.app_context():
        init_database(app)
        
        # Создаем папку для сохраненных изображений
        os.makedirs(Config.SAVED_IMAGES_DIR, exist_ok=True)
        
        print(f"[BACKGROUND-DETECTION] Папка для изображений: {Config.SAVED_IMAGES_DIR}")
        print(f"[BACKGROUND-DETECTION] YOLO модель: {Config.YOLO_MODEL_PATH}")
        print("=" * 60)
        
        # Импортируем модули детекции
        from scripts.auto_start_youtube_simple import auto_start_all_cameras_detection
        from app.detector.background_detector import background_detector
        from app.detector.youtube_stream_detector import youtube_stream_detector
        
        # Запускаем фоновую детекцию для всех активных камер
        try:
            print("[BACKGROUND-DETECTION] Запуск фоновой детекции для всех активных камер...")
            auto_start_all_cameras_detection(app)
            print("[BACKGROUND-DETECTION] ✅ Фоновая детекция запущена")
        except Exception as e:
            print(f"[BACKGROUND-DETECTION] WARNING: Не удалось запустить фоновую детекцию: {e}")
            import traceback
            traceback.print_exc()
        
        print("[BACKGROUND-DETECTION] Сервис фоновой детекции запущен")
        print("[BACKGROUND-DETECTION] Нажмите Ctrl+C для остановки")
        print("=" * 60)
        
        # Основной цикл - проверяем статус и перезапускаем камеры при необходимости
        check_interval = 60  # Проверяем каждые 60 секунд
        last_check = time.time()
        
        while running:
            try:
                current_time = time.time()
                
                # Периодически проверяем активные камеры и перезапускаем при необходимости
                if current_time - last_check >= check_interval:
                    last_check = current_time
                    
                    # Получаем все активные камеры из БД
                    from app.models import Camera
                    active_cameras = Camera.query.filter(
                        Camera.status == 'active'
                    ).all()
                    
                    # Проверяем, что все активные камеры имеют запущенную детекцию
                    youtube_streams = youtube_stream_detector.get_all_active_streams()
                    background_cameras = background_detector.get_all_active_cameras()
                    
                    active_camera_ids = {camera.id for camera in active_cameras}
                    detected_camera_ids = set(youtube_streams.keys()) | set(background_cameras.keys())
                    
                    # Запускаем детекцию для камер, которые активны, но не имеют детекции
                    missing_cameras = active_camera_ids - detected_camera_ids
                    if missing_cameras:
                        print(f"[BACKGROUND-DETECTION] Обнаружены камеры без детекции: {missing_cameras}")
                        for camera_id in missing_cameras:
                            camera = next((c for c in active_cameras if c.id == camera_id), None)
                            if camera:
                                print(f"[BACKGROUND-DETECTION] Перезапуск детекции для камеры {camera_id}")
                                try:
                                    is_youtube = camera.stream_url and ('youtube.com' in camera.stream_url or 'youtu.be' in camera.stream_url)
                                    
                                    if is_youtube:
                                        from app.models import db, Detection
                                        app_context = app.app_context()
                                        youtube_stream_detector.start_youtube_detection(
                                            camera_id=camera.id,
                                            youtube_url=camera.stream_url,
                                            user_id=camera.user_id,
                                            db=db,
                                            Detection=Detection,
                                            app_context=app_context
                                        )
                                    else:
                                        from app.models import db, Detection, Camera as CameraModel
                                        app_context = app.app_context()
                                        background_detector.start_background_detection(
                                            camera_id=camera.id,
                                            camera_url=camera.stream_url or 0,
                                            user_id=camera.user_id,
                                            db=db,
                                            Detection=Detection,
                                            Camera=CameraModel,
                                            app_context=app_context
                                        )
                                except Exception as e:
                                    print(f"[BACKGROUND-DETECTION] Ошибка перезапуска камеры {camera_id}: {e}")
                
                # Небольшая задержка перед следующей проверкой
                time.sleep(5)
                
            except KeyboardInterrupt:
                running = False
                break
            except Exception as e:
                print(f"[BACKGROUND-DETECTION] Ошибка в основном цикле: {e}")
                import traceback
                traceback.print_exc()
                time.sleep(10)
        
        # Останавливаем все детекции при завершении
        print("\n[BACKGROUND-DETECTION] Остановка всех детекций...")
        try:
            youtube_stream_detector.stop_all_detections()
            background_detector.stop_all_detections()
            print("[BACKGROUND-DETECTION] ✅ Все детекции остановлены")
        except Exception as e:
            print(f"[BACKGROUND-DETECTION] Ошибка при остановке: {e}")
        
        print("[BACKGROUND-DETECTION] Сервис остановлен")

if __name__ == '__main__':
    main()

