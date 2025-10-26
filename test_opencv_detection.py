#!/usr/bin/env python3
"""
Тест OpenCV детекции лиц
"""

import cv2
import numpy as np

def test_opencv_face_detection():
    """Тестирование OpenCV детекции лиц"""
    print("[TEST] Testing OpenCV face detection...")
    
    # Загружаем каскад для детекции лиц
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    
    if face_cascade.empty():
        print("[ERROR] Face cascade not loaded!")
        return False
    
    print("[OK] Face cascade loaded successfully")
    
    # Создаем тестовое изображение с лицом
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    test_image[:, :] = (100, 100, 100)  # Серый фон
    
    # Рисуем лицо
    cv2.circle(test_image, (320, 240), 50, (220, 180, 140), -1)  # Лицо
    cv2.circle(test_image, (320, 240), 50, (0, 0, 0), 2)  # Контур
    
    # Глаза
    cv2.circle(test_image, (310, 220), 5, (0, 0, 0), -1)  # Левый глаз
    cv2.circle(test_image, (330, 220), 5, (0, 0, 0), -1)  # Правый глаз
    
    # Нос
    cv2.circle(test_image, (320, 240), 3, (0, 0, 0), -1)  # Нос
    
    # Рот
    cv2.ellipse(test_image, (320, 260), (10, 5), 0, 0, 180, (0, 0, 0), -1)  # Рот
    
    # Сохраняем изображение
    cv2.imwrite("opencv_test_face.jpg", test_image)
    print("[TEST] Test face image saved as 'opencv_test_face.jpg'")
    
    # Конвертируем в grayscale
    gray = cv2.cvtColor(test_image, cv2.COLOR_BGR2GRAY)
    
    # Детекция лиц
    faces = face_cascade.detectMultiScale(gray, 1.1, 4)
    
    print(f"[TEST] Detected {len(faces)} faces")
    
    # Рисуем прямоугольники вокруг найденных лиц
    for (x, y, w, h) in faces:
        cv2.rectangle(test_image, (x, y), (x+w, y+h), (0, 255, 0), 2)
        print(f"  Face at: ({x}, {y}, {w}, {h})")
    
    # Сохраняем результат
    cv2.imwrite("opencv_detected_faces.jpg", test_image)
    print("[TEST] Detected faces image saved as 'opencv_detected_faces.jpg'")
    
    return len(faces) > 0

def test_opencv_with_real_face():
    """Тестирование с более реалистичным лицом"""
    print("\n[TEST] Testing with more realistic face...")
    
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    
    # Создаем более реалистичное изображение лица
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    test_image[:, :] = (200, 200, 200)  # Светло-серый фон
    
    # Рисуем более детальное лицо
    # Лицо (овал)
    cv2.ellipse(test_image, (320, 240), (60, 80), 0, 0, 360, (220, 180, 140), -1)
    cv2.ellipse(test_image, (320, 240), (60, 80), 0, 0, 360, (0, 0, 0), 2)
    
    # Глаза
    cv2.circle(test_image, (300, 210), 8, (255, 255, 255), -1)  # Левый глаз (белок)
    cv2.circle(test_image, (300, 210), 5, (0, 0, 0), -1)  # Левый глаз (зрачок)
    cv2.circle(test_image, (340, 210), 8, (255, 255, 255), -1)  # Правый глаз (белок)
    cv2.circle(test_image, (340, 210), 5, (0, 0, 0), -1)  # Правый глаз (зрачок)
    
    # Нос
    cv2.ellipse(test_image, (320, 240), (8, 15), 0, 0, 180, (200, 160, 120), -1)
    
    # Рот
    cv2.ellipse(test_image, (320, 270), (15, 8), 0, 0, 180, (150, 100, 100), -1)
    
    # Сохраняем изображение
    cv2.imwrite("opencv_realistic_face.jpg", test_image)
    print("[TEST] Realistic face image saved as 'opencv_realistic_face.jpg'")
    
    # Конвертируем в grayscale
    gray = cv2.cvtColor(test_image, cv2.COLOR_BGR2GRAY)
    
    # Детекция лиц с разными параметрами
    scale_factors = [1.1, 1.2, 1.3]
    min_neighbors = [3, 4, 5]
    
    best_result = 0
    best_params = None
    
    for scale in scale_factors:
        for neighbors in min_neighbors:
            faces = face_cascade.detectMultiScale(gray, scale, neighbors)
            print(f"  Scale: {scale}, Neighbors: {neighbors} -> {len(faces)} faces")
            
            if len(faces) > best_result:
                best_result = len(faces)
                best_params = (scale, neighbors)
    
    if best_params:
        print(f"[TEST] Best result: {best_result} faces with scale={best_params[0]}, neighbors={best_params[1]}")
    else:
        print(f"[TEST] Best result: {best_result} faces (no faces detected)")
    
    # Используем лучшие параметры
    if best_params:
        faces = face_cascade.detectMultiScale(gray, best_params[0], best_params[1])
        
        # Рисуем прямоугольники вокруг найденных лиц
        for (x, y, w, h) in faces:
            cv2.rectangle(test_image, (x, y), (x+w, y+h), (0, 255, 0), 2)
            print(f"  Face at: ({x}, {y}, {w}, {h})")
        
        # Сохраняем результат
        cv2.imwrite("opencv_best_detection.jpg", test_image)
        print("[TEST] Best detection result saved as 'opencv_best_detection.jpg'")
    
    return best_result > 0

def main():
    """Основная функция тестирования"""
    print("=" * 60)
    print("OPENCV FACE DETECTION TEST")
    print("=" * 60)
    
    # Тестируем простую детекцию
    simple_success = test_opencv_face_detection()
    
    # Тестируем с реалистичным лицом
    realistic_success = test_opencv_with_real_face()
    
    # Итоговый результат
    print("\n" + "=" * 60)
    print("TEST RESULTS:")
    print(f"Simple face detection: {'SUCCESS' if simple_success else 'FAILED'}")
    print(f"Realistic face detection: {'SUCCESS' if realistic_success else 'FAILED'}")
    
    if simple_success or realistic_success:
        print("\n[SUCCESS] OpenCV face detection is working!")
        print("The hybrid detector should be able to detect people.")
    else:
        print("\n[ERROR] OpenCV face detection is not working!")
        print("This indicates a problem with OpenCV installation or Haar cascades.")
        print("Please check:")
        print("1. OpenCV installation: pip install opencv-python")
        print("2. Haar cascade files in cv2.data.haarcascades")
        print("3. Image format and quality")
    
    print("=" * 60)

if __name__ == "__main__":
    main()
