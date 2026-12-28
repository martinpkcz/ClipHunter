@echo off
setlocal
cd /d "%~dp0"
py -3.12 -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements-ai.txt
if errorlevel 1 goto failed
echo Done. Restart with start.bat
pause
exit /b 0
:failed
echo Install Python 3.12 x64 with the Python launcher and check your internet connection.
pause
exit /b 1
