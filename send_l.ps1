$port = New-Object System.IO.Ports.SerialPort("COM5", 115200)
$port.ReadTimeout = 1500
$port.WriteTimeout = 1500
$port.DtrEnable = $false
$port.RtsEnable = $false
try {
    $port.Open()
    Start-Sleep -Milliseconds 200
    Write-Host "Sending 'L'..."
    $port.WriteLine("L")
    Start-Sleep -Milliseconds 400
    $start = Get-Date
    while ((Get-Date) - $start -lt (New-TimeSpan -Seconds 3)) {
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

