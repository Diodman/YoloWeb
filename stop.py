#!/usr/bin/env python3
"""
Stop script for YOLO Vision Sentinel
Safely stops the running Flask application
"""

import os
import signal
import subprocess
import sys

def find_flask_process():
    """Find the running Flask process"""
    try:
        # Find Python processes running app.py or run.py
        result = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq python.exe', '/FO', 'CSV'], 
                              capture_output=True, text=True, shell=True)
        
        lines = result.stdout.strip().split('\n')
        for line in lines[1:]:  # Skip header
            if 'python.exe' in line:
                # Extract PID (second column)
                parts = line.split(',')
                if len(parts) > 1:
                    pid = parts[1].strip('"')
                    return int(pid)
    except Exception as e:
        print(f"Error finding process: {e}")
    
    return None

def stop_application():
    """Stop the Flask application"""
    print("Stopping YOLO Vision Sentinel...")
    
    pid = find_flask_process()
    if pid:
        try:
            os.kill(pid, signal.SIGTERM)
            print(f"Application stopped (PID: {pid})")
        except ProcessLookupError:
            print("Application was not running")
        except PermissionError:
            print("Permission denied. Try running as administrator.")
        except Exception as e:
            print(f"Error stopping application: {e}")
    else:
        print("No Flask application process found")

if __name__ == '__main__':
    stop_application()

