"""
Test YouTube stream detection
"""

from youtube_stream_detector import youtube_stream_detector

def test_youtube_detection():
    """Тестирование детекции на YouTube стриме"""
    print("[INFO] Testing YouTube stream detection...")
    
    # Тестовый YouTube URL (замените на реальный)
    youtube_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"  # Пример URL
    
    print(f"[INFO] Testing with URL: {youtube_url}")
    
    # Извлекаем video ID
    video_id = youtube_stream_detector.extract_video_id(youtube_url)
    if video_id:
        print(f"[OK] Video ID extracted: {video_id}")
        
        # Пробуем получить URL стрима
        stream_url = youtube_stream_detector.get_stream_url(video_id)
        if stream_url:
            print(f"[OK] Stream URL obtained: {stream_url[:50]}...")
        else:
            print("[ERROR] Cannot get stream URL")
    else:
        print("[ERROR] Cannot extract video ID")

if __name__ == "__main__":
    test_youtube_detection()
