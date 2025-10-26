#!/usr/bin/env python3
"""
Скрипт миграции базы данных для добавления новых полей в модель SavedImage
"""

import sqlite3
import os
from datetime import datetime

def migrate_database():
    """Миграция базы данных для добавления новых полей"""
    
    db_path = 'instance/yolo_sentinel.db'
    
    if not os.path.exists(db_path):
        print(f"[ERROR] База данных не найдена: {db_path}")
        return False
    
    try:
        # Создаем резервную копию
        backup_path = f"{db_path}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        import shutil
        shutil.copy2(db_path, backup_path)
        print(f"[INFO] Создана резервная копия: {backup_path}")
        
        # Подключаемся к базе данных
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Проверяем существование новых полей
        cursor.execute("PRAGMA table_info(saved_image)")
        columns = [column[1] for column in cursor.fetchall()]
        
        # Добавляем новые поля если их нет
        if 'vehicle_count' not in columns:
            cursor.execute("ALTER TABLE saved_image ADD COLUMN vehicle_count INTEGER DEFAULT 0")
            print("[INFO] Добавлено поле vehicle_count")
        
        if 'total_objects' not in columns:
            cursor.execute("ALTER TABLE saved_image ADD COLUMN total_objects INTEGER DEFAULT 0")
            print("[INFO] Добавлено поле total_objects")
        
        if 'object_types' not in columns:
            cursor.execute("ALTER TABLE saved_image ADD COLUMN object_types TEXT")
            print("[INFO] Добавлено поле object_types")
        
        # Обновляем существующие записи
        cursor.execute("UPDATE saved_image SET total_objects = person_count WHERE total_objects IS NULL OR total_objects = 0")
        cursor.execute("UPDATE saved_image SET vehicle_count = 0 WHERE vehicle_count IS NULL")
        
        # Сохраняем изменения
        conn.commit()
        conn.close()
        
        print("[SUCCESS] Миграция базы данных завершена успешно!")
        return True
        
    except Exception as e:
        print(f"[ERROR] Ошибка миграции: {e}")
        return False

if __name__ == "__main__":
    migrate_database()

