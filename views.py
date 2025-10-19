from flask import Blueprint, render_template, flash, redirect, url_for
from flask_login import login_required, current_user
from models import Camera, Detection, db
from datetime import datetime

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
@login_required
def dashboard():
    # Статистика
    stats = {
        'active_cameras': Camera.query.filter_by(status='active', user_id=current_user.id).count(),
        'detections_today': Detection.query.join(Camera).filter(
            Detection.timestamp >= datetime.now().replace(hour=0, minute=0, second=0, microsecond=0),
            Camera.user_id == current_user.id
        ).count(),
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
    
    # Статистика детекций
    detection_stats = {
        'total_detections': len(detections),
        'people_count': len([d for d in detections if d.object_type == 'Person']),
        'vehicles_count': len([d for d in detections if d.object_type == 'Vehicle']),
        'avg_confidence': sum(d.confidence for d in detections) / len(detections) if detections else 0
    }
    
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
