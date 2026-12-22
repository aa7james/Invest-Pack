@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - build the Bloomberg Hold Cos charts (Melco + Heineken).
rem
rem  First copy register_holdcos.py (and category_backfill.py, if missing)
rem  from the James shared folder INTO the install folder, then run this .bat
rem  from the install folder on the Bloomberg PC, with the Bloomberg Terminal
rem  open and you logged in. It runs the scripts that live in the install folder
rem  (it does NOT read the shared folder). It:
rem    1. registers the SA Equities companies and creates the 8 charts
rem       (Clothing / Grocery forward + trailing P/E, Food Producers 1 & 2,
rem        Chocolate Producers, and Call Centre Total Return in USD), then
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
if not exist "!TARGET!\register_holdcos.py" (
  echo ============================================================
  echo  register_holdcos.py is not in the install folder yet:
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
echo  Invest-Pack - building the Hold Cos charts (Melco + Heineken)
echo  Install folder: !TARGET!
echo  Python:         !PYEXE!
echo  ^(running the scripts already in the install folder^)
echo ============================================================
echo.
echo  Step 1 of 2: registering instruments and creating the charts ...
"!PYEXE!" "!TARGET!\register_holdcos.py"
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
echo  Step 2 of 2: pulling the company history from Bloomberg ...
echo  This can take a few minutes. Leave the window open.
echo.
"!PYEXE!" "!TARGET!\category_backfill.py" --category "Hold Cos" --field PX_LAST --from 2000-01-01
set "RC=!errorlevel!"

echo.
if not "!RC!"=="0" (
  echo ------------------------------------------------------------
  echo  The pull reported an error above ^(code !RC!^).
  echo  Send Claude a photo of the message above.
  echo ------------------------------------------------------------
) else (
  echo ------------------------------------------------------------
  echo  Done. Go to the dashboard, Equities tab, and hard-reload the browser (Ctrl+Shift+R).
  echo  Melco price + ratio and Heineken Discount are now under Hold Cos and update daily.
  echo.
  echo  ONE-TIME SETUP for the Naspers / Prosus Discount to NAV chart:
  echo  its price lines are now live from Bloomberg, but it stays blank until you
  echo  type in the NAV. Open that chart, click "Edit data", and enter the NAV per
  echo  share for Naspers and Prosus in the SAME units as the price (JSE cents).
  echo  After that the discount updates on its own as the price moves; just update
  echo  the NAV whenever it changes.
  echo ------------------------------------------------------------
)
pause
