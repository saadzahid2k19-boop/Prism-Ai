@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  echo Run setup.bat first.
  pause
  exit /b
)
rem Screenshot mode: the panel stays visible to Snipping Tool so you can take README pictures.
start "" .venv\Scripts\pythonw.exe app.py --screenshot-mode
