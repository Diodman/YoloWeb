#!/usr/bin/env python3
"""
Main entry point - запускает приложение из scripts/run.py
"""
import sys
import os

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Импортируем и запускаем main из scripts/run.py
import importlib.util
spec = importlib.util.spec_from_file_location("run_script", os.path.join(os.path.dirname(__file__), "scripts", "run.py"))
run_script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_script)

if __name__ == '__main__':
    run_script.main()
