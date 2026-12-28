@echo off
setlocal
cd /d "%~dp0"
if exist "ffmpeg\bin\ffmpeg.exe" set "PATH=%CD%\ffmpeg\bin;%PATH%"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" cliphunter.py %*
) else (
  where py >nul 2>nul
  if errorlevel 1 (
    python cliphunter.py %*
  ) else (
    py -3 cliphunter.py %*
  )
)
if errorlevel 1 pause
