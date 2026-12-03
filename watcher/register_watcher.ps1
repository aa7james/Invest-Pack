# Registers (or re-registers) the Invest-Pack Bloomberg watcher as a Windows
# scheduled task that runs every minute in the logged-in Bloomberg session.
# Called by restart_watcher.bat — you don't normally run this by hand.
param(
  [string]$WatcherDir,
  [string]$Pythonw   # full path to the CORRECT pythonw.exe (the one with the packages)
)
$ErrorActionPreference = 'Stop'

$WatcherDir = ($WatcherDir).TrimEnd('\')
$script = Join-Path $WatcherDir 'watch_and_run.py'
if (-not (Test-Path $script)) { Write-Host "Cannot find $script"; exit 2 }

# Use the pythonw.exe we were handed (next to the install folder). Only fall
# back to a PATH lookup if it wasn't given — never silently grab the Microsoft
# Store stub, which has none of the watcher's packages installed.
$pyw = $null
if ($Pythonw -and (Test-Path $Pythonw)) { $pyw = $Pythonw }
if (-not $pyw) {
  $cand = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
  if ($cand -and $cand -notmatch 'WindowsApps') { $pyw = $cand }
}
if (-not $pyw) { Write-Host 'No valid pythonw.exe found. Pass the real one via -Pythonw.'; exit 3 }

$action = New-ScheduledTaskAction -Execute $pyw -Argument ('"{0}"' -f $script) -WorkingDirectory $WatcherDir

# Fire once immediately, then repeat every minute, indefinitely.
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date)
$rep = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 1)
$trigger.Repetition = $rep.Repetition

$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
  -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1)

# Run as the logged-in user, only while logged on — the Bloomberg API needs the
# interactive Terminal session. No admin rights required.
$principal = New-ScheduledTaskPrincipal -UserId ('{0}\{1}' -f $env:USERDOMAIN, $env:USERNAME) `
  -LogonType Interactive -RunLevel Limited

# Remove the old/legacy task names if present, so we don't leave duplicates.
foreach ($old in @('InvestPackRefresh')) {
  try { Unregister-ScheduledTask -TaskName $old -Confirm:$false -ErrorAction Stop; Write-Host "Removed old task '$old'." } catch {}
}

Register-ScheduledTask -TaskName 'InvestPackWatcher' -Action $action -Trigger $trigger `
  -Settings $settings -Principal $principal `
  -Description 'Invest-Pack: every minute, check Supabase for a refresh request and pull from Bloomberg.' `
  -Force | Out-Null

Write-Host ("Registered scheduled task 'InvestPackWatcher'  ->  {0}" -f $pyw)
Write-Host ("  pulling script: {0}" -f $script)
