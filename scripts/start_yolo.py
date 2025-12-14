#!/usr/bin/env python3
"""
Запуск YOLO Vision Sentinel с автоматической YouTube детекцией
"""

import subprocess
import time
import sys
import os

# Получаем путь к корневой директории проекта
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
run_script = os.path.join(project_root, 'scripts', 'run.py')

def start_yolo_sentinel():
    """Запуск YOLO Vision Sentinel"""
    print("🚀 Запуск YOLO Vision Sentinel...")
    print("=" * 50)
    
    try:
        # Проверяем, что мы в правильной директории
        if not os.path.exists(run_script):
            print(f"❌ Файл {run_script} не найден. Убедитесь, что вы в правильной директории.")
            return
        
        # Запускаем приложение
        print("📱 Запуск веб-приложения...")
        print("🌐 Откройте браузер и перейдите по адресу: http://localhost:5000")
        print("📺 YouTube детекция будет автоматически запущена")
        print("=" * 50)
        
        # Запускаем Flask приложение
        subprocess.run([sys.executable, run_script])
        
    except KeyboardInterrupt:
        print("\n🛑 Остановка приложения...")
    except Exception as e:
        print(f"❌ Ошибка при запуске: {e}")

if __name__ == "__main__":
    start_yolo_sentinel()



