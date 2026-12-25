@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Agyani Baba Studio
echo ==========================================
echo Agyani Baba Studio - YouTube Connection
echo No paid services. No automatic publishing.
echo ==========================================
set "STUDIO_HOME=%LOCALAPPDATA%\AgyaniBabaStudio"
if not exist "%STUDIO_HOME%" mkdir "%STUDIO_HOME%"
set "VENV=%STUDIO_HOME%\venv"
if exist "%VENV%\Scripts\python.exe" goto dependencies
where py >nul 2>&1
if not errorlevel 1 (
    py -3 -m venv "%VENV%"
    if not errorlevel 1 goto dependencies
)
where python >nul 2>&1
if not errorlevel 1 (
    python -m venv "%VENV%"
    if not errorlevel 1 goto dependencies
)
echo Python 3.10 or newer is required.
echo Download it for free from https://www.python.org/downloads/windows/
echo Enable Add Python to PATH during installation, then run this again.
goto failed

:dependencies
"%VENV%\Scripts\python.exe" -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 (
    echo Python 3.10 or newer is required. Please update Python.
    goto failed
)
"%VENV%\Scripts\python.exe" -c "import googleapiclient, google_auth_oauthlib, google_auth_httplib2" >nul 2>&1
if errorlevel 1 (
    echo Installing the free Google Python libraries. Please wait...
    "%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -r "%~dp0requirements.txt"
    if errorlevel 1 goto failed
)
"%VENV%\Scripts\python.exe" "%~dp0studio.py" %*
if errorlevel 1 goto failed
echo.
pause
exit /b 0

:failed
echo.
echo Setup or connection did not complete. No automatic publishing was attempted.
pause
exit /b 1
