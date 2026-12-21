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
echo  This file's folder: "%SELF%"
echo ============================================================
echo.

rem --- 2. the file next to this .bat must exist AND be the NEW watcher ---------
if not exist "%SELF%\historical_pull.py" (
  echo ------------------------------------------------------------
  echo  Can't find historical_pull.py next to this .bat.
  echo  Looked in: "%SELF%"
  echo.
  echo  Run this file from your OneDrive "James" folder, where the
  echo  updated historical_pull.py lives. Wait for it to finish
  echo  syncing first ^(green tick, not a blue cloud^).
  echo ------------------------------------------------------------
  pause
  exit /b 1
)
rem nudge OneDrive to actually download the file if it is stored "online-only"
type "%SELF%\historical_pull.py" >nul 2>&1
findstr /C:"chain_total_return" "%SELF%\historical_pull.py" >nul 2>&1
if errorlevel 1 (
  echo ------------------------------------------------------------
  echo  The historical_pull.py next to this .bat is the OLD version
  echo  ^(it does not have the Total Return fix in it yet^).
  echo.
  echo  Run this file from your OneDrive "James" folder instead -
  echo  that is where the updated file is. Do NOT run it from inside
  echo  C:\Python312\Investment Pack. If you are already in the
  echo  James folder, wait for OneDrive to finish syncing ^(green
  echo  tick^) and try again.
  echo ------------------------------------------------------------
  pause
  exit /b 1
)

rem --- 3. is the watcher already up to date? ----------------------------------
findstr /C:"chain_total_return" "!TARGET!\historical_pull.py" >nul 2>&1
if not errorlevel 1 (
  echo ------------------------------------------------------------
  echo  The watcher is already up to date - nothing to install.
  echo  Total Return will heal itself on the next Refresh.
  echo ------------------------------------------------------------
  pause
  exit /b 0
)

rem --- 4. back up the current watcher, then copy the new one in ----------------
if exist "!TARGET!\historical_pull.py" copy /Y "!TARGET!\historical_pull.py" "!TARGET!\historical_pull.py.bak" >nul
echo  Copying historical_pull.py into the install folder ...
copy /Y "%SELF%\historical_pull.py" "!TARGET!\historical_pull.py"
set "RC=!errorlevel!"

echo.
if not "!RC!"=="0" (
  echo ------------------------------------------------------------
  echo  Copy failed ^(code !RC!^) - see the line just above for why.
  echo  If it mentions "being used by another process", the watcher
  echo  is mid-run; wait a minute and try again. Otherwise send
  echo  Claude a photo of this window.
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
