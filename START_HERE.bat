@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python 3.10 or newer was not found.
    echo Install Python from https://www.python.org/downloads/windows/
    echo Enable "Add Python to PATH", then run this file again.
    pause
    exit /b 1
)

python -m pip show pymobiledevice3 >nul 2>nul
if errorlevel 1 (
    echo Installing the required iOS device support library...
    python -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 (
        echo Dependency installation failed. Check your internet connection and Python setup.
        pause
        exit /b 1
    )
)

if exist "%~dp0MetalHudLauncher.exe" (
    start "" "%~dp0MetalHudLauncher.exe"
    exit /b 0
)

call "%~dp0启动.bat"
