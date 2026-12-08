@echo off
setlocal
cd /d "%~dp0"
echo Setting up Prism AI. This takes a few minutes the first time.
echo.
set "PY="
rem Try the Python launcher, then python, then the usual install folders
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set PY="%%D\python.exe"
if not defined PY for /d %%D in ("C:\Program Files\Python3*") do if exist "%%D\python.exe" set PY="%%D\python.exe"
if not defined PY (
  echo Python was not found. Send Claude a screenshot of this window.
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe (
  echo Creating the .venv folder with %PY% ...
  %PY% -m venv .venv
)
if not exist .venv\Scripts\python.exe (
  echo.
  echo Could not create the .venv folder. Send Claude a screenshot of this window.
  pause
  exit /b 1
)
echo Installing packages...
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Installing packages failed. Send Claude a screenshot of this window.
  pause
  exit /b 1
)
echo Installing voice support (optional)...
.venv\Scripts\python.exe -m pip install -r requirements-voice.txt
if errorlevel 1 echo Voice support could not be installed. The app still works, just without the microphone.
echo Downloading the vision models (Fast is about 3 GB, Accurate about 6 GB)...
ollama pull qwen2.5vl:3b
ollama pull qwen2.5vl:7b
echo.
echo Setup finished. Double-click "Start Prism AI.bat" to open the app.
pause
