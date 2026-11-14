# Registers the gold bot to start automatically at Windows logon (restarts on failure).
# Run: powershell -ExecutionPolicy Bypass -File install_autostart.ps1
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$bat = Join-Path $dir "run.bat"
$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$bat`"" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "GoldPricesBot" -Action $action -Trigger $trigger `
    -Settings $settings -Description "Gold prices bot (golden-circle.net)" -Force
Write-Host "Done. The bot will start at every logon. To start it now:"
Write-Host "  Start-ScheduledTask -TaskName GoldPricesBot"
Write-Host "To remove autostart:"
Write-Host "  Unregister-ScheduledTask -TaskName GoldPricesBot -Confirm:`$false"
