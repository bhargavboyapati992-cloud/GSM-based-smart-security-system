$port = New-Object System.IO.Ports.SerialPort("COM5", 115200)
$port.ReadTimeout = 2000
$port.WriteTimeout = 2000
$port.DtrEnable = $false
$port.RtsEnable = $false
try {
    $port.Open()
    Write-Host "[COM5] Connected to ESP32! Live stream (6 seconds):"
    Write-Host "--------------------------------------------------"
    $start = Get-Date
    while ((Get-Date) - $start -lt (New-TimeSpan -Seconds 6)) {
        try {
            $line = $port.ReadLine()
            Write-Host $line
        } catch {}
    }
    Write-Host "--------------------------------------------------"
} catch {
    Write-Host "Error opening COM5: $_"
} finally {
    if ($port -and $port.IsOpen) {
        $port.Close()
    }
}
