@echo off
title Smart Guardian AI - Permanent Raspberry Pi Provisioner
color 0A

echo ======================================================================
echo    SMART GUARDIAN AI: PERMANENT PI HARDWARE CAMERA ^& MULTI-WIFI FIX
echo ======================================================================
echo.

:: 1. If project virtualenv python is available, run directly
if exist "%~dp0\.venv\Scripts\python.exe" (
    "%~dp0\.venv\Scripts\python.exe" "%~dp0\permanent_pi_provisioner.py"
    if %errorlevel% equ 0 (
        echo.
        echo [DONE] SD Card Provisioning Complete!
        pause
        exit /b 0
    )
)

:: 2. Fall back to system python
python "%~dp0\permanent_pi_provisioner.py"
if %errorlevel% equ 0 (
    echo.
    echo [DONE] SD Card Provisioning Complete!
    pause
    exit /b 0
)

echo.
echo [!] If python was not found or failed, please enter the SD card drive letter (e.g. E):
set /p USER_DRIVE="Enter Drive Letter (e.g. E): "
if not "%USER_DRIVE%"=="" (
    if exist "%~dp0\.venv\Scripts\python.exe" (
        "%~dp0\.venv\Scripts\python.exe" "%~dp0\permanent_pi_provisioner.py" --drive %USER_DRIVE%:\
    ) else (
        python "%~dp0\permanent_pi_provisioner.py" --drive %USER_DRIVE%:\
    )
)

echo.
pause
