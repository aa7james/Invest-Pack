@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - build the "Bank Indices" section (Equities tab).
rem
rem  Run this ON THE BLOOMBERG PC (double-click), with the Bloomberg Terminal
rem  open and you logged in. It:
rem    1. registers the 5 global bank indices (MSCI US / Europe / UK / EM Banks
rem       + FTSE/JSE Banks) and creates the 5 charts (P/B, P/E, Total Return in
rem       USD, Dividend Yield, SA 10Y vs Prime), then
rem    2. pulls their history from Bloomberg.
rem  After this the daily watcher keeps them current. You only run it once.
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
copy /Y "%SELF%\register_bank_indices.py" "!TARGET!\register_bank_indices.py" >nul
copy /Y "%SELF%\category_backfill.py" "!TARGET!\category_backfill.py" >nul

echo ============================================================
echo  Invest-Pack - building the Bank Indices section
echo  Install folder: !TARGET!
echo  Python:         !PYEXE!
echo ============================================================
echo.
echo  Step 1 of 2: registering indices and creating the charts ...
"!PYEXE!" "!TARGET!\register_bank_indices.py"
set "RC=!errorlevel!"
if not "!RC!"=="0" (
  echo.
  echo ------------------------------------------------------------
  echo  Setup reported an error above ^(code !RC!^).
  echo  Send Claude a photo of the message above and stop here.
  echo ------------------------------------------------------------
  pause
  exit /b 1
)

echo.
echo  Step 2 of 2: pulling the index history from Bloomberg ...
echo  This can take a few minutes. Leave the window open.
echo.
"!PYEXE!" "!TARGET!\category_backfill.py" --category "Bank Indices" --field PX_TO_BOOK_RATIO --field BEST_PE_RATIO --field CUMULATIVE_TOT_RETURN_GROSS_DVDS --field BEST_DIV_YLD --from 2010-01-01
set "RC=!errorlevel!"

rem --- park Total Return out of the daily feed so the watcher can't reset it ---
if "!RC!"=="0" "!PYEXE!" "!TARGET!\register_bank_indices.py" deactivate-tr

echo.
if not "!RC!"=="0" (
  echo ------------------------------------------------------------
  echo  The pull reported an error above ^(code !RC!^).
  echo  Send Claude a photo of the message above.
  echo ------------------------------------------------------------
) else (
  echo ------------------------------------------------------------
  echo  Done. Go to the dashboard, Equities tab, and click
  echo  "Reload view". The new "Bank Indices" section will be there.
  echo  P/B, P/E and Dividend Yield update daily on their own; the
  echo  Total Return chart refreshes whenever you re-run this file.
  echo ------------------------------------------------------------
)
pause
