@echo off
chcp 65001 >nul
title Smart Guardian AI - Live Windows Camera & Voice Node
echo ======================================================================
echo [SYSTEM] STARTING SMART GUARDIAN AI: WINDOWS VISION & VOICE BIOMETRICS NODE
echo ======================================================================

echo.
echo  • Camera: Active with Live On-Screen HUD Overlay
echo  • Biometrics: Bhargav, Navya, Nayana, Thanusri
echo  • Triggers:
echo      - Wireless Cloud MQTT (broker.hivemq.com) from Battery ESP32
echo      - USB / COM Serial Cable (if connected)
echo      - Press 'M' or Spacebar to simulate motion trigger
echo.
echo ======================================================================
python raspberry_pi_cam_node.py
pause
