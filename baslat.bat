@echo off
REM Kuyumcu Etiketi — Windows launcher
cd /d "%~dp0"
if errorlevel 1 (
    echo Could not change to: %~dp0
    pause
    exit /b 1
)

for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":5000" ^| findstr "LISTENING"') do (
    echo Stopping old server PID %%a...
    taskkill /F /PID %%a >nul 2>&1
)

pip install -r requirements.txt -q
if not exist printer_config.json (
    echo Copying printer_config.example.json to printer_config.json
    copy /Y printer_config.example.json printer_config.json >nul
)

echo.
echo Kuyumcu Etiketi starting...
echo Browser will open at http://127.0.0.1:5000
echo Close this window or press Ctrl+C to stop.
echo.

start "" cmd /c "ping 127.0.0.1 -n 3 >nul && start http://127.0.0.1:5000"
python app.py
pause
