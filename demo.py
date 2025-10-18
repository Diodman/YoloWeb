"""
Демонстрационный скрипт для YOLO Vision Sentinel
Показывает основные возможности системы детекции объектов
"""

import cv2
import numpy as np
import time
from yolo_detector import yolo_detector

def create_demo_scene():
    """Создание демонстрационной сцены с объектами"""
    # Создаем изображение 640x480
    scene = np.zeros((480, 640, 3), dtype=np.uint8)
    scene.fill(50)  # Темно-серый фон
    
    # Добавляем "землю"
    cv2.rectangle(scene, (0, 400), (640, 480), (34, 139, 34), -1)
    
    # Добавляем "небо" с градиентом
    for y in range(200):
        color = int(135 - y * 0.3)
        cv2.line(scene, (0, y), (640, y), (color, 206, 235), 1)
    
    # Добавляем "солнце"
    cv2.circle(scene, (500, 80), 30, (255, 255, 0), -1)
    
    # Добавляем "облака"
    cv2.ellipse(scene, (150, 100), (40, 20), 0, 0, 360, (255, 255, 255), -1)
    cv2.ellipse(scene, (180, 100), (35, 18), 0, 0, 360, (255, 255, 255), -1)
    cv2.ellipse(scene, (300, 120), (50, 25), 0, 0, 360, (255, 255, 255), -1)
    
    # Добавляем "деревья"
    cv2.rectangle(scene, (50, 350), (70, 400), (139, 69, 19), -1)  # Ствол
    cv2.circle(scene, (60, 340), 25, (0, 100, 0), -1)  # Крона
    
    cv2.rectangle(scene, (580, 360), (600, 400), (139, 69, 19), -1)  # Ствол
    cv2.circle(scene, (590, 350), 30, (0, 100, 0), -1)  # Крона
    
    return scene

def add_objects_to_scene(scene, frame_count):
    """Добавление движущихся объектов в сцену"""
    # "Человек" (простая фигура)
    person_x = 100 + int(50 * np.sin(frame_count * 0.1))
    person_y = 380
    
    # Тело
    cv2.rectangle(scene, (person_x-8, person_y-30), (person_x+8, person_y), (255, 220, 177), -1)
    # Голова
    cv2.circle(scene, (person_x, person_y-40), 12, (255, 220, 177), -1)
    # Ноги
    cv2.line(scene, (person_x-5, person_y), (person_x-8, person_y+20), (0, 0, 0), 3)
    cv2.line(scene, (person_x+5, person_y), (person_x+8, person_y+20), (0, 0, 0), 3)
    # Руки
    cv2.line(scene, (person_x-8, person_y-20), (person_x-15, person_y-10), (0, 0, 0), 3)
    cv2.line(scene, (person_x+8, person_y-20), (person_x+15, person_y-10), (0, 0, 0), 3)
    
    # "Машина" (прямоугольник)
    car_x = 300 + int(100 * np.sin(frame_count * 0.05))
    car_y = 370
    
    # Кузов
    cv2.rectangle(scene, (car_x-30, car_y-15), (car_x+30, car_y+5), (0, 0, 255), -1)
    # Колеса
    cv2.circle(scene, (car_x-20, car_y+8), 8, (0, 0, 0), -1)
    cv2.circle(scene, (car_x+20, car_y+8), 8, (0, 0, 0), -1)
    # Окна
    cv2.rectangle(scene, (car_x-25, car_y-12), (car_x+25, car_y-2), (173, 216, 230), -1)
    
    # "Собака" (овал)
    dog_x = 450 + int(30 * np.sin(frame_count * 0.15))
    dog_y = 385
    
    # Тело
    cv2.ellipse(scene, (dog_x, dog_y), (20, 12), 0, 0, 360, (139, 69, 19), -1)
    # Голова
    cv2.ellipse(scene, (dog_x, dog_y-15), (12, 8), 0, 0, 360, (139, 69, 19), -1)
    # Уши
    cv2.ellipse(scene, (dog_x-8, dog_y-20), (4, 8), 0, 0, 360, (139, 69, 19), -1)
    cv2.ellipse(scene, (dog_x+8, dog_y-20), (4, 8), 0, 0, 360, (139, 69, 19), -1)
    # Хвост
    cv2.line(scene, (dog_x+20, dog_y), (dog_x+30, dog_y-10), (139, 69, 19), 4)
    
    return scene

def run_demo():
    """Запуск демонстрации"""
    print("🎬 YOLO Vision Sentinel - Демонстрация")
    print("=" * 50)
    print("📹 Создание демонстрационной сцены...")
    print("🎯 Объекты: человек, машина, собака")
    print("⌨️ Нажмите 'q' для выхода")
    print("⌨️ Нажмите 's' для сохранения кадра")
    print("=" * 50)
    
    if not yolo_detector.is_initialized:
        print("❌ YOLO детектор не инициализирован")
        return
    
    frame_count = 0
    saved_frames = 0
    
    while True:
        # Создаем базовую сцену
        scene = create_demo_scene()
        
        # Добавляем движущиеся объекты
        scene = add_objects_to_scene(scene, frame_count)
        
        # Выполняем детекцию
        annotated_scene, detections = yolo_detector.detect_objects(scene)
        
        if annotated_scene is not None:
            # Добавляем информацию о детекциях
            info_text = f"Frame: {frame_count} | Objects: {len(detections)}"
            cv2.putText(annotated_scene, info_text, (10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            
            # Показываем результат
            cv2.imshow('YOLO Vision Sentinel - Demo', annotated_scene)
            
            # Обработка клавиш
            key = cv2.waitKey(30) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('s'):
                filename = f"demo_frame_{saved_frames:03d}.jpg"
                cv2.imwrite(filename, cv2.cvtColor(annotated_scene, cv2.COLOR_RGB2BGR))
                print(f"💾 Кадр сохранен: {filename}")
                saved_frames += 1
        
        frame_count += 1
        
        # Небольшая задержка для плавности
        time.sleep(0.05)
    
    cv2.destroyAllWindows()
    print(f"\n✅ Демонстрация завершена!")
    print(f"📊 Обработано кадров: {frame_count}")
    print(f"💾 Сохранено кадров: {saved_frames}")

def show_model_info():
    """Показ информации о модели"""
    print("🤖 Информация о YOLO модели:")
    print("-" * 30)
    
    info = yolo_detector.get_model_info()
    if info:
        print(f"📁 Путь к модели: {info['model_path']}")
        print(f"🔧 Устройство: {info['device']}")
        print(f"🎯 Порог уверенности: {info['confidence_threshold']}")
        print(f"📊 Количество классов: {info['num_classes']}")
        print(f"🏷️ Примеры классов: {', '.join(info['class_names'])}")
    else:
        print("❌ Информация о модели недоступна")

if __name__ == "__main__":
    print("🚀 YOLO Vision Sentinel - Демонстрация")
    print("=" * 50)
    
    # Показываем информацию о модели
    show_model_info()
    
    print("\n" + "=" * 50)
    
    # Запускаем демонстрацию
    run_demo()

