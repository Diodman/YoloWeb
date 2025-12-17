"""
RTSP Stream Handler Module
Обработка RTSP потоков с правильными настройками буфера и таймаутов
"""

import cv2
import time
import logging

logger = logging.getLogger(__name__)

def is_rtsp_url(url):
    """Проверка, является ли URL RTSP потоком"""
    if not isinstance(url, str):
        return False
    return url.strip().lower().startswith('rtsp://')

def is_tcp_url(url):
    """Проверка, является ли URL TCP потоком (MPEG-TS через TCP)"""
    if not isinstance(url, str):
        return False
    return url.strip().lower().startswith('tcp://')

def open_rtsp_stream(rtsp_url, max_retries=3, retry_delay=5, timeout=10):
    """
    Открытие RTSP потока с правильными настройками
    
    Args:
        rtsp_url: URL RTSP потока
        max_retries: Максимальное количество попыток подключения
        retry_delay: Задержка между попытками в секундах
        timeout: Таймаут подключения в секундах
    
    Returns:
        cv2.VideoCapture объект или None при ошибке
    """
    if not is_rtsp_url(rtsp_url):
        logger.warning(f"URL не является RTSP: {rtsp_url}")
        return None
    
    import sys
    logger.info(f"Открытие RTSP потока: {rtsp_url}")
    print(f"[RTSP_HANDLER] Открытие RTSP потока: {rtsp_url}")
    sys.stdout.flush()
    
    for attempt in range(max_retries):
        try:
            print(f"[RTSP_HANDLER] Попытка {attempt + 1}/{max_retries} открытия RTSP потока")
            sys.stdout.flush()
            # Пробуем разные способы открытия RTSP потока
            cap = None
            
            # Способ 1: Прямое открытие через FFMPEG (по умолчанию)
            print(f"[RTSP_HANDLER] Попытка открытия через FFMPEG backend...")
            sys.stdout.flush()
            cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
            
            if not cap.isOpened():
                logger.warning(f"Попытка {attempt + 1}/{max_retries}: FFMPEG не смог открыть RTSP поток, пробуем без указания backend")
                print(f"[RTSP_HANDLER] FFMPEG не смог открыть RTSP поток, пробуем без указания backend")
                sys.stdout.flush()
                cap.release() if cap else None
                # Способ 2: Без указания backend (OpenCV выберет автоматически)
                print(f"[RTSP_HANDLER] Попытка открытия без указания backend...")
                sys.stdout.flush()
                cap = cv2.VideoCapture(rtsp_url)
            
            if not cap.isOpened():
                logger.warning(f"Попытка {attempt + 1}/{max_retries}: не удалось открыть RTSP поток")
                print(f"[RTSP_HANDLER] [ERROR] Попытка {attempt + 1}/{max_retries}: не удалось открыть RTSP поток")
                sys.stdout.flush()
                cap.release() if cap else None
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                    continue
                return None
            
            print(f"[RTSP_HANDLER] [OK] RTSP поток открыт успешно (попытка {attempt + 1})")
            sys.stdout.flush()
            
            # Настройка параметров для RTSP потоков
            # Уменьшаем размер буфера для более быстрой реакции и избежания задержек
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            
            # Устанавливаем таймауты (если поддерживается)
            try:
                cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, timeout * 1000)
                cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, timeout * 1000)
            except:
                # Некоторые версии OpenCV не поддерживают таймауты
                pass
            
            # Даем потоку время на инициализацию перед чтением первого кадра
            time.sleep(1)
            
            # Пробуем прочитать первый кадр для проверки соединения
            # Делаем несколько попыток чтения, так как первый кадр может быть пустым
            print(f"[RTSP_HANDLER] Попытка чтения первого кадра...")
            frame_read = False
            for read_attempt in range(5):
                ret, frame = cap.read()
                if ret and frame is not None and frame.size > 0:
                    frame_read = True
                    logger.info(f"Первый кадр успешно прочитан (попытка {read_attempt + 1}/5), размер: {frame.shape}")
                    print(f"[RTSP_HANDLER] [OK] Первый кадр успешно прочитан (попытка {read_attempt + 1}/5), размер: {frame.shape}")
                    break
                else:
                    logger.debug(f"Попытка чтения кадра {read_attempt + 1}/5: кадр пустой или не прочитан")
                    print(f"[RTSP_HANDLER] Попытка чтения кадра {read_attempt + 1}/5: ret={ret}, frame={'None' if frame is None else f'size={frame.size}'}")
                    time.sleep(0.5)
            
            if not frame_read:
                logger.warning(f"Попытка {attempt + 1}/{max_retries}: не удалось прочитать валидный кадр после 5 попыток")
                print(f"[RTSP_HANDLER] [ERROR] Попытка {attempt + 1}/{max_retries}: не удалось прочитать валидный кадр после 5 попыток")
                cap.release()
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                    continue
                return None
            
            logger.info(f"RTSP поток успешно открыт: {rtsp_url}")
            print(f"[RTSP_HANDLER] [SUCCESS] RTSP поток успешно открыт и готов к работе: {rtsp_url}")
            return cap
            
        except Exception as e:
            logger.error(f"Ошибка при открытии RTSP потока (попытка {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)
            else:
                return None
    
    return None

def open_tcp_stream(tcp_url, max_retries=3, retry_delay=5, timeout=10):
    """
    Открытие TCP потока MPEG-TS через ffmpeg backend
    
    Args:
        tcp_url: URL TCP потока (например, tcp://127.0.0.1:5004)
        max_retries: Максимальное количество попыток подключения
        retry_delay: Задержка между попытками в секундах
        timeout: Таймаут подключения в секундах
    
    Returns:
        cv2.VideoCapture объект или None при ошибке
    """
    if not is_tcp_url(tcp_url):
        logger.warning(f"URL не является TCP: {tcp_url}")
        return None
    
    logger.info(f"Открытие TCP потока: {tcp_url}")
    
    for attempt in range(max_retries):
        try:
            # Используем FFMPEG backend для TCP потоков (MPEG-TS)
            cap = cv2.VideoCapture(tcp_url, cv2.CAP_FFMPEG)
            
            if not cap.isOpened():
                logger.warning(f"Попытка {attempt + 1}/{max_retries}: не удалось открыть TCP поток")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                    continue
                return None
            
            # Настройка параметров для TCP потоков
            # Уменьшаем размер буфера для более быстрой реакции
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            
            # Устанавливаем таймауты (если поддерживается)
            try:
                cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, timeout * 1000)
                cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, timeout * 1000)
            except:
                # Некоторые версии OpenCV не поддерживают таймауты
                pass
            
            # Пробуем прочитать первый кадр для проверки соединения
            ret, frame = cap.read()
            if not ret or frame is None:
                logger.warning(f"Попытка {attempt + 1}/{max_retries}: не удалось прочитать первый кадр")
                cap.release()
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                    continue
                return None
            
            logger.info(f"TCP поток успешно открыт: {tcp_url}")
            return cap
            
        except Exception as e:
            logger.error(f"Ошибка при открытии TCP потока (попытка {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)
            else:
                return None
    
    return None

def open_video_stream(url, max_retries=3, retry_delay=5, timeout=10):
    """
    Универсальная функция для открытия видеопотоков (RTSP, TCP, HTTP, локальные файлы, веб-камеры)
    
    Args:
        url: URL потока, путь к файлу или индекс камеры
        max_retries: Максимальное количество попыток (только для RTSP/TCP)
        retry_delay: Задержка между попытками в секундах (только для RTSP/TCP)
        timeout: Таймаут подключения в секундах (только для RTSP/TCP)
    
    Returns:
        cv2.VideoCapture объект или None при ошибке
    """
    # Проверяем тип источника
    if is_rtsp_url(url):
        return open_rtsp_stream(url, max_retries, retry_delay, timeout)
    
    if is_tcp_url(url):
        return open_tcp_stream(url, max_retries, retry_delay, timeout)
    
    # Для веб-камер (число)
    if isinstance(url, int) or (isinstance(url, str) and url.isdigit()):
        cap = cv2.VideoCapture(int(url))
        if cap.isOpened():
            # Настройки для веб-камеры
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, 30)
        return cap
    
    # Для HTTP/HTTPS потоков и локальных файлов
    cap = cv2.VideoCapture(url)
    if cap.isOpened():
        # Для HTTP потоков уменьшаем буфер
        if isinstance(url, str) and (url.startswith('http://') or url.startswith('https://')):
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap

def reconnect_stream(cap, url, max_retries=3, retry_delay=5):
    """
    Переподключение к потоку при обрыве соединения
    
    Args:
        cap: Текущий объект VideoCapture (будет освобожден)
        url: URL потока
        max_retries: Максимальное количество попыток
        retry_delay: Задержка между попытками
    
    Returns:
        Новый cv2.VideoCapture объект или None
    """
    if cap:
        cap.release()
    
    logger.info(f"Попытка переподключения к потоку: {url}")
    return open_video_stream(url, max_retries, retry_delay)

