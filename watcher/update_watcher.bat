@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - install the latest watcher on the Bloomberg PC.
rem
rem  Run this ON THE BLOOMBERG PC (double-click). It copies the newest
rem  historical_pull.py (the daily Bloomberg pull) into the watcher's install
rem  folder. The main change: cumulative Total Return is now "chained" each day
rem  instead of being re-pulled over a short window, so the running total never
rem  resets to zero and any already-broken tail is healed on the next run.
rem
rem  You only need to run this once. After it, Total Return updates by itself
rem  on every refresh, like every other number - no more Total Return re-pulls.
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
  echo  Tell Claude where it is and he'll point the script there.
  echo ============================================================
  pause
  exit /b 1
)

echo ============================================================
echo  Invest-Pack - installing the latest watcher
echo  Install folder: !TARGET!
echo ============================================================
echo.

rem --- 2. back up the current watcher, then copy the new one in ----------------
if exist "!TARGET!\historical_pull.py" copy /Y "!TARGET!\historical_pull.py" "!TARGET!\historical_pull.py.bak" >nul
copy /Y "%SELF%\historical_pull.py" "!TARGET!\historical_pull.py" >nul
set "RC=!errorlevel!"

echo.
if not "!RC!"=="0" (
  echo ------------------------------------------------------------
  echo  Copy failed ^(code !RC!^). Send Claude a photo of this window.
  echo ------------------------------------------------------------
) else (
  echo ------------------------------------------------------------
  echo  Done. The watcher is updated.
  echo  Cumulative Total Return will now stay correct by itself -
  echo  the broken tail heals on the next refresh, and you never
  echo  need to re-pull Total Return again.
  echo  ^(The previous version was saved as historical_pull.py.bak.^)
  echo ------------------------------------------------------------
)
pause
