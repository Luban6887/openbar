# Auto-start OpenBar (if not already running).
# OpenBar turns itself off 60 seconds after the last pinned (@pet)
# session is done/unpinned. The widget also single-instance locks.
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$existing = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { $_.CommandLine -like '*openbar.py*' }
if ($existing) {
    Write-Host "OpenBar already running (PID $($existing.ProcessId))"
    exit 0
}
$pyw = (Get-Command pythonw).Source
Start-Process $pyw -ArgumentList 'openbar.py', '--auto-off-done', '60' -WorkingDirectory $dir
Write-Host "OpenBar started (auto-off 60s after last pinned session ends)"
