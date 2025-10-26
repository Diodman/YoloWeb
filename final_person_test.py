#!/usr/bin/env python3
"""
Финальный тест детекции людей с реальным изображением
"""

import cv2
import numpy as np
from ultralytics import YOLO
import requests
from PIL import Image
import io

def test_with_real_person_image():
    """Тестирование с реальным изображением человека"""
    print("[TEST] Testing with real person image from internet...")
    
    model = YOLO('yolov8n.pt')
    
    # URL изображения с людьми (публичное изображение)
    image_url = "https://images.unsplash.com/photo-1529156069898-49953e39b3ac?w=640&h=480&fit=crop"
    
    try:
        # Загружаем изображение
        response = requests.get(image_url, timeout=10)
        if response.status_code == 200:
            # Конвертируем в OpenCV формат
            image = Image.open(io.BytesIO(response.content))
            image_cv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            
            # Сохраняем изображение
            cv2.imwrite("real_person_test.jpg", image_cv)
            print("[TEST] Real person image saved as 'real_person_test.jpg'")
            
            # Тестируем детекцию
            results = model(image_cv, conf=0.1)  # Низкий порог
            
            if results and len(results) > 0:
                result = results[0]
                if result.boxes is not None:
                    boxes = result.boxes.xyxy.cpu().numpy()
                    confidences = result.boxes.conf.cpu().numpy()
                    class_ids = result.boxes.cls.cpu().numpy().astype(int)
                    
                    print(f"[TEST] Detected {len(boxes)} objects:")
                    person_count = 0
                    for i, (box, conf, class_id) in enumerate(zip(boxes, confidences, class_ids)):
                        class_name = model.names[class_id]
                        print(f"  {i+1}. {class_name} (confidence: {conf:.3f})")
                        if class_name == 'person':
                            person_count += 1
                    
                    print(f"[TEST] Person detections: {person_count}")
                    return person_count > 0
                else:
                    print("[TEST] No boxes detected")
            else:
                print("[TEST] No results")
        else:
            print(f"[ERROR] Could not download image: {response.status_code}")
    except Exception as e:
        print(f"[ERROR] Image download failed: {e}")
    
    return False

def test_with_simple_person():
    """Тестирование с простым изображением человека"""
    print("\n[TEST] Testing with simple person drawing...")
    
    model = YOLO('yolov8n.pt')
    
    # Создаем простое изображение человека
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    test_image[:, :] = (100, 100, 100)  # Серый фон
    
    # Рисуем человека
    # Голова
    cv2.circle(test_image, (320, 100), 30, (220, 180, 140), -1)
    cv2.circle(test_image, (320, 100), 30, (0, 0, 0), 2)
    
    # Тело
    cv2.rectangle(test_image, (300, 130), (340, 300), (50, 50, 150), -1)
    cv2.rectangle(test_image, (300, 130), (340, 300), (0, 0, 0), 2)
    
    # Руки
    cv2.rectangle(test_image, (280, 150), (300, 200), (220, 180, 140), -1)
    cv2.rectangle(test_image, (340, 150), (360, 200), (220, 180, 140), -1)
    
    # Ноги
    cv2.rectangle(test_image, (310, 300), (330, 400), (100, 50, 0), -1)
    cv2.rectangle(test_image, (330, 300), (350, 400), (100, 50, 0), -1)
    
    # Сохраняем изображение
    cv2.imwrite("simple_person_test.jpg", test_image)
    print("[TEST] Simple person image saved as 'simple_person_test.jpg'")
    
    # Тестируем детекцию
    results = model(test_image, conf=0.01)  # Очень низкий порог
    
    if results and len(results) > 0:
        result = results[0]
        if result.boxes is not None:
            boxes = result.boxes.xyxy.cpu().numpy()
            confidences = result.boxes.conf.cpu().numpy()
            class_ids = result.boxes.cls.cpu().numpy().astype(int)
            
            print(f"[TEST] Detected {len(boxes)} objects:")
            person_count = 0
            for i, (box, conf, class_id) in enumerate(zip(boxes, confidences, class_ids)):
                class_name = model.names[class_id]
                print(f"  {i+1}. {class_name} (confidence: {conf:.3f})")
                if class_name == 'person':
                    person_count += 1
            
            print(f"[TEST] Person detections: {person_count}")
            return person_count > 0
        else:
            print("[TEST] No boxes detected")
    else:
        print("[TEST] No results")
    
    return False

def main():
    """Основная функция тестирования"""
    print("=" * 60)
    print("FINAL PERSON DETECTION TEST")
    print("=" * 60)
    
    # Тестируем с реальным изображением
    real_success = test_with_real_person_image()
    
    # Тестируем с простым изображением
    simple_success = test_with_simple_person()
    
    # Итоговый результат
    print("\n" + "=" * 60)
    print("FINAL TEST RESULTS:")
    print(f"Real person image detection: {'SUCCESS' if real_success else 'FAILED'}")
    print(f"Simple person drawing detection: {'SUCCESS' if simple_success else 'FAILED'}")
    
    if real_success or simple_success:
        print("\n[SUCCESS] YOLO is now working correctly!")
        print("The YouTube stream detection should now work properly.")
        print("Please restart your YouTube detection service.")
    else:
        print("\n[CRITICAL] YOLO is still not detecting people!")
        print("This indicates a fundamental issue with the YOLO setup.")
        print("Possible solutions:")
        print("1. Try a different YOLO model (yolov8m.pt, yolov8l.pt)")
        print("2. Check if GPU/CUDA is available")
        print("3. Verify ultralytics installation")
        print("4. Consider using a different detection library")
    
    print("=" * 60)

if __name__ == "__main__":
    main()
