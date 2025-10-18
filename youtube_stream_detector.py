"""
YouTube Stream Detector - Real-time detection on YouTube streams
"""

import cv2
import requests
import threading
import time
import base64
import numpy as np
from datetime import datetime
from io import BytesIO
from PIL import Image
import re
import subprocess
import os
from yolo_detector import yolo_detector

class YouTubeStreamDetector:
    def __init__(self):
        self.active_streams = {}
        self.stream_threads = {}
        self.running = False
        self.detection_interval = 2  # Детекция каждые 2 секунды
    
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
    
    def get_stream_url(self, video_id):
        """Получение URL стрима через yt-dlp"""
        try:
            # Пробуем найти yt-dlp в разных местах
            yt_dlp_paths = [
                'yt-dlp',
                'yt-dlp.exe',
                r'C:\Users\stalc\AppData\Local\Packages\PythonSoftwareFoundation.Python.3.11_qbz5n2kfra8p0\LocalCache\local-packages\Python311\Scripts\yt-dlp.exe',
                'python -m yt_dlp'
            ]
            
            for yt_dlp_cmd in yt_dlp_paths:
                try:
                    if yt_dlp_cmd.startswith('python'):
                        cmd = yt_dlp_cmd.split() + [
                            '--get-url',
                            '--format', 'best[height<=720]',
                            f'https://www.youtube.com/watch?v={video_id}'
                        ]
                    else:
                        cmd = [
                            yt_dlp_cmd,
                            '--get-url',
                            '--format', 'best[height<=720]',
                            f'https://www.youtube.com/watch?v={video_id}'
                        ]
                    
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                    if result.returncode == 0 and result.stdout.strip():
                        return result.stdout.strip()
                except Exception as e:
                    continue
            
            print(f"[ERROR] yt-dlp not found or failed")
            return None
        except Exception as e:
            print(f"[ERROR] Cannot get stream URL: {e}")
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
            # Получаем URL стрима
            stream_url = self.get_stream_url(video_id)
            if not stream_url:
                print(f"[ERROR] Cannot get stream URL for video {video_id}")
                return False
            
            # Создаем поток для обработки YouTube
            thread = threading.Thread(
                target=self._process_youtube_stream,
                args=(camera_id, stream_url, video_id, user_id, db, Detection),
                daemon=True
            )
            
            self.active_streams[camera_id] = {
                'video_id': video_id,
                'url': youtube_url,
                'stream_url': stream_url,
                'user_id': user_id,
                'status': 'starting',
                'last_detection': None,
                'frame_count': 0,
                'detection_count': 0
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
    
    def _process_youtube_stream(self, camera_id, stream_url, video_id, user_id, db=None, Detection=None):
        """Основной цикл обработки YouTube стрима"""
        cap = None
        frame_count = 0
        detection_count = 0
        
        try:
            # Открываем видеопоток
            cap = cv2.VideoCapture(stream_url)
            if not cap.isOpened():
                print(f"[ERROR] Cannot open YouTube stream {camera_id}: {stream_url}")
                self.active_streams[camera_id]['status'] = 'error'
                return
            
            # Настраиваем параметры камеры
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Минимальный буфер
            cap.set(cv2.CAP_PROP_FPS, 30)  # 30 FPS
            
            self.active_streams[camera_id]['status'] = 'active'
            print(f"[OK] YouTube stream {camera_id} active")
            
            while self.active_streams[camera_id]['status'] == 'active':
                try:
                    ret, frame = cap.read()
                    if not ret:
                        print(f"[WARNING] Cannot get frame from YouTube stream {camera_id}")
                        time.sleep(1)
                        continue
                    
                    frame_count += 1
                    self.active_streams[camera_id]['frame_count'] = frame_count
                    
                    # Выполняем детекцию каждые N кадров
                    if frame_count % self.detection_interval == 0:
                        detections = self._process_frame_detection(camera_id, frame, user_id, db, Detection)
                        if detections:
                            detection_count += len(detections)
                            self.active_streams[camera_id]['detection_count'] = detection_count
                            print(f"[INFO] YouTube {camera_id}: detected {len(detections)} objects (total: {detection_count})")
                    
                    # Небольшая задержка для стабильности
                    time.sleep(0.1)
                    
                except Exception as e:
                    print(f"[ERROR] YouTube processing error {camera_id}: {e}")
                    time.sleep(2)
        
        except Exception as e:
            print(f"[ERROR] YouTube stream error {camera_id}: {e}")
            self.active_streams[camera_id]['status'] = 'error'
        
        finally:
            if cap:
                cap.release()
            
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
                # Фильтруем только людей и машины
                filtered_detections = []
                for detection in detections:
                    if detection['class_name'] in ['person', 'car', 'truck', 'bus', 'motorcycle', 'bicycle']:
                        filtered_detections.append(detection)
                
                if filtered_detections:
                    # Сохраняем детекции в базу данных (если доступны)
                    if db and Detection:
                        self._save_detections(camera_id, filtered_detections, user_id, frame, db, Detection)
                    
                    # Обновляем информацию о последней детекции
                    self.active_streams[camera_id]['last_detection'] = {
                        'timestamp': datetime.now(),
                        'count': len(filtered_detections),
                        'objects': [d['class_name'] for d in filtered_detections]
                    }
                    
                    print(f"[INFO] YouTube {camera_id}: found {len(filtered_detections)} relevant objects")
                    return filtered_detections
            
            return []
        
        except Exception as e:
            print(f"[ERROR] YouTube detection error {camera_id}: {e}")
            return []
    
    def _save_detections(self, camera_id, detections, user_id, frame, db, Detection):
        """Сохранение детекций в базу данных"""
        try:
            # Конвертируем кадр в base64 для сохранения
            frame_base64 = yolo_detector.image_to_base64(frame)
            
            for detection in detections:
                # Создаем запись детекции
                detection_record = Detection(
                    object_type=detection['class_name'],
                    confidence=detection['confidence'],
                    timestamp=detection['timestamp'],
                    image_url=frame_base64,
                    camera_id=camera_id
                )
                
                db.session.add(detection_record)
            
            db.session.commit()
            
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

# Глобальный экземпляр детектора YouTube стримов
youtube_stream_detector = YouTubeStreamDetector()
