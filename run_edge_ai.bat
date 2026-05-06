@echo off
setlocal
title EDGE-AI

set "ROOT=%~dp0"
set "VENV_PY=%ROOT%.venv\Scripts\python.exe"
set "VENV_PIP=%ROOT%.venv\Scripts\pip.exe"

cd /d "%ROOT%edge-ai"

if exist "%VENV_PY%" if exist "%VENV_PIP%" (
    "%VENV_PY%" YOLOv8LiveCam.py
) else (
    py YOLOv8LiveCam.py
)
