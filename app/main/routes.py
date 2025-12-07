from flask import Blueprint, render_template, flash, redirect, url_for
from flask_login import login_required, current_user
from app.models import Camera, Detection, SavedImage, Alert, db
from datetime import datetime

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
@login_required
def dashboard():
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Получаем детекции за сутки
    detections_today = Detection.query.join(Camera).filter(
        Detection.timestamp >= today_start,
        Camera.user_id == current_user.id
    ).all()
    
    # Статистика
    stats = {
        'active_cameras': Camera.query.filter_by(status='active', user_id=current_user.id).count(),
        'detections_today': len(detections_today),
        'people_count_today': len([d for d in detections_today if d.object_type.lower() in ['person', 'человек']]),
        'vehicles_count_today': len([d for d in detections_today if d.object_type.lower() in ['vehicle', 'car', 'truck', 'bus', 'motorcycle', 'bicycle', 'автомобиль', 'транспорт']]),
        'alerts_today': 0,
        'video_exports': 0
    }
    
    # Последние детекции
    recent_detections = Detection.query.join(Camera).filter(
        Camera.user_id == current_user.id
    ).order_by(Detection.timestamp.desc()).limit(4).all()
    
    # Уведомления
    notifications = [
        {
            'type': 'info',
            'title': 'Добро пожаловать!',
            'message': 'Система видеонаблюдения готова к работе',
            'time': 'только что'
        }
    ]
    
    return render_template('dashboard.html', 
                         stats=stats, 
                         recent_detections=recent_detections,
                         notifications=notifications)

@main_bp.route('/cameras')
@login_required
def cameras_page():
    cameras = Camera.query.filter_by(user_id=current_user.id).all()
    return render_template('cameras.html', cameras=cameras)

@main_bp.route('/detections')
@login_required
def detections_page():
    # Получаем детекции пользователя
    detections = Detection.query.join(Camera).filter(
        Camera.user_id == current_user.id
    ).order_by(Detection.timestamp.desc()).all()
    
    # Получаем детекции за текущие сутки (с начала дня)
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    detections_today = Detection.query.join(Camera).filter(
        Camera.user_id == current_user.id,
        Detection.timestamp >= today_start
    ).all()
    
    # Статистика детекций (всего) - используем case-insensitive сравнение
    detection_stats = {
        'total_detections': len(detections),
        'people_count': len([d for d in detections if d.object_type.lower() in ['person', 'человек']]),
        'vehicles_count': len([d for d in detections if d.object_type.lower() in ['vehicle', 'car', 'truck', 'bus', 'motorcycle', 'bicycle', 'автомобиль', 'транспорт']]),
        'avg_confidence': sum(d.confidence for d in detections) / len(detections) if detections else 0
    }
    
    # Статистика детекций за сутки - используем case-insensitive сравнение
    detection_stats_today = {
        'total_detections_today': len(detections_today),
        'people_count_today': len([d for d in detections_today if d.object_type.lower() in ['person', 'человек']]),
        'vehicles_count_today': len([d for d in detections_today if d.object_type.lower() in ['vehicle', 'car', 'truck', 'bus', 'motorcycle', 'bicycle', 'автомобиль', 'транспорт']]),
        'avg_confidence_today': sum(d.confidence for d in detections_today) / len(detections_today) if detections_today else 0
    }
    
    # Объединяем статистику
    detection_stats.update(detection_stats_today)
    
    return render_template('detections.html', 
                         detections=detections, 
                         detection_stats=detection_stats)

@main_bp.route('/camera/<int:camera_id>/view')
@login_required
def camera_view(camera_id):
    """Страница просмотра камеры с детекцией в реальном времени"""
    camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
    if not camera:
        flash('Камера не найдена', 'error')
        return redirect(url_for('main.cameras_page'))
    
    return render_template('camera_view.html', camera=camera)

@main_bp.route('/saved-images')
@login_required
def saved_images_page():
    """Страница просмотра сохраненных изображений"""
    # Получаем сохраненные изображения пользователя
    saved_images = SavedImage.query.join(Camera).filter(
        Camera.user_id == current_user.id
    ).order_by(SavedImage.timestamp.desc()).limit(50).all()
    
    # Список камер для фильтрации
    cameras = Camera.query.filter_by(user_id=current_user.id).all()
    
    # Статистика
    stats = {
        'total_images': len(saved_images),
        'suspicious_images': len([img for img in saved_images if img.is_suspicious]),
        'total_people': sum(int(img.person_count) for img in saved_images),
        'total_vehicles': sum(int(getattr(img, 'vehicle_count', 0)) for img in saved_images)
    }
    
    return render_template('saved_images.html', 
                         saved_images=saved_images, 
                         cameras=cameras,
                         stats=stats)

@main_bp.route('/alerts')
@login_required
def alerts_page():
    """Страница предупреждений"""
    # Получаем предупреждения пользователя
    alerts = Alert.query.join(Camera).filter(
        Camera.user_id == current_user.id
    ).order_by(Alert.timestamp.desc()).limit(50).all()
    
    # Статистика
    stats = {
        'total_alerts': len(alerts),
        'unresolved_alerts': len([alert for alert in alerts if not alert.is_resolved]),
        'suspicious_person_alerts': len([alert for alert in alerts if alert.alert_type == 'suspicious_person'])
    }
    
    return render_template('alerts.html', 
                         alerts=alerts, 
                         stats=stats)

@main_bp.route('/heatmaps')
@login_required
def heatmaps_page():
    """Страница просмотра тепловых карт"""
    # Получаем все камеры пользователя
    cameras = Camera.query.filter_by(user_id=current_user.id).all()
    
    return render_template('heatmaps.html', cameras=cameras)
