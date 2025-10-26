from flask import Flask
from flask_login import LoginManager
from models import db, User
from config import Config
from auth import auth_bp
from views import main_bp
from api import api_bp

def create_app():
    """Фабрика приложения"""
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Инициализация расширений
    db.init_app(app)
    
    # Настройка Flask-Login
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Пожалуйста, войдите в систему для доступа к этой странице.'
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    # Регистрация Blueprint'ов
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)
    
    return app

def init_database(app):
    """Инициализация базы данных"""
    with app.app_context():
        db.create_all()
        
        # Создаем администратора по умолчанию
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', email='admin@example.com')
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("[OK] Default admin created: admin / admin123")

if __name__ == '__main__':
    app = create_app()
    init_database(app)
    
    # Автоматический запуск YouTube детекции
    try:
        from auto_start_youtube_simple import auto_start_youtube_detection
        auto_start_youtube_detection()
        print("[OK] YouTube детекция автоматически запущена")
    except Exception as e:
        print(f"[WARNING] Не удалось запустить YouTube детекцию: {e}")
    
    print("[START] Starting YOLO Vision Sentinel...")
    print("[INFO] YOLO object detection: ENABLED")
    print("[INFO] Dashboard: http://localhost:5000")
    print("[INFO] Cameras: http://localhost:5000/cameras")
    print("[INFO] Detections: http://localhost:5000/detections")
    print("[INFO] Supported objects: people, cars, animals and 80+ COCO classes")
    print("[INFO] Press Ctrl+C to stop")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
