"""
Configuration settings for YOLO Vision Sentinel
"""

import os

class Config:
    """Base configuration class"""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    DEBUG = False
    TESTING = False
    
    # Database settings (for future use)
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///yolo_sentinel.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # YOLO settings (for future integration)
    YOLO_MODEL_PATH = os.environ.get('YOLO_MODEL_PATH') or 'models/yolo.pt'
    YOLO_CONFIDENCE_THRESHOLD = float(os.environ.get('YOLO_CONFIDENCE_THRESHOLD', '0.5'))
    YOLO_IOU_THRESHOLD = float(os.environ.get('YOLO_IOU_THRESHOLD', '0.45'))
    
    # Camera settings
    MAX_CAMERAS = int(os.environ.get('MAX_CAMERAS', '50'))
    CAMERA_TIMEOUT = int(os.environ.get('CAMERA_TIMEOUT', '30'))
    
    # Detection settings
    DETECTION_RETENTION_DAYS = int(os.environ.get('DETECTION_RETENTION_DAYS', '30'))
    MAX_DETECTIONS_PER_PAGE = int(os.environ.get('MAX_DETECTIONS_PER_PAGE', '50'))
    
    # File upload settings
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER') or 'static/uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'mp4', 'avi', 'mov'}

class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///yolo_sentinel_dev.db'

class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False
    SECRET_KEY = os.environ.get('SECRET_KEY')
    
    def __init__(self):
        if not self.SECRET_KEY:
            raise ValueError("SECRET_KEY environment variable must be set in production")

class TestingConfig(Config):
    """Testing configuration"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False

# Configuration dictionary
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}
