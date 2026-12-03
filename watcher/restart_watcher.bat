@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - restart the Bloomberg watcher + catch up missing data.
rem  Run this ON THE BLOOMBERG PC (double-click), with the Bloomberg Terminal
rem  open and you logged in. It finds the watcher install folder, re-registers
rem  the every-minute scheduled task, and pulls the last ~4 months right now so
rem  any gap from the watcher being off is filled in.
rem ==========================================================================
set "SELF=%~dp0"
set "SELF=%SELF:~0,-1%"

rem --- 1. locate the real install folder (has watch_and_run.py AND the .env) ---
set "TARGET="
for %%P in (
  "C:\Python314\Investment Pack"
  "C:\Python313\Investment Pack"
  "C:\Python312\Investment Pack"
  "C:\Python311\Investment Pack"
) do if not defined TARGET if exist "%%~P\watch_and_run.py" if exist "%%~P\.env" set "TARGET=%%~P"

if not defined TARGET (
  for /f "delims=" %%F in ('dir /b /s "C:\Python3*\Investment Pack\.env" 2^>nul') do if not defined TARGET set "TARGET=%%~dpF"
)
if defined TARGET if "!TARGET:~-1!"=="\" set "TARGET=!TARGET:~0,-1!"

if not defined TARGET (
  echo ============================================================
  echo  Could not find the watcher folder ^(the one with .env^).
  echo  It is usually:  C:\Python3xx\Investment Pack
  echo  Open that folder, copy restart_watcher.bat + register_watcher.ps1
  echo  into it, and run it from there. ^(Or tell Claude where it is.^)
  echo ============================================================
  pause
  exit /b 1
)

echo ============================================================
echo  Invest-Pack - restarting the Bloomberg watcher
echo  Install folder: !TARGET!
echo ============================================================
echo.

rem --- 2. (re)register the every-minute scheduled task ---
echo Registering the scheduled task (runs every minute)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%SELF%\register_watcher.ps1" -WatcherDir "!TARGET!"
if errorlevel 1 (
  echo.
  echo *** Registration FAILED - see the message above. ***
  echo.
  pause
  exit /b 1
)

rem --- 3. catch-up pull NOW: everything from ~120 days ago through today ---
for /f %%d in ('powershell -NoProfile -Command "(Get-Date).AddDays(-120).ToString('yyyy-MM-dd')"') do set "SINCE=%%d"
echo.
echo Catching up all data since !SINCE! (this can take a few minutes)...
echo.
where py >nul 2>nul
if !errorlevel!==0 (
  py -3 "!TARGET!\historical_pull.py" --from !SINCE!
) else (
  python "!TARGET!\historical_pull.py" --from !SINCE!
)

echo.
echo ------------------------------------------------------------
echo  Done. Data is caught up and the watcher now runs every minute.
echo  Go back to the dashboard and click "Reload view".
echo ------------------------------------------------------------
pause
