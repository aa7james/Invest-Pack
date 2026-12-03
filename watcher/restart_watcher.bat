@echo off
setlocal
rem ==========================================================================
rem  Invest-Pack - restart the Bloomberg watcher.
rem  Run this ON THE BLOOMBERG PC (double-click), while the Bloomberg Terminal
rem  is open and you are logged in. It re-registers the every-minute scheduled
rem  task and does one pull right now so you can see it working.
rem ==========================================================================
set "WDIR=%~dp0"
set "WDIR=%WDIR:~0,-1%"

echo ============================================================
echo  Invest-Pack - restarting the Bloomberg watcher
echo ============================================================
echo.
echo Registering the scheduled task (runs every minute)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%WDIR%\register_watcher.ps1" -WatcherDir "%WDIR%"
if errorlevel 1 (
  echo.
  echo *** Registration FAILED - see the message above. ***
  echo.
  pause
  exit /b 1
)

echo.
echo Running one pull now so you can see it work ^(may take a minute^)...
echo.
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 "%WDIR%\watch_and_run.py"
) else (
  python "%WDIR%\watch_and_run.py"
)

echo.
echo ------------------------------------------------------------
echo  Done. The watcher will now run automatically every minute.
echo  Go back to the dashboard and click "Reload view".
echo ------------------------------------------------------------
pause
