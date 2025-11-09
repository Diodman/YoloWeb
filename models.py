from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Camera(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    stream_url = db.Column(db.String(200))
    status = db.Column(db.String(20), default='offline')
    added_date = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class Detection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    object_type = db.Column(db.String(50), nullable=False)
    confidence = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    image_url = db.Column(db.String(200), nullable=True)  # Оставлено для обратной совместимости, но не используется
    camera_id = db.Column(db.Integer, db.ForeignKey('camera.id'), nullable=False)
    camera = db.relationship('Camera', backref='detections')
    is_suspicious = db.Column(db.Boolean, default=False)
    bbox_x1 = db.Column(db.Integer, nullable=False)
    bbox_y1 = db.Column(db.Integer, nullable=False)
    bbox_x2 = db.Column(db.Integer, nullable=False)
    bbox_y2 = db.Column(db.Integer, nullable=False)

class SavedImage(db.Model):
    """Модель для сохранения фото с выделенными объектами каждые 5 минут"""
    id = db.Column(db.Integer, primary_key=True)
    camera_id = db.Column(db.Integer, db.ForeignKey('camera.id'), nullable=False)
    camera = db.relationship('Camera', backref='saved_images')
    image_path = db.Column(db.String(500), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    person_count = db.Column(db.Integer, default=0)
    vehicle_count = db.Column(db.Integer, default=0)
    total_objects = db.Column(db.Integer, default=0)
    is_suspicious = db.Column(db.Boolean, default=False)
    detection_ids = db.Column(db.Text)  # JSON строка с ID детекций
    object_types = db.Column(db.Text)  # JSON строка с типами объектов

class Alert(db.Model):
    """Модель для предупреждений о подозрительных людях"""
    id = db.Column(db.Integer, primary_key=True)
    camera_id = db.Column(db.Integer, db.ForeignKey('camera.id'), nullable=False)
    camera = db.relationship('Camera', backref='alerts')
    detection_id = db.Column(db.Integer, db.ForeignKey('detection.id'), nullable=False)
    detection = db.relationship('Detection', backref='alerts')
    alert_type = db.Column(db.String(50), nullable=False)  # 'suspicious_person', 'unauthorized_access', etc.
    message = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    is_resolved = db.Column(db.Boolean, default=False)
    resolved_at = db.Column(db.DateTime)
    resolved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    resolved_user = db.relationship('User', backref='resolved_alerts')
