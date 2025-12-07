import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or f'sqlite:///{os.path.abspath("instance/yolo_sentinel.db")}'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # По умолчанию False для безопасности (можно включить через FLASK_DEBUG=true)
    DEBUG = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    
    # Настройки для серверной обработки
    SAVED_IMAGES_DIR = os.environ.get('SAVED_IMAGES_DIR') or 'static/saved_images'
    MAX_SAVED_IMAGES = int(os.environ.get('MAX_SAVED_IMAGES', '1000'))
    SAVE_INTERVAL = int(os.environ.get('SAVE_INTERVAL', '300'))  # 5 минут в секундах
    
    # Настройки YOLO
    YOLO_MODEL_PATH = os.environ.get('YOLO_MODEL_PATH') or os.path.join('model', 'yolov8m.pt')
    YOLO_CONFIDENCE_THRESHOLD = float(os.environ.get('YOLO_CONFIDENCE_THRESHOLD', '0.25'))
    SUSPICIOUS_THRESHOLD = float(os.environ.get('SUSPICIOUS_THRESHOLD', '0.8'))
    
    # Настройки для продакшена
    HOST = os.environ.get('HOST', '0.0.0.0')
    PORT = int(os.environ.get('PORT', '5000'))