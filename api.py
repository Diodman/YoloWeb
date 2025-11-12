from flask import Blueprint, request, jsonify, flash, redirect, url_for, send_file
from flask_login import login_required, current_user
from models import Camera, Detection, SavedImage, Alert, db
from datetime import datetime
import cv2
import numpy as np
from yolo_detector import yolo_detector
from background_detector import background_detector
from youtube_stream_detector import youtube_stream_detector
from server_video_processor import server_processor
import os
import json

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
        camera_id = request.args.get('camera_id', type=int)
        
        query = Detection.query.join(Camera).filter(
            Camera.user_id == current_user.id
        )
        
        if camera_id:
            query = query.filter(Detection.camera_id == camera_id)
        
        detections = query.order_by(Detection.timestamp.desc()).limit(limit).all()
        
        return jsonify({
            'success': True,
            'detections': [{
                'id': d.id,
                'object_type': d.object_type,
                'confidence': d.confidence,
                'timestamp': d.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                'camera_name': d.camera.name,
                'camera_id': d.camera_id,
                'bbox_x1': d.bbox_x1,
                'bbox_y1': d.bbox_y1,
                'bbox_x2': d.bbox_x2,
                'bbox_y2': d.bbox_y2,
                'is_suspicious': d.is_suspicious,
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
            from flask import current_app
            app_context = current_app.app_context()
            print(f"[DEBUG] Starting YouTube detection with app_context for camera {camera_id}")
            success = youtube_stream_detector.start_youtube_detection(
                camera_id=camera_id,
                youtube_url=camera.stream_url,
                user_id=current_user.id,
                db=db,
                Detection=Detection,
                app_context=app_context
            )
        else:
            # Для обычных камер используем фоновую детекцию
            from flask import current_app
            app_context = current_app.app_context()
            success = background_detector.start_background_detection(
                camera_id=camera_id,
                camera_url=camera.stream_url or 0,
                user_id=current_user.id,
                db=db,
                Detection=Detection,
                Camera=Camera,
                app_context=app_context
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
        server_streams = server_processor.get_all_active_streams()
        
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
                'detection_count': status.get('detection_count', 0),
                'frame_count': status.get('frame_count', 0),
                'last_detection': status.get('last_detection'),
                'video_id': status.get('video_id'),
                'url': status.get('url')
            }
        
        for camera_id, status in server_streams.items():
            all_statuses[camera_id] = {
                'type': 'server',
                'status': status['status'],
                'detection_count': status.get('detection_count', 0),
                'last_detection': status.get('last_detection')
            }
        
        return jsonify({
            'success': True,
            'active_cameras': len(all_statuses),
            'background_cameras': len(active_cameras),
            'youtube_streams': len(youtube_streams),
            'server_streams': len(server_streams),
            'statuses': all_statuses
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# API endpoints для сохраненных изображений
@api_bp.route('/api/saved-images', methods=['GET'])
@login_required
def api_saved_images():
    """Получение списка сохраненных изображений"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        camera_id = request.args.get('camera_id', type=int)
        suspicious_only = request.args.get('suspicious_only', 'false').lower() == 'true'
        
        query = SavedImage.query.join(Camera).filter(Camera.user_id == current_user.id)
        
        if camera_id:
            query = query.filter(SavedImage.camera_id == camera_id)
        
        if suspicious_only:
            query = query.filter(SavedImage.is_suspicious == True)
        
        saved_images = query.order_by(SavedImage.timestamp.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'success': True,
            'images': [{
                'id': img.id,
                'camera_name': img.camera.name,
                'image_path': img.image_path,
                'timestamp': img.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                'person_count': int(img.person_count),
                'vehicle_count': int(getattr(img, 'vehicle_count', 0)),
                'total_objects': int(getattr(img, 'total_objects', img.person_count)),
                'is_suspicious': img.is_suspicious,
                'detection_ids': json.loads(img.detection_ids) if img.detection_ids else [],
                'object_types': json.loads(img.object_types) if getattr(img, 'object_types', None) else []
            } for img in saved_images.items],
            'pagination': {
                'page': saved_images.page,
                'pages': saved_images.pages,
                'per_page': saved_images.per_page,
                'total': saved_images.total
            }
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/saved-images/<int:image_id>', methods=['GET'])
@login_required
def api_get_saved_image(image_id):
    """Получение конкретного сохраненного изображения"""
    try:
        saved_image = SavedImage.query.join(Camera).filter(
            SavedImage.id == image_id,
            Camera.user_id == current_user.id
        ).first()
        
        if not saved_image:
            return jsonify({'success': False, 'error': 'Image not found'}), 404
        
        return jsonify({
            'success': True,
            'image': {
                'id': saved_image.id,
                'camera_name': saved_image.camera.name,
                'image_path': saved_image.image_path,
                'timestamp': saved_image.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                'person_count': saved_image.person_count,
                'is_suspicious': saved_image.is_suspicious,
                'detection_ids': json.loads(saved_image.detection_ids) if saved_image.detection_ids else []
            }
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/saved-images/<int:image_id>/download', methods=['GET'])
@login_required
def api_download_saved_image(image_id):
    """Скачивание сохраненного изображения"""
    try:
        saved_image = SavedImage.query.join(Camera).filter(
            SavedImage.id == image_id,
            Camera.user_id == current_user.id
        ).first()
        
        if not saved_image:
            return jsonify({'success': False, 'error': 'Image not found'}), 404
        
        # Проверяем существование файла
        if not os.path.exists(saved_image.image_path):
            return jsonify({'success': False, 'error': 'Image file not found'}), 404
        
        # Читаем файл
        with open(saved_image.image_path, 'rb') as f:
            image_data = f.read()
        
        # Создаем имя файла для скачивания
        filename = f"detection_{saved_image.id}_{saved_image.timestamp.strftime('%Y%m%d_%H%M%S')}.jpg"
        
        # Возвращаем файл
        from flask import send_file
        from io import BytesIO
        
        return send_file(
            BytesIO(image_data),
            mimetype='image/jpeg',
            as_attachment=True,
            download_name=filename
        )
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# API endpoints для предупреждений
@api_bp.route('/api/alerts', methods=['GET'])
@login_required
def api_alerts():
    """Получение списка предупреждений"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        camera_id = request.args.get('camera_id', type=int)
        unresolved_only = request.args.get('unresolved_only', 'false').lower() == 'true'
        
        query = Alert.query.join(Camera).filter(Camera.user_id == current_user.id)
        
        if camera_id:
            query = query.filter(Alert.camera_id == camera_id)
        
        if unresolved_only:
            query = query.filter(Alert.is_resolved == False)
        
        alerts = query.order_by(Alert.timestamp.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'success': True,
            'alerts': [{
                'id': alert.id,
                'camera_name': alert.camera.name,
                'alert_type': alert.alert_type,
                'message': alert.message,
                'timestamp': alert.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                'is_resolved': alert.is_resolved,
                'resolved_at': alert.resolved_at.strftime('%Y-%m-%d %H:%M:%S') if alert.resolved_at else None,
                'detection_id': alert.detection_id
            } for alert in alerts.items],
            'pagination': {
                'page': alerts.page,
                'pages': alerts.pages,
                'per_page': alerts.per_page,
                'total': alerts.total
            }
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/alerts/<int:alert_id>/resolve', methods=['POST'])
@login_required
def api_resolve_alert(alert_id):
    """Отметка предупреждения как решенного"""
    try:
        alert = Alert.query.join(Camera).filter(
            Alert.id == alert_id,
            Camera.user_id == current_user.id
        ).first()
        
        if not alert:
            return jsonify({'success': False, 'error': 'Alert not found'}), 404
        
        alert.is_resolved = True
        alert.resolved_at = datetime.now()
        alert.resolved_by = current_user.id
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Alert resolved successfully'})
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# API endpoints для серверной обработки видео
@api_bp.route('/api/cameras/<int:camera_id>/start-server', methods=['POST'])
@login_required
def api_start_server_processing(camera_id):
    """Запуск серверной обработки видеопотока"""
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        success = server_processor.start_video_processing(
            camera_id=camera_id,
            camera_url=camera.stream_url or 0,
            user_id=current_user.id
        )
        
        if success:
            camera.status = 'active'
            db.session.commit()
            return jsonify({'success': True, 'message': 'Server processing started successfully'})
        else:
            return jsonify({'success': False, 'error': 'Failed to start server processing'}), 500
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/cameras/<int:camera_id>/stop-server', methods=['POST'])
@login_required
def api_stop_server_processing(camera_id):
    """Остановка серверной обработки видеопотока"""
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        success = server_processor.stop_video_processing(camera_id)
        
        if success:
            camera.status = 'offline'
            db.session.commit()
            return jsonify({'success': True, 'message': 'Server processing stopped successfully'})
        else:
            return jsonify({'success': False, 'error': 'Server processing not running'}), 400
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# API endpoints для статистики обнаружений
@api_bp.route('/api/cameras/<int:camera_id>/detection-stats', methods=['GET'])
@login_required
def api_get_camera_detection_stats(camera_id):
    """Получение статистики обнаружений для камеры"""
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        # Получаем статистику из серверного процессора
        stats = server_processor.get_camera_detection_summary(camera_id)
        
        # Получаем статистику из базы данных за текущие сутки (с начала дня)
        from datetime import datetime, timedelta
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
        db_stats = db.session.query(
            Detection.object_type,
            db.func.count(Detection.id).label('count')
        ).filter(
            Detection.camera_id == camera_id,
            Detection.timestamp >= today_start
        ).group_by(Detection.object_type).all()
        
        db_summary = {
            'total_detections_24h': sum(row.count for row in db_stats),
            'people_count_24h': sum(row.count for row in db_stats if row.object_type.lower() in ['person', 'человек']),
            'vehicles_count_24h': sum(row.count for row in db_stats if row.object_type.lower() in ['vehicle', 'car', 'truck', 'bus', 'motorcycle', 'bicycle', 'автомобиль', 'транспорт']),
            'detection_types_24h': {row.object_type: row.count for row in db_stats}
        }
        
        return jsonify({
            'success': True,
            'camera_id': camera_id,
            'camera_name': camera.name,
            'realtime_stats': stats,
            'database_stats_24h': db_summary
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/detection-stats/overview', methods=['GET'])
@login_required
def api_get_overall_detection_stats():
    """Получение общей статистики обнаружений для всех камер пользователя"""
    try:
        # Получаем все камеры пользователя
        cameras = Camera.query.filter_by(user_id=current_user.id).all()
        camera_ids = [c.id for c in cameras]
        
        # Получаем статистику из базы данных за текущие сутки (с начала дня)
        from datetime import datetime, timedelta
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
        total_stats = {
            'total_cameras': len(cameras),
            'active_cameras': len([c for c in cameras if c.status == 'active']),
            'total_detections_24h': 0,
            'people_count_24h': 0,
            'vehicles_count_24h': 0,
            'detection_types_24h': {},
            'camera_stats': {}
        }
        
        for camera in cameras:
            camera_stats = db.session.query(
                Detection.object_type,
                db.func.count(Detection.id).label('count')
            ).filter(
                Detection.camera_id == camera.id,
                Detection.timestamp >= today_start
            ).group_by(Detection.object_type).all()
            
            camera_summary = {
                'camera_name': camera.name,
                'status': camera.status,
                'total_detections': sum(row.count for row in camera_stats),
                'people_count': sum(row.count for row in camera_stats if row.object_type.lower() in ['person', 'человек']),
                'vehicles_count': sum(row.count for row in camera_stats if row.object_type.lower() in ['vehicle', 'car', 'truck', 'bus', 'motorcycle', 'bicycle', 'автомобиль', 'транспорт']),
                'detection_types': {row.object_type: row.count for row in camera_stats}
            }
            
            total_stats['camera_stats'][camera.id] = camera_summary
            total_stats['total_detections_24h'] += camera_summary['total_detections']
            total_stats['people_count_24h'] += camera_summary['people_count']
            total_stats['vehicles_count_24h'] += camera_summary['vehicles_count']
            
            # Объединяем типы обнаружений
            for obj_type, count in camera_summary['detection_types'].items():
                if obj_type not in total_stats['detection_types_24h']:
                    total_stats['detection_types_24h'][obj_type] = 0
                total_stats['detection_types_24h'][obj_type] += count
        
        return jsonify({
            'success': True,
            'overview': total_stats
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/saved-images/<int:image_id>/view', methods=['GET'])
@login_required
def api_view_saved_image(image_id):
    """Просмотр сохраненного изображения"""
    try:
        saved_image = SavedImage.query.join(Camera).filter(
            SavedImage.id == image_id,
            Camera.user_id == current_user.id
        ).first()
        
        if not saved_image:
            return jsonify({'success': False, 'error': 'Image not found'}), 404
        
        # Проверяем существование файла
        if not os.path.exists(saved_image.image_path):
            return jsonify({'success': False, 'error': 'Image file not found'}), 404
        
        # Возвращаем изображение для просмотра
        from flask import send_file
        return send_file(saved_image.image_path, mimetype='image/jpeg')
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
