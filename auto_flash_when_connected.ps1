Write-Host "Waiting for ESP32 (COM5) to be plugged in..."
$cli = "C:\Users\bhargav boyapati\AppData\Local\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"

while ($true) {
    $ports = [System.IO.Ports.SerialPort]::GetPortNames()
    if ($ports -contains "COM5") {
        Write-Host "COM5 Detected! Uploading firmware now..."
        Start-Sleep -Milliseconds 800
        & $cli upload -p COM5 --fqbn esp32:esp32:esp32 smart_guardian\smart_guardian.ino
        if ($LASTEXITCODE -eq 0) {
            Write-Host "SUCCESS: Firmware uploaded successfully to COM5!"
            break
        } else {
            Write-Host "Upload failed, retrying in 2 seconds..."
            Start-Sleep -Seconds 2
        }
    }
    Start-Sleep -Milliseconds 500
}

