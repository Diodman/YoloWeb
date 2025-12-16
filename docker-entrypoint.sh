#!/bin/bash
set -e

# Инициализация директорий
mkdir -p static/saved_images instance

# Выбор способа запуска
if [ "$USE_GUNICORN" = "true" ]; then
    echo "🚀 Запуск с Gunicorn (продакшен режим)"
    exec gunicorn \
        --bind 0.0.0.0:${PORT:-5000} \
        --workers ${GUNICORN_WORKERS:-2} \
        --threads ${GUNICORN_THREADS:-2} \
        --timeout ${GUNICORN_TIMEOUT:-120} \
        --access-logfile - \
        --error-logfile - \
        --capture-output \
        wsgi:app
else
    echo "🚀 Запуск с Flask dev server"
    exec python server_run.py
fi

















