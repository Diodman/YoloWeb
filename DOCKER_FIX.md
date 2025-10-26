# Исправление ошибок Docker

## Проблема
Ошибка при сборке Docker образа:
```
Package 'libgl1-mesa-glx' has no installation candidate
```

## Решение

### Вариант 1: Использовать простой Dockerfile (рекомендуется)
```bash
docker-compose up -d
```

### Вариант 2: Собрать образ вручную
```bash
docker build -f Dockerfile.simple -t yolo-sentinel .
docker run -p 5000:5000 -v $(pwd)/static/saved_images:/app/static/saved_images yolo-sentinel
```

### Вариант 3: Локальный запуск без Docker
```bash
# Установите зависимости
pip install -r requirements.txt

# Запустите сервер
python server_run.py
```

## Альтернативные Dockerfile

1. **Dockerfile.simple** - упрощенная версия без проблемных зависимостей
2. **Dockerfile.compatible** - использует старую версию Debian
3. **Dockerfile** - оригинальная версия (может не работать на новых системах)

## Проверка работы

После запуска откройте:
- http://localhost:5000 - веб-интерфейс
- http://localhost:5000/api/stats - API статистики

## Устранение неполадок

### Если OpenCV не работает:
```bash
# Установите дополнительные зависимости
apt-get update && apt-get install -y libgl1-mesa-glx libglib2.0-0
```

### Если YOLO не загружается:
```bash
# Проверьте наличие модели
ls -la yolov8n.pt
```

### Если нет доступа к камере:
```bash
# Добавьте пользователя в группу video
usermod -a -G video yolo
```



