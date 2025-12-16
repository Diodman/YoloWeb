"""
Модуль для генерации тепловой карты на основе координат детекций
Создает визуализацию частых перемещений объектов
"""

import cv2
import numpy as np
from datetime import datetime, timedelta
from collections import defaultdict
import os
import json
from app.models import Detection, Camera, db


class HeatmapGenerator:
    def __init__(self):
        """Инициализация генератора тепловой карты"""
        self.default_width = 640
        self.default_height = 480
        
        # Папка для сохранения тепловых карт
        self.heatmaps_dir = 'static/heatmaps'
        os.makedirs(self.heatmaps_dir, exist_ok=True)
        
        # Файл для хранения метаданных (количество детекций на момент генерации)
        self.metadata_file = os.path.join(self.heatmaps_dir, 'heatmap_metadata.json')
        
        # Загружаем метаданные
        self.metadata = self._load_metadata()
        
        # Порог для обновления тепловой карты (100 детекций)
        self.update_threshold = 100
    
    def _load_metadata(self):
        """Загрузка метаданных тепловых карт"""
        if os.path.exists(self.metadata_file):
            try:
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_metadata(self):
        """Сохранение метаданных тепловых карт"""
        try:
            with open(self.metadata_file, 'w', encoding='utf-8') as f:
                json.dump(self.metadata, f, indent=2)
        except Exception as e:
            print(f"[ERROR] Failed to save heatmap metadata: {e}")
    
    def _get_heatmap_path(self, camera_id):
        """Получение пути к сохраненной тепловой карте"""
        return os.path.join(self.heatmaps_dir, f'heatmap_camera_{camera_id}.png')
    
    def _should_update_heatmap(self, camera_id):
        """
        Проверка, нужно ли обновлять тепловую карту
        Возвращает True, если собрано >= 100 новых детекций с момента последней генерации
        """
        # Получаем текущее количество детекций для камеры
        current_count = Detection.query.filter_by(camera_id=camera_id).count()
        
        # Получаем количество детекций на момент последней генерации
        last_count = self.metadata.get(str(camera_id), {}).get('detection_count', 0)
        
        # Проверяем, собрано ли достаточно новых детекций
        new_detections = current_count - last_count
        return new_detections >= self.update_threshold
    
    def generate_heatmap(self, camera_id, width=None, height=None, time_range_hours=None, decay_factor=0.95, force_update=False):
        """
        Генерация тепловой карты для камеры
        
        Args:
            camera_id: ID камеры
            width: Ширина тепловой карты (если None, используется default_width)
            height: Высота тепловой карты (если None, используется default_height)
            time_range_hours: Количество часов для анализа (если None, берет все данные)
            decay_factor: Фактор затухания для старых детекций (0-1, чем меньше, тем быстрее затухание)
            force_update: Принудительное обновление (игнорирует проверку на 100 детекций)
        
        Returns:
            numpy.ndarray: Тепловая карта как изображение (BGR) или None если нет данных
        """
        try:
            # Проверяем, нужно ли обновлять тепловую карту
            heatmap_path = self._get_heatmap_path(camera_id)
            
            # Если карта существует и не требуется принудительное обновление
            if not force_update and os.path.exists(heatmap_path):
                # Проверяем, нужно ли обновлять (собрано >= 100 новых детекций)
                if not self._should_update_heatmap(camera_id):
                    # Загружаем сохраненную карту
                    try:
                        saved_heatmap = cv2.imread(heatmap_path)
                        if saved_heatmap is not None:
                            print(f"[INFO] Using saved heatmap for camera {camera_id}")
                            return saved_heatmap
                    except Exception as e:
                        print(f"[WARNING] Failed to load saved heatmap: {e}")
                else:
                    # Нужно обновить (собрано >= 100 новых детекций)
                    print(f"[INFO] Updating heatmap for camera {camera_id} (100+ new detections)")
            
            # Генерируем новую тепловую карту (первая генерация или обновление)
            print(f"[INFO] Generating heatmap for camera {camera_id}")
            # Определяем размеры тепловой карты
            if width is None or height is None:
                # Пытаемся получить размеры из последних детекций или используем дефолтные
                width, height = self._get_camera_dimensions(camera_id)
            
            # Получаем детекции за указанный период или за весь период
            if time_range_hours is not None:
                time_threshold = datetime.now() - timedelta(hours=time_range_hours)
                detections = Detection.query.filter(
                    Detection.camera_id == camera_id,
                    Detection.timestamp >= time_threshold
                ).order_by(Detection.timestamp.desc()).limit(1000).all()
            else:
                # Берем последние 1000 детекций за весь период
                detections = Detection.query.filter(
                    Detection.camera_id == camera_id
                ).order_by(Detection.timestamp.desc()).limit(1000).all()
            
            if not detections:
                # Возвращаем пустую тепловую карту
                return np.zeros((height, width, 3), dtype=np.uint8)
            
            # Создаем карту интенсивности
            intensity_map = np.zeros((height, width), dtype=np.float32)
            
            # Обрабатываем каждую детекцию
            now = datetime.now()
            for detection in detections:
                # Вычисляем вес детекции на основе возраста (более свежие = более яркие)
                # Если берем весь период, используем меньший decay_factor для более равномерного распределения
                if time_range_hours is None:
                    # Для всего периода используем более равномерное распределение
                    age_hours = (now - detection.timestamp).total_seconds() / 3600.0
                    # Используем более мягкое затухание для длительных периодов
                    weight = (0.999 ** age_hours) * detection.confidence
                else:
                    age_hours = (now - detection.timestamp).total_seconds() / 3600.0
                    weight = (decay_factor ** age_hours) * detection.confidence
                
                # Получаем координаты центра bounding box
                center_x = int((detection.bbox_x1 + detection.bbox_x2) / 2)
                center_y = int((detection.bbox_y1 + detection.bbox_y2) / 2)
                
                # Ограничиваем координаты размерами карты
                center_x = max(0, min(width - 1, center_x))
                center_y = max(0, min(height - 1, center_y))
                
                # Вычисляем радиус на основе размера изображения (адаптивный радиус)
                radius = max(20, min(width, height) // 20)
                # Добавляем вес в карту интенсивности (используем гауссово распределение)
                self._add_gaussian_spot(intensity_map, center_x, center_y, weight, radius=radius)
            
            # Нормализуем карту интенсивности
            if intensity_map.max() > 0:
                intensity_map = intensity_map / intensity_map.max()
            
            # Применяем цветовую карту (от синего к красному)
            heatmap = self._apply_colormap(intensity_map)
            
            # Сохраняем тепловую карту
            if heatmap is not None:
                try:
                    cv2.imwrite(heatmap_path, heatmap)
                    
                    # Обновляем метаданные
                    current_count = Detection.query.filter_by(camera_id=camera_id).count()
                    self.metadata[str(camera_id)] = {
                        'detection_count': current_count,
                        'last_update': datetime.now().isoformat(),
                        'width': heatmap.shape[1],
                        'height': heatmap.shape[0]
                    }
                    self._save_metadata()
                    
                    print(f"[INFO] Heatmap saved for camera {camera_id} (detections: {current_count})")
                except Exception as e:
                    print(f"[WARNING] Failed to save heatmap: {e}")
            
            return heatmap
            
        except Exception as e:
            print(f"[ERROR] Heatmap generation error for camera {camera_id}: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _get_camera_dimensions(self, camera_id):
        """
        Получение размеров камеры из детекций или использование дефолтных
        
        Args:
            camera_id: ID камеры
        
        Returns:
            tuple: (width, height)
        """
        try:
            # Пытаемся найти максимальные координаты в детекциях
            max_x = Detection.query.filter_by(camera_id=camera_id).with_entities(
                db.func.max(Detection.bbox_x2)
            ).scalar()
            max_y = Detection.query.filter_by(camera_id=camera_id).with_entities(
                db.func.max(Detection.bbox_y2)
            ).scalar()
            
            if max_x and max_y:
                # Добавляем небольшой запас
                width = int(max_x * 1.1)
                height = int(max_y * 1.1)
                # Ограничиваем разумными значениями
                width = max(self.default_width, min(width, 3840))
                height = max(self.default_height, min(height, 2160))
                return width, height
        except:
            pass
        
        # Используем дефолтные размеры
        return self.default_width, self.default_height
    
    def _add_gaussian_spot(self, intensity_map, x, y, weight, radius=30):
        """
        Добавление гауссова пятна в карту интенсивности
        
        Args:
            intensity_map: Карта интенсивности (изменяется на месте)
            x, y: Координаты центра
            weight: Вес пятна
            radius: Радиус влияния
        """
        height, width = intensity_map.shape
        
        # Создаем сетку координат
        y_coords, x_coords = np.ogrid[:height, :width]
        
        # Вычисляем расстояние от центра
        distances = np.sqrt((x_coords - x)**2 + (y_coords - y)**2)
        
        # Применяем гауссову функцию
        sigma = radius / 3.0  # Стандартное отклонение
        gaussian = np.exp(-(distances**2) / (2 * sigma**2))
        
        # Добавляем к карте интенсивности
        intensity_map += gaussian * weight
    
    def _apply_colormap(self, intensity_map):
        """
        Применение цветовой карты к карте интенсивности
        
        Args:
            intensity_map: Нормализованная карта интенсивности (0-1)
        
        Returns:
            numpy.ndarray: Цветная тепловая карта (BGR)
        """
        # Преобразуем в 8-битное изображение
        intensity_8bit = (intensity_map * 255).astype(np.uint8)
        
        # Применяем цветовую карту (JET: синий -> зеленый -> желтый -> красный)
        heatmap_bgr = cv2.applyColorMap(intensity_8bit, cv2.COLORMAP_JET)
        
        # Делаем более яркие области еще ярче
        # Усиливаем яркость для областей с высокой интенсивностью
        mask = intensity_map > 0.2
        if mask.any():
            # Усиливаем яркость пропорционально интенсивности
            enhancement = 1.0 + (intensity_map[mask] * 0.5)  # От 1.0 до 1.5
            # Применяем усиление к каждому каналу BGR
            for c in range(3):
                heatmap_bgr[mask, c] = np.clip(heatmap_bgr[mask, c] * enhancement, 0, 255).astype(np.uint8)
        
        return heatmap_bgr
    
    def get_heatmap_overlay(self, camera_id, width=None, height=None, alpha=0.5):
        """
        Получение тепловой карты с прозрачностью для наложения на видео
        
        Args:
            camera_id: ID камеры
            width: Ширина (если None, берется из сохраненной карты или default)
            height: Высота (если None, берется из сохраненной карты или default)
            alpha: Прозрачность (0.0 - полностью прозрачная, 1.0 - непрозрачная)
        
        Returns:
            numpy.ndarray: Тепловая карта с альфа-каналом (BGRA) или None
        """
        try:
            # Пытаемся загрузить сохраненную карту
            heatmap_path = self._get_heatmap_path(camera_id)
            
            if os.path.exists(heatmap_path):
                heatmap = cv2.imread(heatmap_path)
                if heatmap is not None:
                    # Изменяем размер, если нужно
                    if width and height:
                        heatmap = cv2.resize(heatmap, (width, height))
                    
                    # Добавляем альфа-канал
                    heatmap_bgra = cv2.cvtColor(heatmap, cv2.COLOR_BGR2BGRA)
                    
                    # Применяем прозрачность
                    heatmap_bgra[:, :, 3] = (heatmap_bgra[:, :, 3] * alpha).astype(np.uint8)
                    
                    return heatmap_bgra
            
            # Если сохраненной карты нет, генерируем новую
            heatmap = self.generate_heatmap(camera_id, width=width, height=height, force_update=False)
            if heatmap is not None:
                # Изменяем размер, если нужно
                if width and height and (heatmap.shape[1] != width or heatmap.shape[0] != height):
                    heatmap = cv2.resize(heatmap, (width, height))
                
                # Добавляем альфа-канал
                heatmap_bgra = cv2.cvtColor(heatmap, cv2.COLOR_BGR2BGRA)
                
                # Применяем прозрачность
                heatmap_bgra[:, :, 3] = (heatmap_bgra[:, :, 3] * alpha).astype(np.uint8)
                
                return heatmap_bgra
            
            return None
            
        except Exception as e:
            print(f"[ERROR] Heatmap overlay generation error: {e}")
            return None
    
    def get_heatmap_stats(self, camera_id, time_range_hours=None):
        """
        Получение статистики для тепловой карты
        
        Args:
            camera_id: ID камеры
            time_range_hours: Количество часов для анализа (если None, берет все данные)
        
        Returns:
            dict: Статистика (total_detections, hotspots_count, max_intensity_area)
        """
        try:
            if time_range_hours is not None:
                time_threshold = datetime.now() - timedelta(hours=time_range_hours)
                detections = Detection.query.filter(
                    Detection.camera_id == camera_id,
                    Detection.timestamp >= time_threshold
                ).order_by(Detection.timestamp.desc()).limit(1000).all()
            else:
                # Берем последние 1000 детекций для статистики
                detections = Detection.query.filter(
                    Detection.camera_id == camera_id
                ).order_by(Detection.timestamp.desc()).limit(1000).all()
            
            if not detections:
                return {
                    'total_detections': 0,
                    'hotspots_count': 0,
                    'time_range': 'all' if time_range_hours is None else f'{time_range_hours}h'
                }
            
            # Подсчитываем количество детекций в разных областях
            # Разделяем на сетку 10x10
            grid_size = 10
            grid_counts = defaultdict(int)
            
            width, height = self._get_camera_dimensions(camera_id)
            
            for detection in detections:
                center_x = (detection.bbox_x1 + detection.bbox_x2) / 2
                center_y = (detection.bbox_y1 + detection.bbox_y2) / 2
                
                grid_x = int((center_x / width) * grid_size)
                grid_y = int((center_y / height) * grid_size)
                grid_x = max(0, min(grid_size - 1, grid_x))
                grid_y = max(0, min(grid_size - 1, grid_y))
                
                grid_counts[(grid_x, grid_y)] += 1
            
            # Находим hotspots (области с большим количеством детекций)
            avg_count = sum(grid_counts.values()) / max(len(grid_counts), 1)
            hotspots = [(x, y) for (x, y), count in grid_counts.items() if count > avg_count * 2]
            
            # Находим первую и последнюю детекцию
            first_detection = min(detections, key=lambda d: d.timestamp)
            last_detection = max(detections, key=lambda d: d.timestamp)
            
            # Получаем общее количество детекций в БД (для информации)
            if time_range_hours is not None:
                time_threshold = datetime.now() - timedelta(hours=time_range_hours)
                total_in_db = Detection.query.filter(
                    Detection.camera_id == camera_id,
                    Detection.timestamp >= time_threshold
                ).count()
            else:
                total_in_db = Detection.query.filter(
                    Detection.camera_id == camera_id
                ).count()
            
            return {
                'total_detections': len(detections),
                'total_detections_in_db': total_in_db,
                'hotspots_count': len(hotspots),
                'time_range': 'last_1000' if time_range_hours is None else f'{time_range_hours}h',
                'grid_size': grid_size,
                'max_grid_count': max(grid_counts.values()) if grid_counts else 0,
                'first_detection': first_detection.timestamp.isoformat() if first_detection else None,
                'last_detection': last_detection.timestamp.isoformat() if last_detection else None
            }
            
        except Exception as e:
            print(f"[ERROR] Heatmap stats error: {e}")
            return {
                'total_detections': 0,
                'hotspots_count': 0,
                'time_range': 'all' if time_range_hours is None else f'{time_range_hours}h'
            }


# Глобальный экземпляр генератора
heatmap_generator = HeatmapGenerator()

