@echo off
title Smart Guardian AI - Raspberry Pi Multi-WiFi & Camera SD Card Fixer
color 0A
echo ======================================================================
echo    SMART GUARDIAN AI: 1-CLICK PI MULTI-WIFI & CAMERA SD PROVISIONER
echo ======================================================================
echo.

:: 0. Run the New Master Permanent Provisioner
if exist "%~dp0\.venv\Scripts\python.exe" (
    "%~dp0\.venv\Scripts\python.exe" "%~dp0\permanent_pi_provisioner.py"
    if %errorlevel% equ 0 (
        echo.
        echo [DONE] Permanent Provisioning Complete!
        pause
        exit /b 0
    )
)

:: 1. Attempt to mount or assign SD Card Partition 1 to Drive E: via diskpart
echo [1/4] Detecting SD Card Reader and Boot Partition...
(
echo select disk 1
echo select partition 1
echo assign letter=E
) | diskpart > nul 2>&1

timeout /t 2 > nul

:: 2. Locate the SD card drive by finding boot files
set "TARGET_DRIVE="
if exist "E:\config.txt" (
    set "TARGET_DRIVE=E:"
) else (
    for %%D in (D: E: F: G: H: I: J: K:) do (
        if exist "%%D\config.txt" set "TARGET_DRIVE=%%D"
        if exist "%%D\cmdline.txt" set "TARGET_DRIVE=%%D"
    )
)

if "%TARGET_DRIVE%"=="" (
    echo.
    echo [!] SD Card Boot Partition was not detected automatically.
    echo Please plug your Raspberry Pi Micro-SD card into your laptop's SD reader.
    echo If it is plugged in, right-click this script and select 'Run as Administrator'.
    echo.
    pause
    exit /b 1
)

echo [OK] SD Card Boot Partition detected at: %TARGET_DRIVE%\
echo.

:: 3. Enable SSH unconditionally
echo [2/4] Enabling SSH Service on boot...
type nul > "%TARGET_DRIVE%\ssh"
type nul > "%TARGET_DRIVE%\ssh.txt"
echo [OK] SSH enabled.

:: 4. Write Universal Multi-WiFi wpa_supplicant.conf (Bullseye / Legacy / First-Boot)
echo [3/4] Writing Universal Multi-WiFi Configuration to SD Card...
(
echo country=US
echo ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
echo update_config=1
echo.
echo network={
echo     ssid="GuardianAI-System"
echo     key_mgmt=NONE
echo     priority=110
echo }
echo.
echo network={
echo     ssid="VFSTR-WIFI"
echo     key_mgmt=NONE
echo     priority=105
echo }
echo.
echo network={
echo     ssid="VFSTR-NBLOCK_5G"
echo     key_mgmt=NONE
echo     priority=105
echo }
echo.
echo network={
echo     ssid="Project"
echo     key_mgmt=NONE
echo     priority=100
echo }
echo.
echo network={
echo     ssid="Prakash"
echo     psk="7981288383"
echo     key_mgmt=WPA-PSK
echo     priority=90
echo }
echo.
echo network={
echo     ssid="bhargav"
echo     psk="abcd1234"
echo     key_mgmt=WPA-PSK
echo     priority=80
echo }
echo.
echo network={
echo     ssid="BHARGAV"
echo     psk="abcd1234"
echo     key_mgmt=WPA-PSK
echo     priority=80
echo }
echo.
echo network={
echo     ssid="vivo_V30e"
echo     psk="66778899"
echo     key_mgmt=WPA-PSK
echo     priority=70
echo }
echo.
echo network={
echo     ssid="realme P1 5G"
echo     psk="uday1234"
echo     key_mgmt=WPA-PSK
echo     priority=70
echo }
echo.
echo network={
echo     ssid="Infinix NOTE 60 Pro"
echo     psk="vasanth2006"
echo     key_mgmt=WPA-PSK
echo     priority=70
echo }
echo.
echo network={
echo     ssid="PALNADU 408_5G"
echo     psk="palnadu408"
echo     key_mgmt=WPA-PSK
echo     priority=60
echo }
echo.
echo network={
echo     ssid="KINGS 305_5G"
echo     psk="kings305"
echo     key_mgmt=WPA-PSK
echo     priority=50
echo }
) > "%TARGET_DRIVE%\wpa_supplicant.conf"

:: 5. Create NetworkManager system-connections folder and keyfile for Bookworm
echo [4/4] Provisioning NetworkManager connection files for Raspberry Pi OS Bookworm...
if not exist "%TARGET_DRIVE%\system-connections" mkdir "%TARGET_DRIVE%\system-connections" 2>nul

:: 5a. ESP32 Direct Peer AP (Zero Password Open Network)
(
echo [connection]
echo id=GuardianAI-System
echo uuid=c0de1234-cafe-4321-beef-000000000000
echo type=wifi
echo autoconnect=true
echo autoconnect-priority=110
echo.
echo [wifi]
echo mode=infrastructure
echo ssid=GuardianAI-System
echo.
echo [ipv4]
echo method=auto
echo.
echo [ipv6]
echo method=auto
) > "%TARGET_DRIVE%\system-connections\GuardianAI-System.nmconnection"

:: 5b. College Campus Open Wi-Fi (VFSTR-WIFI - Zero Password Open Network)
(
echo [connection]
echo id=VFSTR-WIFI
echo uuid=c0de1234-cafe-4321-beef-000000000005
echo type=wifi
echo autoconnect=true
echo autoconnect-priority=105
echo.
echo [wifi]
echo mode=infrastructure
echo ssid=VFSTR-WIFI
echo.
echo [ipv4]
echo method=auto
echo.
echo [ipv6]
echo method=auto
) > "%TARGET_DRIVE%\system-connections\VFSTR-WIFI.nmconnection"

:: 5c. Project Open Wi-Fi (Zero Password Open Network)
(
echo [connection]
echo id=Project
echo uuid=c0de1234-cafe-4321-beef-000000000006
echo type=wifi
echo autoconnect=true
echo autoconnect-priority=100
echo.
echo [wifi]
echo mode=infrastructure
echo ssid=Project
echo.
echo [ipv4]
echo method=auto
echo.
echo [ipv6]
echo method=auto
) > "%TARGET_DRIVE%\system-connections\Project.nmconnection"

:: 5d. WPA-PSK Secured Hotspots
(
echo [connection]
echo id=Prakash
echo uuid=c0de1234-cafe-4321-beef-000000000001
echo type=wifi
echo autoconnect=true
echo autoconnect-priority=90
echo.
echo [wifi]
echo mode=infrastructure
echo ssid=Prakash
echo.
echo [wifi-security]
echo key-mgmt=wpa-psk
echo psk=7981288383
echo.
echo [ipv4]
echo method=auto
echo.
echo [ipv6]
echo method=auto
) > "%TARGET_DRIVE%\system-connections\Prakash.nmconnection"

(
echo [connection]
echo id=bhargav
echo uuid=c0de1234-cafe-4321-beef-000000000002
echo type=wifi
echo autoconnect=true
echo autoconnect-priority=80
echo.
echo [wifi]
echo mode=infrastructure
echo ssid=bhargav
echo.
echo [wifi-security]
echo key-mgmt=wpa-psk
echo psk=abcd1234
echo.
echo [ipv4]
echo method=auto
echo.
echo [ipv6]
echo method=auto
) > "%TARGET_DRIVE%\system-connections\bhargav.nmconnection"

(
echo [connection]
echo id=vivo_V30e
echo uuid=c0de1234-cafe-4321-beef-000000000003
echo type=wifi
echo autoconnect=true
echo autoconnect-priority=70
echo.
echo [wifi]
echo mode=infrastructure
echo ssid=vivo_V30e
echo.
echo [wifi-security]
echo key-mgmt=wpa-psk
echo psk=66778899
echo.
echo [ipv4]
echo method=auto
echo.
echo [ipv6]
echo method=auto
) > "%TARGET_DRIVE%\system-connections\vivo_V30e.nmconnection"

(
echo [connection]
echo id=PALNADU 408_5G
echo uuid=c0de1234-cafe-4321-beef-000000000004
echo type=wifi
echo autoconnect=true
echo autoconnect-priority=100
echo.
echo [wifi]
echo mode=infrastructure
echo ssid=PALNADU 408_5G
echo.
echo [wifi-security]
echo key-mgmt=wpa-psk
echo psk=palnadu408
echo.
echo [ipv4]
echo method=auto
echo.
echo [ipv6]
echo method=auto
) > "%TARGET_DRIVE%\system-connections\PALNADU_408_5G.nmconnection"

:: Copy latest camera node script to SD card root for easy transfer
copy /Y "%~dp0raspberry_pi_cam_node.py" "%TARGET_DRIVE%\raspberry_pi_cam_node.py" > nul
copy /Y "%~dp0setup_pi_wifi.sh" "%TARGET_DRIVE%\setup_pi_wifi.sh" > nul

echo.
echo ======================================================================
echo  SUCCESS! Multi-WiFi & Hardware Camera Configured on SD Card (%TARGET_DRIVE%\)!
echo ======================================================================
echo.
echo  1. Safely unplug SD card from laptop.
echo  2. Plug it back into Raspberry Pi 4B.
echo  3. Ensure CSI Ribbon Cable is firmly inserted:
echo     - Blue tape faces USB/Ethernet ports
echo     - Black clip is pressed down to lock
echo  4. Power on Raspberry Pi!
echo     It will now auto-connect to Wi-Fi 'Prakash' or hotspot 'bhargav'!
echo.
echo ======================================================================
echo.
pause
