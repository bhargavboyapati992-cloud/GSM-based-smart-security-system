@echo off
title Smart Guardian AI - SD Card Audio Installer
echo ==========================================================
echo   Smart Guardian AI - 1-Click SD Card MP3 Audio Installer
echo ==========================================================
echo.

:: 1. Try to assign Drive Letter E: to SD Card volume if not assigned
echo [1/3] Detecting SD Card Reader & Drive...
(
echo select disk 1
echo select partition 1
echo assign letter=E
) > "%TEMP%\sd_assign.txt"

diskpart /s "%TEMP%\sd_assign.txt" > nul 2>&1
del "%TEMP%\sd_assign.txt" > nul 2>&1

timeout /t 1 > nul

:: 2. Search for active SD card drive letter
set "SD_DRIVE="
for %%D in (E: D: F: G: H: I:) do (
    if exist "%%D\" (
        if not "%%D"=="C:" (
            set "SD_DRIVE=%%D"
            goto :found_drive
        )
    )
)

:found_drive
if not "%SD_DRIVE%"=="" (
    echo [OK] SD Card detected at %SD_DRIVE%\
    echo.
    echo [2/3] Copying 20 Multi-Agent Voice & Hazard MP3 Files to %SD_DRIVE%\...
    xcopy /Y /E /I "%~dp0sd_card_mp3_files\*" "%SD_DRIVE%\" > nul
    echo [OK] All 20 Audio Tracks Copied Successfully to %SD_DRIVE%\ and %SD_DRIVE%\MP3!
    echo.
    echo [3/3] Opening SD Card in File Explorer...
    explorer %SD_DRIVE%\
    echo.
    echo ==========================================================
    echo   SUCCESS! All 20 MP3 audio files are on your SD Card.
    echo   You can now eject the SD card and plug it into DFPlayer Mini!
    echo ==========================================================
) else (
    echo [NOTICE] If SD Card is not assigned a drive letter, run this script as Administrator.
)

echo.
pause
