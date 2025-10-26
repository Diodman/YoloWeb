#!/usr/bin/env python3
"""
Простой тест для отладки гибридного детектора
"""

import cv2
import numpy as np
from hybrid_detector import hybrid_detector

def debug_hybrid_detector():
    """Отладка гибридного детектора"""
    print("[DEBUG] Testing hybrid detector step by step...")
    
    # Создаем точно такое же изображение как в OpenCV тесте
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    test_image[:, :] = (100, 100, 100)  # Серый фон
    
    # Рисуем лицо точно как в OpenCV тесте
    cv2.circle(test_image, (320, 240), 50, (220, 180, 140), -1)  # Лицо
    cv2.circle(test_image, (320, 240), 50, (0, 0, 0), 2)  # Контур
    
    # Глаза
    cv2.circle(test_image, (310, 220), 5, (0, 0, 0), -1)  # Левый глаз
    cv2.circle(test_image, (330, 220), 5, (0, 0, 0), -1)  # Правый глаз
    
    # Нос
    cv2.circle(test_image, (320, 240), 3, (0, 0, 0), -1)  # Нос
    
    # Рот
    cv2.ellipse(test_image, (320, 260), (10, 5), 0, 0, 180, (0, 0, 0), -1)  # Рот
    
    # Сохраняем оригинальное изображение
    cv2.imwrite("debug_original.jpg", test_image)
    print("[DEBUG] Original image saved as 'debug_original.jpg'")
    
    # Конвертируем в RGB как в гибридном детекторе
    image_rgb = cv2.cvtColor(test_image, cv2.COLOR_BGR2RGB)
    cv2.imwrite("debug_rgb.jpg", cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR))
    print("[DEBUG] RGB image saved as 'debug_rgb.jpg'")
    
    # Тестируем OpenCV детекцию напрямую
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    faces = face_cascade.detectMultiScale(gray, 1.1, 3)
    print(f"[DEBUG] Direct OpenCV detection: {len(faces)} faces")
    
    # Тестируем гибридный детектор
    annotated_frame, detections = hybrid_detector.detect_objects(test_image)
    print(f"[DEBUG] Hybrid detector: {len(detections)} detections")
    
    for i, detection in enumerate(detections):
        print(f"  {i+1}. {detection['class_name']} (confidence: {detection['confidence']:.3f}, method: {detection.get('method', 'unknown')})")
    
    # Сохраняем результат гибридного детектора
    if annotated_frame is not None:
        cv2.imwrite("debug_hybrid_result.jpg", cv2.cvtColor(annotated_frame, cv2.COLOR_RGB2BGR))
        print("[DEBUG] Hybrid detector result saved as 'debug_hybrid_result.jpg'")
    
    return len(detections) > 0

def main():
    """Основная функция отладки"""
    print("=" * 60)
    print("HYBRID DETECTOR DEBUG")
    print("=" * 60)
    
    success = debug_hybrid_detector()
    
    print("\n" + "=" * 60)
    if success:
        print("[SUCCESS] Hybrid detector is working!")
    else:
        print("[ERROR] Hybrid detector is not working!")
        print("Check the debug images to see what's happening.")
    print("=" * 60)

if __name__ == "__main__":
    main()
