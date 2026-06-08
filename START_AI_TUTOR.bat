@echo off
echo ========================================
echo    AI TUTOR - Starting Application
echo ========================================
echo.

cd backend

echo [1/3] Checking Python installation...
python --version
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher
    pause
    exit /b 1
)
echo.

echo [2/3] Starting backend server...
echo.
echo Backend will run on: http://localhost:8000
echo.
echo ========================================
echo    INSTRUCTIONS:
echo ========================================
echo 1. Wait for "Application startup complete"
echo 2. Open browser to: http://localhost:8000
echo 3. Create a new account or use existing credentials
echo.
echo Press Ctrl+C to stop the server
echo ========================================
echo.

python run.py

pause
