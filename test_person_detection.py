"""
Test person detection with YOLO
"""

from yolo_detector import yolo_detector
import cv2
import numpy as np

def test_person_detection():
    print("[INFO] Testing person detection...")
    
    # Создаем тестовое изображение с людьми
    image = np.zeros((480, 640, 3), dtype=np.uint8)
    image.fill(50)
    
    # Добавляем людей
    people_positions = [(100, 350), (200, 360), (300, 355), (400, 365), (500, 350)]
    for x, y in people_positions:
        # Тело
        cv2.rectangle(image, (x-8, y-30), (x+8, y), (255, 220, 177), -1)
        # Голова
        cv2.circle(image, (x, y-40), 12, (255, 220, 177), -1)
        # Ноги
        cv2.line(image, (x-5, y), (x-8, y+20), (0, 0, 0), 3)
        cv2.line(image, (x+5, y), (x+8, y+20), (0, 0, 0), 3)
        # Руки
        cv2.line(image, (x-8, y-20), (x-15, y-10), (0, 0, 0), 3)
        cv2.line(image, (x+8, y-20), (x+15, y-10), (0, 0, 0), 3)
    
    # Детекция
    annotated, detections = yolo_detector.detect_objects(image)
    
    print(f"[INFO] Found {len(detections)} objects")
    for d in detections:
        print(f"  {d['class_name']} (confidence: {d['confidence']:.2f})")
    
    # Сохраняем результат
    cv2.imwrite('person_detection_test.jpg', cv2.cvtColor(annotated, cv2.COLOR_RGB2BGR))
    print("[OK] Result saved to person_detection_test.jpg")
    
    return len(detections) > 0

if __name__ == "__main__":
    test_person_detection()
