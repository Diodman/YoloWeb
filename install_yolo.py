"""
Скрипт установки зависимостей для YOLO Vision Sentinel
"""

import subprocess
import sys
import os

def install_requirements():
    """Установка зависимостей из requirements.txt"""
    print("📦 Установка зависимостей...")
    
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ Зависимости установлены успешно!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Ошибка при установке зависимостей: {e}")
        return False

def check_yolo_model():
    """Проверка наличия YOLO модели"""
    model_path = "model/model.pt"
    
    if os.path.exists(model_path):
        print(f"✅ YOLO модель найдена: {model_path}")
        return True
    else:
        print(f"⚠️ YOLO модель не найдена: {model_path}")
        print("💡 При первом запуске будет загружена предобученная модель YOLOv8n")
        return False

def test_imports():
    """Тестирование импорта основных модулей"""
    print("🔍 Тестирование импортов...")
    
    try:
        import cv2
        print("✅ OpenCV импортирован")
    except ImportError:
        print("❌ Ошибка импорта OpenCV")
        return False
    
    try:
        import torch
        print(f"✅ PyTorch импортирован (версия: {torch.__version__})")
        print(f"🔧 CUDA доступен: {torch.cuda.is_available()}")
    except ImportError:
        print("❌ Ошибка импорта PyTorch")
        return False
    
    try:
        from ultralytics import YOLO
        print("✅ Ultralytics YOLO импортирован")
    except ImportError:
        print("❌ Ошибка импорта Ultralytics YOLO")
        return False
    
    try:
        import flask
        print("✅ Flask импортирован")
    except ImportError:
        print("❌ Ошибка импорта Flask")
        return False
    
    return True

def create_directories():
    """Создание необходимых директорий"""
    print("📁 Создание директорий...")
    
    directories = [
        "static/uploads",
        "instance",
        "model"
    ]
    
    for directory in directories:
        if not os.path.exists(directory):
            os.makedirs(directory)
            print(f"✅ Создана директория: {directory}")
        else:
            print(f"✅ Директория уже существует: {directory}")

def main():
    """Основная функция установки"""
    print("🚀 YOLO Vision Sentinel - Установка")
    print("=" * 50)
    
    # Создаем директории
    create_directories()
    
    # Устанавливаем зависимости
    if not install_requirements():
        print("❌ Установка прервана из-за ошибок")
        return False
    
    # Проверяем модель
    check_yolo_model()
    
    # Тестируем импорты
    if not test_imports():
        print("❌ Некоторые модули не удалось импортировать")
        print("💡 Попробуйте переустановить зависимости:")
        print("   pip install -r requirements.txt --force-reinstall")
        return False
    
    print("\n" + "=" * 50)
    print("✅ Установка завершена успешно!")
    print("\n📋 Следующие шаги:")
    print("1. Запустите приложение: python app.py")
    print("2. Откройте браузер: http://localhost:5000")
    print("3. Войдите как admin / admin123")
    print("4. Добавьте камеру и начните детекцию!")
    print("\n🔧 Для тестирования YOLO: python test_yolo.py")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

