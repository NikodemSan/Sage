@echo off
cd /d "%~dp0"
"%~dp0..\net4-data-rebuild\.venv\Scripts\python.exe" -B pipeline.py status
pause
