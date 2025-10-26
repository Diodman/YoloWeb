#!/usr/bin/env python3
"""
Скрипт для создания камеры с Google Drive видео
"""

import sqlite3
import os
from datetime import datetime

def create_google_drive_camera():
    """Создает камеру с Google Drive видео"""
    
    db_path = 'instance/yolo_sentinel.db'
    
    if not os.path.exists(db_path):
        print(f"[ERROR] База данных не найдена: {db_path}")
        print("[INFO] Запустите приложение сначала: python app.py")
        return False
    
    # Google Drive URL из запроса пользователя
    google_drive_url = "https://drive.google.com/file/d/1gKQKBgPx-tjiGYGCl_b_p9GwjwFf9R8x/view"
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Проверяем, есть ли уже камера с этим URL
        cursor.execute("SELECT id FROM camera WHERE stream_url = ?", (google_drive_url,))
        existing = cursor.fetchone()
        
        if existing:
            print(f"[INFO] Камера с Google Drive URL уже существует с ID: {existing[0]}")
            camera_id = existing[0]
        else:
            # Создаем камеру с Google Drive
            cursor.execute("""
                INSERT INTO camera (name, description, stream_url, status, added_date, user_id)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                'Google Drive Видео',
                'Видео из Google Drive для тестирования YOLO детекции',
                google_drive_url,
                'inactive',
                datetime.now(),
                1  # ID пользователя admin
            ))
            
            camera_id = cursor.lastrowid
            print(f"[OK] Создана камера с Google Drive с ID: {camera_id}")
        
        conn.commit()
        conn.close()
        
        print(f"[SUCCESS] Камера с Google Drive готова!")
        print(f"[INFO] ID камеры: {camera_id}")
        print(f"[INFO] URL: {google_drive_url}")
        print(f"[INFO] Откройте браузер: http://localhost:5000/cameras")
        print(f"[INFO] Найдите камеру 'Google Drive Видео' и запустите детекцию")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] Ошибка создания камеры с Google Drive: {e}")
        return False

if __name__ == "__main__":
    print("=== Создание камеры с Google Drive видео ===")
    success = create_google_drive_camera()
    
    if success:
        print("\n[SUCCESS] Камера с Google Drive создана!")
        print("[INFO] Теперь вы можете:")
        print("1. Открыть http://localhost:5000/cameras")
        print("2. Найти камеру 'Google Drive Видео'")
        print("3. Запустить серверную обработку")
        print("4. Проверить детекцию объектов")
        print("5. Скачать сохраненные изображения")
    else:
        print("\n[ERROR] Не удалось создать камеру с Google Drive!")

