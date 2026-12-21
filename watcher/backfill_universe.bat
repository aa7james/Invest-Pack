@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - refresh the "Universe Check" table (Equities tab).
rem
rem  First copy universe_snapshot.py from the James shared folder INTO the
rem  install folder, then run this .bat from the install folder on the Bloomberg
rem  PC, with the Bloomberg Terminal open and you logged in. It pulls every
rem  company's total returns (MTD / YTD / 1Y / 3Y p.a. / 5Y p.a., in ZAR) plus
rem  the 52-week Hi/Lo flags straight from Bloomberg and writes the whole table
rem  to the dashboard. Safe to run any time (e.g. monthly) - it just refreshes
rem  the snapshot.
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
if not exist "!PYEXE!" (
  echo ============================================================
  echo  Found the watcher folder but not its Python:
  echo    expected: !PYEXE!
  echo  Tell Claude - the watcher's Python has moved.
  echo ============================================================
  pause
  exit /b 1
)

rem --- 3. the script must already be in the install folder (copied in once) ---
if not exist "!TARGET!\universe_snapshot.py" (
  echo ============================================================
  echo  universe_snapshot.py is not in the install folder yet:
  echo     !TARGET!
  echo  Copy it there from the James shared folder ^(replace if asked^),
  echo  then run this again.
  echo ============================================================
  pause
  exit /b 1
)

echo ============================================================
echo  Invest-Pack - refreshing the Universe Check table
echo  Install folder: !TARGET!
echo  Python:         !PYEXE!
echo ============================================================
echo.
echo  Pulling total returns + Hi/Lo from Bloomberg for ~118 names ...
echo  This takes a minute or two. Leave the window open.
echo.
"!PYEXE!" "!TARGET!\universe_snapshot.py"
set "RC=!errorlevel!"

echo.
if not "!RC!"=="0" (
  echo ------------------------------------------------------------
  echo  The refresh reported an error above ^(code !RC!^).
  echo  Send Claude a photo of the message above.
  echo ------------------------------------------------------------
) else (
  echo ------------------------------------------------------------
  echo  Done. Open the dashboard, Equities tab, and hard-reload the
  echo  browser ^(Ctrl+Shift+R^). The Universe Check table, right
  echo  after SA Equities, now shows the latest figures.
  echo ------------------------------------------------------------
)
pause
