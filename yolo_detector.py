"""
YOLO Object Detection Module
Обработка детекции объектов с использованием обученной YOLO модели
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

class YOLODetector:
    def __init__(self, model_path='model/model.pt', confidence_threshold=0.1):
        """
        Инициализация YOLO детектора
        
        Args:
            model_path (str): Путь к обученной модели
            confidence_threshold (float): Порог уверенности для детекции
        """
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.is_initialized = False
        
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
    
    def _load_model(self):
        """Загрузка YOLO модели"""
        try:
            # Принудительно используем предобученную модель YOLOv8n
            # так как пользовательская модель неправильно классифицирует людей
            print("[INFO] Using pre-trained YOLOv8n model for better person detection")
            self.model = YOLO('yolov8n.pt')
            self.model_path = 'yolov8n.pt'
            print(f"[OK] YOLO model loaded: {self.model_path}")
            print(f"[INFO] Device: {self.device}")
            
            self.is_initialized = True
        except Exception as e:
            print(f"[ERROR] Model loading error: {e}")
            self.is_initialized = False
    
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
        Детекция объектов на изображении
        
        Args:
            image: Изображение (numpy array или PIL Image)
            
        Returns:
            tuple: (annotated_image, detections_list)
        """
        if not self.is_initialized:
            return None, []
        
        try:
            # Конвертируем изображение в нужный формат
            if isinstance(image, np.ndarray):
                image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                image_rgb = np.array(image)
            
            # Предварительная обработка изображения
            processed_image = self._preprocess_image(image_rgb)
            
            # Выполняем детекцию
            results = self.model(processed_image, conf=self.confidence_threshold)
            
            # Получаем результаты
            detections = []
            annotated_image = image_rgb.copy()
            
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
                            
                            # Сохраняем детекцию
                            detection = {
                                'class_name': class_name,
                                'class_id': int(class_id),
                                'confidence': float(conf),
                                'bbox': [int(x1), int(y1), int(x2), int(y2)],
                                'timestamp': datetime.now()
                            }
                            detections.append(detection)
                            
                            # Рисуем bounding box
                            color = self.colors[class_id % len(self.colors)]
                            cv2.rectangle(annotated_image, (x1, y1), (x2, y2), color, 2)
                            
                            # Добавляем текст с классом и уверенностью
                            label = f"{class_name}: {conf:.2f}"
                            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
                            cv2.rectangle(annotated_image, (x1, y1 - label_size[1] - 10), 
                                        (x1 + label_size[0], y1), color, -1)
                            cv2.putText(annotated_image, label, (x1, y1 - 5), 
                                      cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
            return annotated_image, detections
            
        except Exception as e:
            print(f"[ERROR] Detection error: {e}")
            return None, []
    
    def _preprocess_image(self, image):
        """Предварительная обработка изображения для улучшения детекции"""
        try:
            # Увеличиваем контрастность
            lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
            l, a, b = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
            l = clahe.apply(l)
            enhanced = cv2.merge([l, a, b])
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2RGB)
            
            # Увеличиваем резкость
            kernel = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
            sharpened = cv2.filter2D(enhanced, -1, kernel)
            
            return sharpened
        except Exception as e:
            print(f"[WARNING] Image preprocessing error: {e}")
            return image
    
    def detect_from_camera(self, camera_url, callback=None):
        """
        Детекция объектов с камеры в реальном времени
        
        Args:
            camera_url: URL камеры или индекс камеры
            callback: Функция обратного вызова для обработки результатов
        """
        cap = None
        try:
            # Открываем камеру
            if isinstance(camera_url, int) or camera_url.isdigit():
                cap = cv2.VideoCapture(int(camera_url))
            else:
                cap = cv2.VideoCapture(camera_url)
            
            if not cap.isOpened():
                print(f"[ERROR] Cannot open camera: {camera_url}")
                return
            
            print(f"[INFO] Camera started: {camera_url}")
            
            while True:
                ret, frame = cap.read()
                if not ret:
                    print("[ERROR] Cannot get frame from camera")
                    break
                
                # Детекция объектов
                annotated_frame, detections = self.detect_objects(frame)
                
                if annotated_frame is not None:
                    # Вызываем callback если он предоставлен
                    if callback:
                        callback(annotated_frame, detections)
                    
                    # Показываем результат
                    cv2.imshow('YOLO Detection', annotated_frame)
                    
                    # Выход по нажатию 'q'
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        break
                else:
                    # Показываем оригинальный кадр если детекция не удалась
                    cv2.imshow('YOLO Detection', frame)
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        break
        
        except Exception as e:
            print(f"[ERROR] Camera error: {e}")
        finally:
            if cap:
                cap.release()
            cv2.destroyAllWindows()
    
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
        if not self.is_initialized:
            return None
        
        return {
            'model_path': self.model_path,
            'device': self.device,
            'confidence_threshold': self.confidence_threshold,
            'num_classes': len(self.class_names),
            'class_names': self.class_names[:10]  # Первые 10 классов для примера
        }

# Глобальный экземпляр детектора
yolo_detector = YOLODetector()
