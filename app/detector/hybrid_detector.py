"""
Гибридный детектор объектов - комбинация YOLO и OpenCV
Использует OpenCV для детекции людей когда YOLO не работает
"""

import cv2
import numpy as np
from ultralytics import YOLO
import torch
from datetime import datetime
import os
import base64
from io import BytesIO
from PIL import Image
import threading
import time

class HybridDetector:
    def __init__(self, model_path='yolov8m.pt', confidence_threshold=0.25):
        """
        Инициализация гибридного детектора
        
        Args:
            model_path (str): Путь к обученной модели
            confidence_threshold (float): Порог уверенности для детекции
        """
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.is_initialized = False
        
        # OpenCV детекторы
        self.face_cascade = None
        self.body_cascade = None
        
        # Классы объектов COCO (стандартные для YOLO)
        self.class_names = [
            'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus', 'train', 'truck', 'boat',
            'traffic light', 'fire hydrant', 'stop sign', 'parking meter', 'bench', 'bird', 'cat',
            'dog', 'horse', 'sheep', 'cow', 'elephant', 'bear', 'zebra', 'giraffe', 'backpack',
            'umbrella', 'handbag', 'tie', 'suitcase', 'frisbee', 'skis', 'snowboard', 'sports ball',
            'kite', 'baseball bat', 'baseball glove', 'skateboard', 'surfboard', 'tennis racket',
            'bottle', 'wine glass', 'cup', 'fork', 'knife', 'spoon', 'bowl', 'banana', 'apple',
            'sandwich', 'orange', 'broccoli', 'carrot', 'hot dog', 'pizza', 'donut', 'cake',
            'chair', 'couch', 'potted plant', 'bed', 'dining table', 'toilet', 'tv', 'laptop',
            'mouse', 'remote', 'keyboard', 'cell phone', 'microwave', 'oven', 'toaster', 'sink',
            'refrigerator', 'book', 'clock', 'vase', 'scissors', 'teddy bear', 'hair drier', 'toothbrush'
        ]
        
        # Цвета для отрисовки bounding boxes
        self.colors = self._generate_colors(len(self.class_names))
        
        self._load_model()
        self._load_opencv_detectors()
    
    def _load_model(self):
        """Загрузка YOLO модели"""
        try:
            print("[INFO] Loading YOLOv8m model for improved person and vehicle detection")
            
            # Проверяем наличие локальной модели в папке model/
            model_paths = [
                os.path.join('model', 'yolov8m.pt'),
                'model/yolov8m.pt',
                'yolov8m.pt'
            ]
            
            model_loaded = False
            for path in model_paths:
                if os.path.exists(path):
                    self.model = YOLO(path)
                    self.model_path = path
                    model_loaded = True
                    break
            
            if not model_loaded:
                # Автоматически загружаем предобученную модель YOLOv8m
                self.model = YOLO('yolov8m.pt')
                self.model_path = 'yolov8m.pt'
            
            print(f"[OK] YOLO model loaded: {self.model_path}")
            print(f"[INFO] Device: {self.device}")
            print(f"[INFO] Model classes: {len(self.class_names)}")
            
            self.is_initialized = True
        except Exception as e:
            print(f"[ERROR] Model loading error: {e}")
            self.is_initialized = False
    
    def _load_opencv_detectors(self):
        """Загрузка OpenCV детекторов"""
        try:
            # Загружаем каскады для детекции лиц и тел
            self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
            
            # Пробуем загрузить каскад для детекции тел
            try:
                self.body_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_fullbody.xml')
            except:
                print("[WARNING] Full body cascade not available, using face detection only")
                self.body_cascade = None
            
            print("[OK] OpenCV detectors loaded")
        except Exception as e:
            print(f"[ERROR] OpenCV detector loading error: {e}")
            self.face_cascade = None
            self.body_cascade = None
    
    def _generate_colors(self, num_classes):
        """Генерация случайных цветов для классов"""
        np.random.seed(42)
        colors = []
        for _ in range(num_classes):
            color = tuple(np.random.randint(0, 255, 3).tolist())
            colors.append(color)
        return colors
    
    def detect_objects(self, image):
        """
        Детекция объектов на изображении с использованием гибридного подхода
        
        Args:
            image: Изображение (numpy array или PIL Image)
            
        Returns:
            tuple: (annotated_image, detections_list)
        """
        detections = []
        
        # Конвертируем изображение в нужный формат
        if isinstance(image, np.ndarray):
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        else:
            image_rgb = np.array(image)
        
        annotated_image = image_rgb.copy()
        
        # Сначала пробуем YOLO
        yolo_detections = self._detect_with_yolo(image_rgb)
        
        # Если YOLO не нашел людей, используем OpenCV
        person_found = any(d['class_name'] == 'person' for d in yolo_detections)
        
        if not person_found:
            # Используем оригинальное изображение для OpenCV (без предварительной обработки)
            opencv_detections = self._detect_with_opencv(image_rgb)
            detections.extend(opencv_detections)
        else:
            detections.extend(yolo_detections)
        
        # Рисуем детекции (кроме людей)
        for detection in detections:
            bbox = detection['bbox']
            x1, y1, x2, y2 = bbox
            
            # Пропускаем отрисовку боксов для людей
            if detection['class_name'].lower() == 'person':
                continue
            
            # Выбираем цвет
            color = self.colors[detection.get('class_id', 0) % len(self.colors)]
            
            # Рисуем bounding box
            cv2.rectangle(annotated_image, (x1, y1), (x2, y2), color, 2)
            
            # Добавляем текст с классом и уверенностью
            label = f"{detection['class_name']}: {detection['confidence']:.2f}"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
            cv2.rectangle(annotated_image, (x1, y1 - label_size[1] - 10), 
                        (x1 + label_size[0], y1), color, -1)
            cv2.putText(annotated_image, label, (x1, y1 - 5), 
                      cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
        
        return annotated_image, detections
    
    def _detect_with_yolo(self, image):
        """Детекция с использованием YOLO"""
        detections = []
        
        if not self.is_initialized:
            return detections
        
        try:
            # Предварительная обработка изображения
            processed_image = self._preprocess_image(image)
            
            # Выполняем детекцию
            results = self.model(processed_image, conf=self.confidence_threshold)
            
            if results and len(results) > 0:
                result = results[0]
                
                if result.boxes is not None:
                    boxes = result.boxes.xyxy.cpu().numpy()
                    confidences = result.boxes.conf.cpu().numpy()
                    class_ids = result.boxes.cls.cpu().numpy().astype(int)
                    
                    for i, (box, conf, class_id) in enumerate(zip(boxes, confidences, class_ids)):
                        if conf >= self.confidence_threshold:
                            x1, y1, x2, y2 = box.astype(int)
                            class_name = self.class_names[class_id] if class_id < len(self.class_names) else f"class_{class_id}"
                            
                            detection = {
                                'class_name': class_name,
                                'class_id': int(class_id),
                                'confidence': float(conf),
                                'bbox': [int(x1), int(y1), int(x2), int(y2)],
                                'timestamp': datetime.now(),
                                'method': 'yolo'
                            }
                            detections.append(detection)
            
        except Exception as e:
            print(f"[ERROR] YOLO detection error: {e}")
        
        return detections
    
    def _detect_with_opencv(self, image):
        """Детекция с использованием OpenCV"""
        detections = []
        
        if self.face_cascade is None:
            return detections
        
        try:
            # Конвертируем в grayscale для OpenCV
            # Убеждаемся, что изображение в правильном формате
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
            else:
                gray = image
            
            # Детекция лиц с более чувствительными параметрами
            faces = self.face_cascade.detectMultiScale(gray, 1.1, 3)
            
            for (x, y, w, h) in faces:
                # Расширяем область для более полного тела
                x1 = max(0, x - w//4)
                y1 = max(0, y - h//4)
                x2 = min(image.shape[1], x + w + w//4)
                y2 = min(image.shape[0], y + h + h//2)
                
                detection = {
                    'class_name': 'person',
                    'class_id': 0,
                    'confidence': 0.7,  # Фиксированная уверенность для OpenCV
                    'bbox': [int(x1), int(y1), int(x2), int(y2)],
                    'timestamp': datetime.now(),
                    'method': 'opencv_face'
                }
                detections.append(detection)
            
            # Детекция тел (если доступно)
            if self.body_cascade is not None:
                bodies = self.body_cascade.detectMultiScale(gray, 1.1, 3)
                
                for (x, y, w, h) in bodies:
                    # Проверяем, не перекрывается ли с уже найденными лицами
                    overlaps = False
                    for detection in detections:
                        if detection['method'] == 'opencv_face':
                            bx1, by1, bx2, by2 = detection['bbox']
                            if (x < bx2 and x + w > bx1 and y < by2 and y + h > by1):
                                overlaps = True
                                break
                    
                    if not overlaps:
                        detection = {
                            'class_name': 'person',
                            'class_id': 0,
                            'confidence': 0.6,  # Фиксированная уверенность для OpenCV
                            'bbox': [int(x), int(y), int(x + w), int(y + h)],
                            'timestamp': datetime.now(),
                            'method': 'opencv_body'
                        }
                        detections.append(detection)
            
        except Exception as e:
            print(f"[ERROR] OpenCV detection error: {e}")
        
        return detections
    
    def _preprocess_image(self, image):
        """Предварительная обработка изображения для улучшения детекции"""
        try:
            # Легкое улучшение контрастности без искажения деталей
            lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
            l, a, b = cv2.split(lab)
            
            # Более мягкое улучшение контрастности
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
            l = clahe.apply(l)
            
            enhanced = cv2.merge([l, a, b])
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2RGB)
            
            return enhanced
        except Exception as e:
            print(f"[WARNING] Image preprocessing error: {e}")
            return image
    
    def image_to_base64(self, image):
        """Конвертация изображения в base64 для передачи через API"""
        try:
            if isinstance(image, np.ndarray):
                # Конвертируем BGR в RGB
                image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
                pil_image = Image.fromarray(image_rgb)
            else:
                pil_image = image
            
            buffer = BytesIO()
            pil_image.save(buffer, format='JPEG', quality=85)
            img_str = base64.b64encode(buffer.getvalue()).decode()
            return f"data:image/jpeg;base64,{img_str}"
        except Exception as e:
            print(f"[ERROR] Base64 conversion error: {e}")
            return None
    
    def get_model_info(self):
        """Получение информации о модели"""
        return {
            'model_path': self.model_path,
            'device': self.device,
            'confidence_threshold': self.confidence_threshold,
            'num_classes': len(self.class_names),
            'class_names': self.class_names[:10],  # Первые 10 классов для примера
            'opencv_available': self.face_cascade is not None
        }
    
    def get_detection_stats(self, detections):
        """Получение статистики обнаружений"""
        stats = {
            'total_detections': len(detections),
            'people_count': 0,
            'vehicles_count': 0,
            'other_objects': 0,
            'detection_types': {},
            'methods_used': set()
        }
        
        vehicle_classes = ['car', 'truck', 'bus', 'motorcycle', 'bicycle', 'train', 'boat', 'airplane']
        
        for detection in detections:
            class_name = detection['class_name'].lower()
            method = detection.get('method', 'unknown')
            stats['methods_used'].add(method)
            
            if class_name == 'person':
                stats['people_count'] += 1
            elif class_name in vehicle_classes:
                stats['vehicles_count'] += 1
            else:
                stats['other_objects'] += 1
            
            # Подсчет по типам
            if class_name not in stats['detection_types']:
                stats['detection_types'][class_name] = 0
            stats['detection_types'][class_name] += 1
        
        stats['methods_used'] = list(stats['methods_used'])
        return stats

# Глобальный экземпляр гибридного детектора
hybrid_detector = HybridDetector()
