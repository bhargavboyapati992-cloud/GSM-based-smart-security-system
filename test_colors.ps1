$port = New-Object System.IO.Ports.SerialPort("COM5", 115200)
$port.ReadTimeout = 1500
$port.WriteTimeout = 1500
$port.DtrEnable = $false
$port.RtsEnable = $false
try {
    $port.Open()
    Start-Sleep -Milliseconds 200
    Write-Host "Sending 'GREEN' (Forcing Stage 1 Safe State Green for 30s)..."
    $port.WriteLine("GREEN")
    Start-Sleep -Milliseconds 500
    $start = Get-Date
    while ((Get-Date) - $start -lt (New-TimeSpan -Seconds 2)) {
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

