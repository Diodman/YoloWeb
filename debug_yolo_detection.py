#!/usr/bin/env python3
"""
Детальная диагностика проблем с детекцией людей в YouTube стримах
"""

import cv2
import numpy as np
from yolo_detector import yolo_detector
import time
import os

def test_detection_with_debug():
    """Тестирование детекции с подробной отладкой"""
    print("[DEBUG] Testing YOLO detection with detailed debugging...")
    
    # Создаем более реалистичное тестовое изображение с людьми
    test_image = np.zeros((720, 1280, 3), dtype=np.uint8)
    
    # Рисуем фон (асфальт)
    test_image[:, :] = (50, 50, 50)  # Темно-серый асфальт
    
    # Рисуем людей разного размера (ближние и дальние)
    # Ближние люди (больше)
    cv2.rectangle(test_image, (200, 400), (250, 650), (200, 200, 200), -1)  # Тело
    cv2.circle(test_image, (225, 370), 30, (200, 200, 200), -1)  # Голова
    
    cv2.rectangle(test_image, (400, 450), (450, 700), (180, 180, 180), -1)  # Тело
    cv2.circle(test_image, (425, 420), 30, (180, 180, 180), -1)  # Голова
    
    # Дальние люди (меньше)
    cv2.rectangle(test_image, (600, 500), (620, 600), (150, 150, 150), -1)  # Тело
    cv2.circle(test_image, (610, 480), 15, (150, 150, 150), -1)  # Голова
    
    cv2.rectangle(test_image, (800, 480), (820, 580), (160, 160, 160), -1)  # Тело
    cv2.circle(test_image, (810, 460), 15, (160, 160, 160), -1)  # Голова
    
    # Сохраняем тестовое изображение
    cv2.imwrite("debug_test_image.jpg", test_image)
    print("[DEBUG] Test image saved as 'debug_test_image.jpg'")
    
    # Тестируем детекцию
    print("[DEBUG] Running detection...")
    start_time = time.time()
    annotated_frame, detections = yolo_detector.detect_objects(test_image)
    detection_time = time.time() - start_time
    
    print(f"[DEBUG] Detection completed in {detection_time:.3f} seconds")
    print(f"[DEBUG] Raw detections count: {len(detections)}")
    
    # Подробный анализ результатов
    if detections:
        print("\n[DEBUG] Detailed detection results:")
        for i, detection in enumerate(detections):
            print(f"  {i+1}. Class: {detection['class_name']}")
            print(f"     Confidence: {detection['confidence']:.4f}")
            print(f"     BBox: {detection['bbox']}")
            print(f"     Timestamp: {detection['timestamp']}")
            print()
        
        # Сохраняем аннотированное изображение
        if annotated_frame is not None:
            cv2.imwrite("debug_annotated_image.jpg", cv2.cvtColor(annotated_frame, cv2.COLOR_RGB2BGR))
            print("[DEBUG] Annotated image saved as 'debug_annotated_image.jpg'")
    else:
        print("[ERROR] No detections found!")
    
    return len(detections), detections

def test_model_settings():
    """Проверка настроек модели"""
    print("\n[DEBUG] Checking model settings...")
    
    model_info = yolo_detector.get_model_info()
    if model_info:
        print(f"[DEBUG] Model path: {model_info['model_path']}")
        print(f"[DEBUG] Device: {model_info['device']}")
        print(f"[DEBUG] Confidence threshold: {model_info['confidence_threshold']}")
        print(f"[DEBUG] Number of classes: {model_info['num_classes']}")
        
        # Проверяем, есть ли модель на диске
        if os.path.exists(model_info['model_path']):
            file_size = os.path.getsize(model_info['model_path']) / (1024 * 1024)  # MB
            print(f"[DEBUG] Model file exists, size: {file_size:.1f} MB")
        else:
            print(f"[WARNING] Model file not found: {model_info['model_path']}")
        
        return True
    else:
        print("[ERROR] Could not get model information")
        return False

def test_different_confidence_thresholds():
    """Тестирование разных порогов уверенности"""
    print("\n[DEBUG] Testing different confidence thresholds...")
    
    # Создаем простое тестовое изображение
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.rectangle(test_image, (200, 200), (300, 400), (255, 255, 255), -1)  # Белый прямоугольник
    cv2.circle(test_image, (250, 150), 30, (255, 255, 255), -1)  # Белый круг
    
    thresholds = [0.1, 0.15, 0.25, 0.5, 0.7]
    
    for threshold in thresholds:
        print(f"\n[DEBUG] Testing confidence threshold: {threshold}")
        
        # Временно изменяем порог
        original_threshold = yolo_detector.confidence_threshold
        yolo_detector.confidence_threshold = threshold
        
        annotated_frame, detections = yolo_detector.detect_objects(test_image)
        
        print(f"[DEBUG] Threshold {threshold}: {len(detections)} detections")
        for detection in detections:
            print(f"  - {detection['class_name']}: {detection['confidence']:.3f}")
        
        # Восстанавливаем оригинальный порог
        yolo_detector.confidence_threshold = original_threshold

def test_real_image_if_exists():
    """Тестирование на реальном изображении если оно есть"""
    print("\n[DEBUG] Testing with real image if available...")
    
    real_image_path = "test_detection_result.jpg"
    if os.path.exists(real_image_path):
        print(f"[DEBUG] Found real image: {real_image_path}")
        
        image = cv2.imread(real_image_path)
        if image is not None:
            print(f"[DEBUG] Image loaded, size: {image.shape}")
            
            # Тестируем детекцию
            annotated_frame, detections = yolo_detector.detect_objects(image)
            
            print(f"[DEBUG] Real image detections: {len(detections)}")
            for i, detection in enumerate(detections):
                print(f"  {i+1}. {detection['class_name']}: {detection['confidence']:.3f}")
            
            # Сохраняем результат
            if annotated_frame is not None:
                cv2.imwrite("debug_real_annotated.jpg", cv2.cvtColor(annotated_frame, cv2.COLOR_RGB2BGR))
                print("[DEBUG] Real image annotated result saved as 'debug_real_annotated.jpg'")
            
            return len(detections)
        else:
            print("[ERROR] Could not load real image")
    else:
        print(f"[INFO] Real image not found: {real_image_path}")
    
    return 0

def main():
    """Основная функция диагностики"""
    print("=" * 80)
    print("DETAILED YOLO DETECTION DIAGNOSTICS")
    print("=" * 80)
    
    # 1. Проверяем настройки модели
    model_ok = test_model_settings()
    
    # 2. Тестируем детекцию с отладкой
    detection_count, detections = test_detection_with_debug()
    
    # 3. Тестируем разные пороги уверенности
    test_different_confidence_thresholds()
    
    # 4. Тестируем на реальном изображении
    real_detections = test_real_image_if_exists()
    
    # Итоговый анализ
    print("\n" + "=" * 80)
    print("DIAGNOSTIC SUMMARY:")
    print("=" * 80)
    print(f"Model loaded: {'OK' if model_ok else 'FAILED'}")
    print(f"Synthetic image detections: {detection_count}")
    print(f"Real image detections: {real_detections}")
    
    if detection_count == 0 and real_detections == 0:
        print("\n[CRITICAL ERROR] YOLO is not detecting ANY objects!")
        print("Possible causes:")
        print("1. Model file is corrupted or missing")
        print("2. Model is not properly loaded")
        print("3. Confidence threshold is too high")
        print("4. Image preprocessing is too aggressive")
        print("5. YOLO library version incompatibility")
        
        print("\nRecommended actions:")
        print("1. Reinstall ultralytics: pip install --upgrade ultralytics")
        print("2. Download fresh model: yolo download yolov8s.pt")
        print("3. Check GPU/CUDA availability")
        print("4. Try with different image formats")
        
    elif detection_count > 0 or real_detections > 0:
        print("\n[INFO] YOLO is working, but may have issues with specific images")
        print("Check:")
        print("1. Image quality and resolution")
        print("2. Lighting conditions")
        print("3. Object size and clarity")
        print("4. YouTube stream quality")
    
    print("=" * 80)

if __name__ == "__main__":
    main()
