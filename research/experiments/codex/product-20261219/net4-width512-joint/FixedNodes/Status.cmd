@echo off
cd /d "%~dp0"
"python" -B control.py status
if errorlevel 1 echo Please review the message above. Existing results are preserved.
pause
