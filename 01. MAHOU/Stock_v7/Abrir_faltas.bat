@echo off
cd /d "%~dp0"
python run_faltas.py
if errorlevel 1 pause
