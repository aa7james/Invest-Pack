@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - set up the SA Banks bubble (ROE vs forward EPS growth) to
rem  update itself from Bloomberg.
rem
rem  Run this ON THE BLOOMBERG PC (double-click), with the Bloomberg Terminal
rem  open and you logged in. It does two things:
rem    1. Registers the extra fields the bubble needs (ROE + the two EPS
rem       estimates, plus Investec's P/B).
rem    2. Pulls their history so the chart has values straight away.
rem  After this, the normal daily watcher keeps them fresh - no manual entry,
rem  and no re-running this. You only ever run it once.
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

rem --- 3. copy the latest tools next to the .env so they authenticate ---
copy /Y "%SELF%\register_bank_estimates.py" "!TARGET!\register_bank_estimates.py" >nul
copy /Y "%SELF%\category_backfill.py" "!TARGET!\category_backfill.py" >nul

echo ============================================================
echo  Invest-Pack - setting up the SA Banks bubble
echo  Install folder: !TARGET!
echo  Python:         !PYEXE!
echo ============================================================
echo.
echo  Step 1 of 2: registering the extra Bloomberg fields ...
"!PYEXE!" "!TARGET!\register_bank_estimates.py"
set "RC=!errorlevel!"
if not "!RC!"=="0" (
  echo.
  echo ------------------------------------------------------------
  echo  Registration reported an error above ^(code !RC!^).
  echo  Send Claude a photo of the message above and stop here.
  echo ------------------------------------------------------------
  pause
  exit /b 1
)

echo.
echo  Step 2 of 2: pulling their history from Bloomberg ...
echo  This can take a minute or two. Leave the window open.
echo.
"!PYEXE!" "!TARGET!\category_backfill.py" --category "SA Banks" --field RETURN_COM_EQY --field EEPS_CURR_YR --field BEST_EPS_NXT_YR --field PX_TO_BOOK_RATIO --from 2020-01-01
set "RC=!errorlevel!"

echo.
if not "!RC!"=="0" (
  echo ------------------------------------------------------------
  echo  The pull reported an error above ^(code !RC!^).
  echo  Send Claude a photo of the message above.
  echo ------------------------------------------------------------
) else (
  echo ------------------------------------------------------------
  echo  Done. Go to the dashboard and click "Reload view".
  echo  The SA Banks bubble now reads ROE, P/B and g straight from
  echo  Bloomberg, and the daily watcher keeps it current from now on.
  echo ------------------------------------------------------------
)
pause
