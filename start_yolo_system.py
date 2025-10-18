"""
Скрипт быстрого запуска YOLO Vision Sentinel
Проверяет зависимости и запускает систему
"""

import sys
import os
import subprocess
import time

def check_python_version():
    """Проверка версии Python"""
    if sys.version_info < (3, 8):
        print("❌ Требуется Python 3.8 или выше")
        print(f"🔍 Текущая версия: {sys.version}")
        return False
    print(f"✅ Python версия: {sys.version.split()[0]}")
    return True

def check_dependencies():
    """Проверка основных зависимостей"""
    required_modules = [
        'flask', 'cv2', 'torch', 'ultralytics', 'numpy', 'PIL'
    ]
    
    missing_modules = []
    
    for module in required_modules:
        try:
            if module == 'cv2':
                import cv2
            elif module == 'torch':
                import torch
            elif module == 'ultralytics':
                from ultralytics import YOLO
            elif module == 'PIL':
                from PIL import Image
            else:
                __import__(module)
            print(f"✅ {module}")
        except ImportError:
            print(f"❌ {module}")
            missing_modules.append(module)
    
    if missing_modules:
        print(f"\n❌ Отсутствуют модули: {', '.join(missing_modules)}")
        print("💡 Установите зависимости: python install_yolo.py")
        return False
    
    return True

def check_model():
    """Проверка YOLO модели"""
    model_path = "model/model.pt"
    
    if os.path.exists(model_path):
        print(f"✅ YOLO модель найдена: {model_path}")
        return True
    else:
        print(f"⚠️ YOLO модель не найдена: {model_path}")
        print("💡 Будет использована предобученная модель YOLOv8n")
        return True

def check_database():
    """Проверка базы данных"""
    db_path = "instance/yolo_sentinel.db"
    
    if os.path.exists(db_path):
        print(f"✅ База данных найдена: {db_path}")
    else:
        print(f"ℹ️ База данных будет создана при первом запуске")
    
    return True

def start_application():
    """Запуск основного приложения"""
    print("\n🚀 Запуск YOLO Vision Sentinel...")
    print("=" * 50)
    
    try:
        # Импортируем и запускаем приложение
        from app import app, db
        
        with app.app_context():
            db.create_all()
            
            # Создаем администратора по умолчанию
            from app import User
            if not User.query.filter_by(username='admin').first():
                admin = User(username='admin', email='admin@example.com')
                admin.set_password('admin123')
                db.session.add(admin)
                db.session.commit()
                print("✅ Создан администратор: admin / admin123")
        
        print("🤖 YOLO детекция объектов: ВКЛЮЧЕНА")
        print("📱 Dashboard: http://localhost:5000")
        print("📹 Cameras: http://localhost:5000/cameras")
        print("🔍 Detections: http://localhost:5000/detections")
        print("🎯 Поддерживаемые объекты: люди, машины, животные и 80+ классов COCO")
        print("🛑 Нажмите Ctrl+C для остановки")
        print("=" * 50)
        
        # Запускаем приложение
        app.run(debug=True, host='0.0.0.0', port=5000)
        
    except KeyboardInterrupt:
        print("\n🛑 Остановка приложения...")
    except Exception as e:
        print(f"❌ Ошибка запуска: {e}")
        return False
    
    return True

def show_menu():
    """Показ меню опций"""
    print("\n📋 Доступные опции:")
    print("1. Запустить систему (рекомендуется)")
    print("2. Установить зависимости")
    print("3. Тестировать YOLO")
    print("4. Демонстрация")
    print("5. Выход")
    
    while True:
        try:
            choice = input("\n🎯 Выберите опцию (1-5): ").strip()
            if choice in ['1', '2', '3', '4', '5']:
                return choice
            else:
                print("❌ Неверный выбор. Введите число от 1 до 5.")
        except KeyboardInterrupt:
            print("\n👋 До свидания!")
            sys.exit(0)

def main():
    """Основная функция"""
    print("🎬 YOLO Vision Sentinel - Система видеонаблюдения с ИИ")
    print("=" * 60)
    print("🤖 Автоматическая детекция объектов в реальном времени")
    print("📹 Поддержка веб-камер и IP-камер")
    print("🎯 Распознавание: люди, машины, животные и многое другое")
    print("=" * 60)
    
    # Проверяем Python
    if not check_python_version():
        sys.exit(1)
    
    # Проверяем зависимости
    print("\n🔍 Проверка зависимостей...")
    if not check_dependencies():
        print("\n💡 Для установки зависимостей запустите: python install_yolo.py")
        sys.exit(1)
    
    # Проверяем модель
    print("\n🤖 Проверка YOLO модели...")
    check_model()
    
    # Проверяем базу данных
    print("\n💾 Проверка базы данных...")
    check_database()
    
    print("\n✅ Все проверки пройдены успешно!")
    
    # Показываем меню
    while True:
        choice = show_menu()
        
        if choice == '1':
            # Запускаем систему
            start_application()
            break
        elif choice == '2':
            # Устанавливаем зависимости
            print("\n📦 Установка зависимостей...")
            try:
                subprocess.run([sys.executable, "install_yolo.py"], check=True)
            except subprocess.CalledProcessError:
                print("❌ Ошибка при установке зависимостей")
        elif choice == '3':
            # Тестируем YOLO
            print("\n🔍 Тестирование YOLO...")
            try:
                subprocess.run([sys.executable, "test_yolo.py"], check=True)
            except subprocess.CalledProcessError:
                print("❌ Ошибка при тестировании YOLO")
        elif choice == '4':
            # Демонстрация
            print("\n🎬 Запуск демонстрации...")
            try:
                subprocess.run([sys.executable, "demo.py"], check=True)
            except subprocess.CalledProcessError:
                print("❌ Ошибка при запуске демонстрации")
        elif choice == '5':
            print("\n👋 До свидания!")
            break

if __name__ == "__main__":
    main()

