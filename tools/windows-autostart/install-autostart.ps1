# Starts turing-smart-screen-python automatically on Windows: a scheduled task runs turing-supervisor.pyw at logon,
# with administrator rights (needed by LibreHardwareMonitor for CPU temperature and other sensors) and no window.
# The supervisor restarts the monitor when it stops, e.g. after the screen is unplugged and plugged back.
#
# Run once from PowerShell opened as Administrator, in the repository folder:
#   powershell -ExecutionPolicy Bypass -File tools\windows-autostart\install-autostart.ps1
# To remove it:
#   powershell -ExecutionPolicy Bypass -File tools\windows-autostart\install-autostart.ps1 -Uninstall

param([switch]$Uninstall)

$ErrorActionPreference = "Stop"
$TaskName = "Turing Smart Screen"

$identity = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $identity.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script from PowerShell opened as Administrator."
}

if ($Uninstall) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Scheduled task '$TaskName' removed. If the monitor is running, stop it with Exit in its tray icon."
    exit 0
}

$Repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$Pythonw = Join-Path $Repo "venv\Scripts\pythonw.exe"
$Supervisor = Join-Path $PSScriptRoot "turing-supervisor.pyw"

if (-not (Test-Path $Pythonw)) {
    throw "$Pythonw not found. Create the virtual environment first, in $Repo :`n  python -m venv venv`n  .\venv\Scripts\pip install -r requirements.txt"
}

$User = "$env:USERDOMAIN\$env:USERNAME"
$Action = New-ScheduledTaskAction -Execute $Pythonw -Argument "`"$Supervisor`"" -WorkingDirectory $Repo
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User $User
$Principal = New-ScheduledTaskPrincipal -UserId $User -LogonType Interactive -RunLevel Highest
# No time limit, also on battery; if the supervisor itself ever crashes, Task Scheduler starts it again every minute
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Principal $Principal `
    -Settings $Settings -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName

Write-Host "Scheduled task '$TaskName' installed and started: the monitor now starts at every logon."
Write-Host "Supervisor log: $Repo\supervisor.log"