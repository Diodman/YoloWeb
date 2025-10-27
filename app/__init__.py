from flask import Flask
from flask_login import LoginManager
from app.models import db, User
from app.config import Config

def create_app():
    """Фабрика приложения"""
    app = Flask(__name__, 
                template_folder='templates',
                static_folder='../static')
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
    from app.main import main_bp
    from app.auth import auth_bp
    from app.api import api_bp
    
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

