"""
Debug script for YOLO detection issues
"""

import cv2
import numpy as np
from yolo_detector import yolo_detector
import time

def test_yolo_detection():
    """Тестирование YOLO детекции"""
    print("[INFO] Testing YOLO detection...")
    
    # Проверяем инициализацию
    if not yolo_detector.is_initialized:
        print("[ERROR] YOLO detector not initialized!")
        return False
    
    print(f"[OK] YOLO detector initialized")
    print(f"[INFO] Model: {yolo_detector.model_path}")
    print(f"[INFO] Device: {yolo_detector.device}")
    print(f"[INFO] Confidence threshold: {yolo_detector.confidence_threshold}")
    
    # Создаем тестовое изображение с людьми
    print("\n[INFO] Creating test image with people...")
    test_image = create_test_image_with_people()
    
    # Выполняем детекцию
    print("[INFO] Running detection...")
    start_time = time.time()
    
    annotated_image, detections = yolo_detector.detect_objects(test_image)
    
    end_time = time.time()
    detection_time = end_time - start_time
    
    print(f"[INFO] Detection time: {detection_time:.2f} seconds")
    
    if annotated_image is not None:
        print(f"[OK] Detection completed successfully")
        print(f"[INFO] Objects found: {len(detections)}")
        
        if detections:
            for i, detection in enumerate(detections):
                print(f"  {i+1}. {detection['class_name']} (confidence: {detection['confidence']:.2f})")
        else:
            print("[WARNING] No objects found!")
            print("[INFO] Trying with lower confidence threshold...")
            
            # Пробуем с меньшим порогом
            original_threshold = yolo_detector.confidence_threshold
            yolo_detector.confidence_threshold = 0.1
            
            annotated_image2, detections2 = yolo_detector.detect_objects(test_image)
            
            print(f"[INFO] With threshold 0.1 found: {len(detections2)} objects")
            
            if detections2:
                for i, detection in enumerate(detections2):
                    print(f"  {i+1}. {detection['class_name']} (confidence: {detection['confidence']:.2f})")
            
            # Восстанавливаем оригинальный порог
            yolo_detector.confidence_threshold = original_threshold
        
        # Сохраняем результат
        cv2.imwrite('debug_detection_result.jpg', cv2.cvtColor(annotated_image, cv2.COLOR_RGB2BGR))
        print("[OK] Result saved to debug_detection_result.jpg")
        
        return True
    else:
        print("[ERROR] Detection failed")
        return False

def create_test_image_with_people():
    """Создание тестового изображения с людьми"""
    # Создаем изображение 640x480
    image = np.zeros((480, 640, 3), dtype=np.uint8)
    image.fill(50)  # Темно-серый фон
    
    # Добавляем "землю"
    cv2.rectangle(image, (0, 400), (640, 480), (34, 139, 34), -1)
    
    # Добавляем "небо"
    for y in range(200):
        color = int(135 - y * 0.3)
        cv2.line(image, (0, y), (640, y), (color, 206, 235), 1)
    
    # Добавляем "людей" (простые фигуры)
    people_positions = [
        (100, 350), (200, 360), (300, 355), (400, 365), (500, 350),
        (150, 320), (250, 330), (350, 325), (450, 335), (550, 320)
    ]
    
    for i, (x, y) in enumerate(people_positions):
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
    
    return image

def test_camera_detection():
    """Тестирование детекции с веб-камеры"""
    print("\n[INFO] Testing webcam detection...")
    
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[ERROR] Cannot open webcam")
        return False
    
    print("[OK] Webcam opened")
    
    frame_count = 0
    detection_count = 0
    
    try:
        while frame_count < 30:  # Тестируем 30 кадров
            ret, frame = cap.read()
            if not ret:
                print("[ERROR] Cannot get frame")
                break
            
            frame_count += 1
            
            # Детекция каждые 10 кадров
            if frame_count % 10 == 0:
                annotated_frame, detections = yolo_detector.detect_objects(frame)
                
                if detections:
                    detection_count += len(detections)
                    print(f"Frame {frame_count}: found {len(detections)} objects")
                    
                    # Сохраняем кадр с детекциями
                    if len(detections) > 0:
                        cv2.imwrite(f'camera_detection_{frame_count}.jpg', 
                                  cv2.cvtColor(annotated_frame, cv2.COLOR_RGB2BGR))
    
    except KeyboardInterrupt:
        print("\n[INFO] Testing interrupted by user")
    finally:
        cap.release()
    
    print(f"[INFO] Test results:")
    print(f"  - Frames processed: {frame_count}")
    print(f"  - Objects found: {detection_count}")
    print(f"  - Average objects per frame: {detection_count / max(frame_count // 10, 1):.2f}")
    
    return detection_count > 0

if __name__ == "__main__":
    print("[START] YOLO Debug Tool")
    print("=" * 50)
    
    # Тестируем детекцию на изображении
    success = test_yolo_detection()
    
    if success:
        print("\n" + "=" * 50)
        response = input("[INFO] Test with webcam? (y/n): ")
        if response.lower() in ['y', 'yes', 'да']:
            test_camera_detection()
    
    print("\n[OK] Testing completed!")
