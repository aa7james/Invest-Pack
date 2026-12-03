@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - restart the Bloomberg watcher + catch up missing data.
rem  Run this ON THE BLOOMBERG PC (double-click), with the Bloomberg Terminal
rem  open and you logged in. It finds the watcher install folder, uses the
rem  Python that sits NEXT TO it (the one with the packages - NOT the Microsoft
rem  Store python), re-registers the every-minute task, and pulls the last
rem  ~4 months right now so any gap from the watcher being off is filled in.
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

rem --- 2. the interpreter is the python.exe sitting NEXT TO the install folder ---
for %%I in ("!TARGET!") do set "PYDIR=%%~dpI"
set "PYEXE=!PYDIR!python.exe"
set "PYWEXE=!PYDIR!pythonw.exe"
if not exist "!PYEXE!" (
  echo ============================================================
  echo  Found the watcher folder but not its Python:
  echo    expected: !PYEXE!
  echo  Tell Claude - the watcher's Python has moved.
  echo ============================================================
  pause
  exit /b 1
)

echo ============================================================
echo  Invest-Pack - restarting the Bloomberg watcher
echo  Install folder: !TARGET!
echo  Python:         !PYEXE!
echo ============================================================
echo.

rem --- 3. (re)register the every-minute scheduled task with the RIGHT python ---
echo Registering the scheduled task (runs every minute)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%SELF%\register_watcher.ps1" -WatcherDir "!TARGET!" -Pythonw "!PYWEXE!"
if errorlevel 1 (
  echo.
  echo *** Registration FAILED - see the message above. ***
  echo.
  pause
  exit /b 1
)

rem --- 4. catch-up pull NOW: everything from ~120 days ago through today ---
for /f %%d in ('powershell -NoProfile -Command "(Get-Date).AddDays(-120).ToString('yyyy-MM-dd')"') do set "SINCE=%%d"
echo.
echo Catching up all data since !SINCE! (this can take a few minutes)...
echo.
"!PYEXE!" "!TARGET!\historical_pull.py" --from !SINCE!
set "PULLRC=!errorlevel!"

echo.
if not "!PULLRC!"=="0" (
  echo ------------------------------------------------------------
  echo  The task is registered, but the catch-up pull reported an
  echo  error above (code !PULLRC!). The every-minute task will keep
  echo  trying. Send Claude a photo of the message above.
  echo ------------------------------------------------------------
) else (
  echo ------------------------------------------------------------
  echo  Done. Data is caught up and the watcher now runs every minute.
  echo  Go back to the dashboard and click "Reload view".
  echo ------------------------------------------------------------
)
pause
