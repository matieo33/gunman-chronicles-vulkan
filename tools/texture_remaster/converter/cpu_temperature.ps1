# Writes the CPU temperature to a small file a few times a second, until the converter closes.
# This is the only part that needs administrator rights: Windows gives out the real value to administrators only.
# It uses the sensor library and driver of the installed FanControl program and changes nothing.
param([string]$OutFile, [int]$ConverterId, [string]$Library = 'C:\Program Files (x86)\FanControl\LibreHardwareMonitorLib.dll')
$ErrorActionPreference = 'Stop'
$culture = [Globalization.CultureInfo]::InvariantCulture
try {
    $converter = Get-Process -Id $ConverterId
    Add-Type -Path $Library
    $computer = [LibreHardwareMonitor.Hardware.Computer]::new()
    $computer.IsCpuEnabled = $true
    $computer.Open()
    while (-not $converter.HasExited) {
        $top = 0
        foreach ($h in $computer.Hardware) {
            $h.Update()
            foreach ($s in $h.Sensors) {
                if ("$($s.SensorType)" -eq 'Temperature' -and $s.Value -gt $top -and $s.Value -lt 130) { $top = $s.Value }
            }
        }
        $now = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
        try { [IO.File]::WriteAllText($OutFile, "$now " + ([double]$top).ToString('0.0', $culture)) } catch { }
        Start-Sleep -Milliseconds 300
    }
    $computer.Close()
} catch {
    [IO.File]::WriteAllText($OutFile, "error $($_.Exception.Message)")
}
