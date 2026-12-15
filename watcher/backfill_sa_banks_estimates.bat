@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - back-fill FULL history for SA Banks P/E and Dividend Yield.
rem  Run this ON THE BLOOMBERG PC (double-click), with the Bloomberg Terminal
rem  open and you logged in.
rem
rem  It pulls ONLY the two forward-estimate lines (Forward P/E, Dividend Yield)
rem  as far back as Bloomberg has them. It does NOT touch Price-to-Book or
rem  Total Return (those already go back to 2016 and are left alone).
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

rem --- 3. copy the latest backfill tool next to the .env so it authenticates ---
copy /Y "%SELF%\category_backfill.py" "!TARGET!\category_backfill.py" >nul

echo ============================================================
echo  Invest-Pack - back-filling SA Banks P/E and Dividend Yield
echo  Install folder: !TARGET!
echo  Python:         !PYEXE!
echo  This can take a few minutes. Leave the window open.
echo ============================================================
echo.

"!PYEXE!" "!TARGET!\category_backfill.py" --category "SA Banks" --field BEST_PE_RATIO --field BEST_DIV_YLD --from 2010-01-01
set "RC=!errorlevel!"

echo.
if not "!RC!"=="0" (
  echo ------------------------------------------------------------
  echo  The pull reported an error above (code !RC!).
  echo  Send Claude a photo of the message above.
  echo ------------------------------------------------------------
) else (
  echo ------------------------------------------------------------
  echo  Done. Go back to the dashboard and click "Reload view".
  echo  If the P/E / Div Yield charts still start in 2022-2024,
  echo  that is as far back as Bloomberg holds the estimates.
  echo ------------------------------------------------------------
)
pause
