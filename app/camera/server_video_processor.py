"""
Серверный модуль для обработки видео с YOLO
Обрабатывает видеопотоки, сохраняет фото каждые 5 минут и создает предупреждения
"""

import cv2
import numpy as np
from ultralytics import YOLO
import torch
from datetime import datetime, timedelta
import os
import json
import threading
import time
from PIL import Image
import base64
from io import BytesIO
from app.models import db, Detection, SavedImage, Alert, Camera
from app.detector.yolo_detector import YOLODetector
from app.camera.rtsp_handler import open_video_stream, is_rtsp_url, is_tcp_url, reconnect_stream

class ServerVideoProcessor:
    def __init__(self, model_path='yolov8s.pt', confidence_threshold=0.25):
        """
        Инициализация серверного процессора видео
        
        Args:
            model_path (str): Путь к YOLO модели
            confidence_threshold (float): Порог уверенности для детекции
        """
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.is_initialized = False
        
        # Словарь для хранения активных потоков
        self.active_streams = {}
        self.last_save_times = {}  # Время последнего сохранения для каждой камеры
        
        # Статистика обнаружений для каждой камеры
        self.detection_stats = {}
        
        # Буфер для последних обработанных кадров (для MJPEG стрима)
        self.frame_buffers = {}  # camera_id -> {'frame': numpy array, 'timestamp': datetime}
        
        # Настройки сохранения
        self.save_interval = 300  # 5 минут в секундах
        self.suspicious_threshold = 0.8  # Порог для подозрительных детекций
        
        # Создаем папку для сохранения изображений
        self.images_dir = 'static/saved_images'
        os.makedirs(self.images_dir, exist_ok=True)
        
        self._load_model()
    
    def _load_model(self):
        """Загрузка YOLO модели"""
        try:
            print("[INFO] Loading YOLOv8s model for server processing...")
            
            # Проверяем наличие локальной модели в папке model/
            model_paths = [
                os.path.join('model', 'yolov8s.pt'),
                'model/yolov8s.pt',
                'yolov8s.pt'
            ]
            
            model_loaded = False
            for path in model_paths:
                if os.path.exists(path):
                    self.model = YOLO(path)
                    self.model_path = path
                    model_loaded = True
                    break
            
            if not model_loaded:
                # Автоматически загружаем предобученную модель YOLOv8s
                self.model = YOLO('yolov8s.pt')
                self.model_path = 'yolov8s.pt'
            
            print(f"[OK] YOLO model loaded: {self.model_path}")
            print(f"[INFO] Device: {self.device}")
            self.is_initialized = True
        except Exception as e:
            print(f"[ERROR] Model loading error: {e}")
            # Fallback на YOLOv8n
            try:
                print("[INFO] Fallback to YOLOv8n model")
                fallback_paths = [
                    os.path.join('model', 'yolov8n.pt'),
                    'model/yolov8n.pt',
                    'yolov8n.pt'
                ]
                for path in fallback_paths:
                    if os.path.exists(path):
                        self.model = YOLO(path)
                        self.model_path = path
                        break
                else:
                    self.model = YOLO('yolov8n.pt')
                    self.model_path = 'yolov8n.pt'
                self.is_initialized = True
                print(f"[OK] Fallback model loaded: {self.model_path}")
            except Exception as e2:
                print(f"[ERROR] Fallback model loading error: {e2}")
                self.is_initialized = False
    
    def start_video_processing(self, camera_id, camera_url, user_id, app=None):
        """
        Запуск обработки видеопотока
        
        Args:
            camera_id (int): ID камеры
            camera_url (str): URL видеопотока
            user_id (int): ID пользователя
            app: Объект Flask приложения для создания контекста
        """
        if not self.is_initialized:
            print("[ERROR] YOLO model not initialized")
            return False
        
        if camera_id in self.active_streams:
            print(f"[WARNING] Camera {camera_id} is already processing")
            return False
        
        # Инициализируем буфер кадров заранее (чтобы избежать "waiting for frames")
        if camera_id not in self.frame_buffers:
            # Создаем placeholder кадр
            import numpy as np
            placeholder = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(placeholder, 'Initializing stream...', (50, 240),
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            self.frame_buffers[camera_id] = {
                'frame': placeholder,
                'timestamp': datetime.now()
            }
        
        import sys
        print(f"[SERVER_PROCESSOR] Preparing to start video processing thread for camera {camera_id}")
        sys.stdout.flush()
        print(f"[SERVER_PROCESSOR] Camera URL: {camera_url}")
        sys.stdout.flush()
        
        # Запускаем обработку в отдельном потоке
        thread = threading.Thread(
            target=self._process_video_stream,
            args=(camera_id, camera_url, user_id, app),
            daemon=True
        )
        
        print(f"[SERVER_PROCESSOR] Starting thread for camera {camera_id}...")
        sys.stdout.flush()
        thread.start()
        print(f"[SERVER_PROCESSOR] Thread started for camera {camera_id}, thread ID: {thread.ident}")
        sys.stdout.flush()
        
        self.active_streams[camera_id] = {
            'thread': thread,
            'status': 'running',
            'start_time': datetime.now(),
            'detection_count': 0,
            'last_detection': None,
            'camera_url': camera_url  # Сохраняем URL для фильтрации детекций
        }
        
        # Инициализируем статистику для камеры
        self.detection_stats[camera_id] = {
            'total_detections': 0,
            'people_count': 0,
            'vehicles_count': 0,
            'other_objects': 0,
            'detection_types': {},
            'last_update': datetime.now()
        }
        
        print(f"[SERVER_PROCESSOR] [OK] Started video processing for camera {camera_id}")
        return True
    
    def stop_video_processing(self, camera_id):
        """Остановка обработки видеопотока"""
        if camera_id in self.active_streams:
            self.active_streams[camera_id]['status'] = 'stopping'
            print(f"[INFO] Stopping video processing for camera {camera_id}")
            # Очищаем буфер кадра
            if camera_id in self.frame_buffers:
                del self.frame_buffers[camera_id]
            return True
        return False
    
    def get_latest_frame(self, camera_id):
        """Получение последнего обработанного кадра для стрима"""
        if camera_id in self.frame_buffers:
            return self.frame_buffers[camera_id]['frame']
        return None
    
    def _process_video_stream(self, camera_id, camera_url, user_id, app=None):
        """Основной цикл обработки видеопотока"""
        import sys
        print(f"[SERVER_PROCESSOR] Starting video processing thread for camera {camera_id}")
        sys.stdout.flush()
        print(f"[SERVER_PROCESSOR] Camera URL: {camera_url}")
        sys.stdout.flush()
        print(f"[SERVER_PROCESSOR] User ID: {user_id}")
        sys.stdout.flush()
        
        cap = None
        consecutive_errors = 0
        max_consecutive_errors = 10  # Максимум ошибок подряд перед переподключением
        
        try:
            # Проверяем тип URL
            is_google_drive = 'drive.google.com' in camera_url or 'docs.google.com' in camera_url
            is_youtube = 'youtube.com' in camera_url or 'youtu.be' in camera_url
            is_hls = '.m3u8' in str(camera_url)
            is_tcp = is_tcp_url(camera_url)
            is_rtsp = is_rtsp_url(camera_url)
            
            import sys
            print(f"[SERVER_PROCESSOR] Stream type detection: RTSP={is_rtsp}, TCP={is_tcp}, HLS={is_hls}, YouTube={is_youtube}, GoogleDrive={is_google_drive}")
            sys.stdout.flush()
            
            if is_google_drive:
                # Для Google Drive используем специальный процессор
                from google_drive_processor import google_drive_processor
                google_drive_processor.start_google_drive_detection(camera_id, camera_url, user_id, db, Detection)
                return
            elif is_youtube:
                # Для YouTube используем специальный процессор
                from youtube_processor import youtube_processor
                youtube_processor.start_youtube_detection(camera_id, camera_url, user_id, db, Detection)
                return
            elif is_hls:
                # HLS потоки не поддерживаются напрямую OpenCV для обработки
                # Но можно попробовать использовать ffmpeg для конвертации
                print(f"[WARNING] HLS поток обнаружен: {camera_url}")
                print(f"[INFO] OpenCV может не поддерживать HLS напрямую. Попытка открытия через ffmpeg backend...")
                # Пробуем открыть через ffmpeg backend
                cap = cv2.VideoCapture(camera_url, cv2.CAP_FFMPEG)
                if not cap or not cap.isOpened():
                    print(f"[ERROR] Не удалось открыть HLS поток для обработки. HLS потоки лучше просматривать в браузере.")
                    if camera_id in self.active_streams:
                        self.active_streams[camera_id]['status'] = 'error'
                    return
                # Продолжаем обработку, если удалось открыть - переходим к основному циклу
            else:
                # Для RTSP, TCP и других потоков используем универсальную функцию
                if is_rtsp:
                    # RTSP поток
                    print(f"[SERVER_PROCESSOR] Opening RTSP stream for camera {camera_id}: {camera_url}")
                    cap = open_video_stream(camera_url)
                    print(f"[SERVER_PROCESSOR] RTSP stream open result: cap={cap}, isOpened={cap.isOpened() if cap else False}")
                elif is_tcp:
                    # TCP поток (MPEG-TS через TCP)
                    print(f"[SERVER_PROCESSOR] Opening TCP stream for camera {camera_id}: {camera_url}")
                    cap = open_video_stream(camera_url)
                    print(f"[SERVER_PROCESSOR] TCP stream open result: cap={cap}, isOpened={cap.isOpened() if cap else False}")
                elif isinstance(camera_url, int) or (isinstance(camera_url, str) and camera_url.isdigit()):
                    # Веб-камера
                    cap = open_video_stream(camera_url)
                else:
                    # Локальные файлы или HTTP потоки
                    resolved_path = camera_url
                    try:
                        from pathlib import Path
                        # Абсолютный корень проекта: app/camera/.. -> app/.. -> корень
                        project_root = Path(__file__).resolve().parents[2]
                        video_dir = project_root / 'video'

                        print(f"[DEBUG] Processing path: {camera_url}")
                        print(f"[DEBUG] Project root: {project_root}")
                        print(f"[DEBUG] Video dir: {video_dir}")

                        # Если передан относительный путь с префиксом video/ или просто имя файла, строим абсолютный путь
                        url_path = Path(camera_url)
                        if not (str(camera_url).startswith('rtsp://') or str(camera_url).startswith('http://') or str(camera_url).startswith('https://')):
                            if url_path.is_absolute():
                                candidate = url_path
                                print(f"[DEBUG] Absolute path: {candidate}")
                            else:
                                # Если указано с префиксом video/, извлекаем имя файла
                                if url_path.parts and url_path.parts[0] == 'video':
                                    filename = url_path.name
                                else:
                                    filename = str(url_path)
                                candidate = video_dir / filename
                                print(f"[DEBUG] Resolved filename: {filename}, candidate: {candidate}")

                            # Если файл существует, используем его
                            if candidate.exists() and candidate.is_file():
                                resolved_path = str(candidate)
                                print(f"[INFO] Using resolved path: {resolved_path}")
                            else:
                                print(f"[WARNING] File not found: {candidate}")
                    except Exception as e:
                        print(f"[ERROR] Path resolution error: {e}")
                        import traceback
                        traceback.print_exc()
                        # На случай проблем с разрешением пути, пробуем открыть как есть
                        resolved_path = camera_url

                    print(f"[INFO] Opening video: {resolved_path}")
                    cap = open_video_stream(resolved_path)
            
            # Проверяем, что поток открыт (для всех типов потоков)
            if not cap or not cap.isOpened():
                print(f"[SERVER_PROCESSOR] [ERROR] Cannot open video stream: {camera_url}")
                print(f"[SERVER_PROCESSOR] [ERROR] Resolved path was: {resolved_path if 'resolved_path' in locals() else 'N/A'}")
                print(f"[SERVER_PROCESSOR] [ERROR] cap object: {cap}")
                # Очищаем буфер и обновляем статус
                if camera_id in self.active_streams:
                    self.active_streams[camera_id]['status'] = 'error'
                # Удаляем placeholder кадр
                if camera_id in self.frame_buffers:
                    del self.frame_buffers[camera_id]
                return
            
            print(f"[INFO] Video stream opened for camera {camera_id}: {resolved_path if 'resolved_path' in locals() else camera_url}")
            
            # Для RTSP потоков добавляем задержку и пропускаем первые кадры для стабилизации
            if is_rtsp_url(camera_url):
                print(f"[INFO] Waiting for RTSP stream to stabilize...")
                time.sleep(2)  # Даем потоку время на инициализацию
                # Пропускаем первые несколько кадров (могут быть пустыми или поврежденными)
                for i in range(5):
                    ret, frame = cap.read()
                    if ret and frame is not None:
                        print(f"[INFO] Skipped initial frame {i+1}/5")
                    else:
                        print(f"[WARNING] Initial frame {i+1}/5 was empty")
                    time.sleep(0.1)
                print(f"[INFO] RTSP stream stabilized, starting processing")
            
            # Получаем информацию о видео
            try:
                fps = cap.get(cv2.CAP_PROP_FPS)
                frame_count_total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                print(f"[INFO] Video info: FPS={fps}, Resolution={width}x{height}, Total frames={frame_count_total if frame_count_total > 0 else 'N/A (stream)'}")
            except Exception as e:
                print(f"[INFO] Video info: не удалось получить информацию о потоке: {e}")
            
            frame_count = 0
            
            # Гарантируем доступ к базе данных из фонового потока
            # Контекст приложения должен быть передан при запуске обработки
            if app is None:
                # Пытаемся получить контекст из current_app
                try:
                    from flask import current_app
                    app = current_app._get_current_object()
                except RuntimeError as e:
                    print(f"[SERVER_PROCESSOR] [ERROR] Cannot get app context for camera {camera_id}: {e}")
                    print(f"[SERVER_PROCESSOR] [ERROR] Server video processing requires app context. Stopping processing.")
                    if camera_id in self.active_streams:
                        self.active_streams[camera_id]['status'] = 'error'
                    # Удаляем буфер кадра при ошибке
                    if camera_id in self.frame_buffers:
                        del self.frame_buffers[camera_id]
                    return
            
            # Создаем контекст приложения для работы с БД
            app_context = app.app_context()
            app_context.push()
            
            try:
                while self.active_streams.get(camera_id, {}).get('status') == 'running':
                    ret, frame = cap.read()
                    if not ret or frame is None:
                        consecutive_errors += 1
                        print(f"[WARNING] Cannot read frame from camera {camera_id} (ошибка {consecutive_errors}/{max_consecutive_errors})")
                        
                        # Для RTSP и TCP потоков пытаемся переподключиться
                        if consecutive_errors >= max_consecutive_errors:
                            if is_rtsp_url(camera_url) or is_tcp:
                                stream_type = "RTSP" if is_rtsp_url(camera_url) else "TCP"
                                print(f"[INFO] Переподключение к {stream_type} потоку {camera_id}")
                                cap = reconnect_stream(cap, camera_url)
                                if cap and cap.isOpened():
                                    consecutive_errors = 0
                                    print(f"[OK] Переподключение успешно для камеры {camera_id}")
                                    continue
                                else:
                                    print(f"[ERROR] Не удалось переподключиться к камере {camera_id}")
                                    break
                            else:
                                # Для других типов потоков просто ждем
                                time.sleep(1)
                                if consecutive_errors >= max_consecutive_errors * 2:
                                    break
                        else:
                            time.sleep(0.5)
                        continue
                    
                    # Сбрасываем счетчик ошибок при успешном чтении
                    consecutive_errors = 0
                    
                    frame_count += 1
                    
                    # Логируем первый успешный кадр
                    if frame_count == 1:
                        print(f"[OK] First frame successfully read from camera {camera_id}, size: {frame.shape}")
                    
                    # Обрабатываем каждый кадр для стрима с детекциями
                    # Небольшая задержка для снижения нагрузки (10 FPS)
                    self._process_frame(camera_id, frame, user_id)
                    time.sleep(0.1)  # ~10 FPS для обработки
            finally:
                # Закрываем контекст приложения
                app_context.pop()
        
        except Exception as e:
            print(f"[SERVER_PROCESSOR] [ERROR] Video processing error for camera {camera_id}: {e}")
            import traceback
            traceback.print_exc()
            # Обновляем статус на ошибку
            if camera_id in self.active_streams:
                self.active_streams[camera_id]['status'] = 'error'
            # Удаляем буфер кадра при ошибке
            if camera_id in self.frame_buffers:
                del self.frame_buffers[camera_id]
        finally:
            if cap:
                cap.release()
            if camera_id in self.active_streams:
                del self.active_streams[camera_id]
            # Очищаем буфер кадра при остановке
            if camera_id in self.frame_buffers:
                del self.frame_buffers[camera_id]
            print(f"[INFO] Video processing stopped for camera {camera_id}")
    
    def _process_frame(self, camera_id, frame, user_id):
        """Обработка отдельного кадра"""
        try:
            # Создаем копию кадра для аннотации
            annotated_frame = frame.copy()
            
            # Проверяем, является ли камера TCP или RTSP для фильтрации детекций
            camera_url = self.active_streams.get(camera_id, {}).get('camera_url', '')
            is_tcp = is_tcp_url(camera_url)
            is_rtsp = is_rtsp_url(camera_url)
            
            # Для TCP и RTSP камер фильтруем только людей и транспорт
            filter_classes = is_tcp or is_rtsp
            allowed_classes = ['person', 'car', 'truck', 'bus', 'motorcycle', 'bicycle', 'train', 'boat', 'airplane'] if filter_classes else None
            
            # Выполняем детекцию
            results = self.model(frame, conf=self.confidence_threshold)
            
            detections = []
            person_detections = []
            
            if results and len(results) > 0:
                result = results[0]
                
                if result.boxes is not None:
                    boxes = result.boxes.xyxy.cpu().numpy()
                    confidences = result.boxes.conf.cpu().numpy()
                    class_ids = result.boxes.cls.cpu().numpy().astype(int)
                    
                    vehicle_classes = ['car', 'truck', 'bus', 'motorcycle', 'bicycle', 'train', 'boat', 'airplane']
                    
                    # Цвета для разных типов объектов
                    colors = {
                        'person': (0, 255, 0),      # Зеленый для людей
                        'car': (255, 0, 0),          # Синий для машин
                        'truck': (255, 0, 0),
                        'bus': (255, 0, 0),
                        'motorcycle': (255, 0, 0),
                        'bicycle': (255, 0, 0),
                    }
                    
                    for i, (box, conf, class_id) in enumerate(zip(boxes, confidences, class_ids)):
                        if conf >= self.confidence_threshold:
                            x1, y1, x2, y2 = box.astype(int)
                            class_name = self._get_class_name(class_id)
                            
                            # Фильтруем детекции для TCP и RTSP камер - только люди и транспорт
                            if filter_classes and class_name.lower() not in allowed_classes:
                                continue  # Пропускаем объекты, которые не люди и не транспорт
                            
                            # Пропускаем отрисовку боксов для людей, но сохраняем детекцию
                            skip_drawing = (class_name.lower() == 'person')
                            
                            if not skip_drawing:
                                # Рисуем bounding box на аннотированном кадре
                                color = colors.get(class_name, (0, 255, 255))  # Желтый для других
                                cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                                
                                # Добавляем текст с классом и уверенностью
                                label = f"{class_name}: {conf:.2f}"
                                label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
                                cv2.rectangle(annotated_frame, (x1, y1 - label_size[1] - 10), 
                                            (x1 + label_size[0], y1), color, -1)
                                cv2.putText(annotated_frame, label, (x1, y1 - 5),
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                            
                            # Сохраняем детекцию в базу данных (только координаты, тип, время, дату, камеру и id)
                            detection = Detection(
                                object_type=class_name,
                                confidence=float(conf),
                                camera_id=camera_id,
                                timestamp=datetime.now(),
                                image_url=None,  # Не сохраняем изображение
                                bbox_x1=int(x1),
                                bbox_y1=int(y1),
                                bbox_x2=int(x2),
                                bbox_y2=int(y2),
                                is_suspicious=conf >= self.suspicious_threshold
                            )
                            
                            db.session.add(detection)
                            db.session.commit()
                            
                            detections.append(detection)
                            
                            # Обновляем статистику
                            self._update_detection_stats(camera_id, class_name)
                            
                            # Если это человек, добавляем в список
                            if class_name == 'person':
                                person_detections.append(detection)
            
            # Сохраняем обработанный кадр в буфер (всегда, даже если детекций нет)
            self.frame_buffers[camera_id] = {
                'frame': annotated_frame,
                'timestamp': datetime.now()
            }
            
            # Обновляем статистику
            if camera_id in self.active_streams:
                self.active_streams[camera_id]['detection_count'] += len(detections)
                self.active_streams[camera_id]['last_detection'] = datetime.now()
            
            # Проверяем, нужно ли сохранить фото
            if detections:
                self._check_and_save_image(camera_id, frame, detections, user_id)
            
            # Проверяем на подозрительную активность
            if person_detections:
                self._check_suspicious_activity(camera_id, person_detections, user_id)
        
        except Exception as e:
            print(f"[ERROR] Frame processing error: {e}")
            import traceback
            traceback.print_exc()
    
    def _get_class_name(self, class_id):
        """Получение имени класса по ID"""
        class_names = [
            'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus', 'train', 'truck'
        ]
        
        if class_id < len(class_names):
            return class_names[class_id]
        return f"class_{class_id}"
    
    def _update_detection_stats(self, camera_id, class_name):
        """Обновление статистики обнаружений для камеры"""
        if camera_id not in self.detection_stats:
            self.detection_stats[camera_id] = {
                'total_detections': 0,
                'people_count': 0,
                'vehicles_count': 0,
                'other_objects': 0,
                'detection_types': {},
                'last_update': datetime.now()
            }
        
        stats = self.detection_stats[camera_id]
        stats['total_detections'] += 1
        stats['last_update'] = datetime.now()
        
        class_name_lower = class_name.lower()
        vehicle_classes = ['car', 'truck', 'bus', 'motorcycle', 'bicycle', 'train', 'boat', 'airplane']
        
        if class_name_lower == 'person':
            stats['people_count'] += 1
        elif class_name_lower in vehicle_classes:
            stats['vehicles_count'] += 1
        else:
            stats['other_objects'] += 1
        
        # Подсчет по типам
        if class_name not in stats['detection_types']:
            stats['detection_types'][class_name] = 0
        stats['detection_types'][class_name] += 1
    
    def _check_and_save_image(self, camera_id, frame, detections, user_id):
        """Проверка и сохранение изображения каждые 5 минут"""
        current_time = datetime.now()
        last_save = self.last_save_times.get(camera_id)
        
        # Проверяем, прошло ли 5 минут с последнего сохранения
        if last_save is None or (current_time - last_save).total_seconds() >= self.save_interval:
            # Сохраняем если есть любые обнаружения
            if detections:
                self._save_image_with_detections(camera_id, frame, detections, user_id)
                self.last_save_times[camera_id] = current_time
    
    def _save_image_with_detections(self, camera_id, frame, detections, user_id):
        """Сохранение изображения с выделенными объектами"""
        try:
            from flask import current_app
            
            # Используем контекст приложения
            with current_app.app_context():
                # Создаем копию кадра для аннотации
                annotated_frame = frame.copy()
                
                # Цвета для разных типов объектов
                colors = {
                    'person': (0, 255, 0),      # Зеленый для людей
                    'car': (255, 0, 0),         # Синий для машин
                    'truck': (255, 0, 0),       # Синий для грузовиков
                    'bus': (255, 0, 0),         # Синий для автобусов
                    'motorcycle': (255, 0, 0),  # Синий для мотоциклов
                    'bicycle': (255, 0, 0),     # Синий для велосипедов
                }
                
                person_count = 0
                vehicle_count = 0
                
                # Рисуем bounding boxes для всех объектов (кроме людей)
                for detection in detections:
                    x1, y1, x2, y2 = detection.bbox_x1, detection.bbox_y1, detection.bbox_x2, detection.bbox_y2
                    
                    # Выбираем цвет в зависимости от типа объекта
                    object_type = detection.object_type.lower()
                    if object_type == 'person':
                        person_count += 1
                        # Пропускаем отрисовку боксов для людей
                        continue
                    elif object_type in ['car', 'truck', 'bus', 'motorcycle', 'bicycle']:
                        color = (255, 0, 0)
                        vehicle_count += 1
                    else:
                        color = (0, 255, 255)  # Желтый для других объектов
                    
                    cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                    
                    # Добавляем текст
                    label = f"{detection.object_type}: {detection.confidence:.2f}"
                    if detection.is_suspicious:
                        label += " (SUSPICIOUS)"
                    
                    cv2.putText(annotated_frame, label, (x1, y1 - 10), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                
                # Сохраняем изображение
                timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"camera_{camera_id}_{timestamp_str}.jpg"
                filepath = os.path.join(self.images_dir, filename)
                
                cv2.imwrite(filepath, annotated_frame)
                
                # Сохраняем информацию в базу данных
                detection_ids = json.dumps([d.id for d in detections])
                object_types = json.dumps([d.object_type for d in detections])
                is_suspicious = any(d.is_suspicious for d in detections)
                
                saved_image = SavedImage(
                    camera_id=camera_id,
                    image_path=filepath,
                    person_count=person_count,
                    vehicle_count=vehicle_count,
                    total_objects=len(detections),
                    is_suspicious=is_suspicious,
                    detection_ids=detection_ids,
                    object_types=object_types
                )
                
                db.session.add(saved_image)
                db.session.commit()
                
                print(f"[INFO] Saved image for camera {camera_id}: {filename} (People: {person_count}, Vehicles: {vehicle_count})")
            
        except Exception as e:
            print(f"[ERROR] Error saving image: {e}")
            try:
                db.session.rollback()
            except:
                pass
    
    def _check_suspicious_activity(self, camera_id, person_detections, user_id):
        """Проверка на подозрительную активность"""
        try:
            for detection in person_detections:
                if detection.is_suspicious:
                    # Создаем предупреждение
                    alert = Alert(
                        camera_id=camera_id,
                        detection_id=detection.id,
                        alert_type='suspicious_person',
                        message=f"Обнаружен подозрительный человек с уверенностью {detection.confidence:.2f}",
                        timestamp=datetime.now()
                    )
                    
                    db.session.add(alert)
                    db.session.commit()
                    
                    print(f"[ALERT] Suspicious person detected on camera {camera_id}")
        
        except Exception as e:
            print(f"[ERROR] Error creating alert: {e}")
    
    def get_stream_status(self, camera_id):
        """Получение статуса потока"""
        if camera_id in self.active_streams:
            stream_info = self.active_streams[camera_id]
            return {
                'status': stream_info['status'],
                'detection_count': stream_info['detection_count'],
                'last_detection': stream_info['last_detection'].isoformat() if stream_info['last_detection'] else None,
                'uptime': (datetime.now() - stream_info['start_time']).total_seconds()
            }
        return None
    
    def get_all_active_streams(self):
        """Получение всех активных потоков"""
        return {camera_id: self.get_stream_status(camera_id) 
                for camera_id in self.active_streams.keys()}
    
    def get_detection_stats(self, camera_id=None):
        """Получение статистики обнаружений"""
        if camera_id:
            return self.detection_stats.get(camera_id, {})
        return self.detection_stats
    
    def get_camera_detection_summary(self, camera_id):
        """Получение краткой статистики для камеры"""
        if camera_id not in self.detection_stats:
            return {
                'total_detections': 0,
                'people_count': 0,
                'vehicles_count': 0,
                'other_objects': 0,
                'last_update': None
            }
        
        stats = self.detection_stats[camera_id]
        return {
            'total_detections': stats['total_detections'],
            'people_count': stats['people_count'],
            'vehicles_count': stats['vehicles_count'],
            'other_objects': stats['other_objects'],
            'last_update': stats['last_update'].isoformat() if stats['last_update'] else None,
            'detection_types': stats['detection_types']
        }

# Глобальный экземпляр процессора
server_processor = ServerVideoProcessor()

