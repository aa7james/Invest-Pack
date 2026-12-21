@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - build the "Bank Indices" section (Equities tab).
rem
rem  First copy register_bank_indices.py (and category_backfill.py, if missing)
rem  from the James shared folder INTO the install folder, then run this .bat
rem  from the install folder on the Bloomberg PC, with the Bloomberg Terminal
rem  open and you logged in. It runs the scripts that live in the install folder
rem  (it does NOT read the shared folder). It:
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

rem --- 3. the scripts must already be in the install folder (copied in once) ---
if not exist "!TARGET!\register_bank_indices.py" (
  echo ============================================================
  echo  register_bank_indices.py is not in the install folder yet:
  echo     !TARGET!
  echo  Copy it there from the James shared folder ^(replace if asked^),
  echo  then run this again.
  echo ============================================================
  pause
  exit /b 1
)
if not exist "!TARGET!\category_backfill.py" (
  echo ============================================================
  echo  category_backfill.py is not in the install folder:
  echo     !TARGET!
  echo  Copy it there from the James shared folder, then retry.
  echo ============================================================
  pause
  exit /b 1
)

echo ============================================================
echo  Invest-Pack - building the Bank Indices section
echo  Install folder: !TARGET!
echo  Python:         !PYEXE!
echo  ^(running the scripts already in the install folder^)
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
"!PYEXE!" "!TARGET!\category_backfill.py" --category "Bank Indices" --field PX_TO_BOOK_RATIO --field BEST_PE_RATIO --field CUMULATIVE_TOT_RETURN_GROSS_DVDS --field CUMULATIVE_TOT_RETURN_NET_DVDS --field BEST_DIV_YLD --from 2010-01-01
set "RC=!errorlevel!"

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
  echo  All five charts, Total Return included, now update daily on
  echo  their own - no need to re-run this file.
  echo  ^(Total Return stays correct as long as the updated
  echo   historical_pull.py is the one in the install folder.^)
  echo ------------------------------------------------------------
)
pause
