# Stop OpenBar now.
$existing = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { $_.CommandLine -like '*openbar.py*' }
if ($existing) {
    $existing | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Write-Host "OpenBar stopped"
} else {
    Write-Host "OpenBar is not running"
}
