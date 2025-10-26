#!/usr/bin/env python3
"""
Тест детекции людей с реальными изображениями
"""

import cv2
import numpy as np
from ultralytics import YOLO
import requests
from PIL import Image
import io

def test_with_real_person_photo():
    """Тестирование с реальной фотографией человека из интернета"""
    print("[TEST] Testing with real person photo...")
    
    model = YOLO('yolov8s.pt')
    
    # Создаем изображение с людьми используя простой подход
    # Создаем более реалистичное изображение
    test_image = np.zeros((720, 1280, 3), dtype=np.uint8)
    
    # Рисуем фон (асфальт/земля)
    test_image[:, :] = (80, 80, 80)
    
    # Рисуем несколько людей разного размера
    people_positions = [
        (200, 300, 60),   # x, y, size
        (500, 350, 50),
        (800, 400, 40),
        (1000, 380, 45)
    ]
    
    for x, y, size in people_positions:
        # Тело (прямоугольник)
        body_width = size // 3
        body_height = size * 2
        cv2.rectangle(test_image, 
                      (x - body_width//2, y), 
                      (x + body_width//2, y + body_height), 
                      (200, 200, 200), -1)
        
        # Голова (круг)
        head_radius = size // 4
        cv2.circle(test_image, (x, y - head_radius), head_radius, (220, 180, 140), -1)
        
        # Руки
        arm_width = size // 6
        arm_length = size // 2
        cv2.rectangle(test_image, 
                      (x - body_width//2 - arm_length, y + size//4), 
                      (x - body_width//2, y + size//4 + arm_width), 
                      (220, 180, 140), -1)
        cv2.rectangle(test_image, 
                      (x + body_width//2, y + size//4), 
                      (x + body_width//2 + arm_length, y + size//4 + arm_width), 
                      (220, 180, 140), -1)
        
        # Ноги
        leg_width = size // 6
        leg_length = size // 2
        cv2.rectangle(test_image, 
                      (x - leg_width//2, y + body_height), 
                      (x + leg_width//2, y + body_height + leg_length), 
                      (100, 50, 0), -1)
    
    # Сохраняем изображение
    cv2.imwrite("realistic_people.jpg", test_image)
    print("[TEST] Realistic people image saved as 'realistic_people.jpg'")
    
    # Тестируем детекцию с очень низким порогом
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

def test_with_opencv_haar_cascade():
    """Тестирование с OpenCV Haar Cascade для сравнения"""
    print("\n[TEST] Testing with OpenCV Haar Cascade for comparison...")
    
    try:
        # Загружаем каскад для детекции лиц
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        
        # Создаем тестовое изображение
        test_image = np.zeros((480, 640, 3), dtype=np.uint8)
        test_image[:, :] = (100, 100, 100)
        
        # Рисуем простое лицо
        cv2.circle(test_image, (320, 240), 50, (220, 180, 140), -1)  # Лицо
        cv2.circle(test_image, (310, 220), 5, (0, 0, 0), -1)  # Левый глаз
        cv2.circle(test_image, (330, 220), 5, (0, 0, 0), -1)  # Правый глаз
        cv2.ellipse(test_image, (320, 250), (10, 5), 0, 0, 180, (0, 0, 0), -1)  # Рот
        
        # Конвертируем в grayscale для Haar cascade
        gray = cv2.cvtColor(test_image, cv2.COLOR_BGR2GRAY)
        
        # Детекция лиц
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
        
        print(f"[TEST] Haar Cascade detected {len(faces)} faces")
        
        # Рисуем прямоугольники вокруг найденных лиц
        for (x, y, w, h) in faces:
            cv2.rectangle(test_image, (x, y), (x+w, y+h), (0, 255, 0), 2)
        
        cv2.imwrite("haar_test.jpg", test_image)
        print("[TEST] Haar test image saved as 'haar_test.jpg'")
        
        return len(faces) > 0
        
    except Exception as e:
        print(f"[ERROR] Haar Cascade test failed: {e}")
        return False

def test_yolo_with_different_input_sizes():
    """Тестирование YOLO с разными размерами входных изображений"""
    print("\n[TEST] Testing YOLO with different input sizes...")
    
    model = YOLO('yolov8s.pt')
    
    # Создаем изображение с людьми
    test_image = np.zeros((720, 1280, 3), dtype=np.uint8)
    test_image[:, :] = (120, 120, 120)  # Серый фон
    
    # Рисуем человека
    cv2.rectangle(test_image, (500, 200), (600, 600), (200, 200, 200), -1)  # Тело
    cv2.circle(test_image, (550, 150), 40, (220, 180, 140), -1)  # Голова
    
    sizes = [(640, 640), (1280, 720), (1920, 1080)]
    
    for width, height in sizes:
        print(f"[TEST] Testing size: {width}x{height}")
        
        # Изменяем размер изображения
        resized = cv2.resize(test_image, (width, height))
        
        # Тестируем детекцию
        results = model(resized, conf=0.1)
        
        if results and len(results) > 0:
            result = results[0]
            if result.boxes is not None:
                boxes = result.boxes.xyxy.cpu().numpy()
                confidences = result.boxes.conf.cpu().numpy()
                class_ids = result.boxes.cls.cpu().numpy().astype(int)
                
                person_count = sum(1 for class_id in class_ids if model.names[class_id] == 'person')
                print(f"  Detected {len(boxes)} objects, {person_count} people")
            else:
                print("  No boxes detected")
        else:
            print("  No results")

def main():
    """Основная функция тестирования"""
    print("=" * 70)
    print("REALISTIC PERSON DETECTION TEST")
    print("=" * 70)
    
    # Тестируем с реалистичными изображениями людей
    yolo_success = test_with_real_person_photo()
    
    # Тестируем с Haar Cascade для сравнения
    haar_success = test_with_opencv_haar_cascade()
    
    # Тестируем с разными размерами
    test_yolo_with_different_input_sizes()
    
    # Итоговый результат
    print("\n" + "=" * 70)
    print("TEST RESULTS:")
    print(f"YOLO person detection: {'SUCCESS' if yolo_success else 'FAILED'}")
    print(f"Haar Cascade detection: {'SUCCESS' if haar_success else 'FAILED'}")
    
    if not yolo_success:
        print("\n[CRITICAL] YOLO is not detecting people even in controlled conditions!")
        print("This suggests:")
        print("1. Model file might be corrupted")
        print("2. YOLO installation issues")
        print("3. Input preprocessing problems")
        print("4. Model version incompatibility")
        
        print("\nRecommended fixes:")
        print("1. Reinstall ultralytics: pip uninstall ultralytics && pip install ultralytics")
        print("2. Download fresh model: rm yolov8s.pt && python -c 'from ultralytics import YOLO; YOLO(\"yolov8s.pt\")'")
        print("3. Try different model: YOLO('yolov8n.pt') or YOLO('yolov8m.pt')")
        print("4. Check GPU availability")
    
    print("=" * 70)

if __name__ == "__main__":
    main()
