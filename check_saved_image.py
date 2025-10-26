#!/usr/bin/env python3
"""
Проверка данных в таблице saved_image
"""

import sqlite3

def check_saved_image_data():
    """Проверка данных в таблице saved_image"""
    try:
        conn = sqlite3.connect('instance/yolo_sentinel.db')
        cursor = conn.cursor()
        
        # Проверяем количество записей
        cursor.execute('SELECT COUNT(*) FROM saved_image')
        count = cursor.fetchone()[0]
        print(f'Всего записей в saved_image: {count}')
        
        if count > 0:
            # Проверяем данные
            cursor.execute('SELECT id, person_count, vehicle_count, total_objects FROM saved_image LIMIT 5')
            rows = cursor.fetchall()
            print('\nДанные в saved_image:')
            for row in rows:
                print(f'  ID={row[0]}, person_count={row[1]} (type: {type(row[1])}), vehicle_count={row[2]} (type: {type(row[2])}), total_objects={row[3]} (type: {type(row[3])})')
        else:
            print('Нет данных в таблице saved_image')
        
        conn.close()
        
    except Exception as e:
        print(f'Ошибка: {e}')

if __name__ == "__main__":
    check_saved_image_data()
