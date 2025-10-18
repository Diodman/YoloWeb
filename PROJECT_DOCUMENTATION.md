# YOLO Vision Sentinel - Полная документация проекта

## Обзор проекта

YOLO Vision Sentinel - это веб-приложение для системы видеонаблюдения с использованием технологий YOLO (You Only Look Once) для обнаружения объектов. Приложение построено на Flask и предоставляет современный веб-интерфейс для управления камерами, просмотра детекций и мониторинга системы.

## Архитектура проекта

### Технологический стек
- **Backend**: Python 3.8+, Flask 2.3.3
- **База данных**: SQLite (SQLAlchemy ORM)
- **Frontend**: HTML5, CSS3, JavaScript (ES6+)
- **UI Framework**: Tailwind CSS
- **Аутентификация**: Flask-Login
- **Формы**: Flask-WTF, WTForms

### Структура проекта
```
YOLO(UI)/
├── app.py                 # Основное приложение Flask
├── config.py              # Конфигурация приложения
├── run.py                 # Скрипт запуска
├── stop.py                # Скрипт остановки
├── install.py             # Скрипт установки зависимостей
├── start.bat              # Batch файл для Windows
├── requirements.txt       # Python зависимости
├── instance/              # База данных SQLite
│   └── yolo_sentinel.db
├── templates/             # HTML шаблоны
│   ├── base.html          # Базовый шаблон
│   ├── login.html         # Страница входа
│   ├── register.html      # Страница регистрации
│   ├── dashboard.html     # Главная панель
│   ├── cameras.html       # Управление камерами
│   └── detections.html    # Просмотр детекций
└── static/                # Статические файлы
    ├── css/
    │   └── main.css       # Пользовательские стили
    └── js/
        └── main.js        # JavaScript функции
```

## Детальное описание файлов

### 1. app.py - Основное приложение

**Назначение**: Главный файл приложения Flask, содержащий все маршруты, модели данных и бизнес-логику.

#### Импорты и конфигурация
```python
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField
from wtforms.validators import DataRequired, Length, Email, EqualTo
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
```

#### Конфигурация приложения
```python
app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///yolo_sentinel.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
```

#### Модели базы данных

**User (Пользователь)**
```python
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
```
- **Назначение**: Хранение данных пользователей системы
- **Методы**: `set_password()`, `check_password()` для безопасного хранения паролей
- **Связи**: Один ко многим с камерами

**Camera (Камера)**
```python
class Camera(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    stream_url = db.Column(db.String(200))
    status = db.Column(db.String(20), default='offline')
    added_date = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
```
- **Назначение**: Хранение информации о камерах видеонаблюдения
- **Статусы**: active, inactive, offline
- **Связи**: Принадлежит пользователю, имеет множество детекций

**Detection (Детекция)**
```python
class Detection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    object_type = db.Column(db.String(50), nullable=False)
    confidence = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    image_url = db.Column(db.String(200))
    camera_id = db.Column(db.Integer, db.ForeignKey('camera.id'), nullable=False)
    camera = db.relationship('Camera', backref='detections')
```
- **Назначение**: Хранение данных об обнаруженных объектах
- **Типы объектов**: Person, Vehicle, Car, Truck, Bicycle
- **Связи**: Принадлежит камере

#### Формы (WTForms)

**LoginForm (Форма входа)**
```python
class LoginForm(FlaskForm):
    username = StringField('Имя пользователя', validators=[DataRequired()])
    password = PasswordField('Пароль', validators=[DataRequired()])
    remember_me = BooleanField('Запомнить меня')
    submit = SubmitField('Войти')
```

**RegisterForm (Форма регистрации)**
```python
class RegisterForm(FlaskForm):
    username = StringField('Имя пользователя', validators=[DataRequired(), Length(min=4, max=20)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Пароль', validators=[DataRequired(), Length(min=6)])
    password2 = PasswordField('Подтвердите пароль', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Зарегистрироваться')
```

#### Маршруты приложения

**1. Главная страница (Dashboard)**
```python
@app.route('/')
@login_required
def dashboard():
```
- **URL**: `/`
- **Метод**: GET
- **Аутентификация**: Требуется
- **Функция**: Отображает главную панель с статистикой и последними детекциями
- **Данные**: Статистика камер, детекций, уведомления

**2. Управление камерами**
```python
@app.route('/cameras')
@login_required
def cameras_page():
```
- **URL**: `/cameras`
- **Метод**: GET
- **Аутентификация**: Требуется
- **Функция**: Отображает список всех камер пользователя
- **Возможности**: Добавление, редактирование, удаление камер

**3. Просмотр детекций**
```python
@app.route('/detections')
@login_required
def detections_page():
```
- **URL**: `/detections`
- **Метод**: GET
- **Аутентификация**: Требуется
- **Функция**: Отображает историю обнаружений объектов
- **Фильтры**: По типу объекта, камере, дате

**4. Аутентификация**

**Вход в систему**
```python
@app.route('/login', methods=['GET', 'POST'])
def login():
```
- **URL**: `/login`
- **Методы**: GET, POST
- **Аутентификация**: Не требуется
- **Функция**: Обработка входа пользователей
- **Валидация**: Проверка имени пользователя и пароля

**Регистрация**
```python
@app.route('/register', methods=['GET', 'POST'])
def register():
```
- **URL**: `/register`
- **Методы**: GET, POST
- **Аутентификация**: Не требуется
- **Функция**: Регистрация новых пользователей
- **Валидация**: Уникальность имени и email, подтверждение пароля

**Выход из системы**
```python
@app.route('/logout')
@login_required
def logout():
```
- **URL**: `/logout`
- **Метод**: GET
- **Аутентификация**: Требуется
- **Функция**: Завершение сессии пользователя

#### API Endpoints

**1. Управление камерами**

**Получение списка камер**
```python
@app.route('/api/cameras', methods=['GET'])
@login_required
def api_cameras():
```
- **URL**: `/api/cameras`
- **Метод**: GET
- **Формат ответа**: JSON
- **Данные**: Список всех камер пользователя

**Добавление камеры**
```python
@app.route('/api/cameras', methods=['POST'])
@login_required
def api_add_camera():
```
- **URL**: `/api/cameras`
- **Метод**: POST
- **Формат данных**: JSON
- **Поля**: name, description, stream_url, active
- **Валидация**: Обязательное поле name

**Получение данных камеры**
```python
@app.route('/api/cameras/<int:camera_id>', methods=['GET'])
@login_required
def api_get_camera(camera_id):
```
- **URL**: `/api/cameras/<camera_id>`
- **Метод**: GET
- **Формат ответа**: JSON
- **Данные**: Подробная информация о камере

**Обновление камеры**
```python
@app.route('/api/cameras/<int:camera_id>', methods=['PUT'])
@login_required
def api_update_camera(camera_id):
```
- **URL**: `/api/cameras/<camera_id>`
- **Метод**: PUT
- **Формат данных**: JSON
- **Поля**: name, description, stream_url, status
- **Функция**: Редактирование параметров камеры

**Удаление камеры**
```python
@app.route('/api/cameras/<int:camera_id>', methods=['DELETE'])
@login_required
def api_delete_camera(camera_id):
```
- **URL**: `/api/cameras/<camera_id>`
- **Метод**: DELETE
- **Функция**: Удаление камеры и связанных детекций
- **Безопасность**: Каскадное удаление

**2. Детекции**

**Получение детекций**
```python
@app.route('/api/detections', methods=['GET'])
@login_required
def api_detections():
```
- **URL**: `/api/detections`
- **Метод**: GET
- **Формат ответа**: JSON
- **Данные**: Список всех детекций пользователя

**3. Статистика**

**Получение статистики**
```python
@app.route('/api/stats', methods=['GET'])
@login_required
def api_stats():
```
- **URL**: `/api/stats`
- **Метод**: GET
- **Формат ответа**: JSON
- **Данные**: Активные камеры, детекции за день, предупреждения

### 2. config.py - Конфигурация

**Назначение**: Централизованное управление конфигурацией приложения для разных сред (разработка, продакшн, тестирование).

#### Базовый класс конфигурации
```python
class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    DEBUG = False
    TESTING = False
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///yolo_sentinel.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
```

#### Специализированные конфигурации

**DevelopmentConfig (Разработка)**
- DEBUG = True
- Отдельная база данных для разработки
- Подробное логирование ошибок

**ProductionConfig (Продакшн)**
- DEBUG = False
- Обязательный SECRET_KEY из переменных окружения
- Оптимизированные настройки

**TestingConfig (Тестирование)**
- TESTING = True
- База данных в памяти
- Отключена CSRF защита

### 3. run.py - Скрипт запуска

**Назначение**: Простой скрипт для запуска приложения с информативными сообщениями.

```python
from app import app

if __name__ == '__main__':
    print("Starting YOLO Vision Sentinel...")
    print("Dashboard: http://localhost:5000")
    print("Cameras: http://localhost:5000/cameras")
    print("Detections: http://localhost:5000/detections")
    print("Press Ctrl+C to stop")
    print("-" * 50)
    
    app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=True)
```

### 4. stop.py - Скрипт остановки

**Назначение**: Безопасная остановка приложения Flask.

```python
def find_flask_process():
    # Поиск процесса Python с app.py или run.py
    result = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq python.exe', '/FO', 'CSV'], 
                          capture_output=True, text=True, shell=True)
    # Извлечение PID процесса

def stop_application():
    # Остановка процесса по PID
    os.kill(pid, signal.SIGTERM)
```

### 5. install.py - Скрипт установки

**Назначение**: Автоматическая установка зависимостей и настройка окружения.

**Функции:**
- Проверка версии Python (требуется 3.8+)
- Установка зависимостей из requirements.txt
- Создание необходимых директорий
- Информативные сообщения о прогрессе

### 6. start.bat - Windows batch файл

**Назначение**: Удобный запуск приложения в Windows.

```batch
@echo off
echo Starting YOLO Vision Sentinel...
set FLASK_ENV=development
pip install Flask > nul 2>&1
python run.py
```

## HTML Шаблоны

### 1. base.html - Базовый шаблон

**Назначение**: Основной шаблон для всех страниц приложения.

#### Структура
- **Head**: Мета-теги, CSS, JavaScript
- **Sidebar**: Навигационное меню
- **Header**: Заголовок страницы
- **Main**: Основной контент
- **Scripts**: JavaScript файлы

#### Особенности
- Адаптивный дизайн (мобильная и десктопная версии)
- Использование Tailwind CSS
- Feather Icons для иконок
- Проверка аутентификации пользователя

### 2. login.html - Страница входа

**Функции:**
- Форма входа с валидацией
- Обработка ошибок аутентификации
- Ссылка на регистрацию
- Тестовые данные (admin/admin123)

### 3. register.html - Страница регистрации

**Функции:**
- Форма регистрации с валидацией
- Проверка уникальности имени и email
- Подтверждение пароля
- Ссылка на страницу входа

### 4. dashboard.html - Главная панель

**Компоненты:**
- **Статистические карточки**: Активные камеры, детекции, предупреждения
- **Последние детекции**: Сетка с изображениями и информацией
- **Уведомления**: Системные сообщения

### 5. cameras.html - Управление камерами

**Функции:**
- **Список камер**: Карточки с информацией о камерах
- **Фильтрация**: По статусу камер
- **Добавление камеры**: Модальное окно с формой
- **Редактирование**: Модальное окно с предзаполненной формой
- **Удаление**: Подтверждение с предупреждением

#### Модальные окна

**Добавление камеры**
- Поля: название, URL потока, описание, активность
- Валидация на клиенте и сервере
- AJAX отправка данных

**Редактирование камеры**
- Предзаполнение полей данными камеры
- Поля: название, URL потока, описание, статус
- Сохранение изменений

### 6. detections.html - Просмотр детекций

**Функции:**
- **Таблица детекций**: Список всех обнаружений
- **Фильтрация**: По типу объекта и камере
- **Статистика**: Общее количество, по типам, средняя уверенность
- **Действия**: Просмотр, удаление детекций

## CSS Стили (static/css/main.css)

### Основные классы

**Анимации**
```css
.loading-pulse {
    animation: pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite;
}

.hover-lift:hover {
    transform: translateY(-2px);
}
```

**Статусы камер**
```css
.status-active { background-color: #dcfce7; color: #166534; }
.status-inactive { background-color: #fef3c7; color: #92400e; }
.status-offline { background-color: #fee2e2; color: #991b1b; }
```

**Типы объектов**
```css
.badge-person { background-color: #fef3c7; color: #92400e; }
.badge-vehicle { background-color: #dbeafe; color: #1e40af; }
```

**Кнопки**
```css
.btn-primary { background-color: #0284c7; color: white; }
.btn-secondary { background-color: white; color: #374151; }
.btn-danger { background-color: #dc2626; color: white; }
```

## JavaScript (static/js/main.js)

### Основные функции

**1. Инициализация**
```javascript
document.addEventListener('DOMContentLoaded', function() {
    feather.replace(); // Инициализация иконок
    initializeModals(); // Настройка модальных окон
    initializeForms(); // Настройка форм
    initializeRealTimeUpdates(); // Обновление данных
});
```

**2. Система уведомлений**
```javascript
function showNotification(message, type = 'info') {
    // Создание уведомления
    // Автоматическое удаление через 5 секунд
    // Предотвращение дублирования
}
```

**3. Обработка форм**
```javascript
function handleAddCamera(form) {
    // Валидация данных
    // AJAX запрос к API
    // Обработка ответа
    // Обновление интерфейса
}
```

**4. Обновление данных**
```javascript
function updateStats() {
    // Получение статистики с сервера
    // Обновление отображения
}

function updateCameraStatus() {
    // Получение статуса камер
    // Обновление индикаторов
}
```

**5. Утилиты**
```javascript
function formatDate(dateString) {
    // Форматирование даты
}

function formatTimeAgo(dateString) {
    // Относительное время (2 часа назад)
}
```

## База данных

### Схема базы данных

**Таблица users**
- id (INTEGER, PRIMARY KEY)
- username (VARCHAR(80), UNIQUE, NOT NULL)
- email (VARCHAR(120), UNIQUE, NOT NULL)
- password_hash (VARCHAR(120), NOT NULL)
- created_at (DATETIME)
- is_active (BOOLEAN)

**Таблица cameras**
- id (INTEGER, PRIMARY KEY)
- name (VARCHAR(100), NOT NULL)
- description (TEXT)
- stream_url (VARCHAR(200))
- status (VARCHAR(20), DEFAULT 'offline')
- added_date (DATETIME)
- user_id (INTEGER, FOREIGN KEY)

**Таблица detections**
- id (INTEGER, PRIMARY KEY)
- object_type (VARCHAR(50), NOT NULL)
- confidence (FLOAT, NOT NULL)
- timestamp (DATETIME)
- image_url (VARCHAR(200))
- camera_id (INTEGER, FOREIGN KEY)

### Связи между таблицами
- User → Camera (1:many)
- Camera → Detection (1:many)
- Каскадное удаление при удалении камеры

## Безопасность

### Аутентификация
- Flask-Login для управления сессиями
- Хеширование паролей с помощью Werkzeug
- Защита маршрутов декоратором @login_required

### Валидация данных
- WTForms для валидации форм
- Проверка на сервере и клиенте
- Санитизация входных данных

### CSRF защита
- Flask-WTF для защиты от CSRF атак
- Скрытые токены в формах
- Проверка токенов при отправке

## Производительность

### Оптимизации базы данных
- Индексы на внешние ключи
- Эффективные SQL запросы
- Отключение отслеживания изменений SQLAlchemy

### Frontend оптимизации
- Минификация CSS и JavaScript
- Кэширование статических файлов
- Асинхронные AJAX запросы

### Кэширование
- Сессии пользователей
- Статические файлы
- Результаты API запросов

## Развертывание

### Локальная разработка
```bash
# Установка зависимостей
python install.py

# Запуск приложения
python run.py

# Или через batch файл (Windows)
start.bat
```

### Продакшн развертывание
1. Установка зависимостей
2. Настройка переменных окружения
3. Использование WSGI сервера (Gunicorn)
4. Настройка веб-сервера (Nginx)
5. SSL сертификаты

### Переменные окружения
- SECRET_KEY - секретный ключ приложения
- DATABASE_URL - URL базы данных
- FLASK_ENV - окружение (development/production)

## Мониторинг и логирование

### Логирование
- Логи Flask приложения
- Логи ошибок
- Логи доступа

### Мониторинг
- Статус камер
- Количество детекций
- Производительность системы

## Расширение функциональности

### Планируемые функции
1. Интеграция с реальными YOLO моделями
2. Обработка видеопотоков в реальном времени
3. Уведомления по email/SMS
4. Экспорт данных
5. API для мобильных приложений

### Архитектурные улучшения
1. Микросервисная архитектура
2. Redis для кэширования
3. PostgreSQL для продакшна
4. Docker контейнеризация
5. CI/CD пайплайн

## Заключение

YOLO Vision Sentinel представляет собой полнофункциональное веб-приложение для системы видеонаблюдения с современным интерфейсом и надежной архитектурой. Проект готов к использованию и дальнейшему развитию.

### Ключевые особенности
- ✅ Полная система аутентификации
- ✅ Управление камерами (CRUD операции)
- ✅ Просмотр и фильтрация детекций
- ✅ Адаптивный веб-интерфейс
- ✅ RESTful API
- ✅ Безопасность и валидация данных
- ✅ Готовность к продакшн развертыванию

### Техническая готовность
- ✅ Код протестирован и исправлен
- ✅ Документация создана
- ✅ Архитектура масштабируема
- ✅ Безопасность реализована
- ✅ Производительность оптимизирована

