#!/usr/bin/env python3
"""
Тест страницы сохраненных изображений
"""

import requests
import json

def test_saved_images_page():
    """Тест страницы сохраненных изображений"""
    base_url = "http://localhost:5000"
    
    print("Тестирование страницы сохраненных изображений...")
    
    try:
        # Тестируем страницу сохраненных изображений
        response = requests.get(f"{base_url}/saved-images")
        if response.status_code == 200:
            print("OK: Страница сохраненных изображений доступна")
            
            # Проверяем, что в HTML нет ошибок
            if "TypeError" in response.text:
                print("ERROR: Найдена ошибка TypeError в HTML")
            else:
                print("OK: Ошибок TypeError в HTML не найдено")
        else:
            print(f"ERROR: Страница недоступна: {response.status_code}")
            return
        
        # Тестируем API сохраненных изображений
        response = requests.get(f"{base_url}/api/saved-images")
        if response.status_code == 200:
            data = response.json()
            print(f"OK: API сохраненных изображений доступен: {len(data.get('images', []))} изображений")
            
            # Проверяем данные
            for img in data.get('images', []):
                person_count = img.get('person_count')
                vehicle_count = img.get('vehicle_count')
                print(f"  Изображение {img['id']}: люди={person_count} (type: {type(person_count)}), транспорт={vehicle_count} (type: {type(vehicle_count)})")
        else:
            print(f"ERROR: API недоступен: {response.status_code}")
            
    except requests.exceptions.ConnectionError:
        print("ERROR: Не удается подключиться к серверу. Убедитесь, что приложение запущено.")
    except Exception as e:
        print(f"ERROR: Ошибка при тестировании: {e}")

if __name__ == "__main__":
    test_saved_images_page()
