# 🐳 Docker Deployment Guide

Руководство по развертыванию YOLO Vision Sentinel в Docker контейнере.

## 📋 Требования

- Docker 20.10+
- Docker Compose 2.0+ (опционально, но рекомендуется)

## 🚀 Быстрый старт

### 1. Клонирование и подготовка

```bash
git clone <repository-url>
cd YOLO(UI)
```

### 2. Настройка переменных окружения (опционально)

Создайте файл `.env` в корне проекта (на основе `.env.example`):

```bash
# Скопируйте пример
cp .env.example .env

# Отредактируйте .env и установите SECRET_KEY
# Генерируйте случайный ключ:
python -c "import secrets; print(secrets.token_hex(32))"
```

**Важно**: Обязательно измените `SECRET_KEY` в продакшене!

### 3. Запуск через Docker Compose (рекомендуется)

```bash
# Сборка и запуск
docker-compose up -d

# Просмотр логов
docker-compose logs -f

# Остановка
docker-compose down
```

### 4. Запуск через Docker

```bash
# Сборка образа
docker build -t yolo-sentinel:latest .

# Запуск контейнера
docker run -d \
  --name yolo-sentinel \
  -p 5000:5000 \
  -v $(pwd)/static/saved_images:/app/static/saved_images \
  -v $(pwd)/instance:/app/instance \
  -e SECRET_KEY=your-secret-key-here \
  -e USE_GUNICORN=true \
  --restart unless-stopped \
  yolo-sentinel:latest
```

## 🔧 Конфигурация

### Переменные окружения

Основные переменные окружения (можно задать в `.env` или `docker-compose.yml`):

| Переменная | Описание | По умолчанию |
|------------|----------|--------------|
| `SECRET_KEY` | Секретный ключ Flask (ОБЯЗАТЕЛЬНО измените!) | `change-this-secret-key-in-production` |
| `FLASK_DEBUG` | Режим отладки | `False` |
| `PORT` | Порт приложения | `5000` |
| `DATABASE_URL` | URL базы данных | `sqlite:///instance/yolo_sentinel.db` |
| `YOLO_MODEL_PATH` | Путь к модели YOLO | `yolov8m.pt` |
| `YOLO_CONFIDENCE_THRESHOLD` | Порог уверенности детекции | `0.5` |
| `USE_GUNICORN` | Использовать Gunicorn для продакшена | `true` |
| `MAX_SAVED_IMAGES` | Максимум сохраненных изображений | `1000` |
| `SAVE_INTERVAL` | Интервал сохранения (секунды) | `300` |

### Volumes (тома)

Контейнер монтирует следующие директории:

- `./static/saved_images` → `/app/static/saved_images` - сохраненные изображения
- `./instance` → `/app/instance` - база данных SQLite

## 📊 Мониторинг

### Healthcheck

Контейнер включает встроенный healthcheck, который проверяет доступность приложения каждые 30 секунд.

Проверка статуса:

```bash
docker ps
# Или
docker inspect --format='{{.State.Health.Status}}' yolo-sentinel
```

### Логи

```bash
# Просмотр логов
docker-compose logs -f

# Последние 100 строк
docker-compose logs --tail=100

# Логи конкретного сервиса
docker-compose logs yolo-sentinel
```

## 🔒 Безопасность

### Рекомендации для продакшена:

1. **Измените SECRET_KEY**: Используйте случайную строку длиной не менее 32 символов
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

2. **Отключите DEBUG**: Установите `FLASK_DEBUG=False` в `.env`

3. **Используйте HTTPS**: Настройте reverse proxy (nginx/traefik) с SSL сертификатами

4. **Ограничьте ресурсы**: Раскомментируйте секцию `deploy.resources` в `docker-compose.yml`

5. **Используйте сетевую изоляцию**: Не открывайте порты напрямую, используйте reverse proxy

6. **Регулярные обновления**: Обновляйте образы и зависимости

## 🛠 Устранение неполадок

### Контейнер не запускается

```bash
# Проверьте логи
docker-compose logs yolo-sentinel

# Проверьте статус
docker-compose ps
```

### Проблемы с правами доступа

```bash
# Убедитесь, что директории существуют и доступны
mkdir -p static/saved_images instance
chmod -R 755 static/saved_images instance
```

### Проблемы с базой данных

```bash
# Проверьте права на файл БД
ls -la instance/

# Если нужно, пересоздайте БД (удалите старую)
rm instance/yolo_sentinel.db
docker-compose restart
```

### Модель YOLO не загружается

Модель `yolov8m.pt` будет автоматически загружена при первом запуске, если есть доступ к интернету.

Для использования локальной модели:

1. Поместите файл модели в корень проекта
2. Раскомментируйте volume для модели в `docker-compose.yml`:
   ```yaml
   - ./yolov8m.pt:/app/yolov8m.pt:ro
   ```

## 📈 Производительность

### Оптимизация для продакшена

1. **Используйте Gunicorn**: Установите `USE_GUNICORN=true`
2. **Настройте workers**: Отредактируйте CMD в Dockerfile для увеличения количества workers
3. **Используйте GPU**: Для ускорения YOLO используйте образы с CUDA поддержкой
4. **Ограничьте ресурсы**: Настройте limits в `docker-compose.yml`

### Пример с увеличенным количеством workers

Отредактируйте `Dockerfile`, изменив команду gunicorn:

```dockerfile
CMD gunicorn --bind 0.0.0.0:5000 --workers 4 --threads 2 --timeout 120 wsgi:app
```

## 🔄 Обновление

```bash
# Остановите контейнер
docker-compose down

# Обновите код
git pull

# Пересоберите образ
docker-compose build --no-cache

# Запустите заново
docker-compose up -d
```

## 📝 Примеры использования

### Разработка (с hot-reload)

```bash
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up
```

### Продакшен

```bash
# Используйте .env файл с правильными настройками
docker-compose up -d
```

### С внешней базой данных PostgreSQL

```yaml
# docker-compose.yml
environment:
  - DATABASE_URL=postgresql://user:password@postgres:5432/yolo_sentinel
```

## 🌐 Reverse Proxy (Nginx)

Пример конфигурации Nginx для продакшена:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## 📞 Поддержка

При возникновении проблем:

1. Проверьте логи: `docker-compose logs -f`
2. Проверьте статус healthcheck: `docker inspect yolo-sentinel`
3. Убедитесь, что все переменные окружения установлены правильно
4. Проверьте права доступа к volumes

---

**Готово!** Ваше приложение должно быть доступно по адресу `http://localhost:5000`




