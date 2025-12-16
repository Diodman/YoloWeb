import os
import sys
import subprocess
import shutil

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, init_database
from app.config import Config

def main():
    """Основная функция запуска приложения"""
    print("=" * 60)
    print("YOLO Vision Sentinel")
    print("=" * 60)
    
    app = create_app()
    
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
    
    # Автоматический запуск фоновой детекции для всех активных камер
    try:
        from scripts.auto_start_youtube_simple import auto_start_all_cameras_detection
        auto_start_all_cameras_detection(app)  # Передаем app для доступа к БД
        print("[OK] Фоновая детекция для всех активных камер автоматически запущена")
    except Exception as e:
        print(f"[WARNING] Не удалось запустить фоновую детекцию: {e}")
        import traceback
        traceback.print_exc()
    
    print("[START] Starting YOLO Vision Sentinel...")
    print("[INFO] YOLO object detection: ENABLED")
    print("[INFO] Dashboard: http://localhost:5000")
    print("[INFO] Cameras: http://localhost:5000/cameras")
    print("[INFO] Detections: http://localhost:5000/detections")
    print("[INFO] Supported objects: people, cars, animals and 80+ COCO classes")
    print("[INFO] Press Ctrl+C to stop")
    print("=" * 60)
    
    sampler_proc = None
    try:
        # Автозапуск Sampler для терминальной визуализации
        disable_sampler = os.getenv('DISABLE_SAMPLER', '0') == '1'
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sampler_cfg = os.path.join(project_root, 'sampler.yml')
        sampler_bin = shutil.which('sampler')
        if not disable_sampler and sampler_bin and os.path.exists(sampler_cfg):
            try:
                print(f"[INFO] Launching Sampler: {sampler_bin} -c {sampler_cfg}")
                # Запускаем в отдельном процессе, без ожидания
                sampler_proc = subprocess.Popen([
                    sampler_bin, '-c', sampler_cfg
                ])
            except Exception as e:
                print(f"[WARNING] Не удалось запустить Sampler: {e}")
        else:
            if disable_sampler:
                print("[INFO] Sampler автозапуск отключен (DISABLE_SAMPLER=1)")
            elif not sampler_bin:
                print("[INFO] Sampler не найден в PATH — пропускаю автозапуск")
            elif not os.path.exists(sampler_cfg):
                print("[INFO] sampler.yml не найден — пропускаю автозапуск Sampler")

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
    finally:
        if sampler_proc and sampler_proc.poll() is None:
            try:
                sampler_proc.terminate()
            except Exception:
                pass

if __name__ == '__main__':
    main()






