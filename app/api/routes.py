from flask import Blueprint, request, jsonify, flash, redirect, url_for, send_file, send_from_directory
from flask_login import login_required, current_user
from app.models import Camera, Detection, SavedImage, Alert, db
from datetime import datetime
import cv2
import numpy as np
from app.detector.yolo_detector import yolo_detector
from app.detector.background_detector import background_detector
from app.detector.youtube_stream_detector import youtube_stream_detector
from app.camera.server_video_processor import server_processor
import os
import json
from pathlib import Path
import mimetypes
import base64
from io import BytesIO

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
        # Если указана ссылка на поток и камера помечена как активная,
        # попытаться сразу запустить серверную обработку (поддерживает rtsp://, http:// и локальные файлы).
        started = False
        try:
            if new_camera.stream_url and new_camera.status == 'active':
                started = server_processor.start_video_processing(
                    camera_id=new_camera.id,
                    camera_url=new_camera.stream_url,
                    user_id=current_user.id
                )
                # Если не удалось запустить обработку, пометим камеру как offline
                if not started:
                    new_camera.status = 'offline'
                    db.session.commit()
        except Exception as e:
            # Не прерываем создание камеры из-за проблем со стартом процессора
            try:
                new_camera.status = 'offline'
                db.session.commit()
            except:
                db.session.rollback()
            print(f"[WARN] Failed to auto-start server processing for camera {new_camera.id}: {e}")

        return jsonify({'success': True, 'camera_id': new_camera.id, 'processing_started': bool(started)})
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
        'camera_id': d.camera_id,
        'confidence': d.confidence,
        'timestamp': d.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
        'bbox_x1': d.bbox_x1,
        'bbox_y1': d.bbox_y1,
        'bbox_x2': d.bbox_x2,
        'bbox_y2': d.bbox_y2,
        'is_suspicious': d.is_suspicious
    } for d in detections])

@api_bp.route('/api/detections/<int:detection_id>', methods=['GET'])
@login_required
def api_get_detection(detection_id):
    """Получение одной детекции (координаты, тип, время, дата, камера, id)"""
    try:
        detection = Detection.query.join(Camera).filter(
            Detection.id == detection_id,
            Camera.user_id == current_user.id
        ).first()
        if not detection:
            return jsonify({'success': False, 'error': 'Detection not found'}), 404

        return jsonify({
            'success': True,
            'detection': {
                'id': detection.id,
                'object_type': detection.object_type,
                'camera_name': detection.camera.name,
                'camera_id': detection.camera_id,
                'confidence': detection.confidence,
                'timestamp': detection.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                'bbox_x1': detection.bbox_x1,
                'bbox_y1': detection.bbox_y1,
                'bbox_x2': detection.bbox_x2,
                'bbox_y2': detection.bbox_y2,
                'is_suspicious': detection.is_suspicious
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/detections/<int:detection_id>/view', methods=['GET'])
@login_required
def api_view_detection_image(detection_id):
    """Отдать изображение детекции. Теперь изображения не сохраняются, ищем только в SavedImage"""
    try:
        detection = Detection.query.join(Camera).filter(
            Detection.id == detection_id,
            Camera.user_id == current_user.id
        ).first()
        if not detection:
            return jsonify({'success': False, 'error': 'Detection not found'}), 404

        # Ищем сохраненное изображение, содержащее эту детекцию
        from app.models import SavedImage
        candidates = SavedImage.query.join(Camera).filter(
            Camera.user_id == current_user.id,
            SavedImage.detection_ids.isnot(None)
        ).order_by(SavedImage.timestamp.desc()).limit(200).all()

        for img in candidates:
            try:
                ids = json.loads(img.detection_ids) if img.detection_ids else []
                if detection_id in ids and img.image_path and os.path.exists(img.image_path):
                    return send_file(img.image_path, mimetype='image/jpeg')
            except Exception:
                continue

        return jsonify({'success': False, 'error': 'Image not available. Images are no longer saved with detections.'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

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
                'is_suspicious': d.is_suspicious
            } for d in detections]
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# API endpoints для статистики
@api_bp.route('/api/stats', methods=['GET'])
@login_required
def api_stats():
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Получаем детекции за сутки
    detections_today = Detection.query.join(Camera).filter(
        Detection.timestamp >= today_start,
        Camera.user_id == current_user.id
    ).all()
    
    return jsonify({
        'active_cameras': Camera.query.filter_by(status='active', user_id=current_user.id).count(),
        'detections_today': len(detections_today),
        'people_count_today': len([d for d in detections_today if d.object_type.lower() in ['person', 'человек']]),
        'vehicles_count_today': len([d for d in detections_today if d.object_type.lower() in ['vehicle', 'car', 'truck', 'bus', 'motorcycle', 'bicycle', 'автомобиль', 'транспорт']]),
        'alerts_today': 0,
        'video_exports': 0
    })

# API endpoint для метрик производительности системы
@api_bp.route('/api/system-metrics', methods=['GET'])
@login_required
def api_system_metrics():
    """Получение метрик производительности системы (CPU, RAM, GPU)"""
    try:
        import psutil
        import torch
        
        # CPU метрики
        cpu_percent = psutil.cpu_percent(interval=0.1)
        cpu_count = psutil.cpu_count()
        cpu_freq = psutil.cpu_freq()
        
        # RAM метрики
        memory = psutil.virtual_memory()
        ram_total_gb = memory.total / (1024**3)
        ram_used_gb = memory.used / (1024**3)
        ram_percent = memory.percent
        ram_available_gb = memory.available / (1024**3)
        
        # GPU метрики (если доступны)
        gpu_info = {}
        
        # Сначала пробуем через torch.cuda
        gpu_available = torch.cuda.is_available()
        
        if gpu_available:
            try:
                gpu_count = torch.cuda.device_count()
                if gpu_count > 0:
                    gpu_name = torch.cuda.get_device_name(0)
                    gpu_memory_total = torch.cuda.get_device_properties(0).total_memory / (1024**3)
                    gpu_memory_allocated = torch.cuda.memory_allocated(0) / (1024**3)
                    gpu_memory_reserved = torch.cuda.memory_reserved(0) / (1024**3)
                    gpu_memory_percent = (gpu_memory_reserved / gpu_memory_total * 100) if gpu_memory_total > 0 else 0
                    
                    gpu_info = {
                        'available': True,
                        'count': gpu_count,
                        'name': gpu_name,
                        'memory_total_gb': round(gpu_memory_total, 2),
                        'memory_allocated_gb': round(gpu_memory_allocated, 2),
                        'memory_reserved_gb': round(gpu_memory_reserved, 2),
                        'memory_percent': round(gpu_memory_percent, 1)
                    }
                else:
                    gpu_info = {
                        'available': False,
                        'message': 'GPU устройства не найдены через PyTorch'
                    }
            except Exception as e:
                gpu_info = {
                    'available': False,
                    'message': f'Ошибка получения данных GPU через PyTorch: {str(e)}'
                }
        
        # Если torch.cuda не доступен, пробуем через nvidia-smi
        if not gpu_available or not gpu_info.get('available', False):
            try:
                import subprocess
                import json
                import platform
                
                # Пробуем получить информацию через nvidia-smi
                if platform.system() == 'Windows':
                    result = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total,memory.used,memory.free', '--format=csv,noheader,nounits'], 
                                          capture_output=True, text=True, timeout=5)
                else:
                    result = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total,memory.used,memory.free', '--format=csv,noheader,nounits'], 
                                          capture_output=True, text=True, timeout=5)
                
                if result.returncode == 0 and result.stdout.strip():
                    lines = result.stdout.strip().split('\n')
                    if lines and lines[0]:
                        # Парсим первую строку (первый GPU)
                        parts = [p.strip() for p in lines[0].split(',')]
                        if len(parts) >= 4:
                            gpu_name = parts[0]
                            memory_total_mb = float(parts[1])
                            memory_used_mb = float(parts[2])
                            memory_free_mb = float(parts[3])
                            
                            memory_total_gb = memory_total_mb / 1024
                            memory_used_gb = memory_used_mb / 1024
                            memory_percent = (memory_used_mb / memory_total_mb * 100) if memory_total_mb > 0 else 0
                            
                            gpu_info = {
                                'available': True,
                                'count': len(lines),
                                'name': gpu_name,
                                'memory_total_gb': round(memory_total_gb, 2),
                                'memory_allocated_gb': round(memory_used_gb, 2),
                                'memory_reserved_gb': round(memory_used_gb, 2),
                                'memory_percent': round(memory_percent, 1),
                                'source': 'nvidia-smi'
                            }
            except FileNotFoundError:
                # nvidia-smi не найден
                if not gpu_info.get('available', False):
                    gpu_info = {
                        'available': False,
                        'message': 'GPU не доступен (nvidia-smi не найден, возможно CUDA драйверы не установлены)'
                    }
            except subprocess.TimeoutExpired:
                if not gpu_info.get('available', False):
                    gpu_info = {
                        'available': False,
                        'message': 'Таймаут при проверке GPU через nvidia-smi'
                    }
            except Exception as e:
                # Если nvidia-smi не сработал, но torch.cuda тоже не доступен
                if not gpu_info.get('available', False):
                    # Проверяем, установлена ли CPU-only версия PyTorch
                    try:
                        torch_version = torch.__version__
                        cuda_version = torch.version.cuda if hasattr(torch.version, 'cuda') else None
                        if cuda_version is None:
                            gpu_info = {
                                'available': False,
                                'message': f'GPU не доступен (установлена CPU-only версия PyTorch {torch_version}). Установите версию с поддержкой CUDA.'
                            }
                        else:
                            gpu_info = {
                                'available': False,
                                'message': f'GPU не доступен (PyTorch {torch_version} с CUDA {cuda_version}, но CUDA устройства не обнаружены)'
                            }
                    except:
                        if not gpu_info.get('available', False):
                            gpu_info = {
                                'available': False,
                                'message': f'GPU не доступен. Ошибка: {str(e)}'
                            }
        
        # Убеждаемся, что gpu_info всегда установлен
        if not gpu_info or 'available' not in gpu_info:
            gpu_info = {
                'available': False,
                'message': 'GPU не доступен (не удалось определить статус)'
            }
        
        # Диск метрики
        disk = psutil.disk_usage('/')
        disk_total_gb = disk.total / (1024**3)
        disk_used_gb = disk.used / (1024**3)
        disk_percent = disk.percent
        disk_free_gb = disk.free / (1024**3)
        
        return jsonify({
            'success': True,
            'cpu': {
                'percent': round(cpu_percent, 1),
                'count': cpu_count,
                'frequency_mhz': round(cpu_freq.current, 0) if cpu_freq else None
            },
            'ram': {
                'total_gb': round(ram_total_gb, 2),
                'used_gb': round(ram_used_gb, 2),
                'available_gb': round(ram_available_gb, 2),
                'percent': round(ram_percent, 1)
            },
            'gpu': gpu_info,
            'disk': {
                'total_gb': round(disk_total_gb, 2),
                'used_gb': round(disk_used_gb, 2),
                'free_gb': round(disk_free_gb, 2),
                'percent': round(disk_percent, 1)
            }
        })
    except ImportError:
        return jsonify({
            'success': False,
            'error': 'psutil не установлен. Установите: pip install psutil'
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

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

# ===== Локальные видео из папки video =====
@api_bp.route('/api/videos', methods=['GET'])
@login_required
def api_list_videos():
    """Список видеофайлов в папке video"""
    try:
        project_root = Path(__file__).resolve().parents[2]
        video_dir = project_root / 'video'
        video_dir.mkdir(parents=True, exist_ok=True)
        exts = {'.mp4', '.webm', '.mkv', '.avi', '.mov'}
        files = []
        for p in sorted(video_dir.glob('*')):
            if p.is_file() and p.suffix.lower() in exts:
                files.append({
                    'name': p.name,
                    'size': p.stat().st_size
                })
        return jsonify({'success': True, 'files': files})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/videos/<path:filename>', methods=['GET'])
@login_required
def serve_video(filename):
    """Отдача видеофайла из папки video для воспроизведения в браузере"""
    try:
        project_root = Path(__file__).resolve().parents[2]
        video_dir = project_root / 'video'
        video_dir.mkdir(parents=True, exist_ok=True)

        # Нормализуем и проверяем, что файл остаётся внутри каталога video
        requested = Path(filename)
        # Разрешаем только файлы из корня папки video (без поддиректорий)
        safe_path = (video_dir / requested.name).resolve()
        if video_dir.resolve() != safe_path.parent:
            return jsonify({'success': False, 'error': 'Invalid path'}), 400
        if not safe_path.exists() or not safe_path.is_file():
            return jsonify({'success': False, 'error': 'File not found'}), 404

        # Определяем MIME с запасными вариантами для популярных контейнеров
        ext = safe_path.suffix.lower()
        mime, _ = mimetypes.guess_type(safe_path.name)
        if not mime:
            mime_map = {
                '.mp4': 'video/mp4',
                '.m4v': 'video/mp4',
                '.webm': 'video/webm',
                '.ogv': 'video/ogg',
                '.mov': 'video/quicktime',
                '.avi': 'video/x-msvideo',
                '.mkv': 'video/x-matroska',
                '.m3u8': 'application/vnd.apple.mpegurl',  # HLS playlist
                '.ts': 'video/mp2t',  # HLS segment
            }
            mime = mime_map.get(ext, 'application/octet-stream')

        # Специальная обработка для HLS файлов
        if ext == '.m3u8':
            # Читаем содержимое .m3u8 файла
            with open(safe_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            response = send_file(
                BytesIO(content.encode('utf-8')),
                mimetype='application/vnd.apple.mpegurl',
                as_attachment=False
            )
            # HLS плейлисты не должны кэшироваться
            response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            response.headers['Pragma'] = 'no-cache'
            response.headers['Expires'] = '0'
            # CORS заголовки для кросс-доменных запросов
            response.headers['Access-Control-Allow-Origin'] = '*'
            response.headers['Access-Control-Allow-Methods'] = 'GET, HEAD, OPTIONS'
            response.headers['Access-Control-Allow-Headers'] = 'Range'
            return response
        elif ext == '.ts':
            # HLS сегменты
            response = send_file(safe_path, as_attachment=False, conditional=True, mimetype='video/mp2t')
            response.headers['Accept-Ranges'] = 'bytes'
            # Сегменты можно кэшировать ненадолго
            response.headers['Cache-Control'] = 'public, max-age=3600'
            # CORS заголовки
            response.headers['Access-Control-Allow-Origin'] = '*'
            response.headers['Access-Control-Allow-Methods'] = 'GET, HEAD, OPTIONS'
            response.headers['Access-Control-Allow-Headers'] = 'Range'
            return response

        # Отдаём файл напрямую, чтобы корректно работали Range-запросы (206 Partial Content)
        response = send_file(safe_path, as_attachment=False, conditional=True, mimetype=mime)
        # Явно разрешаем диапазонные запросы для HTML5 video
        response.headers['Accept-Ranges'] = 'bytes'
        # Небольшой кэш, чтобы улучшить воспроизведение
        response.headers['Cache-Control'] = 'public, max-age=3600'
        return response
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
        import sys
        print(f"[API] Received request to start server processing for camera {camera_id}")
        sys.stdout.flush()
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            print(f"[API] [ERROR] Camera {camera_id} not found")
            sys.stdout.flush()
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        print(f"[API] Camera found: ID={camera.id}, URL={camera.stream_url}, Status={camera.status}")
        sys.stdout.flush()
        print(f"[API] Calling server_processor.start_video_processing...")
        sys.stdout.flush()
        
        # Получаем контекст приложения для передачи в поток
        from flask import current_app
        app = current_app._get_current_object()
        
        success = server_processor.start_video_processing(
            camera_id=camera_id,
            camera_url=camera.stream_url or 0,
            user_id=current_user.id,
            app=app  # Передаем объект приложения
        )
        
        print(f"[API] start_video_processing returned: {success}")
        sys.stdout.flush()
        
        if success:
            camera.status = 'active'
            db.session.commit()
            print(f"[API] [OK] Server processing started successfully for camera {camera_id}")
            sys.stdout.flush()
            return jsonify({'success': True, 'message': 'Server processing started successfully'})
        else:
            print(f"[API] [ERROR] Failed to start server processing for camera {camera_id}")
            sys.stdout.flush()
            return jsonify({'success': False, 'error': 'Failed to start server processing'}), 500
    
    except Exception as e:
        import sys
        print(f"[API] [EXCEPTION] Error starting server processing: {e}")
        sys.stdout.flush()
        import traceback
        traceback.print_exc()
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

@api_bp.route('/api/cameras/<int:camera_id>/stream', methods=['GET'])
@login_required
def api_camera_stream(camera_id):
    """MJPEG поток обработанных кадров с детекциями"""
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        from flask import Response
        import time
        import numpy as np
        
        def generate_stream():
            """Генератор для MJPEG потока"""
            frame_count = 0
            while True:
                frame = server_processor.get_latest_frame(camera_id)
                if frame is not None:
                    # Кодируем кадр в JPEG
                    ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                    if ret:
                        frame_bytes = buffer.tobytes()
                        yield (b'--frame\r\n'
                               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                        frame_count += 1
                else:
                    # Если кадров еще нет, отправляем placeholder или черный кадр
                    if frame_count == 0:
                        # Создаем черный кадр 640x480
                        placeholder = np.zeros((480, 640, 3), dtype=np.uint8)
                        cv2.putText(placeholder, 'Waiting for frames...', (50, 240),
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                        ret, buffer = cv2.imencode('.jpg', placeholder, [cv2.IMWRITE_JPEG_QUALITY, 85])
                        if ret:
                            frame_bytes = buffer.tobytes()
                            yield (b'--frame\r\n'
                                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                
                # Небольшая задержка для стабильности потока (10 FPS)
                time.sleep(0.1)
        
        return Response(
            generate_stream(),
            mimetype='multipart/x-mixed-replace; boundary=frame'
        )
    
    except Exception as e:
        print(f"[ERROR] Stream error for camera {camera_id}: {e}")
        import traceback
        traceback.print_exc()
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
        
        # Получаем статистику из базы данных за текущие сутки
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
        
        # Получаем последние детекции (за последний час) для realtime статистики
        one_hour_ago = datetime.now() - timedelta(hours=1)
        recent_detections = Detection.query.filter(
            Detection.camera_id == camera_id,
            Detection.timestamp >= one_hour_ago
        ).count()
        
        # Для YouTube или других камер, обрабатываемых отдельно, используем данные из БД
        is_youtube = camera.stream_url and ('youtube.com' in camera.stream_url or 'youtu.be' in camera.stream_url)
        if is_youtube or stats.get('total_detections', 0) == 0:
            # Используем реальные данные из БД за последний час
            recent_stats = db.session.query(
                Detection.object_type,
                db.func.count(Detection.id).label('count')
            ).filter(
                Detection.camera_id == camera_id,
                Detection.timestamp >= one_hour_ago
            ).group_by(Detection.object_type).all()
            
            realtime_stats = {
                'total_detections': sum(row.count for row in recent_stats),
                'people_count': sum(row.count for row in recent_stats if row.object_type.lower() in ['person', 'человек']),
                'vehicles_count': sum(row.count for row in recent_stats if row.object_type.lower() in ['vehicle', 'car', 'truck', 'bus', 'motorcycle', 'bicycle', 'автомобиль', 'транспорт']),
                'other_objects': sum(row.count for row in recent_stats if row.object_type.lower() not in ['person', 'car', 'truck', 'bus', 'motorcycle', 'bicycle', 'vehicle', 'человек', 'автомобиль', 'транспорт']),
                'last_update': datetime.now().isoformat() if recent_stats else None,
                'detection_types': {row.object_type: row.count for row in recent_stats}
            }
        else:
            # Используем статистику из server_processor
            realtime_stats = stats
        
        return jsonify({
            'success': True,
            'camera_id': camera_id,
            'camera_name': camera.name,
            'realtime_stats': realtime_stats,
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

# API endpoints для тепловой карты
@api_bp.route('/api/cameras/<int:camera_id>/heatmap', methods=['GET'])
@login_required
def api_get_heatmap(camera_id):
    """Получение тепловой карты для камеры"""
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        # Параметры запроса
        width = request.args.get('width', type=int)
        height = request.args.get('height', type=int)
        time_range_hours = request.args.get('hours', type=int)  # Если None, берет все данные
        alpha = request.args.get('alpha', 0.5, type=float)
        
        # Импортируем генератор тепловой карты
        from app.camera.heatmap_generator import heatmap_generator
        
        # Генерируем тепловую карту
        heatmap = heatmap_generator.generate_heatmap(
            camera_id=camera_id,
            width=width,
            height=height,
            time_range_hours=time_range_hours
        )
        
        if heatmap is None:
            return jsonify({'success': False, 'error': 'Failed to generate heatmap'}), 500
        
        # Конвертируем в base64 для отправки
        ret, buffer = cv2.imencode('.png', heatmap)
        if not ret:
            return jsonify({'success': False, 'error': 'Failed to encode heatmap'}), 500
        
        heatmap_base64 = base64.b64encode(buffer).decode('utf-8')
        
        # Получаем статистику
        stats = heatmap_generator.get_heatmap_stats(camera_id, time_range_hours)
        
        return jsonify({
            'success': True,
            'heatmap': f'data:image/png;base64,{heatmap_base64}',
            'width': heatmap.shape[1],
            'height': heatmap.shape[0],
            'stats': stats
        })
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/cameras/<int:camera_id>/heatmap/stats', methods=['GET'])
@login_required
def api_get_heatmap_stats(camera_id):
    """Получение статистики тепловой карты для камеры"""
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        time_range_hours = request.args.get('hours', type=int)  # Если None, берет все данные
        
        from app.camera.heatmap_generator import heatmap_generator
        stats = heatmap_generator.get_heatmap_stats(camera_id, time_range_hours)
        
        return jsonify({
            'success': True,
            'stats': stats
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/api/cameras/<int:camera_id>/heatmap/overlay', methods=['GET'])
@login_required
def api_get_heatmap_overlay(camera_id):
    """Получение тепловой карты с прозрачностью для наложения на видео"""
    try:
        camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
        if not camera:
            return jsonify({'success': False, 'error': 'Camera not found'}), 404
        
        # Параметры запроса
        width = request.args.get('width', type=int)
        height = request.args.get('height', type=int)
        alpha = request.args.get('alpha', 0.5, type=float)
        
        # Импортируем генератор тепловой карты
        from app.camera.heatmap_generator import heatmap_generator
        
        # Получаем тепловую карту с прозрачностью
        heatmap_overlay = heatmap_generator.get_heatmap_overlay(
            camera_id=camera_id,
            width=width,
            height=height,
            alpha=alpha
        )
        
        if heatmap_overlay is None:
            return jsonify({'success': False, 'error': 'Failed to generate heatmap overlay'}), 500
        
        # Конвертируем в base64 для отправки (PNG с альфа-каналом)
        ret, buffer = cv2.imencode('.png', heatmap_overlay)
        if not ret:
            return jsonify({'success': False, 'error': 'Failed to encode heatmap overlay'}), 500
        
        heatmap_base64 = base64.b64encode(buffer).decode('utf-8')
        
        # Получаем информацию о метаданных
        metadata = heatmap_generator.metadata.get(str(camera_id), {})
        
        return jsonify({
            'success': True,
            'heatmap': f'data:image/png;base64,{heatmap_base64}',
            'width': heatmap_overlay.shape[1],
            'height': heatmap_overlay.shape[0],
            'alpha': alpha,
            'detection_count': metadata.get('detection_count', 0),
            'last_update': metadata.get('last_update'),
            'needs_update': heatmap_generator._should_update_heatmap(camera_id)
        })
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500
