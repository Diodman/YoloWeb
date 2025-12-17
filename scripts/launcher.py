#!/usr/bin/env python3
"""
Главный launcher для запуска двух отдельных приложений:
1. Flask приложение (веб-сервер)
2. Приложение фоновой детекции
"""
import os
import sys
import time
import signal
import subprocess
import multiprocessing
import threading

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Глобальные переменные для процессов
flask_process = None
detection_process = None

def signal_handler(sig, frame):
    """Обработчик сигналов для корректного завершения обоих приложений"""
    print("\n[LAUNCHER] Получен сигнал завершения, останавливаем все приложения...")
    
    if detection_process and detection_process.poll() is None:
        print("[LAUNCHER] Остановка приложения фоновой детекции...")
        detection_process.terminate()
        try:
            detection_process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            detection_process.kill()
    
    if flask_process and flask_process.poll() is None:
        print("[LAUNCHER] Остановка Flask приложения...")
        flask_process.terminate()
        try:
            flask_process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            flask_process.kill()
    
    print("[LAUNCHER] Все приложения остановлены")
    sys.exit(0)

def log_reader(process, prefix):
    """Читает логи из процесса и выводит их с префиксом"""
    try:
        for line in iter(process.stdout.readline, ''):
            if line:
                # Декодируем строку, если она еще не декодирована, с обработкой ошибок
                if isinstance(line, bytes):
                    line = line.decode('utf-8', errors='replace')
                print(f"[{prefix}] {line.rstrip()}")
                sys.stdout.flush()
    except Exception as e:
        print(f"[LAUNCHER] Ошибка чтения логов {prefix}: {e}")

def run_flask_app():
    """Запуск Flask приложения"""
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    flask_script = os.path.join(project_root, 'scripts', 'run.py')
    
    # Запускаем Flask приложение
    process = subprocess.Popen(
        [sys.executable, flask_script],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
        errors='replace',
        bufsize=1
    )
    
    # Запускаем поток для чтения логов
    log_thread = threading.Thread(target=log_reader, args=(process, 'FLASK'), daemon=True)
    log_thread.start()
    
    return process

def run_detection_app():
    """Запуск приложения фоновой детекции"""
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    detection_script = os.path.join(project_root, 'scripts', 'background_detection_app.py')
    
    # Запускаем приложение фоновой детекции
    process = subprocess.Popen(
        [sys.executable, detection_script],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
        errors='replace',
        bufsize=1
    )
    
    # Запускаем поток для чтения логов
    log_thread = threading.Thread(target=log_reader, args=(process, 'DETECTION'), daemon=True)
    log_thread.start()
    
    return process

def main():
    """Главная функция launcher"""
    global flask_process, detection_process
    
    # Регистрируем обработчики сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    print("=" * 60)
    print("YOLO Vision Sentinel - Application Launcher")
    print("=" * 60)
    print("[LAUNCHER] Запуск двух отдельных приложений:")
    print("[LAUNCHER] 1. Flask приложение (веб-сервер)")
    print("[LAUNCHER] 2. Приложение фоновой детекции")
    print("=" * 60)
    
    try:
        # Запускаем приложение фоновой детекции
        print("[LAUNCHER] Запуск приложения фоновой детекции...")
        detection_process = run_detection_app()
        time.sleep(2)  # Даем время на инициализацию
        
        # Запускаем Flask приложение
        print("[LAUNCHER] Запуск Flask приложения...")
        flask_process = run_flask_app()
        
        print("[LAUNCHER] ✅ Оба приложения запущены")
        print("[LAUNCHER] Нажмите Ctrl+C для остановки")
        print("=" * 60)
        
        # Мониторим процессы
        while True:
            time.sleep(1)
            
            # Проверяем статус приложения детекции
            if detection_process.poll() is not None:
                print("[LAUNCHER] ⚠️ Приложение фоновой детекции завершилось!")
                print(f"[LAUNCHER] Код выхода: {detection_process.returncode}")
                break
            
            # Проверяем статус Flask приложения
            if flask_process.poll() is not None:
                print("[LAUNCHER] ⚠️ Flask приложение завершилось!")
                print(f"[LAUNCHER] Код выхода: {flask_process.returncode}")
                break
        
    except KeyboardInterrupt:
        print("\n[LAUNCHER] Получен сигнал прерывания")
    except Exception as e:
        print(f"\n[LAUNCHER] Ошибка: {e}")
        import traceback
        traceback.print_exc()
    finally:
        signal_handler(None, None)

if __name__ == '__main__':
    # Используем spawn для совместимости с Windows
    if sys.platform == 'win32':
        multiprocessing.set_start_method('spawn', force=True)
    
    main()

