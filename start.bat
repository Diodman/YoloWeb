@echo off
echo 🚀 Starting YOLO Vision Sentinel...
echo ========================================

REM Set environment variable
set FLASK_ENV=development

REM Install dependencies if needed
echo 📦 Checking dependencies...
pip install Flask > nul 2>&1

REM Start the application
echo 🌐 Starting web server...
echo 📱 Dashboard: http://localhost:5000
echo 📹 Cameras: http://localhost:5000/cameras
echo 🔍 Detections: http://localhost:5000/detections
echo 🛑 Press Ctrl+C to stop
echo ========================================

python run.py

