#!/usr/bin/env python3
"""
Тестирование веб-интерфейса с YouTube детекцией
"""

import requests
import time
import json

def test_web_interface():
    """Тестирование веб-интерфейса"""
    base_url = "http://localhost:5000"
    
    print("🔍 Тестирование веб-интерфейса...")
    
    try:
        # Тестируем главную страницу
        response = requests.get(f"{base_url}/")
        if response.status_code == 200:
            print("✅ Главная страница доступна")
        else:
            print(f"❌ Главная страница недоступна: {response.status_code}")
            return
        
        # Тестируем API статуса фоновых процессов
        response = requests.get(f"{base_url}/api/background/status")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ API статуса доступен: {data.get('active_cameras', 0)} активных камер")
            
            # Показываем детали YouTube стримов
            statuses = data.get('statuses', {})
            youtube_streams = {k: v for k, v in statuses.items() if v.get('type') == 'youtube'}
            
            if youtube_streams:
                print(f"📺 YouTube стримы: {len(youtube_streams)}")
                for camera_id, status in youtube_streams.items():
                    print(f"   Камера {camera_id}: статус={status['status']}, детекций={status.get('detection_count', 0)}")
            else:
                print("❌ YouTube стримы не найдены")
        else:
            print(f"❌ API статуса недоступен: {response.status_code}")
        
        # Тестируем API камер
        response = requests.get(f"{base_url}/api/cameras")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ API камер доступен: {len(data.get('cameras', []))} камер")
        else:
            print(f"❌ API камер недоступен: {response.status_code}")
            
    except requests.exceptions.ConnectionError:
        print("❌ Не удается подключиться к серверу. Убедитесь, что приложение запущено.")
    except Exception as e:
        print(f"❌ Ошибка при тестировании: {e}")

if __name__ == "__main__":
    test_web_interface()
