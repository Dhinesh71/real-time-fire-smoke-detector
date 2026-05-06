@echo off
setlocal

echo Starting Fire and Smoke Detection System...
echo Edge stream: http://localhost:8000/video_feed
echo Press Ctrl+C in this window to stop.

if exist "..\.venv\Scripts\python.exe" (
    if exist "..\.venv\Scripts\pip.exe" (
        "..\.venv\Scripts\python.exe" -c "import cv2, flask, pygame, requests, ultralytics" >nul 2>&1
        if errorlevel 1 (
            echo [ERROR] Python dependencies are missing in ..\.venv.
            echo Run setup.bat from the project root.
            pause
            exit /b 1
        )
        "..\.venv\Scripts\python.exe" YOLOv8LiveCam.py
    ) else (
        echo [ERROR] The project virtual environment is incomplete.
        echo Install Python 3.12, delete ..\.venv, then run setup.bat from the project root.
        pause
        exit /b 1
    )
) else (
    where py >nul 2>&1
    if errorlevel 1 (
        python -c "import cv2, flask, pygame, requests, ultralytics" >nul 2>&1
        if errorlevel 1 (
            echo [ERROR] Python dependencies are missing.
            echo Run setup.bat from the project root.
            pause
            exit /b 1
        )
        python YOLOv8LiveCam.py
    ) else (
        py -c "import cv2, flask, pygame, requests, ultralytics" >nul 2>&1
        if errorlevel 1 (
            echo [ERROR] Python dependencies are missing.
            echo Run setup.bat from the project root.
            pause
            exit /b 1
        )
        py YOLOv8LiveCam.py
    )
)

pause
