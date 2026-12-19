@echo off
"%~dp0..\net4-data-rebuild\.venv\Scripts\python.exe" -B "%~dp0fast\control.py" --status
pause
