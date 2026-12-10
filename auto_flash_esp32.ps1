$cli = "C:\Users\bhargav boyapati\AppData\Local\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"

Write-Host "=========================================================="
Write-Host " GUARDIAN AI - BULLETPROOF ESP32 AUTO-FLASHER "
Write-Host " Waiting for ESP32 micro-USB cable to be plugged in... "
Write-Host "=========================================================="

# Close any background Arduino IDE or Python holding serial ports
Get-Process | Where-Object { $_.ProcessName -match "arduino-cli" } | Stop-Process -Force -ErrorAction SilentlyContinue

$knownPorts = @("COM7") # COM7 is the Raspberry Pi Gadget

while ($true) {
    $currentPorts = [System.IO.Ports.SerialPort]::GetPortNames()
    $espPorts = $currentPorts | Where-Object { $_ -notin $knownPorts }

    if ($espPorts.Count -gt 0) {
        $targetPort = $espPorts[0]
        Write-Host "`n>>> FOUND ESP32 ON $targetPort ! Starting Safe 115200 Baud Upload..."
        Start-Sleep -Milliseconds 600

        & $cli upload -p $targetPort --fqbn esp32:esp32:esp32:UploadSpeed=115200 smart_guardian\smart_guardian.ino
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "`n>>> [SUCCESS] FIRMWARE FLASHED 100% CLEANLY TO $targetPort !"
            Write-Host ">>> Stage 1 Emerald Green, Active Buzzer Cadences & 5-Stage Overrides are now ACTIVE!"
            break
        } else {
            Write-Host "`n>>> Retrying upload in 2 seconds..."
            Start-Sleep -Seconds 2
        }
    }
    Start-Sleep -Milliseconds 400
}

