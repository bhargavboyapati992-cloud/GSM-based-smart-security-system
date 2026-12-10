param(
    [string]$Command = "GREEN"
)
try {
    $port = New-Object System.IO.Ports.SerialPort "COM5", 115200, "None", 8, "One"
    $port.ReadTimeout = 1500
    $port.WriteTimeout = 1500
    $port.DtrEnable = $false
    $port.RtsEnable = $false
    $port.Open()
    Start-Sleep -Milliseconds 300
    $port.WriteLine($Command)
    Start-Sleep -Milliseconds 800
    while ($port.BytesToRead -gt 0) {
        $line = $port.ReadLine()
        Write-Output $line
    }
} catch {
    Write-Error $_
} finally {
    if ($port -and $port.IsOpen) {
        $port.Close()
    }
}
