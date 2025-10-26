#!/usr/bin/env python3
"""
Проверка сохраненных детекций в базе данных
"""

import sqlite3

def check_detections():
    """Проверка детекций в базе данных"""
    try:
        conn = sqlite3.connect('instance/yolo_sentinel.db')
        cursor = conn.cursor()
        
        # Проверяем детекции
        cursor.execute('SELECT COUNT(*) FROM detection')
        detection_count = cursor.fetchone()[0]
        print(f'Детекций в БД: {detection_count}')
        
        # Проверяем сохраненные изображения
        cursor.execute('SELECT COUNT(*) FROM saved_image')
        saved_image_count = cursor.fetchone()[0]
        print(f'Сохраненных изображений: {saved_image_count}')
        
        # Показываем последние детекции
        if detection_count > 0:
            cursor.execute('SELECT id, object_type, confidence, timestamp, camera_id FROM detection ORDER BY timestamp DESC LIMIT 5')
            recent_detections = cursor.fetchall()
            print(f'\nПоследние {len(recent_detections)} детекций:')
            for detection in recent_detections:
                print(f'  ID={detection[0]}, объект={detection[1]}, уверенность={detection[2]:.2f}, время={detection[3]}, камера={detection[4]}')
        
        conn.close()
        
    except Exception as e:
        print(f'Ошибка: {e}')

if __name__ == "__main__":
    check_detections()
