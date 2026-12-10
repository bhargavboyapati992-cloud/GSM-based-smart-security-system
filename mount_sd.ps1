$vol = Get-WmiObject Win32_Volume | Where-Object { $_.Label -eq 'bootfs' }
if ($vol) {
    try {
        $vol.DriveLetter = "E:"
        $vol.Put()
        Write-Host "SUCCESS: Assigned Drive Letter E: to bootfs volume!"
    } catch {
        Write-Host "Error setting drive letter: $_"
    }
} else {
    Write-Host "Volume bootfs not found."
}
Get-Volume
