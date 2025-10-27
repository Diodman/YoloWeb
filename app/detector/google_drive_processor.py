#!/usr/bin/env python3
"""
Google Drive Video Processor
Обработка видео из Google Drive для YOLO детекции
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
import os

class GoogleDriveProcessor:
    def __init__(self):
        self.active_streams = {}
        self.stream_threads = {}
        self.running = False
    
    def extract_file_id(self, drive_url):
        """Извлечение ID файла из Google Drive URL"""
        patterns = [
            r'drive\.google\.com/file/d/([^/]+)',
            r'drive\.google\.com/open\?id=([^&\n?#]+)',
            r'docs\.google\.com/file/d/([^/]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, drive_url)
            if match:
                return match.group(1)
        return None
    
    def get_direct_download_url(self, file_id):
        """Получение прямой ссылки для скачивания файла"""
        try:
            # Пробуем получить прямую ссылку
            direct_url = f"https://drive.google.com/uc?export=download&id={file_id}"
            
            # Делаем запрос для получения финальной ссылки
            response = requests.get(direct_url, allow_redirects=True, timeout=10)
            
            if response.status_code == 200:
                return response.url
            else:
                print(f"[ERROR] Cannot get direct download URL: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"[ERROR] Error getting direct download URL: {e}")
            return None
    
    def download_video_frame(self, file_id):
        """Скачивание кадра из видео"""
        try:
            # Получаем прямую ссылку
            direct_url = self.get_direct_download_url(file_id)
            if not direct_url:
                return None
            
            # Скачиваем первые несколько байт для проверки
            response = requests.get(direct_url, stream=True, timeout=10)
            
            if response.status_code == 200:
                # Читаем первые 1MB для анализа
                chunk_size = 1024 * 1024
                content = b''
                
                for chunk in response.iter_content(chunk_size=chunk_size):
                    content += chunk
                    if len(content) >= chunk_size:
                        break
                
                # Проверяем, что это видео файл
                if content.startswith(b'\x00\x00\x00') or b'mp4' in content[:1000].lower():
                    return direct_url
                else:
                    print(f"[ERROR] File is not a video: {file_id}")
                    return None
            else:
                print(f"[ERROR] Cannot download file: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"[ERROR] Error downloading video frame: {e}")
            return None
    
    def start_google_drive_detection(self, camera_id, drive_url, user_id, db=None, Detection=None):
        """Запуск детекции для Google Drive видео"""
        file_id = self.extract_file_id(drive_url)
        if not file_id:
            print(f"[ERROR] Cannot extract file ID from: {drive_url}")
            return False
        
        if camera_id in self.active_streams:
            print(f"[WARNING] Google Drive stream {camera_id} already active")
            return False
        
        try:
            # Получаем прямую ссылку
            direct_url = self.get_direct_download_url(file_id)
            if not direct_url:
                print(f"[ERROR] Cannot get direct download URL for file {file_id}")
                return False
            
            # Создаем поток для обработки Google Drive
            thread = threading.Thread(
                target=self._process_google_drive_stream,
                args=(camera_id, direct_url, file_id, user_id, db, Detection),
                daemon=True
            )
            
            self.active_streams[camera_id] = {
                'file_id': file_id,
                'url': drive_url,
                'direct_url': direct_url,
                'user_id': user_id,
                'status': 'starting',
                'last_detection': None,
                'frame_count': 0,
                'detection_count': 0
            }
            
            self.stream_threads[camera_id] = thread
            thread.start()
            
            print(f"[INFO] Starting Google Drive detection {camera_id}: {file_id}")
            return True
            
        except Exception as e:
            print(f"[ERROR] Google Drive start error {camera_id}: {e}")
            if camera_id in self.active_streams:
                del self.active_streams[camera_id]
            return False
    
    def stop_google_drive_detection(self, camera_id):
        """Остановка детекции Google Drive стрима"""
        if camera_id in self.active_streams:
            self.active_streams[camera_id]['status'] = 'stopping'
            print(f"[INFO] Stopping Google Drive stream {camera_id}")
            return True
        return False
    
    def _process_google_drive_stream(self, camera_id, direct_url, file_id, user_id, db=None, Detection=None):
        """Основной цикл обработки Google Drive стрима"""
        cap = None
        frame_count = 0
        detection_count = 0
        
        try:
            # Открываем видео поток
            cap = cv2.VideoCapture(direct_url)
            if not cap.isOpened():
                print(f"[ERROR] Cannot open Google Drive video {camera_id}: {direct_url}")
                self.active_streams[camera_id]['status'] = 'error'
                return
            
            # Настраиваем параметры
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            cap.set(cv2.CAP_PROP_FPS, 30)
            
            self.active_streams[camera_id]['status'] = 'active'
            print(f"[OK] Google Drive stream {camera_id} active")
            
            while self.active_streams[camera_id]['status'] == 'active':
                ret, frame = cap.read()
                if not ret:
                    print(f"[WARNING] Cannot read frame from Google Drive {camera_id}")
                    time.sleep(1)
                    continue
                
                frame_count += 1
                
                # Выполняем детекцию каждые 30 кадров
                if frame_count % 30 == 0:
                    detections = self._process_frame_detection(camera_id, frame, user_id, db, Detection)
                    if detections:
                        detection_count += len(detections)
                        self.active_streams[camera_id]['detection_count'] = detection_count
                        print(f"[INFO] Google Drive {camera_id}: total detections: {detection_count}")
                
                # Обновляем счетчик кадров
                self.active_streams[camera_id]['frame_count'] = frame_count
                
                # Небольшая задержка
                time.sleep(0.033)  # ~30 FPS
        
        except Exception as e:
            print(f"[ERROR] Google Drive processing error {camera_id}: {e}")
        finally:
            if cap:
                cap.release()
            if camera_id in self.active_streams:
                del self.active_streams[camera_id]
            print(f"[INFO] Google Drive processing stopped for {camera_id}")
    
    def _process_frame_detection(self, camera_id, frame, user_id, db=None, Detection=None):
        """Обработка детекции на кадре"""
        try:
            if not yolo_detector.is_initialized:
                print(f"[ERROR] YOLO detector not initialized")
                return []
            
            # Выполняем детекцию
            annotated_frame, detections = yolo_detector.detect_objects(frame)
            
            if detections:
                print(f"[INFO] Google Drive {camera_id}: Found {len(detections)} objects")
                
                # Сохраняем детекции в базу данных
                if db and Detection:
                    self._save_detections(camera_id, detections, user_id, frame, db, Detection)
                
                # Обновляем последнюю детекцию
                self.active_streams[camera_id]['last_detection'] = datetime.now()
                
                return detections
            
            return []
        
        except Exception as e:
            print(f"[ERROR] Google Drive detection error {camera_id}: {e}")
            return []
    
    def _save_detections(self, camera_id, detections, user_id, frame, db, Detection):
        """Сохранение детекций в базу данных"""
        try:
            from flask import current_app
            
            # Используем контекст приложения
            with current_app.app_context():
                # Конвертируем кадр в base64 для сохранения
                frame_base64 = yolo_detector.image_to_base64(frame)
                
                for detection in detections:
                    # Создаем запись детекции
                    detection_record = Detection(
                        object_type=detection['class_name'],
                        confidence=detection['confidence'],
                        timestamp=detection['timestamp'],
                        image_url=frame_base64,
                        camera_id=camera_id,
                        bbox_x1=detection.get('bbox', [0,0,0,0])[0],
                        bbox_y1=detection.get('bbox', [0,0,0,0])[1],
                        bbox_x2=detection.get('bbox', [0,0,0,0])[2],
                        bbox_y2=detection.get('bbox', [0,0,0,0])[3],
                        is_suspicious=detection.get('is_suspicious', False)
                    )
                    
                    db.session.add(detection_record)
                
                db.session.commit()
                print(f"[INFO] Saved {len(detections)} detections for Google Drive camera {camera_id}")
            
        except Exception as e:
            print(f"[ERROR] Google Drive detection save error: {e}")
            try:
                db.session.rollback()
            except:
                pass
    
    def get_stream_status(self, camera_id):
        """Получение статуса Google Drive стрима"""
        if camera_id in self.active_streams:
            return self.active_streams[camera_id]
        return None
    
    def get_all_active_streams(self):
        """Получение списка всех активных Google Drive стримов"""
        return self.active_streams.copy()
    
    def stop_all_streams(self):
        """Остановка всех активных Google Drive стримов"""
        for camera_id in list(self.active_streams.keys()):
            self.stop_google_drive_detection(camera_id)
        
        # Ждем завершения всех потоков
        for thread in self.stream_threads.values():
            if thread.is_alive():
                thread.join(timeout=5)
        
        print("[INFO] All Google Drive streams stopped")

# Глобальный экземпляр процессора Google Drive
google_drive_processor = GoogleDriveProcessor()


