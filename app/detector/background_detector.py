"""
Background Detection Module
Фоновая обработка детекций независимо от просмотра видео
"""

import threading
import time
import cv2
import numpy as np
from datetime import datetime
from app.detector.yolo_detector import yolo_detector
from app.detector.youtube_processor import youtube_processor

class BackgroundDetector:
    def __init__(self):
        self.active_cameras = {}
        self.detection_threads = {}
        self.running = False
        self.detection_interval = 30  # Детекция каждые 30 секунд
    
    def start_background_detection(self, camera_id, camera_url, user_id, db, Detection, Camera):
        """Запуск фоновой детекции для камеры"""
        if camera_id in self.active_cameras:
            print(f"[WARNING] Background detection for camera {camera_id} already active")
            return False
        
        try:
            # Создаем поток для фоновой детекции
            thread = threading.Thread(
                target=self._background_detection_loop,
                args=(camera_id, camera_url, user_id, db, Detection, Camera),
                daemon=True
            )
            
            self.active_cameras[camera_id] = {
                'url': camera_url,
                'user_id': user_id,
                'status': 'starting',
                'last_detection': None,
                'detection_count': 0
            }
            
            self.detection_threads[camera_id] = thread
            thread.start()
            
            print(f"[INFO] Starting background detection for camera {camera_id}")
            return True
            
        except Exception as e:
            print(f"[ERROR] Background detection start error {camera_id}: {e}")
            if camera_id in self.active_cameras:
                del self.active_cameras[camera_id]
            return False
    
    def stop_background_detection(self, camera_id):
        """Остановка фоновой детекции"""
        if camera_id in self.active_cameras:
            self.active_cameras[camera_id]['status'] = 'stopping'
            print(f"[INFO] Stopping background detection for camera {camera_id}")
            return True
        return False
    
    def _background_detection_loop(self, camera_id, camera_url, user_id, db, Detection, Camera):
        """Основной цикл фоновой детекции"""
        cap = None
        detection_count = 0
        
        try:
            # Определяем тип камеры
            is_youtube = 'youtube.com' in camera_url or 'youtu.be' in camera_url
            is_webcam = camera_url.isdigit() or camera_url == '0'
            
            if is_youtube:
                # Для YouTube используем специальный процессор
                video_id = youtube_processor.extract_video_id(camera_url)
                if video_id:
                    youtube_processor.start_youtube_detection(camera_id, camera_url, user_id, db, Detection)
                    return
            elif is_webcam:
                # Для веб-камеры
                cap = cv2.VideoCapture(int(camera_url))
            else:
                # Для других типов камер
                cap = cv2.VideoCapture(camera_url)
            
            if cap and not cap.isOpened():
                print(f"[ERROR] Cannot open camera {camera_id}: {camera_url}")
                self.active_cameras[camera_id]['status'] = 'error'
                return
            
            self.active_cameras[camera_id]['status'] = 'active'
            print(f"[OK] Background detection active for camera {camera_id}")
            
            frame_count = 0
            while self.active_cameras[camera_id]['status'] == 'active':
                try:
                    if cap:
                        ret, frame = cap.read()
                        if not ret:
                            print(f"[WARNING] Cannot get frame from camera {camera_id}")
                            time.sleep(5)
                            continue
                        
                        frame_count += 1
                        
                        # Выполняем детекцию каждые N кадров
                        if frame_count % self.detection_interval == 0:
                            self._process_detection(camera_id, frame, user_id, db, Detection)
                            detection_count += 1
                            self.active_cameras[camera_id]['detection_count'] = detection_count
                        
                        # Небольшая задержка
                        time.sleep(0.1)
                    else:
                        # Для YouTube ждем
                        time.sleep(30)
                        
                except Exception as e:
                    print(f"[ERROR] Background detection error {camera_id}: {e}")
                    time.sleep(10)
        
        except Exception as e:
            print(f"[ERROR] Background detection loop error {camera_id}: {e}")
            self.active_cameras[camera_id]['status'] = 'error'
        
        finally:
            if cap:
                cap.release()
            
            # Очищаем данные
            if camera_id in self.active_cameras:
                del self.active_cameras[camera_id]
            if camera_id in self.detection_threads:
                del self.detection_threads[camera_id]
            
            print(f"[INFO] Background detection stopped for camera {camera_id}")
    
    def _process_detection(self, camera_id, frame, user_id, db, Detection):
        """Обработка детекции объектов"""
        try:
            # Выполняем детекцию
            annotated_frame, detections = yolo_detector.detect_objects(frame)
            
            if detections:
                # Сохраняем детекции в базу данных
                self._save_detections(camera_id, detections, user_id, frame, db, Detection)
                
                # Обновляем информацию о последней детекции
                self.active_cameras[camera_id]['last_detection'] = {
                    'timestamp': datetime.now(),
                    'count': len(detections),
                    'objects': [d['class_name'] for d in detections]
                }
                
                print(f"[INFO] Background detection camera {camera_id}: detected {len(detections)} objects")
        
        except Exception as e:
            print(f"[ERROR] Background detection processing error {camera_id}: {e}")
    
    def _save_detections(self, camera_id, detections, user_id, frame, db, Detection):
        """Сохранение детекций в базу данных"""
        try:
            # Сохраняем только координаты, тип, время, дату, камеру и id (без изображений)
            for detection in detections:
                bbox = detection.get('bbox', [0, 0, 0, 0])
                # Создаем запись детекции
                detection_record = Detection(
                    object_type=detection['class_name'],
                    confidence=detection['confidence'],
                    timestamp=detection.get('timestamp', datetime.now()),
                    image_url=None,  # Не сохраняем изображение
                    camera_id=camera_id,
                    bbox_x1=int(bbox[0]),
                    bbox_y1=int(bbox[1]),
                    bbox_x2=int(bbox[2]),
                    bbox_y2=int(bbox[3]),
                    is_suspicious=detection.get('is_suspicious', False)
                )
                
                db.session.add(detection_record)
            
            db.session.commit()
            print(f"[INFO] Saved {len(detections)} detections for camera {camera_id} (coordinates only)")
            
        except Exception as e:
            print(f"[ERROR] Background detection save error: {e}")
            db.session.rollback()
    
    def get_camera_status(self, camera_id):
        """Получение статуса фоновой детекции камеры"""
        if camera_id in self.active_cameras:
            return self.active_cameras[camera_id]
        return None
    
    def get_all_active_cameras(self):
        """Получение списка всех активных камер"""
        return self.active_cameras.copy()
    
    def stop_all_detections(self):
        """Остановка всех фоновых детекций"""
        for camera_id in list(self.active_cameras.keys()):
            self.stop_background_detection(camera_id)
        
        # Ждем завершения всех потоков
        for thread in self.detection_threads.values():
            if thread.is_alive():
                thread.join(timeout=5)
        
        print("[INFO] All background detections stopped")

# Глобальный экземпляр фонового детектора
background_detector = BackgroundDetector()
