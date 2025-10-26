#!/usr/bin/env python3
"""
Тест для проверки детекции людей с использованием стандартной модели YOLO
"""

import cv2
import numpy as np
from ultralytics import YOLO
import time

def test_standard_yolo():
    """Тестирование стандартной YOLO модели напрямую"""
    print("[TEST] Testing standard YOLO model directly...")
    
    # Загружаем стандартную модель
    model = YOLO('yolov8s.pt')
    
    # Создаем тестовое изображение с людьми
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    
    # Рисуем простые фигуры людей
    cv2.rectangle(test_image, (100, 200), (150, 400), (255, 255, 255), -1)  # Тело
    cv2.circle(test_image, (125, 180), 20, (255, 255, 255), -1)  # Голова
    
    cv2.rectangle(test_image, (300, 200), (350, 400), (255, 255, 255), -1)  # Тело
    cv2.circle(test_image, (325, 180), 20, (255, 255, 255), -1)  # Голова
    
    # Сохраняем тестовое изображение
    cv2.imwrite("standard_test.jpg", test_image)
    
    # Тестируем детекцию
    results = model(test_image, conf=0.1)  # Очень низкий порог
    
    print(f"[TEST] Results count: {len(results)}")
    
    if results and len(results) > 0:
        result = results[0]
        if result.boxes is not None:
            boxes = result.boxes.xyxy.cpu().numpy()
            confidences = result.boxes.conf.cpu().numpy()
            class_ids = result.boxes.cls.cpu().numpy().astype(int)
            
            print(f"[TEST] Detected {len(boxes)} objects:")
            for i, (box, conf, class_id) in enumerate(zip(boxes, confidences, class_ids)):
                class_name = model.names[class_id]
                print(f"  {i+1}. {class_name} (confidence: {conf:.3f})")
        else:
            print("[TEST] No boxes detected")
    else:
        print("[TEST] No results")

def test_with_real_person_image():
    """Тестирование с реальным изображением человека"""
    print("\n[TEST] Testing with real person image...")
    
    model = YOLO('yolov8s.pt')
    
    # Создаем более реалистичное изображение человека
    test_image = np.zeros((720, 1280, 3), dtype=np.uint8)
    
    # Рисуем фон
    test_image[:, :] = (100, 100, 100)  # Серый фон
    
    # Рисуем человека более детально
    # Голова
    cv2.circle(test_image, (640, 200), 40, (220, 180, 140), -1)  # Кожа
    cv2.circle(test_image, (640, 200), 40, (0, 0, 0), 2)  # Контур
    
    # Тело
    cv2.rectangle(test_image, (600, 240), (680, 500), (50, 50, 150), -1)  # Синяя рубашка
    cv2.rectangle(test_image, (600, 240), (680, 500), (0, 0, 0), 2)  # Контур
    
    # Ноги
    cv2.rectangle(test_image, (620, 500), (640, 650), (100, 50, 0), -1)  # Коричневые брюки
    cv2.rectangle(test_image, (640, 500), (660, 650), (100, 50, 0), -1)  # Коричневые брюки
    
    # Руки
    cv2.rectangle(test_image, (580, 280), (600, 400), (220, 180, 140), -1)  # Левая рука
    cv2.rectangle(test_image, (680, 280), (700, 400), (220, 180, 140), -1)  # Правая рука
    
    # Сохраняем изображение
    cv2.imwrite("realistic_person.jpg", test_image)
    
    # Тестируем детекцию
    results = model(test_image, conf=0.1)
    
    if results and len(results) > 0:
        result = results[0]
        if result.boxes is not None:
            boxes = result.boxes.xyxy.cpu().numpy()
            confidences = result.boxes.conf.cpu().numpy()
            class_ids = result.boxes.cls.cpu().numpy().astype(int)
            
            print(f"[TEST] Detected {len(boxes)} objects:")
            for i, (box, conf, class_id) in enumerate(zip(boxes, confidences, class_ids)):
                class_name = model.names[class_id]
                print(f"  {i+1}. {class_name} (confidence: {conf:.3f})")
        else:
            print("[TEST] No boxes detected")
    else:
        print("[TEST] No results")

def check_model_classes():
    """Проверка классов модели"""
    print("\n[TEST] Checking model classes...")
    
    model = YOLO('yolov8s.pt')
    
    print(f"[TEST] Model classes count: {len(model.names)}")
    print("[TEST] First 20 classes:")
    for i, (class_id, class_name) in enumerate(model.names.items()):
        if i < 20:
            print(f"  {class_id}: {class_name}")
    
    # Проверяем, есть ли класс 'person'
    if 'person' in model.names.values():
        person_id = list(model.names.keys())[list(model.names.values()).index('person')]
        print(f"[TEST] Person class found with ID: {person_id}")
    else:
        print("[ERROR] Person class not found in model!")

def main():
    """Основная функция тестирования"""
    print("=" * 60)
    print("STANDARD YOLO MODEL TEST")
    print("=" * 60)
    
    # Проверяем классы модели
    check_model_classes()
    
    # Тестируем стандартную детекцию
    test_standard_yolo()
    
    # Тестируем с реалистичным изображением
    test_with_real_person_image()
    
    print("=" * 60)

if __name__ == "__main__":
    main()
