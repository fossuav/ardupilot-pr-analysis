#!/bin/bash
# Stop the Windows-side bridge.py for a COM port (default COM15), found by its
# command line, so the port is free for an upload. Leaves other bridges alone.
port=${1:-COM15}
powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object { \$_.CommandLine -match 'bridge.py' -and \$_.CommandLine -match '$port' } | ForEach-Object { Write-Output (\"stopping \" + \$_.ProcessId + \" \" + \$_.CommandLine); Stop-Process -Id \$_.ProcessId -Force }" | tr -d '\r'
