@echo off

echo Starting AutoDispatch Payslip Generator...
echo.

:: Check for python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Error: Python is not installed or not in PATH.
    pause
    exit /b
)

:: Start the FastAPI server in a new terminal window
echo Starting Backend Server...
cd /d "%~dp0"
start /d "%~dp0" cmd /k "python main.py"

:: Open browser in a new window after a short delay
echo Opening http://localhost:8001 in your browser...
start "" "http://localhost:8001"

pause
