$port = New-Object System.IO.Ports.SerialPort("COM5", 115200)
$port.ReadTimeout = 1500
$port.WriteTimeout = 1500
try {
    $port.Open()
    Start-Sleep -Milliseconds 400
    Write-Host "Sending RGB_ANODE..."
    $port.WriteLine("RGB_ANODE")
    Start-Sleep -Milliseconds 500
    $start = Get-Date
    while ((Get-Date) - $start -lt (New-TimeSpan -Seconds 4)) {
        try {
            $line = $port.ReadLine()
            Write-Host $line
        } catch {}
    }
} catch {
    Write-Host "Error: $_"
} finally {
    if ($port -and $port.IsOpen) {
        $port.Close()
    }
}

