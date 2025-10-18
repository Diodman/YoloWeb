#!/usr/bin/env python3
"""
YOLO Vision Sentinel - Launch Script
Simple script to run the Flask application
"""

from app import app

if __name__ == '__main__':
    print("Starting YOLO Vision Sentinel...")
    print("Dashboard: http://localhost:5000")
    print("Cameras: http://localhost:5000/cameras")
    print("Detections: http://localhost:5000/detections")
    print("Press Ctrl+C to stop")
    print("-" * 50)
    
    app.run(
        debug=True,
        host='0.0.0.0',
        port=5000,
        use_reloader=True
    )

