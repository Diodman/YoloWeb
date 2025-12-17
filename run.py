#!/usr/bin/env python3
"""
Main entry point - запускает оба приложения через launcher:
1. Flask приложение (веб-сервер)
2. Приложение фоновой детекции
"""
import sys
import os

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Импортируем и запускаем launcher
from scripts.launcher import main

if __name__ == '__main__':
    main()
