from flask import Blueprint, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from models import Camera, Detection, db
from datetime import datetime
import cv2
import numpy as np
from yolo_detector import yolo_detector
from background_detector import background_detector
from youtube_stream_detector import youtube_stream_detector

api_bp = Blueprint('api', __name__)

# API endpoints для камер
@api_bp.route('/api/cameras', methods=['GET'])
@login_required
def api_cameras():
    cameras = Camera.query.filter_by(user_id=current_user.id).all()
    return jsonify([{
        'id': c.id,
        'name': c.name,
        'description': c.description,
        'stream_url': c.stream_url,
        'status': c.status,
        'added_date': c.added_date.strftime('%Y-%m-%d')
    } for c in cameras])

@api_bp.route('/api/cameras', methods=['POST'])
@login_required
def api_add_camera():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        new_camera = Camera(
            name=data.get('name', ''),
            description=data.get('description', ''),
            stream_url=data.get('stream_url', ''),
            status='active' if data.get('active', True) else 'inactive',
            user_id=current_user.id
        )
        db.session.add(new_camera)
        db.session.commit()
        return jsonify({'success': True, 'camera_id': new_camera.id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/cameras/<int:camera_id>', methods=['GET'])
@login_required
def api_get_camera(camera_id):
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        return jsonify({
            'success': True,
            'camera': {
                'id': camera.id,
                'name': camera.name,
                'description': camera.description,
                'stream_url': camera.stream_url,
                'status': camera.status,
                'added_date': camera.added_date.strftime('%Y-%m-%d')
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/cameras/<int:camera_id>', methods=['PUT'])
@login_required
def api_update_camera(camera_id):
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        # Обновляем поля камеры
        if 'name' in data:
            camera.name = data['name']
        if 'description' in data:
            camera.description = data['description']
        if 'stream_url' in data:
            camera.stream_url = data['stream_url']
        if 'status' in data:
            camera.status = data['status']
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Camera updated successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/cameras/<int:camera_id>', methods=['DELETE'])
@login_required
def api_delete_camera(camera_id):
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        # Удаляем связанные детекции
        Detection.query.filter_by(camera_id=camera_id).delete()
        
        # Удаляем камеру
        db.session.delete(camera)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Camera deleted successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# API endpoints для детекций
@api_bp.route('/api/detections', methods=['GET'])
@login_required
def api_detections():
    detections = Detection.query.join(Camera).filter(
        Camera.user_id == current_user.id
    ).order_by(Detection.timestamp.desc()).all()
    
    return jsonify([{
        'id': d.id,
        'object_type': d.object_type,
        'camera_name': d.camera.name,
        'confidence': d.confidence,
        'timestamp': d.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
        'image_url': d.image_url
    } for d in detections])

@api_bp.route('/api/detections/recent', methods=['GET'])
@login_required
def api_recent_detections():
    """Получение последних детекций"""
    try:
        limit = request.args.get('limit', 10, type=int)
        
        detections = Detection.query.join(Camera).filter(
            Camera.user_id == current_user.id
        ).order_by(Detection.timestamp.desc()).limit(limit).all()
        
        return jsonify({
            'success': True,
            'detections': [{
                'id': d.id,
                'object_type': d.object_type,
                'confidence': d.confidence,
                'timestamp': d.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                'camera_name': d.camera.name,
                'image_url': d.image_url
            } for d in detections]
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# API endpoints для статистики
@api_bp.route('/api/stats', methods=['GET'])
@login_required
def api_stats():
    return jsonify({
        'active_cameras': Camera.query.filter_by(status='active', user_id=current_user.id).count(),
        'detections_today': Detection.query.join(Camera).filter(
            Detection.timestamp >= datetime.now().replace(hour=0, minute=0, second=0, microsecond=0),
            Camera.user_id == current_user.id
        ).count(),
        'alerts_today': 0,
        'video_exports': 0
    })

# YOLO Detection API endpoints
@api_bp.route('/api/detect', methods=['POST'])
@login_required
def api_detect_objects():
    """API для детекции объектов на загруженном изображении"""
    try:
        if 'image' not in request.files:
            return jsonify({'success': False, 'error': 'No image provided'}), 400
        
        file = request.files['image']
        if file.filename == '':
            return jsonify({'success': False, 'error': 'No image selected'}), 400
        
        # Читаем изображение
        image_data = file.read()
        nparr = np.frombuffer(image_data, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if image is None:
            return jsonify({'success': False, 'error': 'Invalid image format'}), 400
        
        # Выполняем детекцию
        annotated_image, detections = yolo_detector.detect_objects(image)
        
        if annotated_image is None:
            return jsonify({'success': False, 'error': 'Detection failed'}), 500
        
        # Конвертируем результат в base64
        result_image = yolo_detector.image_to_base64(annotated_image)
        
        return jsonify({
            'success': True,
            'detections': detections,
            'annotated_image': result_image,
            'detection_count': len(detections)
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# API endpoints для управления камерами
@api_bp.route('/api/cameras/<int:camera_id>/start', methods=['POST'])
@login_required
def api_start_camera(camera_id):
    """Запуск обработки видеопотока камеры"""
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        # Определяем тип камеры
        is_youtube = camera.stream_url and ('youtube.com' in camera.stream_url or 'youtu.be' in camera.stream_url)
        
        if is_youtube:
            # Для YouTube используем новый детектор стримов
            success = youtube_stream_detector.start_youtube_detection(
                camera_id=camera_id,
                youtube_url=camera.stream_url,
                user_id=current_user.id,
                db=db,
                Detection=Detection
            )
        else:
            # Для обычных камер используем фоновую детекцию
            success = background_detector.start_background_detection(
                camera_id=camera_id,
                camera_url=camera.stream_url or 0,
                user_id=current_user.id,
                db=db,
                Detection=Detection,
                Camera=Camera
            )
        
        if success:
            # Обновляем статус камеры
            camera.status = 'active'
            db.session.commit()
            
            return jsonify({'success': True, 'message': 'Camera started successfully'})
        else:
            return jsonify({'success': False, 'error': 'Failed to start camera'}), 500
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/cameras/<int:camera_id>/stop', methods=['POST'])
@login_required
def api_stop_camera(camera_id):
    """Остановка обработки видеопотока камеры"""
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        # Определяем тип камеры и останавливаем соответствующий процессор
        is_youtube = camera.stream_url and ('youtube.com' in camera.stream_url or 'youtu.be' in camera.stream_url)
        
        if is_youtube:
            # Останавливаем YouTube детектор стримов
            success = youtube_stream_detector.stop_youtube_detection(camera_id)
        else:
            # Останавливаем фоновую детекцию
            success = background_detector.stop_background_detection(camera_id)
        
        if success:
            # Обновляем статус камеры
            camera.status = 'offline'
            db.session.commit()
            
            return jsonify({'success': True, 'message': 'Camera stopped successfully'})
        else:
            return jsonify({'success': False, 'error': 'Camera not running'}), 400
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/cameras/<int:camera_id>/status', methods=['GET'])
@login_required
def api_camera_status(camera_id):
    """Получение статуса камеры"""
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        # Определяем тип камеры и получаем статус из соответствующего процессора
        is_youtube = camera.stream_url and ('youtube.com' in camera.stream_url or 'youtu.be' in camera.stream_url)
        
        if is_youtube:
            # Получаем статус YouTube детектора стримов
            stream_status = youtube_stream_detector.get_stream_status(camera_id)
        else:
            # Получаем статус фоновой детекции
            stream_status = background_detector.get_camera_status(camera_id)
        
        return jsonify({
            'success': True,
            'camera': {
                'id': camera.id,
                'name': camera.name,
                'status': camera.status,
                'stream_status': stream_status,
                'last_detection': stream_status.get('last_detection') if stream_status else None,
                'detection_count': stream_status.get('detection_count', 0) if stream_status else 0
            }
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# API endpoints для YOLO и фоновых процессов
@api_bp.route('/api/yolo/info', methods=['GET'])
@login_required
def api_yolo_info():
    """Получение информации о YOLO модели"""
    try:
        info = yolo_detector.get_model_info()
        if info:
            return jsonify({'success': True, 'model_info': info})
        else:
            return jsonify({'success': False, 'error': 'YOLO model not initialized'}), 500
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/background/status', methods=['GET'])
@login_required
def api_background_status():
    """Получение статуса фоновых детекций"""
    try:
        # Получаем статус всех активных камер
        active_cameras = background_detector.get_all_active_cameras()
        youtube_streams = youtube_stream_detector.get_all_active_streams()
        
        # Объединяем статусы
        all_statuses = {}
        for camera_id, status in active_cameras.items():
            all_statuses[camera_id] = {
                'type': 'background',
                'status': status['status'],
                'detection_count': status.get('detection_count', 0),
                'last_detection': status.get('last_detection')
            }
        
        for camera_id, status in youtube_streams.items():
            all_statuses[camera_id] = {
                'type': 'youtube',
                'status': status['status'],
                'detection_count': status.get('frame_count', 0),
                'last_detection': status.get('last_detection')
            }
        
        return jsonify({
            'success': True,
            'active_cameras': len(all_statuses),
            'background_cameras': len(active_cameras),
            'youtube_streams': len(youtube_streams),
            'statuses': all_statuses
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
