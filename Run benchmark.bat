@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Run setup.bat first.
  pause
  exit /b
)
echo Testing both models on the screenshots in benchmark\images. Close Prism AI first.
.venv\Scripts\python.exe benchmark.py
pause
