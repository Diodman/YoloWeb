from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, Response
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField
from wtforms.validators import DataRequired, Length, Email, EqualTo
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import cv2
import base64
import numpy as np
from yolo_detector import yolo_detector
from camera_stream import stream_processor
from background_detector import background_detector
from youtube_processor import youtube_processor
from youtube_stream_detector import youtube_stream_detector

app = Flask(__name__)

# Конфигурация
app.config['SECRET_KEY'] = 'dev-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///yolo_sentinel.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Инициализация расширений
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Пожалуйста, войдите в систему для доступа к этой странице.'

# Модели базы данных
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
    image_url = db.Column(db.String(200))
    camera_id = db.Column(db.Integer, db.ForeignKey('camera.id'), nullable=False)
    camera = db.relationship('Camera', backref='detections')

# Формы
class LoginForm(FlaskForm):
    username = StringField('Имя пользователя', validators=[DataRequired()])
    password = PasswordField('Пароль', validators=[DataRequired()])
    remember_me = BooleanField('Запомнить меня')
    submit = SubmitField('Войти')

class RegisterForm(FlaskForm):
    username = StringField('Имя пользователя', validators=[DataRequired(), Length(min=4, max=20)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Пароль', validators=[DataRequired(), Length(min=6)])
    password2 = PasswordField('Подтвердите пароль', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Зарегистрироваться')

# Загрузчик пользователей для Flask-Login
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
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

# Страница управления камерами
@app.route('/cameras')
@login_required
def cameras_page():
    cameras = Camera.query.filter_by(user_id=current_user.id).all()
    return render_template('cameras.html', cameras=cameras)

# Страница детекций
@app.route('/detections')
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

# Авторизация
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember_me.data)
            return redirect(url_for('dashboard'))
        flash('Неверное имя пользователя или пароль', 'error')
    
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    form = RegisterForm()
    if form.validate_on_submit():
        # Проверяем, что пользователь не существует
        if User.query.filter_by(username=form.username.data).first():
            flash('Пользователь с таким именем уже существует', 'error')
            return render_template('register.html', form=form)
        
        if User.query.filter_by(email=form.email.data).first():
            flash('Пользователь с таким email уже существует', 'error')
            return render_template('register.html', form=form)
        
        # Создаем нового пользователя
        user = User(
            username=form.username.data,
            email=form.email.data
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        
        flash('Регистрация успешна! Теперь вы можете войти в систему.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# API endpoints
@app.route('/api/cameras', methods=['GET'])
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

@app.route('/api/cameras', methods=['POST'])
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

@app.route('/api/detections', methods=['GET'])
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

@app.route('/api/cameras/<int:camera_id>', methods=['GET'])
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

@app.route('/api/cameras/<int:camera_id>', methods=['PUT'])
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

@app.route('/api/cameras/<int:camera_id>', methods=['DELETE'])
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

@app.route('/api/stats', methods=['GET'])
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
@app.route('/api/detect', methods=['POST'])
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

@app.route('/api/cameras/<int:camera_id>/start', methods=['POST'])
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

@app.route('/api/cameras/<int:camera_id>/stop', methods=['POST'])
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

@app.route('/api/cameras/<int:camera_id>/status', methods=['GET'])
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

@app.route('/api/yolo/info', methods=['GET'])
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

@app.route('/api/detections/recent', methods=['GET'])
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

@app.route('/api/background/status', methods=['GET'])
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

# Страница просмотра камеры в реальном времени
@app.route('/camera/<int:camera_id>/view')
@login_required
def camera_view(camera_id):
    """Страница просмотра камеры с детекцией в реальном времени"""
    camera = Camera.query.filter_by(id=camera_id, user_id=current_user.id).first()
    if not camera:
        flash('Камера не найдена', 'error')
        return redirect(url_for('cameras_page'))
    
    return render_template('camera_view.html', camera=camera)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        
        # Создаем администратора по умолчанию
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', email='admin@example.com')
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("[OK] Default admin created: admin / admin123")
    
    print("[START] Starting YOLO Vision Sentinel...")
    print("[INFO] YOLO object detection: ENABLED")
    print("[INFO] Dashboard: http://localhost:5000")
    print("[INFO] Cameras: http://localhost:5000/cameras")
    print("[INFO] Detections: http://localhost:5000/detections")
    print("[INFO] Supported objects: people, cars, animals and 80+ COCO classes")
    print("[INFO] Press Ctrl+C to stop")
    
    app.run(debug=True, host='0.0.0.0', port=5000)