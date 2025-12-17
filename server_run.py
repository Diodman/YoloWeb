#!/usr/bin/env python3
"""
Server run script - запускает оба приложения через launcher
Используется в docker-entrypoint.sh когда USE_GUNICORN=false
"""
import os
import sys

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scripts.launcher import main

if __name__ == '__main__':
    main()

