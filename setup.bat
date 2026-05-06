@echo off
setlocal

set "ROOT=%~dp0"
set "VENV_PY=%ROOT%.venv\Scripts\python.exe"
set "VENV_PIP=%ROOT%.venv\Scripts\pip.exe"
set "LOCAL_TEMP=%ROOT%.tmp"

if not exist "%LOCAL_TEMP%" mkdir "%LOCAL_TEMP%" >nul 2>&1
set "TEMP=%LOCAL_TEMP%"
set "TMP=%LOCAL_TEMP%"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"

if exist "C:\Program Files\nodejs\npm.cmd" (
    set "PATH=C:\Program Files\nodejs;%PATH%"
)

echo.
echo  =========================================================
echo    AI FIRE DEFENSE SYSTEM ^| SETUP
echo  =========================================================
echo.

echo [0/4] Ensuring local environment files exist...
if not exist "%ROOT%backend\.env" copy "%ROOT%backend\.env.example" "%ROOT%backend\.env" >nul
if not exist "%ROOT%frontend\.env" copy "%ROOT%frontend\.env.example" "%ROOT%frontend\.env" >nul
if not exist "%ROOT%edge-ai\.env" copy "%ROOT%edge-ai\.env.example" "%ROOT%edge-ai\.env" >nul

where npm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js/npm was not found in PATH.
    echo Install Node.js LTS from https://nodejs.org, then run this script again.
    pause
    exit /b 1
)

set "PY_CMD="
set "USE_UV=0"
py -3.12 --version >nul 2>&1
if not errorlevel 1 set "PY_CMD=py -3.12"

if not defined PY_CMD (
    where uv >nul 2>&1
    if not errorlevel 1 set "USE_UV=1"
)

if not defined PY_CMD (
    if "%USE_UV%"=="0" (
        where py >nul 2>&1
        if not errorlevel 1 set "PY_CMD=py"
    )
)

if not defined PY_CMD (
    if "%USE_UV%"=="0" (
        where python >nul 2>&1
        if not errorlevel 1 set "PY_CMD=python"
    )
)

if not defined PY_CMD if "%USE_UV%"=="0" (
    echo [ERROR] Python was not found in PATH.
    echo Install Python 3.12 or newer, then run this script again.
    pause
    exit /b 1
)

echo [1/4] Creating Python virtual environment...
if not exist "%VENV_PY%" (
    if "%USE_UV%"=="1" (
        uv python install 3.12 > "%ROOT%setup-python-error.log" 2>&1
        if errorlevel 1 (
            echo [ERROR] uv could not install Python 3.12.
            echo Details were written to setup-python-error.log.
            pause
            exit /b 1
        )
        uv venv --seed --python 3.12 "%ROOT%.venv" >> "%ROOT%setup-python-error.log" 2>&1
        if errorlevel 1 (
            echo [ERROR] uv could not create the Python virtual environment.
            echo Details were written to setup-python-error.log.
            pause
            exit /b 1
        )
    ) else (
        %PY_CMD% -m venv "%ROOT%.venv" > "%ROOT%setup-python-error.log" 2>&1
        if errorlevel 1 (
            echo [ERROR] Failed to create Python virtual environment.
            echo Try installing Python 3.12, or repair your Python install so venv/ensurepip works.
            echo Details were written to setup-python-error.log.
            pause
            exit /b 1
        )
    )
) else (
    echo Python virtual environment already exists.
)

if not exist "%VENV_PIP%" (
    echo [1/4] Bootstrapping pip in the virtual environment...
    "%VENV_PY%" -m ensurepip --upgrade --default-pip > "%ROOT%setup-python-error.log" 2>&1
    if errorlevel 1 (
        echo [ERROR] Python venv exists, but pip could not be installed into it.
        echo This usually means the current Python install has a broken ensurepip/venv setup.
        echo Install Python 3.12, delete the incomplete .venv folder, then rerun setup.bat.
        echo Details were written to setup-python-error.log.
        pause
        exit /b 1
    )
)

echo [2/4] Installing Python dependencies...
"%VENV_PY%" -m pip install --upgrade pip
if errorlevel 1 (
    echo [ERROR] Failed to upgrade pip.
    pause
    exit /b 1
)

"%VENV_PY%" -m pip install -r "%ROOT%edge-ai\requirements.txt"
if errorlevel 1 (
    echo [ERROR] Failed to install Python dependencies.
    echo If this happened on Python 3.13/3.14, install Python 3.12 and rerun setup.bat.
    pause
    exit /b 1
)

echo [3/4] Installing backend dependencies...
pushd "%ROOT%backend"
call npm install
if errorlevel 1 (
    popd
    echo [ERROR] Backend npm install failed.
    pause
    exit /b 1
)
popd

echo [4/4] Installing frontend dependencies...
pushd "%ROOT%frontend"
call npm install
if errorlevel 1 (
    popd
    echo [ERROR] Frontend npm install failed.
    pause
    exit /b 1
)
popd

echo.
echo Setup complete.
echo Run start.bat to launch the full local system.
echo.
pause
