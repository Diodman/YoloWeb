"""
Тестовый скрипт для проверки работы YOLO детекции
"""

import cv2
import numpy as np
from yolo_detector import yolo_detector

def test_yolo_detection():
    """Тестирование YOLO детекции на веб-камере"""
    print("🔍 Тестирование YOLO детекции...")
    print("📹 Нажмите 'q' для выхода")
    
    # Проверяем инициализацию детектора
    if not yolo_detector.is_initialized:
        print("❌ YOLO детектор не инициализирован")
        return
    
    print("✅ YOLO детектор готов к работе")
    print(f"🔧 Устройство: {yolo_detector.device}")
    print(f"🎯 Порог уверенности: {yolo_detector.confidence_threshold}")
    
    # Запускаем детекцию с веб-камеры
    try:
        yolo_detector.detect_from_camera(0)  # Используем первую доступную камеру
    except Exception as e:
        print(f"❌ Ошибка при запуске детекции: {e}")
        print("💡 Убедитесь, что веб-камера подключена и доступна")

def test_image_detection():
    """Тестирование YOLO детекции на изображении"""
    print("🖼️ Тестирование детекции на изображении...")
    
    # Создаем тестовое изображение
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    test_image.fill(128)  # Серый фон
    
    # Добавляем простые фигуры для тестирования
    cv2.rectangle(test_image, (100, 100), (200, 200), (255, 0, 0), -1)  # Синий прямоугольник
    cv2.circle(test_image, (400, 300), 50, (0, 255, 0), -1)  # Зеленый круг
    
    # Выполняем детекцию
    annotated_image, detections = yolo_detector.detect_objects(test_image)
    
    if annotated_image is not None:
        print(f"✅ Детекция выполнена успешно")
        print(f"🔍 Найдено объектов: {len(detections)}")
        
        for i, detection in enumerate(detections):
            print(f"  {i+1}. {detection['class_name']} (уверенность: {detection['confidence']:.2f})")
        
        # Сохраняем результат
        cv2.imwrite('test_detection_result.jpg', cv2.cvtColor(annotated_image, cv2.COLOR_RGB2BGR))
        print("💾 Результат сохранен в test_detection_result.jpg")
    else:
        print("❌ Ошибка при выполнении детекции")

if __name__ == "__main__":
    print("🚀 YOLO Vision Sentinel - Тестирование")
    print("=" * 50)
    
    # Тестируем детекцию на изображении
    test_image_detection()
    
    print("\n" + "=" * 50)
    
    # Спрашиваем пользователя о тестировании веб-камеры
    response = input("📹 Хотите протестировать детекцию на веб-камере? (y/n): ")
    if response.lower() in ['y', 'yes', 'да']:
        test_yolo_detection()
    
    print("\n✅ Тестирование завершено!")

