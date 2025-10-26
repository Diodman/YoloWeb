#!/usr/bin/env python3
"""
Тест гибридного детектора объектов
"""

import cv2
import numpy as np
from hybrid_detector import hybrid_detector

def test_hybrid_detection():
    """Тестирование гибридного детектора"""
    print("[TEST] Testing hybrid detector...")
    
    # Создаем тестовое изображение с людьми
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
    cv2.imwrite("hybrid_test_image.jpg", test_image)
    print("[TEST] Test image saved as 'hybrid_test_image.jpg'")
    
    # Тестируем детекцию
    annotated_frame, detections = hybrid_detector.detect_objects(test_image)
    
    print(f"[TEST] Detected {len(detections)} objects:")
    person_count = 0
    for i, detection in enumerate(detections):
        print(f"  {i+1}. {detection['class_name']} (confidence: {detection['confidence']:.3f}, method: {detection.get('method', 'unknown')})")
        if detection['class_name'] == 'person':
            person_count += 1
    
    print(f"[TEST] Person detections: {person_count}")
    
    # Сохраняем аннотированное изображение
    if annotated_frame is not None:
        cv2.imwrite("hybrid_annotated_image.jpg", cv2.cvtColor(annotated_frame, cv2.COLOR_RGB2BGR))
        print("[TEST] Annotated image saved as 'hybrid_annotated_image.jpg'")
    
    return person_count > 0

def test_model_info():
    """Проверка информации о модели"""
    print("\n[TEST] Checking model information...")
    
    model_info = hybrid_detector.get_model_info()
    if model_info:
        print(f"[TEST] Model path: {model_info['model_path']}")
        print(f"[TEST] Device: {model_info['device']}")
        print(f"[TEST] Confidence threshold: {model_info['confidence_threshold']}")
        print(f"[TEST] Number of classes: {model_info['num_classes']}")
        print(f"[TEST] OpenCV available: {model_info['opencv_available']}")
        return True
    else:
        print("[ERROR] Could not get model information")
        return False

def main():
    """Основная функция тестирования"""
    print("=" * 60)
    print("HYBRID DETECTOR TEST")
    print("=" * 60)
    
    # Проверяем информацию о модели
    model_ok = test_model_info()
    
    # Тестируем детекцию
    detection_success = test_hybrid_detection()
    
    # Итоговый результат
    print("\n" + "=" * 60)
    print("TEST RESULTS:")
    print(f"Model loaded: {'OK' if model_ok else 'FAILED'}")
    print(f"Person detection: {'SUCCESS' if detection_success else 'FAILED'}")
    
    if detection_success:
        print("\n[SUCCESS] Hybrid detector is working!")
        print("The YouTube stream detection should now work properly.")
        print("Please restart your YouTube detection service.")
    else:
        print("\n[ERROR] Hybrid detector is not detecting people!")
        print("This indicates a fundamental issue with both YOLO and OpenCV.")
        print("Please check:")
        print("1. OpenCV installation")
        print("2. Haar cascade files availability")
        print("3. Image quality and format")
    
    print("=" * 60)

if __name__ == "__main__":
    main()
