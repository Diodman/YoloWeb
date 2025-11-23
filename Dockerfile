# Используем официальный Python образ
FROM python:3.9-slim-bullseye

# Устанавливаем системные зависимости для OpenCV и YOLO
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    libgstreamer1.0-0 \
    libgstreamer-plugins-base1.0-0 \
    ffmpeg \
    libgl1-mesa-glx \
    libgtk-3-0 \
    libavcodec-dev \
    libavformat-dev \
    libswscale-dev \
    libv4l-dev \
    libxvidcore-dev \
    libx264-dev \
    libjpeg-dev \
    libpng-dev \
    libtiff-dev \
    libatlas-base-dev \
    python3-dev \
    libtbb2 \
    libtbb-dev \
    libdc1394-22-dev \
    libgstreamer1.0-dev \
    libgstreamer-plugins-base1.0-dev \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Устанавливаем рабочую директорию
WORKDIR /app

# Копируем файлы зависимостей (для лучшего кэширования слоев)
COPY requirements.txt .

# Устанавливаем Python зависимости
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Копируем исходный код
COPY . .

# Копируем и настраиваем entrypoint скрипт (до смены пользователя)
COPY docker-entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# Создаем необходимые директории
RUN mkdir -p static/saved_images instance

# Создаем пользователя для безопасности
RUN useradd -m -u 1000 yolo && \
    chown -R yolo:yolo /app && \
    chown yolo:yolo /usr/local/bin/docker-entrypoint.sh

# Переключаемся на непривилегированного пользователя
USER yolo

# Открываем порт
EXPOSE 5000

# Устанавливаем переменные окружения по умолчанию
ENV FLASK_APP=server_run.py
ENV FLASK_ENV=production
ENV PYTHONUNBUFFERED=1
ENV HOST=0.0.0.0
ENV PORT=5000
ENV FLASK_DEBUG=False

# Healthcheck для мониторинга состояния контейнера
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/', timeout=5)" || exit 1

# Устанавливаем entrypoint
ENTRYPOINT ["docker-entrypoint.sh"]