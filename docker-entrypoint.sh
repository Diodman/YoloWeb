#!/bin/bash
set -e

# Инициализация директорий
mkdir -p static/saved_images instance

# Выбор способа запуска
if [ "$USE_GUNICORN" = "true" ]; then
    echo "🚀 Запуск с Gunicorn (продакшен режим)"
    echo "📡 Запуск двух приложений: Flask (Gunicorn) + Фоновая детекция"
    
    # Запускаем приложение фоновой детекции в фоне
    echo "[BACKGROUND] Запуск приложения фоновой детекции..."
    python scripts/background_detection_app.py &
    DETECTION_PID=$!
    
    # Функция для корректного завершения
    cleanup() {
        echo "[BACKGROUND] Остановка приложения фоновой детекции (PID: $DETECTION_PID)..."
        kill $DETECTION_PID 2>/dev/null || true
        wait $DETECTION_PID 2>/dev/null || true
    }
    trap cleanup EXIT TERM INT
    
    # Даем время на запуск детекции
    sleep 3
    
    # Запускаем Flask через Gunicorn
    echo "[FLASK] Запуск Flask приложения через Gunicorn..."
    exec gunicorn \
        --bind 0.0.0.0:${PORT:-5000} \
        --workers ${GUNICORN_WORKERS:-2} \
        --threads ${GUNICORN_THREADS:-2} \
        --timeout ${GUNICORN_TIMEOUT:-120} \
        --access-logfile - \
        --error-logfile - \
        --capture-output \
        scripts.wsgi:app
else
    echo "🚀 Запуск с Flask dev server"
    echo "📡 Запуск двух приложений: Flask + Фоновая детекция"
    exec python server_run.py
fi

















