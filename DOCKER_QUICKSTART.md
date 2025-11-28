# 🐳 Быстрый старт с Docker

## Запуск за 3 шага

### 1. Создайте файл `.env` (опционально, но рекомендуется)

```bash
# Скопируйте пример
cp .env.example .env

# Отредактируйте и установите SECRET_KEY
# Генерируйте случайный ключ:
python -c "import secrets; print(secrets.token_hex(32))"
```

### 2. Запустите контейнер

```bash
docker-compose up -d
```

### 3. Откройте в браузере

```
http://localhost:5000
```

**Логин по умолчанию:**
- Username: `admin`
- Password: `admin123`

## Полезные команды

```bash
# Просмотр логов
docker-compose logs -f

# Остановка
docker-compose down

# Перезапуск
docker-compose restart

# Пересборка образа
docker-compose build --no-cache
docker-compose up -d
```

## Что было подготовлено

✅ **Dockerfile** - оптимизированный образ с:
   - Многослойная сборка для кэширования
   - Безопасный непривилегированный пользователь
   - Поддержка Gunicorn для продакшена
   - Healthcheck для мониторинга

✅ **docker-compose.yml** - готовая конфигурация с:
   - Volumes для данных
   - Переменные окружения
   - Healthcheck
   - Автоматический перезапуск

✅ **.dockerignore** - исключение ненужных файлов

✅ **wsgi.py** - WSGI entry point для Gunicorn

✅ **docker-entrypoint.sh** - скрипт запуска

✅ **DOCKER.md** - полная документация

## Важно для продакшена

1. ⚠️ **Измените SECRET_KEY** в `.env` файле
2. ⚠️ Убедитесь, что `FLASK_DEBUG=False`
3. ⚠️ Используйте HTTPS через reverse proxy (nginx/traefik)
4. ⚠️ Настройте резервное копирование базы данных

Подробности в файле `DOCKER.md`







