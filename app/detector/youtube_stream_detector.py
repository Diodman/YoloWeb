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
import json
from app.detector.hybrid_detector import hybrid_detector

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
    
    def start_youtube_detection(self, camera_id, youtube_url, user_id, db=None, Detection=None, app_context=None):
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
            
            # Получаем контекст приложения для передачи в поток (если не передан)
            if app_context is None:
                try:
                    from flask import has_app_context, current_app
                    if has_app_context():
                        app_context = current_app.app_context()
                        print(f"[DEBUG] Created app_context from current_app for camera {camera_id}")
                except Exception as e:
                    print(f"[DEBUG] Cannot get app_context from current_app: {e}")
                    app_context = None
            else:
                print(f"[DEBUG] Using provided app_context for camera {camera_id}")
            
            # Создаем поток для обработки YouTube
            thread = threading.Thread(
                target=self._process_youtube_stream,
                args=(camera_id, stream_url, video_id, user_id, db, Detection, app_context),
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
                'detection_count': 0,
                'db': db,  # Сохраняем ссылки на БД
                'Detection': Detection,
                'app_context': app_context
            }
            
            print(f"[DEBUG] Saved db and Detection for camera {camera_id}: db={db is not None}, Detection={Detection is not None}, app_context={app_context is not None}")
            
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
    
    def _process_youtube_stream(self, camera_id, stream_url, video_id, user_id, db=None, Detection=None, app_context=None):
        """Основной цикл обработки YouTube стрима"""
        cap = None
        frame_count = 0
        detection_count = 0
        consecutive_failures = 0
        
        try:
            # Открываем видеопоток
            cap = cv2.VideoCapture(stream_url)
            if not cap.isOpened():
                print(f"[ERROR] Cannot open YouTube stream {camera_id}: {stream_url}")
                self.active_streams[camera_id]['status'] = 'error'
                return
            
            # Настраиваем параметры камеры для лучшей производительности
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Минимальный буфер
            cap.set(cv2.CAP_PROP_FPS, 30)  # 30 FPS
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)  # Устанавливаем разрешение
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            
            # Убеждаемся, что db и Detection сохранены в active_streams
            if camera_id in self.active_streams:
                if 'db' not in self.active_streams[camera_id] or self.active_streams[camera_id]['db'] is None:
                    self.active_streams[camera_id]['db'] = db
                    print(f"[INFO] Restored db for camera {camera_id}")
                if 'Detection' not in self.active_streams[camera_id] or self.active_streams[camera_id]['Detection'] is None:
                    self.active_streams[camera_id]['Detection'] = Detection
                    print(f"[INFO] Restored Detection for camera {camera_id}")
            
            self.active_streams[camera_id]['status'] = 'active'
            print(f"[OK] YouTube stream {camera_id} active")
            print(f"[INFO] Camera {camera_id} stream info: db={db is not None}, Detection={Detection is not None}, app_context={app_context is not None}")
            
            while self.active_streams[camera_id]['status'] == 'active':
                try:
                    ret, frame = cap.read()
                    if not ret:
                        consecutive_failures += 1
                        print(f"[WARNING] Cannot get frame from YouTube stream {camera_id} (failures: {consecutive_failures})")
                        
                        if consecutive_failures > 10:
                            print(f"[ERROR] Too many consecutive failures for YouTube stream {camera_id}")
                            break
                        
                        time.sleep(2)
                        continue
                    
                    # Сбрасываем счетчик неудач при успешном чтении
                    consecutive_failures = 0
                    frame_count += 1
                    self.active_streams[camera_id]['frame_count'] = frame_count
                    
                    # Выполняем детекцию каждые N кадров (уменьшили интервал для более частой детекции)
                    if frame_count % max(1, self.detection_interval // 2) == 0:
                        # Получаем актуальные db и Detection из stream_info (они могут быть обновлены)
                        stream_info = self.active_streams.get(camera_id, {})
                        current_db = stream_info.get('db', db)
                        current_Detection = stream_info.get('Detection', Detection)
                        current_app_context = stream_info.get('app_context', app_context)
                        
                        # Используем контекст приложения для работы с БД
                        if current_app_context:
                            with current_app_context:
                                detections = self._process_frame_detection(camera_id, frame, user_id, current_db, current_Detection)
                        else:
                            # Fallback - создаем новый контекст если не передан
                            try:
                                from flask import current_app
                                with current_app.app_context():
                                    detections = self._process_frame_detection(camera_id, frame, user_id, current_db, current_Detection)
                            except RuntimeError:
                                from app import create_app
                                app = create_app()
                                with app.app_context():
                                    detections = self._process_frame_detection(camera_id, frame, user_id, current_db, current_Detection)
                        
                        if detections:
                            detection_count += len(detections)
                            self.active_streams[camera_id]['detection_count'] = detection_count
                            print(f"[INFO] YouTube {camera_id}: detected {len(detections)} objects (total: {detection_count})")
                        else:
                            # Логируем когда не найдено объектов для отладки
                            if frame_count % 30 == 0:  # Каждые 30 кадров
                                print(f"[DEBUG] YouTube {camera_id}: no objects detected in frame {frame_count}")
                    
                    # Небольшая задержка для стабильности
                    time.sleep(0.05)  # Уменьшили задержку для более быстрой обработки
                    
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
            annotated_frame, detections = hybrid_detector.detect_objects(frame)
            
            if detections:
                # Фильтруем только людей и машины с более низким порогом для людей
                filtered_detections = []
                for detection in detections:
                    class_name = detection['class_name'].lower()
                    confidence = float(detection['confidence'])  # Убеждаемся, что это число
                    
                    # Для людей используем более низкий порог уверенности
                    if class_name == 'person' and confidence >= 0.15:
                        filtered_detections.append(detection)
                    # Для транспорта используем стандартный порог
                    elif class_name in ['car', 'truck', 'bus', 'motorcycle', 'bicycle'] and confidence >= 0.25:
                        filtered_detections.append(detection)
                
                if filtered_detections:
                    # Сохраняем детекции в базу данных (если доступны)
                    stream_info = self.active_streams.get(camera_id, {})
                    db = stream_info.get('db')
                    Detection = stream_info.get('Detection')
                    
                    # ВАЖНО: Всегда логируем, даже если DEBUG отключен
                    print(f"[INFO] Stream info for camera {camera_id}: db={db is not None}, Detection={Detection is not None}")
                    print(f"[INFO] Stream info keys: {list(stream_info.keys())}")
                    
                    if db and Detection:
                        try:
                            print(f"[INFO] Saving {len(filtered_detections)} detections to database for camera {camera_id}")
                            self._save_detections(camera_id, filtered_detections, user_id, frame, db, Detection)
                            print(f"[INFO] Successfully saved {len(filtered_detections)} detections for camera {camera_id}")
                        except Exception as e:
                            print(f"[ERROR] Cannot save detections to database: {e}")
                            import traceback
                            traceback.print_exc()
                            # Продолжаем работу без сохранения в БД
                    else:
                        print(f"[ERROR] db or Detection is None for camera {camera_id}! db={db}, Detection={Detection}")
                        print(f"[ERROR] Cannot save {len(filtered_detections)} detections - database objects not available!")
                    
                    # Обновляем информацию о последней детекции
                    self.active_streams[camera_id]['last_detection'] = {
                        'timestamp': datetime.now(),
                        'count': len(filtered_detections),
                        'objects': [d['class_name'] for d in filtered_detections],
                        'confidences': [d['confidence'] for d in filtered_detections]
                    }
                    
                    # Обновляем счетчик детекций
                    self.active_streams[camera_id]['detection_count'] = self.active_streams[camera_id].get('detection_count', 0) + len(filtered_detections)
                    
                    # Проверяем, нужно ли сохранить изображение (каждые 5 минут)
                    self._check_and_save_image(camera_id, frame, filtered_detections, user_id)
                    
                    print(f"[INFO] YouTube {camera_id}: found {len(filtered_detections)} relevant objects: {[d['class_name'] for d in filtered_detections]}")
                    return filtered_detections
                else:
                    print(f"[DEBUG] YouTube {camera_id}: detected {len(detections)} objects but none passed filtering")
            else:
                # Логируем для отладки
                if hasattr(self, '_debug_counter'):
                    self._debug_counter += 1
                else:
                    self._debug_counter = 1
                
                if self._debug_counter % 50 == 0:  # Каждые 50 попыток
                    print(f"[DEBUG] YouTube {camera_id}: no detections in {self._debug_counter} attempts")
            
            return []
        
        except Exception as e:
            print(f"[ERROR] YouTube detection error {camera_id}: {e}")
            return []
    
    def _save_detections(self, camera_id, detections, user_id, frame, db, Detection):
        """Сохранение детекций в базу данных"""
        try:
            from flask import current_app
            import traceback
            
            print(f"[DEBUG] _save_detections called for camera {camera_id} with {len(detections)} detections")
            
            # Получаем app_context из stream_info если он сохранен
            stream_info = self.active_streams.get(camera_id, {})
            app_context = stream_info.get('app_context')
            
            print(f"[DEBUG] app_context available: {app_context is not None}")
            
            # Используем контекст приложения
            if app_context:
                print(f"[DEBUG] Using saved app_context for camera {camera_id}")
                with app_context:
                    self._do_save_detections(camera_id, detections, user_id, frame, db, Detection)
            else:
                # Fallback на current_app (может не работать в потоке)
                try:
                    print(f"[DEBUG] Trying to use current_app.app_context() for camera {camera_id}")
                    with current_app.app_context():
                        self._do_save_detections(camera_id, detections, user_id, frame, db, Detection)
                except RuntimeError as e:
                    print(f"[DEBUG] current_app failed, creating new app context: {e}")
                    # Если нет активного контекста, создаем новый из app
                    from app import create_app
                    app = create_app()
                    with app.app_context():
                        self._do_save_detections(camera_id, detections, user_id, frame, db, Detection)
            
        except Exception as e:
            print(f"[ERROR] YouTube detection save error: {e}")
            import traceback
            traceback.print_exc()
            try:
                if db:
                    db.session.rollback()
            except Exception as rollback_error:
                print(f"[ERROR] Rollback error: {rollback_error}")
    
    def _do_save_detections(self, camera_id, detections, user_id, frame, db, Detection):
        """Фактическое сохранение детекций в контексте приложения"""
        try:
            print(f"[DEBUG] _do_save_detections: saving {len(detections)} detections for camera {camera_id}")
            # Сохраняем только координаты, тип, время, дату, камеру и id (без изображений)
            for i, detection in enumerate(detections):
                bbox = detection.get('bbox', [0, 0, 0, 0])
                # Создаем запись детекции
                detection_record = Detection(
                    object_type=detection['class_name'],
                    confidence=float(detection['confidence']),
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
                if (i + 1) % 10 == 0:
                    print(f"[DEBUG] Added {i + 1}/{len(detections)} detection records to session")
            
            print(f"[DEBUG] Committing {len(detections)} detections to database...")
            db.session.commit()
            print(f"[INFO] Successfully saved {len(detections)} detections for camera {camera_id} (coordinates only)")
        except Exception as e:
            print(f"[ERROR] Error in _do_save_detections: {e}")
            import traceback
            traceback.print_exc()
            raise
    def _check_and_save_image(self, camera_id, frame, detections, user_id):
        """Проверка и сохранение изображения каждые 5 минут"""
        current_time = datetime.now()
        last_save = self.active_streams[camera_id].get('last_save_time')
        
        # Проверяем, прошло ли 5 минут с последнего сохранения
        if last_save is None or (current_time - last_save).total_seconds() >= 300:  # 5 минут
            if detections:
                self._save_image_with_detections(camera_id, frame, detections, user_id)
                self.active_streams[camera_id]['last_save_time'] = current_time
    
    def _save_image_with_detections(self, camera_id, frame, detections, user_id):
        """Сохранение изображения с выделенными объектами"""
        try:
            from flask import current_app
            from models import SavedImage
            
            # Используем контекст приложения
            with current_app.app_context():
                # Создаем папку для сохранения изображений
                images_dir = 'static/saved_images'
                os.makedirs(images_dir, exist_ok=True)
                
                # Генерируем имя файла
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"youtube_camera_{camera_id}_{timestamp}.jpg"
                filepath = os.path.join(images_dir, filename)
                
                # Сохраняем изображение
                cv2.imwrite(filepath, frame)
                
                # Подсчитываем объекты
                person_count = sum(1 for d in detections if d['class_name'] == 'person')
                vehicle_count = sum(1 for d in detections if d['class_name'] in ['car', 'truck', 'bus', 'motorcycle', 'bicycle'])
                total_objects = len(detections)
                
                # Проверяем на подозрительность
                is_suspicious = any(float(d['confidence']) > 0.8 for d in detections)
                
                # Создаем запись в базе данных
                saved_image = SavedImage(
                    camera_id=camera_id,
                    image_path=filepath,
                    timestamp=datetime.now(),
                    person_count=person_count,
                    vehicle_count=vehicle_count,
                    total_objects=total_objects,
                    is_suspicious=is_suspicious,
                    detection_ids=json.dumps([d.get('id', 0) for d in detections]),
                    object_types=json.dumps([d['class_name'] for d in detections])
                )
                
                # Получаем ссылки на БД из активного стрима
                stream_info = self.active_streams.get(camera_id, {})
                db = stream_info.get('db')
                
                if db:
                    db.session.add(saved_image)
                    db.session.commit()
                    print(f"[INFO] Saved image for YouTube camera {camera_id}: {filename}")
                else:
                    print(f"[WARNING] Cannot save image to database - no DB context")
                
        except Exception as e:
            print(f"[ERROR] YouTube image save error: {e}")
            try:
                if 'db' in locals():
                    db.session.rollback()
            except:
                pass
    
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
