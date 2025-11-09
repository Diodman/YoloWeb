"""
YouTube Stream Processing Module
Обработка YouTube стримов для детекции объектов
"""

import cv2
import requests
import threading
import time
import base64
from datetime import datetime
from io import BytesIO
from PIL import Image
import numpy as np
from app.detector.yolo_detector import yolo_detector
import re

class YouTubeProcessor:
    def __init__(self):
        self.active_streams = {}
        self.stream_threads = {}
        self.running = False
    
    def extract_video_id(self, youtube_url):
        """Извлечение ID видео из YouTube URL"""
        patterns = [
            r'(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([^&\n?#]+)',
            r'youtube\.com\/live\/([^&\n?#]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, youtube_url)
            if match:
                return match.group(1)
        return None
    
    def get_youtube_thumbnail(self, video_id, quality='maxresdefault'):
        """Получение превью YouTube видео"""
        # Пробуем разные качества превью
        qualities = ['maxresdefault', 'hqdefault', 'mqdefault', 'default']
        
        for q in qualities:
            thumbnail_url = f"https://img.youtube.com/vi/{video_id}/{q}.jpg"
            try:
                response = requests.get(thumbnail_url, timeout=5)
                if response.status_code == 200 and len(response.content) > 1000:  # Проверяем размер
                    return response.content
            except Exception as e:
                print(f"[WARNING] Cannot get YouTube thumbnail {q}: {e}")
                continue
        
        return None
    
    def start_youtube_detection(self, camera_id, youtube_url, user_id, db=None, Detection=None):
        """Запуск детекции для YouTube стрима"""
        video_id = self.extract_video_id(youtube_url)
        if not video_id:
            print(f"[ERROR] Cannot extract video ID from: {youtube_url}")
            return False
        
        if camera_id in self.active_streams:
            print(f"[WARNING] YouTube stream {camera_id} already active")
            return False
        
        try:
            # Создаем поток для обработки YouTube
            thread = threading.Thread(
                target=self._process_youtube_stream,
                args=(camera_id, video_id, user_id, db, Detection),
                daemon=True
            )
            
            self.active_streams[camera_id] = {
                'video_id': video_id,
                'url': youtube_url,
                'user_id': user_id,
                'status': 'starting',
                'last_detection': None,
                'frame_count': 0
            }
            
            self.stream_threads[camera_id] = thread
            thread.start()
            
            print(f"[INFO] Starting YouTube detection {camera_id}: {video_id}")
            return True
            
        except Exception as e:
            print(f"[ERROR] YouTube start error {camera_id}: {e}")
            if camera_id in self.active_streams:
                del self.active_streams[camera_id]
            return False
    
    def stop_youtube_detection(self, camera_id):
        """Остановка детекции YouTube стрима"""
        if camera_id in self.active_streams:
            self.active_streams[camera_id]['status'] = 'stopping'
            print(f"[INFO] Stopping YouTube stream {camera_id}")
            return True
        return False
    
    def _process_youtube_stream(self, camera_id, video_id, user_id, db=None, Detection=None):
        """Основной цикл обработки YouTube стрима"""
        detection_interval = 5  # Детекция каждые 5 секунд для YouTube
        frame_count = 0
        last_thumbnail = None
        detection_count = 0
        
        try:
            self.active_streams[camera_id]['status'] = 'active'
            print(f"[OK] YouTube stream {camera_id} active")
            
            while self.active_streams[camera_id]['status'] == 'active':
                try:
                    # Получаем превью YouTube
                    thumbnail_data = self.get_youtube_thumbnail(video_id)
                    
                    if thumbnail_data and thumbnail_data != last_thumbnail:
                        # Конвертируем в изображение
                        nparr = np.frombuffer(thumbnail_data, np.uint8)
                        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                        
                        if image is not None:
                            frame_count += 1
                            
                            # Выполняем детекцию чаще
                            if frame_count % detection_interval == 0:
                                detections = self._process_frame_detection(camera_id, image, user_id, db, Detection)
                                if detections:
                                    detection_count += len(detections)
                                    self.active_streams[camera_id]['detection_count'] = detection_count
                                    print(f"[INFO] YouTube {camera_id}: total detections: {detection_count}")
                            
                            # Обновляем счетчик кадров
                            self.active_streams[camera_id]['frame_count'] = frame_count
                            last_thumbnail = thumbnail_data
                    
                    # Ждем перед следующей проверкой
                    time.sleep(5)  # Проверяем каждые 5 секунд
                    
                except Exception as e:
                    print(f"[ERROR] YouTube processing error: {e}")
                    time.sleep(10)  # Ждем 10 секунд при ошибке
        
        except Exception as e:
            print(f"[ERROR] YouTube stream error {camera_id}: {e}")
            self.active_streams[camera_id]['status'] = 'error'
        
        finally:
            # Очищаем данные
            if camera_id in self.active_streams:
                del self.active_streams[camera_id]
            if camera_id in self.stream_threads:
                del self.stream_threads[camera_id]
            
            print(f"[INFO] YouTube stream {camera_id} stopped")
    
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
                
                print(f"[INFO] YouTube {camera_id}: detected {len(detections)} objects")
                return detections
            else:
                print(f"[INFO] YouTube {camera_id}: no objects detected")
                return []
        
        except Exception as e:
            print(f"[ERROR] YouTube detection error {camera_id}: {e}")
            return []
    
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
            print(f"[ERROR] YouTube detection save error: {e}")
            db.session.rollback()
    
    def get_stream_status(self, camera_id):
        """Получение статуса YouTube стрима"""
        if camera_id in self.active_streams:
            return self.active_streams[camera_id]
        return None
    
    def get_all_active_streams(self):
        """Получение списка всех активных YouTube стримов"""
        return self.active_streams.copy()
    
    def stop_all_streams(self):
        """Остановка всех активных YouTube стримов"""
        for camera_id in list(self.active_streams.keys()):
            self.stop_youtube_detection(camera_id)
        
        # Ждем завершения всех потоков
        for thread in self.stream_threads.values():
            if thread.is_alive():
                thread.join(timeout=5)
        
        print("[INFO] All YouTube streams stopped")

# Глобальный экземпляр процессора YouTube
youtube_processor = YouTubeProcessor()
