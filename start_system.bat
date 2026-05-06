@echo off
setlocal
title AI Fire Defense System

set "ROOT=%~dp0"
set "VENV_PY=%ROOT%.venv\Scripts\python.exe"
set "VENV_PIP=%ROOT%.venv\Scripts\pip.exe"
set "NPM_CMD=npm.cmd"

if exist "C:\Program Files\nodejs\npm.cmd" (
    set "PATH=C:\Program Files\nodejs;%PATH%"
    set "NPM_CMD=C:\Program Files\nodejs\npm.cmd"
)

echo.
echo  =========================================================
echo    AI FIRE DEFENSE SYSTEM ^| LOCAL FULL STACK
echo  =========================================================
echo.

where npm >nul 2>&1
if errorlevel 1 (
    if exist "C:\Program Files\nodejs\npm.cmd" set "PATH=C:\Program Files\nodejs;%PATH%"
)

where npm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js/npm was not found in PATH.
    echo Install Node.js LTS, then run setup.bat before starting the system.
    pause
    exit /b 1
)

if exist "%VENV_PY%" (
    if exist "%VENV_PIP%" (
        set "PY_MODE=venv"
    )
)

if not defined PY_MODE (
    where py >nul 2>&1
    if errorlevel 1 (
        where python >nul 2>&1
        if errorlevel 1 (
            echo [ERROR] Python was not found in PATH.
            echo Install Python 3.12+, then run setup.bat before starting the system.
            pause
            exit /b 1
        ) else (
            set "PY_MODE=python"
        )
    ) else (
        set "PY_MODE=py"
    )
)

if not exist "%ROOT%edge-ai\optimized150.pt" (
    echo [ERROR] YOLO model missing: edge-ai\optimized150.pt
    echo Put the trained model file there before starting Edge-AI.
    pause
    exit /b 1
)

echo [CHECK] Verifying Python dependencies...
if "%PY_MODE%"=="venv" (
    "%VENV_PY%" -c "import cv2, flask, pygame, requests, ultralytics" >nul 2>&1
) else if "%PY_MODE%"=="py" (
    py -c "import cv2, flask, pygame, requests, ultralytics" >nul 2>&1
) else (
    python -c "import cv2, flask, pygame, requests, ultralytics" >nul 2>&1
)

if errorlevel 1 (
    echo [ERROR] Python dependencies are missing for Edge-AI.
    echo Missing packages commonly include cv2/opencv-python, ultralytics, flask, pygame, and requests.
    echo.
    echo Recommended fix:
    echo   1. Install Python 3.12
    echo   2. Delete the incomplete .venv folder
    echo   3. Run setup.bat again
    echo.
    echo Current detected Python:
    py --version 2>nul
    pause
    exit /b 1
)

echo [CLEANUP] Stopping old service windows from previous runs...
taskkill /F /FI "WINDOWTITLE eq BACKEND*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq FRONTEND*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq EDGE-AI*" >nul 2>&1
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*YOLOv8LiveCam.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1
timeout /t 1 /nobreak >nul

echo [1/3] Launching Backend API on http://localhost:5000 ...
start "BACKEND" /D "%ROOT%" cmd /k run_backend.bat
timeout /t 3 /nobreak >nul

echo [2/3] Launching Frontend Dashboard on http://localhost:5173 ...
start "FRONTEND" /D "%ROOT%" cmd /k run_frontend.bat
timeout /t 4 /nobreak >nul

echo [3/3] Launching Edge-AI camera stream on http://localhost:8000/video_feed ...
start "EDGE-AI" /D "%ROOT%" cmd /k run_edge_ai.bat
timeout /t 2 /nobreak >nul

echo [BROWSER] Opening dashboard...
start "" "http://localhost:5173"

echo.
echo  =========================================================
echo    SYSTEM INITIALIZED
echo    Dashboard  : http://localhost:5173
echo    Backend API: http://localhost:5000
echo    Health     : http://localhost:5000/health
echo    Edge Feed  : http://localhost:8000/video_feed
echo  =========================================================
echo.
echo  Keep the service windows open while using the system.
echo  Close the BACKEND, FRONTEND, and EDGE-AI windows to stop it.
echo.
pause
