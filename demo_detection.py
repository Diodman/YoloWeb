"""
Demo detection script for testing YOLO with webcam
"""

import cv2
import time
from yolo_detector import yolo_detector

def demo_detection():
    """Демонстрация детекции с веб-камеры"""
    print("[INFO] Starting demo detection with webcam...")
    
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[ERROR] Cannot open webcam")
        return
    
    print("[OK] Webcam opened")
    print("[INFO] Press 'q' to quit, 's' to save frame")
    
    frame_count = 0
    detection_count = 0
    start_time = time.time()
    
    try:
        while True:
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
                    print(f"Frame {frame_count}: detected {len(detections)} objects")
                    
                    # Показываем детекции
                    for i, detection in enumerate(detections):
                        print(f"  {i+1}. {detection['class_name']} (confidence: {detection['confidence']:.2f})")
                
                # Показываем кадр с детекциями
                cv2.imshow('YOLO Detection Demo', cv2.cvtColor(annotated_frame, cv2.COLOR_RGB2BGR))
            else:
                # Показываем обычный кадр
                cv2.imshow('YOLO Detection Demo', frame)
            
            # Обработка клавиш
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('s'):
                # Сохраняем кадр с детекциями
                if frame_count % 10 == 0:
                    cv2.imwrite(f'demo_frame_{frame_count}.jpg', cv2.cvtColor(annotated_frame, cv2.COLOR_RGB2BGR))
                    print(f"[OK] Frame saved as demo_frame_{frame_count}.jpg")
    
    except KeyboardInterrupt:
        print("\n[INFO] Demo interrupted by user")
    finally:
        cap.release()
        cv2.destroyAllWindows()
    
    # Статистика
    elapsed_time = time.time() - start_time
    fps = frame_count / elapsed_time if elapsed_time > 0 else 0
    
    print(f"\n[INFO] Demo completed:")
    print(f"  - Frames processed: {frame_count}")
    print(f"  - Objects detected: {detection_count}")
    print(f"  - Average FPS: {fps:.2f}")
    print(f"  - Detection rate: {detection_count / max(frame_count // 10, 1):.2f} objects per detection frame")

if __name__ == "__main__":
    demo_detection()
