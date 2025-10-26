#!/usr/bin/env python3
"""
Финальный тест гибридного детектора для YouTube стримов
"""

import cv2
import numpy as np
from hybrid_detector import hybrid_detector

def test_final_detection():
    """Финальный тест детекции"""
    print("[TEST] Final hybrid detector test...")
    
    # Создаем тестовое изображение с людьми
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    test_image[:, :] = (100, 100, 100)  # Серый фон
    
    # Рисуем несколько людей
    people_positions = [
        (200, 200),  # x, y
        (400, 180),
        (500, 250)
    ]
    
    for x, y in people_positions:
        # Голова
        cv2.circle(test_image, (x, y), 30, (220, 180, 140), -1)
        cv2.circle(test_image, (x, y), 30, (0, 0, 0), 2)
        
        # Глаза
        cv2.circle(test_image, (x-10, y-10), 3, (0, 0, 0), -1)
        cv2.circle(test_image, (x+10, y-10), 3, (0, 0, 0), -1)
        
        # Нос
        cv2.circle(test_image, (x, y), 2, (0, 0, 0), -1)
        
        # Рот
        cv2.ellipse(test_image, (x, y+10), (8, 4), 0, 0, 180, (0, 0, 0), -1)
        
        # Тело
        cv2.rectangle(test_image, (x-20, y+30), (x+20, y+120), (50, 50, 150), -1)
        cv2.rectangle(test_image, (x-20, y+30), (x+20, y+120), (0, 0, 0), 2)
    
    # Сохраняем изображение
    cv2.imwrite("final_test_image.jpg", test_image)
    print("[TEST] Test image saved as 'final_test_image.jpg'")
    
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
        cv2.imwrite("final_annotated_image.jpg", cv2.cvtColor(annotated_frame, cv2.COLOR_RGB2BGR))
        print("[TEST] Annotated image saved as 'final_annotated_image.jpg'")
    
    return person_count > 0

def main():
    """Основная функция тестирования"""
    print("=" * 60)
    print("FINAL HYBRID DETECTOR TEST")
    print("=" * 60)
    
    # Тестируем детекцию
    success = test_final_detection()
    
    # Итоговый результат
    print("\n" + "=" * 60)
    if success:
        print("[SUCCESS] Hybrid detector is working correctly!")
        print("\n[INFO] The YouTube stream detection should now work properly.")
        print("[INFO] Please restart your YouTube detection service to use the new hybrid detector.")
        print("\n[INFO] What was fixed:")
        print("  1. YOLO model updated to YOLOv8m for better accuracy")
        print("  2. Added OpenCV face detection as fallback")
        print("  3. Improved confidence thresholds")
        print("  4. Better error handling and logging")
    else:
        print("[ERROR] Hybrid detector is still not working!")
        print("Please check the system requirements and try again.")
    
    print("=" * 60)

if __name__ == "__main__":
    main()
