"""
Camera Stream Processing Module
Обработка видеопотока с камер и детекция объектов в реальном времени
"""

import cv2
import threading
import time
import base64
from datetime import datetime
from io import BytesIO
from PIL import Image
import numpy as np
from app.detector.yolo_detector import yolo_detector

class CameraStreamProcessor:
    def __init__(self):
        self.active_streams = {}
        self.stream_threads = {}
        self.running = False
    
    def start_camera_stream(self, camera_id, camera_url, user_id, db=None, Detection=None):
        """
        Запуск обработки видеопотока с камеры
        
        Args:
            camera_id: ID камеры в базе данных
            camera_url: URL или индекс камеры
            user_id: ID пользователя
            db: Объект базы данных
            Detection: Модель детекции
        """
        if camera_id in self.active_streams:
            print(f"[WARNING] Camera {camera_id} already active")
            return False
        
        try:
            # Создаем поток для обработки камеры
            thread = threading.Thread(
                target=self._process_camera_stream,
                args=(camera_id, camera_url, user_id, db, Detection),
                daemon=True
            )
            
            self.active_streams[camera_id] = {
                'url': camera_url,
                'user_id': user_id,
                'status': 'starting',
                'last_detection': None,
                'frame_count': 0
            }
            
            self.stream_threads[camera_id] = thread
            thread.start()
            
            print(f"[INFO] Starting camera {camera_id}: {camera_url}")
            return True
            
        except Exception as e:
            print(f"[ERROR] Camera start error {camera_id}: {e}")
            if camera_id in self.active_streams:
                del self.active_streams[camera_id]
            return False
    
    def stop_camera_stream(self, camera_id):
        """Остановка обработки видеопотока камеры"""
        if camera_id in self.active_streams:
            self.active_streams[camera_id]['status'] = 'stopping'
            print(f"[INFO] Stopping camera {camera_id}")
            return True
        return False
    
    def _process_camera_stream(self, camera_id, camera_url, user_id, db=None, Detection=None):
        """Основной цикл обработки видеопотока"""
        cap = None
        detection_interval = 30  # Детекция каждые 30 кадров
        frame_count = 0
        
        try:
            # Открываем камеру
            if isinstance(camera_url, int) or (isinstance(camera_url, str) and camera_url.isdigit()):
                cap = cv2.VideoCapture(int(camera_url))
            else:
                cap = cv2.VideoCapture(camera_url)
            
            if not cap.isOpened():
                print(f"[ERROR] Cannot open camera {camera_id}: {camera_url}")
                self.active_streams[camera_id]['status'] = 'error'
                return
            
            # Настраиваем параметры камеры
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, 30)
            
            self.active_streams[camera_id]['status'] = 'active'
            print(f"[OK] Camera {camera_id} active")
            
            while self.active_streams[camera_id]['status'] == 'active':
                ret, frame = cap.read()
                if not ret:
                    print(f"[ERROR] Cannot get frame from camera {camera_id}")
                    break
                
                frame_count += 1
                self.active_streams[camera_id]['frame_count'] = frame_count
                
                # Выполняем детекцию каждые N кадров
                if frame_count % detection_interval == 0:
                    self._process_frame_detection(camera_id, frame, user_id, db, Detection)
                
                # Небольшая задержка для снижения нагрузки на CPU
                time.sleep(0.033)  # ~30 FPS
        
        except Exception as e:
            print(f"[ERROR] Camera processing error {camera_id}: {e}")
            self.active_streams[camera_id]['status'] = 'error'
        
        finally:
            if cap:
                cap.release()
            
            # Очищаем данные камеры
            if camera_id in self.active_streams:
                del self.active_streams[camera_id]
            if camera_id in self.stream_threads:
                del self.stream_threads[camera_id]
            
            print(f"[INFO] Camera {camera_id} stopped")
    
    def _process_frame_detection(self, camera_id, frame, user_id, db=None, Detection=None):
        """Обработка детекции объектов на кадре"""
        try:
            # Выполняем детекцию
            annotated_frame, detections = yolo_detector.detect_objects(frame)
            
            if detections:
                # Сохраняем детекции в базу данных (если доступны)
                if db and Detection:
                    self._save_detections(camera_id, detections, user_id, frame, db, Detection)
                
                # Обновляем информацию о последней детекции
                self.active_streams[camera_id]['last_detection'] = {
                    'timestamp': datetime.now(),
                    'count': len(detections),
                    'objects': [d['class_name'] for d in detections]
                }
                
                print(f"[INFO] Camera {camera_id}: detected {len(detections)} objects")
        
        except Exception as e:
            print(f"[ERROR] Detection error on camera {camera_id}: {e}")
    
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
            print(f"[ERROR] Detection save error: {e}")
            db.session.rollback()
    
    def get_camera_status(self, camera_id):
        """Получение статуса камеры"""
        if camera_id in self.active_streams:
            return self.active_streams[camera_id]
        return None
    
    def get_all_active_cameras(self):
        """Получение списка всех активных камер"""
        return self.active_streams.copy()
    
    def stop_all_streams(self):
        """Остановка всех активных потоков"""
        for camera_id in list(self.active_streams.keys()):
            self.stop_camera_stream(camera_id)
        
        # Ждем завершения всех потоков
        for thread in self.stream_threads.values():
            if thread.is_alive():
                thread.join(timeout=5)
        
        print("[INFO] All cameras stopped")

# Глобальный экземпляр процессора потоков
stream_processor = CameraStreamProcessor()
