@echo off
title Smart Guardian AI - Raspberry Pi Password Reset
color 0A
echo ======================================================================
echo 🛡️  SMART GUARDIAN: 1-CLICK RASPBERRY PI PASSWORD RESET (AUTO-COPY)
echo ======================================================================
echo.

:: 1. Assign Drive Letter E: to SD Card Partition 1 via diskpart
echo [1/3] Mounting SD Card Boot Partition...
(
echo select disk 1
echo select partition 1
echo assign letter=E
) | diskpart > nul 2>&1

timeout /t 2 > nul

:: 2. Locate the SD card drive
set "TARGET_DRIVE="
if exist E:\ (
    set "TARGET_DRIVE=E:"
) else (
    for %%D in (D: E: F: G: H: I: J:) do (
        if exist "%%D\config.txt" set "TARGET_DRIVE=%%D"
        if exist "%%D\cmdline.txt" set "TARGET_DRIVE=%%D"
    )
)

if not "%TARGET_DRIVE%"=="" (
    echo [2/3] SD Card detected at %TARGET_DRIVE%\
    echo.
    echo [3/3] Copying userconf.txt to reset password to '1234'...
    copy /Y "%~dp0userconf.txt" "%TARGET_DRIVE%\userconf.txt"
    copy /Y "%~dp0userconf.txt" "%TARGET_DRIVE%\userconf"
    echo.
    echo ======================================================================
    echo  🎉 SUCCESS! Password reset file is now on your SD Card (%TARGET_DRIVE%\)!
    echo ======================================================================
    echo.
    echo  • New Password:  1234
    echo  • Username:      bhargav (or pi)
    echo.
    echo  What to do now:
    echo  1. Safely unplug the SD card from your laptop.
    echo  2. Plug it back into your Raspberry Pi and turn it on.
    echo  3. Run in PowerShell: ssh bhargav@10.218.192.176
    echo     Password: 1234
    echo ======================================================================
    echo.
    explorer %TARGET_DRIVE%\
) else (
    echo.
    echo ======================================================================
    echo [!] NOTE: To assign a drive letter, Windows requires Administrator rights.
    echo Please RIGHT-CLICK this file and select:
    echo        --^> "Run as administrator"
    echo ======================================================================
)

echo.
pause
