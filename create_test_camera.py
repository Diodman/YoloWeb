#!/usr/bin/env python3
"""
Скрипт для создания тестовой камеры с локальной веб-камерой
"""

import sqlite3
import os
from datetime import datetime

def create_test_camera():
    """Создает тестовую камеру с локальной веб-камерой"""
    
    db_path = 'instance/yolo_sentinel.db'
    
    if not os.path.exists(db_path):
        print(f"[ERROR] База данных не найдена: {db_path}")
        print("[INFO] Запустите приложение сначала: python app.py")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Проверяем, есть ли уже тестовая камера
        cursor.execute("SELECT id FROM camera WHERE name = 'Тестовая веб-камера'")
        existing = cursor.fetchone()
        
        if existing:
            print(f"[INFO] Тестовая камера уже существует с ID: {existing[0]}")
            camera_id = existing[0]
        else:
            # Создаем тестовую камеру
            cursor.execute("""
                INSERT INTO camera (name, description, stream_url, status, added_date, user_id)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                'Тестовая веб-камера',
                'Локальная веб-камера для тестирования YOLO детекции',
                '0',  # Индекс веб-камеры
                'inactive',
                datetime.now(),
                1  # ID пользователя admin
            ))
            
            camera_id = cursor.lastrowid
            print(f"[OK] Создана тестовая камера с ID: {camera_id}")
        
        conn.commit()
        conn.close()
        
        print(f"[SUCCESS] Тестовая камера готова!")
        print(f"[INFO] ID камеры: {camera_id}")
        print(f"[INFO] URL потока: 0 (локальная веб-камера)")
        print(f"[INFO] Откройте браузер: http://localhost:5000/cameras")
        print(f"[INFO] Найдите камеру 'Тестовая веб-камера' и запустите детекцию")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] Ошибка создания тестовой камеры: {e}")
        return False

if __name__ == "__main__":
    print("=== Создание тестовой камеры ===")
    success = create_test_camera()
    
    if success:
        print("\n[SUCCESS] Тестовая камера создана!")
        print("[INFO] Теперь вы можете:")
        print("1. Открыть http://localhost:5000/cameras")
        print("2. Найти камеру 'Тестовая веб-камера'")
        print("3. Запустить серверную обработку")
        print("4. Проверить детекцию людей и объектов")
    else:
        print("\n[ERROR] Не удалось создать тестовую камеру!")

